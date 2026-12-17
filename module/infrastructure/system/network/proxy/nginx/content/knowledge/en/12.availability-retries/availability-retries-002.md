# Distinguishing Active Health Checks from Passive Failure Detection in Nginx

In the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module, Nginx typically sits in front of a pool of backends serving web apps, APIs, or real-time applications. When a backend fails, the question is not just **"Does Nginx forward the request to another server?"** but also: **How, when, and on what evidence does Nginx detect a failing server?**

Two important mechanisms must be distinguished:

1. **Passive failure detection (passive health checking):** observes the outcomes of **real requests** Nginx forwards to backends. Connection failures, response-read timeouts, or configured error responses affect an upstream peer's availability state.
2. **Active health checking:** a checker **periodically sends probe requests** to backends, even when no user requests are arriving. Probe results are used to determine whether a backend is healthy, provided the checker integrates directly with routing decisions.

This lesson supports the module's objective: practicing Nginx as a web server and reverse proxy via virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting. The focus is on **availability and retry behavior**, not merely copying a few directives.

After this lesson, you will be able to:

- Describe the differences between active health checks and failure detection via real traffic.
- Explain `max_fails`, `fail_timeout`, the `down` state, and the limits of passive detection.
- Understand the relationship between `proxy_next_upstream`, retry counts, and how Nginx marks a peer failed.
- Know when built-in `health_check` in NGINX Plus or an equivalent module/solution applies, and avoid mistaking it for a default capability in every Nginx build.
- Design meaningful `/live` and `/ready` endpoints, avoiding confusing "open TCP port" with "application ready."
- Verify behavior using test requests, `$upstream_addr`, `$upstream_status`, error logs, and backend state.
- Analyze risks around retries, local session state, failure-detection latency, and low-traffic systems.

## 1. Nginx as a Load Balancer in Front of Multiple Backends

Suppose an application has three HTTP backends:

```mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N --> A["Backend A<br/>127.0.0.1:9001"]
    N --> B["Backend B<br/>127.0.0.1:9002"]
    N --> D["Backend C<br/>127.0.0.1:9003"]
```

A basic configuration:

```nginx
http {
    upstream app_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
```

With default Round Robin, Nginx picks a peer from `app_pool` based on the algorithm and each peer's availability state.

If backend B's process stops, Nginx may encounter errors such as:

```text
connect() failed (111: Connection refused) while connecting to upstream
```

However, if process B still accepts TCP connections and returns HTTP 503 because a database dependency failed, the story is different. **A successful TCP connection does not guarantee the application is ready.**

When a node fails, the system must decide:

- Should it try another node immediately for the current request?
- At what point should it stop selecting the failing node for new requests?
- When should it allow that node back into selection?
- If the node still returns HTTP 200 with wrong content or the system is unready, what mechanism detects it?
- If no real requests arrive for several minutes, is backend state updated?

Those questions are why we need to distinguish active and passive health checking.

## 2. Passive Detection: Detecting Failures Through Real Traffic

**Passive detection** generates no independent probe traffic. Nginx receives real requests, selects an upstream peer, and observes the outcome of communicating with that peer.

Example:

```text
T1: Client A → Nginx → Backend B → connection refused
T2: Client B → Nginx → Backend C → HTTP 200
T3: Nginx continues avoiding B for a period if B reached the failure threshold
T4: After the unavailability period, B may be retried when traffic arrives
```

The decision to temporarily mark a peer unavailable normally involves `max_fails` and `fail_timeout` on the `server` line inside `upstream`.

### 2.1. `max_fails`: Threshold of Failed Contact Attempts

```nginx
upstream app_pool {
    server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
}
```

Practical meaning: if a backend has **2 contact attempts considered failed within 10 seconds**, it can be marked temporarily unavailable by the upstream mechanism.

Do not interpret `max_fails=2` as "the backend may return at most 2 arbitrary HTTP errors." **What counts as an unsuccessful attempt** depends on the proxy mechanism and `proxy_next_upstream` configuration, not just HTTP status codes.

The typical default for `max_fails` is `1`. Setting `max_fails=0` disables failure counting under this mechanism; it should not be used as a "quick fix" when a backend is genuinely failing.

### 2.2. `fail_timeout` Has Two Roles

```nginx
server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
```

`fail_timeout=10s` is used for:

1. **Failure-recording window:** the period within which `max_fails` failures must occur.
2. **Temporary unavailability duration** after the threshold is met.

It does **not** mean "each request waits at most 10 seconds." Upstream connect/send/read timeouts are controlled by other directives such as `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout`.

If a backend fails during low traffic, the actual time before Nginx detects the failure can be **much longer** than `fail_timeout`, because passive detection requires real requests to provide evidence.

### 2.3. A Single Backend Is a Special Case

```nginx
upstream single_backend {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=10s;
}
```

For a group with only **one server**, Nginx normally does not mark that sole server unavailable via `max_fails`/`fail_timeout`; those parameters are effectively ignored for failure-marking purposes.

This makes sense at the routing level: if the sole node were removed from the group, Nginx would have no peer left to try. However, this **does not make the backend healthy**. Requests can still receive 502/504 or application errors.

To fail over to another node during an incident, you need at least one **genuinely working alternative peer** and an appropriate retry policy.

## 3. Which Events Count as Failures?

Not every non-200 HTTP status causes Nginx to treat a backend as failed.

In HTTP proxying, `proxy_next_upstream` determines the cases in which Nginx **is permitted to consider trying another upstream** and ties into evaluating unsuccessful attempts.

