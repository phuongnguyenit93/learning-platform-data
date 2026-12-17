# Nginx Behavior When Part or All of an Upstream Group Stops Working

## 1. A Running Reverse Proxy Does Not Mean the Application Is Available

Suppose Nginx exposes an API at `https://api.example.test` and forwards requests to two application replicas:

~~~nginx
# Place this block inside the http context.
upstream api_pool {
    server 10.42.0.11:8080;
    server 10.42.0.12:8080;
}

server {
    listen 8088;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

When **API-A** stops working while **API-B** continues serving, Nginx has an opportunity to send requests to API-B. However, the outcome depends on the error type, when the failure is detected, retry settings, and how much request data has already been sent.

When **both API-A and API-B** fail to serve, Nginx can keep listening on the public port, return a static page, or report Nginx's own status. That does not mean the `/api/` endpoint is working: no suitable backend remains to process business logic.

In the **NETWORK_PROXY_NGINX** module, this is foundational knowledge for deploying reverse proxies, virtual hosts, upstreams, load balancing, TLS/HTTPS, WebSocket, gRPC, caching, rate limiting, logging, and troubleshooting across multiple backends.

**After this lesson**, learners will be able to:

1. Distinguish losing part of an upstream group from losing the entire group.
2. Explain passive failure detection via `max_fails` and `fail_timeout`.
3. Predict when `proxy_next_upstream` can try another backend and when it cannot.
4. Distinguish scenarios typically producing 502, 503, 504, and application-returned error responses.
5. Design tests for each state, inspect `$upstream_addr`/`$upstream_status`, and protect business operations from unsafe retries.

## 2. Four States of an Upstream Group

An `upstream` is **a pool of candidate backends**. It is not a self-healing server that fixes every bug. With two members A and B:

| State | Example | Observable behavior |
| --- | --- | --- |
| **Both healthy** | A and B accept connections and handle routes | Requests are distributed per algorithm and capacity |
| **One member failing** | A is unreachable, B is healthy | Initial requests may error or slow down; requests may try B if conditions permit |
| **All members failing** | Neither A nor B can process requests | Requests needing upstream fail; Nginx returns gateway errors or a configured fallback |
| **Member recovering** | A starts serving again | Nginx may return A to backend selection after error evaluation, though new requests still need verification |

**Note:** "stopped working" must be specified precisely. A backend may:

- Be completely shut down, causing refused connections.
- Lack network reachability, causing connection timeouts.
- Accept connections yet fail to send responses on time.
- Intentionally return HTTP `503 Service Unavailable`.
- Return `200 OK` for one route while its database dependency is broken.
- Fail on one API endpoint while other endpoints still work.

Nginx does not automatically know all these business states. Most standard HTTP upstream failover observes **communication errors and configured HTTP conditions**, rather than auditing full application health.

### Conceptual Processing Flow

~~~mermaid
flowchart TD
    C["Client requests /api/..."] --> N["Nginx selects location and upstream"]
    N --> P{"Suitable backend available?"}
    P -->|"Yes"| B["Try one backend"]
    P -->|"No"| E["Cannot proxy; gateway error / fallback"]
    B --> R{"Backend outcome"}
    R -->|"Valid response"| S["Forward response to client"]
    R -->|"Connect/timeout error or retry-configured status"| T{"Retry still permitted?"}
    T -->|"Yes"| B2["Try another backend"]
    T -->|"No"| F["Return final error outcome"]
    B2 --> R2{"Next outcome"}
    R2 -->|"Success"| S
    R2 -->|"Still failing"| F
~~~

This diagram simplifies execution phases. In practice, request bodies, sent response headers, timeouts, HTTP methods, retry counts, and backend selection state all affect whether switching to another member is possible.

## 3. When Only Part of an Upstream Stops Working

### 3.1. Example: Two Backends, One Shut Down

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080;
    server 10.42.0.12:8080;
}
~~~

Suppose A (`10.42.0.11`) stops its application process while B (`10.42.0.12`) serves normally. If Nginx picks A for the next request, connecting to A can be refused. Depending on `proxy_next_upstream` and request constraints, Nginx can try B.

Client observations can vary:

| Scenario | Possible outcome |
| --- | --- |
| Picked B immediately | Request may succeed without A's delay |
| Picked A, retryable error, then picked B | Client may still get 200, with higher response latency |
| Picked A, retry blocked or no candidate left | Client may receive 502/504 |
| Backend A returned an app status outside retry policy | Nginx usually forwards A's response instead of switching to B |

