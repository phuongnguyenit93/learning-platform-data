# Role of proxy_connect_timeout, proxy_send_timeout, and proxy_read_timeout

When Nginx acts as a reverse proxy, a request typically passes through three stages of communication with the backend: **establishing a connection**, **sending the request**, and then **reading the response**. The three directives `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` set wait limits for these three distinct stages. If misconfigured, the system can return 502/504 even when the backend is healthy, terminate valid uploads, sever active streams, or hold workers and connections longer than necessary.

This lesson belongs to the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module. Its contents apply when Nginx serves virtual hosts and locations, forwards to upstreams, performs load balancing, handles TLS/HTTPS, caching, WebSocket, and gRPC. The focus is understanding precisely **which timer is running, which event resets the timer, and which timeout belongs to which connection**.

After this lesson, you will be able to:

- Describe when Nginx applies connection setup, request send, and response read timeouts to an upstream.
- Distinguish wait intervals between I/O operations from the maximum deadline of an entire request.
- Choose suitable values for standard APIs, large uploads, slow responses, and long-lived streams.
- Distinguish upstream timeouts from timeouts on the client, DNS resolver, load balancer, and application.
- Read `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, and `$request_time` to identify which stage stalled.
- Design consistent time budgets, bounded retries, and reproducible tests.

## 1. Three communication stages between Nginx and upstream

### 1.1. Path of a proxied request

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant U as Upstream
    C->>N: HTTP request
    N->>U: 1. Establish TCP/TLS
    Note over N,U: proxy_connect_timeout
    U-->>N: Connection ready
    N->>U: 2. Send request headers/body
    Note over N,U: proxy_send_timeout
    U-->>N: Request received
    U->>U: Business processing
    U-->>N: 3. Response headers/body
    Note over N,U: proxy_read_timeout
    N-->>C: Forward response
~~~

Three directives act on the **Nginx → upstream connection**:

1. `proxy_connect_timeout`: maximum time for establishing a connection with the proxied server.
2. `proxy_send_timeout`: maximum wait interval between two successive write operations when Nginx sends a request to upstream.
3. `proxy_read_timeout`: maximum wait interval between two successive read operations when Nginx reads a response from upstream.

These are three independent, stage-specific timers. They are not one shared stopwatch that starts when the client sends a request and expires after a fixed number of seconds.

### 1.2. Default values and configuration scope

In the HTTP proxy module, typical default values are:

| Directive | Default | What does it measure? |
|---|---:|---|
| `proxy_connect_timeout` | 60s | Establishing connection to upstream |
| `proxy_send_timeout` | 60s | Wait interval between request writes to upstream |
| `proxy_read_timeout` | 60s | Wait interval between response reads from upstream |

These directives can be placed in `http`, `server`, or `location` contexts following Nginx inheritance rules. If a child `location` declares a value, that value applies to requests matching the `location`; otherwise, settings from higher levels are inherited.

Example:

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;

    proxy_pass http://app_backend;
}
~~~

The values in the example are only a starting point for a typical API, not the right configuration for every backend. Measure actual timings, identify business requirements, and budget each layer before choosing numbers.

### 1.3. Time units

Nginx supports units such as `ms`, `s`, `m`, `h`, and `d` in timeout directives. Example:

~~~nginx
proxy_connect_timeout 2500ms;
proxy_send_timeout 20s;
proxy_read_timeout 1m;
~~~

Write units explicitly so reviewers can read them immediately. `proxy_read_timeout 60` is error-prone when editing configurations; `60s` is much clearer.

## 2. proxy_connect_timeout: upstream connection establishment time

### 2.1. Where does the timer start and end?

When Nginx needs to send a request to an upstream, it must establish a connection to the selected address and port. `proxy_connect_timeout` limits the time for this step.

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_pass http://10.30.0.25:8080;
}
~~~

Conditions that can make connecting slow or fail:

- The backend machine is down or has no route to that IP.
- A firewall silently drops SYN packets, forcing TCP connect to wait through retransmissions.
- The backend port is closed or the process is not listening.
- Network infrastructure is congested.
- With HTTPS upstreams, connection setup also includes the TLS handshake; TLS/certificate failures can fail the request during this phase.

Once the connection is established, the connect stage ends and Nginx moves on to sending the request. If the timeout expires before the connection is ready, Nginx aborts that attempt.

Nginx documentation notes that the connect timeout **cannot usually exceed 75 seconds** due to OS limits/realities and connection mechanics. Never use an excessively long value to compensate for an unhealthy backend or network.

### 2.2. Connection refused vs. connection timeout

These two cases are often confused:

| Scenario | What happens on the network | Typical observed result |
|---|---|---|
| Port closed, host returns RST | TCP rejects quickly | Nginx usually returns 502 Bad Gateway |
| Firewall drops SYN or route is blackholed | No connection response | Waits up to `proxy_connect_timeout` then returns 504 |
| Host fails to resolve at DNS step | No IP to connect to | Resolution error, not a TCP connect timeout |
| TCP connects, yet upstream TLS fails | TCP opened, but TLS handshake/certificate invalid | Usually a gateway error; check TLS error log |
| Backend accepts connection, yet does not process request | Connection already established | May hit `proxy_send_timeout` or `proxy_read_timeout` in later stages |

Final status also depends on error type, timing, and whether upstream returned a valid HTTP response. **Do not deduce root cause solely from 502 or 504**; read the error log along with `$upstream_addr`.

### 2.3. DNS does not share a simple bucket with proxy_connect_timeout

When an upstream hostname is resolved when Nginx loads its configuration, errors can appear during `nginx -t` or reload, before any request enters the `location`.

When using a runtime resolver (such as `proxy_pass` with a hostname in a variable or appropriately configured dynamic upstream), DNS queries have their own timer such as `resolver_timeout`:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;
    resolver_timeout 5s;
}
~~~

`resolver_timeout` controls how long Nginx waits for DNS resolution under Nginx's resolver mechanism. `proxy_connect_timeout` applies to establishing the connection to the upstream address once an address is available. Thus, increasing connect timeout is not a fix for DNS timeouts.

### 2.4. Values too short vs. too long

**Too short:**

- Remote backends or those with slower TLS handshakes can be dropped even when healthy.
- Brief network load spikes can trigger bursts of 504s.
- Retrying to another backend amplifies cluster load when many requests fail simultaneously.

**Too long:**

- Requests hold resources waiting on an unresponsive backend.
- Front clients or LBs may expire before Nginx, leaving Nginx waiting for a client that already disconnected.
- Pending connections accumulate, raising latency and exhausting connection limits.

Choose connect timeout based on normal connection latency, acceptable variance, and the end-to-end time budget—not simply by relying on the default.

## 3. proxy_send_timeout: time sending the request to upstream

### 3.1. It measures the wait interval between writes

`proxy_send_timeout` does not set a total time limit for sending the entire request body. It sets a limit **between two successive write operations** as Nginx transmits the request to upstream.

~~~nginx
location /upload/ {
    proxy_send_timeout 20s;
    proxy_pass http://upload_backend;
}
~~~

If the backend reads requests slowly, the socket send buffer fills up and Nginx cannot write further; the timer expires if the gap between writes exceeds 20 seconds.

Conversely, if Nginx continues writing chunks of data steadily, the request can take more than 20 seconds total without violating `proxy_send_timeout`. This is the key difference between an **inactivity timeout** and a **total deadline**.

### 3.2. Factors affecting request sending

- Large request headers and bodies.
- Slow uploads from the client.
- Backend reading the body slowly or blocking while writing to storage.
- Network congestion or TCP flow control.
- Buffering and the amount of data Nginx has already received from the client.
- HTTP/1.1, chunked requests, and upstream version configuration.

`proxy_send_timeout` measures the Nginx → upstream path. It does not measure the time the client takes to send the body to Nginx. If the client uploads too slowly, check client-side Nginx timeouts such as `client_body_timeout`, rather than trying to substitute `proxy_send_timeout`.

### 3.3. Impact of proxy_request_buffering

With `proxy_request_buffering on` (the usual default), Nginx generally reads the entire request body from the client before sending the body to upstream; large bodies may be written to temporary files.

~~~nginx
location /upload/ {
    client_max_body_size 100m;
    client_body_timeout 30s;

    proxy_request_buffering on;
    proxy_send_timeout 20s;

    proxy_pass http://upload_backend;
}
~~~

In this mode:

1. Client uploads the body to Nginx.
2. Nginx reads/buffers the body.
3. Once the full body is available, Nginx sends the request to upstream.
4. `proxy_send_timeout` governs the process of writing the request to upstream.

If the client takes 90 seconds to upload steadily, `proxy_send_timeout 20s` does not automatically cut off the upload at second 20. `client_body_timeout` is one of the timers governing pauses between client body reads.

With `proxy_request_buffering off`, Nginx can forward the body to upstream as soon as it arrives:

~~~nginx
location /upload-stream/ {
    client_max_body_size 100m;
    client_body_timeout 30s;

    proxy_request_buffering off;
    proxy_send_timeout 20s;

    proxy_pass http://upload_backend;
}
~~~

If the backend reads slowly, upstream writes can experience backpressure while the client is still uploading. The Client → Nginx and Nginx → upstream hops interact, so test with large bodies and a slow-reading backend in a lab. Once the request body has started being sent to an upstream, Nginx's ability to retry another backend may be restricted.

### 3.4. Request send timeout does not mean the backend aborted

If Nginx hits `proxy_send_timeout`, the upstream connection may close. The backend might already have received part of the body, created a temporary file, or started an operation. Closing the socket does not automatically delete partial data or roll back a transaction.

For uploads:

- Write to temporary files, verify size/checksum, and only then finalize.
- Clean up or mark incomplete uploads when errors are detected.
- If using multipart/object storage, manage upload session lifecycles.
- For APIs with side effects, use idempotency keys and queryable state.

## 4. proxy_read_timeout: waiting for a response from upstream

### 4.1. Response read timer from backend

After Nginx sends the request, upstream may need time to process before returning a response. `proxy_read_timeout` limits the wait interval **between successive read operations from upstream**.

~~~nginx
location /reports/ {
    proxy_read_timeout 45s;
    proxy_pass http://report_backend;
}
~~~

This covers both when Nginx is waiting for the first byte of the response (typically response headers) and subsequent waits between reading parts of the response. If upstream transmits no data within the configured interval, Nginx can close the connection and return a gateway timeout.

### 4.2. This is not the maximum time for the entire response

Example configuration:

~~~nginx
proxy_read_timeout 30s;
~~~

Suppose the backend processes for 90 seconds before sending response headers and body. Because no data arrives in the first 30 seconds, Nginx times out before receiving the result.

However, if the backend sends data steadily with intervals under 30 seconds, the response can last 90 seconds or longer in total without violating this timer.

~~~mermaid
gantt
    title proxy_read_timeout 30s measures silent intervals, not total duration
    dateFormat  ss
    axisFormat %S s
    section Backend
    Process and silent 20s :a1, 00, 20s
    Send chunk 1           :milestone, m1, 20, 0s
    Process 20s            :a2, 20, 20s
    Send chunk 2           :milestone, m2, 40, 0s
    Process 20s            :a3, 40, 20s
    Send chunk 3           :milestone, m3, 60, 0s
~~~

The diagram shows 20-second silent intervals, each shorter than the 30-second timeout. The overall stream still spans 60 seconds.

### 4.3. Slow before headers vs. slow between chunks

Two types of slow responses may look identical to users yet appear differently in logs:

**Slow before response headers:**

~~~text
Nginx sends request
       |
       |---- backend processes 40 seconds, sends no bytes ----|
                                                              HTTP 200 + headers
~~~

With `proxy_read_timeout 30s`, Nginx can time out before receiving headers.

**Slow between chunks:**

~~~text
Nginx receives headers + chunk 1
       |
       |---- backend silent 40 seconds ----|
                                         chunk 2
~~~

This case can also time out even though headers were received. If the backend sends periodic heartbeats/chunks at intervals shorter than the timeout, Nginx can keep holding the response open.

### 4.4. Use for regular APIs and streaming endpoints

Short JSON APIs can use a read timeout sized for expected processing time:

~~~nginx
location /api/ {
    proxy_read_timeout 30s;
    proxy_pass http://api_backend;
}
~~~

Long SSE/streaming endpoints need a different policy:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 75s;
    proxy_pass http://event_backend;
}
~~~

If the backend sends a heartbeat every 20 seconds, silent gaps stay below 75 seconds. However:

- Heartbeats must actually travel backend → Nginx; data sent in the reverse direction by the client does not reset the upstream read timer.
- If a framework, CDN, or another proxy buffers heartbeats, Nginx may not receive data in time.
- If the backend dies without closing the socket, heartbeats/timeouts are needed to detect stalled connections.
- Disabling buffering does not replace timeouts and does not automatically ensure the backend stops when the client disconnects.

### 4.5. WebSocket and gRPC

For WebSocket over HTTP proxy, `proxy_read_timeout` limits silent periods when Nginx reads data from upstream after the upgrade. If the WebSocket server sends no data/pings for longer than the timeout, the tunnel may close. Server ping/heartbeat intervals must align with this timeout and other proxy layers.

With `grpc_pass`, Nginx provides corresponding gRPC module directives:

- `grpc_connect_timeout`
- `grpc_send_timeout`
- `grpc_read_timeout`

Do not assume `proxy_read_timeout` applies to a location using `grpc_pass`. Configure and verify the right module directives, gRPC client deadlines, and application cancellation contexts. Long-running RPCs that make progress/send trailers still need testing under the real protocol.

## 5. Comparing the three timeouts in one table

| Criterion | `proxy_connect_timeout` | `proxy_send_timeout` | `proxy_read_timeout` |
|---|---|---|---|
| Data direction | Nginx opens connection to upstream | Nginx → upstream | Upstream → Nginx |
| Stage | Before sending request | Sending request headers/body | Receiving response headers/body |
| Timeout condition | Connection not established within allowed time | Too long without being able to write more request data | Too long without reading subsequent data |
| Is it total time? | Not total request time | No | No |
| Failure example | Firewall drops SYN | Backend stops reading upload | Backend processes too long/stream stalls |
| Useful log fields | `$upstream_connect_time` | May need logs/error logs and request body metrics | `$upstream_header_time`, `$upstream_response_time` |
| Sensitive endpoints | All proxied requests | Large uploads/bodies | Slow APIs, reports, SSE, WebSocket |
| Matching client timeout? | Client connect timeout is another hop | Client upload timeout is another hop | Client total time/response read is another hop |

Do not set all three to the same value just because all three default to 60 seconds. Each stage has its own latency distribution and risk profile.

## 6. Distinguishing upstream timeouts from client and Nginx timeouts

### 6.1. Timers do not replace each other

| Directive/setting | Connection or stage | Question it answers |
|---|---|---|
| `proxy_connect_timeout` | Nginx → upstream | How long at most does Nginx wait to establish a backend connection? |
| `proxy_send_timeout` | Nginx → upstream | How long can Nginx wait between request writes? |
| `proxy_read_timeout` | Upstream → Nginx | How long can Nginx wait between response reads? |
| `client_header_timeout` | Client → Nginx | How long does Nginx allow for receiving request headers from the client? |
| `client_body_timeout` | Client → Nginx | How long does Nginx wait between request body reads? |
| `send_timeout` | Nginx → client | How long does Nginx wait between response writes to the client? |
| `keepalive_timeout` | Idle client connection | How long is an idle keepalive connection retained? |
| `resolver_timeout` | Nginx → DNS resolver | How long to wait for runtime name resolution? |
| Curl `--connect-timeout` | Curl → server/proxy | How long can curl's connection phase last? |
| Curl `--max-time` | Entire curl transfer | Maximum total request/response time from the client? |
| Load balancer/CDN timeout | Front proxy ↔ Nginx | How long does the front layer wait on the origin? |
| Application deadline | Backend handler/DB/worker | Maximum duration business work is allowed to run? |

For instance, a client closing the connection after 20 seconds does not prove `proxy_read_timeout` expired. It could be curl `--max-time 20`, a 20-second CDN timeout, or application self-cancellation. Identify which layer triggered the event.

### 6.2. Example of layered timeouts

Suppose a system has the following budget:

~~~text
Application deadline:          25s
Nginx proxy_read_timeout:      30s
Load balancer origin timeout:  35s
Client total timeout:          40s
~~~

The intent is to give the application a chance to finish or return a controlled error before Nginx gives up waiting; give Nginx time to return the response before the LB closes the connection; and give the client slightly longer than the LB.

This is only an example of ordering, not an absolute rule. A streaming endpoint needs silent-gap timeouts; a slow-returning API might use an async job instead of raising every timer to several minutes. If the LB timeout is shorter than Nginx's, the LB can close early and Nginx logs 499 while the backend keeps running.

### 6.3. Set application deadlines to avoid unbounded work

Nginx timeouts are communication limits. Backends should maintain their own deadlines/cancellations for:

- Database queries.
- Downstream service calls.
- Queue or lock waits.
- CPU computations.
- Object storage reads/writes.

If you only set `proxy_read_timeout 10m` while DB queries have no timeout, an incident can tie up connection pools and workers indefinitely. Conversely, if the application deadline is much shorter than business requirements, the backend may fail even while Nginx is willing to wait.

Timeouts should be ordered and justified at every layer, and propagated as deadlines/contexts where application architecture supports it.

## 7. Impact of retries and upstream load balancing

### 7.1. One request can have multiple connects/reads

~~~nginx
upstream api_pool {
    server 10.30.0.25:8080;
    server 10.30.0.26:8080;
}

location /api/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 12s;

    proxy_pass http://api_pool;
}
~~~

Nginx can try another server in allowed cases such as connection errors or timeouts. Total request duration can span multiple attempts and wait phases, so you cannot deduce the total deadline just by reading one `proxy_read_timeout` value.

`proxy_next_upstream_timeout` caps the window during which a request can be passed to the next server under retry rules; it is not an end-to-end total timeout across all operations at all layers. `proxy_next_upstream_tries` caps attempt count.

### 7.2. Retries are not always safe

- Nginx can only try another server before any response has been sent to the client.
- Non-idempotent requests already sent to upstream have default retry restrictions; do not enable `non_idempotent` without application-level idempotency.
- If the request body was partially streamed, replaying it safely is not always possible.
- Repeated retries can overload backends further while the system is already slow.
- Client, CDN, Nginx, and SDK can all retry simultaneously, creating a retry storm.

For creating orders, payments, sending emails, or mutating data, use idempotency keys, transactions, and queryable state. A timeout only indicates a layer did not get a timely result; it does not prove the backend avoided executing side effects.

### 7.3. Do not set overly short timeouts and rely on retries

If each backend takes 4 seconds under normal load yet `proxy_read_timeout` is only 2 seconds, Nginx may abandon a healthy backend and shift the request to another server. That creates duplicate load and increases latency. Before enabling retries, measure latency distributions, pick reasonable timeouts, and investigate why backends are slow.

## 8. Sample configurations by workload type

### 8.1. Typical JSON API

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;

    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://api_backend;
}
~~~

Assumes APIs typically respond in under a few seconds without long streams. These values set clear wait bounds, though you should measure p95/p99, load spikes, and database timeouts.

### 8.2. Large uploads

~~~nginx
location /upload/ {
    client_max_body_size 200m;
    client_body_timeout 60s;

    proxy_request_buffering on;
    proxy_connect_timeout 3s;
    proxy_send_timeout 60s;
    proxy_read_timeout 60s;

    proxy_pass http://upload_backend;
}
~~~

In this example, `client_body_timeout` manages pauses while Nginx reads the body from the client; `proxy_send_timeout` manages writing the body/request to the backend. If the backend reads slowly, measure write throughput and buffers. For streaming uploads, consider `proxy_request_buffering off`, while testing incomplete body handling and retries.

### 8.3. Long-running report API

If an endpoint needs 2 minutes of computation before returning results, raising `proxy_read_timeout` to 2 minutes keeps Nginx from cutting the connection, yet front clients/LBs may still time out. A more resilient pattern:

~~~text
POST /reports
    → save job and return 202 Accepted + report_id

GET /reports/{report_id}
    → queued / running / succeeded / failed

GET /reports/{report_id}/download
    → download result when ready
~~~

If synchronous requests are still used, settings must align with application, LB, and client deadlines—not merely raising one timer in Nginx.

### 8.4. SSE/streaming responses

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 75s;

    proxy_pass http://event_backend;
}
~~~

The backend must send heartbeats more frequently than 75 seconds. `proxy_send_timeout` here still governs requests sent to the backend, not Nginx sending events to the client; if clients read slowly, check `send_timeout` and flow control on the Nginx → client path.

### 8.5. HTTPS upstream

~~~nginx
location /secure-api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;

    proxy_pass https://api.internal.example.test:8443;
}
~~~

With HTTPS upstreams, connection setup includes completing the TLS handshake before HTTP exchange begins. If CA/SAN/SNI is wrong, requests fail even though the TCP port is open. Do not raise connect timeout to "fix" certificate verification errors; inspect TLS error logs and CA/hostnames.

## 9. Reading logs to pinpoint which stage timed out

### 9.1. Upstream timing variables

A helpful `log_format`:

~~~nginx
log_format proxy_timing
    'rid=$request_id request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time="$request_time" '
    'bytes_sent=$body_bytes_sent';

server {
    access_log /var/log/nginx/proxy-timing.log proxy_timing;
}
~~~

Meaning of variables:

| Variable | How to read |
|---|---|
| `$upstream_connect_time` | Time to establish upstream connection; with HTTPS may include TLS handshake |
| `$upstream_header_time` | Time until Nginx receives response headers from upstream |
| `$upstream_response_time` | Upstream response time as measured by Nginx; may contain multiple values on retries |
| `$request_time` | Total Nginx request processing time until logging |
| `$upstream_addr` | Upstream address(es) tried |
| `$upstream_status` | Recorded status codes from upstream attempts |
| `$status` | Final status in Nginx access log |

With retries, upstream variables can contain lists of multiple values separated by attempt/group. Read the full string rather than checking only the first or last entry.

### 9.2. Sample logs and interpretation

**Slow connection:**

~~~text
status=504 upstream="10.30.0.25:8080"
connect="3.001" header="-" response="3.001" request_time="3.002"
~~~

This illustrates a connection attempt expiring after roughly 3 seconds. Read the error log to determine TCP connect timeout, firewall drop, or another cause.

**Fast connect yet slow waiting for response headers:**

~~~text
status=504 upstream="10.30.0.25:8080"
connect="0.002" header="-" response="30.001" request_time="30.002"
~~~

Likely the backend received the request yet failed to send headers within the allowed time; verify the `upstream timed out while reading response header from upstream` message and application logs.

**Response headers arrived, then body stalled:**

~~~text
status=504 upstream="10.30.0.25:8080"
connect="0.002" header="0.010" response="30.011" request_time="30.012"
~~~

This example suggests headers arrived early, yet reading the rest of the response timed out. If headers/body already started going to the client, the actual status depends on whether Nginx had already sent headers out; logs cannot be interpreted separately from the response stage.

### 9.3. Error logs add context

Common messages:

| Error log | Stage |
|---|---|
| `upstream timed out ... while connecting to upstream` | Establishing connection |
| `upstream timed out ... while sending request to upstream` | Sending request |
| `upstream timed out ... while reading response header from upstream` | Waiting for response headers |
| `upstream timed out ... while reading upstream` | Reading response body/continuing response |
| `connect() failed (111: Connection refused) while connecting to upstream` | Fast connection refusal |
| `SSL_do_handshake() failed` | TLS handshake, typically at upstream or corresponding listener |

Log strings, errno codes, and formatting can vary by OS/Nginx version. Combine error logs with access logs containing request IDs and backend logs. Do not leave global debug logging enabled on production just to inspect one request.

## 10. Controlled testing of the three timeouts

### 10.1. Checking syntax and loaded config

~~~bash
nginx -V
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` prints version/build flags. `nginx -t` validates syntax and certain load conditions. `nginx -T` displays effective timeouts declared at `http`/`server`/`location` and whether specific locations override them.

