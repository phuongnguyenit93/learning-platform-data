# Applying Authentication, CORS, and Rate Limiting and Testing

## 1. Lab Objectives

In the **Hands-on Lab** chapter of the **NETWORK_PROXY_NGINX** module, learners configure Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; while also practicing caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

This lab builds a small API with Nginx sitting in front of a Python backend. Nginx enforces three control layers:

- **Basic Auth authentication:** requires a valid username/password before a request is proxied to the backend.
- **CORS:** permits only specified frontend origins; handles OPTIONS preflight requests before requiring authentication.
- **Rate limiting:** limits request rate by IP address, returning 429 when exceeding policy.

You will test both success and failure cases with curl, inspect response headers, access logs, and error logs, and confirm which requests actually reach the backend.

After this lesson, you will be able to:

1. Create a password file for Nginx Basic Auth and protect an API location.
2. Understand why CORS preflight requests usually carry no credentials and must be handled before Basic Auth.
3. Declare an origin allowlist with `map` and return appropriate CORS response headers.
4. Distinguish CORS from authentication, authorization, and CSRF protection.
5. Use `limit_req_zone` and `limit_req` to limit rates by client IP.
6. Exempt OPTIONS from regular request quotas.
7. Return 401, 204, 200, and 429 accurately across each test scenario.
8. Distinguish failures caused by Basic Auth, CORS, the Nginx limiter, and the upstream.
9. Read logs to determine whether a request was rejected pre-proxy or failed at the backend.
10. Validate config, reload, and clean up the lab safely.

## 2. Lab Processing Flow

### 2.1. Component Diagram

```mermaid
flowchart LR
    B["Browser / curl"] --> N["Nginx :18094"]
    N -->|Basic Auth| A["Verify htpasswd"]
    N -->|CORS allowlist| C["map Origin"]
    N -->|limit_req| R["Rate limiter"]
    N -->|Valid request| P["Proxy pass"]
    P --> U["Python API :19094"]
    N --> L["Access log / Error log"]
```

Nginx accepts requests on loopback port 18094. The API backend listens only on loopback port 19094, so external clients cannot reach the backend directly in the lab.

A normal request goes through these steps:

1. Nginx receives the request and selects `location /api/`.
2. The rewrite phase handles OPTIONS requests separately to return a 204 preflight.
3. Regular requests pass through the rate limiter.
4. Basic Auth verifies credentials.
5. If authentication succeeds, Nginx forwards the request to the Python backend.
6. Nginx adds CORS response headers per the origin allowlist and writes logs.

The rate limiter runs in the preaccess phase, ahead of Basic Auth in the access phase. Therefore, requests missing or carrying wrong passwords still consume quota. This is useful for throttling credential-stuffing bursts.

### 2.2. Distinguishing the Three Mechanisms

| Mechanism | Question It Answers | Example Outcome |
| --- | --- | --- |
| Basic Auth | Did the caller supply valid credentials? | 401 if password missing/wrong |
| CORS | Does the browser allow JavaScript from this origin to read the response? | Presence or absence of Access-Control-Allow-Origin |
| Rate limiting | Is this key sending requests faster than its quota? | 429 when limit exceeded |

The three mechanisms do not substitute for one another:

- CORS does not authenticate users and does not block arbitrary clients from sending requests.
- Basic Auth does not control whether a browser allows JavaScript to read cross-origin responses.
- Rate limiting does not prove a user is logged in and does not replace business-layer authorization.

Browsers enforce CORS. Tools like curl still send requests to the server and read responses even if the origin is absent from the allowlist. Therefore CORS is neither a firewall nor a direct-access blocker.

## 3. Understanding Basic Auth, CORS, and Preflight

### 3.1. Basic Auth

HTTP Basic Authentication transmits username/password in the `Authorization` header as Base64. Base64 is merely encoding, not cryptographic encryption.

Nginx uses two directives:

- `auth_basic` enables authentication and sets the realm shown in challenges.
- `auth_basic_user_file` points to the file containing usernames and password hashes.

