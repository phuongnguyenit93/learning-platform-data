# Distinguishing Process Checks, HTTP Checks, and Application Checks

## 1. A “healthy” status can mean very different things

When operating Nginx, a dashboard or load balancer often displays a green/red status for a server. However, that status can come from several different checks:

- Is the Nginx process still running?
- Are the HTTP/HTTPS ports accepting connections and returning responses?
- Is the virtual host handling requests properly?
- Can Nginx connect to the upstream?
- Is the backend application ready to serve users?
- Is a critical business flow actually working?

These questions belong to different layers. The Nginx master process may still be running while workers are failing or port 443 is not accepting connections. An HTTP endpoint can return 200 from a static page even when the backend is dead. An application may return 200 on a health endpoint while search functionality is still broken because the database or a dependent service is unavailable.

Three layers of checks must be distinguished:

1. **Process check — process/service check:** confirms that the Nginx service and required processes exist and are managed by a supervisor.
2. **HTTP check — protocol and endpoint check:** confirms that Nginx can be reached over HTTP/HTTPS, matches the intended virtual host, and returns the expected response.
3. **Application check — application health check:** confirms that the application is ready to process real work, including essential dependencies and required business behavior.

The three layers complement each other. A process check is useful for a system supervisor; an HTTP check suits a load balancer or external monitoring; an application check indicates whether the backend is truly ready to receive traffic. No single check proves the entire system is working properly.

This lesson belongs to the **System Observability** chapter of the **NETWORK_PROXY_NGINX** module. The module covers configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; the content also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

**Learning objectives:**

- Distinguish process checks, HTTP checks, and application health checks.
- Understand liveness, readiness, and startup checks.
- Write appropriate health endpoints for Nginx and the backend.
- Verify the right host, TLS/SNI, response code, body, and latency.
- Understand passive health checks in Nginx OSS and active health checks in NGINX Plus.
- Design timeouts, failure thresholds, recovery, and probe intervals.
- Read access logs, upstream timings, and status codes to diagnose errors.
- Build a monitoring workflow from process state to user experience.

## 2. Map of the three check layers

| Layer | What does it check? | Example | What it does NOT prove |
|---|---|---|---|
| Process | Does the service/process exist and is it managed by a supervisor? | systemctl is-active nginx | Whether listeners, TLS, HTTP routes, or backends are working |
| HTTP | Does Nginx accept requests and return the right response? | curl https://site.example/health/nginx | Whether the application and dependencies are ready |
| Application | Can the application perform the required work? | GET /health/ready, synthetic transaction | That every user journey or every dependency is error-free |

A practical observability model:

~~~text
                 Monitoring / Load Balancer
                           |
               +-----------+-----------+
               |                       |
         Process check             HTTP check
               |                       |
               v                       v
        Nginx service -------> Nginx listener / TLS
                                       |
                                       v
                                  HTTP routing
                                       |
                                       v
                                Reverse proxy
                                       |
                                       v
                                Application check
                                       |
                         +-------------+-------------+
                         |             |             |
                       Cache        Database      Internal API
~~~

Process checks typically run on the host itself or inside the container runtime. HTTP checks should run from the perspective of the load balancer or monitoring network. Application checks should inspect an endpoint defined by the application and, when needed, a safe synthetic transaction.

### 2.1. Why shouldn't a single URL be used for every layer?

If `/health` simply returns 200 from Nginx, the load balancer may keep sending traffic to a broken backend. If `/health` checks every dependency and returns 503 during a transient database outage, the orchestrator may continuously restart the application even though the process is healthy and only needs to wait for the database to recover.

Separating endpoints by purpose helps consumers take the right action:
- The supervisor uses liveness to decide whether to restart a process.
- The load balancer uses readiness to decide whether to send traffic to an instance.
- Monitoring uses HTTP and synthetic checks to measure experience from the outside.
- Operators use process checks, Nginx metrics, upstream timings, and application metrics to find the root cause.

### 2.2. Active checks and passive signals

**Active checks** are probes sent periodically: running process check commands, sending HTTP requests, or executing synthetic transactions.

**Passive observation** collects results from live traffic: status codes, request durations, upstream errors, connection resets, timeouts, logs, and metrics.

Active checks can detect issues before users send requests, but they only exercise a limited set of paths and data. Passive observation reflects real traffic, but data is only available when traffic arrives. Well-operated systems typically combine both.

## 3. Process check: Nginx service and processes are still running

### 3.1. What does a process check confirm?

A process check confirms that the process or service manager sees Nginx in an active state. On Linux using systemd, you can check:

~~~bash
systemctl is-active nginx
systemctl status nginx --no-pager
systemctl show nginx -p ActiveState -p SubState -p MainPID
~~~

`systemctl is-active` typically returns `active` when systemd considers the unit running. `systemctl status` provides additional details on `MainPID`, status, last start time, and recent log lines.

You can inspect master/worker processes:

~~~bash
pgrep -a nginx
ps -o pid,ppid,stat,etime,cmd -C nginx
~~~

In a typical Nginx model:
- The **Master process** reads the configuration, manages workers, and coordinates reloads.
- **Worker processes** accept and handle connections.
- The master still running does not mean every worker is handling requests properly.
- Workers can restart or be missing due to configuration errors, resource limits, or system incidents.