If using systemd and syntax is valid, reload with `sudo systemctl reload nginx`. In containers or custom instances, use the appropriate mechanism. Do not apply timeout-inducing examples on production.

### 10.2. Testing connect timeout

To test `proxy_connect_timeout`, you need an IP/port where connection packets are **dropped or unanswered** in a lab environment. A closed port typically returns RST immediately and triggers connection refused rather than a true timeout test.

~~~nginx
location /connect-test/ {
    proxy_connect_timeout 2s;
    proxy_pass http://192.0.2.10:8080;
}
~~~

The IP `192.0.2.10` is a documentation address only. In a lab, replace it with a permitted test endpoint exhibiting dropped-connection behavior. Observe:

- Does the request spend roughly 2 seconds in the connect phase?
- Does the error log record `while connecting to upstream`?
- Is `$upstream_connect_time` close to the limit?
- Is the final status 504 or another error depending on circumstances?

If using an unlistening port on localhost, the result is likely immediate refusal; that tests fast connection failure, not a connect timeout.

### 10.3. Testing send timeout

You need a backend that accepts TCP yet reads the request body slowly or stops reading, and a request body large enough that Nginx stalls waiting to write upstream.

~~~nginx
location /send-test/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_send_timeout 2s;
    proxy_pass http://slow_reader_backend;
}
~~~