Example:

```nginx
location /api/ {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout;
}
```

In this configuration:

- `error`: an error while establishing a connection, passing a request, or reading a response from upstream.
- `timeout`: a timeout during those corresponding operations.

`error`, `timeout`, and `invalid_header` events are treated by Nginx documentation as unsuccessful attempts per the corresponding rules, even when retry configuration differs. HTTP 500, 502, 503, 504, and 429 responses are counted under this mechanism only when configured in `proxy_next_upstream`; HTTP 403 and HTTP 404 are **not** considered upstream unsuccessful attempts under this mechanism.

### 3.1. Classification Table to Remember

| Event from upstream | Can be treated as an unsuccessful attempt? | Notes |
|---|---|---|
| Cannot connect to backend | Yes | `error` |
| Upstream connect or read timed out | Yes | `timeout` |
| Invalid upstream response header | Yes | `invalid_header` |
| Upstream returns HTTP 500 | Yes if `http_500` is selected | Not counted automatically just for being 500 |
| Upstream returns HTTP 502 | Yes if `http_502` is selected | Depends on configuration |
| Upstream returns HTTP 503 | Yes if `http_503` is selected | Important for backends using 503 when not ready |
| Upstream returns HTTP 504 | Yes if `http_504` is selected | Depends on configuration |
| Upstream returns HTTP 429 | Yes if `http_429` is selected | Careful: 429 can be a valid rate-limit policy |
| Upstream returns HTTP 404 | Not under this mechanism | 404 can be a valid application response |
| Upstream returns HTTP 403 | Not under this mechanism | 403 can be a valid access denial |
| Upstream returns 200 with business-wrong JSON | Usually no | Passive HTTP proxy does not understand business correctness |

This table describes HTTP upstream proxy policy, **not a universal definition for all types of health checks**.

### 3.2. `proxy_next_upstream` Affects Both Retries and Health Signals

Example:

```nginx
location /api/ {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
}
```

When a peer returns HTTP 503, Nginx can consider trying another peer if retry conditions allow. The 503 response can also count toward the peer's unsuccessful attempt statistics according to module rules.

Trade-off:

- If HTTP 503 means the backend is genuinely **not ready**, counting it as a failure to pick another node can make sense.
- If HTTP 503 is used by the application to signal an intentional policy or system-wide outage, retrying across multiple nodes can increase load without improving results.
- If HTTP 429 signals that a client is rate-limited, treating it as a backend failure can cause selecting another node and skewing rate-limit policies.

Do not add every status code to `proxy_next_upstream` without confirming **the actual semantics** of that status.

## 4. Where Passive Detection Is Strong and Weak

### 4.1. Advantages

- Generates no extra periodic check requests.
- Detects real communication failures impacting users: connection refused, timeouts, resets, or configured error responses.
- Available in standard Nginx builds with standard HTTP proxy and upstream features.
- Works alongside retries to route requests to another peer in certain cases.

### 4.2. Limitations

- **No real requests means no new evidence.**
- A failing node may remain in the selection list until enough requests fail.
- A backend still returning HTTP 200 on `/api/health` while business logic is broken may go undetected.
- Once the temporary exclusion expires, Nginx may need to try real traffic to learn whether the peer recovered or is still failing.
- If the whole cluster fails simultaneously, retries can increase connection attempts without any healthy node to serve them.
- With multiple workers and without shared upstream state, failure information may differ across workers depending on configuration/version.

### 4.3. Example of a Node Failing Without Traffic

```text
12:00:00  Backend B stops.
12:00:01  No requests enter Nginx.
12:05:00  Still no requests.
12:06:00  A new request arrives and Nginx tries B.
12:06:00  Only now does the connection failure create a passive signal.
```

During six minutes with no traffic, passive detection does not send probes on its own to discover B stopped. When requests resume, the first user may experience a failed attempt or added latency, even if it can be retried to another backend.

**Key takeaway:** Passive mechanisms detect failures at **opportunities provided by real traffic**, not on an independent wall-clock schedule.

## 5. Active Health Checking: Checking Even Without Clients

**Active health checking** periodically sends probe requests to backends. For example, Nginx or an integrated checker can send:

```http
GET /ready HTTP/1.1
Host: backend.internal
```

Backend returns:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

ready
```

or:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain

not ready
```

The checker evaluates status, timeout, or configured match conditions to decide whether a peer may receive application traffic.

```mermaid
flowchart TD
    T["Periodic health checker runs"] --> P["Send /ready probe to backend"]
    P --> R{"Result meets condition?"}
    R -->|Yes| S["Increment consecutive passes"]
    R -->|No| F["Increment consecutive fails"]
    S --> A{"Reached passes threshold?"}
    F --> B{"Reached fails threshold?"}
    A -->|Yes| H["Mark healthy"]
    B -->|Yes| U["Mark unhealthy"]
    H --> T
    U --> T
```

Depending on the product and configuration, the checker can add/remove backends from peer selection **without waiting for real requests**. This is the biggest advantage in low-traffic systems or when verifying readiness before admitting a new node into service.

### 5.1. Do Not Equate External Active Checks with Integrated Active Checks

There are two distinct setups:

1. **Checker integrated with the load balancer:** probe state directly determines which backends receive requests.
2. **External monitoring system:** Prometheus blackbox exporter, a `curl` script, or a monitoring service probing an endpoint and firing alerts.