The expected number of workers depends on `worker_processes`, CPU affinity, and deployment style. Do not hardcode a fixed number into a health check if configuration allows automation.

### 3.2. Configuration testing is not a process health check

The command:

~~~bash
nginx -t
~~~

checks syntax and whether the configuration files read by the binary can be opened. It is useful before a reload/deploy, but it does not prove that the current daemon is running, ports are listening, TLS handshakes succeed, or the backend can serve requests.

The `nginx -T` command prints the full configuration after includes. It is useful when investigating the effective configuration, but its output may contain internal hostnames, paths, credentials, or sensitive configuration data. Do not post this output in public logs/issues.

### 3.3. Checking listeners and sockets

You can inspect the ports Nginx is listening on:

~~~bash
ss -ltnp | grep -E ':(80|443)[[:space:]]'
~~~

An active process without a listener can be caused by:
- `listen` not being configured as expected.
- Bind failure because another process is already using the port.
- Nginx listening only on a different interface/address.
- A firewall or network namespace making the access path different from where the check runs.
- A new configuration not having been reloaded successfully.

An existing listener still does not prove requests are being handled. TLS, virtual hosts, locations, and upstreams can still fail.

### 3.4. Limitations of process checks

| Scenario | What the process check may report | User experience |
|---|---|---|
| Master process running, worker failing | Active | Requests may fail |
| Nginx running, port 443 not bound | Active | HTTPS cannot connect |
| Nginx serving static page, backend dead | Active | API errors |
| Nginx accepting requests, upstream timing out | Active | Slow requests or 504 |
| Backend ready, Nginx process stopped | Inactive | Users cannot access through the proxy |

Process checks should be used by supervisors to detect dead processes or services that fail to start. Do not use them as the sole proof to mark a website/API as healthy.

## 4. HTTP check: verifying listener, TLS, and virtual host

### 4.1. Which layers does an HTTP check traverse?

An HTTP check from a client to Nginx can verify:
1. Whether DNS or the target address resolves correctly.
2. Whether the TCP connection to port 80/443 succeeds.
3. Whether the TLS handshake and certificate are accepted.
4. Whether SNI and the HTTP Host select the intended virtual host.
5. Whether the location/routing returns the expected status.
6. Whether the body or headers contain the expected content.
7. Whether the response arrives within the allowed time.

A check that only tests a TCP port does not verify HTTP. A check that only verifies status 200 can still miss a wrong virtual host, a default response, or error content returned with a success status.

### 4.2. Checking HTTPS and the correct virtual host

To test local Nginx while preserving the correct Host and TLS SNI, use `curl --resolve`:

~~~bash
curl --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 \
  --max-time 5 \
  -sS -o /dev/null \
  -w 'code=%{http_code} connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s remote=%{remote_ip}\n' \
  https://app.example.test/health/nginx
~~~

`--resolve` maps the hostname and port to the specified address for that single invocation. The URL still uses the hostname `app.example.test`, so curl sends the proper Host header and uses that hostname for SNI/certificate validation.

Do not use `-k` in production health checks just to ignore certificate errors. If a TLS certificate is expired, has a hostname mismatch, or has an untrusted chain, that is a failure the check should detect. Use `-k` only during intentional testing to isolate TLS issues, not as a healthy criterion.

### 4.3. Checking status and body

An endpoint may return 200 with the wrong content. To check both status and body:

~~~bash
curl --connect-timeout 2 --max-time 5 -sS \
  -o /tmp/app-health.body \
  -w '%{http_code}\n' \
  https://app.example.test/health/ready

cat /tmp/app-health.body
~~~

The health check consumer should compare the status/body against an agreed contract. For example:
- Nginx liveness endpoint: HTTP 200, body `nginx-ok`.
- Application readiness endpoint: HTTP 200, body `ready`.
- Application not ready: HTTP 503, body or JSON stating a high-level status without secrets.

Do not require a lengthy body. Health responses should be small, stable, and free of tokens, connection strings, stack traces, or sensitive infrastructure information.

### 4.4. Timeout and latency

An HTTP check needs per-phase timeouts:
- Connect timeout limits TCP establishment time.
- TLS handshake can be affected by network and certificate chain.
- Total timeout limits the entire probe attempt.
- Response timeout/read timeout must be sufficient for the health endpoint to return a result.

If the total timeout is too long, monitoring detects outages slowly and leaves probes pending. If it is too short, a slight latency spike can mark an instance unhealthy even while users can still reach it.

Measure latency alongside status. An endpoint consistently returning 200 while TTFB rises from 30 ms to 4 seconds can be a sign of backend degradation.

### 4.5. Checking from the right network vantage point

A request from localhost does not traverse the same network path as users or load balancers. Differences may exist in:
- DNS resolvers and records.
- Firewalls/security groups.
- Routing, NAT, and intermediate proxies.
- TLS termination at a CDN/load balancer.
- IPv4 versus IPv6.
- Network policies in containers/orchestrators.

You should have at least one local check to isolate Nginx and one check from the network path that the load balancer/monitoring actually uses. Do not infer external availability from a curl command run on the Nginx host itself.

## 5. Application check: is the application truly ready?

### 5.1. What does an application check confirm?

An application health check calls an endpoint exposed by the application to confirm it can process work. The endpoint may check:
- Whether the event loop/thread pool is responsive.
- Whether configuration is loaded and the application has completed startup.
- Whether connection pools are usable.
- Whether the database or essential cache is reachable.
- Whether internal dependencies required for served requests are working.
- Whether a simple read operation returns properly structured data.