Use a rate-limited client upload or large body in the lab environment:

~~~bash
curl -v --limit-rate 32k \
  --data-binary @large-test-file.bin \
  http://127.0.0.1:8080/send-test/
~~~

`--limit-rate` throttles curl's transfer speed depending on version; this test only creates a slow client upload. To genuinely trigger `proxy_send_timeout`, the backend must read slowly enough to backpressure Nginx writes. If Nginx buffers the full body and the backend reads quickly, the timeout may not trigger. Check error logs for `while sending request to upstream`.

### 10.4. Testing read timeout before response headers

Use a backend endpoint that intentionally waits longer than the timeout before sending its first byte. Nginx example:

~~~nginx
location /wait-header/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 3s;
    proxy_pass http://delay_backend;
}
~~~

Call:

~~~bash
curl -v --max-time 10 \
  http://127.0.0.1:8080/wait-header/
~~~

If the backend stays silent for 5 seconds before responding, Nginx can terminate after roughly 3 seconds of waiting to read. Error logs typically show `while reading response header from upstream`.

### 10.5. Testing read timeout between chunks

A streaming endpoint can send an initial chunk and then wait longer than the timeout before the next chunk:

~~~nginx
location /slow-chunks/ {
    proxy_buffering off;
    proxy_read_timeout 3s;
    proxy_pass http://delay_backend;
}
~~~