A script running `curl /ready` every 5 seconds **does not mean Nginx automatically removes a failing backend from the upstream group**. To influence routing, an explicit integration or orchestration mechanism is needed, such as a load balancer with active check support, service discovery, or a controller updating membership properly.

### 5.2. What Active Checks Can Reveal Additionally

If a backend's `/ready` endpoint reflects actual request-handling readiness, active checking can detect:

- The process is alive, but the application has not finished loading.
- Lost connectivity to a required dependency.
- The application is **draining** or under maintenance and does not want new requests.
- A newly started node that is not yet ready.
- Connection succeeds, but response fails the expected status or match condition.

Conversely, if `/ready` always returns 200 regardless of application health, active checks only create **a false sense of security**. An active check's value depends on endpoint reliability and result-evaluation rules.

## 6. `health_check` Support Across Nginx Editions and Modules

This must be verified **before copying any configuration**.

In many standard **NGINX Open Source** builds, passive failure detection via `max_fails`/`fail_timeout` is built in, whereas the `health_check` directive is not part of the default feature set. **NGINX Plus** provides active health checks and `health_check` syntax; other distributions, third-party modules, or controllers may supply their own solutions.

Do not assume every Nginx installation supports `health_check` just because an online article or example includes it.

### 6.1. Active Health Check Configuration Example for NGINX Plus

**Conditional example: applies only if the running Nginx build supports the corresponding integrated active health check.**

```nginx
http {
    upstream app_pool {
        zone app_pool 64k;

        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;

            # NGINX Plus or build/module with equivalent support:
            health_check interval=5s fails=2 passes=2 uri=/ready;
        }
    }
}
```

Meaning of key parts:

- `zone app_pool 64k;` creates a shared memory zone for the upstream group to manage state as required by the feature.
- `health_check` is declared inside the HTTP `location` proxying to the upstream.
- `uri=/ready` is the path probed on backends.
- `interval=5s` is the target interval between probes.
- `fails=2` sets the threshold of failed probes before marking unhealthy per the checker mechanism.
- `passes=2` sets the threshold of successful probes before marking healthy again.

Do not treat these parameter names as universal definitions across checkers from other vendors. Always verify **version, license, modules, and product documentation**.

On an Nginx build without support, `nginx -t` may report an error such as:

```text
unknown directive "health_check"
```

That is a capability/module issue, **not** a reason to replace `health_check` with a "similar-looking" directive of unclear behavior.

### 6.2. Active Checks Do Not Cover Every Application Request

In the example above, the checker sends separate probes to `/ready`. A passing probe does not guarantee that every endpoint like `/api/orders` or `/api/reports` will succeed.

Check depth is designed around the health endpoint contract. HTTP status, headers, or body can be inspected as supported by the product, though deeper probes carry higher cost and risk of false negatives.

### 6.3. Health Checking gRPC and Other Protocols

HTTP `health_check` in the example does not automatically apply identically to `grpc_pass`, WebSocket frames, or TCP/UDP `stream`.

For gRPC, gRPC health checking via the corresponding mechanism/module (such as `grpc_health_check` on supported builds) may be needed. For TCP/UDP `stream`, active check capabilities and probe methods belong to the stream module/solution, not HTTP `health_check`.

**Always verify the exact protocol and version capabilities before choosing a health checker.**

## 7. Comparing Active and Passive by Operational Criteria

| Criterion | Passive detection | Active health checking |
|---|---|---|
| Signal source | Real user requests | Periodic probes generated by checker |
| Detection without traffic | Generates no new signals on its own | Possible while checker is running |
| Probe cost | Creates no dedicated traffic | Adds probe requests/connections |
| Detecting TCP/timeout errors while serving | Directly from real requests | Possible if probe exercises that path |
| Detecting application readiness | Only when real traffic/status exposes it | Possible if endpoint checks properly |
| Impact on first request after failure | Real request can be the first test | Can exclude node before first request arrives |
| Recovery rule | After exclusion window, needs real request/retry | Checker can proactively measure recovery |
| Error when health endpoint is too trivial | Does not require a health endpoint | Can falsely mark healthy |
| Error when traffic is unrepresentative | Can miss uncalled endpoints | Probes may not represent real workloads |
| Nginx availability | Passive built into many OSS builds | Depends on product/module; supported in NGINX Plus |
| Pairing with retry | Yes, per policy | Still need real-request error handling and safe retries |

The two mechanisms **complement**, rather than replace, each other. A node may have passed a probe seconds ago yet fail immediately when a real request arrives. Active checks steer peer selection early, while passive detection remains vital for reacting to real failures.

## 8. Detection and Recovery Latency

### 8.1. Passive: Depends on Request Rate

If `max_fails=2` and `fail_timeout=10s`:

- Enough qualifying failed requests within 10 seconds: the peer can be marked unavailable quickly.
- Only one request every 30 seconds: failures may never reach the threshold inside a single window.
- Zero requests: no basis to update state.
- The peer is retried after the unavailability interval; it may continue failing and be excluded again.

You cannot calculate passive detection time from those two parameters alone without knowing traffic rate, peer selection algorithm, and what counts as an unsuccessful attempt.

### 8.2. Active: Depends on Probe Schedule and Thresholds

Suppose a supported checker has:

```text
interval = 5 seconds
fails    = 2
passes   = 2
```

If a backend stops right after a successful probe, the checker will need subsequent failed probes to confirm. In a simple model, detection time is on the order of a few probe intervals, **plus timeouts and scheduling execution**.