When credentials are missing or invalid, Nginx returns 401 and typically sends:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="API Lab"
```

Nginx checks password hashes in the file. Never store plaintext passwords. For the lab, use `htpasswd -m` to generate Apache MD5 (apr1) hashes, a format supported by Nginx.

Basic Auth is appropriate in real environments only over TLS. Over unencrypted HTTP across a network, anyone observing traffic can recover credentials. The lab binds only to loopback for local practice.

### 3.2. CORS Is a Browser-Enforced Policy

CORS (Cross-Origin Resource Sharing) lets a server specify which origins a browser may share responses with in JavaScript.

An origin consists of scheme, hostname, and port:

- `http://app.lab.test:3000`
- `https://admin.lab.test`

Two URLs with the same hostname yet different schemes or ports are still two distinct origins.

Commonly used response headers:

| Header | Purpose |
| --- | --- |
| `Access-Control-Allow-Origin` | Origin permitted to read the response |
| `Access-Control-Allow-Credentials` | Permits the browser to send cross-origin credentials |
| `Access-Control-Allow-Methods` | Permitted HTTP methods |
| `Access-Control-Allow-Headers` | Permitted request headers |
| `Access-Control-Expose-Headers` | Response headers JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser may cache the preflight result |
| `Vary` | Informs caches that the response depends on request headers |

If the response varies by `Origin`, send `Vary: Origin` so caches do not serve one origin's response to another origin.

When credentials are enabled, `Access-Control-Allow-Origin: *` must not be used. The server must return the specific allowlisted origin and `Access-Control-Allow-Credentials: true`. For credentialed requests, allowed methods and allowed headers should also be explicit lists rather than wildcards.

### 3.3. OPTIONS Preflight

Browsers send a CORS preflight when a request requires prior permission checking, such as using method POST with Content-Type `application/json` or sending an `Authorization` header.

Example:

```http
OPTIONS /api/items HTTP/1.1
Origin: http://app.lab.test:3000
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflights generally carry no credentials. The browser wants to know whether the server allows the intended origin, method, and headers. If the response is valid, the browser then sends the actual request with credentials when policy allows.

Sample preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: http://app.lab.test:3000
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

If Basic Auth is applied directly to all requests, preflights can receive 401 because they carry no login credentials. The lab returns 204 for OPTIONS at Nginx before reaching the authentication step.

### 3.4. Why Does OPTIONS Not Require Authentication in the Lab?

Inside a location, a conditional block containing only `return 204` runs in the rewrite phase. The rewrite phase executes before the preaccess and access phases. Thus OPTIONS requests return before `limit_req` and Basic Auth evaluate them.

The configuration also uses a `map` to assign an empty rate-limit key to OPTIONS. Per `limit_req_zone` rules, requests with an empty key are not counted in the shared zone. This explicitly ensures preflights do not consume normal API quotas.

Do not place `add_header` directives inside the lab's `if` block. Headers are declared at the location level and inherited into the conditional block; declaring separate `add_header` directives inside `if` would break default inheritance of location headers.

### 3.5. CORS Is Not CSRF Protection

CORS mainly governs whether the browser lets JavaScript read responses. Certain simple cross-origin requests can still be sent even if the browser blocks scripts from reading the response.

If an API relies on login session cookies, you must still design CSRF protection, `SameSite` cookies, origin/referer checks per your threat model, and server-side authentication/authorization. Basic Auth and CORS do not automatically solve all CSRF risks.

The `Origin` header sent by non-browser clients can be spoofed. Do not use a CORS allowlist to determine user identity.

## 4. Preparing the Lab Environment

The lab uses Linux, Nginx, Python 3, curl, and the `htpasswd` utility.

### 4.1. Install Tools

Debian/Ubuntu:

```bash
sudo apt update
sudo apt install nginx apache2-utils python3 curl
```

RHEL/Fedora:

```bash
sudo dnf install nginx httpd-tools python3 curl
```

Verify:

```bash
nginx -v
python3 --version
curl --version
htpasswd -h
```

The HTTP Basic Auth and `limit_req` modules are normally included in standard Nginx packages. If you encounter `unknown directive` errors, check build options with `nginx -V` and your installed package.

### 4.2. Create the Lab Directory

```bash
mkdir -p /tmp/nginx-cors-lab/logs
cd /tmp/nginx-cors-lab
```

All config files, password files, and lab logs live in this temporary directory.

### 4.3. Create the Password File

Run:

```bash
htpasswd -c -m /tmp/nginx-cors-lab/htpasswd labuser
```

Enter a password when prompted. Use a dedicated lab password; never reuse a real account password.

Flags:

- `-c` creates a new file. Never pass `-c` again when adding users as it overwrites the existing file.
- `-m` generates an Apache MD5 (apr1) hash, supported by Nginx.
- `labuser` is the username used in the tests.

Restrict read permissions:

```bash
chmod 600 /tmp/nginx-cors-lab/htpasswd
cat /tmp/nginx-cors-lab/htpasswd
```

The file should contain one line with username and hash, and no plaintext password.

Run the lab Nginx under the same account that created the password file so worker processes can read the mode-600 file. All listeners and PID/log paths use high ports and `/tmp`, so this standalone lab does not require running Nginx with `sudo`. If you intentionally run master as root, grant read permission to the worker user/group instead of leaving mode 600 owned by an incompatible user.

To add a second user, run `htpasswd -m /tmp/nginx-cors-lab/htpasswd anotheruser` without `-c`.

## 5. Creating a Python Backend to Observe Requests

The backend binds solely to `127.0.0.1:19094`. It returns JSON containing method, path, Origin, request ID, and body byte count. It neither logs nor echoes the Authorization header.

Create `/tmp/nginx-cors-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json

