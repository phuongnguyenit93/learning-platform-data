# Coordinating timeouts across client, CDN, Nginx, load balancer, and application

## 1. Why must timeouts be coordinated?

In the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module, a request typically traverses multiple components:

```text
Client / Browser
      |
      v
CDN / Edge proxy
      |
      v
Load balancer
      |
      v
NGINX reverse proxy
      |
      v
Application / API
      |
      v
Database, cache, or auxiliary services
```

Each layer can enforce its own time limit. If limits are not designed together, users can see errors before the application has a chance to return a meaningful message; an outer layer may close the connection while inner layers keep processing; or requests get retried, amplifying load during degradation.

For example: the application needs up to 15 seconds to complete a read operation, Nginx waits on silent upstreams for 10 seconds, the load balancer closes connections after 8 seconds with no data, the CDN cuts off origin responses after 6 seconds, while the client waits up to 30 seconds. The client can receive an error from the CDN after 6 seconds even though the client is willing to wait longer. Raising the client timeout to 60 seconds does not solve a CDN layer closing connections early.

This lesson guides you through building an **end-to-end time budget**, distinguishing total deadlines from silent-gap timeouts, and aligning policies across client, CDN, load balancer, Nginx, and application.

After completing this lesson, learners can:

1. Distinguish total deadlines from idle timeouts.
2. Identify timeouts by stage and data direction.
3. Build an ordered timeout chain with margins based on the real request path.
4. Coordinate timeouts across client, CDN, LB, Nginx, application, and database.
5. Understand the impact of retries, uploads, downloads, SSE, WebSocket, and gRPC.
6. Read status codes 408/499/502/504 and timing logs to pinpoint the failing layer.
7. Verify behavior with a lab featuring slow-responding and heartbeat-emitting backends.

## 2. Total deadlines and idle timeouts

### 2.1. Overall deadline

An overall deadline is the time limit for **an entire operation**, measured from a defined start point per client or system convention. For example, a client gives an API call at most 30 seconds:

```text
0s                 30s
|-------------------|
 DNS + connect + TLS + upload + wait + download
|                                      |
+------------- overall deadline -------+
```

When the deadline expires, the client stops waiting or cancels the request via its library mechanism. Overall deadlines tell the application how much time remains to finish work and prevent holding requests indefinitely.

### 2.2. Idle timeout

An idle timeout usually measures **an interval without consecutive I/O activity**, such as:

- No new response data read from upstream.
- No additional request body written to backend.
- No additional request body read from client.
- No additional response written to client.
- A keepalive connection receiving no subsequent request.

An idle timeout does not necessarily cap total response duration.

For example, Nginx has:

```nginx
proxy_read_timeout 5s;
```

If the backend sends a piece of data every 3 seconds, the response can last 60 seconds or longer without violating the 5-second gap between reads. If the backend goes silent for 6 seconds, Nginx can time out even though total elapsed time since start is only 6 seconds.

```text
Response A: heartbeat every 3 seconds

0s --data-- 3s --data-- 6s --data-- 9s --data--> ...
      <3s       <3s       <3s

proxy_read_timeout = 5s
=> every read interval is shorter than 5s


Response B: 6 seconds of silence

0s --data-------------------------------- 6s --data
      |
      +---- 6s period with no data -------+

proxy_read_timeout = 5s
=> timeout can occur before next data arrives
```

### 2.3. Comparing limit types

| Limit type | Question answered | Example |
| --- | --- | --- |
| Overall deadline | How long is the entire operation allowed to last? | Client API timeout 30s |
| Connect timeout | At most how long to establish a connection? | TCP/TLS to upstream max 2s |
| Read idle timeout | How long can silence last between reads? | Nginx waits on upstream max 18s between two reads |
| Send idle timeout | How long to wait between writes? | Nginx writes request body max 10s between writes |
| Keepalive idle timeout | How long to keep an idle connection open for the next request? | HTTP keepalive 30s |
| Retry window | During what time window can another upstream be tried? | Nginx retry window 3s |

**Do not directly add or compare numbers that measure different kinds of time.** A 30-second deadline and a 5-second idle timeout can coexist without contradiction.

## 3. Timeouts at each layer

### 3.1. Client

Clients can configure connection setup timeouts, total API call deadlines, separate upload/download deadlines, retry policies with backoff, and request cancellation when users navigate away.

Example with curl:

```bash
curl --connect-timeout 3 --max-time 30 \
  -sS -o /dev/null \
  -w 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://api.example.test/health
```

- **--connect-timeout 3** limits the connection phase, covering required steps such as DNS/TCP/TLS depending on protocol and curl build.
- **--max-time 30** limits total transfer duration.
- **time_connect** is time until the connection is established as measured by curl.
- **time_total** is total transfer duration.

In SDKs, verify precisely which timeout includes DNS, TLS, upload, and download; naming varies across libraries. Do not configure a timeout solely in the UI while leaving inner workers/services processing unboundedly.