Therefore, **"one healthy backend remains" does not mean "clients will never see errors."** Nor can you look solely at 200 response rates and conclude no backend had an outage.

### 3.2. Passive Failure and Evaluation Timing

Nginx normally does not know A died the exact instant process A stops. Some requests must try A and fail before **passive failure detection** gains evidence.

This has two consequences:

1. The first request or requests during transition can experience timeouts or failed connections.
2. Once a backend recovers, Nginx may wait through evaluation windows and subsequent requests to confirm the backend actually works again.

The impact also depends on load-balancing algorithm, worker count, whether the upstream uses a shared `zone`, retry config, and other members' states.

## 4. `max_fails` and `fail_timeout`: Passive Failure Evaluation

A common configuration:

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 max_fails=2 fail_timeout=10s;
}
~~~

Meaning of the two parameters:

| Parameter | Meaning |
| --- | --- |
| `max_fails=2` | Number of unsuccessful attempts permitted within `fail_timeout` before judging the backend unavailable |
| `fail_timeout=10s` | Time window for counting unsuccessful attempts and duration the backend is deemed unavailable after crossing the threshold |

This is **not** a promise that "every 10 seconds Nginx actively calls a health check twice." Nginx relies on real requests and failure conditions the HTTP upstream module treats as unsuccessful.

### 4.1. Does Every Bad HTTP Status Count as a Failure?

No. Distinguish **a business-level error response** from **an unsuccessful attempt for upstream evaluation**.

Under HTTP upstream mechanics:

- `error`, `timeout`, and `invalid_header` are key failure types; they count as unsuccessful attempts per Nginx rules.
- Statuses such as `http_500`, `http_502`, `http_503`, `http_504`, and `http_429` participate in unsuccessful attempts when listed in the corresponding `proxy_next_upstream` policy.
- `http_403` and `http_404` are never used to judge a backend dead under those unsuccessful-attempt rules.

For example, an app returns 404 when a user looks up a nonexistent order: that is no reason to remove the backend from the pool. If a system marks backends "broken" on every 4xx, it will misinterpret normal API responses.

### 4.2. Upstream with Only One Backend

~~~nginx
upstream single_api {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
}
~~~

With a **single-server upstream**, Nginx applies special handling: `max_fails` and `fail_timeout` are ignored and that server is not marked unavailable in the usual way. There is no second backend to fail over to, so this configuration **provides no high availability**.

To shift traffic when one backend loses connectivity, you first need multiple backends genuinely capable of serving the same workload, or an appropriate fallback plan.

### 4.3. Multiple Workers and Shared State

~~~nginx
upstream api_pool {
    zone api_pool 64k;
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 max_fails=2 fail_timeout=10s;
}
~~~

`zone` allocates a shared memory zone so workers share upstream configuration and runtime state. This helps multiple workers observe consistent member status; exact availability details depend on Nginx version and configuration.

Do not guess exact failing request counts from `max_fails` alone without knowing worker count, load-balancing algorithm, and actual shared-zone state.

### 4.4. What These Parameters Do Not Solve

They do not automatically:

- Call `GET /ready` every few seconds.
- Check database connections, queues, or business dependencies.
- Verify the backend deployed the right API version.
- Detect responses returning 200 with corrupt data.
- Prevent a POST request from running twice if a client or proxy retries.

Standard Nginx Open Source relies primarily on **passive checking** in HTTP upstreams. Active health checking requires specific editions/products/modules or external monitoring/orchestration systems; never assume an arbitrary health-check directive exists in every Nginx build.

## 5. `proxy_next_upstream`: When to Switch to Another Backend?

This directive defines **conditions under which Nginx may try the next upstream** when the current attempt encounters trouble.

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_connect_timeout 2s;
    proxy_send_timeout 15s;
    proxy_read_timeout 15s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
~~~

In the configuration above:

- `error`: certain errors connecting, sending the request, or reading upstream responses can permit moving to another server.
- `timeout`: corresponding upstream communication timeouts can permit retries.
- `http_502 http_503 http_504`: when a backend returns these HTTP statuses, Nginx can treat them as conditions to try another backend.
- `proxy_next_upstream_tries 2;`: caps total upstream connection attempts for this request at two rather than retrying endlessly.
- `proxy_next_upstream_timeout 5s;`: caps the time window spent trying upstreams under this mechanism.