class Handler(BaseHTTPRequestHandler):
    def respond(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b""

        payload = {
            "backend": "python-lab",
            "method": self.command,
            "path": self.path,
            "origin": self.headers.get("Origin"),
            "request_id": self.headers.get("X-Request-ID"),
            "body_bytes": len(body),
        }

        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))

        request_id = self.headers.get("X-Request-ID")
        if request_id:
            self.send_header("X-Request-ID", request_id)

        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19094), Handler)
    print("API backend listening on 127.0.0.1:19094")
    server.serve_forever()
```

Start the backend in a dedicated terminal:

```bash
cd /tmp/nginx-cors-lab
python3 backend.py
```

When valid requests arrive, this terminal prints method and path. Requests blocked by Nginx Basic Auth or the rate limiter will not appear at the backend.

## 6. Configuring Nginx

### 6.1. Create a Standalone nginx.conf

Create `/tmp/nginx-cors-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-cors-lab/nginx.pid;
error_log /tmp/nginx-cors-lab/logs/error.log warn;

events {
    worker_connections 128;
}

http {
    # Allow only two specific lab frontend origins.
    map $http_origin $cors_allow_origin {
        default "";
        "~^http://app\.lab\.test:3000$" $http_origin;
        "~^https://admin\.lab\.test$" $http_origin;
    }

    # Enable credentials only when the origin is in the allowlist.
    map $cors_allow_origin $cors_allow_credentials {
        default "true";
        "" "";
    }

    # Preflight OPTIONS does not consume regular API quota.
    map $request_method $api_rate_key {
        default $binary_remote_addr;
        OPTIONS "";
    }

    limit_req_zone $api_rate_key zone=api_per_ip:10m rate=1r/s;
    limit_req_status 429;
    limit_req_log_level warn;

    # $limit_req_status requires Nginx 1.17.6 or newer.
    log_format api_lab escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"origin":"$http_origin",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"upstream_status":"$upstream_status",'
        '"upstream_addr":"$upstream_addr",'
        '"request_time":"$request_time"}';

    upstream api_backend {
        server 127.0.0.1:19094;
    }

    server {
        listen 127.0.0.1:18094;
        server_name api.lab.test;

        access_log /tmp/nginx-cors-lab/logs/access.json api_lab;

        location /api/ {
            # Limit to one request/second, allowing an immediate burst of two requests.
            limit_req zone=api_per_ip burst=2 nodelay;

            auth_basic "API Lab";
            auth_basic_user_file /tmp/nginx-cors-lab/htpasswd;

            # CORS headers apply to 401, 429, and 5xx responses too.
            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Credentials $cors_allow_credentials always;
            add_header Access-Control-Allow-Methods "GET, POST, OPTIONS" always;
            add_header Access-Control-Allow-Headers "Authorization, Content-Type, X-Request-ID" always;
            add_header Access-Control-Expose-Headers "X-Request-ID" always;
            add_header Access-Control-Max-Age 600 always;
            add_header Vary "Origin, Access-Control-Request-Method, Access-Control-Request-Headers" always;

            # Return preflight only; do not place add_header inside if.
            if ($request_method = OPTIONS) {
                return 204;
            }

            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            # Nginx already verified Basic Auth; lab backend does not need the password.
            proxy_set_header Authorization "";
        }

        location / {
            return 404;
        }
    }
}
```

### 6.2. Understanding Key Configuration Parts

**CORS Allowlist**

`map` permits only:

- `http://app.lab.test:3000`
- `https://admin.lab.test`