Backend sends:

~~~text
t=0s: HTTP 200 + chunk "start"
t=5s: chunk "finish"
~~~

The client may receive the 200 header and first chunk; after 3 seconds of silence, Nginx closes the stream before the second chunk arrives. An already started response cannot be turned into a clean 504 HTML page; the client sees an incomplete body or closed connection.

### 10.6. Test matrix

| Test | Simulated condition | Directive | Expected signal |
|---|---|---|---|
| Fast connect succeeds | Backend listening normally | `proxy_connect_timeout` | Low connect time |
| Connect refused | Closed port returns RST | `proxy_connect_timeout` | Fast error without waiting out timeout |
| Connect dropped | No TCP response | `proxy_connect_timeout` | Timeout while connecting |
| Send backpressured | Backend reads body too slowly | `proxy_send_timeout` | Timeout while sending request |
| Slow client upload | Client trickles body | `client_body_timeout` | Client-body timeout if read gap exceeds limit |
| Waiting for response headers | Backend sends no first byte | `proxy_read_timeout` | Timeout while reading response header |
| Long chunk gap | Backend sends a chunk then goes silent | `proxy_read_timeout` | Stream closes when gap exceeds limit |
| Steady heartbeats | Backend sends chunks before each timeout | `proxy_read_timeout` | Stream continues despite long total duration |
| Slow-reading client | Nginx struggles writing response to client | `send_timeout` and buffering | Distinguish from upstream read timeout |

