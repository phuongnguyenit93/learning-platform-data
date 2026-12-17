# Passive Failure Detection with max_fails and fail_timeout

## 1. Why Must a Reverse Proxy Detect Failing Backends?

In the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy in front of multiple backends. Beyond configuring virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, operators must also account for caching, WebSocket, gRPC, access policies, rate limiting, logging, and troubleshooting.

Suppose three API instances serve the application together:

```text
Client
   |
   v
Nginx reverse proxy
   |---- api-1: 10.0.0.11:8080 (healthy)
   |---- api-2: 10.0.0.12:8080 (unreachable)
   '---- api-3: 10.0.0.13:8080 (healthy)
```

If Nginx continues distributing requests to `api-2` just like the other instances, a portion of requests will hit refused connections or timeouts. Nginx can **observe failed upstream communication attempts** and temporarily stop selecting a server whose failures exceed a threshold. This mechanism is called **passive failure detection** (*passive health checking*).

Two central parameters on the `server` directive inside `upstream`:

- `max_fails`: the number of unsuccessful communication attempts allowed within a time window before the backend is considered unavailable.
- `fail_timeout`: defines both **the duration of the failure-counting window** and **the duration the backend is considered unavailable** after reaching the threshold.

After this lesson, you will be able to:

1. Write an `upstream` configuration with `max_fails` and `fail_timeout` in the correct context.
2. Distinguish **counted upstream failures** from normal HTTP business errors.
3. Explain the relationship between `proxy_next_upstream` (retry) and passive failure tracking.
4. Understand the limitations of an upstream group with only **one backend**, multiple Nginx workers, and multiple Nginx instances.
5. Practice stopping a backend, observing requests being retried, and seeing the backend re-enter selection.
6. Diagnose issues using `$upstream_addr`, `$upstream_status`, error logs, and test requests, rather than treating every 502/503 as the same health state.

> **Scope:** Examples in this lesson are HTTP reverse proxies using `ngx_http_upstream_module` with `proxy_pass`. TCP/UDP (`stream`) modules, gRPC, FastCGI, Ingress Controller, and NGINX Plus have different directives or health-check mechanisms. Do not copy this HTTP configuration verbatim to other protocols without checking the corresponding module.

## 2. Passive Health Check vs. Active Health Check

### 2.1. Passive Failure Detection

Nginx **does not need to continuously send separate probe requests**. It relies on real client requests to record:

1. Can the backend accept a connection?
2. Does the backend return a valid response in time?
3. Is a configured HTTP error type considered an unsuccessful communication attempt?

When a server accumulates enough failures to meet the threshold, Nginx temporarily removes that server from the candidate selection pool. After the `fail_timeout` interval, the server may be selected again; subsequent real requests let Nginx observe whether it has recovered.

```mermaid
flowchart TD
    A["Backend is eligible for selection"] --> B["Client request is routed to backend"]
    B --> C{"Upstream attempt result?"}
    C -->|Success / non-counted error| A
    C -->|Counted failure| D["Record failure within fail_timeout window"]
    D --> E{"Reached max_fails?"}
    E -->|No| A
    E -->|Yes| F["Temporarily mark backend unavailable"]
    F --> G["fail_timeout period elapses"]
    G --> A
```

The diagram only outlines the lifecycle of a single peer; whether the client request is **retried on another peer** is a separate decision influenced by `proxy_next_upstream`, available peers, the HTTP method, and when the error occurs.

### 2.2. Active Health Checking

*Active health checking* periodically sends probes to an endpoint such as `/healthz`, evaluates the response, and adds or removes the backend from the selection rotation. The built-in active health check feature of NGINX Plus has different characteristics and support scope compared to the passive mechanism common in Nginx Open Source; many systems also perform active checks externally from Kubernetes, load balancers, or monitoring tools.

| Criterion | Passive health checking | Active health checking |
| --- | --- | --- |
| Observation source | Real requests to upstream | Separate scheduled probes |
| When backend receives little traffic | May detect failures slowly | Can still check periodically |
| Conclusion criteria | Connection errors, timeouts, counted response types | Endpoint contract and probe conditions |
| Cost | Requires no separate probes, though some real requests may fail | Costs probe requests; easier to check readiness |
| When exclusion expires | May retry backend when a request arrives | May wait for probe to pass depending on mechanism |
| What it does not prove | That the backend is business-ready | A simple probe does not guarantee every API is healthy |

**Do not equate "backend has an open TCP port" with "service is ready to handle business logic."** A server can still return 200 for `/healthz` while failing on a critical API; conversely, many 404s caused by clients sending wrong URLs do not mean the backend is broken.

## 3. Syntax of max_fails and fail_timeout in upstream

Minimal example:

```nginx
http {
    upstream api_pool {
        server 10.0.0.11:8080 max_fails=3 fail_timeout=15s;
        server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
        server 10.0.0.13:8080 max_fails=3 fail_timeout=15s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Inside `upstream`, `server` is a **simple directive** used to declare a peer; `max_fails` and `fail_timeout` are parameters of that directive. Placing them in the wrong context, such as:

```nginx
# WRONG: upstream-server max_fails/fail_timeout parameters cannot be used in an HTTP location.
location /api/ {
    max_fails 3;
    fail_timeout 15s;
    proxy_pass http://api_pool;
}
```

will be invalid. They must be placed on the `server` line inside the `upstream` block.

### 3.1. max_fails: Communication Failure Threshold

`max_fails=3` means Nginx tracks unsuccessful communication attempts with **that specific peer**; upon reaching the threshold within the `fail_timeout` interval, the peer is considered unavailable for the corresponding duration.

Example:

```nginx
server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
```

Proper mental model:

- Counts **unsuccessful upstream communication attempts**, not simply every 4xx/5xx response visible to the client.
- Applies **per peer**; `api-2` being excluded does not automatically exclude `api-1` or `api-3`.
- Do not assume this always means "three consecutive requests" strictly as seen by the user. Observation is based on failures within the configured window, with actual state handling managed by the upstream module.

The default value of `max_fails` for a typical HTTP upstream server is **1**. Setting `max_fails=0` **disables failure counting under this mechanism** for the peer. This is not an option to apply broadly if you want to isolate broken peers.

### 3.2. fail_timeout Serves Two Different Roles

With:

```nginx
server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
```

`fail_timeout=15s` acts as both:

1. **A 15-second observation window:** the time period during which failed communication attempts are counted to evaluate the `max_fails` threshold.
2. **A 15-second temporary exclusion period:** once Nginx judges the peer unavailable, it temporarily avoids routing requests to that peer for this duration.

These are **two purposes of the same parameter**, not two separate configuration values. If unconfigured, `fail_timeout` typically defaults to **10 seconds**.

### 3.3. Configuration Comparison Table

| Peer configuration | Interpretation |
| --- | --- |
| `server 10.0.0.11:8080;` | Defaults to `max_fails=1`, `fail_timeout=10s` in a multi-peer upstream |
| `server 10.0.0.11:8080 max_fails=3 fail_timeout=15s;` | Threshold of 3 failures in 15 seconds; once reached, temporarily excluded for 15 seconds |
| `server 10.0.0.11:8080 max_fails=1 fail_timeout=30s;` | A single failure is enough to exclude for 30 seconds; sensitive to transient glitches |
| `server 10.0.0.11:8080 max_fails=5 fail_timeout=5s;` | Requires multiple failures in a short window; may isolate less under low traffic |
| `server 10.0.0.11:8080 max_fails=0;` | Disables passive failure counting via `max_fails` for this peer |

**There is no single optimal pair of numbers for every application.** `max_fails=1 fail_timeout=30s` can protect quickly against a genuinely dead backend, but will exclude a peer for too long over a transient connection blip. Conversely, `max_fails=5 fail_timeout=5s` may cause many real requests to fail before reaching the threshold on a low-traffic system.

## 4. Timeline Progression Example

Suppose `api-2` is configured with:

```nginx
server 10.0.0.12:8080 max_fails=3 fail_timeout=15s;
```

And Nginx observes the following failed attempts (conceptual illustration):

| Time | Event on api-2 | Impact |
| --- | --- | --- |
| `t = 0s` | Unreachable, attempt 1 | Failure recorded |
| `t = 4s` | Unreachable, attempt 2 | Continues recording |
| `t = 7s` | Unreachable, attempt 3 | Reaches threshold within 15-second window |
| Immediately after threshold | Peer is deemed temporarily unavailable | Typically not selected for new requests during exclusion |
| After exclusion period | Peer may return to candidate list | Only the next real request observes whether it recovered |

Without enough failures inside the configured window, you cannot infer that a peer will be excluded merely because it "failed many times over the whole day." Nor can you conclude a peer **is healthy** when the temporary exclusion expires: you only know Nginx may allow trying it again.

```text
Healthy/eligible    Failure threshold met   Excluded             Eligible to retry
      |-------------------->|------------------------>|---------------->
                             max_fails                 fail_timeout