Other origins leave `$cors_allow_origin` empty. Nginx omits `Access-Control-Allow-Origin` on those responses. Never reflect arbitrary client-sent `Origin` values.

**Credentials**

`Access-Control-Allow-Credentials` is `true` only when the origin matched the allowlist. Never combine credentials with a wildcard origin.

**Rate Limit**

`limit_req_zone` uses `$binary_remote_addr` as the key. Because the lab binds directly to loopback, all curl commands on this machine share the loopback client address. In production behind a load balancer, configure the Real IP module and an accurate trust list before rate limiting by IP.

**Exempting OPTIONS**

The map creates an empty key for OPTIONS. In addition, an `if` block containing only `return 204` executes in the rewrite phase before preaccess/access. Thus preflights consume no quota and receive no Basic Auth challenge.

**Basic Auth**

Non-OPTIONS requests must pass Basic Auth. Nginx strips the Authorization header before proxying to the backend because only Nginx performs authentication in this lab.

**CORS Response Headers**

`add_header` directives sit in the same location with `always` so they are also emitted on 401/429 responses. If you add a nested location with its own `add_header`, re-declare all CORS headers there per default inheritance rules.

### 6.3. Validate and Start

Validate configuration:

```bash
nginx -t -c /tmp/nginx-cors-lab/nginx.conf
```

If successful, start:

```bash
nginx -c /tmp/nginx-cors-lab/nginx.conf
```

Verify both listeners:

```bash
ss -ltnp | grep -E '18094|19094'
```

Expected outcome:

- Nginx listening on `127.0.0.1:18094`.
- Python backend listening on `127.0.0.1:19094`.

If Nginx fails to start, inspect:

```bash
tail -n 50 /tmp/nginx-cors-lab/logs/error.log
```

The lab uses a dedicated PID file to avoid interfering with any other Nginx instance.

## 7. Testing Authentication

Set a URL variable so curl commands always send Host `api.lab.test`:

```bash
API_URL='http://api.lab.test:18094/api/items'
```

The commands below use `--resolve` to map `api.lab.test` to loopback solely for that curl invocation.

### 7.1. Request Without Credentials

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -H 'Origin: http://app.lab.test:3000' \
  "$API_URL"
```

Expected outcome:

- HTTP 401 Unauthorized.
- Header `WWW-Authenticate: Basic realm="API Lab"`.
- `Access-Control-Allow-Origin: http://app.lab.test:3000`.
- No response from the Python backend.

CORS headers are included even on 401 thanks to the `always` parameter. A browser from a valid origin can read the error response so the frontend can handle login state.

### 7.2. Request With Valid Username/Password

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser \
  -H 'Origin: http://app.lab.test:3000' \
  "$API_URL"
```

Curl will prompt interactively for the password. Expected outcome:

- HTTP 200 OK.
- JSON contains `"backend": "python-lab"`.
- JSON contains method GET and path `/api/items`.
- Response includes `X-Request-ID`.
- `Access-Control-Allow-Origin` matches the permitted origin.
- Python terminal logs `GET /api/items`.

Do not pass passwords directly on the command line or leave them in shell history.

### 7.3. Test an Incorrect Password

Test a wrong password inside the lab environment:

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser:wrong-lab-password \
  -H 'Origin: http://app.lab.test:3000' \
  "$API_URL"
```

Result must be 401. The backend receives no request. In real environments, avoid passing passwords on the command line like this since they can appear in process lists or shell history; use it solely as a one-off demonstration in an isolated lab.

## 8. Testing CORS Preflight and Allowlist

### 8.1. Preflight From a Permitted Origin

Send OPTIONS without username/password:

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: http://app.lab.test:3000' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  "$API_URL"
```

Expected outcome:

- HTTP 204 No Content.
- `Access-Control-Allow-Origin` is `http://app.lab.test:3000`.
- `Access-Control-Allow-Credentials` is `true`.
- Allow Methods includes GET, POST, and OPTIONS.
- Allow Headers includes Authorization, Content-Type, and X-Request-ID.
- Includes `Access-Control-Max-Age: 600`.
- No 401 and the request never reaches the Python backend.

