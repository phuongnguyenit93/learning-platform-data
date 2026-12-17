# Setting Acceptance Criteria and Running Regression Tests After Configuration Changes

In the **NETWORK_PROXY_NGINX** module, a single configuration edit can simultaneously affect virtual hosts, location matching precedence, URIs forwarded to backends, proxy headers, TLS, timeouts, caching, access controls, and logging. A configuration that passes syntax validation can still misroute requests, expose internal endpoints, strip required headers, or cause a group of clients to receive 502/504 errors.

Therefore, before modifying Nginx, you must define **measurable acceptance criteria** and a matching regression test suite. Criteria must describe expected behavior from client, backend, and operational perspectives: which hosts are served, which paths reach which upstreams, expected status/headers/body, whether TLS verifies the right certificate, how backend errors are handled, and whether logs provide diagnostic detail without leaking secrets.

A reliable workflow has three layers: validate configuration with the exact binary/version, test behavior in an isolated environment with representative requests, and verify after rollout on live instances. **nginx -t checks configuration syntax and resources Nginx must open; it does not prove routes, backends, TLS handshakes, or business policies work properly.** A regression suite must cover happy paths, denied paths, and upstream failures.

This lesson focuses on **setting acceptance criteria and running regression tests after configuration changes**, covering test strategy, test matrices, virtual host/location/`proxy_pass`, headers, TLS, access control, timeouts/retries, caching, logging, performance, testing candidate configs, rollout gates, and rollbacks. Content ties directly to Nginx web server/reverse proxy operation, upstreams, TLS/HTTPS, rate limiting, and observability.

After this lesson, you will be able to:

- Translate configuration requirements into clear, verifiable acceptance criteria.
- Distinguish syntax validation, config tests, integration tests, and end-to-end tests.
- Build a regression matrix tailored to change type and blast radius.
- Test virtual hosts, default server, and location matching.
- Test URI mapping and `proxy_pass` semantics with and without a URI suffix.
- Verify request/response headers, status, body, and upstream selection.
- Test TLS certificates, SNI, chains, hostnames, and upstream verification.
- Test access controls, rate limiting, caching, timeouts, and retries.
- Measure latency/error rates and compare against baselines/SLOs.
- Automate assertions using curl, shell scripts, and JSON parsers.
- Test candidate configs inside an isolated instance prior to rollout.
- Verify post-reload behavior and execute rollbacks when criteria fail.

## 1. Acceptance Criteria as a Behavioral Contract

### 1.1. From Requirements to Observable Outcomes

A requirement like "add an API route via the new backend" is not concrete enough to confirm success. Translate it into testable assertions:

- Requests to host `api.example.test` and path `/api/v1/orders` route to the API upstream.
- The backend receives the agreed URI, `Host`, and forwarded headers.
- Valid requests receive status/body matching the API contract.
- Undeclared hosts cannot reach internal virtual hosts.
- When the upstream is unavailable, clients receive the expected error status within the defined deadline.
- Access logs record request ID, status, and upstream timing.
- No `Authorization`, cookies, or query tokens appear in logs.
- p95 latency stays below the SLO under the agreed test profile.

Each criterion must specify inputs, expected outputs, and how evidence is collected.

### 1.2. Criteria Must Have Scope

Explicitly state whether criteria apply to:

- All virtual hosts or a specific hostname.
- Every path or a specific location.
- All methods or only GET/POST.
- All backends or one upstream group.
- External clients, internal networks, or trusted proxies.
- HTTP, HTTPS, WebSocket, or gRPC.
- Test, staging, or production environments.

Without explicit scope, test authors easily miss coverage or apply policies too broadly.

### 1.3. Separating Mandatory Gates from Informational Checks

| Type | Example | Decision |
|---|---|---|
| Must pass | No private route reachable publicly | Deployment blocked on failure |
| Performance gate | p95 under SLO at defined load | Deployment blocked if exceeded |
| Observability | Logs contain request ID and upstream status | Deployment blocked if key fields missing |
| Informational | Cache MISS count during warm-up | Recorded, does not necessarily block |
| Environment-specific | Valid TLS chain on production hostname | Mandatory before shifting production traffic |

Never treat informational observations as blockers unless agreed; conversely, never downgrade security requirements into mere warnings.

### 1.4. Criteria Must Produce Evidence

Each test should archive:

- Test ID and description.
- Tested Nginx/image/config version.
- Environment and hostname/port.
- Request method/headers/details.
- Expected status/headers/body.
- Actual outcome.
- Timestamp and request ID.
- Related logs/metrics.
- PASS/FAIL status and owner for follow-up.

Never put secrets, private keys, tokens, or personal data into test reports.

## 2. Scoping Regression Tests by Change Type

Not every change requires running every test at equal depth. Assess modified components and paths that can be indirectly impacted.

| Change | Direct tests | Expanded regression tests |
|---|---|---|
| `server_name`/`listen` | Host routing, default server, HTTP/HTTPS | TLS SNI, redirects, catch-all host |
| `location`/order | Exact/prefix/regex matching | Static files, API, private paths, rewrites |
| `proxy_pass` | URI mapping, upstream responses | Query strings, trailing slashes, retries, headers |
| `upstream` membership | Backend selection, health/failover | Capacity, timeouts, passive failures |
| Forwarded headers | Host/proto/client IP | Trusted proxies, spoofing, redirect URLs, audit logs |
| TLS cert/protocol | SAN, chain, SNI, expiry | HTTP redirects, upstream TLS, client compatibility |
| Access control | Allow/deny/auth outcomes | Public/private path overlap, OPTIONS, static files |
| Rate limiting | Rate/burst/status | NAT, trusted client IP, health checks, retries |
| Caching | HIT/MISS/BYPASS and TTL | Authorization/cookie variation, purging, stale content |
| Timeouts/retries | 502/503/504 and latency | POST idempotency, backup load, client deadlines |
| Logging | Schema/parsers/fields | Privacy, disk, rotation, collectors |
| Worker/process settings | Reload and connection behavior | WebSocket, gRPC, long requests, graceful shutdown |