```

### 4.1. Why Isn't fail_timeout a Probe Interval?

Nginx does not send a dedicated request to the server right at the 15-second mark simply because `fail_timeout` expired. In a passive mechanism, **real traffic** or an active check at another layer is needed to observe recovery.

If the peer recovers during the exclusion period, it still may not be used immediately. If the peer has not recovered when the exclusion window ends, a new attempt may fail and the peer will continue to be evaluated per configuration.

## 5. When Is an Attempt Counted as a Failure?

This is the key point of the lesson. `max_fails` does not count every HTTP error response alike. For HTTP proxying, Nginx relies on **cases considered unsuccessful upstream communication**; these are tightly coupled with the `proxy_next_upstream` mechanism.

Example:

```nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
}
```

Meaning of the main groups:

| Case | Counted as an unsuccessful attempt? | Notes |
| --- | --- | --- |
| `error` | **Yes**, always considered an unsuccessful attempt | Error establishing connection, sending request, or reading upstream response headers |
| `timeout` | **Yes**, always considered an unsuccessful attempt | Timeout when connecting, sending request, or reading response headers |
| `invalid_header` | **Yes**, always considered an unsuccessful attempt | Empty or invalid response header from upstream as parsed by Nginx |
| Upstream returns HTTP `500` | **Only if** `http_500` is listed in `proxy_next_upstream` | A 500 does not mark the peer failed by default |
| Upstream returns HTTP `502` | **Only if** `http_502` is listed | Distinguish a 502 returned by upstream from a 502 generated by Nginx on connect error |
| Upstream returns HTTP `503` | **Only if** `http_503` is listed | May reflect overload or service outage |
| Upstream returns HTTP `504` | **Only if** `http_504` is listed | Depends on how upstream emits the code |
| Upstream returns HTTP `429` | **Only if** `http_429` is listed | Usually rate limiting; weigh carefully before excluding an entire backend |
| Upstream returns HTTP `403` or `404` | **No**, not considered an unsuccessful attempt under this mechanism | Unauthorized or wrong-path requests should not mark a peer broken |

**Core rule:** `error`, `timeout`, and `invalid_header` are always treated as unsuccessful communication **even when omitted from `proxy_next_upstream`**. Codes `500/502/503/504/429` are counted under this mechanism only if explicitly listed. `403` and `404` are never counted as peer failures.

The status that **the client ultimately receives** is also affected by retries, error interception, and subsequent backend selection; it does not map one-to-one with a single peer's failure count.

### 5.1. Distinguishing Upstream Error Responses from Proxy-Generated Errors

For example, the backend genuinely returns:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain

temporarily overloaded
```

If the configuration includes `proxy_next_upstream http_503;`, Nginx can count this as an unsuccessful communication attempt and consider another backend when retry conditions allow.

Conversely, if Nginx cannot connect to `10.0.0.12:8080`, Nginx may generate `502 Bad Gateway` for the client when no alternative is available. Here, the **connection failure** is an `error` case that gets counted; you should not assume an HTTP 502 response arrived from upstream merely because the client saw 502.

### 5.2. Do Not Mark Peers Broken for Every Business Error

A healthy API can still return:

- `404` when a client requests a nonexistent resource;
- `403` when a user lacks permission;
- `429` when enforcing user quota or rate limits.

If we treat all these codes as broken backends, Nginx could shift traffic to other instances simply because clients hit bad URLs or exceed quotas. Retrying 429 requests across peers can also risk **weakening rate-limiting policies** if quotas are local to each backend. Choose which status codes count as failures based on service semantics, not merely because a code is in 4xx/5xx.

## 6. max_fails Is Not the Same as Retry Count

There are two related yet **distinct** decisions:

1. **Evaluating peer state:** does an upstream attempt count as unsuccessful and increment toward the `max_fails` threshold?
2. **Handling the current client request:** is Nginx allowed to try another peer before sending a response to the client?

The second decision is governed by `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout`, the HTTP method/request body, and whether the response has already started streaming to the client.

Example:

```nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

- `proxy_next_upstream` specifies which conditions permit moving to another peer; listed HTTP codes also participate in failure accounting as in Section 5.
- `proxy_next_upstream_tries 2;` caps the number of upstream attempts for **a single request**. It does not mean `max_fails=2`.
- `proxy_next_upstream_timeout 5s;` caps the time budget allowed for trying alternative peers, **not a general deadline for every activity of the request**.
- If part of the response has already been sent to the client, Nginx **cannot safely switch to another upstream to rewrite what was already sent**.
- If no suitable peer remains or retry limits are exceeded, the client may still receive an error.

```mermaid
flowchart LR
    A["Client GET /api/orders"] --> B["Select api-2"]
    B --> C["Connection failed"]
    C --> D["Record passive failure for api-2"]
    C --> E{"Retry still allowed?"}
    E -->|Yes| F["Try api-1"]
    F --> G["200 OK to client"]
    E -->|No| H["Error to client"]
