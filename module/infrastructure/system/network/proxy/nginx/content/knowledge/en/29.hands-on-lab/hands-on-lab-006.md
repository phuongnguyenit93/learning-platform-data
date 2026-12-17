# Load Balancing Multiple Upstreams and Simulating a Server Failure

In this lab, you will set up an Nginx load balancer in front of three backends, observe how Nginx distributes requests, and verify service continuity when one backend stops running. The lab uses Docker Compose, Nginx backends that simply serve distinct identification HTML pages, and one Nginx gateway configured with an upstream.

You will start with weighted round robin in a 2:1:1 ratio, record the selected backends via the access log, and then stop one backend to observe passive failure detection and retries. At the end of the lesson, you restore the pool, try the `least_conn` and `ip_hash` algorithms, and clean up the lab environment.

This lesson belongs to the **Hands-on Lab** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting. The focus here is **load balancing multiple upstreams and simulating a server failure**.

After completion, you will be able to:

- Build an upstream pool with multiple backends using Docker Compose.
- Configure weighted round robin and observe the request ratio across each backend.
- Use access logs to see which peers Nginx tried and what statuses were returned.
- Stop a backend, observe Nginx marking the failing peer via passive detection and routing requests to other peers.
- Distinguish retry/failover from active health checks.
- Simulate total backend unavailability and restore the pool.
- Compare round robin, `least_conn`, and `ip_hash`.
- Verify results using requests, logs, and container status.

## 1. Lab Objectives and Scope

### 1.1. Architecture to Build

```text
                  Client / curl
                       |
                       | HTTP :18091
                       v
             +----------------------+
             |   Nginx load         |
             |   balancer           |
             |   127.0.0.1:18091    |
             +----------------------+
                       |
                 upstream app_pool
                 weighted round robin
                 weights: 2 : 1 : 1
                       |
             +---------+---------+
             |         |         |
             v         v         v
        +---------+ +---------+ +---------+
        |backend-a| |backend-b| |backend-c|
        |  :80    | |  :80    | |  :80    |
        +---------+ +---------+ +---------+
             |         |         |
             v         v         v
          page A    page B    page C
```

Clients call only the Nginx load balancer at `127.0.0.1:18091`. The backends do not publish ports to the host; Nginx reaches them by service name and internal port on the Docker network. Each backend returns different content so it is easy to identify which peer served the request.

### 1.2. Concepts Practiced

- **Upstream group:** a group of backend servers declared in an `upstream` block.
- **Peer:** a specific server inside an upstream group.
- **Round robin:** the default algorithm distributing requests cyclically; `weight` adjusts relative proportions.
- **Passive failure detection:** Nginx infers a peer is unavailable from failed communication attempts, governed by `max_fails` and `fail_timeout`.
- **Retry/failover:** when an attempt fails, Nginx can try another peer if `proxy_next_upstream` permits and the request remains eligible.
- **Active health check:** a mechanism that periodically probes backends proactively. Base Nginx Open Source does not include built-in active upstream health checks as a commercial feature; this lab uses passive failure detection.

### 1.3. Limits and Safety

The lab binds the load balancer port only to the practice machine's loopback interface. Do not expose backend ports to public networks, do not point the lab at live services, and do not perform backend-stop actions on production. Container stops in this lesson affect only the three backends of the Compose project.

Requests used in the failover section are `GET`s, suitable for retrying when an upstream fails. Do not apply the same retry configuration to side-effecting operations such as payments, order creation, or sending notifications unless the application implements idempotency.

## 2. Preparing the Environment

### 2.1. Requirements

- Running Docker Engine.
- Docker Compose plugin supporting `docker compose`.
- `curl` to send requests and `sort`/`uniq` if using a Unix-style shell.
- Text editor.
- Host port `18091` not already used by another application.

On Windows, you can use WSL or Git Bash to run the shell commands in the lesson; PowerShell can also be used for sending requests. Docker Desktop must be configured to run Linux containers.

### 2.2. Create the Lab Directory

Create a new directory, e.g., `nginx-upstream-lab`, with this structure:

```text
nginx-upstream-lab/
├── compose.yaml
├── nginx/
│   └── default.conf
├── backend-a/
│   └── index.html
├── backend-b/
│   └── index.html
└── backend-c/
    └── index.html
```

Open a terminal in `nginx-upstream-lab`. All Docker Compose commands in subsequent sections must be run from the directory containing `compose.yaml`.