This is **not** a guarantee that total request time always stays below 5 seconds: reading client requests, sending responses back to clients, or other timeout behaviors affect overall duration.

### 5.1. Distinguishing Transport Errors from Business Responses

| Outcome on first backend | Can example config retry? | Comment |
| --- | --- | --- |
| Cannot connect | Possible | Depends on whether request still allows forwarding |
| Connect or upstream read timed out | Possible | Bounded by timeout, attempt limit, and sent state |
| Backend returns HTTP 502 | Possible | Because `http_502` is listed |
| Backend returns HTTP 503 | Possible | Because `http_503` is listed |
| Backend returns HTTP 504 | Possible | Because `http_504` is listed |
| Backend returns HTTP 500 | Not via status rule in example | `http_500` is not listed |
| Backend returns HTTP 404 | Not under example policy | Usually a route/resource outcome |
| Backend returns HTTP 409 | No | Business conflict is not an upstream error |
| Backend returns 200 with wrong data | Not auto-detected | Requires app logic checks and monitoring |

If the app returns 503 for intentional maintenance, retries help when another backend is ready. However, if **all backends** are overloaded simultaneously, retrying increases total requests backends must handle. Cap attempts, duration, and measure real load.

### 5.2. Key Constraint: Has Response Data Been Sent to the Client?

Nginx cannot silently replace a response whose body already began sending to the client with a complete response from another backend. Hence upstream retries cannot happen once client response transmission has started.

For instance, a long-lived SSE connection: the backend sent events and the client received them. If the backend dies mid-stream, the proxy cannot simply replay the start of the stream from another backend pretending continuity. You need stream reconnection at the client and application, potentially using event IDs or proper replay.

### 5.3. Avoid Amplifying Load with Uncontrolled Retries

Suppose 1,000 requests/sec arrive while both backends are slow. If every request tries twice, backends can suffer nearly 2,000 attempts in the worst case. This is an illustrative example, not an exact connection prediction for every setup.

Reliable designs combine:

- Finite retry counts and durations.
- Sensible connect/read timeouts.
- Shedding abnormal traffic before proxying.
- Monitoring backlogs, active connections, error rates, and real processing capacity.
- Backoff and circuit breakers at appropriate tiers when multiple systems retry.
- Distinguishing read requests from side-effecting requests.

## 6. When the Entire Upstream Group Becomes Unavailable

Suppose both A and B stop serving. Nginx stays up and accepts HTTP connections from clients. Then:

1. Nginx selects `location /api/`.
2. Nginx searches `api_pool` for a usable backend to try.
3. If no backend is usable or all eligible attempts fail, Nginx cannot obtain a valid application response.
4. The client receives a gateway/timeout error, or a fallback response **if explicitly configured**.

### 6.1. Observable Status Codes Can Differ

| Signal | Usually suggests |
| --- | --- |
| HTTP `502 Bad Gateway` | Backend connection refused/closed early, invalid response, or Nginx has no usable upstreams left |
| HTTP `504 Gateway Timeout` | Nginx did not receive upstream response within a wait stage's limit |
| HTTP `503 Service Unavailable` | App returned 503, or Nginx intentionally used `return 503`/other config; do not assume all dead upstreams yield 503 |
| HTTP `500 Internal Server Error` | Nginx internal error/redirect loop, or app returned 500 |
| HTTP `200 OK` from a static page | Shows only that static route works, not that the API is healthy |

**Never hardcode "one backend dead = 502, two backends dead = 503."** The same total outage can surface as 502 or 504 depending on the underlying error; an upstream can also intentionally return 503 which Nginx forwards.

In error logs, Nginx can record messages resembling:

~~~text
connect() failed (111: Connection refused) while connecting to upstream
upstream timed out (110: Connection timed out) while reading response header from upstream
no live upstreams while connecting to upstream
~~~

These are **illustrative patterns**, not logs captured from a specific host. Combine them with upstream addresses and request timings to tell whether failure occurred at connect, response read, or because no live backend remained.

### 6.2. Why Can Nginx's Own Health Endpoint Still Return 200?