### 2.1. Dependency Analysis

A seemingly small edit can ripple across multiple layers:

- Changing `server_name` can alter selected virtual hosts and SNI certificates.
- Adding a regex location can steal requests from standard prefix locations.
- Adding or removing a trailing slash in `proxy_pass` can alter the URI the backend receives.
- Changing Real IP trust can alter rate-limit keys and access log client addresses.
- Changing cache keys can cause two users to share responses.
- Changing timeouts can cause clients to time out before Nginx or trigger retry storms.
- Overriding `access_log` inside a child location can drop inherited logs.

Before editing, identify related directives, inherited contexts, and matched routes. Inspect running configs via `nginx -T` in a controlled environment; because outputs may contain internal info, never paste raw dumps into public tickets/CI logs.

### 2.2. Pre-Change Baseline

Record current behavior:

- Nginx version, compiled modules, and image digest.
- Config revision or checksum.
- Supported hosts/paths/methods.
- Statuses/headers/bodies of critical flows.
- Upstream addresses/statuses and latencies.
- TLS certificate serial/SAN/expiry.
- Error rates, p95/p99, and request rates.
- Log schema and collector health.

Baselines separate newly introduced regressions from pre-existing issues.

## 3. Layers of Nginx Testing

### 3.1. Syntax/Config Validation

Use the exact binary and config path:

```bash
nginx -t -c /etc/nginx/nginx.conf
```

Checks:

- Directive syntax.
- Valid contexts.
- Modules/directives present in binary.
- Certificate, key, include, and required resource files exist/are readable.
- Configuration errors detected by Nginx at load check.

`nginx -t` sends no HTTP requests, does not call upstreams to verify APIs, and does not check whether clients trust certificates.

### 3.2. Effective Configuration

```bash
nginx -T -c /etc/nginx/nginx.conf
```

`nginx -T` prints configuration after expanding includes. Use it to review ordering, contexts, duplicate servers/listeners, and directive inheritance.

Configs can hold internal hostnames, paths, topologies, or hardcoded secrets. Store outputs only in controlled areas; never paste full dumps into public logs.

### 3.3. Config-Level Reviews

Verify properties deducible from configuration:

- Every server block has appropriate `listen`/`server_name`.
- Default server is declared explicitly.
- No unintended duplicate directives.
- Exact/prefix/regex locations ordered intentionally.
- Upstreams have matching members and policies.
- TLS certificate/key paths are accurate.
- Security headers and access controls sit in the right contexts.
- Logging records no credentials.
- Included files exist and are not unintentionally shadowed.

Config reviews do not replace HTTP behavior testing.

### 3.4. Integration Tests

Send real requests through Nginx to test backends:

- Host and URI accurate.
- Request headers forwarded as expected.
- Backend response status/body/headers valid.
- Upstream failover/retries honor conditions.
- Timeouts and client aborts produce expected results.
- Access/error logs reflect the requests.

### 3.5. End-to-End Tests

Test from client to endpoint across DNS/load balancer/TLS/Nginx/backend. End-to-end tests uncover flaws invisible to local integration tests, such as DNS, firewalls, SNI, certificate chains, fronting proxies, or altered forwarded headers.

### 3.6. Performance and Resilience Tests

Run controlled load profiles to measure latency, throughput, 5xx, active connections, CPU/memory, and backend saturation. Run dedicated fault tests for slow, reset, and unavailable upstreams. Never extrapolate production performance from a single curl call.

## 4. Designing Test Cases and Test Matrices

### 4.1. Structure of a Test Case

A well-defined test case includes:

1. **ID:** e.g., `NGX-ROUTE-004`.
2. **Objective:** verify `/api/` routes to the API backend.
3. **Precondition:** Nginx config revision, healthy backend fixture.
4. **Request:** method, host, path, headers, body.
5. **Expected:** status, response fields, upstream, headers.
6. **Evidence:** curl output, access log, backend log.
7. **Cleanup:** delete fixtures or stop test processes.

### 4.2. Positive, Negative, and Boundary Cases

- Positive: valid requests reach the right backend and return expected responses.
- Negative: unknown hosts, forbidden paths, unsupported methods, missing tokens.
- Boundary: paths with slashes, encoded characters, long URIs, payloads at limits, rates right below/above thresholds.
- Failure: backend refused, timeouts, invalid headers, bad certificates.
- Recovery: backend returns, reload succeeds, cache TTL expires, rollback.

### 4.3. Sample Route Matrix

| Host | Path | Expected location/policy | Expected outcome |
|---|---|---|---|
| `app.test` | `/health` | Exact health endpoint | 200 |
| `app.test` | `/assets/app.css` | Static prefix | 200 + cache headers |
| `app.test` | `/api/v1/items` | API proxy | Backend response |
| `app.test` | `/private/report` | Access denied | 403 |
| `app.test` | `/unknown` | App/default route | 404 or defined behavior |
| `unknown.test` | `/` | Default virtual host | 404/444 per policy |
| `api.test` | `/v1/items` | API virtual host | API backend |
| `app.test` | `/api` | Slash boundary | Explicitly defined outcome |