### 2.3. Create Backend Directories and Nginx Config

In Linux/macOS/WSL/Git Bash:

```bash
mkdir -p nginx backend-a backend-b backend-c
```

Create `backend-a/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Backend A</title></head>
<body><h1>backend-a</h1><p>Request served by backend A.</p></body>
</html>
```

Create `backend-b/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Backend B</title></head>
<body><h1>backend-b</h1><p>Request served by backend B.</p></body>
</html>
```

Create `backend-c/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Backend C</title></head>
<body><h1>backend-c</h1><p>Request served by backend C.</p></body>
</html>
```

Each page has a distinct marker. When calling endpoint `/`, you can identify which backend returned the response without installing extra applications.

## 3. Creating Docker Compose for Three Backends and the Load Balancer

Create `compose.yaml` in the root directory:

```yaml
services:
  backend-a:
    image: nginx:stable-alpine
    volumes:
      - ./backend-a:/usr/share/nginx/html:ro
    expose:
      - "80"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
      interval: 5s
      timeout: 2s
      retries: 5

  backend-b:
    image: nginx:stable-alpine
    volumes:
      - ./backend-b:/usr/share/nginx/html:ro
    expose:
      - "80"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
      interval: 5s
      timeout: 2s
      retries: 5

  backend-c:
    image: nginx:stable-alpine
    volumes:
      - ./backend-c:/usr/share/nginx/html:ro
    expose:
      - "80"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
      interval: 5s
      timeout: 2s
      retries: 5

  lb:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18091:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      backend-a:
        condition: service_healthy
      backend-b:
        condition: service_healthy
      backend-c:
        condition: service_healthy
```

Explanation:

- Each backend uses the same Nginx image while mounting a separate HTML directory. The `stable-alpine` tag is convenient for labs; for reproducible environments, pin a specific version or image digest.
- `expose: 80` declares the backend's internal port on the Docker network; it does not publish a port to the host.
- The healthcheck fetches the root page inside the backend itself so Compose knows the container is serving HTTP.
- Service `lb` publishes host port `18091` to port `80` of the Nginx load balancer.
- `depends_on` with `condition: service_healthy` instructs Compose to wait for healthy backends before starting the dependent service. This is a startup condition in Compose; it does not replace continuous health monitoring in Nginx.

Compose service names are resolved by Docker DNS on the project's default network. Therefore Nginx calls `backend-a:80`, `backend-b:80`, and `backend-c:80`, not `localhost` or host ports.

## 4. Configuring the Nginx Load Balancer

Create `nginx/default.conf`:

```nginx
log_format upstream_lab
    '$time_iso8601 '
    'request="$request_method $uri" '
    'status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time"';

upstream app_pool {
    # Round robin is the default algorithm.
    # Weight ratio: backend-a : backend-b : backend-c = 2 : 1 : 1.
    server backend-a:80 weight=2 max_fails=1 fail_timeout=15s;
    server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
    server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
}

server {
    listen 80;
    server_name _;

    access_log /var/log/nginx/access.log upstream_lab;
    error_log /var/log/nginx/error.log warn;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }

    location / {
        proxy_pass http://app_pool;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 3;
        proxy_next_upstream_timeout 5s;
    }
}
```

### 4.1. Reading the Upstream Configuration

- `upstream app_pool` names the backend group that `proxy_pass` calls.
- `server backend-a:80` points to service `backend-a` on internal port 80.
- `weight=2` gives backend A double the weight of each weight-1 backend.
- `max_fails=1` and `fail_timeout=15s` configure passive failure thresholds for the multi-peer group.
- When no other algorithm is specified, Nginx uses weighted round robin.
- `proxy_next_upstream` allows moving to another peer on connection errors, timeouts, invalid headers, or the listed statuses.
- `proxy_next_upstream_tries 3` limits the number of attempts.
- `proxy_next_upstream_timeout 5s` limits the duration during which Nginx can pass a request to another peer.

In the lab, requests are only `GET`s reading static pages. This request type is appropriate for observing retries. Nginx cannot retry indefinitely; peer count, try count, and timeout all have bounds.

### 4.2. Reading the Access Log

Variables recorded:

| Variable | Meaning |
| --- | --- |
| `$status` | Final HTTP status Nginx returns to the client |
| `$upstream_addr` | Peer addresses attempted |
| `$upstream_status` | Status received from upstream per attempt |
| `$upstream_connect_time` | Upstream connection time |
| `$upstream_response_time` | Upstream response time |
| `$request_method` and `$uri` | Requested method and URI |