A health check must reflect the consumer's goal. If the load balancer needs to know whether an instance should receive traffic, the readiness check should verify dependencies essential to normal requests. If operators need to know whether the checkout flow works, a separate synthetic transaction is needed rather than turning readiness into a check of every system.

### 5.2. Liveness: is the process still making progress?

A liveness check answers: “Is the application hung or in an unrecoverable state?”

A liveness endpoint typically:
- Confirms the process/event loop can respond.
- Has a short timeout.
- Does not check every external dependency.
- Returns an error when the application is deadlocked, making no progress, or in a state requiring a restart.

If liveness depends on the database, a database outage can cause all instances to restart simultaneously. When the database recovers, applications must boot up again, creating extra load and potentially causing a failure loop. Transient dependencies therefore usually belong in readiness rather than liveness.

### 5.3. Readiness: can the instance accept new requests?

A readiness check answers: “Is this instance eligible to serve traffic at this moment?”

Readiness can verify:
- Startup has completed.
- Worker pools and connection pools are ready.
- The primary database can execute a required query.
- Mandatory dependencies for the checked route are reachable.
- The instance is not in drain/maintenance mode.

If readiness fails, the load balancer/orchestrator should stop sending new requests to the instance according to its built-in mechanism. That does not necessarily mean the process must be restarted.

### 5.4. Startup check: has the application finished starting up?

A large application may need time to:
- Load initial caches.
- Run migrations or warm-up tasks.
- Load models/configuration.
- Initialize pools and connect to dependencies.
- Synchronize required data.

Startup checks distinguish “starting up” from “started but hung.” In orchestrated environments, a startup probe can defer liveness/readiness checks until startup finishes.

### 5.5. Comparison table of liveness, readiness, and startup

| Check | Question | On failure | External dependencies |
|---|---|---|---|
| Liveness | Is the process alive and making progress? | May restart the instance | Usually avoids dependencies prone to transient outages |
| Readiness | Can the instance accept new requests? | Removed from traffic, process kept running | Checks essential dependencies |
| Startup | Has startup completed? | Not put into service yet; wait or handle startup failure | May check resources needed for startup |

Endpoint names are only conventions. What matters is defining consistent responses and consumer actions. `/health`, `/livez`, `/readyz`, `/startupz` do not carry semantics on their own unless the orchestrator/load balancer is configured to use the right endpoints.

### 5.6. Shallow checks, deep checks, and synthetic transactions

**Shallow checks** verify the process or a simple response, quickly and cheaply.

**Deep checks** verify a set of critical dependencies such as the database or cache. Deep checks should have timeouts and only check dependencies that genuinely determine serving capability.

**Synthetic transactions** simulate a user-like action: calling an API with a test account, querying a test record, or reading data through the full flow. Synthetic checks are high-value but can easily cause side effects and consume resources; they require dedicated test data, idempotent operations, or explicit cleanup.

Do not run a heavy business transaction every few seconds from every load balancer. Separate lightweight readiness probes from periodic synthetic monitoring.

### 5.7. Health checks for gRPC and WebSocket

A gRPC backend does not necessarily expose an HTTP GET endpoint. One option is implementing the gRPC Health Checking Protocol with service `grpc.health.v1.Health` and RPC `Check`; probes must understand gRPC/HTTP/2 or go through a well-designed health bridge. An HTTP 200 on a regular web route does not prove a gRPC service can accept and process RPCs.

For WebSocket, HTTP 101 only confirms the Upgrade handshake. If the application needs to confirm message exchange capability, a synthetic monitor should open a WebSocket, send a ping or test message, and verify the pong/response within a timeout. Do not leave a health probe connection open indefinitely; close the session upon completion and avoid creating side effects in the application.

## 6. Designing health endpoints when Nginx acts as a reverse proxy

### 6.1. Separating the Nginx endpoint from the application endpoint

A common design has at least two endpoints:

- **Nginx liveness/status:** answered by Nginx itself, independent of the backend.
- **Application readiness:** proxied by Nginx to the backend's readiness endpoint.

Example:

~~~nginx
http {
    upstream app_backend {
        zone app_backend 64k;
        server 127.0.0.1:8081 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:8082 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app.crt;
        ssl_certificate_key /etc/nginx/tls/app.key;

        location = /health/nginx {
            allow 127.0.0.1;
            allow 10.20.0.0/16;
            deny all;

            access_log off;
            default_type text/plain;
            alias /var/lib/nginx-health/nginx-ok.txt;
        }

        location = /health/app {
            allow 127.0.0.1;
            allow 10.20.0.0/16;
            deny all;

            proxy_connect_timeout 1s;
            proxy_read_timeout 2s;
            proxy_pass http://app_backend/health/ready;
        }

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Meaning:
- `/health/nginx` verifies that the Nginx listener, TLS, virtual host, and location can return a response. It does not check the backend.
- `/health/app` checks the reverse proxy path to the application and the backend readiness endpoint.
- The application should return 200 when ready and 503 when not ready according to the agreed contract.
- Allow only monitoring/load balancers and management hosts to access internal endpoints. Replace example subnets with actual probe sources.

The `/health/nginx` location serves a static file so the access phase can enforce `allow`/`deny` before the static content handler reads the file. Create a marker file containing `nginx-ok` at `/var/lib/nginx-health/nginx-ok.txt` and ensure worker processes have read permission. Avoid replacing `alias` with `return 200` in the same location and relying on `allow`/`deny` there: `return` can terminate the request in the rewrite phase before the access module enforces ACLs. For endpoints answered via `return`, restrict probe sources via firewall/security group or a separate listener.

In the example, the two backends are illustrative addresses. If there is only one backend, do not expect `max_fails`/`fail_timeout` to mark it unavailable under Nginx OSS's passive upstream mechanism; see the section below.

### 6.2. A 200 endpoint from Nginx does not prove upstream health

A location returning a static response is useful for checking the Nginx process and HTTP stack. However, it can still return 200 when:
- All backends have stopped.
- Upstream DNS fails to resolve.
- The backend returns 500 or times out.
- The application has not finished starting up.
- The primary database is unreachable.

Therefore, a load balancer in front of Nginx can use the Nginx endpoint to check the proxy node, but it needs another check if the goal is to know whether the underlying application is ready to receive traffic.

### 6.3. An endpoint proxied to the application checks more layers

When `/health/app` goes through `proxy_pass`, a successful probe can prove:
- The Nginx listener receives the request.
- The virtual host/location is matched correctly.
- Nginx can select an upstream.
- A connection to the backend is established.
- The backend returns a readiness response within the timeout.

However, this endpoint still checks only the specific backend selected for that request. If the upstream has multiple servers, a single probe does not guarantee every server is healthy. Health checks per upstream server or separate per-instance monitoring are needed.

### 6.4. Avoid health endpoints that leak information

A public health endpoint should not return:
- Database hostnames, usernames, or connection strings.
- Secrets/tokens/API keys.
- Stack traces and detailed exceptions.
- Internal paths or sensitive topology.
- A full list of all dependencies with detailed error messages.

For operators, dependency details can be recorded in access-controlled metrics/logs. Clients and load balancers usually only need an overall ready/not-ready status.

### 6.5. stub_status provides Nginx metrics, not application health

If the binary includes `ngx_http_stub_status_module`, you can configure an internal endpoint:

~~~nginx
server {
    listen 127.0.0.1:8080;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Verify compiled modules in the build using `nginx -V`. `stub_status` provides basic connection and request counters such as `Active connections`, `accepts`, `handled`, `requests`, `Reading`, `Writing`, and `Waiting`.

These metrics help observe Nginx load:
- `Active connections` shows the number of active connections at the sampling instant.
- `accepts`/`handled`/`requests` are cumulative counters; deltas over a window must be calculated to determine rates.
- `Reading`/`Writing`/`Waiting` describe connection states at that snapshot.

`stub_status` returns responses from Nginx and does not check the application, database, or individual upstream servers. Do not interpret a 200 from this endpoint as proof of end-to-end health.

## 7. Upstream health checks: passive and active

### 7.1. Passive health checks in Nginx OSS

Nginx Open Source has a mechanism to detect faulty upstreams based on live requests. Important directives on an upstream `server`:

- `max_fails`: number of unsuccessful communication attempts within `fail_timeout` before considering the server unavailable.
- `fail_timeout`: time window used to count failures and duration for which the server is considered unavailable.
- `zone`: shared memory area for upstream group configuration and runtime state across workers.

Example:

~~~nginx
http {
    upstream app_backend {
        zone app_backend 64k;

        server 10.0.1.21:8080 max_fails=3 fail_timeout=15s;
        server 10.0.1.22:8080 max_fails=3 fail_timeout=15s;
    }

    server {
        listen 8080;

        location / {
            proxy_connect_timeout 2s;
            proxy_read_timeout 5s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_pass http://app_backend;
        }
    }
}
~~~

This is a passive health check: Nginx can only evaluate a server when live requests are sent to that server. If no traffic reaches a server, Nginx OSS does not periodically send probes to it on its own.

By default, `max_fails` is 1 and `fail_timeout` is 10 seconds. When there is only one server in an upstream group, `max_fails` and `fail_timeout` are ignored; Nginx does not mark that server unavailable in this way. Check the documentation for your running version before relying on defaults.

### 7.2. What counts as an upstream failure?

What Nginx considers an unsuccessful attempt depends on `proxy_next_upstream` and communication error types. Examples may include:
- Unable to connect to the upstream.
- Timeouts during communication.
- Upstream closing the connection or returning an invalid response.
- HTTP statuses listed in `proxy_next_upstream` such as 502, 503, or 504.

A 200 response whose body says “application degraded” is still a successful response from the HTTP proxy's perspective, unless an active health check or custom logic inspects the semantics. Passive checks do not inherently understand business content.

`proxy_next_upstream` controls when Nginx tries the next server; it is not a suite of health probes. Request retries have limits and depend on the request type. Do not indiscriminately enable retries for non-idempotent write operations, because the request may have already been executed by the first backend before the connection failed.

### 7.3. Active health checks in NGINX Plus

NGINX Plus provides active health checks for upstreams. Nginx sends periodic probes to servers even when no user requests are routed to them.

Illustrative example:

~~~nginx
upstream app_backend {
    zone app_backend 64k;
    server 10.0.1.21:8080;
    server 10.0.1.22:8080;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_backend;
        health_check uri=/health/ready interval=5s fails=3 passes=2;
    }
}
~~~

In the example, NGINX Plus sends requests to the declared health URI. You can adjust the interval, failure count, and consecutive passes to mark a server unhealthy/healthy.

The active `health_check` directive belongs to NGINX Plus. Do not copy this example into Nginx OSS and expect the directive to work. With OSS, use passive failure detection, external monitoring, or another appropriate health check mechanism.

### 7.4. Passive checks and active checks have different limitations

| Characteristic | Passive (Nginx OSS) | Active (NGINX Plus) |
|---|---|---|
| Signal source | User requests | Periodic probes |
| Detects faults without traffic | No | Yes |
| Can check a dedicated health URI | Does not probe URIs on its own | Yes |
| Reflects live requests | Yes | Not completely |
| Generates extra probe traffic | No | Yes |
| Aware of business status | Only when expressed via configured communication errors/statuses | Can validate responses against health-check rules |

Even when using active checks, health endpoints still need good design. An endpoint that always returns 200 from the web server without checking application state can keep a broken backend marked healthy.

## 8. Logs and metrics to explain health check results

### 8.1. Recording processing and upstream timings

HTTP access logs can capture key timing variables:

~~~nginx
http {
    log_format upstream_observe
        'time=$time_iso8601 '
        'host=$host status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'connect_time=$upstream_connect_time '
        'header_time=$upstream_header_time '
        'response_time=$upstream_response_time';

    access_log /var/log/nginx/upstream-observe.log upstream_observe;
}
~~~

How to read them:
- `request_time`: total time Nginx spent processing the request.
- `upstream_connect_time`: time spent establishing a connection to the upstream.
- `upstream_header_time`: time to receive the first byte of the response header from the upstream.
- `upstream_response_time`: time to receive the response from the upstream.
- `upstream_status`: status returned by the upstream.
- `upstream_addr`: upstream address selected.

If Nginx tries multiple upstream servers, some upstream variables may contain multiple values corresponding to the attempts. Read them in order; do not assume there is only one address or one status.

### 8.2. Combining HTTP status with upstream status

| Observation | Investigation direction |
|---|---|
| HTTP 200, upstream_status 200 | Proxy and upstream returned success for that request; does not yet prove all dependencies or routes are healthy |
| HTTP 502, upstream_status 502 or empty | Check connectivity, invalid responses, upstream process, and error logs |
| HTTP 503 | May come from the application, policy, no available upstream, or configured error responses |
| HTTP 504 | Check timeouts, backend queues, slow dependencies, and proxy timeouts |
| HTTP 200 but upstream_response_time increasing | Backend still returns responses, but latency is degrading |
| /health/nginx 200, /health/app 503 | Nginx listener works; application/upstream is not ready or health route is failing |

Do not assign a single root cause solely from a status code. Correlate access logs, error logs, process state, upstream metrics, and application logs by timestamp/request ID.

### 8.3. Metrics to monitor by layer

| Layer | Useful metrics/logs |
|---|---|
| Process | Service state, MainPID, master/worker count, restart count, CPU, memory, file descriptors |
| Listener/network | Listening sockets, connection errors, TLS handshake/certificate expiry, packet drops |
| HTTP | Request rate, status distribution, `request_time`, TTFB, response bytes |
| Upstream | `upstream_addr`/`status`, connect/header/response time, retry count, timeouts, active/passive failures |
| Application | Readiness, error rate, queue depth, thread/event-loop saturation, dependency latency |
| User journey | Synthetic transaction success, end-to-end latency, business operation result |

A green health endpoint does not replace a dashboard of the metrics above. Use health status to answer “should traffic be sent here?”, and use metrics/logs to answer “why did the state change?”.

## 9. Choosing probe intervals, timeouts, and failure thresholds

### 9.1. Probe frequency

Probing too frequently can create unnecessary load:
- A cluster of load balancers can send many health requests to each Nginx node.
- Deep health endpoints may query the database continuously.
- Synthetic transactions may create data or side effects.
- Multiple monitors synchronized in timing can cause probe bursts.

Choose intervals based on desired fault detection time, system capacity, and endpoint cost. Internal process checks can have different intervals than load balancer HTTP checks and independent monitoring synthetic checks.

### 9.2. Timeouts and failure thresholds

A single failed probe does not necessarily mean a broken instance. Network jitter, scheduler pauses, CPU spikes, or GC pauses can cause a brief failure.

Load balancers typically have product-specific parameters such as:
- Interval: spacing between probes.
- Timeout: time to wait for a single probe.
- Unhealthy threshold/fall: consecutive failures before removing an instance.
- Healthy threshold/rise: consecutive successes before returning an instance to service.

Exact names and semantics depend on the load balancer/orchestrator. These are not generic Nginx directives. Read the documentation of the consumer performing the probe.

### 9.3. Recovery and flapping

An instance can continuously flip between healthy and unhealthy if thresholds are too sensitive or a dependency is intermittent. Consequences:
- Load balancer constantly adds/removes nodes.
- Traffic concentrates onto the remaining nodes.
- A just-recovered node receives traffic too early and fails again.
- Alerts repeatedly open/close, causing operational noise.

Use failure and recovery thresholds with hysteresis; set readiness responses to reflect meaningful state; observe latency/error rates before bringing a node back. Do not choose probe counts purely out of habit without calculating total detection and recovery times.

### 9.4. Avoid probes that create failure loops

Do not let a health endpoint call back through the same load balancer or hit a public URL that might route to a different instance. For example, if a node queries `/health` on a shared domain, the load balancer may route the request to another healthy node; the broken node could then mistakenly evaluate itself as healthy.

Probes for an instance should go directly to that instance, preserve the necessary Host/SNI, and clearly identify the upstream/backend being checked.

## 10. Diagnostic table when check layers disagree

| Process check | HTTP check | Application check | Initial interpretation |
|---|---|---|---|
| Fail | Fail | Fail/not running | Nginx service/process stopped or host is down |
| Pass | Fail | May Pass | Problem with listener, firewall, TLS, DNS, virtual host, or HTTP routing |
| Pass | Pass on /health/nginx | Fail on /health/app | Nginx is still serving, but upstream/app is not ready |
| Pass | Pass | Fail on synthetic transaction | Readiness endpoint may be too shallow, or a specific user journey/dependency is failing |
| Pass | Slow or timeout | Internal app endpoint Pass | Check network path, TLS, proxy, queues, or timeouts between monitor and Nginx |
| Pass | Pass | Pass, yet users report errors | Probe is not representative of real user routes, tenants, network regions, or data |

This table is for guiding investigation, not automated conclusions. For example, a process check might fail because the monitoring agent crashed while Nginx is still serving; verify with an independent HTTP probe.

### 10.1. Nginx process active, but HTTP check fails

Check in order:
1. Service state, master/worker processes, and error logs.
2. Listeners on the right IP/port.
3. Firewall, security groups, and network namespaces.
4. TLS certificate, chain, SNI, and expiration.
5. DNS/Host header and selected virtual host.
6. Location, access control, and response status.

Use `curl` from the same network location as the health checker. If local checks succeed while remote checks fail, prioritize checking the network path and firewall.

### 10.2. HTTP check passes, but application check fails

If `/health/nginx` returns 200 while `/health/app` returns 503:
- Check `upstream_addr` and `upstream_status`.
- Read Nginx error logs for connect failures or timeouts.
- Check processes/backend ports on each application node.
- Call the readiness endpoint directly from an allowed network.
- Check mandatory dependencies such as database/cache.
- Verify that the readiness endpoint has proper semantics and does not check non-essential dependencies.

Do not restart Nginx solely because application readiness fails. If the proxy is healthy, the root cause likely lies in the backend or its dependencies.

### 10.3. Application check passes, but user journey fails

A readiness endpoint might only check a database ping while actual functionality also needs cache, a message broker, or an internal API. Correlate the failing route, tenant, region, data, and request ID. Add synthetic transactions for critical journeys, while keeping them separate from basic liveness/readiness.

### 10.4. Distinguishing 502, 503, and 504

- **502 Bad Gateway:** Nginx did not receive a valid upstream response; check connections, resets, protocol mismatches, and backend responses.
- **503 Service Unavailable:** May be due to the application actively reporting not-ready, no available upstreams remaining, maintenance, or another policy.
- **504 Gateway Timeout:** Upstream did not respond within the timeout; check queues, dependency latency, read timeouts, and backend saturation.

Read error logs and upstream timings before drawing conclusions. The same status code can originate from different layers.

## 11. Integration with load balancers and container orchestrators

### 11.1. Load balancer checking Nginx nodes

If a load balancer sits in front of multiple Nginx nodes, its HTTP health check usually needs to confirm that a proxy node can receive traffic. The endpoint should:
- Target the node under evaluation directly.
- Use the proper Host header and TLS SNI.
- Return a stable status when the Nginx node is ready.
- Have suitable timeouts and failure thresholds.
- Not depend on a single backend if the goal is specifically to check the proxy node itself.

If the goal is checking the application pool, the load balancer may need a different health endpoint proxied to the app or active health checks for each upstream server. Clarify whether the consumer intends to remove an Nginx node or an application instance.

### 11.2. Kubernetes liveness, readiness, and startup probes

In Kubernetes:
- A liveness probe failing enough times can cause the container to restart.
- A readiness probe failing removes the Pod from traffic-serving endpoints.
- A startup probe gives the application time to boot before liveness/readiness take effect per configuration.

For a Pod running an Nginx reverse proxy, you may need:
- Liveness checking the Nginx process/internal HTTP endpoint.
- Readiness checking the Nginx listener and ability to serve loaded configuration.
- Separate application readiness for the backend Nginx proxies to.

Do not make the readiness of an Nginx sidecar/edge proxy depend on all backends if the goal is keeping the proxy node in the service pool; design probes according to the Pod's role and routing architecture. Conversely, if a Pod represents an app instance paired with a sidecar, Pod readiness must reflect whether the app can accept traffic.

### 11.3. Container healthcheck does not replace external endpoints

Docker/container runtimes can run a healthcheck command inside the container. That is useful for detecting unresponsive processes or internal endpoints, but it does not prove:
- Ports are properly published to the host.
- Ingress/load balancer routes properly.
- Public TLS/certificates are valid.
- Public DNS points to the right node.
- Users in external networks can connect.

Combine container health with HTTP probes from external networks and application readiness.

## 12. Operational workflow and runbook

### Step 1 — Identify the target under test

Document explicitly whether the health checker is evaluating an Nginx host, an Nginx listener, an upstream server, an application instance, or a user journey.

### Step 2 — Choose the appropriate check

- Process/service: supervisor or host agent.
- HTTP/TLS/vhost: curl or load balancer health checker.
- Application readiness: endpoint exposed by the app through Nginx or directly according to architecture.
- User journey: periodic synthetic transaction.

### Step 3 — Define the response contract

Specify status, body/headers, timeouts, auth/network access, and actions on failure. Do not let multiple consumers interpret the same endpoint differently.

### Step 4 — Check from multiple vantage points

Run locally, from the load balancer network, and from external monitoring. Use the proper hostname/SNI and node address when needed.

### Step 5 — Correlate logs and metrics

Use timestamps/request IDs to correlate process restarts, Nginx error logs, HTTP access logs, upstream timings, and application logs.

### Step 6 — Evaluate failure/recovery thresholds

Calculate fault detection and recovery time from interval, timeout, and probe counts. Avoid flapping and probe overload.

### Step 7 — Canary health policy changes

Change endpoints or thresholds on a single node or small group first. Monitor pool removal counts, false positives, and recovery times.

### Step 8 — Document decisions and review periodically

Record goals, endpoints, owners, consumers, timeouts, expected responses, and runbooks. Review after changes to topology, backends, TLS, DNS, or orchestrator.

## 13. Lab: distinguishing Nginx health and application health

### 13.1. Objectives and topology

The lab uses an Nginx reverse proxy and an application upstream in a staging environment:

~~~text
curl / monitoring
       |
       v
Nginx :443
  |             \
  |              \-- /health/nginx -> static response from Nginx
  |
  +-- /health/app -----------------> app_backend /health/ready
                                      |
                                      +-- application readiness
~~~

The objective is to observe that the two endpoints can produce different results:
- Nginx still accepts requests and answers on its own.
- The backend may be not-ready or unresponsive.
- An HTTP 200 from Nginx does not imply the application is healthy.

Use lab hostnames, certificates, backends, and network addresses. Do not stop production backends to test.

### 13.2. Checking process and configuration

On Linux/systemd:

~~~bash
systemctl is-active nginx
systemctl show nginx -p ActiveState -p SubState -p MainPID
pgrep -a nginx
nginx -t
~~~

Record service state, `MainPID`, master/worker processes, and configuration test results. If the service is active without the expected workers, check the system journal and Nginx error logs.

### 13.3. Checking Nginx's HTTP endpoint

From the proxy node itself, verify the right virtual host and TLS:

~~~bash
curl --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 --max-time 5 -sS \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://app.example.test/health/nginx
~~~

Expected result is HTTP 200 and body `nginx-ok`. If it fails, check listener, certificate, SNI, virtual host, location, and access control.

### 13.4. Checking application readiness through Nginx

Send a request to the proxied endpoint:

~~~bash
curl --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 --max-time 5 -sS \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://app.example.test/health/app
~~~

Expected result when the application is ready is HTTP 200 per the backend contract. If the backend returns 503, the proxied endpoint may return 503. If Nginx cannot connect or the upstream times out, the response may be 502/504 depending on the error.

### 13.5. Comparing when the test backend is not ready

In staging, use a dedicated test backend and stop it following lab procedures or block connections from Nginx to the test port:
- Repeat `/health/nginx`.
- Repeat `/health/app`.
- Read access logs and error logs.
- Inspect `upstream_addr`, `upstream_status`, `upstream_connect_time`, and `upstream_response_time`.

Expected results:
- `/health/nginx` still returns 200 because Nginx handles the endpoint itself.
- `/health/app` fails or returns not-ready because the upstream is not serving.
- The process check may still report `active`.

Restore the test backend, confirm readiness returns 200, and observe how long it takes for Nginx to resume proxying successfully. If the upstream group has multiple backends, test each backend to understand passive health checks and how load balancing distributes requests.

### 13.6. Checking from the load balancer/monitoring network

Repeat the HTTP checks from the exact network path used by the load balancer or monitoring agent. Do not rely only on loopback addresses:
- Verify firewalls/security groups.
- Verify DNS and target IP.
- Keep Host/SNI accurate.
- Test both IPv4 and IPv6 if supported by the service.
- Confirm health endpoints only allow the necessary monitoring sources.

Record process state, endpoint, timings, status, and probe source. Compare local and remote results to identify which layer causes any discrepancy.

## 14. Practice exercises with suggested answers

### Exercise 1 — Service active, but website unreachable

`systemctl` reports Nginx is active, yet curl to HTTPS fails.

**Hint:** A process check only confirms service state. Check workers, listening sockets, firewall, TLS certificate, SNI, virtual host, and error logs.

### Exercise 2 — Nginx health 200, API failing

`/health/nginx` returns 200, while the API returns 502.

**Hint:** Nginx's endpoint does not depend on the backend. Check the upstream process, port, connect timeout, upstream response, and error logs. Add a proxied application readiness endpoint.

### Exercise 3 — Readiness 503, process still healthy

The application returns 503 on `/health/ready` because the primary database cannot be reached.

**Hint:** The instance is not ready to accept traffic if the database is a mandatory dependency. Readiness can fail and remove the instance from the pool; restarting the process is not necessarily required. Liveness should avoid depending on transient database outages.

### Exercise 4 — Liveness check continuously restarting every instance

The database goes down, the liveness endpoint checks the database, and all Pods get restarted.

**Hint:** Liveness is conflating dependency availability with process liveness. Move dependency checks to readiness/deep health; liveness should check whether the application is still making progress and capable of self-recovery.

### Exercise 5 — HTTP 200, but wrong content

The health checker only checks status code. Nginx returns 200 from the default virtual host even though the application hostname is misconfigured.

**Hint:** Check the exact Host/SNI using the hostname URL and `curl --resolve`. Validate body/headers or a response marker to confirm the right virtual host.

### Exercise 6 — stub_status returns 200

`/nginx_status` returns 200 and `Active connections` has a value.

**Question:** Can we conclude the backend is healthy?

**Hint:** No. `stub_status` provides Nginx connection/request counters; it does not call the application or its dependencies.

### Exercise 7 — Nginx OSS does not detect a dead backend without traffic

An upstream server stopped, but no new requests went to it; the dashboard has not reported an error yet.

**Hint:** Passive health checks only observe live requests. Use NGINX Plus active checks or external monitoring probing each backend if detection while idle is required.

### Exercise 8 — HTTP 200, but the application is degraded

The backend returns 200, yet the body states a degraded status; passive upstream handling still treats the response as successful.

**Hint:** Passive checks evaluate communication and configured statuses, without understanding business semantics. Design the readiness endpoint to return a status matching the contract, or use active health checks with response matching.

### Exercise 9 — Flapping health status

A node is repeatedly removed from and re-added to the load balancer.

**Hint:** Check timeouts, intervals, failure/recovery thresholds, network jitter, dependency latency, and probe load. Tune hysteresis rather than blindly increasing timeouts.

### Exercise 10 — Local probe passes, external probe fails

`curl` on the Nginx node succeeds, but the load balancer does not mark it healthy.

**Hint:** Check network path, firewall, port publishing, routing, DNS, TLS/SNI, IPv4/IPv6, and the health endpoint allowlist. Local success does not prove external reachability.

## 15. Health check design and operations checklist

- **Target:** Is the health check evaluating a process, Nginx node, upstream server, application instance, or user journey?
- **Consumer:** Who uses the result — systemd, load balancer, orchestrator, monitoring, or operators?
- **Process:** Are service state, master/worker processes, and restart counts checked?
- **Listener:** Is the port verified to be listening on the required interfaces?
- **HTTP:** Are TCP, TLS, Host/SNI, status, body, and latency verified?
- **Application:** Does readiness reflect dependencies truly required for requests?
- **Liveness:** Are mass restarts avoided when external dependencies have outages?
- **Startup:** Are slow-starting applications distinguished from hung processes?
- **Endpoints:** Are Nginx self-checks and application readiness clearly separated?
- **Upstream:** Are passive checks, `max_fails`, `fail_timeout`, and single-server group limitations understood?
- **NGINX Plus:** If using active `health_check`, have edition and directive support been verified?
- **Logging:** Are status, `request_time`, `upstream_addr`/`status`, and upstream timings recorded?
- **Security:** Are health endpoints restricted by source and free of leaked secrets/topology?
- **Probe load:** Do intervals/deep checks/synthetic transactions avoid creating significant load?
- **Thresholds:** Do timeouts, failure thresholds, and recovery thresholds prevent flapping?
- **Vantage points:** Are checks run locally, from the load balancer network, and from external monitoring?
- **Runbooks:** When a check fails, do operators know the investigation steps and the owner of each layer?
- **Canary:** Are endpoint/threshold changes tested on a single node or small group first?

## 16. Summary

1. **Process checks confirm the service/process, not that the website works.** The master process running does not prove listeners and workers handle requests properly.
2. **HTTP checks verify the HTTP/TLS path to an endpoint.** You must verify the correct Host/SNI, status, body, and latency.
3. **Application checks verify the ability to serve actual work.** Readiness may depend on essential dependencies and startup completion.
4. **Liveness, readiness, and startup trigger different actions.** Liveness may restart, readiness removes from traffic, and startup allows boot time.
5. **Separate Nginx health from application health.** An Nginx endpoint returning 200 does not prove the backend is ready.
6. **Nginx OSS primarily detects failing upstreams passively.** NGINX Plus has active health checks; passive checks require live requests to observe.
7. **`stub_status` provides Nginx metrics.** It is not an endpoint for checking applications or dependencies.
8. **Correlate status with timings and logs.** `upstream_status`, `upstream_connect_time`, `upstream_header_time`, and `upstream_response_time` help isolate errors.
9. **Design probes with timeouts and hysteresis.** Overly high frequency or overly sensitive thresholds can generate load and flapping.
10. **Test from the proper network path.** Local success does not prove reachability by load balancers or external users.

A system can report the Nginx process healthy, the HTTP endpoint healthy, and application readiness unhealthy at the same time. This is not a contradiction: each check answers a different question. Defining clear consumers and actions for each check helps operations avoid unnecessary restarts, avoid sending traffic to broken backends, and diagnose incidents at the exact layer involved.

**Official references:**

- [Nginx HTTP Upstream module — server health and passive failure detection](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx Proxy module — proxy_next_upstream and timeout directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx stub_status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [NGINX Plus — Active Health Checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [gRPC — Health Checking Protocol](https://github.com/grpc/grpc/blob/master/doc/health-checking.md)
- [systemd — systemctl manual](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)
- [Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck)