Test both `/api` and `/api/`. A prefix `location /api/` does not necessarily match `/api` the way an author expects. If redirects/canonical paths are required, declare and test them explicitly.

### 4.4. Do Not Test Only One URL

For each route, inspect relevant dimensions:

- Valid host and unknown host.
- GET/HEAD/POST/OPTIONS methods.
- Paths with/without trailing slashes.
- Query strings.
- Required/missing/invalid headers.
- Empty/valid/oversized bodies.
- Authenticated/unauthenticated.
- Healthy/unhealthy backends.

Not every full combination needs testing; use pairwise or risk-based coverage to control matrix size while still covering risk.

## 5. Testing Virtual Hosts and Location Matching

### 5.1. Virtual Host Selection

Nginx selects a server block from listen address/port and `server_name` matching. Test:

- Primary hostname.
- Alias hostnames.
- Wildcard/`server_name` regexes if used.
- Non-matching hosts.
- Default server.
- HTTP and HTTPS.
- SNI for TLS.

Never point a browser at a raw IP and declare virtual hosts working. Send explicit `Host` headers or use `curl --resolve` for exact hostnames.

### 5.2. Default Server

The default server handles requests matching no `server_name` on a listen socket. Criteria must define behavior explicitly: reject, return 404, redirect, or serve a default page.

Test unknown hosts to verify requests never accidentally land in a private application or the first declared virtual host.

### 5.3. Location Precedence

Nginx location matching follows specific ordering rules:

- Exact match `location = /path` wins immediately.
- Prefix matching selects the longest matching prefix.
- `^~` on the winning prefix halts regex evaluation.
- Without `^~`, regex locations evaluate in declaration order; first match wins.
- If no regex matches, the longest prefix wins.

Test overlapping routes such as `/api/admin/`, `/api/`, `/assets/`, file-extension regexes, and paths with dots. Do not rely on visual ordering inside config files.

### 5.4. Testing Path Traversal and Encoded Paths

Test paths containing `%2e`, `%2f`, dots, repeated slashes, and encoded characters against Nginx and backend normalization behavior. Confirm protected paths cannot be reached via alternate URI spellings.

Never assume Nginx and applications normalize URIs identically. Run end-to-end tests on sensitive routes and keep authorization enforced in the application.

### 5.5. Methods and OPTIONS

If APIs use CORS or restrict methods, test GET, HEAD, POST, PUT, PATCH, DELETE, and OPTIONS per contract. Proxy configs must not accidentally pass disallowed methods to backends.

## 6. Testing proxy_pass and URI Mapping

### 6.1. Without a URI Suffix

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

Here, the request URI is forwarded as the current URI (reflecting any rewrites/normalization). For example, `/api/v1/items` typically arrives at the upstream as `/api/v1/items`.

### 6.2. With a URI Suffix

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

When `proxy_pass` has a URI `/`, the portion matching the location prefix is replaced by the URI in `proxy_pass`. For example, `/api/v1/items` can arrive at the upstream as `/v1/items`.

A single trailing slash difference can break backend routing. Verify actual received paths in backend logs after every edit.

### 6.3. Rewrites and break

When using `rewrite`, `try_files`, or named locations, test the final URI the upstream receives. Never check status 200 alone; two different routes can both return 200 while hitting the wrong resource.

### 6.4. Query Strings

Verify query strings are preserved, modified, or stripped as intended. Queries can carry tokens/PII; verify logging avoids writing sensitive data.

### 6.5. Trailing Slashes

Test `/api`, `/api/`, `/api/v1/items`, and `/api/v1/items/`. If canonical redirects are required, check 301/308 status, `Location` header, and method/body behavior. Redirecting POST behaves differently by status code; pick statuses matching the contract.

## 7. Testing Headers and Response Contracts

### 7.1. Request Headers

Backends may depend on:

- `Host`.
- `X-Forwarded-For`.
- `X-Forwarded-Proto`.
- `X-Real-IP`.
- `X-Request-ID`.
- `Authorization` or identity headers from trusted gateways.

Test values generated/overwritten by Nginx as well as forwarded values. Never trust arbitrary client-sent forwarded headers.

### 7.2. Response Headers

Check relevant headers:

- `Content-Type`.
- `Cache-Control`.
- `Location`.
- `Strict-Transport-Security` on HTTPS if required by policy.
- `X-Content-Type-Options`.
- CORS headers.
- Request/correlation ID if required by contract.

Check headers on both 2xx responses and error responses depending on whether directives include `always`.

### 7.3. Status and Body

A route returning 200 with the wrong body is still a regression. Verify schema, content type, response version, and representative data. For JSON APIs, use a parser rather than brittle string greps.

### 7.4. Hop-by-Hop Headers

`Connection`, `Keep-Alive`, `Transfer-Encoding`, and related headers follow hop-by-hop semantics. Never blindly forward client-supplied hop-by-hop headers. For WebSocket, configure `Upgrade`/`Connection` properly; test the 101 handshake and reconnect behavior.

## 8. Testing TLS/HTTPS

### 8.1. Certificates and SNI

For every hostname:

- Certificate includes matching SANs.
- Chain is complete.
- Certificate is valid and unexpired.
- SNI selects the right certificate.
- TLS protocols/ciphers conform to policy.
- HTTP redirects to HTTPS preserving host/path/query as required.

Inspect using:

```bash
openssl s_client -connect 127.0.0.1:18444 \
  -servername app.test -showcerts </dev/null
```

### 8.2. Client Verification

Use curl with the right trust CA:

```bash
curl --cacert ./test-ca.pem \
  --resolve app.test:18444:127.0.0.1 \
  https://app.test:18444/health
```