### 3.2. CDN and edge proxy

CDNs typically enforce multiple types of limits:

- Origin connection wait time.
- Wait time for first byte (time to first byte).
- Interval during which origin sends no additional data.
- Total response duration cap or separate streaming limits.
- Retention time for idle client and origin connections.

Names and calculation rules depend on the provider. Some services distinguish **origin response timeout** from **overall request timeout**; some limits vary by plan or content type.

**There is no universal CDN value to copy into every system.** Check the documentation for your exact CDN and verify when each timeout starts and stops counting. In particular, clarify whether it is a total deadline, first-byte timeout, or idle timeout.

### 3.3. Load balancer

Load balancers can have idle timeouts on client-facing connections, connect timeouts to Nginx/backends, backend response timeouts, draining periods when targets are removed, and health check timeouts.

A 60-second idle timeout may let a TCP connection stay open without requests, yet does not mean a pending API request is guaranteed 60 seconds to process. Distinguish **idle connection**, **request processing**, and **health check**.

If a load balancer sits in front of Nginx, it typically observes connections from client/CDN to Nginx. If another load balancer sits between Nginx and the application, another set of timeouts applies on the Nginx → LB → app hop.

### 3.4. Nginx: commonly used directives

| Directive | Direction / phase | Primary meaning |
| --- | --- | --- |
| **client_header_timeout** | Client → Nginx | Time to receive complete request headers |
| **client_body_timeout** | Client → Nginx | Wait interval between two reads of request body |
| **send_timeout** | Nginx → Client | Wait interval between writes of response to client |
| **keepalive_timeout** | Client connection | Wait time for next request on a keepalive connection |
| **proxy_connect_timeout** | Nginx → upstream | Time to establish connection to upstream |
| **proxy_send_timeout** | Nginx → upstream | Wait interval between request writes to upstream |
| **proxy_read_timeout** | Upstream → Nginx | Wait interval between response reads from upstream |
| **resolver_timeout** | Nginx → DNS | Time waiting on DNS resolver |
| **proxy_next_upstream_timeout** | Retry | Window allowed for switching to the next upstream |

Directives can be placed in Nginx contexts specified by documentation; verify effective values across **http**, **server**, and **location**. Do not assume a setting declared elsewhere is inherited if a local config overrides it.

### 3.5. Application and dependencies

Applications should maintain separate deadlines for overall request handling, database queries, calls to other services, message queue/cache waits, and long I/O operations.

Application deadlines should give the application a chance to **return a controlled error before the proxy gives up waiting**. If Nginx closes first, the application may keep running, holding worker/DB connections and completing side effects whose result the client never receives.

Example: API deadline 15 seconds; DB query max 5 seconds; dependency service max 4 seconds; remaining margin for processing and serializing response. Numbers must be measured and allocated per real dependencies—not necessarily summed naively if operations run in parallel.

## 4. Building a timeout budget

Suppose the path is:

```text
Client -> CDN -> Edge Load Balancer -> Nginx -> Application
```

For a standard read API, you can start with an illustrative budget:

| Component | Example | Limit type | Role |
| --- | ---: | --- | --- |
| Client | 30s | Total deadline | Total time client is willing to wait |
| CDN | 26s | Origin response / provider-specific | CDN stops waiting on origin before client deadline |
| Edge LB | 23s | Idle/response per LB | Bounds hop from LB to Nginx |
| Nginx | 18s | `proxy_read_timeout` | Waits for silent gaps from upstream |
| Application | 15s | Total processing deadline | Returns result/controlled error before Nginx |
| DB query | 5s | Query deadline | Prevents unbounded queries |

This is **a design example**, not a default or recommendation for every system. Outer layers hold larger margins so inner layers have an opportunity to finish and return responses. For Nginx, **proxy_read_timeout 18s** is an idle timeout, not an 18-second total deadline for every response.

If the edge LB timeout is measured by silence, the application must emit data or finish before the LB's idle limit. If the CDN enforces a total response cap, sending heartbeats will not extend that total deadline. Distinguish the exact semantics of each provider.

### 4.1. Leaving margin between layers

Do not set every layer to exactly 10 seconds. When multiple timeouts are equal, which side closes first depends on schedulers, network jitter, and clock skew.

Leave margin for Nginx to receive application errors and build responses, LB to receive responses from Nginx, CDN to receive responses from LB, client to receive the final body, TLS/network overhead, and load variance.

Margins should rely on real latency distributions, p95/p99, and system variance. If application p99 is already 14 seconds, a 15-second deadline is too tight and will trigger errors during peak hours.

### 4.2. Different path means different ordering

If the architecture is:

```text
Client -> CDN -> Nginx -> Internal LB -> Application
```

then the internal LB timeout sits **after** Nginx. You cannot reuse the previous table verbatim with the same ordering. Redraw the request path, set timeouts on each hop along the actual connection direction, and determine which side actively closes the socket.