## 11. Real-world scenarios and choosing values

### 11.1. Short-processing APIs

Suppose backend p99 is around 4 seconds, normal connect is under 100 ms, and request bodies are small:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 12s;
    proxy_pass http://api_backend;
}
~~~

This is only an example. If the backend occasionally needs 15 seconds for reports or downstream calls, separate that endpoint rather than raising every API's timeout to 2 minutes. Overly generous timeouts tie up resources when the backend degrades.

### 11.2. Large uploads

For uploads, measure separately:

- Client → Nginx: upload speed, `client_body_timeout`, body limit.
- Nginx → upstream: backend read speed, `proxy_send_timeout`.
- Upstream → Nginx: backend validation/response time, `proxy_read_timeout`.
- Nginx → client: upload result return time, `send_timeout`.

A 500 MB upload can take several minutes if transferred steadily. A 30-second gap timeout can remain valid as long as data progresses; total upload lasting over 30 seconds does not violate it.

### 11.3. Long-processing APIs

If a backend needs several minutes without sending a response, raising `proxy_read_timeout` only makes Nginx wait longer. Evaluate:

- Can the client keep the connection open that long?
- Does the CDN/LB have a shorter timeout?
- Do backend workers/DBs have separate limits?
- Can users leave the page and return later for results?
- Can you return 202 and create a durable job?