~~~nginx
server {
    listen 8088;
    server_name api.example.test;

    location = /edge-health {
        return 200 "nginx-ready\n";
    }

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

When all backends are dead, `/edge-health` still returns 200 because it never touches backends. This endpoint **only checks whether the edge can answer**, not API health.

For container orchestrators or load balancers, distinguish:

- **Nginx liveness:** is the Nginx process responsive?
- **Application readiness:** are backends able to handle new requests?
- **End-to-end readiness:** does a full request traverse TLS, Nginx, upstream, app, and critical dependencies?

Liveness need not require a working database; service readiness may need to check essential dependencies. Each endpoint must accurately describe what it tests so monitoring does not receive false healthy signals.

### 6.3. Error-Page Fallback: Avoid Hiding Incidents

You can design a static fallback for read requests, such as a maintenance response:

~~~nginx
server {
    listen 8088;
    server_name api.example.test;

    location /api/ {
        proxy_intercept_errors on;
        error_page 502 503 504 = @maintenance;
        proxy_pass http://api_pool;
    }

    location @maintenance {
        default_type application/json;
        return 503 '{"code":"SERVICE_UNAVAILABLE","message":"Please try again later"}';
    }
}
~~~

This is a **response customization pattern**: clients get uniform JSON `503` in specified cases. `proxy_intercept_errors on` lets Nginx intercept certain upstream statuses via `error_page`, meaning it can also replace a JSON 503 returned by the app itself. Weigh API contracts before applying it.

Never replace 502/504 errors with `200 OK` merely to keep dashboards green. Proper HTTP statuses tell clients, monitors, and retry policies the service is temporarily unavailable.

## 7. Request Bodies, POST, and Failover Limits

A read GET request and an order-creating POST **do not share the same retry risks**.

### 7.1. GET Is Generally Safer to Retry

For read-only routes with no side effects, trying another backend can hide errors from clients. Yet in APIs with eventual consistency, two backends might return slightly different data. Thus alternative backends must **support the same route and data contract**, not merely listen on port 8080.

### 7.2. POST May Have Created Side Effects Before Connection Drop

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    C->>N: POST /api/orders
    N->>A: Forward request
    A->>A: Order written successfully
    Note over A,N: Connection drops before response reaches Nginx
    N-->>C: 502/504 or connection error
    C->>N: Client resends POST
    N->>B: Send POST again
    Note over B: Risk of creating duplicate order
~~~

Nginx cannot tell whether backend A committed a transaction from a connection error alone. Thus **a gateway error does not prove the business operation failed**.

Under Nginx HTTP proxy retry rules, non-idempotent methods like POST, LOCK, and PATCH normally do not switch to the next backend once sent upstream, unless `non_idempotent` is deliberately enabled. Never enable `non_idempotent` as a default HA trick.

Even when Nginx does not retry POST, clients, mobile SDKs, or upstream load balancers can still resend after errors. Applications should use **idempotency keys**, duplicate request checks, and unique constraints or transactions matching business requirements.

### 7.3. Once Request Body Streaming Starts

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://api_pool;
}
~~~

With `proxy_request_buffering off`, Nginx can begin sending the body to the backend before reading the entire body from the client. **Once transmitting the request body upstream begins, you cannot simply replay the request to the next backend** if that connection fails.

Even with request buffering on, retries still depend on method, whether the request was sent, response state, and `proxy_next_upstream` settings. Never treat buffering as an exactly-once guarantee.

### 7.4. Why Cannot a Streaming Response Fail Over Invisibly?

SSE, chunked responses, or long downloads hold connections open long-term. If a client received 50% of a file or 12 events before the backend died, Nginx cannot arbitrarily splice half a response from backend B to fake one continuous response.

Continuity requires protocol/application-level design:

- **Downloads:** support byte ranges if files and origins allow, so clients can request missing parts.
- **SSE:** event IDs, stream resumption, and replaying missed events.
- **WebSocket:** client reconnects and application state synchronization.
- **gRPC streaming:** retry/resume driven by APIs and status/trailers, not plain HTTP proxy retries.

## 8. A Lab Nginx Config with Clear Failover Policy

The example below illustrates an Nginx HTTP gateway in front of two equivalent backends. Both IPs are illustrative; use real test backends before practicing and do not deploy verbatim to production.