### 4.3. Propagating deadlines down to the application

If the client starts with a 30-second deadline yet the request spends 4 seconds across DNS, TLS, CDN, and queues before reaching the application, the app no longer has 30 full seconds to process.

Systems can propagate deadlines/cancellation contexts via protocols or controlled headers. However:

- Never trust a deadline header arbitrarily supplied by a client if it could force the backend to run indefinitely.
- Validate, normalize, and cap maximum deadlines at the gateway.
- Subtract elapsed time before forwarding the remaining deadline to downstream services.
- When a request is canceled, propagate cancellation to DB/workers if supported by the framework.
- If deadline propagation is unavailable, use conservative internal timeouts and monitor work continuing after client disconnect.

## 5. Understanding Nginx HTTP timeouts accurately

### 5.1. client_header_timeout

```nginx
client_header_timeout 10s;
```

Limits time to receive **complete request headers** from the client. If the client sends headers too slowly or fails to complete them, Nginx can close the connection and return 408 Request Time-out when able to respond.

This directive does not limit backend response processing time.

### 5.2. client_body_timeout

```nginx
client_body_timeout 15s;
```

Limits the interval between two consecutive reads of the request body. This is not total upload duration.

If a client sends data steadily every 5 seconds, a large upload can run past 15 seconds without violating this idle timeout. If the client pauses sending for over 15 seconds, Nginx can close the request.

For large uploads, coordinate client upload deadline, CDN/LB request body timeout, **client_body_timeout**, **client_max_body_size** (body size cap, not a timeout), **proxy_request_buffering**, body send timeout to upstream, and application storage/worker limits.

### 5.3. send_timeout

```nginx
send_timeout 15s;
```

Limits the wait interval between response writes from Nginx to the client. If the client reads too slowly or stops reading, Nginx can close the connection.

This is not a total response deadline. A long download can continue as long as the client reads steadily and never lets write intervals exceed the timeout.

### 5.4. keepalive_timeout

```nginx
keepalive_timeout 30s;
```

This is how long an idle HTTP client connection stays open waiting for the next request. It does not limit processing time of an active in-flight request.

For example, a client finishes receiving a response and keeps the socket open for reuse. If no new request arrives within the configured time, Nginx can close the connection. Do not lower **keepalive_timeout** and assume APIs are timing out while the backend processes slowly.

### 5.5. proxy_connect_timeout

```nginx
proxy_connect_timeout 2s;
```

Limits time spent establishing a connection to upstream. It is not wait time for the application to complete a request. Nginx documentation notes this value usually cannot exceed 75 seconds.

If TCP connects quickly yet the backend takes 20 seconds to process, **proxy_connect_timeout 2s** is not why the response timed out. Check **proxy_read_timeout** and application deadlines instead.

### 5.6. proxy_send_timeout

```nginx
proxy_send_timeout 10s;
```

Limits the wait interval between request writes to upstream. Typically relevant for large request bodies or slow-reading backends.

This is not total upload time or total backend processing time. If the backend reads bodies slowly, Nginx can block while sending data and write wait intervals can exceed the timeout.

### 5.7. proxy_read_timeout

```nginx
proxy_read_timeout 18s;
```

Limits the wait interval between consecutive reads from upstream. If the backend sends no data within that window, Nginx can close the connection and return 504 Gateway Timeout.

It does not limit total response duration. For SSE or streaming, the backend can send periodic heartbeats to keep the stream active, provided intermediate layers allow it as well.

### 5.8. resolver_timeout

```nginx
resolver_timeout 2s;
```

Limits how long Nginx waits for the DNS resolver during runtime resolution. This is the DNS stage, not backend connection setup or application processing time.

If a literal upstream hostname was resolved at configuration load time, **resolver_timeout** does not automatically make that hostname refresh dynamically.

### 5.9. proxy_next_upstream_timeout

```nginx
proxy_next_upstream_timeout 3s;
```

Limits the time window during which Nginx can continue passing a request to the next upstream. It is not a total request deadline. Attempt counts remain bounded by **proxy_next_upstream_tries** and retry conditions.

Retries can increase load and latency. For non-idempotent writes, retrying after sending a request to a backend can duplicate side effects; do not enable **non_idempotent** carelessly.

## 6. Nginx configuration with a clear timeout budget

Suppose Nginx sits behind a CDN and edge load balancer, with an HTTP application behind it. Example configuration:

```nginx
http {
    client_header_timeout 10s;
    client_body_timeout 15s;
    send_timeout 15s;
    keepalive_timeout 30s;

    upstream app_pool {
        server 127.0.0.1:3201;
        server 127.0.0.1:3202;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name api.lab.test;

        location /api/ {
            proxy_pass http://app_pool;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 2s;
            proxy_send_timeout 10s;
            proxy_read_timeout 18s;

            proxy_next_upstream error timeout http_502 http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;
        }
    }
}
```