Do not state definitively "guaranteed to exclude the node after 10 seconds": when the failure happens within the cycle, network jitter, timeouts, and checker policy all affect actual timing.

Similarly, when a backend recovers, enough probes must pass `passes` to qualify as healthy. If startup takes 30 seconds, active checks do not make the node ready sooner.

### 8.3. Speed vs. Stability Trade-Off

Probing too frequently can:

- Add CPU, DB, or network load.
- Easily mark nodes failed during brief noise.
- Cause healthy/unhealthy oscillation (flapping).
- Exclude multiple nodes simultaneously during a brief shared-dependency blip.

Probing too infrequently or setting thresholds too high slows failure detection. Sound design should be based on **SLOs, startup duration, probe cost, and user error tolerance**.

## 9. Liveness, Readiness, and Startup Are Not the Same

Health checking is not just an HTTP 200 response. You must know **what an endpoint returning 200 actually asserts**.

### 9.1. Liveness — Is the Process Still Running?

Example:

```http
GET /live HTTP/1.1
Host: backend.internal
```

`/live` can return 200 when the process/event loop can still handle basic requests. It helps an orchestrator decide whether to restart the process.

If you turn `/live` into a deep check of every dependency, a brief DB hiccup can cause backends to restart repeatedly, making an outage worse.

### 9.2. Readiness — Is the Node Ready for Requests?

`/ready` should reflect readiness to serve **the kind of requests the load balancer is about to send it**:

```text
200  if backend is ready to accept new requests
503  if backend is starting up, draining, or missing a required dependency
```

A readiness endpoint might check:

- Configuration and connection pools are initialized.
- Mandatory data loading or migrations are complete.
- Essential dependencies can serve traffic.
- The node is not in maintenance/draining mode.

However, it should not test optional dependencies or run an expensive query on every probe. An overly expensive health endpoint can itself become a source of overload.

### 9.3. Startup — Applications Need Warm-Up Time

A large application may take seconds or minutes to load models, caches, or schemas. During this phase:

- Liveness can report the process is alive.
- Readiness should report not ready until initialization completes.
- Orchestrators can use a dedicated startup policy to avoid premature restarts.

An Nginx active health checker removing nodes from routing generally needs **readiness** rather than an endpoint that only confirms TCP is open.

### 9.4. Do Not Check Nginx Instead of the Backend

Example:

```nginx
location = /health {
    return 200 "nginx is alive\n";
}
```

This endpoint confirms Nginx received the request and generated a response. It **does not prove** backends in `app_pool` are healthy. If a front proxy's URL is used to judge backend health, the checker may receive 200 even when the entire backend pool is down.

To check individual backends, probes must target each backend directly or integrate with a component that inspects per-peer state.

## 10. Retries: A Separate Question from Health Checks

People often conflate:

- **Health:** which backends belong in the selection pool?
- **Retry:** if the **in-flight request** fails, should another peer be tried?

Example:

```nginx
http {
    upstream app_pool {
        server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;

            proxy_connect_timeout 2s;
            proxy_read_timeout 15s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
        }
    }
}
```

In this configuration:

1. Passive detection evaluates errors when Nginx communicates with a peer.
2. If an error matches `proxy_next_upstream` and attempts remain, Nginx can choose another peer.
3. `proxy_next_upstream_tries 2;` caps upstream attempts per directive rules.
4. If backend A keeps failing, subsequent requests can avoid A while it is marked temporarily unavailable.
5. Even with active health checking, **real requests can still fail unexpectedly**; retries and timeouts remain necessary where appropriate.

### 10.1. Retries Are Not Always Possible

Nginx can switch to another peer only if it has not yet sent response data to the client in a way that makes retrying unfeasible. Once part of the body has been sent, Nginx cannot erase bytes the client already received and replace them with a fresh response as if nothing happened.

For requests with bodies, retries are also constrained by streaming/request buffering and whether the request has already been sent upstream.

### 10.2. Non-Idempotent Requests Are a Major Risk

`POST /orders` or `POST /payments` can create new state. If backend A created an order but the connection dropped before Nginx received the response, retrying on B can create a duplicate order.

Under HTTP proxy behavior, Nginx normally does not retry non-idempotent requests like POST/PATCH/LOCK once sent to an upstream unless explicitly permitted by conditions/configuration; `non_idempotent` must be used with extreme caution.

To safely retry side-effecting operations, the application needs mechanisms like **idempotency keys**, clear transaction boundaries, and explicit API contracts. Health checks do not provide these guarantees.

### 10.3. Retries Can Amplify Overload

Suppose a cluster has three nodes, all slow due to a shared DB:

```text
Client request → A timeout
               → B timeout
               → C timeout
```

One user request can generate multiple backend attempts. If every client retries, the system can receive **many more upstream attempts than original requests**, overloading shared dependencies further.

Consider attempt limits, total time, circuit breakers at appropriate layers, rate limiting, and retry coordination across client, gateway, Nginx, and backend.

## 11. Redirecting Requests After a Backend Is Excluded

Suppose:

```nginx
upstream api_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=1 fail_timeout=10s;
}
```

Backend B suffers a connection error and meets the criteria for Nginx to mark it unavailable. During the fail timeout, Nginx can pick A for new requests instead of continuing to try B.

When B recovers on the network:

- Passive detection does not necessarily send a separate probe to announce B is healthy.
- After the unavailability period, B can be tried again using real traffic.
- If that attempt succeeds, the peer can keep serving.
- If it still fails, the peer can be excluded again per configuration.