When Nginx tries multiple peers, upstream variables can contain multiple values in attempt order. For example, a request may log backend B's address followed by backend C's; the corresponding statuses may show the first attempt failed and the next succeeded. Read all fields together rather than looking only at `$status`.

The `/nginx-health` endpoint confirms only that the Nginx load balancer is still accepting requests. It does not check the three backends; use `/` to test the upstream path.

## 5. Starting the Lab and Verifying Three Backends

### 5.1. Check the Docker Compose File

From the directory containing `compose.yaml`, verify the rendered Compose config:

```bash
docker compose config
```

If YAML has indentation errors or wrong service names, Compose reports them before creating containers. Confirm all three backends and the `lb` service appear in the output.

### 5.2. Start the Services

```bash
docker compose up -d
docker compose ps
```

Wait until all three backends show `healthy` and the load balancer is running. If a backend is not healthy, inspect logs for that specific service:

```bash
docker compose logs --tail=50 backend-a
docker compose logs --tail=50 backend-b
docker compose logs --tail=50 backend-c
docker compose logs --tail=50 lb
```

The healthcheck only confirms the Nginx backend can serve its root page. Do not start load distribution measurements while a backend is unhealthy.

### 5.3. Validate Nginx Configuration

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -T
```

The first command verifies syntax; the second prints the effective configuration. Confirm the `upstream app_pool` block contains three peers and the server block proxies to `http://app_pool`.

### 5.4. Send Initial Requests

Test the load balancer's health endpoint:

```bash
curl -i http://127.0.0.1:18091/nginx-health
```

Expected output is HTTP 200 and body `nginx-ok`. This endpoint checks only the Nginx load balancer.

Send a request through the upstream:

```bash
curl -i http://127.0.0.1:18091/
```

The body should contain one of `backend-a`, `backend-b`, or `backend-c`. Send a few more requests to verify the content rotates.

## 6. Observing Weighted Round Robin

### 6.1. Send a Batch of Requests

With weight 2:1:1, backend A has double the weight of B or C. Send 40 consecutive requests:

```bash
for i in $(seq 1 40); do
  curl -fsS http://127.0.0.1:18091/ | grep -o 'backend-[abc]'
done | sort | uniq -c
```

Expected distribution approximates:

| Backend | Weight | Expected Responses in 40 Requests |
| --- | ---: | ---: |
| backend-a | 2 | around 20 |
| backend-b | 1 | around 10 |
| backend-c | 1 | around 10 |

With a single load balancer and short requests, results should be close to 20/10/10. This is the weighted distribution ratio under normal conditions, not a guarantee of exact counts in every sample window. Failed requests, retries, unavailable peers, multiple workers, or config changes can alter observed counts.

In PowerShell you can run:

```powershell
1..40 | ForEach-Object {
    $body = (Invoke-WebRequest -UseBasicParsing http://127.0.0.1:18091/).Content
    if ($body -match 'backend-[abc]') { $Matches[0] }
} | Group-Object | Select-Object Count, Name
```

### 6.2. Read the Access Log

See which peers Nginx selected:

```bash
docker compose logs --tail=40 lb
```

Each line shows final status, upstream address, and timing. Count by `upstream_addr` to cross-check against the response bodies. For single-attempt requests, the address field contains one peer. On retries, it may contain multiple peers in the order attempted.

You can stream logs live in another terminal:

```bash
docker compose logs -f lb
```

The official Nginx image sends access logs to stdout and error logs to stderr; `docker compose logs` reads both streams. Stop tailing with Ctrl+C. There is no need to enable debug logs; the access log already suffices to observe distribution and retry results in this lab.

### 6.3. Try Changing Weights

Edit the three server lines in `nginx/default.conf` to:

```nginx
server backend-a:80 weight=1 max_fails=1 fail_timeout=15s;
server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
```