For heavy workloads, a job/status/download pattern is generally easier to operate than a long-running synchronous HTTP request.

### 11.4. Streaming and heartbeats

A stream needs a defined heartbeat cadence, e.g., backend sending an SSE comment every 15 seconds:

~~~text
: keep-alive

~~~

If `proxy_read_timeout` is 60 seconds, a 15-second heartbeat provides comfortable headroom. Still account for other CDNs/LBs and buffering across layers. Heartbeats from client to server do not substitute for upstream-to-Nginx heartbeats for the response read timer.

## 12. Common configuration mistakes

1. **Treating `proxy_read_timeout` as total API time.** It measures silent gaps between reads, not a whole-request deadline.
2. **Using `proxy_send_timeout` to fix slow client uploads.** It applies when Nginx writes requests to upstream; client-body timeout belongs to another hop.
3. **Raising all three timeouts very high.** Holds many waiting connections, hides slow backends, and exhausts resources.
4. **Setting Nginx timeouts longer than front LBs without reason.** The LB closes early while Nginx keeps waiting for a departed client.
5. **Using `proxy_read_timeout` for DNS.** Runtime DNS has `resolver_timeout`; DNS failures require checking the resolver.
6. **Confusing refused with timeout.** Closed ports fail fast; testing connect timeout requires a drop/no-response scenario.
7. **Enabling retries to mask overly short timeouts.** Retries multiply load and cause duplicate side effects.
8. **Disabling buffering without understanding body behavior.** Streaming uploads can expose backends to incomplete requests and restrict retries.
9. **Using huge timeouts for WebSockets without heartbeats.** Dead connections hold resources long; use ping/pong and session limits.
10. **Looking only at the final status.** 504 does not specify connect, send, or read; check error logs and timing variables.
11. **Assuming the backend cancels when Nginx times out.** Closing the socket does not automatically roll back DB work or stop jobs.
12. **Copying HTTP proxy timeouts to gRPC.** `grpc_pass` has its own `grpc_*_timeout` directives.