Preflight needs no credentials. The 204 response confirms Nginx handled OPTIONS at the edge layer.

### 8.2. Preflight From a Disallowed Origin

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  "$API_URL"
```

Nginx may still return 204 because the lab handles all OPTIONS at the location. However, the response lacks `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials`. Browsers will not let JavaScript at that origin read the response.

Notice the distinction: curl still shows 204 because curl does not enforce CORS. CORS is not an HTTP-layer connection-rejection mechanism.

### 8.3. Actual Request From a Disallowed Origin

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser \
  -H 'Origin: https://evil.example' \
  "$API_URL"
```

After entering the right password, curl receives 200 from the backend, yet the response lacks `Access-Control-Allow-Origin`. Browsers block JavaScript at an untrusted origin from reading the content.

If the server must reject requests by Origin itself, add a separate validation policy. Do not confuse the browser withholding a response with the server not processing the request.

### 8.4. Test the Second Origin

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: https://admin.lab.test' \
  -H 'Access-Control-Request-Method: GET' \
  "$API_URL"
```

The admin origin is allowlisted, so the response includes `Access-Control-Allow-Origin: https://admin.lab.test`.

### 8.5. Test Origins With Different Schemes or Ports

The following origins are not equivalent:

- `http://app.lab.test:3000` — allowed.
- `https://app.lab.test:3000` — not allowed in the current config.
- `http://app.lab.test:4000` — not allowed.
- `https://admin.lab.test` — allowed.

Origins must match scheme, host, and port completely in the allowlist.

## 9. Testing POST and the Authorization Header

### 9.1. Send JSON POST With Basic Auth

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser \
  -H 'Origin: http://app.lab.test:3000' \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: lab-client-001' \
  -d '{"action":"create","item":"demo"}' \
  "$API_URL"
```

Curl prompts interactively for the password. Expect 200 and the backend receiving POST. Nginx generates its own request ID via `$request_id`, resets the `X-Request-ID` header before proxying, and the backend echoes that ID for client verification.

### 9.2. Why Does JSON POST Trigger a Preflight in Browsers?

Content-Type `application/json` is not a CORS-safelisted content type. The `Authorization` header is also not a safelisted request header. Browsers normally send an OPTIONS preflight before the actual POST request.

In the lab, OPTIONS receives 204 without auth. The browser then sends the POST with Basic Auth if the preflight succeeded and credentials policy permits.

### 9.3. Verify Credentials Are Not Forwarded to the Backend

Inside the location, Nginx has:

```nginx
proxy_set_header Authorization "";
```

This directive prevents Nginx from sending the `Authorization` header to the Python backend. The lab backend needs no password because Nginx already authenticated at the edge.

If a backend must validate tokens itself, do not clear that header; instead clearly design which component owns authentication and protect the channel between Nginx and the backend. Never have two layers authenticate independently with mismatched credentials lacking a clear contract.

## 10. Testing Rate Limiting

### 10.1. Lab Quota Configuration

The lab uses:

```nginx
limit_req_zone $api_rate_key zone=api_per_ip:10m rate=1r/s;

location /api/ {
    limit_req zone=api_per_ip burst=2 nodelay;
}
```

Meaning:

- Key is `$binary_remote_addr` for regular requests.
- Average rate is 1 request/second per IP.
- `burst=2` allows an immediate burst of two requests above the steady rate.
- `nodelay` forwards burst requests immediately.
- Requests exceeding the burst are rejected.
- `limit_req_status 429` returns 429 for rejected requests.

In the lab, all curl requests originate from the same host and loopback source, so they share one key.

### 10.2. Send a Rapid Burst of Requests

Wait for the bucket to recover:

```bash
sleep 3
```

Create a temporary netrc file so curl can loop requests without putting passwords on the command line:

```bash
read -r -s -p 'Nhap password labuser: ' LAB_PASS
printf '\n'
printf 'machine api.lab.test login labuser password %s\n' "$LAB_PASS" \
  > /tmp/nginx-cors-lab/netrc