Never use `-k` to declare TLS acceptance criteria passed. `-k` skips certificate verification and is useful only when diagnosing self-signed lab endpoints.

### 8.3. Upstream TLS

If Nginx proxies to HTTPS backends, verify `proxy_ssl_verify` is enabled per policy, trusted CA is accurate, `proxy_ssl_server_name` and `proxy_ssl_name` match, backend certificates carry valid SANs, expiry/chains are valid, and mTLS client cert/key are valid if required.

### 8.4. Negative TLS Tests

In staging, test wrong-hostname certificates, missing intermediates, and untrusted CAs. Upstream connections must fail per policy; never weaken verification just to make tests pass.

## 9. Testing Access Control and Security

### 9.1. Permission Matrix

| Request | Expected outcome |
|---|---|
| Public route, no auth | Allowed |
| Private route, no auth | 401/403 per contract |
| Private route, valid credentials | Allowed |
| Invalid/expired credentials | 401 |
| Insufficiently privileged user | 403 |
| Disallowed method | 405/403 per policy |
| Untrusted host | Rejected/default route |

Distinguish authentication (verifying identity) from authorization (checking permissions). Nginx access controls do not replace business authorization checks in the backend.

### 9.2. Allow/Deny and Internal Locations

Test IP allowlists/denylists from both allowed and disallowed sources. When using `internal`, direct client calls to that URI must be denied while legitimate internal redirects/subrequests succeed.

### 9.3. Forwarded Client IP

If Nginx sits behind a load balancer, verify client IP recovery works only from trusted proxies. Test sending a forged `X-Forwarded-For` from a direct client; it must not alter IP/identity policy.

### 9.4. Rate Limiting

Test below rate, at threshold, above rate, bursts, multiple clients/IPs, multiple users behind NAT, missing or invalid keys, and HTTP 429 per policy.

Never rely solely on a sequential curl loop as proof of concurrency or fairness.

### 9.5. Security Headers and File Exposure

Verify required headers, directory listings, dotfiles, backup files, `.env`, source maps, and config files. Confirm sensitive paths cannot be served by static locations.

## 10. Testing Upstreams, Timeouts, and Retries

### 10.1. Healthy Backends

Confirm requests reach the right upstreams and match response contracts. When load-balancing multiple servers, verify distribution matches the algorithm over a large enough sample without assuming strict 1:1 round-robin in every scenario.

### 10.2. Unavailable Backends

Simulate connection refused/reset. Verify 502, `upstream_addr`/`status`, and failover behavior.

### 10.3. Slow Backends

Separate slow connect, slow headers, and slow body tests. Verify `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` according to their exact semantics.

### 10.4. Retries

Verify retry conditions, attempt counts, and total retry duration. Confirm switching upstreams only happens before response sending starts to the client. Test GET and side-effecting operations separately; verify application idempotency keys when retries are permitted.

### 10.5. Client Aborts

Use a client timeout shorter than backend processing to simulate aborts. Verify Nginx logs status 499 and observe whether the backend aborts or continues work. Do not automatically blame 499s on the backend.

## 11. Testing Caching and Static Content

### 11.1. Cache HIT/MISS

Send an initial request to trigger MISS, then repeat to verify HIT if policy allows. Inspect `Cache-Control`, `Age`, or logged cache status variables depending on config.

### 11.2. Cache Keys and User Isolation

If responses depend on `Authorization`, `Cookie`, `Host`, language, or query, test cache key/`Vary` policies so users never receive another user's content. Never cache private responses merely because the backend returned 200.

### 11.3. Bypass and No-Cache

Test bypass/no-cache conditions, requests with `Authorization`, cookies, varying queries, and `Set-Cookie` responses. Confirm the cache does not store sensitive responses inadvertently.

### 11.4. TTL and Invalidation

Test content before/after TTL expiry, purge/invalidation if configured, and behavior when the backend is unavailable. When using stale cache, verify stale policies fit data requirements.

### 11.5. Static Content

Test MIME types, cache headers, gzip/brotli if enabled, `ETag`/`Last-Modified`, conditional GETs, and 404s. Verify `alias`/`root` cannot expose files outside the document root.

## 12. Testing Performance and Capacity

### 12.1. Comparing Against Baseline

Run identical test profiles before and after edits: same Nginx version/resource limits, client/concurrency counts, request mix/payloads, backend dataset, warm/cold cache state, duration, and network path.

Compare p50/p95/p99, throughput, 4xx/5xx, connection errors, CPU/memory, and backend saturation.

### 12.2. Setting Thresholds from SLOs

Example criteria:

- API p95 latency under 300 ms at concurrency 50.
- 5xx under 0.1% within test window.
- No 502/504 increase over baseline beyond allowed budget.
- Nginx CPU under 70% at target load.
- No growing connection queues or memory leaks during soak tests.

These numbers are examples only. Use real service SLOs and capacity limits; never apply generic numbers to every endpoint.

### 12.3. Burst and Soak Testing

Burst tests evaluate resilience to sudden traffic spikes. Soak tests run long enough to expose file descriptor leaks, memory growth, log disk growth, cache growth, or leaked connections.

### 12.4. Tools

Use `k6`, `wrk`, `vegeta`, or `hey` to generate load, and Prometheus/Grafana or existing metrics platforms to observe. Keep load bounded within test environments and save commands/profiles for reproducibility.

## 13. Testing Logging and Observability

### 13.1. Access Logs

Verify request ID, host, normalized URI, method, status, `request_time`, and upstream fields against the schema. For JSON logs, parse every line with a JSON parser.

### 13.2. Error Logs

Trigger an intentional upstream failure and confirm error logs capture enough detail for diagnostics. Restore operational log levels after testing.