~~~nginx
# Complete reference config by context; if nginx.conf already has
# an http block, place only its inner directives inside that block.
http {
    log_format upstream_trace
        'rid=$request_id "$request" status=$status '
        'uri="$request_uri" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    upstream api_pool {
        zone api_pool 64k;
        server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
        server 10.42.0.12:8080 max_fails=2 fail_timeout=10s;
        keepalive 32;
    }

    server {
        listen 127.0.0.1:8088;
        server_name api.example.test;

        access_log /var/log/nginx/upstream-trace.log upstream_trace;
        error_log /var/log/nginx/upstream-error.log warn;

        # Only reports Nginx can reply; does not check backends.
        location = /edge-health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 2s;
            proxy_send_timeout 15s;
            proxy_read_timeout 15s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://api_pool;
        }
    }
}
~~~

Explanation of key choices:

1. **`upstream api_pool` has two backends**: if one dies, another candidate exists for Nginx to try.
2. **`zone api_pool 64k`** shares upstream info across workers; does not turn business errors into network errors.
3. **`max_fails=2 fail_timeout=10s`** establishes passive failure evaluation; does not actively call readiness endpoints.
4. **`proxy_next_upstream...`** sets conditions, attempt counts, and window for trying another backend; does not ensure every POST replays.
5. **`proxy_pass http://api_pool;` has no trailing URI**, so under standard prefix matching `/api/users` passes upstream as `/api/users`.
6. **`$upstream_addr` and `$upstream_status`** identify which backends were tried; retried requests can log multiple values.
7. **`/edge-health` returns 200 even if all backends die**: separate application readiness checks are mandatory.

`keepalive 32` sets the idle upstream connection cache per worker, not a cap of 32 total active connections. Connection reuse depends on HTTP semantics and backend support.

**Limitations of this sample:** omits public TLS, WAF, auth requirements, backend deployment mechanics, SLOs, and database redundancy. Use only as a baseline for discussion and testing in an isolated lab.

## 9. `backup` and `down`: Explicit Standby and Removal in Config

### 9.1. Backup Backends

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 backup;
}
~~~

Here B is marked as a **backup server**, normally selected when primary servers are no longer usable. It receives no regular round-robin traffic while primaries remain healthy.

Points to remember:

- Backup backends must handle the same API contract and compatible data.
- Backups need enough capacity when traffic suddenly shifts over.
- This does not replace health checks or resolve shared dependencies like databases.
- Not every load-balancing algorithm supports `backup` identically; check your Nginx version and balancing method.

Do not treat a `backup` server as a zero-downtime guarantee. When a primary fails, requests can still fail before detection and traffic shifting take effect.

### 9.2. Explicitly Marking a Server Out of Rotation

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 down;
    server 10.42.0.12:8080;
}
~~~

`down` excludes A from load-balancing selection via configuration. This is useful during maintenance, requiring controlled config edits and reloads; it **does not clear automatically** just because process A restarts.

In certain affinity strategies, `down` preserves hash slot mappings for remaining members better than deleting the line, though you must verify your algorithm and deployment behavior.

## 10. When a Backend Recovers, What Happens?

Suppose A was marked unavailable for a `fail_timeout` window, and then service A restarts.

Important points:

- Nginx does not necessarily assume A is healthy the instant process A opens a socket; backend selection still depends on upstream state and evaluation windows.
- When A is retried, the first request may succeed or fail again if A is not truly ready.
- A backend may listen on its port before loading caches, connecting to the database, or completing migrations.
- Admitting A back into traffic must tie to **readiness**, not mere liveness.
- Restarting A and immediately sending full load can spike latency and errors if the app requires warm-up.

In larger systems, let orchestrators/monitoring verify readiness and adjust membership/traffic through supported mechanisms. Nginx Open Source does not include every form of active health check and slow-start; never rely on unverified features for your running build.

## 11. Special Cases: DNS, Keepalive, Sessions, and Long-Lived Protocols

### 11.1. Backend DNS Changes

~~~nginx
upstream api_pool {
    server api-a.internal.example:8080;
    server api-b.internal.example:8080;
}
~~~

Using a DNS name does not mean Nginx updates IPs immediately when DNS records change. Resolution at reload vs. dynamic updates depends on Nginx edition, options like `resolver`/`resolve`, shared memory zones, and deployment environment.

When backends run in containers or orchestrators, confirm: do IPs change on pod restart, can the upstream group update, is Nginx holding keepalive connections to stale IPs, and does your Nginx build support the discovery mechanism used? Never assume `server api-a.internal.example` automatically tracks fresh DNS.

### 11.2. Stale Keepalive Connections