## 13. Pre-deployment review checklist

For every proxy `location`, answer:

- What are the upstream hostname/IP and port? Is runtime DNS used?
- What is the connect timeout? Does it fit network/TLS latency and the system-wide budget?
- Are request bodies small or large? Is buffering enabled? How fast does the backend read bodies?
- Is the send timeout adequate for request writing without holding connections indefinitely?
- How long does the backend normally take before the first byte? What are p95/p99?
- Does the endpoint return a short body or stream? What is the largest heartbeat gap?
- Is the read timeout larger than valid silent intervals while still catching hung backends?
- Are client, CDN/LB, and application deadlines ordered sensibly?
- Can retries cause duplicate processing? Are idempotency keys/transactions present?
- Do logs capture connect/header/response times and request IDs?
- Have refused, dropped connect, slow upload, delayed header, and slow chunk cases been tested?
- Do WebSocket/gRPC locations use their proper directive sets/modules?
- When the client aborts, does the backend detect cancellation and release resources?

## 14. Self-check exercises

1. State the stages where `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` apply. Redraw a request path and mark each timer.
2. Why does `proxy_read_timeout 30s` not mean the entire response must finish within 30 seconds? Give an example of a valid 5-minute stream.
3. A closed backend port returns RST immediately. Why is this not a valid test for connect timeout? What kind of network condition must be simulated?
4. Nginx connects to an HTTPS backend; TCP opens, yet the certificate mismatches the hostname. What kind of problem is this? Why does raising `proxy_connect_timeout` not fix it?
5. A client uploads a 100 MB body over 90 seconds at a steady rate. With `proxy_request_buffering on` and `proxy_send_timeout 20s`, why can you not conclude the request will time out after 20 seconds?
6. With `proxy_request_buffering off`, the backend reads the body very slowly. Describe how backpressure can cause `proxy_send_timeout` to expire.
7. Distinguish `client_body_timeout` from `proxy_send_timeout` using two scenarios on the same upload request.
8. Backend waits 40 seconds before response headers; `proxy_read_timeout` is 30 seconds. Predict the outcome and error log signature.
9. Backend returns headers/first chunk after 1 second, then goes silent for 35 seconds; read timeout is 30 seconds. Why might the client already see HTTP 200 while the stream still cuts off?
10. SSE sends a heartbeat every 20 seconds; Nginx read timeout is 60 seconds. Total stream lasts 30 minutes. Will it necessarily time out? What other proxy layers must be checked?
11. Client timeout 20 seconds, LB timeout 25 seconds, Nginx read timeout 30 seconds, backend deadline 40 seconds. Identify the flaw in this budget order and propose a better arrangement.
12. Nginx logs `$upstream_connect_time=3.001` with no header time. Which error log entry should you inspect to confirm connect timeout?
13. `$upstream_connect_time` is low yet `$upstream_header_time` is very high. What might the backend be doing? Distinguish this from a slow response body.
14. A request retries from backend A to B; why can total time exceed one `proxy_read_timeout`? Which log variables can contain multiple attempts?
15. When should you avoid configuring `proxy_next_upstream non_idempotent`? Give an example involving payments or order creation.
16. Why must `resolver_timeout` and `proxy_connect_timeout` be checked separately when using dynamic upstream hostnames?
17. A WebSocket only has client → upstream traffic while the server sends no heartbeats. Which timer can close the tunnel, and why might client-sent pings be insufficient?
18. A location uses `grpc_pass`. Why check `grpc_read_timeout` instead of copying `proxy_read_timeout` by default?
19. Design three separate tests: dropped TCP connect, backend reading upload slowly, backend pausing between two chunks. Record status, error log, and timing variables.
20. An endpoint returns 504 after 30 seconds, yet the backend keeps writing data to the DB. Explain why proxy timeouts do not roll back tasks and propose idempotency/cancellation mechanisms.
21. Distinguish `send_timeout` from `proxy_read_timeout` when a client reads the response very slowly. How does `proxy_buffering on` make a difference?
22. A system has multiple locations sharing an upstream, yet each endpoint has different latencies. How would you organize timeouts across `http`, `server`, or `location` for easy review and to avoid unexpected overrides?

When practicing, separately record **connection start/end timestamps**, **request send duration**, **response header arrival time**, **largest silent interval between chunks**, **total duration**, **timeouts from each layer**, and **backend outcome**. Only by separating these milestones will you know which timer to adjust instead of raising timeouts by guesswork.