### 13.3. Never Log Secrets

Send test requests with fake query tokens and fixture cookies; verify those values never appear in access/error logs or CI artifacts.

### 13.4. Log Rotation

Rotate logs in a test environment, send the reopen signal to the exact Nginx instance, and verify new records land in the new file. Confirm log collectors do not mis-merge multiline records or drop events.

### 13.5. Correlation

Send a request through Nginx to the backend and confirm the same request ID appears in both the access log and backend log. Never use request IDs as identity or authorization keys.

## 14. Testing Candidate Configs in an Isolated Environment

### 14.1. Why an Isolated Instance Is Needed

Running `nginx -t` on a candidate config and immediately reloading production leaves route/upstream runtime behavior untested. Start an isolated candidate Nginx with:

- Loopback port distinct from production.
- Dedicated PID file.
- Dedicated error/access logs.
- Dedicated config path and prefix.
- Dedicated backend fixture or staging backend.
- Test certificates containing no production secrets.

### 14.2. Workflow

1. Save current config revision and baseline tests.
2. Prepare candidate config in workspace/release directory.
3. Review diff and include graph.
4. Run `nginx -t` with exact binary/config/prefix.
5. Launch candidate on a lab port.
6. Run functional, negative, and security regression tests.
7. Run performance tests if changes affect performance.
8. Archive test report and config revision.
9. Promote candidate only when all mandatory gates PASS.

### 14.3. Never Share PIDs/Listeners

If candidate and production share PID paths or listen ports, tests can affect the live instance or fail on port conflicts. Isolate all resource paths and ports completely.

### 14.4. Versions and Modules Must Match

Candidates must run the same Nginx version/compiled modules as production unless explicitly testing a version upgrade. Configs using newer directives can pass on a dev machine yet fail on the production binary.

Check:

```bash
nginx -V
```

Compare version, configure arguments, and dynamic modules. For containers, pin exact image digests or versions in test reports; `latest` tags are not reproducible.

## 15. Lab: Regression Suite for Virtual Hosts, Locations, and Reverse Proxy

This lab launches a standalone Nginx and a Python backend fixture. The test suite uses `curl` and `jq` to assert statuses, bodies, headers, URI mapping, and forwarded metadata. All listeners bind strictly to loopback.

**Requirements:** Linux lab with Nginx, Python 3, curl, jq, and Bash. Use Nginx port 18084 and backend port 19091. Lab files reside in `/tmp/nginx-regression-lab`. Never reuse PIDs, configs, ports, or log paths of production Nginx.

### 15.1. Creating Directories and Static Fixture

```bash
mkdir -p /tmp/nginx-regression-lab/logs
mkdir -p /tmp/nginx-regression-lab/www/assets
printf 'asset-fixture-v1\n' > /tmp/nginx-regression-lab/www/assets/app.txt
```

### 15.2. Creating the Python Backend

Save `/tmp/nginx-regression-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlsplit(self.path)
        body = json.dumps({
            "method": self.command,
            "path": parsed.path,
            "query": parsed.query,
            "host": self.headers.get("Host", ""),
            "forwarded_proto": self.headers.get("X-Forwarded-Proto", ""),
            "request_id": self.headers.get("X-Request-ID", "")
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Do not write query strings or credentials to backend logs.
        print("backend method=%s path=%s" %
              (self.command, urlsplit(self.path).path), flush=True)

ThreadingHTTPServer(("127.0.0.1", 19091), Handler).serve_forever()
```

The backend echoes method/path/query and selected headers to test the proxy contract. It omits query strings from server logs.

### 15.3. Running the Backend

Open a separate terminal:

```bash
python3 /tmp/nginx-regression-lab/backend.py
```

Keep the terminal open throughout the lab.

### 15.4. Creating the Nginx Candidate Config

Save `/tmp/nginx-regression-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-regression-lab/nginx.pid;
error_log /tmp/nginx-regression-lab/logs/error.log notice;

events {
    worker_connections 256;
}

http {
    log_format regression
        'time="$time_iso8601" host="$host" uri="$uri" '
        'status=$status request_time=$request_time '
        'upstream="$upstream_addr" upstream_status="$upstream_status"';

    access_log /tmp/nginx-regression-lab/logs/access.log regression;

    upstream app_backend {
        server 127.0.0.1:19091;
    }

    server {
        listen 127.0.0.1:18084 default_server;
        server_name _;
        return 404;
    }

    server {
        listen 127.0.0.1:18084;
        server_name app.test;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location ^~ /assets/ {
            alias /tmp/nginx-regression-lab/www/assets/;
            add_header Cache-Control "public, max-age=3600" always;
        }

        location ^~ /private/ {
            return 403;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }

        location / {
            default_type text/plain;
            return 200 "nginx-regression-lab\n";
        }
    }
}
```

The configuration includes a default virtual host, app virtual host, exact health location, static prefix, private prefix, and API reverse proxy. `proxy_pass` has no URI suffix, so the backend receives the URI with the `/api/` prefix intact.

### 15.5. Checking the Candidate Config

```bash
nginx -t \
  -c /tmp/nginx-regression-lab/nginx.conf \
  -p /tmp/nginx-regression-lab/
```

Proceed only when exit code is 0. On errors, read the lab error log and fix the candidate config.

### 15.6. Starting Candidate Nginx

```bash
nginx \
  -c /tmp/nginx-regression-lab/nginx.conf \
  -p /tmp/nginx-regression-lab/
```

Verify the PID file lives in the lab directory and port 18084 is used solely by this instance.

### 15.7. Creating the Regression Test Script