Validate and reload Nginx:

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -s reload
```

Send another 40 requests and compare. With equal weights across all three peers, the expected distribution is close to 1:1:1. After testing, restore weights 2:1:1 and reload before proceeding to the failure simulation.

### 6.4. Why Measure Many Requests?

A single request shows only one peer selected once. Many requests reveal the distribution trend. In production, request ratios can vary because:

- Peers have different weights.
- A peer is temporarily marked unavailable.
- Requests are retried after errors.
- Requests have varying processing times under non-round-robin algorithms.
- Multiple Nginx instances hold independent states/traffic.
- Sticky routing sends multiple requests from the same client to one peer.

Always record the algorithm, weights, request count, and peer states when reporting results.

## 7. Simulating Loss of One Backend

This section stops only backend B. Nginx still has A and C to serve requests. Because the lab configured passive failure detection and retries, Nginx can try another peer when connecting to B fails.

### 7.1. Record Initial State

Confirm all three backends are running:

```bash
docker compose ps
```

Send a few requests and note the responses. Keep the access log open in a second terminal to observe the moment backend B stops.

### 7.2. Stop Backend B

```bash
docker compose stop backend-b
docker compose ps
```

Container B transitions to stopped. Backends A and C remain active.

### 7.3. Send Requests Through the Load Balancer

```bash
for i in $(seq 1 30); do
  curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18091/
done
```

With failover working, requests can continue returning HTTP 200 as Nginx tries another peer after a failed connection. To see which backends serve responses:

```bash
for i in $(seq 1 20); do
  curl -fsS http://127.0.0.1:18091/ | grep -o 'backend-[abc]'
done
```

Once B is marked unavailable, successful responses must come from A or C. The first time Nginx picks B it may log a connection error in the error log, yet the client still receives a response from the next attempted peer if the retry succeeds.

### 7.4. Observe Retries in the Access Log

```bash
docker compose logs --tail=60 lb
docker compose logs --since=2m lb
```

Look for a line where `upstream_addr` contains `backend-b:80` and another peer. Depending on attempt results, `upstream_status` may show the first attempt failed and the next succeeded. The error log typically records `connect() failed` for the stopped backend.

Upstream values can contain multiple elements; do not read `backend-b, backend-a` as a single address. Pair addresses and statuses by position to understand the attempts and the final serving peer.

### 7.5. How Does Passive Failure Work?

In the lab configuration:

```nginx
server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
```

- `max_fails=1`: a single failed communication attempt within the `fail_timeout` window is enough to mark the peer unavailable.
- `fail_timeout=15s`: the window for counting failures and the duration the peer is considered unavailable.
- `proxy_next_upstream`: lets Nginx try another peer upon encountering the listed error types.
- `proxy_next_upstream_tries 3`: caps total attempts per request.

This is passive failure detection: Nginx detects failures when real requests hit the peer. Nginx does not send independent periodic health probes in this base Open Source setup. Once `fail_timeout` expires, the peer can be tried again on a new request.

### 7.6. What Happens If Retries Fail?

If no eligible peers remain, attempt limits are exhausted, or the error is not retryable, the client may receive 502. A request whose response body has already begun transmitting to the client cannot safely switch to another peer. Retries may also be disallowed for non-idempotent requests.

The lab uses `GET` reads of static content, making failover straightforward to observe. For data-writing APIs, evaluate idempotency and the possibility that the backend already executed the operation before the connection closed.

## 8. Simulating Total Upstream Unavailability and Recovery

### 8.1. Stop the Remaining Two Backends

Keep backend B stopped, then stop A and C:

```bash
docker compose stop backend-a backend-c
docker compose ps
```

Now all three backends are not serving requests.

### 8.2. Check Responses from the Load Balancer

```bash
curl -i --max-time 10 http://127.0.0.1:18091/
```

The result is typically HTTP 502 after Nginx tries peers and receives no valid response. The error log may contain `connect() failed` or `no live upstreams`, depending on when peers were marked failed and the `fail_timeout` window.

Endpoint `/nginx-health` can still return 200 because the Nginx process itself is running. This shows a proxy's health endpoint does not mean the entire upstream pool is healthy.

### 8.3. Restart the Backends

```bash
docker compose start backend-a backend-b backend-c
docker compose ps
```

Wait for all three backends to return to healthy. Check backend logs if healthchecks do not pass.

Because passive failure uses `fail_timeout=15s`, a recently failed peer may not be retried immediately. Wait at least 15 seconds after the last failure, then send new requests. Do not edit config just to force a peer back into the pool.

### 8.4. Confirm Pool Recovery

```bash
for i in $(seq 1 20); do
  curl -fsS http://127.0.0.1:18091/ | grep -o 'backend-[abc]'