With an integrated active checker, enough passing probes can return B to the healthy set **before a new application request arrives**.

### 11.1. `down` Is a Manual Operation, Not an Automatic Health Check

```nginx
upstream api_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002 down;
}
```

`down` marks a peer excluded from selection by configuration. It is not synonymous with `max_fails`, nor does it automatically detect when a node is ready so `down` can be removed.

During maintenance, `down` or a corresponding draining mechanism can stop routing new requests to a node before updates. Plan carefully so existing long-lived connections or session state are not dropped.

### 11.2. A Backend Returning 200 Yet Unable to Handle Business Logic

If B returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"ready":false}
```

then a passive HTTP proxy will not parse this JSON as a failure indicator. An active checker checking only 2xx/3xx status may also treat it as passing.

If the application needs to express unreadiness, it should use **an appropriate HTTP 503** or a body/header match condition supported by the active checker, rather than sending 200 and expecting the load balancer to infer meaning from the payload.

## 12. Standalone Lab: Observing Passive Detection

This lab uses **a single test Nginx instance** with two simulated backends and a front proxy:

- Backend A at `127.0.0.1:19081` returns HTTP 200.
- Backend B at `127.0.0.1:19082` returns HTTP 503.
- Front proxy at `127.0.0.1:18080` forwards requests through upstream `lab_pool`.
- On the front proxy, `proxy_next_upstream http_503` evaluates 503 as an unsuccessful attempt and considers retrying on A.

The lab intentionally **does not use `health_check`**, so it demonstrates passive detection on Nginx builds supporting standard HTTP upstream proxying.

### 12.1. Diagram

```mermaid
flowchart LR
    C["curl /api/item"] --> F["Front Nginx: 18080"]
    F --> A["A: 19081 returns 200"]
    F --> B["B: 19082 returns 503"]
    B -. "503 configured as unsuccessful attempt" .-> F
    F -. "May retry" .-> A
```

### 12.2. Prepare a Dedicated Log Directory

On a Linux test host:

```bash
mkdir -p /tmp/nginx-health-lab/logs
```

Do not run the lab on ports, PIDs, or log directories used in production. Verify the Nginx worker has write permissions to the created directory.

### 12.3. Full Configuration

Save to `/tmp/nginx-health-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-health-lab/nginx.pid;
error_log /tmp/nginx-health-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format health_trace
        '"$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /tmp/nginx-health-lab/logs/access.log health_trace;

    upstream lab_pool {
        server 127.0.0.1:19081 max_fails=1 fail_timeout=10s;
        server 127.0.0.1:19082 max_fails=1 fail_timeout=10s;
    }

    # Healthy backend A.
    server {
        listen 127.0.0.1:19081;
        server_name backend-a.test;
        default_type text/plain;

        location = /ready {
            return 200 "A ready\n";
        }

        location /api/ {
            return 200 "response from A\n";
        }
    }

    # Unready backend B.
    server {
        listen 127.0.0.1:19082;
        server_name backend-b.test;
        default_type text/plain;

        location = /ready {
            return 503 "B not ready\n";
        }

        location /api/ {
            return 503 "backend B unavailable\n";
        }
    }

    # Front reverse proxy.
    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location /api/ {
            proxy_pass http://lab_pool;

            # Count HTTP 503 as an unsuccessful attempt and allow retry.
            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
        }
    }
}
```

In the lab, all servers run inside the same Nginx instance. This simulates **HTTP and upstream selection behavior**, not independent failure domains: stopping the lab Nginx stops A, B, and front together.

### 12.4. Validate and Run the Test Instance

```bash
nginx -t \
  -c /tmp/nginx-health-lab/nginx.conf \
  -p /tmp/nginx-health-lab/
```

`nginx -t` only checks configuration; it **does not start** Nginx. If ports are free and permissions are prepared, start the dedicated instance:

```bash
nginx \
  -c /tmp/nginx-health-lab/nginx.conf \
  -p /tmp/nginx-health-lab/