```

From the client's perspective, a request may succeed with **200** after a retry even though one backend failed and had its failure counter incremented. Therefore, monitoring only the 5xx rate returned to clients will **miss upstream failures masked by retries**.

### 6.1. POST, PATCH, and Side Effects

Retrying a request with side effects (placing orders, payments, writing data) can cause **duplicate operations**. By default, Nginx restricts passing non-idempotent requests such as POST, LOCK, and PATCH to another peer once the request has been sent to an upstream. Depending on configuration and error timing, cases where the request has not yet been sent may be handled differently.

The `non_idempotent` option of `proxy_next_upstream` enables broader retry behavior for these methods, but **should not be enabled just to reduce 502s**: the backend may have already processed the operation while the response was lost before reaching Nginx.

For write operations, you must design **idempotency keys, transactions, and deduplication on the backend** before deciding on retries at the gateway. `max_fails` is a peer-selection mechanism, not an exactly-once business execution guarantee.

### 6.2. Streaming, WebSocket, and Already-Started Responses

Large file downloads, Server-Sent Events, or WebSockets can be long-lived. Once response headers/body or a WebSocket stream have been sent to the client, switching to another peer mid-stream is generally not feasible via a simple HTTP retry. Passive health and new peer selection can help subsequent requests, but cannot "rescue" an already broken active session.

If the application uses gRPC, you must refer to its specific directives (`grpc_next_upstream` and the corresponding module's upstream mechanics) rather than assuming HTTP proxy `proxy_next_upstream` applies directly.

## 7. Special Caveat: Only One Server in upstream

An important trap:

```nginx
upstream api_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=30s;
}
```

When an upstream group contains only **a single server**, Nginx HTTP upstream normally **ignores `max_fails` and `fail_timeout` for marking that server unavailable**; that server is not temporarily excluded via the passive fail counter as in a multi-peer group.

Practical reason: if the sole server were excluded, there would be nowhere else to send requests. Do not test a single-peer upstream and conclude `max_fails` is broken just because Nginx keeps trying to connect to that server.

To learn how temporary exclusion works, use **at least two usable servers in the upstream configuration** and explicitly verify which peer actually receives requests. In production, if you have only one backend, availability must be addressed at the architecture layer (multiple instances, load balancer, failover, application-level circuit breaker) rather than expecting these two parameters to create availability from a single server.

## 8. Multiple Nginx Workers: How Is Failure State Shared?

Nginx typically runs one master and multiple workers. If upstream state is not placed in shared memory, failure counts and the timestamp when a peer is considered unavailable may be maintained **independently per worker**.

Scenario:

```text
              Nginx master
                   |
        +----------+----------+
        |                     |
     Worker A              Worker B
   fail count api-2      fail count api-2
        |                     |
        +----------+----------+
                   |
                api-2
```

If worker A has observed enough failures while worker B has not, the two workers may make different selection decisions. In low-traffic labs, this can make it look like "the peer was just excluded yet the next request still hit the failing peer."

Nginx supports a **shared memory zone for an upstream group** on supported versions/modules:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

`zone api_pool 64k;` allocates a shared memory region so workers within **the same Nginx instance** share configuration/runtime state of the upstream group, making peer observation more consistent. The zone size must be large enough for the peer count and actual configuration; `nginx -t` helps catch certain configuration/sizing errors.

**Limitation:** a zone does not synchronize failure counters between two independent Nginx hosts or separate pods. If two edge proxies sit behind a load balancer, they can still hold different views of a backend.

## 9. Reference Configuration for an HTTP Reverse Proxy with Two Backends

The example below is placed in the main Nginx file of an illustrative environment:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    log_format upstream_health
        '$remote_addr "$request" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_response_time="$upstream_response_time" '
        'request_time=$request_time';

    upstream api_pool {
        zone api_pool 64k;

        # Two backends so passive failure detection is meaningful.
        server 127.0.0.1:9001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/api-upstream-health.log upstream_health;

        location /api/ {
            # Preserve the /api/ prefix when not rewriting the URI.
            proxy_pass http://api_pool;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 1s;
            proxy_send_timeout 5s;
            proxy_read_timeout 5s;

            # Allow trying another peer on network/timeout errors
            # or upstream HTTP 502/503/504.
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }
    }
}
```

**Explanation of choices:**

- `max_fails=2 fail_timeout=10s` provides a short observation window and temporarily excludes a peer once enough failed communication attempts occur.
- `zone` shares state across workers within the same instance.
- `proxy_next_upstream_tries 2` bounds retries per request; it prevents switching peers indefinitely.
- `proxy_connect_timeout 1s` avoids waiting too long on new connections to an unresponsive backend. This is a lab example, not an absolute production recommendation.
- `proxy_read_timeout 5s` is the timeout **between two successive read operations**, not the total time to download a response. Long-lived streaming backends require different policies.
- Codes `502/503/504` are counted when **returned by upstream** because they are declared in `proxy_next_upstream`. `404` still does not mark a peer failed.
- `proxy_set_header Connection "";` clears the Connection field on the upstream request, suitable for connection reuse in appropriate HTTP/1.1 configurations. For true upstream keepalive, connection management must also be configured and evaluated per Nginx version.
- `access_log` records the final request outcome along with the chain of upstreams attempted. `$upstream_addr` and `$upstream_status` can contain **multiple values** when a request is tried across multiple peers.