chmod 600 /tmp/nginx-cors-lab/netrc
unset LAB_PASS
```

Send ten consecutive requests:

```bash
for i in $(seq 1 10); do
    curl -sS --netrc-file /tmp/nginx-cors-lab/netrc \
      --resolve api.lab.test:18094:127.0.0.1 \
      -H 'Origin: http://app.lab.test:3000' \
      -o /dev/null -w '%{http_code}\n' \
      "$API_URL"
done
```

Expected output contains both 200 and 429. With a recovered bucket and `burst=2`, a sufficiently fast burst typically forwards at most one paced request plus two burst requests immediately; requests beyond that are rejected. Exact counts depend on request arrival timing and processing duration.

Delete the temporary credentials file right after testing:

```bash
rm -f /tmp/nginx-cors-lab/netrc
```

### 10.3. Verify OPTIONS Consumes No Quota

Send consecutive preflights:

```bash
for i in $(seq 1 10); do
    curl -sS --resolve api.lab.test:18094:127.0.0.1 \
      -X OPTIONS \
      -H 'Origin: http://app.lab.test:3000' \
      -H 'Access-Control-Request-Method: POST' \
      -o /dev/null -w '%{http_code}\n' \
      "$API_URL"
done
```

All OPTIONS requests must receive 204. The map sets an empty key for OPTIONS so they do not consume API quota.

### 10.4. Try Bypassing Basic Auth With OPTIONS

Send OPTIONS without credentials:

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: http://app.lab.test:3000' \
  -H 'Access-Control-Request-Method: POST' \
  "$API_URL"
```

The result stays 204. Sending GET without credentials returns 401. These differing outcomes prove preflights are handled before authentication while actual requests still require Basic Auth.

### 10.5. Change Limiter Status to Compare

In the lab, `limit_req_status 429` was declared in the `http` context. Without this directive, the default status of `limit_req` is 503.

Do not change statuses merely to mask root causes. Choose 429 to indicate the client exceeded quota; keep 503 if the policy is protecting service capacity and the API contract specifies it.

## 11. Inspecting Access Logs and Error Logs

### 11.1. Access Log

The lab records these fields:

| Variable | Meaning |
| --- | --- |
| `$request_id` | Request ID generated by Nginx |
| `$remote_addr` | Client address used by Nginx |
| `$request_method` | GET, POST, or OPTIONS |
| `$uri` | URI without query string |
| `$http_origin` | Request Origin header |
| `$status` | Final HTTP status |
| `$limit_req_status` | PASSED or REJECTED and related states |
| `$upstream_status` | Backend status if the request reached upstream |
| `$upstream_addr` | Upstream address |
| `$request_time` | Request processing time |

View logs:

```bash
tail -n 50 /tmp/nginx-cors-lab/logs/access.json
```

Common scenarios:

| Scenario | $status | $limit_req_status | $upstream_status |
| --- | --- | --- | --- |
| GET missing password | 401 | Usually PASSED | - |
| OPTIONS preflight | 204 | Key not consumed; status depends on version/module | - |
| Valid GET | 200 | PASSED | 200 |
| Rate limit exceeded | 429 | REJECTED | - |
| Backend error | 4xx/5xx from backend | PASSED | Backend status |

`$limit_req_status` exists in Nginx 1.17.6+. On older versions, omit this field from `log_format` and rely on the error log to identify limiter rejections.

### 11.2. limit_req Error Log

When rejecting a request, the error log typically contains a message like:

```text
limiting requests, excess: 1.000 by zone "api_per_ip", client: 127.0.0.1, server: api.lab.test, request: "GET /api/items HTTP/1.1"
```

This message confirms the Nginx limiter rejected the request. Check the zone name, client IP, and rate/burst.

### 11.3. Distinguishing Nginx Rejections from Backend Errors

- 401 with no upstream status is typically Nginx Basic Auth rejecting pre-proxy.
- 429 with `$limit_req_status=REJECTED` and empty upstream status is the Nginx rate limiter rejecting.
- 429 with limiter `PASSED` and upstream status 429 typically comes from the backend returning 429.
- 5xx with a corresponding upstream status typically originates from the backend or upstream layer.
- If upstream status is empty yet status is 5xx, check the error log and Nginx modules before concluding.