```

Do not start an extra instance if the lab is already running. When editing config, revalidate and reload the exact instance using its dedicated PID/prefix.

### 12.5. Observe Backends Directly

```bash
curl -i http://127.0.0.1:19081/ready
curl -i http://127.0.0.1:19082/ready
curl -i http://127.0.0.1:19081/api/item
curl -i http://127.0.0.1:19082/api/item
```

Expected results:

| Address | Response | What it confirms |
|---|---|---|
| A `/ready` | 200 | Simulated readiness endpoint succeeds |
| B `/ready` | 503 | Simulated readiness endpoint fails |
| A `/api/item` | 200 | Backend A serves the application |
| B `/api/item` | 503 | Backend B returns unready status |

**Important:** Direct requests to A and B **do not** update the front upstream `lab_pool`'s passive failure count. Front passive detection requires requests passing **through the front proxy**.

### 12.6. Send Traffic Through the Front Proxy

```bash
curl -i http://127.0.0.1:18080/api/item
curl -i http://127.0.0.1:18080/api/item
curl -i http://127.0.0.1:18080/api/item
curl -i http://127.0.0.1:18080/api/item
```

With Round Robin, Nginx can try A or B according to selection order. When B is tried and returns 503:

1. `http_503` gives B an unsuccessful attempt per configured policy.
2. With `max_fails=1`, B can be marked temporarily unavailable.
3. Since `proxy_next_upstream_tries 2` and A is healthy, front can try A for the current request.
4. New requests while B is excluded generally go to A.

**Do not predict that every request must show 503 to the client.** Nginx can retry successfully so the final response is 200, even though upstream B returned 503 on an attempt.

### 12.7. Inspect `$upstream_addr` and `$upstream_status`

```bash
tail -n 20 /tmp/nginx-health-lab/logs/access.log
tail -n 30 /tmp/nginx-health-lab/logs/error.log
```

Example access log line:

```text
"GET /api/item HTTP/1.1" status=200 upstream="127.0.0.1:19082, 127.0.0.1:19081" upstream_status="503, 200" upstream_time="0.001, 0.001"
```

This is **illustrative** data, not fixed output. It shows that **one client HTTP request can have two upstream attempts**:

- Tried B first, got 503.
- Tried A second, got 200.
- Client ultimately received 200.

If you only read `$status=200`, you can miss the signal that B failed. Therefore, `$upstream_addr` and `$upstream_status` are crucial when investigating retries.

### 12.8. Test the Difference When 503 Is Not Treated as an Unsuccessful Attempt

In front `location /api/`, replace:

```nginx
proxy_next_upstream error timeout http_503;
```

with:

```nginx
proxy_next_upstream error timeout;
```

After `nginx -t` and reloading the test instance, requests hitting B may receive **503 directly** without Nginx retrying to A solely due to 503. 503 is then also excluded from the configured failure-counted status list under that mechanism.

Subsequent attempts may keep picking B if no other error type occurs. This shows that **status-based failure classification** is part of passive detection design.

### 12.9. Test Node Recovery

In the lab, edit block B so both `location /api/` and `location = /ready` return 200, then run `nginx -t` and reload. Observe that after the previous `fail_timeout` expires, new requests can once again be distributed to B.

Do not rely on a reload as an exact simulation of the full recovery algorithm. In production, test real nodes losing connectivity, returning 503, and recovering without reloading the front proxy.

### 12.10. Stop the Lab Safely

```bash
nginx -s quit \
  -c /tmp/nginx-health-lab/nginx.conf \
  -p /tmp/nginx-health-lab/
```

Confirm the instance stopped before cleaning up the lab directory. Do not run stop commands against production configs or PIDs.

## 13. At Which Layer Should Active Checks Run?

A modern system may have multiple layers:

```text
Client → CDN / Edge LB → Nginx ingress → API gateway → Backend → Database
```

Each layer may have its own health checker:

- **CDN/Edge LB:** checks whether Nginx ingress accepts and processes HTTP.
- **Nginx or upstream-managing controller:** checks whether individual backends accept application requests.
- **Orchestrator (e.g., Kubernetes):** checks container/pod liveness/readiness and manages endpoints.
- **Monitoring:** measures system-wide health and alerts.

These signals are not equivalent. For example, a probe to front Nginx `/health` may return 200 while a backend returns 503. Conversely, an individual backend may be healthy while a firewall between Nginx and the backend blocks connections.

### 13.1. Avoid Circular Health Check Chains

If a backend's readiness endpoint calls back through public Nginx and lands on that same backend, you can create a dependency loop or false signal: the health request may be routed to **another healthy peer**, making the broken backend appear healthy.

A health checker for individual upstream peers must identify explicitly **which exact peer it is probing**.

### 13.2. Keep Health Endpoints Low-Cost

One probe every 5 seconds across 100 backends equals roughly 20 probes per second from a single checker if each node gets one probe per interval; multiple checker instances multiply that further. If each probe runs a heavy DB query, health checking can cause unnecessary load.

Design readiness to adequately reflect serving capability while staying cheap, having sensible timeouts, and avoiding side effects.

### 13.3. Startup and Draining During Rollouts

During deployment:

1. A new node starts up but is not ready → should not receive real traffic.
2. Once ready → active checks or controller admit the node into the serving pool.
3. When preparing to replace a node → mark it not ready and wait for existing requests to finish.
4. Only then stop the process.

Passive detection is unsuitable as the **sole mechanism** for zero-downtime rollouts because it does not anticipate planned shutdowns or wait for startup completion.

## 14. Sessions, Sticky Routing, and Consistent Hashing on Failover

Some upstreams use:

```nginx
upstream session_pool {
    hash $cookie_session_id consistent;

    server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
}
```

Consistent hashing tries to keep requests with the same key on the same backend while membership is stable. When that backend fails, health/failover can send requests to another node.

**There is no guarantee the fallback node holds sessions stored in the old node's RAM.** To keep the service working after failover, use a shared session store, properly designed stateless signed tokens, replication, or session recovery mechanisms.

If the `session_id` cookie is missing, many requests may share an empty key and pile onto one node; when that node fails, a large surge of requests can suddenly shift to another node. This is why you must look at **traffic distribution by key** alongside health state, not just the total healthy peer count.

## 15. Health Checks with WebSocket, SSE, and gRPC

### 15.1. WebSocket

WebSocket establishes a connection via HTTP Upgrade and maintains a bidirectional channel. Active HTTP readiness can verify **ability to accept new connections**, but cannot automatically migrate an active WebSocket connection to another backend when a node dies.

If a node drops, the client generally must reconnect, and the application must design appropriate state management, re-subscription, or data resumption. Passive failure detection during the HTTP handshake does not guarantee detecting every failure after the tunnel is established.

### 15.2. SSE and Response Streaming

With Server-Sent Events, a request can stay open for a very long time. If the backend stops emitting data, Nginx may need timeouts/heartbeats and client reconnect logic; a separate health endpoint cannot measure every condition of an existing stream.

A backend passing short readiness probes while choked sending thousands of streams can still cause real failures. Monitor active connections, send rates, timeouts, and queues.

### 15.3. gRPC

gRPC runs over HTTP/2 with distinct status and metadata mechanisms. An HTTP GET `/ready` does not by itself prove gRPC methods work. If gRPC health checking is needed, use the gRPC health protocol/service and appropriate supported modules/solutions.

Do not assume HTTP proxy `proxy_next_upstream` and HTTP `health_check` have identical semantics to `grpc_next_upstream` or `grpc_health_check`; check the corresponding module documentation.

## 16. Observing the System: Do Not Look Only at Final `$status`

With retries, the final response can be 200 even though an upstream failed earlier. A suitable log setup:

```nginx
http {
    log_format upstream_health
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-health.log upstream_health;
}
```

**Variables:**

| Variable | Meaning |
|---|---|
| `$status` | Final HTTP status sent to client |
| `$upstream_addr` | Peer addresses tried; can be a list when retried |
| `$upstream_status` | Statuses of upstream attempts per log rules |
| `$upstream_connect_time` | Time spent connecting to upstream |
| `$upstream_response_time` | Upstream response processing time |
| `$request_time` | Total request duration as measured by Nginx |

Do not assume every element in upstream variables always has a valid HTTP status; connection failures may appear as special values or Nginx-represented statuses. Read the full log line alongside the error log.

### 16.1. Signals Worth Monitoring

| Signal | Purpose |
|---|---|
| Healthy/unhealthy peer count per upstream | Know remaining serving capacity |
| Requests and retries per peer | Spot failing backends even while clients receive 200 |
| Rate of 502/503/504 from Nginx | Track final errors |
| Upstream error and timeout rates | Identify failures at the backend communication step |
| `$upstream_connect_time` and `$upstream_response_time` | Locate slow or unreachable nodes |
| CPU, memory, active connections, queue per backend | Detect retry storms or overload |
| Backend time from restart to ready | Tune startup/readiness checks |
| Healthy ↔ unhealthy transitions | Detect health check flapping |
| Probe timeout count | Distinguish network, backend, and slow health endpoints |
| Retried non-idempotent requests | Control risk of duplicate side effects |

An external monitoring system can measure these signals and alert, but using its results to automatically remove peers from Nginx still requires routing integration.

### 16.2. Inspecting the Active Configuration

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
nginx -T
```