In environments where `nginx.conf` already contains `http { ... }`, **do not** paste an entire `http` block inside another `http` block. Place `log_format` and `upstream` in `http`, `server` inside `http`, and inspect all `include` files being loaded.

### 9.1. Why Not Always Add http_500 or http_429?

`http_500` may indicate a severe outage, or it may be a deterministic business error from input data that occurs on every backend. Blindly retrying adds load without increasing the chance of success.

`http_429` may represent **intentional rate limiting**. Trying another server can defeat quota protection if rate-limit state is not shared. Therefore, treat these codes as peer-failure signals only when the backend contract and orchestration strategy truly require it.

## 10. Lab: Stopping One Backend and Observing fail_timeout

This lab uses **two simple Python HTTP servers** as backends and a dedicated Nginx instance for testing. All services bind to loopback so test directories are not exposed to the network.

> The commands below are instructions for learners to run **in a lab environment**, not commands to execute on live production infrastructure. Pick ports that do not conflict with existing services and work only inside the test directory.

### 10.1. Prepare Two Backends in Two Terminals

Create return payloads:

```bash
mkdir -p /tmp/nginx-passive-a /tmp/nginx-passive-b
printf 'backend-a\n' > /tmp/nginx-passive-a/index.html
printf 'backend-b\n' > /tmp/nginx-passive-b/index.html
```

Terminal A:

```bash
cd /tmp/nginx-passive-a
python3 -m http.server 19001 --bind 127.0.0.1
```

Terminal B:

```bash
cd /tmp/nginx-passive-b
python3 -m http.server 19002 --bind 127.0.0.1
```

Verify each backend while both are running:

```bash
curl -i http://127.0.0.1:19001/
curl -i http://127.0.0.1:19002/
```

Expected output: HTTP 200, with bodies `backend-a` and `backend-b` respectively. If Python is not installed, you can substitute any lab HTTP server returning 200 at `/`; the goal is to be able to intentionally stop one of the two backends.

### 10.2. Dedicated Nginx Configuration File for the Lab

Save the following content to `/tmp/nginx-passive-lab.conf` using an editor on the lab machine:

```nginx
worker_processes 2;
pid /tmp/nginx-passive-lab.pid;
error_log /tmp/nginx-passive-lab-error.log notice;

events {
    worker_connections 512;
}

http {
    log_format upstream_demo
        '"$request" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time"';

    access_log /tmp/nginx-passive-lab-access.log upstream_demo;

    upstream demo_pool {
        zone demo_pool 64k;

        server 127.0.0.1:19001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:19002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://demo_pool;

            proxy_connect_timeout 1s;
            proxy_read_timeout 3s;

            proxy_next_upstream error timeout;
            proxy_next_upstream_tries 2;
        }
    }
}
```

Validate and start **specifically the lab instance**:

```bash
sudo nginx -t -c /tmp/nginx-passive-lab.conf
sudo nginx -c /tmp/nginx-passive-lab.conf
```

If a lab Nginx process with the same PID/port is already running, do not start another one; reload it after validating the configuration. When the lab finishes, stop this exact process:

```bash
sudo nginx -s quit -c /tmp/nginx-passive-lab.conf
```

### 10.3. Observe Load Balancing While Both Backends Are Healthy

Send multiple requests:

```bash
for i in 1 2 3 4 5 6; do
  curl -sS http://127.0.0.1:18080/
done

# Read the lab instance's log.
tail -n 30 /tmp/nginx-passive-lab-access.log
```

With the default round-robin algorithm and two healthy backends, you will generally see both `backend-a` and `backend-b` selected across requests. Do not treat the exact body ordering in examples as a strict contract, because connections, workers, retries, and runtime state can affect what you observe.

### 10.4. Stop Backend A and Trigger Passive Failures

In Terminal A, press **Ctrl+C** to stop the server on port 19001. Terminal B remains running.

Send a burst of requests within a short span:

```bash
for i in 1 2 3 4 5 6 7 8; do
  curl -sS -o /dev/null -w 'request=%{http_code}\n' \
    http://127.0.0.1:18080/
done

tail -n 50 /tmp/nginx-passive-lab-access.log
tail -n 50 /tmp/nginx-passive-lab-error.log
```

What to look for:

1. A few times, Nginx tries `127.0.0.1:19001` and encounters **connection refused**, which increments the peer's failure counter.
2. With `proxy_next_upstream error timeout` and peer B healthy, the request can next try `127.0.0.1:19002` and return 200; thus the client **does not necessarily see 502**.
3. Once peer A accumulates two unsuccessful communication attempts within the 10-second window, Nginx temporarily marks A unavailable. During the exclusion period, new requests generally go to B.
4. The `upstream_addr` log may show a list of two addresses when a retry occurs: this is clearer evidence than looking only at the client's final status.

