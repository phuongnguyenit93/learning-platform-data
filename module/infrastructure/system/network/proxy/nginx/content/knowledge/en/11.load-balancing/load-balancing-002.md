# Round Robin and Weight Configuration

When an application runs across multiple instances, Nginx can act as a **reverse proxy** in front of the backends and decide where to send each request. For example, three API servers may all serve **/api/products** and **/api/orders**, yet have different processing capacities. Instead of forcing clients to know individual internal IPs, Nginx accepts requests on a single virtual host and distributes them across machines in an **upstream** group.

Two fundamental load-balancing concepts are **round robin** (distributing requests in turn) and **weight** (adjusting the selection ratio for each backend). In Nginx, round robin is the default method for an HTTP upstream group when no other algorithm is specified. Adding weights to servers causes Nginx to perform **weighted round robin** so servers with a higher weight are selected more frequently in relative proportion.

This lesson belongs to the **Load Balancing** chapter of the **NETWORK_PROXY_NGINX** module. Learners will understand how Nginx combines **virtual hosts, locations, upstreams, and proxy_pass**, tests request ratios, observes backend errors, and operates alongside TLS/HTTPS, caching, WebSockets, gRPC, logging, rate limiting, and reliability practices. This lesson covers **backend selection rules**, not a guarantee that all backends will experience identical CPU usage or latency.

## 1. What is request load balancing via upstream?

Suppose an API application has three instances running the same version:

~~~mermaid
flowchart LR
    C["Client<br/>https://shop.example.test/api/orders"] --> N["Nginx reverse proxy<br/>server + location"]
    N --> U{"upstream api_pool<br/>weighted round robin"}
    U --> A["Backend A<br/>10.0.1.11:8080"]
    U --> B["Backend B<br/>10.0.1.12:8080"]
    U --> D["Backend C<br/>10.0.1.13:8080"]
    A --> DB[("Shared data store")]
    B --> DB
    D --> DB
~~~

For each request forwarded upstream, Nginx picks an eligible server from the group. Clients still access **one public hostname**; backends can be added, scaled down, or replaced without changing client URLs.

Typical steps:

1. The client connects to Nginx's address/port, such as **443**; Nginx handles TLS if it terminates HTTPS directly.
2. Nginx selects the **server block** matching the listen socket and SNI/Host.
3. Nginx selects a **location**, for example **/api/**.
4. **proxy_pass http://api_pool** identifies the upstream group.
5. The round-robin/weighted selector picks an eligible backend; Nginx sends the HTTP request there.
6. The backend processes it and returns the response through Nginx to the client.

Server selection inside an upstream **does not replace** virtual host/location routing. The same Nginx instance can route /api/ to upstream **api_pool** and /admin/ to upstream **admin_pool**; round robin only selects within the group specified by the matched location.

### 1.1. Selecting per request does not mean equal bytes, time, or CPU

A GET /health request may take a few milliseconds, whereas POST /reports/export can hold a connection for tens of seconds and consume heavy CPU. If one backend receives 50 lightweight requests and another receives 50 heavy requests, equal request counts **do not guarantee equal real load**.

Conversely, a request proxied to backend A does not mean Nginx must open a new TCP connection every time A is chosen: Nginx can reuse upstream connections when configured appropriately. Round robin describes **request distribution**, not directly TCP connection history.

## 2. Default round robin: every backend has equal weight

The basic setup defines **upstream inside the http context**:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
    server 10.0.1.13:8080;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
    }
}
~~~

Without **least_conn**, **ip_hash**, **hash**, or another directive at the top of the upstream block, Nginx uses **default weighted round robin**; when three servers omit weight, each defaults to **weight=1**.

With three healthy backends, similar requests, and no retries or other intervention, the long-term selection count is expected to approach:

~~~text
Backend A : Backend B : Backend C = 1 : 1 : 1

Total 300 valid requests
  A ≈ 100
  B ≈ 100
  C ≈ 100
~~~

To learn the algorithm, you can **visualize** an illustrative cycle **A → B → C → A → B → C**. In real operations, do not treat this as a guaranteed response order or the exact request sequence seen by each Nginx worker. Multiple workers, concurrent requests, backend errors, retries, connection pooling, and config reloads can make observed outcomes differ from an idealized sequence.

### 2.1. What if backends are not equivalent?

Suppose A has roughly three times the resources of B or C. A 1:1:1 distribution can overload B and C while A still has spare capacity. This is an appropriate case to consider **weight**, after measuring real capacity rather than relying solely on CPU core count.

## 3. Weight syntax and relative distribution ratios

Inside an **upstream**, the server directive accepts the **weight=N** parameter:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=3;
    server 10.0.1.12:8080 weight=1;
    server 10.0.1.13:8080 weight=1;
}
~~~

The total weight is **3 + 1 + 1 = 5**, so the target share among eligible servers is:

~~~text
A: 3/5 = 60%
B: 1/5 = 20%
C: 1/5 = 20%
~~~

**Weight is a relative ratio, not an absolute percentage.** Changing all three weights from **3:1:1** to **6:2:2** keeps the target ratio at **60%:20%:20%**. Increasing A's weight to 6 without changing B/C changes the ratio to **6:1:1**, meaning A receives about **75%** of selections under normal conditions.

| Weight A:B:C | Total weight | Target share A | B | C |
| --- | ---: | ---: | ---: | ---: |
| 1:1:1 | 3 | 33.3% | 33.3% | 33.3% |
| 2:1:1 | 4 | 50% | 25% | 25% |
| 3:1:1 | 5 | 60% | 20% | 20% |
| 5:3:2 | 10 | 50% | 30% | 20% |
| 6:2:2 | 10 | 60% | 20% | 20% |

The **weight** parameter defaults to **1** when omitted and takes an appropriate positive integer. Choose numbers just large enough to express the ratio rather than inflating them just to signal higher capacity.

### 3.1. What weight is NOT

Weight **does not** mean:

- A can receive at most three concurrent requests while B receives only one.
- A processes three times faster or has one-third of B's latency.
- Nginx automatically detects that A has more RAM and raises its weight.
- A always receives exactly 60 requests in **every** batch of 100 requests.
- Even after a backend returns errors, Nginx must strictly enforce a 60:20:20 ratio.

It is strictly a **parameter influencing backend selection frequency** in the algorithm. To control connection counts, latency, liveness, or dynamic load, you need additional mechanisms and operational metrics.

## 4. How does weighted round robin work intuitively?

With two backends **A weight=3** and **B weight=1**, picture that in every four valid selections, A gets about three “slots” and B gets one “slot”:

~~~text
Expected target in a group of 4 selections:
    A, A, B, A
Selection counts:
    A = 3
    B = 1
~~~

Another sequence like **A, B, A, A** yields the same ratio. The exact ordering is not a public API contract you should depend on.

With **A:B:C = 3:1:1**, an illustrative balanced sequence is:

~~~text
A → B → A → C → A

One 5-turn group: A=3, B=1, C=1
~~~

Nginx uses a weighted round-robin mechanism to spread selections according to weights, avoiding sending long consecutive bursts to the same backend compared to merely duplicating server names in a list. You do not need to memorize the exact sequence to configure it correctly; what matters are the **ratio**, **backend eligibility conditions**, and **lack of exact ratio guarantees over short measurement windows**.

### 4.1. Calculating ratios by request count

Suppose:

~~~text
Backend A: weight 5
Backend B: weight 3
Backend C: weight 2
Total weight: 10
~~~

Over 1,000 requests of similar cost, the nominal targets are:

~~~text
N_A ≈ 1,000 × 5/10 = 500 requests
N_B ≈ 1,000 × 3/10 = 300 requests
N_C ≈ 1,000 × 2/10 = 200 requests
~~~

These are **expected values for selection distribution**, not successful response counts, open connections, or CPU time. With very few requests, ordering effects, multiple workers, and backend states can cause counts to deviate from the target ratio.

## 5. Practical configuration: virtual host → location → weighted upstream

Example of Nginx receiving HTTPS and forwarding requests to three API instances over internal HTTP:

~~~nginx
# Declared in the http context.
upstream api_pool {
    server 10.0.1.11:8080 weight=5;
    server 10.0.1.12:8080 weight=3;
    server 10.0.1.13:8080 weight=2;

    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location ^~ /api/ {
        # Backends are designed to accept the same /api/ prefix.
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        # Example where Nginx is the edge proxy; do not trust client-supplied XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header Connection "";
        proxy_set_header Forwarded "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

**Layer-by-layer breakdown:**

1. **listen 443 ssl** and **server_name** identify the virtual host receiving public traffic.
2. **location ^~ /api/** selects the API branch; in a matching structure, the ^~ modifier prevents static-file regex locations from hijacking API URIs when /api/ is the longest prefix match.
3. **proxy_pass http://api_pool** specifies the backend group, and omitting a URI part preserves the /api/... path when no rewrite occurs.
4. **server ... weight=5/3/2** controls backend selection ratios without altering paths or headers.
5. **keepalive 32** configures the pool of idle upstream connections per worker under Nginx's mechanism; it does not mean a hard cap of 32 requests or 32 active connections across the entire upstream.
6. **proxy_set_header** directives pass HTTP context. This example assumes Nginx directly accepts public connections, so it overwrites X-Forwarded-For with the observed peer IP; when behind a CDN/LB, configure realip and trusted proxy sources rather than blindly trusting client-supplied addresses.

Certificate paths and backend addresses are illustrative only. Replace them with your environment's values, ensure backends cannot be accessed directly from the Internet without authorization, and run **nginx -t** before reloading.

### 5.1. A trailing slash in proxy_pass is not a load-balancing parameter

These two forms have **different URI rules**, even though both use the same weighted upstream:

~~~nginx
# Pick one of the two versions below for the same location.
# Preserve /api/orders toward the backend:
location /api/ {
    proxy_pass http://api_pool;
}

# Strip /api/ and forward /orders toward the backend:
location /api/ {
    proxy_pass http://api_pool/;
}
~~~

These are **two mutually exclusive alternatives**—do not declare duplicate locations in the same server. Weight cannot fix missing-route issues caused by a single trailing slash on proxy_pass; if every instance returns 404, verify the URI received by backends before tuning selection ratios.

## 6. Self-contained lab: three echo backends and one reverse proxy

To observe weights without writing a separate backend app, we use **four Nginx server blocks on localhost**:

- Port **19081** simulates backend A.
- Port **19082** simulates backend B.
- Port **19083** simulates backend C.
- Port **18088** acts as a reverse proxy to an upstream group weighted **3:1:1**.

Each simulated backend returns a distinct label so you can easily see which one Nginx picked. The example below goes directly inside the **http context** or an included file; do not add a nested http block if the file is already included there.

~~~nginx
upstream rr_demo {
    server 127.0.0.1:19081 weight=3;
    server 127.0.0.1:19082 weight=1;
    server 127.0.0.1:19083 weight=1;
}

# Backend A.
server {
    listen 127.0.0.1:19081;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=A; port=$server_port; uri=$request_uri\n";
    }
}

# Backend B.
server {
    listen 127.0.0.1:19082;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=B; port=$server_port; uri=$request_uri\n";
    }
}

# Backend C.
server {
    listen 127.0.0.1:19083;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=C; port=$server_port; uri=$request_uri\n";
    }
}

# Proxy forwarding each request to rr_demo.
server {
    listen 127.0.0.1:18088;
    server_name _;

    location / {
        proxy_pass http://rr_demo;
        proxy_set_header Host $host;

        # Lab-only header to observe the selected peer.
        add_header X-Lab-Upstream $upstream_addr always;
    }
}
~~~

Do not share lab ports with running services. This is a **localhost-only** environment—do not expose backend labels via a production endpoint. In real environments, prefer **internal access logs** over exposing upstream IP addresses to clients.

### 6.1. Validating the configuration and testing each backend

Once the configuration is in an included Nginx file:

~~~bash
sudo nginx -t
sudo nginx -s reload

# Verify each simulated backend.
curl -sS http://127.0.0.1:19081/identify
curl -sS http://127.0.0.1:19082/identify
curl -sS http://127.0.0.1:19083/identify

# Test the lab proxy endpoint.
curl -i http://127.0.0.1:18088/identify
~~~

The three direct backend commands should output **backend=A**, **backend=B**, and **backend=C** respectively. Requests to port **18088** are routed through rr_demo, and the **X-Lab-Upstream** header displays the selected upstream address in the lab response.

If Nginx is managed by systemd, you can use **systemctl reload nginx** instead of sending reload signals directly; you do not need to run both repeatedly. If **nginx -t** reports an error or a port conflict, fix the configuration before testing request distribution.

### 6.2. Sending multiple requests and counting selections

In a shell supporting Bash loops:

~~~bash
# Print 20 responses from the proxy.
for i in $(seq 1 20); do
    curl -sS http://127.0.0.1:18088/identify
done
~~~

The total weight is **5**, with expected shares **A 60%**, **B 20%**, **C 20%**. When all backends are healthy, the config is unchanged, and no retries occur, over 20 requests you may see counts near:

~~~text
backend=A -> around 12 times
backend=B -> around 4 times
backend=C -> around 4 times
~~~

Do not claim **every** run hits exactly 12/4/4. The goal is to understand the **3:1:1** ratio. Run a larger number of requests and observe across multiple runs if you want to compare distributions; multi-worker setups and retry states can affect short measurement windows.

You can extract just the backend label and aggregate:

~~~bash
for i in $(seq 1 100); do
    curl -sS http://127.0.0.1:18088/identify \
      | cut -d ';' -f 1
done | sort | uniq -c
~~~

The expected proportional outcome is approximately **60 / 20 / 20**. This counts **observed selections from successful response bodies**, which does not reflect failed requests without bodies.

### 6.3. Changing weights and observing the difference

In the lab, change the upstream to:

~~~nginx
upstream rr_demo {
    server 127.0.0.1:19081 weight=1;
    server 127.0.0.1:19082 weight=2;
    server 127.0.0.1:19083 weight=1;
}
~~~

After **nginx -t** and reloading, send 100 requests again. The target ratio is now **25% A**, **50% B**, **25% C**. The change comes solely from updating weights, without modifying any location or proxy_pass directive.

### 6.4. What the lab cannot prove

All three simulated servers **run inside the same Nginx process**, so this lab **only demonstrates request distribution mechanics**. It does not simulate separate backend hosts with independent CPU/disk/network resources, varying load capacity, a hung backend holding an open TCP port, or safe failover for in-flight POST requests.

Do not use lab counts to pick optimal production weights. To choose real weights, benchmark the application across independent instances using representative data and request complexity.

## 7. When a backend fails: weights and re-selection

Weights apply only among backends that are **currently eligible for Nginx selection**. If A with weight=3 is marked temporarily unavailable, the remaining backends B and C receive more requests, at a relative ratio of **1:1** in our example.

Nginx provides commonly used parameters:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 weight=1 max_fails=2 fail_timeout=10s;
    server 10.0.1.13:8080 weight=1 max_fails=2 fail_timeout=10s;
}
~~~

- **max_fails=2**: number of unsuccessful communication attempts counted under upstream failure rules within **fail_timeout** before the backend is temporarily considered unavailable.
- **fail_timeout=10s**: both the window during which failures are counted and the duration the server stays temporarily marked unavailable before being tried again.
- Which failures are counted also depends on **proxy_next_upstream** and error conditions. A backend returning HTTP 500 is not necessarily marked down like a connection error; failure conditions must be configured explicitly.

In standard Nginx Open Source, this is a **passive request-based failure check**, not Nginx proactively sending periodic full health-check requests to each backend. Dedicated active health checks depend on the product/version/module. Do not assume a **higher weight** causes health checks to run more often.

### 7.1. down, backup, and group changes

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=3;
    server 10.0.1.12:8080 weight=1;
    server 10.0.1.13:8080 down;
    server 10.0.1.14:8080 backup;
}
~~~

In this illustrative config:

- **down** excludes 10.0.1.13 from normal selection, useful during maintenance followed by a reload.
- **backup** marks a standby server, normally selected only when primary servers are unavailable per upstream logic. It does not mean the backup receives a small weight share of normal requests.

This example uses basic round robin; do not arbitrarily combine backup with every other algorithm without checking version-specific Nginx support constraints.

### 7.2. Retries do not mean every request is safe to resend

Configuration:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_next_upstream error timeout;
}
~~~

Allows Nginx to consider trying another upstream for the listed error types when the request is still retryable. However:

- Once Nginx has started sending the response to the client, it cannot arbitrarily replace it with results from another backend.
- If the request is non-idempotent such as a POST creating an order, resending it may cause duplicate actions; Nginx restricts retrying requests already sent upstream by default. **Do not blindly enable non_idempotent** just to boost success rates.
- When request body streaming is active with **proxy_request_buffering off**, the ability to fail over the request to another backend is significantly constrained.
- Backends must still implement idempotency keys, transactions, and duplicate-handling safeguards for APIs with side effects.

When analyzing logs, one client request can trigger **multiple upstream attempts**; therefore, total backend calls do not necessarily equal client request counts.

## 8. Round robin compared to other selection algorithms

Different algorithms address different goals:

| Method | Main idea | When to consider | Known limitations |
| --- | --- | --- | --- |
| **Round robin** | Cycles through eligible backends | Backends are relatively uniform and requests are similar | Does not measure per-request heaviness |
| **Weighted round robin** | Allocates selection frequency by weight | Backends have different capacities or nominal ratios are desired | Static weights do not auto-adjust to live load |
| **least_conn** | Prefers the backend with fewer active connections relative to weight | Requests are long-lived or vary in duration | Connection count does not fully reflect CPU or latency |
| **ip_hash** | Uses client IP to tend toward the same backend | Some IP-based affinity needs | NAT/CDNs merge users onto one IP; not a session store |
| **hash ... consistent** | Hashes a key for more consistent routing across group changes | Wanting the same key to go to a designated backend | Not dynamic latency-based load balancing |

Example configuring **least_conn** as an alternative to round robin:

~~~nginx
upstream api_pool {
    least_conn;
    server 10.0.1.11:8080 weight=3;
    server 10.0.1.12:8080 weight=1;
    server 10.0.1.13:8080 weight=1;
}
~~~

Here, **weight** still influences how least_conn compares weighted active connections; however, do not assume the request ratio will always stay strictly 3:1:1 as in an ideal weighted round-robin model. Upstream configurations sharing the same name in this article are **mutually exclusive alternatives**—do not place duplicates in a running http context.

### 8.1. Why don't sessions automatically become “sticky” under round robin?

A client may send one request to A and the next to B. If A stores the session only in its own RAM, B will not find the session, causing login or cart errors. Weight does not solve this problem.

Common architectural solutions are a **shared session store**, tokens verifiable by all instances, or an intentionally designed affinity mechanism. Never assume a single hostname causes a client to always reach the same backend.

### 8.2. Out-of-sync backend versions also cause errors

Weighted round robin can make errors appear “intermittently” if just one backend runs an older build, misses a route, or points to a different database config. Changing weights may alter error frequency, but the real cause is **backend state divergence**, not a broken algorithm.

## 9. Factors that make observed distribution differ from weight ratios

### 9.1. Different per-request costs

If requests going to A happen to be large uploads while those to B are lightweight GET cache misses, A can still become overloaded even with fewer requests. Weight does not classify per-request business complexity.

### 9.2. Concurrent requests and multiple workers

Nginx workers process requests independently under its runtime model, and some upstream selection state may not be shared unless an appropriate shared state zone is configured. Short-window selections across multiple workers therefore do not match a single round-robin pointer in a sequential simulation script.

### 9.3. Caching reduces requests sent upstream

If **proxy_cache** serves a large portion of GETs from cache, those hits **do not reach backends** and thus do not participate in upstream distribution. To evaluate weights, separate **requests entering Nginx** from **requests actually proxied upstream**.

### 9.4. Long-lived connections and streaming

An upgraded long-lived WebSocket or a streaming gRPC request can keep a backend busy for a long time. Plain round robin does not rebalance an active stream simply because another backend becomes idle. WebSocket proxying requires proper Upgrade/Connection headers and timeouts; gRPC uses **grpc_pass** and HTTP/2 configuration rather than treating HTTP proxy_pass as a direct substitute.

### 9.5. Backend errors, retries, or peer removal

When a peer is marked unavailable, remaining peers absorb more traffic. When requests are retried, a single client request can appear in two backends' logs. Final 200 responses do not fully represent how many times backends were attempted.

### 9.6. Changes in DNS, instance count, or weights

Adding/removing instances, reloading configs, or changing weights alters distribution state. Long-lived requests already sent to an old backend do not automatically migrate to a new server. You must account for draining, live connections, graceful shutdown, and session impact.

## 10. Logging and measuring real ratios

To evaluate weights, you need to know **which upstream Nginx selected**, which requests failed, and how long processing took. Example in the **http** context:

~~~nginx
log_format lb_trace
    'request_id="$request_id" '
    'request="$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/lb-trace.log lb_trace;
~~~

Key variables:

| Variable | Observed value | Usage |
| --- | --- | --- |
| **$upstream_addr** | Backend address(es) Nginx contacted; may hold multiple values on retries | Actual distribution across upstreams |
| **$upstream_status** | Response code(s) for upstream attempts | Detecting backend errors/responses |
| **$upstream_response_time** | Time associated with upstream responses; may hold multiple values | Comparing per-backend latency |
| **$request_time** | Total Nginx processing time for the request | Distinguishing client vs. upstream time |
| **$status** | Final status Nginx returned to the client | Does not show all attempted upstreams |
| **$request_id** | ID used to correlate logs | Correlating with backend traces/logs |

**Note:** on retries, upstream fields can contain **multiple values** instead of one. One client access log line may represent more than one backend attempt. To accurately calculate per-instance traffic and success rates, clearly define the denominator: **client requests**, **backend attempts**, or **final responses**.

### 10.1. Counting requests is only the first step, not the whole picture

Useful metrics per backend:

- Request count and HTTP 2xx/4xx/5xx rates.
- p50/p95/p99 response times.
- Active connections and processing queue depth.
- CPU, memory, I/O, and requests waiting on databases or caches.
- Retry counts, timeouts, connection refused events, and temporary peer removals.
- Traffic share by endpoint/HTTP method, especially uploads or heavy jobs.

A backend with weight=3 running at 95% CPU and higher p99 than a weight=1 backend signals a need for investigation or architectural adjustment; never conclude Nginx is right or wrong solely from request selection counts.

### 10.2. Why not look only at 200 statuses?

Suppose Nginx tries A, hits a connection error, retries B, and returns **200**. The client sees 200, yet A recorded a failure. Counting only 200 responses by final backend hides A's error rate and health issues.

In production, combine Nginx access/error logs, backend logs, upstream metrics, and retry analysis to separate **selection distribution**, **successful responses**, and **application load**.

## 11. Workflow for choosing weights in a real system

1. **Confirm backends are functionally equivalent:** identical API contract, data access, permissions, and compatible versions.
2. **Measure baseline capacity:** load-test the same representative request set on each machine/instance type and record latency/CPU.
3. **Set relative weights:** if one backend handles roughly twice as many useful requests at the target SLA, consider a **2:1** ratio, without assuming it holds across every workload.
4. **Keep proper request limits and timeouts:** load balancing does not replace client_max_body_size, rate limits, or health checks.
5. **Configure upstream and location:** define upstream in http, proxy_pass to the group name, and check the URI and headers backends expect.
6. **nginx -t, reload:** apply changes cleanly; avoid unnecessary traffic disruption.
7. **Test normal requests, concurrency, and failures:** measure distribution, responses, and backend load; test disconnecting one server in a lab environment.
8. **Monitor after changes:** watch request counts, latency, 5xx rates, retries, connections, and queues, not just weight numbers.
9. **Prepare a rollback:** save the previous config, define anomaly thresholds, and ensure weights can be reverted quickly.

Changing weight is an **operational tuning change**, not an application capacity upgrade. If total incoming requests exceed the combined capacity of all backends, raising one server's weight merely shifts pressure without creating extra capacity.

### 11.1. Decision example for two instance types

Suppose two instances serve the same API:

~~~text
A: stably handles ~600 requests/s at target latency
B: stably handles ~300 requests/s under the same workload
~~~

An initial ratio could be **A:B = 2:1**:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=2;
    server 10.0.1.12:8080 weight=1;
}
~~~

At ~600 requests/s with relatively uniform requests, selections are expected to be roughly **400 requests/s to A** and **200 to B**. In practice, inspect heavy vs. light requests, sessions, networking, cache hits, errors, and throughput measurement before treating this weight as optimal.

## 12. Security and architecture alongside load balancing

In a multi-backend Nginx reverse proxy setup:

- **Do not leave internal backends publicly reachable without control.** If a client can call a backend directly, it bypasses edge TLS, rate limits, logging, and auth policies enforced at Nginx.
- **Do not use weight as a substitute for authorization.** Every backend in the pool must enforce authentication, authorization, and input validation identically.
- **Host, X-Forwarded-For, and X-Forwarded-Proto** must be handled according to trust boundaries. A client sending a forged XFF header must never gain privileges or spoof its IP in rate limits.
- **Sessions and data must remain consistent:** store state persistently or share it appropriately across instances rather than accidentally depending on requests hitting one machine.
- **TLS from Nginx to backends** is a separate decision from client-to-Nginx TLS. Using proxy_pass http:// does not encrypt internal traffic.
- **Caching, limit_req, logging, and WebSocket policies** can vary by location; verify requests hit the intended branch before assessing load balancing.
- **Requests with side effects** such as orders/payments require idempotency and safe transactions under retries, failovers, or client resends.

## 13. Common mistakes when deploying round robin and weight

| Symptom | Possible cause | Check steps |
| --- | --- | --- |
| Every request seems to hit the same backend | Too few lab samples; cache hits; stickiness at another layer; upstream config differs from expectation | Check nginx -T, upstream_addr, bypass cache in test |
| A gets more traffic than expected | Miscalculated weight ratio, another peer failing, retries, or multiple workers | Check total weights, peer states, retry logs |
| Many 502s after changing weights | A backend is not ready or has wrong IP/port | nginx -t, error log, TCP and backend connectivity |
| Intermittent 404 responses | Backends differ in API version/routes or data | Call each backend directly from a trusted network, compare deploys |
| Logins drop intermittently | Sessions stored locally on each instance | Share sessions or design proper tokens/affinity |
| Round robin looks “even” yet p99 is high | Uneven request costs, slow instance, or overload | Per-backend and per-endpoint metrics, consider another algorithm |
| Duplicate POST processing | Retries/client resends lacking idempotency | Trace request IDs, transactions, proxy_next_upstream config |
| Long WebSocket connections pile onto one server | Connection-time distribution does not rebalance active streams | Count active connections and hold times |
| High cache hits skew upstream counts | Nginx does not proxy cache hits | Separate client requests from upstream requests |
| Client hits a backend outside the pool | Another location proxy_passes to a different upstream | Check which server_name, location, and proxy_pass actually matched |

If you encounter **502/504**, prioritize verifying that Nginx → upstream connectivity works and backends respond in time rather than merely adjusting weights. If **404** occurs sporadically, verify all backends share identical routes and Nginx forwards the right URI after proxy_pass.

## 14. Reasoning and practice exercises

### Scenario A — Three equal-capacity backends

You have three identically configured backends with similar per-request cost. Write an upstream using default round robin and a /api/ location forwarding to it. Over 600 steady requests with no errors or retries, estimate roughly how many selections each backend gets.

**Hint:** omit special selection algorithms; implicit weight is 1, giving an approximate **200:200:200** split.

### Scenario B — Machine A is three times stronger

Machine A can handle about three times the workload of B or C under the same traffic. Configure **A:B:C=3:1:1**, compute the ratios, and estimate the selection count per backend out of 500 requests.

**Hint:** total weight is 5, so expect **A around 300**, **B around 100**, and **C around 100**.

### Scenario C — Scaling all weights up together

A colleague changes **3:1:1** to **6:2:2** to “double processing power.” Explain whether the distribution ratio changes, and why merely changing weight numbers cannot create extra CPU or throughput.

### Scenario D — One peer temporarily marked unavailable

A group has A:B:C=3:1:1; after a series of errors, A is marked temporarily unavailable. Recompute the expected ratio between B and C and explain why the original 60:20:20 ratio does not apply while A is excluded.

### Scenario E — Outdated backend version

Clients observe some **/api/v2/orders** requests returning 404 while most return 200. Nginx load-balances across three equal-weight backends. Only backend C lacks the /api/v2/orders route.