Never rely solely on status code. Cross-reference access log, error log, and backend terminal output.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| GET always returns 401 | Missing credentials, wrong password, or unreadable hash file | Check htpasswd and error log |
| htpasswd creates user yet Nginx errors on password file | File permissions or unsupported hash format | Use `htpasswd -m`, `chmod`, and verify path |
| OPTIONS returns 401 | Preflight did not return before access phase or auth set in another context | Check location and OPTIONS conditional |
| OPTIONS returns 429 | OPTIONS still gets a limiter key or request hits another location | Check `map` and selected location |
| Browser reports missing Access-Control-Allow-Origin | Origin not in allowlist or header omitted on error status | Check `map` and `add_header always` |
| Unknown Origin still gets 200 in curl | Browsers enforce CORS; curl does not block responses | Confirm response lacks ACAO; do not treat CORS as auth |
| Browser says wildcard incompatible with credentials | Using ACAO `*` together with credentials | Return explicit origin from allowlist |
| Browser does not send POST after OPTIONS | Allow-Methods/Allow-Headers missing required method/header | Compare Access-Control-Request-Method/Headers |
| Browser cannot read X-Request-ID | Missing Access-Control-Expose-Headers | Add header to expose allowlist |
| Duplicate Access-Control-Allow-Origin headers | Both Nginx and backend add CORS headers | Let only one layer manage CORS |
| Normal requests constantly get 429 | Rate too low, tiny burst, or all users share one IP | Check key, Real IP, rate, and burst |
| 429 never appears under heavy traffic | Rate zone not attached to location or empty key | Check `nginx -T` and key `map` |
| Nginx reports unknown directive limit_req | `limit_req` module absent from build | Check `nginx -V`/package |
| Backend still sees Authorization | Header not cleared in `proxy_set_header` | Use `proxy_set_header Authorization ""` if backend needs none |
| Nginx cannot connect to backend | Python backend not running or wrong port | Check `127.0.0.1:19094` and error log |
| Access log lacks limiter status | Nginx older than 1.17.6 | Rely on error log or upgrade with testing |

## 13. Moving Configuration to Production

The lab uses HTTP on loopback. In real deployments:

1. Use HTTPS from clients to Nginx; Basic Auth is unsafe over unencrypted HTTP.
2. Consider OIDC/JWT or an authentication gateway if the API needs fine-grained identity and authorization.
3. Store password files outside web roots, restrict read permissions, and maintain a credential rotation process.
4. Never share a single password across multiple people or services.
5. Allow only explicit frontend origins; never reflect arbitrary Origins.
6. When allowing credentials, never use wildcards for allow-origin, allow-methods, or allow-headers.
7. Keep `Vary: Origin` whenever responses depend on Origin.
8. Implement dedicated CSRF protection if using cookies/sessions.
9. Key rate limits by verified client IP; behind a load balancer, configure the Real IP module with trusted CIDRs.
10. Remember `limit_req`'s shared memory zone is shared across workers in one Nginx instance, not automatically synchronized across multiple machines/replicas.
11. Tune rate and burst based on real traffic, latency budgets, and backend capacity.
12. Monitor 401, 429, upstream 4xx/5xx, and error logs to spot bugs or credential stuffing.
13. Never log passwords, Authorization headers, or tokens.
14. Check `add_header` inheritance whenever adding nested locations or including other configs.
15. Run `nginx -t` before reloading and keep a rollback plan ready.

## 14. Self-Assessment Exercises

### Exercise A — GET Without Password

A client calls `GET /api/items` without Authorization and receives 401. Does the request reach the Python backend?

**Answer:** No. Nginx Basic Auth rejects it in the access phase before `proxy_pass` runs.

### Exercise B — Preflight Without Password

A browser sends OPTIONS with Origin and Access-Control-Request-Method but no credentials. Why does the lab return 204 instead of 401?

**Answer:** An `if` block containing only `return 204` runs in the rewrite phase before the access phase. The preflight is answered at Nginx ahead of Basic Auth.

### Exercise C — Disallowed Origin

Curl sends Origin `https://evil.example` and receives 204. Does that mean a browser is allowed to read the response?

**Answer:** No. The response has no `Access-Control-Allow-Origin`, so browsers will not share the response with JavaScript at that origin. Curl does not enforce CORS, so it still displays 204.

### Exercise D — Credentials and Wildcard

Why can't `Access-Control-Allow-Origin: *` be used when `Access-Control-Allow-Credentials` is true?

**Answer:** The CORS protocol forbids wildcard origins with credentialed requests. The server must return a specific allowlisted origin.