- `nginx -v`: binary version.
- `nginx -V`: build/options/modules; note the binary on PATH may differ from the running service process.
- `nginx -t`: checks syntax and certain configuration resources.
- `nginx -T`: prints loaded configuration along with included files.

`nginx -T` can print sensitive information. During production reviews, keep output restricted and redact protected data.

After editing configuration and passing `nginx -t`, reload **the exact Nginx instance** using the appropriate method, then send verification requests and check logs. **Valid syntax does not prove backends are checked or failover is safe.**

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "`max_fails=2` means two HTTP 404s exclude the node." | HTTP 404 is not treated as an unsuccessful attempt by the upstream proxy mechanism |
| "`fail_timeout=10s` is the request timeout." | It is the failure-counting window and the temporary peer-exclusion period |
| "Nginx automatically probes `/health` when `max_fails` is set." | Passive detection observes real requests, without generating health probes |
| "Even with no traffic, passive detection checks recovery." | Without requests, there are no new real attempts |
| "`health_check` definitely works on every Nginx." | Depends on product/version/module, e.g., NGINX Plus |
| "A monitoring job calling `curl /ready` automatically removes nodes from upstream." | Only if monitoring state is integrated into the routing mechanism |
| "An open TCP port means the backend is ready." | The process can accept TCP yet return application errors |
| "Front Nginx returning 200 on `/health` means backends are healthy." | That 200 may be served directly by Nginx |
| "Returning 200 with `ready=false` is enough." | Checkers inspecting only HTTP status may consider the node healthy |
| "Final response is 200, so no backend failed." | Nginx may have retried after a failed attempt |
| "Active checks catch every broken request." | Probes do not cover all business paths, data, load, or stream states |
| "Consistent hashing protects sessions when a node dies." | Routing does not replicate session/data |
| "Retrying POST carries no risk." | Can cause duplicate side effects if the backend already processed it |
| "Just increasing retry counts improves availability." | Excessive retries can amplify incidents and overload |

## 18. Practice Exercises with Answers

### Exercise 1. Distinguishing Mechanisms

A backend stops at 02:00 when there are no requests. The first client arrives at 02:30. Can passive detection be guaranteed to have marked the backend unhealthy since 02:00?

**Answer:** No. Passive detection requires real requests to observe failures; it may only detect the issue when the 02:30 request tries the backend. An integrated active checker, if running and failing probes, could detect it earlier.

### Exercise 2. Reading `max_fails` and `fail_timeout`

```nginx
server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
```

Two qualifying failures occur 3 seconds apart in a pool with an alternative backend. What can happen?

**Answer:** If both events count as unsuccessful attempts, the peer can be marked temporarily unavailable for the `fail_timeout` window. This does not mean every HTTP status counts as a failure.

### Exercise 3. Does HTTP 503 Automatically Make a Node Unhealthy?

```nginx
location / {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout;
}
```

Backend B returns 503 for a real request. Does Nginx automatically treat this 503 as an unsuccessful attempt under the configuration above?