This is an illustrative standalone config in the `http` context. If a file is already included inside `http`, place only the inner directives without adding a second `http` block.

Meaning of the values:

- Client headers must complete within 10 seconds.
- Request body cannot have read pauses exceeding 15 seconds.
- Nginx keeps idle client connections at most 30 seconds waiting for the next request.
- Upstream connection must establish within 2 seconds.
- Nginx waits at most 10 seconds between writing request data to upstream.
- Nginx waits at most 18 seconds between reading response data from upstream.
- Retries apply only to the listed conditions, up to two attempts and a 3-second peer-switching window.

**keepalive 16** in `upstream` caches at most 16 idle upstream connections per worker; it is not maximum active connections. **proxy_set_header Connection ""** supports HTTP/1.1 connection reuse to the backend. Do not treat these settings as a substitute for request processing timeouts.

**This configuration does not automatically enforce an 18-second total deadline.** Client/CDN/LB and application deadlines still need configuration at their respective layers.

## 7. Applications should finish before the proxy

If Nginx waits at most 18 seconds between response reads, the application can set a 15-second total processing deadline so it has a chance to return a controlled response.

```text
Request enters application
  |
  +-- check remaining deadline
  |
  +-- DB query: max 5s
  |
  +-- auxiliary service call: max 4s
  |
  +-- process and serialize response
  |
  +-- if near deadline: cancel dependency / return controlled error
  |
  v
Response reaches Nginx before 18s idle gap
```

Distinguish total app deadline from per-dependency timeouts. If the app sets a 5-second DB query timeout yet allows three sequential retries, DB time can exceed 5 seconds if the timeout applies per attempt. A total deadline needs to flow across attempts.

### 7.1. Do not let work continue indefinitely after client disconnect

When a CDN or client closes the connection, Nginx may record 499 or log `client prematurely closed connection`. The backend may still be computing.

If the framework supports cancellation, propagate cancellation signals down to DB/HTTP clients/background tasks. Otherwise, enforce internal deadlines so requests terminate and free workers.

Not every task should abort immediately upon client disconnect: committed transactions or accepted background jobs require distinct semantics. Define clearly when side effects commit and how clients query results after timeouts.

## 8. Retries, timeouts, and load amplification risk

```text
Client SDK: retry max 2 times
       |
CDN / gateway: policy-based retry
       |
Nginx: proxy_next_upstream_tries 2
       |
Application: retry dependency 3 times
       |
Database / downstream
```

If every layer retries independently, a single backend error can generate substantially more requests or queries than the original request. This is **retry amplification**.

Theoretical example: client tries 2 attempts, Nginx tries 2 attempts, app calls dependency 3 times. One initial operation can produce up to 2 × 2 × 3 = 12 dependency calls in the worst case if every layer exhausts its attempts with no shared budget.

To mitigate the risk:

- Grant retry authority to only one or select layers per error class.
- Cap attempt counts and retry durations.
- Use exponential backoff and jitter at the right layer.
- Never retry non-idempotent requests without deduplication guards.
- Shed load when dependencies are overloaded rather than retrying aggressively.
- Use request IDs/trace IDs to spot attempts belonging to the same operation.

### 8.1. Retry on timeout does not guarantee the old request stopped

If Nginx times out waiting on backend A and tries backend B, backend A may still be running. A and B can execute the same work concurrently.

For write APIs, this can create duplicate side effects. Backends need idempotency keys, deduplication, or appropriate transaction semantics. Nginx cannot tell for sure whether the backend committed solely from a timed-out connection.

### 8.2. Timeouts do not replace circuit breakers

Timeouts stop a connection from waiting too long under configured conditions, yet do not manage degraded service states like a full circuit breaker. Systems must monitor errors, latency, concurrency, queues, and recovery to decide when to stop sending traffic.

## 9. CDN and load balancer: verify semantics

Before setting CDN/LB timeouts, answer these questions:

| Question | Why know this? |
| --- | --- |
| Does the timeout start when receiving the request, opening the origin connection, or sending the request to origin? | Determines which phase is already counted |
| Is it a total deadline or an idle timeout? | Heartbeats reset idle timeouts but not total deadlines |
| Does the timeout apply to the first byte or the entire response? | Streaming and short API responses behave differently |
| Are upload and download handled differently? | Large request bodies may have separate limits |
| Are there separate limits for WebSocket/gRPC? | Long-lived connections have distinct semantics |
| Does the LB retry automatically? | Can multiply requests to Nginx/backends |
| On timeout, does the LB close TCP, return HTTP 504, or reset the stream? | Affects error codes and diagnostics |
| Is connection draining supported during deployments? | Avoids cutting off in-flight requests |

Setting names vary across providers. Read the documentation for your specific service and verify with test requests; never infer from the label "request timeout" that it is a total deadline.