Nginx can pool idle HTTP connections to backends via upstream keepalive. If a backend restarts, an idle connection can go stale. A request reusing that stale connection can fail and trigger failover if eligible.

Do not treat a lone error right after a restart as a broken round-robin algorithm. Correlate error logs, TCP states, restart timestamps, keepalive timeouts, and whether the request retried to another backend.

### 11.3. Sessions Stored on One Backend

If the app holds sessions in A's RAM, failing over to B can log users out or return 401s. Proxy-layer failover **does not guarantee session continuity**.

Typical fixes include shared session stores, consistently verified tokens, or stateless designs. `ip_hash` only provides IP affinity—it cannot save sessions when a backend dies, a client switches IPs, or users share NAT.

### 11.4. WebSocket

WebSocket is a long-lived connection after HTTP Upgrade. When the backend holding an open WebSocket stops, Nginx does not "live-migrate" that active WebSocket to another backend with state intact. Clients generally must reconnect while apps resynchronize rooms or event streams as needed.

### 11.5. SSE and gRPC Streaming

With SSE, Nginx streams events; if upstream dies mid-response, clients need to reconnect and resume from an appropriate event ID. For gRPC streaming, account for `grpc_pass`, HTTP/2, and gRPC status/trailers, rather than assuming ordinary HTTP proxy retries recover streams.

Long-lived streams impose different requirements than short GETs: read timeouts, heartbeats, concurrent connections, replay, duplicate events, and idempotency must be designed at the application level.

### 11.6. A Healthy Backend That Does Not Support Every Route

Suppose A serves `/api/v1/` and B only serves `/api/v2/`. Putting both into one upstream shared by both routes can fail over requests to a backend **that does not recognize the route**, causing 404/405 even though the machine is healthy.

An upstream suitable for failover must contain **interchangeable backends for every request that group receives**. When capabilities differ, split upstreams by service/API version or align backend deployments.

## 12. Measurement: Which Upstreams Were Tried and What Did the Client See?

### 12.1. Which Variables Should Be Logged?

Example `log_format` at `http` level:

~~~nginx
log_format failover_trace
    'request_id=$request_id method=$request_method '
    'request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time" '
    'request_time=$request_time';
~~~

And inside HTTP `server`:

~~~nginx
access_log /var/log/nginx/failover-access.log failover_trace;
~~~

| Variable | Used to infer |
| --- | --- |
| `$status` | Final HTTP code Nginx returned to client |
| `$upstream_addr` | Upstream addresses contacted |
| `$upstream_status` | Status from upstream or outcome per corresponding attempt |
| `$upstream_connect_time` | Connect time per upstream |
| `$upstream_header_time` | Time to upstream response headers |
| `$upstream_response_time` | Time receiving upstream response |
| `$request_time` | Request handling time on Nginx |
| `$request_id` | Correlation ID to find the same request in app logs |

Upstream variables can hold **multiple values** when Nginx tries multiple servers or spans groups. Illustrative example (not live log):

~~~text
request_id=abc123 method=GET request="GET /api/users HTTP/1.1" status=200 upstream_addr="10.42.0.11:8080, 10.42.0.12:8080" upstream_status="502, 200" connect_time="0.001, 0.002" header_time="-, 0.010" response_time="0.001, 0.011" request_time=0.015
~~~

Interpretation: the request tried A, switched to B, and returned 200. **Clients may never see 502**, yet the access log reveals a failover occurred. Exact formatting and `-` placeholders depend on failure type and measurement point.

### 12.2. Measurements That Clarify Incidents

- **Final error rate:** how many client requests received 502/503/504.
- **Backend failure rate:** how many upstream attempts failed, even when the final request returned 200.
- **Response latency:** whether p50/p95/p99 climbed during failover.
- **Available backends:** from per-app monitoring/readiness, not just `/edge-health`.
- **Surviving backend load:** CPU, memory, connections, queues, DB latency.
- **Average retry count:** tracked via multi-value upstream addresses/statuses or tracing; watch for retry storms.

Never log cookies, tokens, passwords, request bodies, or sensitive data just to analyze failover.

## 13. Hands-On Verification in an Isolated Environment

### 13.1. Preparation

Suppose you have:

- Nginx at `127.0.0.1:8088`, host `api.example.test`.
- Backend A at `10.42.0.11:8080`.
- Backend B at `10.42.0.12:8080`.
- Both A and B expose `GET /api/ready` or `GET /api/whoami` to verify which backend handled the request.