Save `/tmp/nginx-regression-lab/test.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

BASE="http://127.0.0.1:18084"
WORK="/tmp/nginx-regression-lab"
BODY="$WORK/response.body"
HEADERS="$WORK/response.headers"

fail() {
  printf 'FAIL: %s\n' "$1" >&2
  exit 1
}

request() {
  local path="$1"
  curl -sS -D "$HEADERS" -o "$BODY" \
    -w '%{http_code}' \
    -H 'Host: app.test' \
    "$BASE$path"
}

assert_status() {
  local expected="$1"
  local path="$2"
  local actual
  actual="$(request "$path")" || fail "curl failed for $path"

  if [[ "$actual" != "$expected" ]]; then
    fail "$path expected HTTP $expected, got $actual"
  fi
  printf 'PASS status %s %s\n' "$expected" "$path"
}

assert_body_contains() {
  local expected="$1"
  grep -Fq "$expected" "$BODY" || fail "body missing: $expected"
}

assert_header_contains() {
  local expected="$1"
  grep -Fqi "$expected" "$HEADERS" || fail "header missing: $expected"
}

assert_status 200 /health
assert_body_contains "ok"

assert_status 200 /assets/app.txt
assert_body_contains "asset-fixture-v1"
assert_header_contains "Cache-Control: public, max-age=3600"

assert_status 403 /private/report

assert_status 200 /
assert_body_contains "nginx-regression-lab"

API_BODY="$(curl -sS -H 'Host: app.test' \
  "$BASE/api/echo?case=regression")"

printf '%s' "$API_BODY" | jq -e \
  '.method == "GET" and
   .path == "/api/echo" and
   .query == "case=regression" and
   .host == "app.test" and
   .forwarded_proto == "http" and
   (.request_id | length > 0)' >/dev/null ||
  fail "API proxy contract mismatch"

UNKNOWN_STATUS="$(curl -sS -o "$BODY" -w '%{http_code}' \
  -H 'Host: unknown.test' "$BASE/")"

[[ "$UNKNOWN_STATUS" == "404" ]] ||
  fail "unknown host expected HTTP 404, got $UNKNOWN_STATUS"

printf 'PASS unknown virtual host rejected\n'
printf 'ALL REGRESSION TESTS PASSED\n'
```

Grant execute permissions:

```bash
chmod +x /tmp/nginx-regression-lab/test.sh
```

### 15.8. Running the Regression Suite

```bash
/tmp/nginx-regression-lab/test.sh
```

Expected results:

- `/health` returns 200 and body `ok`.
- Static asset returns 200 with right content and `Cache-Control`.
- `/private/report` returns 403.
- Root route returns lab content.
- `/api/echo` reaches the backend with accurate URI/query/Host/forwarded proto/request ID.
- Undeclared host returns 404 from default server.
- Ends with `ALL REGRESSION TESTS PASSED`.

### 15.9. Introducing an Intentional Change to Test Regression Detection

In the lab, try changing `proxy_pass http://app_backend;` to `proxy_pass http://app_backend/;`. Re-run the suite.

The API JSON test must fail because the backend receives the path with `/api/` stripped. Restore the original config, run `nginx -t`, reload the lab, and re-run the suite to confirm PASS.

This exercise proves a tiny slash change can alter the URI contract even while requests still return HTTP 200.

### 15.10. Inspecting Logs

```bash
tail -n 30 /tmp/nginx-regression-lab/logs/access.log
tail -n 30 /tmp/nginx-regression-lab/logs/error.log
```

Cross-check host, URI, status, upstream address, and timing. Confirm API requests show an upstream while `/health` and static assets use no upstream.

### 15.11. Stopping the Lab

```bash
nginx -s quit \
  -c /tmp/nginx-regression-lab/nginx.conf \
  -p /tmp/nginx-regression-lab/
```

Stop the Python backend in its separate terminal. Confirm lab processes have exited before deleting directories. Never use the default stop command on production Nginx.

## 16. Pre- and Post-Rollout Acceptance Gates

### 16.1. Pre-Rollout Gates

Promote a candidate only when:

- Config test PASSES using the exact Nginx binary/version.
- Config diff is reviewed.
- Mandatory regression suite PASSES.
- Negative/security tests PASS.
- TLS/chain/SNI PASS if changes touch HTTPS.
- Upstream/timeout/retry tests PASS if changes touch proxy behavior.
- Performance stays within allowed regression bounds.
- Logs/metrics provide sufficient observability.
- Rollback artifact/config is ready.

### 16.2. Canary or Staged Rollout

Where possible, shift traffic incrementally. At each step watch 2xx/4xx/5xx per route and version, 502/503/504, p95/p99 latency, upstream connect/read errors, CPU/memory/connection counts, business success metrics, and log ingestion delay/drops.

Halt traffic shifting immediately if any mandatory criterion fails. Roll back per the prepared runbook.

### 16.3. Post-Rollout Gates

Test live endpoints through DNS/load balancer, not just loopback. Verify certificate serials, response headers, backend versions, request IDs, and metrics. Observe long enough to cover key traffic patterns and cache warm-up.

### 16.4. When to Roll Back?

Roll back when critical routes return wrong status/body, untrusted hosts reach internal endpoints, TLS verification/hostname/chain fails, 5xx or latency breaches SLOs, rate limits/access controls are bypassed or severely block valid users, caching leaks data across users, logs miss key fields or expose secrets, or Nginx reload/config state is indeterminate.

Do not wait for every dashboard to refresh if a severe security regression is detected.

## 17. Managing Test Suites and Avoiding Flaky Tests

### 17.1. Independent and Deterministic Tests