**Task:** describe how to use **$upstream_addr**, **$upstream_status**, and backend logs to pinpoint the cause; why is increasing A's weight not a proper fix?

### Scenario F — Uploads and order-creation POSTs

A system uses **proxy_request_buffering off**, and backend A fails mid-connection while receiving a large POST body. Should retries to B be enabled immediately for all POSTs? Explain body replay limits, idempotency, and partial backend processing.

### Scenario G — WebSockets and caching

A system receives 50,000 regular GET requests, 10,000 cache hits, and 100 very long-lived WebSockets. Is it sufficient to conclude backends are well balanced using only weight ratios and HTTP 200 counts? What additional metrics on proxied requests, connection durations, and backend resources do you need?

### Self-check questions

1. If an upstream declares no algorithm, which method does Nginx normally use?
2. What is the default **weight** of a server in an upstream?
3. When weights are **5:3:2**, what is the expected request ratio?
4. Does changing **2:1** to **4:2** alter the nominal ratio?
5. Does weight cap concurrent connections or automatically measure CPU?
6. Why can selection counts differ from the expected ratio over a short measurement window?
7. How do **proxy_pass http://api_pool** and **proxy_pass http://api_pool/** differ besides sharing the same upstream?
8. Do cache hits pass through the upstream selector the same way normal proxied requests do?
9. While a backend is considered unavailable, what do the remaining weights mean?
10. What do **max_fails** and **fail_timeout** control? Are they equivalent to active health checks?
11. Why can retrying an order-creation POST cause duplicate processing?
12. What problem do sessions stored only in backend RAM face under round robin?
13. Why don't request counts fully reflect WebSocket or gRPC streaming load?
14. Which Nginx variables let you inspect which upstream was called, its status, and its timing?
15. Why must you also check auth, TLS, allowlists, rate limits, and logs when modifying load balancing?

**Conclusion:** round robin distributes requests across upstream servers; **weight** lets you tune selection ratios when backends differ in capacity or target share. With Nginx, configure **upstream** and **server ... weight=N** in the http context, point a **location** to the upstream name via proxy_pass, and test the ratio using multiple requests and **$upstream_addr** logs. Never treat weight as a guarantee of CPU, latency, failover, or session persistence: effective operations require accounting for backend state, retries, caching, long-lived connections, real capacity, and security policies at every layer.