### 9.1. CDN timeout shorter than Nginx

For instance, Nginx waits 30 seconds on upstream while the CDN waits only 20 seconds on the origin. When the backend takes 25 seconds to respond, Nginx is still waiting, yet the CDN closes the connection and the client sees a CDN-generated error.

Nginx may continue processing after the client-facing connection closes, depending on timing and cancellation mechanisms; the backend may still finish. Therefore inspect CDN, LB, Nginx, and application logs together.

### 9.2. LB timeout shorter than app

If the LB closes its connection to Nginx after 10 seconds with no data while the app takes 15 seconds to process, Nginx may keep waiting on the app even though the front client left. Without cancellation/deadlines, resources remain tied up.

### 9.3. LB health checks differ from request timeouts

Health checks have intervals, timeouts, unhealthy thresholds, and healthy thresholds. They decide when targets leave or enter the pool, not the timeout of an API request. Setting health check timeouts too aggressively can falsely mark an application under heavy load as unhealthy.

## 10. Streaming, WebSocket, and gRPC

### 10.1. Server-Sent Events (SSE)

SSE is a long HTTP response where the server sends events over time. Example:

```nginx
location /events/ {
    proxy_pass http://app_pool;
    proxy_buffering off;
    proxy_read_timeout 60s;
}
```

**proxy_buffering off** delivers data to the client sooner, while **proxy_read_timeout 60s** limits silent gaps between reads from upstream.

The backend can emit periodic heartbeats/comments, e.g., every 15 seconds, provided every layer along the path allows ~60-second idle intervals. Heartbeats should be compact and protocol-valid; do not send fake business data that could confuse clients.

CDNs/LBs may have their own timeouts and total deadlines, so heartbeats do not guarantee streams survive forever.

### 10.2. WebSocket

WebSocket maintains a long-lived connection after HTTP Upgrade. You need:

- Proper Upgrade/Connection configuration.
- Aligned idle timeouts across CDN, LB, and Nginx.
- Ping/pong to detect dead connections and maintain activity when needed.
- Client-side reconnect/backoff logic.
- Session state and event recovery on reconnect.

**proxy_read_timeout** can close the tunnel if no data arrives from upstream within the configured interval. Client-side pings do not necessarily reset the upstream read timeout unless the backend emits pongs; understand how ping/pong traverses the proxy.

### 10.3. gRPC

gRPC typically runs over HTTP/2 and uses client/service deadlines. Nginx uses **grpc_pass** and matching timeouts:

```nginx
location / {
    grpc_pass grpc://grpc_pool;
    grpc_connect_timeout 2s;
    grpc_send_timeout 10s;
    grpc_read_timeout 30s;
}
```

**grpc_read_timeout** must likewise be understood as the interval between reads from upstream, not a total RPC deadline. gRPC clients should pass deadlines; servers should respect cancellation/deadlines. When using TLS to gRPC backends, use the corresponding **grpc_ssl_*** directives rather than copying **proxy_ssl_*** verbatim.

## 11. Uploads, downloads, and body buffering

### 11.1. Large uploads

For uploads, requests travel client → Nginx → backend. Factors:

- Client upload deadline and network speed.
- CDN/LB request body timeout and body size limit.
- **client_body_timeout** in Nginx.
- **client_max_body_size** capping request body size.
- **proxy_request_buffering** determining whether Nginx reads the whole body first or streams gradually to upstream.
- **proxy_send_timeout** limiting wait intervals between body writes to upstream.
- Upload processing deadlines of the application and storage.

With **proxy_request_buffering on**, Nginx reads the body from the client first and then sends to upstream; client upload duration still counts against request deadlines at outer layers. With **off**, the body streams gradually to the backend, affecting retries once transfer starts.

### 11.2. Large downloads

Downloads travel backend → Nginx → client. Factors:

- **proxy_read_timeout** between upstream reads.
- **send_timeout** between client writes.
- CDN/LB response idle timeout or max response duration.
- Client download deadline and read speed.
- Buffering and temporary file I/O.

A large file can download longer than standard total timeouts if every layer permits it and data progresses. However, if the client stops reading, **send_timeout** can close the connection.

### 11.3. Do not substitute timeouts for size limits

**client_max_body_size** is a request body size cap, not an upload duration. **proxy_buffer_size** and **proxy_buffers** are response buffers, not timeouts. **limit_rate** throttles send/receive speed in applicable cases, not total deadlines.

When investigating uploads returning 413, check body size limits. On 408, check request read timings. On 504, check upstream waits/responses. Never tweak unrelated directives just because they all affect requests.

## 12. Lab: fast, slow, and streaming-heartbeat backend

This lab runs on Linux with Nginx, Node.js, and curl. Use loopback to avoid exposing services externally:

| Component | Address |
| --- | --- |
| Nginx | **127.0.0.1:18098** |
| Node.js backend | **127.0.0.1:3201** |
| Test host | **timeout.lab.test** |