Addresses are examples. Learners should set up VMs, containers, or dedicated test backends; **never stop production backends** to test failover.

### 13.2. Validate Configuration Before Running

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

If the lab Nginx uses custom `-p`/`-c` flags, pass **those exact flags** when testing. `nginx -t` only proves the config passes syntax/validation checks; it does not prove every backend is reachable. `nginx -T` prints full config potentially containing internal info—protect its output.

### 13.3. Phase A: Both Backends Running

~~~bash
curl -i --resolve api.example.test:8088:127.0.0.1 \
  http://api.example.test:8088/api/ready
~~~

Send repeated read requests in the test environment and watch `$upstream_addr` in logs. When both A and B are ready, requests distribute per algorithm, though **there is no guarantee two consecutive requests hit two different servers**.

### 13.4. Phase B: Stop Only A

Stop backend A using your test environment's service manager. Then resend GET:

~~~bash
curl -i --resolve api.example.test:8088:127.0.0.1 \
  http://api.example.test:8088/api/ready
~~~

Observe:

1. Do requests try A and retry B?
2. Does the client get 200 or 502/504?
3. Does latency jump right as A dies?
4. After a period, how often does Nginx retry A?
5. Can B handle the full load?

Compare against `proxy_next_upstream`, `proxy_next_upstream_tries`, `max_fails`, and `fail_timeout`. Never draw conclusions from a single request.

### 13.5. Phase C: Stop Both A and B

Next stop B in the lab, and send requests to `/api/ready` and `/edge-health`.

**Expected verification:** `/api/` has no backend to handle requests and returns 502/504 (or configured fallback); `/edge-health` still returns 200 if Nginx is healthy. This illustrates the boundary between edge availability and application availability.

Next restart B; wait until the backend reaches readiness and observe new requests succeeding. Finally bring A back and note when Nginx begins picking A again.

### 13.6. Phase D: Backend Returns HTTP 503 While Running

Set up a test endpoint where backend A intentionally returns `503` while B returns 200. With `proxy_next_upstream ... http_503`, observe whether Nginx fails over to B and clients only see 200.

Next test an endpoint returning a business `404`; Nginx should not equate it with "dead backend." This illustrates the difference between a data-not-found error and an incapacitated backend.

## 14. Common Troubleshooting Table

| Symptom | Possibilities to check | First step |
| --- | --- | --- |
| One backend died yet client occasionally sees 502 | Retries inapplicable to request, timeout, or candidates exhausted | Check `proxy_next_upstream`, request method, `$upstream_addr` |
| Client still sees 200 yet p99 rises | Failed connects failing over to healthy backend | Inspect multi-value upstream addresses and connect times |
| All backends dead, Nginx returns 502 | No usable upstreams / connections refused | Error log: `no live upstreams`, `connect() failed` |
| All backends slow, Nginx returns 504 | Upstream connect/read timeout | `proxy_connect_timeout`, `proxy_read_timeout`, app trace |
| Backend returns 503 yet request does not retry | `http_503` not configured, or retry no longer valid | Inspect retry policy and whether response started sending |
| POST creates duplicate orders after 504 | Client or another tier retried without idempotency | Trace via request ID / idempotency key and transactions |
| `max_fails` enabled yet no HA seen | Single-backend group or other backend lacks route | Check membership and workload equivalence |
| Backend recovered yet receives little traffic | Fail timeout, worker state, algorithm, or DNS | Check `zone`, backend readiness, upstream membership |
| API returns HTML error page instead of JSON | `proxy_intercept_errors`/`error_page` overriding response | Inspect raw app response and error-page config |
| Users lose sessions during failover | Local session on one backend | Check shared session store, tokens/consistent config |
| WebSocket/SSE drops on backend restart | Streaming connections cannot migrate invisibly | Design reconnect/replay in client and app |
| One "healthy" backend returns 404 on all v2 requests | That backend does not support the same API routes | Split upstream groups or align deployed versions |
| Nginx liveness 200 while API is dead | Health endpoint checks only edge | Add application readiness and synthetic end-to-end checks |

When troubleshooting, follow the chain: **request → virtual host/location → retry policy → backend list → per-connection results → final response → app and dependency health**. Avoid tuning `max_fails` or raising timeouts before knowing which stage fails.