**Answer:** No, a 503 response alone is not enough. Look at `proxy_next_upstream http_503` and the corresponding upstream mechanism; the current policy does not include 503 in the statuses counted for that purpose.

### Exercise 4. A Single Peer

An `upstream` has only one server and `max_fails=1 fail_timeout=10s`. Does passive detection remove that peer from routing as in a multi-server group?

**Answer:** Usually no; Nginx does not mark a sole server unavailable using these parameters. Requests can still fail because the backend is actually down.

### Exercise 5. Checking Readiness

A backend accepts TCP and `/live` returns 200, but it has not connected to the required database to serve API traffic. Which URL is more sensible for a health checker deciding whether to send traffic?

**Answer:** `/ready` is designed to reflect API-serving conditions. Liveness may only show the process is alive, not that it is ready.

### Exercise 6. Retries and Final Outcome

The access log records:

```text
status=200 upstream_status="503, 200"
```

What can be concluded?

**Answer:** The final request succeeded, but one upstream attempt returned 503 before a successful retry. Correlate `$upstream_addr`, retry policy, and error logs to identify which peer failed.

### Exercise 7. External Active Check

A cronjob runs `curl` against each backend's `/ready` every 5 seconds and sends Slack alerts. Does Nginx OSS automatically stop picking a failing backend?

**Answer:** Not solely because the cronjob exists. There must be a mechanism feeding probe results into upstream state/membership, or a load balancer with integrated active checks.

### Exercise 8. Wrong Response Status

A backend returns HTTP 200 with body `{"ready":false}`. How will an active checker that only inspects 2xx/3xx evaluate it?

**Answer:** It may judge the node healthy because the HTTP status is still 200. Use an appropriate status like 503 when unready, or a body/header match condition supported by the checker.

### Exercise 9. Retrying POST

A payment API may have processed a POST before losing the connection prior to returning the response. Is retrying on another node safe simply because the load balancer has three backends?

**Answer:** No. The transaction could be processed twice. Design idempotency keys, persistent transaction state, and a careful retry policy.

### Exercise 10. Overly Deep Probes

Each active health probe runs a heavy DB query; the cluster has 200 backends and dozens of checkers. What problem can occur?

**Answer:** Probes generate substantial load and can cause cascading failures or flapping. Keep health endpoints cheap, check only what is needed, and choose appropriate intervals.

### Exercise 11. Changing Backends During an Active WebSocket

A WebSocket connection is attached to backend A. A is marked unhealthy by an active checker. Does that connection automatically move to B immediately?

**Answer:** No. Health checkers usually affect selection for new connections/requests; the application and client must handle disconnects, reconnects, and state recovery.

### Exercise 12. Choosing Between Mechanisms

An application receives only a few requests per hour, yet an unready backend must never receive the first user request. Is passive detection alone sufficient?

**Answer:** Usually not, because low traffic delays detection. You need integrated active readiness checking with routing, or orchestration ensuring only ready peers enter the upstream.

## 19. Availability and Retry Review Checklist

Before applying a change to production, verify:

- [ ] Distinguished **failures observed from real requests** from **active probes**.
- [ ] Know which Nginx edition/module actually supports active health checking.
- [ ] Understand `max_fails`, `fail_timeout`, and the single-peer case.
- [ ] Defined which HTTP statuses count as unsuccessful attempts.
- [ ] Chosen `proxy_next_upstream`, `proxy_next_upstream_tries`, and appropriate timeouts.
- [ ] Verified retry safety for POST/PATCH/LOCK and side-effecting operations.
- [ ] Have at least one genuinely healthy alternative backend if failover is desired.
- [ ] `/ready` endpoint reflects application-serving readiness, not just TCP or process liveness.
- [ ] Health endpoints do not create excessive load or side effects.
- [ ] Tested failures: connection refused, timeout, 503, HTTP 200 but not-ready.
- [ ] Tested recovery: backend restarts, readiness recovers, node re-enters service.
- [ ] Tested low and high load, avoiding assuming passive detection works at the same speed.
- [ ] Monitor upstream attempts, final status, latency, and healthy peer counts.
- [ ] Have handling for when **all backends are unhealthy simultaneously**.
- [ ] Sessions/data are not lost simply because a request moves to another node.
- [ ] Verified the exact Nginx instance, ran `nginx -t`, and tested real requests after changes.

## 20. Conclusion

**Passive detection** answers: *"How did the backend fail on requests Nginx actually tried sending to it?"* It relies on `max_fails`, `fail_timeout`, and unsuccessful-attempt rules tied to `proxy_next_upstream`. It is useful and built into many Nginx builds, though detection speed depends on traffic.

**Active health checking** answers: *"Even without user requests, is the backend currently ready for new requests?"* It uses periodic probes and healthy/unhealthy state based on designed conditions. Integrating active checks into Nginx depends on product/version/modules; do not assume every Nginx build includes `health_check`.

In a reliable system, the two mechanisms complement each other: active readiness prevents sending requests to unready nodes, passive detection reacts to real failures between probe cycles, and retries handle in-flight requests **within safe protocol and business boundaries**. Final behavior should always be verified via logs, failure/recovery tests, and confirming backends actually serve successfully.

## References

- [NGINX — ngx_http_upstream_module: server, max_fails, fail_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — ngx_http_proxy_module: proxy_next_upstream_tries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_tries)
- [NGINX — HTTP Health Checks (NGINX Plus)](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [NGINX — ngx_http_upstream_hc_module (NGINX Plus)](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html)
- [NGINX — Load Balancing](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/)