Because scheduling and actual elapsed time affect attempt counts, **do not treat the loop iteration number as the exact moment a peer is excluded**. Rely on logs and timestamps for correlation.

### 10.5. Check After fail_timeout Expires

Leaving A **still stopped**, observe after roughly 10 seconds from when it was temporarily excluded:

```bash
# Run after the peer exclusion period has ended.
curl -i http://127.0.0.1:18080/
tail -n 30 /tmp/nginx-passive-lab-error.log
```

Nginx can try A again once A becomes eligible, and then record another failure if the connection is still refused. **The very first request right after the mark does not necessarily hit A**; selection also depends on distribution and peer state.

Restart Python HTTP server A on port 19001; once eligible to be retried, requests through Nginx can show the `backend-a` body again. Inspect the logs for evidence.

### 10.6. Extended Experiments

- Change `max_fails` from 2 to 1 and compare how fast A is excluded when stopped.
- Change `fail_timeout` from 10s to 30s and compare the exclusion duration and when the peer can be retried.
- Temporarily remove `zone demo_pool 64k;` to see how observations can differ between two workers; **do not infer thresholds from a single isolated request**.
- Use **one** backend in `upstream` and verify the difference in exclusion behavior.
- Configure a backend to return a valid HTTP 404 and observe that 404 **does not** cause Nginx to treat the peer as failed under this passive health mechanism.

Every lab change requires:

```bash
sudo nginx -t -c /tmp/nginx-passive-lab.conf
sudo nginx -s reload -c /tmp/nginx-passive-lab.conf
```

## 11. Practical Observation Using Access Logs and Error Logs

### 11.1. Variables to Log

| Variable | Meaning |
| --- | --- |
| `$status` | Final HTTP code Nginx sends to the client; can be 200 even if a prior peer failed |
| `$upstream_addr` | List of upstream addresses contacted; can contain multiple values on retries |
| `$upstream_status` | Statuses corresponding to each upstream interaction, useful for seeing retry chains |
| `$upstream_connect_time` | Time spent connecting to upstream |
| `$upstream_header_time` | Time until upstream headers are received, if any |
| `$upstream_response_time` | Upstream interaction time |
| `$request_time` | Request processing time in Nginx |
| `$request_id` | ID for correlating logs when used consistently across hops |

A single request can have **multiple upstream entries** in `$upstream_*` variables when Nginx tries several backends. Values also depend on the failure mode: not every failing peer produces a readable HTTP response status.

Because `max_fails` affects a peer across **multiple requests**, what you need to observe is **a sequence of events over time** rather than a single log line.

### 11.2. Error Logs Help Identify the Error Type

Some familiar signatures:

```text
connect() failed ... while connecting to upstream
upstream timed out ... while connecting to upstream
upstream timed out ... while reading response header from upstream
upstream sent invalid header ... while reading response header from upstream
no live upstreams while connecting to upstream
```

These are **illustrative message formats**; exact wording and error codes depend on version, OS, and scenario. When seeing `no live upstreams`, check whether suitable peers are exhausted, peers are temporarily excluded, or other selection constraints apply. Do not jump to concluding all backends are actually down.