done
```

Output should show responses from healthy backends. Check the access log to confirm Nginx began selecting backend B again once the peer became eligible for retry.

If backends are healthy yet Nginx still uses old addresses or fails to connect, check DNS/service IPs, listeners, and the error log. If backend containers were recreated and their IPs changed, Nginx may need a reload to re-resolve hostnames if upstream config resolved them statically at load time.

## 9. Trying Other Load Balancing Algorithms

Nginx supports multiple peer selection methods. Swap one algorithm at a time in the upstream block, test the config, and reload. Keep only one load balancing method active at a time.

### 9.1. Weighted Round Robin

The initial configuration declares no algorithm before the `server` lines because round robin is the default:

```nginx
upstream app_pool {
    server backend-a:80 weight=2;
    server backend-b:80 weight=1;
    server backend-c:80 weight=1;
}
```

This distributes requests cyclically while factoring in weights. Suitable when requests are relatively uniform and you want traffic split in defined proportions.

### 9.2. least_conn

Replace the upstream block with:

```nginx
upstream app_pool {
    least_conn;

    server backend-a:80 weight=2 max_fails=1 fail_timeout=15s;
    server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
    server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
}
```

`least_conn` selects the peer with the fewest active connections; if peers have differing weights, the algorithm factors weights in as well. This helps when request processing times vary widely, as backends holding many open connections are selected less often.

In this lab, each backend serves a static page very quickly. `least_conn` results may look similar to round robin; that does not mean the two algorithms are identical. To observe the benefit clearly, use workloads with mixed long/short requests or long-lived connections while measuring active connections per backend.

After editing the file:

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -s reload
```

Send a batch of requests and inspect the access log. Restore round robin before testing `ip_hash`.

### 9.3. ip_hash

Try this configuration:

```nginx
upstream app_pool {
    ip_hash;

    server backend-a:80;
    server backend-b:80;
    server backend-c:80;
}
```

`ip_hash` hashes the client IP address to pick a peer, tending to send requests from the same address back to the same backend while the pool is unchanged. When a peer is marked unavailable, Nginx skips it and chooses another peer.

In the lab, all requests sent from the same host may be seen by Nginx as coming from the same client IP. Thus many requests may concentrate on one backend. That is expected IP-based sticky routing behavior, not a distribution bug.

If Nginx sits behind another reverse proxy, `$remote_addr` may be the intermediate proxy's address. Configure the Real IP module only with a trusted proxy list; never blindly trust client-sent `X-Forwarded-For` headers. Evaluate `ip_hash` in real architectures only after establishing the true client IP source.

### 9.4. Quick Comparison

| Algorithm | How Peers Are Selected | When Suitable | Caveats |
| --- | --- | --- | --- |
| Round robin | Cyclically, with weights | Requests are fairly uniform | Ignores active connection count |
| least_conn | Peer with fewest active connections, with weights | Uneven request processing times | Needs sufficient concurrency/latency to show differences |
| ip_hash | Based on client IP | Keeping a client pinned to the same peer | A shared NAT/proxy IP can concentrate load on one peer |

No single algorithm is optimal for every workload. Choose based on request characteristics, sessions, client distribution, processing times, and how backends store state.

### 9.5. Restore the Standard Lab Configuration

Before finishing, restore the original weighted round robin block:

```nginx
upstream app_pool {
    server backend-a:80 weight=2 max_fails=1 fail_timeout=15s;
    server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
    server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
}
```