### Exercise E — JSON POST

A browser sends POST with Content-Type `application/json` and Authorization. Why does OPTIONS precede POST?

**Answer:** This Content-Type and Authorization trigger a preflight. The browser checks whether the server permits the method and headers before sending the actual POST.

### Exercise F — 429 from Limiter or Backend?

The access log shows status 429, `limit_req_status` `REJECTED`, and `upstream_status` as a hyphen. Where did the rejection originate?

**Answer:** The Nginx rate limiter rejected the request before proxying to the backend.

### Exercise G — Wrong Quota Behind a Load Balancer

Many users are throttled together under a single IP. What is a likely cause?

**Answer:** Nginx is using the load balancer's address as the key. Configure the Real IP module with an accurate trust list before keying on `$binary_remote_addr`.

### Exercise H — Backend Sees Password

Nginx already authenticated Basic Auth, yet the Python backend still receives the Authorization header. What should you do if the backend does not need credentials?

**Answer:** Clear the header when proxying with `proxy_set_header Authorization "";` and ensure the backend does not rely on that header.

## 15. Lab Completion Checklist

- [ ] Created password file with htpasswd and stored no plaintext.
- [ ] Nginx can read the password file.
- [ ] Python backend binds only to loopback.
- [ ] Nginx listens on lab port and proxies to the right backend.
- [ ] GET without credentials receives 401.
- [ ] GET with valid credentials receives 200.
- [ ] Backend receives no requests rejected by Basic Auth.
- [ ] OPTIONS preflight requires no credentials and receives 204.
- [ ] Allowlisted origins receive matching `Access-Control-Allow-Origin`.
- [ ] Disallowed origins receive no `Access-Control-Allow-Origin`.
- [ ] Wildcard origin is never combined with credentials.
- [ ] `Access-Control-Allow-Methods` and `Allow-Headers` match requests.
- [ ] `Vary` includes `Origin` when responses depend on Origin.
- [ ] JSON POST tested through preflight and Basic Auth.
- [ ] Authorization stripped before backend when backend does not need it.
- [ ] Rate limiter uses a stable key and rate/burst are tested.
- [ ] OPTIONS consumes no regular API quota.
- [ ] Requests exceeding quota receive 429.
- [ ] Logs distinguish limiter rejections from upstream responses.
- [ ] Verified `add_header always` on 401 and 429.
- [ ] Ran `nginx -t` prior to reload.
- [ ] Stopped Nginx and Python backend after the lab.
- [ ] Deleted temporary password/netrc files and lab directory after confirming processes stopped.

## 16. Stopping and Cleaning Up the Lab

Stop Nginx with a graceful quit:

```bash
nginx -c /tmp/nginx-cors-lab/nginx.conf -s quit
```

Stop the Python backend with Ctrl+C in the terminal running the backend.

Confirm no listeners remain:

```bash
ss -ltnp | grep -E '18094|19094'
test ! -f /tmp/nginx-cors-lab/nginx.pid
```

Once sure both processes have stopped and logs/password files are no longer needed, delete the exact lab directory:

```bash
rm -rf /tmp/nginx-cors-lab
```

Check the path before running the delete command. Never use this command on another directory.

## 17. References

- [NGINX ngx_http_auth_basic_module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html) — Basic Auth config, password files, and supported hash formats.
- [NGINX ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — add_header, always, and response header inheritance rules.
- [NGINX ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) — leaky bucket, keys, burst, nodelay, status, and embedded variables.
- [NGINX ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html) — rewrite processing order, if, and return.
- [MDN: Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — preflight, credentials, and CORS response headers.
- [MDN: Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin) — origin allowlist, wildcards, and Vary.
- [MDN: Preflight request](https://developer.mozilla.org/en/docs/Glossary/Preflight_request) — OPTIONS preflight structure.

---

### Key Takeaway

Basic Auth checks identity via password hashes; CORS controls whether browsers share responses with JavaScript on another origin; `limit_req` controls request rate by key. The three mechanisms solve three distinct problems.

OPTIONS preflights normally carry no credentials. Nginx must answer OPTIONS before Basic Auth and allow only declared origins, methods, and headers. With credentialed CORS, return an explicit origin instead of a wildcard. Rate limiting should use verified client IPs, appropriate bursts, and verification via access/error logs to distinguish Nginx 429s from backend responses.