Tests should yield stable results against controlled fixtures. Avoid depending on the Internet, public DNS, production CAs, or shared backends unnecessarily.

Use `.test` hostnames, loopback listeners, deterministic data, and explicit cleanup.

### 17.2. Order Independence

Each test should set up its own state or reset fixtures. If a cache test depends on a prior request, explicitly document warm-up. For rate-limit tests, use dedicated zones/keys or reset state between cases.

### 17.3. Isolating Dynamic Fields

Request IDs, timestamps, upstream ephemeral ports, and latencies vary across runs. Never compare full logs byte-for-byte. Parse logs and assert contract fields while ignoring dynamic fields or checking numeric ranges.

### 17.4. Retries Must Not Mask Failures

Failover tests must verify both the first attempt and subsequent attempts. Asserting only the final 200 status can hide a broken primary backend behind a healthy backup.

### 17.5. Risk-Based Prioritization

Prioritize deeper coverage for public/private boundaries, TLS termination and upstream TLS, rewrite/location precedence, identity/forwarded headers, cache keys and authenticated responses, retries of side-effecting requests, rate limits/trusted IPs, and listener/worker/timeout/connection changes.

## 18. Troubleshooting Failed Regression Tests

| Symptom | Possible cause | How to check |
|---|---|---|
| `nginx -t` fails | Syntax/context/module/file permissions | Error output, `nginx -V`, file paths |
| `nginx -t` passes yet wrong route | Location precedence or server selection | Host header, `nginx -T`, test matrix |
| API returns 200 yet wrong backend path | `proxy_pass` URI suffix/rewrite | Backend echo path, slash semantics |
| Unknown host enters app | Misconfigured default server/listen | Test unknown Host on each listen socket |
| TLS wrong certificate | SNI/`server_name` or cert path | `openssl s_client` with `-servername` |
| Upstream TLS verify fails | Wrong CA/SAN/SNI | `proxy_ssl_name`, trusted CA, upstream cert |
| Unexpected 403 | allow/deny/auth/location match | Matched location, source IP, auth outcome |
| Private path exposed publicly | Prefix/regex location or static alias | Test encoded paths, location precedence |
| Missing header | `proxy_set_header`/`add_header` context or inheritance | Capture response, backend echo |
| Altered query/path | `rewrite` or `proxy_pass` URI | Echo backend path/query |
| Status passes yet body wrong | Asserting status only | Parse JSON/schema and fixture values |
| Cache test leaks another user's data | Cache key/`Authorization`/Cookie policy | Test two identities and cache HIT |
| Flaky rate-limit test | Shared key, burst, NAT, or unreset state | Use isolated key, reset lab |
| 502/504 spike post-deploy | Backend, timeouts, retries, or capacity | Upstream variables/error logs |
| Unstable perf tests | Differing load generator/resources/cache | Standardize test profile and baseline |
| Log parser fails | JSON escaping/schema/trailing comma | Parse each line with JSON parser |
| CI output exposes configs | Printing full `nginx -T` or secrets | Redact/restrict artifact access |
| Candidate occupies production port | Unisolated listener/PID | Use dedicated ports, PIDs, prefix, and logs |
| Error persists after rollback | Other instances/configs not reverted | Inspect all replicas and active configs |
| Flaky tests from DNS | Using public hostnames or unstable resolvers | `--resolve`/hosts fixtures and loopback |

### 18.1. Minimum Evidence to Collect

When a test fails, save test ID/request, expected/actual status, redacted headers and body, Nginx version/config revision, access/error log entries matching request ID, backend log and upstream timing, timestamp/environment/fixture version.

Never paste private keys, tokens, cookies, or full environment dumps into bug reports.

### 18.2. Verifying Which Instance Is Under Test

A common mistake is sending test requests to a different instance than the one reloaded. Check listener/PID/config path, container name, port mapping, and version markers. Never treat a `reload` exit code 0 as proof that the live endpoint is serving the new configuration.

## 19. Applied Exercises with Answers

### Exercise 1. Syntax Validation

Does passing `nginx -t` prove requests to `/api/orders` reach the right backend?

**Answer:** No. It validates configuration and files Nginx must open; integration tests sending requests and verifying received backend URI/headers are required.

### Exercise 2. Acceptance Criteria

Is "the API must work fast" specific enough?

**Answer:** No. You must specify routes, load/concurrency, latency percentiles, error rate, and test window.

### Exercise 3. Default Server

Why test an undeclared `Host`?

**Answer:** To confirm requests matching no virtual host do not accidentally enter applications or internal endpoints.

### Exercise 4. Location Precedence

Can adding a regex location alter an existing prefix route?

**Answer:** Yes. Regexes evaluate in declaration order unless a `^~` prefix blocks regex evaluation; test overlapping routes.

### Exercise 5. proxy_pass Slash

Why can changing `proxy_pass` from `http://backend` to `http://backend/` break an API?

**Answer:** The URI suffix `/` replaces the matched location prefix before forwarding upstream, changing the path the backend receives.

### Exercise 6. Status and Body

Is asserting HTTP 200 enough to validate a response contract?

**Answer:** No. You must check `Content-Type`, body/schema, headers, and representative fields.

### Exercise 7. SNI

What errors can be missed when calling HTTPS by raw IP without sending SNI?

**Answer:** You fail to test the right hostname's certificate/vhost. Explicitly use hostnames and SNI.

### Exercise 8. TLS Verify

Can `curl -k` mark a TLS verification test PASS?

**Answer:** No. `-k` skips certificate verification. Use proper CA trust and hostname verification.

### Exercise 9. Forwarded Headers