### 11.3. Config Validation Differs from Runtime State Inspection

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` verifies syntax, context, and configured resources to open; `nginx -T` prints configuration read from disk files and `include`s. **Neither command proves a backend is alive or displays current passive failure counters.**

For many applications, accurately measuring peer health requires gathering additional metrics from backends, centralized logs, monitoring systems, or Nginx tools/editions that expose appropriate status APIs. Do not assume every Nginx Open Source build has a dashboard showing per-peer passive health counters.

## 12. Choosing Reasonable Thresholds in Operations

### 12.1. Factors to Consider

| Factor | Impact on selection |
| --- | --- |
| Traffic per peer | Low traffic may struggle to reach a high `max_fails` within a short window |
| Network stability | Transient glitches make a threshold of 1 overly sensitive |
| Backend recovery time | Too long a `fail_timeout` wastes recovered capacity |
| Remaining healthy instances | Excluding a peer can shift load onto others and cause cascading failures |
| Connection/response latency | Too short a timeout creates false positives |
| Idempotent vs. write API | Retries must control the risk of duplicate operations |
| Caching or long-lived streams | Some requests cannot be retried after the response has started |
| Multiple Nginx workers/replicas | Consider `zone`, and watch independent instances separately |

Setting "`max_fails` very low and `fail_timeout` very long" is not always good. Testing through real incidents or bounded chaos tests helps tune thresholds to the system's SLA/SLO.

### 12.2. Tuning Configuration by Service Type

For frequently accessed idempotent web APIs, you can prioritize fast detection and bounded retries. For a reporting service generating large files or long polling, `proxy_read_timeout` must be wide enough and retries restricted; otherwise, Nginx may mistake a slow-streaming response for a peer failure even though the backend is legitimately computing results.

For WebSockets, once the protocol is upgraded, a long-lived connection cannot "switch upstreams" mid-session via `proxy_next_upstream` alone. `max_fails` helps evaluate future connections/requests, not automatically recover broken sockets.

### 12.3. Do Not Turn Passive Health into Infinite Failover

Suppose backends A and B are both overloaded and returning 503; `proxy_next_upstream http_503;` can cause a single request to hit both backends. Under high traffic, retries create extra work at the system's weakest moment.

Measures to combine:

- Limit retry attempts and retry duration.
- Retry only safe requests with controlled side effects.
- Set timeouts per endpoint characteristics rather than setting them uniformly too short.
- Limit concurrency/requests appropriately and protect backends from cascading failures.
- Have readiness/liveness and active monitoring at the orchestration layer when needed.
- Track both **pre-retry upstream errors** and **final client-facing errors**.

## 13. Common Pitfalls

| Symptom | Possibility | How to investigate |
| --- | --- | --- |
| `max_fails=1` is set, yet a dead backend is still called repeatedly | Only **one server** in upstream, or insufficient actual isolation | Check peer count, `upstream` context, and logs |
| Many 404 requests yet peer is never excluded | 404 is not an unsuccessful attempt under this mechanism | Check upstream responses and the rules in Section 5 |
| Client sees 200 but error log shows connection refused | Retry succeeded on another peer | Check `$upstream_addr` and `$upstream_status` |
| Backend returns 503 repeatedly without being marked failed | `http_503` not configured in `proxy_next_upstream` | Review failure-counted status policy |
| Peer appears excluded inconsistently across requests | Workers have separate counters without `zone` | Check `zone`, worker count, and timeline |
| Peer recovered but does not receive requests immediately | Still inside `fail_timeout` or not selected yet | Check timestamps and real requests |
| All upstreams fail sequentially after enabling retries | Retries cause spreading load / overly sensitive timeouts | Check retry limits, concurrency, latency, and error types |
| POST writes duplicate data after a network error | Retried a side-effecting request or another layer retried | Check idempotency keys, transactions, retry config |
| Reports 502/504 while `nginx -t` still passes | Syntax is valid, but backend/network has runtime failures | Check error logs, firewall, DNS, processes, timeouts |
| Only one Nginx pod keeps trying a failing backend | Each replica maintains its own passive state | Inspect each replica and LB/controller health checks |
| WebSocket drops mid-session and does not reconnect | Cannot retry after connection upgrade and data transfer | Handle reconnect in client/application |
| Configured `fail_timeout` yet sole backend keeps getting selected | Single-peer upstream rule | Add real capacity or change failover architecture |

### 13.1. Systematic Troubleshooting Order

1. **Identify which backend was chosen:** inspect `$upstream_addr` instead of guessing from final status.
2. **Read the error log:** connection refused, DNS, timeout, or invalid header?
3. **Inspect `proxy_next_upstream`:** which response statuses count, and which requests can retry?
4. **Count errors in the window:** do `max_fails` and `fail_timeout` fit actual traffic?
5. **Check peer count and zone:** is it a single-peer upstream, unshared state across workers, or multiple Nginx replicas?
6. **Verify the backend directly:** port, health endpoint, latency, status code, application logs.
7. **Measure the impact of changes:** retry count, client 5xx, p95/p99 latency, success rate, and load on healthy peers.

Do not indiscriminately enable logs containing tokens, cookies, or full sensitive request bodies for debugging. In multi-tenant environments, restrict access, retention, and personal data handling in logs.

## 14. Practice Exercises

### Exercise 1: Understanding the Two Roles of fail_timeout

Given the configuration:

```nginx
upstream api_pool {
    server 10.0.0.11:8080 max_fails=4 fail_timeout=20s;
    server 10.0.0.12:8080 max_fails=4 fail_timeout=20s;
}
```

**Question:** What two roles does `20s` play? If server A has only failed twice, is it guaranteed to be temporarily excluded?

**Answer:** `20s` is both the window for tracking unsuccessful communication attempts and the period the peer is temporarily considered unavailable once the threshold is met. Two failures have not reached `max_fails=4`, so there is no basis to conclude it is temporarily excluded due to this threshold.

### Exercise 2: Identifying Which Responses Count as Failures

```nginx
proxy_next_upstream error timeout http_503;
```

Given these cases: TCP connect failure, header read timeout, upstream returning 503, upstream returning 404, upstream returning 500, classify them.

| Case | Considered an unsuccessful attempt? |
| --- | --- |
| Error establishing connection | Yes |
| Timeout | Yes |
| Upstream returns 503 | Yes, because `http_503` is configured |
| Upstream returns 404 | No |
| Upstream returns 500 | No, because `http_500` is not configured |

### Exercise 3: Distinguishing Retry from Peer Exclusion

Nginx tries a GET request on A, and the connection fails. Nginx retries on B and gets 200. A user concludes: "A is still healthy because the client saw 200."

**Task:** Explain why the conclusion is wrong and name two log variables to prove it.

**Answer:** 200 is the **final** status after B succeeded; A still experienced an unsuccessful communication attempt that can count toward `max_fails`. Inspect `$upstream_addr` and `$upstream_status`, together with the error log.

### Exercise 4: Choosing the Right Way to Test Passive Failure

A team only configured:

```nginx
upstream api_pool {
    server 127.0.0.1:9001 max_fails=1 fail_timeout=30s;
}
```

After stopping the backend, Nginx keeps trying to connect. Fix the **lab design** to observe temporary exclusion.

**Answer:** Add another HTTP peer capable of serving requests and run two independent backends; stop one peer while keeping the other healthy, and inspect logs before and after the threshold. You can add `zone` if using multiple workers for consistent observation.

### Exercise 5: Assessing POST Retry Risk

An order-creation API receives `POST /orders`. Backend A writes the order to the DB but loses the connection before sending the response. The proxy is configured to allow retrying non-idempotent requests to B.

**Question:** What could happen? Can `max_fails` solve it?

**Answer:** B could create a duplicate order if there is no idempotency key and transaction control. `max_fails` only tracks failing peers; it does not guarantee a request executes once. You must design application-level idempotency/transactions and restrict retries.

### Exercise 6: Latency Analysis

An endpoint requires 40 seconds of processing before returning the first byte. Nginx uses:

```nginx
proxy_read_timeout 5s;
proxy_next_upstream error timeout;
```

**Task:** Predict the risk and propose a solution.

**Answer:** If upstream sends no data for 5 seconds, Nginx may record a timeout and try another peer (when permitted), even though the backend is doing valid work. Design an asynchronous endpoint or stream progress if appropriate, raise the timeout carefully or separate the route, and measure real latency to avoid false peer-failure marking.

### Exercise 7: Before-and-After zone Experiment

Create an Nginx lab with two workers and two backends, one of which is unreachable. Test running:

1. Without `zone` in `upstream`.
2. With `zone demo_pool 64k;`.

Record request count, peers tried, upstream errors, and when the peer becomes eligible again. **Do not expect the two experiments to yield the exact same sequence of statuses**, because counters and scheduling change; the takeaway is shared state across workers.

## 15. Deployment Checklist

- [ ] HTTP `upstream` group has multiple real peers if temporary exclusion and failover to another peer are desired.
- [ ] `max_fails` and `fail_timeout` are chosen based on traffic and recovery time, not blindly left at defaults.
- [ ] Understood that `fail_timeout` is both the failure-counting window and the temporary exclusion duration.
- [ ] Know exactly which `error`/`timeout`/`invalid_header` cases and which `500/502/503/504/429` codes are counted.
- [ ] Do not treat `403`/`404` as peer failures; weigh `http_429` carefully before enabling.
- [ ] `proxy_next_upstream_tries` and `proxy_next_upstream_timeout` bound retries within an acceptable budget.
- [ ] Do not enable non-idempotent retries without idempotency keys and side-effect controls.
- [ ] Checked `zone` when running multiple workers; understand state does not automatically sync across multiple Nginx replicas.
- [ ] Log `$upstream_addr`/`$upstream_status`/timeouts and monitor failures masked by retries.
- [ ] Tested failure, recovery, and peer re-entry timing in a safe environment.
- [ ] `nginx -t` succeeds before reload; smoke-test and monitor backends after reload.
- [ ] Have a config rollback plan and handling for when the entire upstream group is overloaded or no suitable peer remains.

---

### Key Takeaways

**`max_fails` and `fail_timeout` provide passive failure detection for servers in an Nginx upstream.** `max_fails` sets the threshold of unsuccessful communication attempts; `fail_timeout` acts as both the failure-accounting window and the duration the peer is temporarily marked unavailable. When that period expires, Nginx may try the peer again; this is **not an active health probe and does not guarantee the backend is healthy**.

A request can be retried successfully on another peer while the failing peer still has its failure counter incremented. Therefore, you must read `proxy_next_upstream`, retry limits, and upstream logs together to understand actual behavior. Pay special attention to **single-peer groups**, differences across multiple workers without `zone`, and the risk of retrying requests with side effects. This knowledge keeps an Nginx reverse proxy stable without sacrificing application correctness merely to reduce client-visible HTTP errors.