### 12.1. Creating the Node.js backend

Create **app.js** in a separate lab directory:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname === "/fast") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("fast response\n");
    return;
  }

  if (url.pathname === "/slow-first-byte") {
    // Send no headers/body for 8 seconds.
    setTimeout(() => {
      if (res.destroyed) return;
      res.writeHead(200, { "Content-Type": "text/plain" });
      res.end("response after 8 seconds\n");
    }, 8000);
    return;
  }

  if (url.pathname === "/heartbeat") {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache"
    });

    let count = 0;
    const timer = setInterval(() => {
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }
      res.write("data: tick-" + count + "\n\n");
      count++;
      if (count === 6) {
        clearInterval(timer);
        res.end();
      }
    }, 3000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  if (url.pathname === "/stall-between-chunks") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("first chunk\n");

    setTimeout(() => {
      if (!res.destroyed) {
        res.end("second chunk after 8 seconds\n");
      }
    }, 8000);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not found\n");
});

server.listen(3201, "127.0.0.1", () => {
  console.log("backend listening on 127.0.0.1:3201");
});
```

Run:

```bash
node app.js
```

Test the backend directly:

```bash
curl --noproxy '*' -i http://127.0.0.1:3201/fast
```

Verify the backend returns 200 before configuring Nginx.

### 12.2. Lab Nginx configuration

Suppose **timeout-lab.conf** is included inside the `http` context:

```nginx
upstream timeout_lab_backend {
    server 127.0.0.1:3201;
}

server {
    listen 127.0.0.1:18098;
    server_name timeout.lab.test;

    client_header_timeout 10s;
    client_body_timeout 15s;
    send_timeout 15s;
    keepalive_timeout 30s;

    location / {
        proxy_pass http://timeout_lab_backend;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 5s;

        proxy_buffering off;
    }
}
```

Port 18098 binds loopback only. If the port is occupied, pick another and update both the file and curl commands consistently.

Validate and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -lntp
```

If the system does not use systemd, use the appropriate reload mechanism. Reload only after `nginx -t` succeeds.

### 12.3. Testing fast response

```bash
curl --noproxy '*' --connect-timeout 3 --max-time 15 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/fast
```

Expect a fast HTTP 200. This baseline confirms Nginx-to-backend connectivity works.

### 12.4. Testing waiting too long for the first byte

Backend `/slow-first-byte` stays silent for 8 seconds, while Nginx has **proxy_read_timeout 5s**:

```bash
curl --noproxy '*' --connect-timeout 3 --max-time 15 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/slow-first-byte
```

Nginx is expected to return **504 Gateway Timeout** roughly 5 seconds after starting to wait for the upstream response, instead of waiting the full 8 seconds. Actual timing may vary slightly due to scheduling and read start times.

The Node.js backend may still keep its timer running and attempt to send a response after Nginx closed the connection. This illustrates that proxy timeouts do not automatically ensure the application stopped processing.

### 12.5. Testing regular heartbeats

Endpoint `/heartbeat` emits an event every 3 seconds, spanning roughly 18 seconds total. Nginx has **proxy_read_timeout 5s**:

```bash
curl --noproxy '*' -N --connect-timeout 3 --max-time 25 \
  --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/heartbeat
```

Expect to receive all events because intervals between reads stay under 5 seconds, even though total response duration exceeds 5 seconds.

This proves **proxy_read_timeout** is an idle timeout between reads, not a total response deadline.

### 12.6. Testing a silent pause between response chunks

Endpoint `/stall-between-chunks` sends the first chunk and then pauses for 8 seconds:

```bash
curl --noproxy '*' -N --connect-timeout 3 --max-time 15 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/stall-between-chunks
```

Even though Nginx received the first chunk, waiting for the second exceeds 5 seconds. The connection can time out mid-response; the client sees a 200 response that began without finishing its body, depending on header/body send timing. This contrasts with `/slow-first-byte`, where Nginx had not received response headers yet and could return a clean 504.

### 12.7. Testing a client deadline shorter than backend

Set **--max-time 2** against `/slow-first-byte`:

```bash
curl --noproxy '*' --connect-timeout 1 --max-time 2 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/slow-first-byte
```

Curl aborts the transfer after about 2 seconds, before Nginx hits **proxy_read_timeout 5s**. Nginx records client-closed connection state, typically logged as 499. The backend may still continue its timer. This proves client deadlines and proxy idle timeouts are two separate limits.

### 12.8. Controlled timeout adjustment test

Change **proxy_read_timeout 5s;** to **proxy_read_timeout 10s;**, validate with `nginx -t`, reload, and call `/slow-first-byte` again. The backend now has time to respond after 8 seconds and the request succeeds.

Then restore 5 seconds. Record status, duration, logs, and backend state for comparison. Change only one variable per test so results remain clear.