A client sends a self-crafted `X-Forwarded-For`. What must the test verify?

**Answer:** Only trusted proxies may supply client IPs; client-sent headers must not spoof IP/identity.

### Exercise 10. Cache Isolation

Two users hit the same URL with private content. What must be tested?

**Answer:** Test cache keys and bypass rules on `Authorization`/cookies; guarantee one user's response is never returned to another.

### Exercise 11. Retries

Is checking only the final 200 status sufficient for a failover test?

**Answer:** No. Verify upstream attempts, primary failure, backup selection, and absence of duplicate side effects.

### Exercise 12. Performance

Is comparing pre/post-deploy p95 valid if concurrency and cache state differed?

**Answer:** No. Standardize workload, dataset, cache state, resources, and duration.

### Exercise 13. Regression Scope

Can changing `real_ip_header` affect rate limiting?

**Answer:** Yes. If rate-limit keys use `$binary_remote_addr`, altering Real IP processing changes keys and client grouping.

### Exercise 14. Candidate Configs

Why does a candidate Nginx need its own PID and port?

**Answer:** To avoid signaling the production master or colliding on listeners while running integration tests.

### Exercise 15. Log Schemas

Should access logs be compared byte-for-byte across two test runs?

**Answer:** No, if dynamic timestamps/request IDs/latencies are present. Parse and assert contract fields while ignoring or normalizing dynamic values.

### Exercise 16. Security Gates

If a private path is publicly reachable while every API test passes, can the release be promoted?

**Answer:** No. A mandatory security acceptance criterion must block rollout.

### Exercise 17. Post-Deploy

After reload, why test through public DNS/load balancer?

**Answer:** To verify real-world routing, certificates, proxy chains, and endpoints; loopback checks do not prove the full production path works.

### Exercise 18. Rollbacks

Is rolling back the config file without verifying every Nginx replica loaded the old version enough?

**Answer:** No. Verify active config/version on each replica and send verification requests post-rollback.

## 20. Acceptance and Regression Checklist

### Before Editing

- [ ] Recorded Nginx version, image digest, and modules.
- [ ] Saved current config revision/checksum.
- [ ] Identified affected hosts, paths, methods, upstreams, and policies.
- [ ] Captured baseline status, latency, error rate, and TLS metadata.
- [ ] Built risk-based regression matrix.
- [ ] Defined expected status/headers/body and evidence per test.

### Configuration Checks

- [ ] Ran `nginx -t` with exact binary/config/prefix.
- [ ] Reviewed `nginx -T` in a protected environment.
- [ ] Checked includes, contexts, inheritance, and duplicate listeners.
- [ ] Reviewed default server and virtual hosts.
- [ ] Reviewed exact/prefix/regex location precedence.
- [ ] Reviewed `proxy_pass` URI/rewrite semantics.
- [ ] Checked certificate/key paths and upstream trust.
- [ ] Checked access control, rate limits, caching, and logging.

### Functional/Security Regression

- [ ] Tested primary hostname, aliases, and unknown Host.
- [ ] Tested paths with/without trailing slashes and overlapping routes.
- [ ] Tested methods and OPTIONS per contract.
- [ ] Verified backend receives expected URI/query/Host/forwarded headers.
- [ ] Tested status, body, response headers, and `Content-Type`.
- [ ] Tested public/private paths, auth, and IP allow/deny.
- [ ] Tested path traversal/encoded paths on sensitive routes.
- [ ] Tested rate limiting, cache isolation, and cache bypass.
- [ ] Tested healthy/unavailable/slow/reset/retry upstreams.
- [ ] Tested TLS SAN, chain, SNI, and upstream certificate verification.
- [ ] Tested request ID, access/error logs, and secret redaction.

### Performance and Rollout

- [ ] Before/after test profiles used identical workloads.
- [ ] Compared p50/p95/p99, throughput, and 5xx.
- [ ] Assessed CPU, memory, connections, and backend saturation.
- [ ] Candidate tested on isolated instance/port/PID/logs.
- [ ] All mandatory acceptance gates PASS.
- [ ] Known-good rollback artifact/config ready.
- [ ] Canary/staged rollout has explicit abort thresholds.
- [ ] Post-rollout tested via DNS/load balancer and verified on all replicas.
- [ ] Monitored metrics/logs long enough after the change.

## 21. Summary

An Nginx change should be accepted only after required behavior has been expressed as measurable criteria and verified with live requests. **nginx -t** is a mandatory syntax and file-open check, yet does not prove virtual hosts, locations, `proxy_pass`, backends, TLS, or access policies work. Combine config reviews, integration tests, end-to-end tests, security tests, and performance tests proportionate to impact scope.

A regression matrix should cover host/path/method, URI mapping, forwarded headers, response contracts, TLS/SNI, access control, caching, timeouts/retries, and logging. Test happy paths, denied flows, boundaries, and failures. When testing upstream retries, verify attempts and side effects; when testing caching, verify user isolation; when testing TLS, never skip certificate verification.

Before rollout, run candidate configs in an isolated instance with its own port/PID/logs and matching production version/modules. Promote only when mandatory acceptance gates PASS and rollback artifacts are ready. After reload, verify live endpoints along the real path and check every replica, metrics, and logs. Test reports must preserve enough evidence for reproducibility without containing secrets or sensitive data.

## References

- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html)
- [NGINX — Command-line parameters](https://nginx.org/en/docs/switches.html)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — Configuring HTTPS Servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Test::Nginx — OpenResty test framework](https://github.com/openresty/test-nginx)
- [curl — Command line tool and library](https://curl.se/docs/)
- [jq — Command-line JSON processor](https://jqlang.org/manual/)