Validate and reload:

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -s reload
```

Send a few requests again to confirm all three backends can serve traffic.

## 10. Common Troubleshooting Scenarios in the Lab

| Symptom | Possible Cause | How to Check and Resolve |
| --- | --- | --- |
| `docker compose up` fails to bind port | Host port 18091 already in use | Change host port in Compose and corresponding curl URLs |
| Backend unhealthy | Missing index file, wrong volume mount, or container still starting | Check `docker compose logs backend-a` and `docker compose ps` |
| Nginx reports `host not found in upstream` | Typo in service name or backend not on the same network | Compare names in Compose and `server` in upstream; check network |
| Nginx reports `connect() failed (111: Connection refused)` | Backend not listening or wrong port | Check health, port 80, and backend state |
| Client receives 502 after stopping one backend | Retries disabled/ineligible, tries exhausted, or other peers also failing | Check `proxy_next_upstream`, peer count, `$upstream_addr`, error log |
| Only one backend appears in results | Weights, unavailable peers, sticky algorithm, or sample size too small | Restore round robin, inspect peers, send more requests |
| `least_conn` looks like round robin | Responses too fast; no connections stay open long enough to diverge | Use workloads with varied durations and higher concurrency |
| `ip_hash` selects only one backend | All requests originate from the same IP | Check `$remote_addr`; this is predictable sticky routing behavior |
| Backend started but not yet re-selected | Peer still inside `fail_timeout` | Wait for passive failure window to expire, then send new requests |
| `nginx -t` fails after changing algorithm | Directive placed in wrong context or leftover old syntax | Read error line, fix file, and test before reloading |

### 10.1. Distinguishing Compose Healthchecks from Nginx Health Detection

Compose healthchecks run commands inside the backend container to report container healthy/unhealthy status. Nginx Open Source upstream passive failure detection relies on errors while serving real requests. The two mechanisms have distinct purposes and states; a container can be healthy per Compose healthcheck yet unreachable from Nginx due to network or port mismatches.

### 10.2. Understanding the Limits of max_fails and fail_timeout

`max_fails` and `fail_timeout` are passive mechanisms on upstream peers. For an upstream group with only one server, Nginx ignores these parameters by design. The lab has three peers so you can observe peers being marked unavailable on failure.

These parameters do not generate periodic health probes. After `fail_timeout`, Nginx gives the peer another chance on a real request. If active health checks are needed, select a solution supporting that feature and review differences between Nginx Open Source, Nginx Plus, or external monitoring systems.

### 10.3. When Must Nginx Be Reloaded?

- Editing Nginx config files: run `nginx -t`, then reload.
- Stopping/starting a backend with the same container/IP: usually no reload needed; peers are tracked via requests and `fail_timeout`.
- Recreating a backend changes its IP: if hostnames were resolved statically when Nginx loaded config, reloading may be needed to re-resolve. Dynamic DNS mechanisms can be used if your Nginx version and config support them.
- Editing only HTML mounted into backends: backend Nginx instances serve new files directly; no need to reload the load balancer.

Never reload without testing syntax first. A failed reload can leave the new config unapplied while old workers keep running.

## 11. Cleaning Up the Environment

After finishing, stop and remove the lab project's containers and network:

```bash
docker compose down
```

Verify project containers are no longer running:

```bash
docker compose ps
```

`docker compose down` does not delete `compose.yaml`, Nginx configs, or HTML pages. To practice again, run `docker compose up -d`. Delete the lab directory only when you are sure you no longer need the configs and observed results.

## 12. Checklist and Practice Exercises

### 12.1. Completion Checklist

1. **Project:** created proper directory structure and all four file groups.
2. **Backends:** three backends return distinct identifying content.
3. **Network:** backends publish no ports to host; load balancer binds only to loopback.
4. **Health:** Compose confirms all three backends healthy before starting lb.
5. **Config:** upstream has three peers with weights 2:1:1.
6. **Validation:** `nginx -t` succeeds prior to reload.
7. **Routing:** requests to port 18091 pass through the Nginx load balancer.
8. **Distribution:** observed request proportions across all three backends.
9. **Logging:** read upstream addresses/statuses and timings.
10. **Failure:** stopped backend B and observed errors/retries.
11. **Failover:** GET requests continued returning responses from A or C when retries succeeded.
12. **Passive health:** explained `max_fails` and `fail_timeout`.
13. **Pool down:** simulated stopping all backends and observed 502.
14. **Recovery:** restarted backends and confirmed pool recovery.
15. **Algorithms:** tested least_conn and ip_hash, noting traits of each algorithm.
16. **Cleanup:** stopped and removed lab containers/network.

### 12.2. Exercises

**Exercise 1 — Changing Weights**

Set weights for A, B, and C to 3, 2, and 1 respectively. Send 60 requests and record response counts for each backend.

**Expected result:** ratio close to 30:20:10 when all peers are healthy, with no retries and uniform requests.

**Exercise 2 — Losing the Highest-Weight Backend**

Restore weights 2:1:1, stop backend A, and send 30 requests.

**Expected result:** after initial failure and any retries, requests are served by B/C. Distribution among remaining healthy peers follows their relative weights; it is no longer 2:1:1 because A is unavailable.

**Exercise 3 — Comparing Algorithms**

Run the same batch of requests with round robin, least_conn, and ip_hash. Record the algorithm, client IP source, response count per peer, and concurrent connections.

**Expected result:** round robin splits by weight; least_conn considers active connections; ip_hash may route requests from the same IP to the same peer.

**Exercise 4 — Adjusting fail_timeout**

Change `fail_timeout` from 15 seconds to 5 seconds, stop one backend, and then restart it.

**Expected result:** the peer can be tried again sooner after the failure-marking window expires. Note explicitly that this remains passive detection, not an active health probe.

### 12.3. Self-Check Questions with Answers

**Question 1.** What is the role of `upstream`?

**Answer:** Defines a group of backend servers that Nginx can choose from to forward requests.

**Question 2.** What is the default upstream algorithm?

**Answer:** Weighted round robin; if no weights are declared, peers default to equal weights.

**Question 3.** What does weight 2:1:1 mean?

**Answer:** Under healthy peers and steady workloads, A receives twice the proportion of requests as B or C.

**Question 4.** By what criterion does `least_conn` select a backend?

**Answer:** Selects the peer with the fewest active connections, factoring in weights if configured.

**Question 5.** What information does `ip_hash` rely on?

**Answer:** The client IP address seen by Nginx; multiple clients behind the same proxy/NAT may be treated as one address.

**Question 6.** What does `max_fails=1` mean in the lab?

**Answer:** A single failed communication attempt within the fail_timeout window is enough to mark the peer unavailable.

**Question 7.** What does `fail_timeout=15s` do?

**Answer:** Defines both the failure counting window and how long the peer is considered unavailable after hitting the threshold.

**Question 8.** How does a passive health check differ from an active health check?

**Answer:** Passive detects failures when real requests communicate with a peer; active periodically probes backends proactively.

**Question 9.** Why is `proxy_next_upstream` needed in the failover section?

**Answer:** It defines which errors/statuses allow Nginx to try the next peer.

**Question 10.** Why did the lab use only GET when testing retries?

**Answer:** GET is a read method safe to retry; write requests may have already caused side effects before the connection failed.

**Question 11.** Why does `/nginx-health` still return 200 when all three backends are stopped?

**Answer:** That endpoint responds directly from Nginx without calling any upstream; it checks only the proxy process.

**Question 12.** When all backends stop, what status does the client typically receive?

**Answer:** Usually 502 after Nginx cannot obtain a valid response from any peer.

**Question 13.** Why shouldn't Docker backends be called via localhost from inside the Nginx container?

**Answer:** localhost points to the Nginx container itself; use service DNS names and internal backend ports on the same network.

**Question 14.** When does Nginx need a reload after backend changes?

**Answer:** When Nginx config changes or when hostnames need re-resolving if config holds IPs resolved at load time. Stopping/starting a backend with the same IP usually needs no reload.

**Question 15.** Does `docker compose depends_on` automatically guarantee a backend is ready?

**Answer:** By default it only orders container startup; use appropriate healthcheck conditions to wait for healthy services as in this lab.

**Question 16.** Why can't you conclude least_conn is better solely from a static-page lab?

**Answer:** Requests finish too fast for many concurrent connections to overlap; workloads with varied processing durations and sufficient concurrency are needed to show the difference.

## 13. Operational Takeaways

```text
Build upstream pool
       |
       v
Validate config (nginx -t)
       |
       v
Start load balancer and backends
       |
       v
Send requests and inspect distribution
       |
       v
Stop one backend
       |
       v
Observe connect error + retry + passive failure
       |
       v
Keep serving from healthy peers
       |
       v
Stop all backends -> observe 502
       |
       v
Start backends -> wait fail_timeout -> verify recovery
       |
       v
Compare algorithms and record results
```

Three key takeaways:

- **Load distribution:** weighted round robin splits requests by relative weight; least_conn inspects active connection counts; ip_hash ties selection to client IP.
- **Fault tolerance:** passive failure detection paired with retries helps requests continue via other peers when a backend fails, though it does not replace active health checks.
- **Log verification:** read upstream addresses/statuses and error logs to see which peers were tried, which attempts failed, and where the request was ultimately served.

**Conclusion:** The lab simulated a three-backend upstream pool, measured weighted round robin, stopped a peer, observed failover, rendered the entire pool unavailable, and verified recovery. In real operations, select algorithms by workload traits, limit retries by request semantics, monitor all peers, and track passive failures with logs and metrics.

## References

- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
- [Nginx — HTTP Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — Logging requests](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Services and depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