## 13. Reading status codes and logs at the right layer

| Status / symptom | Common meaning | Where to check |
| --- | --- | --- |
| 408 Request Timeout | Nginx did not receive complete request headers/body within limits | Client upload, `client_header_timeout`, `client_body_timeout` |
| 499 in access log | Client closed connection before Nginx completed response | Client deadline, CDN/LB timeout, request cancel |
| 502 Bad Gateway | Upstream connection/protocol error or invalid response | `proxy_connect_timeout`, backend listener, error log |
| 504 Gateway Timeout | Nginx waited too long on upstream per applicable timeout | `proxy_connect_timeout`, `proxy_read_timeout`, backend |
| 503 Service Unavailable | May originate from application, gateway, or upstream policy | App logs, upstream status, retries and capacity |
| Client timeout yet Nginx status 200 | Client left after response was built/partially sent or logs refer to different requests | Correlation ID, access log, client trace |
| CDN returns 524/504 or custom code | CDN timeout per provider semantics | CDN analytics, origin timeout, Nginx/app logs |
| LB resets connection | Idle/response timeout or target draining | LB access/target logs, connection lifecycle |

Code 499 is an internal code commonly seen in Nginx access logs, not a standard HTTP status actively sent by an application to a client. A CDN or load balancer can alter the error code observed by the client.

### 13.1. Log format with per-upstream timings

In the `http` context:

```nginx
log_format timeout_trace
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';
```

In `server`:

```nginx
access_log /var/log/nginx/timeout-trace.log timeout_trace;
```

Variables separate:

- **request_time**: total Nginx request processing time.
- **upstream_connect_time**: time spent connecting to upstream.
- **upstream_header_time**: time until receiving response headers from upstream.
- **upstream_response_time**: time receiving upstream response.
- **upstream_status**: status of each attempt if multiple tries occurred.

With retries, upstream variables can hold multiple values. Never force every request into a single upstream attempt assumption when analyzing logs.

### 13.2. Correlation IDs across layers

Use a consistent request ID or trace ID to link logs across CDN, LB, Nginx, and application. For example, Nginx can log **$request_id** and forward a trusted ID to the backend.

Do not echo arbitrary client-supplied request ID headers without sanitization/validation. The gateway should determine the trusted ID source, constrain formatting, and ensure the same operation remains identifiable across retries.

Example:

```nginx
proxy_set_header X-Request-ID $request_id;
```

This generates an ID in Nginx for the current request; if preserving a trace ID from a CDN, implement explicit trust rules and validation.