## 15. Scenario Exercises and Solutions

### Exercise 1 — One Backend Fails Yet GET Succeeds

Two backends A/B sit in an upstream. A is completely stopped; B is healthy. Nginx has:

~~~nginx
location /api/ {
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
    proxy_pass http://api_pool;
}
~~~

**Question:** Why can the client still receive 200, and does 200 prove there was no outage?

**Answer:** Nginx can try A, hit an error, and then select B to receive 200 if the request remains retryable. The client sees only the final outcome, while upstream logs record both attempts. 200 does not prove every backend is healthy.

### Exercise 2 — Total Upstream Loss

Nginx still returns `200` for `/edge-health`, yet `GET /api/users` returns `502` and the error log shows `no live upstreams`.

**Question:** Where is the failure? Should the application be marked "healthy" because edge-health is green?

**Answer:** The backend group serving `/api/` has no usable candidate at that moment. The edge may be running, yet **the API fails its availability target**. Never substitute Nginx liveness for application readiness.

### Exercise 3 — Raising Retries for POST?

Backend A receives `POST /api/payments`, writes the transaction, and drops the connection before Nginx gets the response. An operator proposes enabling `non_idempotent` so it always retries on B.

**Answer:** Risk of recording duplicate transactions or double-charging. Never blindly retry POSTs. You need idempotency keys, durable transaction state, and outcome verification before deciding to retry; check client and upstream proxy retries too.

### Exercise 4 — Distinguishing Application 503 from Gateway 504

Backend A returns `503` with `Retry-After` due to maintenance; backend B returns 200. Another time, A fails to return headers within `proxy_read_timeout`.

**Analysis:** The first case is a **valid application response**, which Nginx can fail over to B if `http_503` is configured and the request qualifies; otherwise 503 passes to the client. The latter is an **upstream timeout**, leading to retry or 504 depending on config and other backends. Check `$upstream_status`, error logs, and final `Retry-After` if clients must back off.

### Exercise 5 — Backup Does Not Save the System

An upstream has primary A and backup B, yet both share one database. The database fails and both A and B return 500.

**Answer:** Backend B cannot solve a shared-dependency failure. Analyze database availability, transactions, data replication, and dependency architecture. Load balancing/failover at the proxy cannot fix system-wide outages by itself.

### Exercise 6 — Predicting Selection from Configuration

~~~nginx
upstream api_pool {
    server 10.42.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.42.0.12:8080 backup;
}
~~~

**Question:** When A is healthy, which backend usually gets requests? When A is deemed unavailable, which backend can get them?

**Answer:** A is primary and usually handles traffic while healthy; B is backup and can handle traffic when primaries are unavailable. However, if B is also dead or unready, requests still fail, and failover timing depends on failure-detecting requests and their parameters.

### Exercise 7 — Latency Spikes Without HTTP Errors

Nginx logs:

~~~text
status=200
upstream_addr="10.42.0.11:8080, 10.42.0.12:8080"
upstream_status="502, 200"
~~~

**Answer:** The request had two upstream attempts: A failed and B succeeded. Looking solely at `$status` hides a backend failure masked by failover. Alert on failed attempt counts and latency as well, not just final 5xx HTTP rates.

## 16. Deployment Principles and Conclusion

To design reliable failover, ask:

1. **Are backends truly interchangeable?** Must support the same routes, data, and authentication.
2. **How does Nginx detect failures?** Passive failures, response statuses, timeouts, or an external health check.
3. **Which candidates remain if part of the upstream fails?** How many backends, backups, and spare capacity actually exist.
4. **Can this request be retried?** Method, request body, sent response, idempotency, and side effects decide.
5. **If every backend fails, what does the client get?** 502/503/504 or deliberate fallback; never mask downtime with 200.
6. **When a backend recovers, what proves it is ready?** Not just an open TCP socket; verify readiness and dependencies.
7. **Are failures hidden by failover visible?** Multi-upstream logs, latency, retry rates, and application metrics.

Nginx can **reduce the impact of partial outages** by selecting another backend, yet cannot conjure availability when **the entire upstream loses processing capacity**. The gap between those two cases depends on failure detection, retry policies, truly equivalent backend counts, and application resource health. Only by combining clear upstream configurations, bounded retries, business idempotency, genuine readiness checks, and cross-tier observability does failover become a dependable operational mechanism.