### 13.3. Diagnostic commands

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/timeout-trace.log
```

Log paths depend on package and container setup. `nginx -T` can print hostnames, secret paths, or internal config; redact before sharing.

## 14. Real-world scenarios and coordination

### 14.1. Read API with ~2-second p99

You do not need a 5-minute timeout just to avoid 504s. You could start with an app deadline of 4 seconds, Nginx connect 1 second / read idle 5 seconds, LB origin idle 8 seconds, CDN origin response 10 seconds, and client total 12 seconds.

This is only a hypothesis. Check p95/p99, DNS/TLS timings, queuing, and load variance before finalizing.

### 14.2. 45-second report generation

If a synchronous report needs 45 seconds, verify whether the CDN/LB permits responses that long. You can raise total deadlines across layers, yet evaluate held workers, DB connections, concurrency, and retries.

Another option is turning the report into a background job: the API accepts the request and returns a job ID quickly, and the client polls or receives notifications when done. This is an architectural decision, not merely bumping **proxy_read_timeout** to 5 minutes.

### 14.3. Multi-hour SSE streams

Do not impose a short deadline if the protocol requires long-lived connections, yet set idle timeouts larger than the heartbeat interval across all layers. Clients should reconnect with backoff and resume events where needed.

A CDN enforcing an overall response cap can still terminate the stream despite steady heartbeats; check the streaming capabilities of your plan/service, or design reconnects around the provider's cap.

### 14.4. Large video uploads

Separately configure upload deadlines, body idle timeouts, body size limits, storage timeouts, and post-processing durations. If Nginx buffers requests to disk, monitor temp path capacity and I/O. If streaming directly to the backend, the backend must read bodies steadily and handle disconnects.

### 14.5. Backend unexpectedly slow

If a backend normally responds in 2 seconds yet suddenly takes 20 seconds, raising timeouts is not the first response. Check CPU, DB, queues, dependencies, connection pools, and saturation. Overly long timeouts hold workers and connections longer, letting failures cascade.

## 15. Common misconceptions

| Misconception | Reality |
| --- | --- |
| **proxy_read_timeout 10s** limits total response to max 10 seconds | False: limits silent gaps between upstream reads |
| **keepalive_timeout 30s** limits API processing to 30 seconds | False: applies to idle client connections between requests |
| Client waits 60s so CDN also waits 60s | False: each layer has independent limits |
| **proxy_connect_timeout** is app processing time | False: it limits establishing the upstream connection |
| **proxy_send_timeout** is total upload time | False: limits wait gaps between writes to upstream |
| **client_body_timeout** is overall upload deadline | False: it is the wait gap between body reads |
| **proxy_next_upstream_timeout** is request deadline | False: it is the time window allowed for switching peers |
| Sending heartbeats prevents all CDN timeouts | False: heartbeats help only with matching idle timeouts, not overall caps |
| Nginx timeout means the backend stopped | False: the backend may keep processing after client/proxy disconnects |
| 504 is always returned by the application | False: Nginx/CDN/LB can generate 504s |
| Raising all timeouts increases reliability | False: can hold resources too long and spread incidents |
| Retries always reduce errors | False: retries can amplify load and duplicate side effects |
| **client_max_body_size** is an upload timeout | False: it is a request body size cap |
| 499 is a standard HTTP response from the backend | False: typically an internal Nginx log code when client closes connection |

## 16. Applied exercises

### Exercise 1 — Redraw the timeout path

Diagram Client → CDN → Load balancer → Nginx → App → DB. For each hop, note total timeout, connect timeout, idle timeout, and retries if any. Identify who closes the connection first if the app waits on the DB for 20 seconds.

### Exercise 2 — Calculate a deadline budget

Given client deadline 30s, CDN origin timeout 26s, LB idle timeout 23s, Nginx **proxy_read_timeout 18s**, app deadline 15s. Explain why this ordering makes sense for a single-response API, and why you cannot conclude total request time is always under 18 seconds from **proxy_read_timeout**.

### Exercise 3 — Distinguish idle timeout and overall deadline

Run `/slow-first-byte`, `/heartbeat`, and `/stall-between-chunks` in the lab. Record timings and status codes. Explain why an 18-second total response succeeds when heartbeats fire every 3 seconds, whereas an 8-second silent pause triggers a timeout.

### Exercise 4 — Client leaves before Nginx

Use curl **--max-time 2** against an endpoint taking 8 seconds to respond. Inspect Nginx access logs and backend logs. Explain why the backend may still finish after the client times out, and how to propagate cancellation/deadlines to the application.

### Exercise 5 — Uploads and downloads

Design timeouts for a 2 GB upload and a 5 GB download. Distinguish **client_body_timeout**, **proxy_send_timeout**, **proxy_read_timeout**, **send_timeout**, **client_max_body_size**, and client deadlines. Do not pick one universal number for everything.

### Exercise 6 — Streaming and CDN

An SSE stream emits heartbeats every 15 seconds; CDN idle timeout is 20 seconds, LB idle timeout is 30 seconds, and Nginx **proxy_read_timeout is 60s**. Analyze margins and risks if scheduler/network jitter delays a heartbeat. Then suppose the CDN also enforces a 10-minute overall response cap; explain why heartbeats cannot keep the connection alive indefinitely.

### Exercise 7 — Retry amplification

Client retries 2 attempts, Nginx retries 2 attempts, app retries DB 3 attempts. Calculate maximum DB calls assuming every layer exhausts attempts. Propose a healthier retry budget and how to prevent duplicate side effects on POST.

### Exercise 8 — Designing a runbook

Write a procedure for when clients see 504: gather request IDs, check CDN/LB logs, Nginx status/timings, upstream address/status, app deadlines, and DB latency. Identify signals separating DNS, connect, read, app timeouts, and client disconnects.

### Acceptance criteria

- Distinguish overall deadlines from idle timeouts.
- Explain each Nginx HTTP timeout directive and data direction accurately.
- Order budgets along the actual architectural layers with margins.
- Do not confuse **proxy_read_timeout** with a total response deadline.
- Recognize that CDN/LB semantics differ and require checking provider docs.
- Understand applications need deadlines/cancellation to avoid holding resources after clients leave.
- Evaluate retries, idempotency, and retry amplification.
- Test delays/heartbeats with curl, read statuses/logs, and explain results.

## 17. Official references

- [NGINX Core Module — client_header_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_header_timeout): time to receive request headers.
- [NGINX Core Module — client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_timeout): wait interval between request body reads.
- [NGINX Core Module — send_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#send_timeout): wait interval between response writes to client.
- [NGINX Core Module — keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout): wait time for next request on a keepalive connection.
- [NGINX Proxy Module — proxy_connect_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_connect_timeout): upstream connection setup time.
- [NGINX Proxy Module — proxy_send_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_send_timeout): wait interval between request writes to upstream.
- [NGINX Proxy Module — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout): wait interval between response reads from upstream.
- [NGINX Proxy Module — proxy_next_upstream_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_timeout): window for switching to next upstream.
- [NGINX HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): request/upstream timing variables.
- [curl manual](https://curl.se/docs/manpage.html): `--connect-timeout`, `--max-time`, `--limit-rate`, and `--write-out`.
