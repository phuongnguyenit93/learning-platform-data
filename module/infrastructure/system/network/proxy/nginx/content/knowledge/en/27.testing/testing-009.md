# Simulating Upstream Failures, Slow Responses, and Disconnects

In the **NETWORK_PROXY_NGINX** module, Nginx sits between clients and one or more backends. When backends are healthy, a reverse proxy usually just forwards requests and responses. When an upstream fails, responds slowly, or closes the connection unexpectedly, Nginx must decide whether to return an error to the client, wait longer, or try another upstream. Those decisions directly affect latency, error rates, and business operation correctness.

Testing fault behavior requires creating reproducible scenarios: an upstream port not listening, a backend accepting a socket and closing, returning HTTP 5xx, delaying response headers, sending body chunks with long pauses, or closing the connection mid-body. Each scenario can produce different statuses and logs. In particular, **502, 504, and 499 describe different failure classes**: invalid upstream response/connection failure, upstream timeout, and client closing the request.

Nginx can retry to another upstream according to the **proxy_next_upstream** directive, but retrying has conditions. Nginx cannot switch a response already partially sent to the client to another backend as if nothing had happened. Retrying write requests can also cause duplicate side effects if the backend already processed the request before the response was lost. Therefore, testing must observe client responses, access logs, error logs, and backend logs together.

This lesson focuses on **simulating upstream failures, slow responses, and disconnects**, setting timeouts, retry conditions, passive health checks, handling non-idempotent requests, testing with curl, and building a local fault server. Content ties directly into reverse proxying, upstream/load balancing, HTTP status, logging, request latency, and production troubleshooting.

After this lesson, you will be able to:

- Classify connection errors, response errors, timeouts, and client aborts.
- Distinguish HTTP 502, 503, 504, and Nginx's logged status 499.
- Simulate connection refused, reset/close, invalid responses, HTTP 5xx, and slow responses.
- Distinguish connection timeouts from inter-read/inter-write timeouts.
- Configure `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout`.
- Understand the limits of `proxy_next_upstream` and when Nginx may retry.
- Design safe retries for idempotent requests and avoid unsafe side-effect retries.
- Bound retry counts and retry duration.
- Observe `upstream_addr`, `upstream_status`, `upstream_response_time`, and error logs.
- Distinguish passive failure handling in NGINX Open Source from active health checks in NGINX Plus.
- Build a Python fault server and Nginx primary/backup setup for testing.
- Create an upstream fault-testing checklist before production deployment.

## 1. Failure Map Between Client, Nginx, and Upstream

### 1.1. Points Where Failures Can Occur

```mermaid
flowchart LR
    C[HTTP client] --> N[Nginx reverse proxy]
    N -->|Connect| U[Upstream backend]
    U -->|HTTP response| N
    N -->|HTTP response| C
    U -.->|Refused / reset / no route| N
    U -.->|Slow headers or body| N
    C -.->|Client timeout / abort| N
```

Errors can happen before Nginx connects to the backend, while waiting for headers, while reading the body, after the response has begun streaming to the client, or when the client aborts the request.

### 1.2. Connection Refused

Nginx attempts to connect to an upstream address/port, yet no process is listening or a firewall actively rejects it. Typically Nginx returns **502 Bad Gateway** and the error log records details such as `connection refused`.

Common causes:

- Backend not started or crashed.
- Wrong upstream port or address.
- Container/service not ready yet.
- Firewall rejecting connections.
- Backend bound only to loopback in a different network namespace.

### 1.3. Connection Reset or Premature Upstream Close

The backend accepts the connection and then closes the socket before sending a valid response. Nginx may return 502 if no response was sent to the client yet. The error log typically mentions `upstream prematurely closed connection` or `connection reset`.

If the backend closes after sending headers or part of the body, Nginx may have already begun forwarding data to the client. In that case Nginx cannot replace the response via another backend; the client may see a truncated body, connection reset, or read error.

### 1.4. HTTP 5xx from the Backend

The backend can return a valid HTTP response such as 500, 502, 503, or 504. This is a response sent by the upstream; Nginx can forward that status as-is unless retry or error interception is configured.

Do not equate every HTTP 5xx with a connection failure. A valid HTTP 503 means the upstream returned a response; inspect the body/headers and application logs to understand why.

### 1.5. Upstream Timeout

Nginx connects to the backend but waits for data beyond the configured timeout. If no response has been sent to the client yet, Nginx typically returns **504 Gateway Timeout**.

Timeouts can occur in multiple phases:

- Connecting to the upstream.
- Writing the request/body to the upstream.
- Waiting for response headers or subsequent data.
- Reading the response body between data chunks.

These timeouts have different semantics; pick the right directive.

### 1.6. Client Abort and Status 499

The client may close the socket, close a browser tab, hit an SDK timeout, or lose network before Nginx finishes sending the response. Nginx typically logs **499** in the access log for `client closed request`.

499 is an internal Nginx log status, not a standard HTTP status sent to the client. Once the client closes the connection, there is no client left to receive a 499 response.

If 499s spike, check client timeouts, retry policies, network, backend latency, and proxy timeouts. Do not automatically blame the backend.

## 2. Distinguishing Common Statuses

| Code/state | Common source/meaning | Investigation path |
|---|---|---|
| 200/2xx | Successful response from upstream or Nginx | Check body and business outcome |
| 500 | Backend application error or Nginx internal error | Backend logs, Nginx error log |
| 502 | Upstream unreachable, closed early, or invalid response | Connect/reset/header parsing |
| 503 | Backend actively reporting unavailable or policy/service unready | Readiness, maintenance, capacity |
| 504 | Nginx timed out communicating with upstream | Connect/read/write timeouts |
| 499 | Client closed request before Nginx finished | Client deadline, abort, network |
| 404 | Route/resource absent at handling layer | URI mapping, location, backend route |

The final status depends on which stage the request reached, whether Nginx could retry, and whether response headers had already been sent to the client.

### 2.1. 502 Does Not Necessarily Mean the Backend Returned HTTP 502

Nginx can generate 502 itself when it fails to establish an upstream connection or the upstream closes before sending a valid response. In another case, the backend itself may return HTTP 502 and Nginx forwards that status.

Read the access log alongside the error log to distinguish the two cases.

### 2.2. 504 Does Not Necessarily Mean the Request Exceeded a Total Deadline

Nginx has phase-based timeouts. For example, `proxy_read_timeout` typically measures the interval between two consecutive reads from the upstream. If the backend emits a piece of data steadily within the timeout window, total response time can exceed that value.

### 2.3. 499 Can Coincide with Upstream Timeouts

A client can time out before Nginx's `proxy_read_timeout` expires. When the client closes the socket, Nginx may abort or finish processing the request and log 499. Therefore, compare client timing, `request_time`, error logs, and backend logs.

## 3. Timeouts When Proxying to Upstreams

### 3.1. proxy_connect_timeout

The **proxy_connect_timeout** directive limits the time to establish a connection to the upstream:

```nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_pass http://api_backend;
}
```

If the backend does not accept or the network fails to complete the connection within this window, Nginx logs a connection failure. Connection refused usually happens almost immediately; timeouts typically require a dropped/blackholed network path or an unresponsive handshake.

### 3.2. proxy_send_timeout

The **proxy_send_timeout** directive sets the maximum interval between two consecutive write operations while Nginx transmits a request to the upstream:

```nginx
proxy_send_timeout 15s;
```

This helps when Nginx sends large request bodies or a backend reads requests very slowly. It is not the total time limit for sending the whole request; pauses between writes are what get checked.

### 3.3. proxy_read_timeout

The **proxy_read_timeout** directive sets the maximum interval between two consecutive read operations from the upstream:

```nginx
proxy_read_timeout 30s;
```

If the backend sends no further response bytes within this period, Nginx terminates the upstream request. This is not a total deadline for the entire response.

For example, if the timeout is 10 seconds and the backend sends one chunk every 8 seconds, the response can run longer than 10 seconds total without hitting the read timeout. If the backend stays silent for 11 seconds between two chunks, Nginx can time out.

### 3.4. proxy_timeout Is Not a Replacement Directive

There is no single general `proxy_timeout` directive covering all HTTP proxy timeouts. Choose the right `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` per phase.

### 3.5. Client-Side Timeouts

Clients also have their own deadlines. If a client times out after 5 seconds while Nginx `proxy_read_timeout` is 30 seconds, the client can close the connection first. Nginx can log 499 and cancel the upstream operation.

Deadlines should follow a sensible hierarchy across client, load balancer, Nginx, and backend. For instance, client deadlines should generally exceed the time the backend is allowed to process plus network overhead; Nginx needs enough room to return a controlled error before the client abandons the request.

### 3.6. Timeouts and Streaming

For streaming, long polling, WebSocket, or gRPC, long quiet intervals can be normal behavior. Increase timeouts where needed, yet also implement application-level heartbeats/keepalives and connection lifetime limits. Never set infinite timeouts just to silence timeout logs.

## 4. proxy_next_upstream and Retry Conditions

### 4.1. Configuring Retries

The **proxy_next_upstream** directive specifies under what conditions Nginx may pass a request to the next upstream server:

```nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;

    proxy_pass http://api_backend;
}
```

Common conditions:

| Condition | Meaning |
|---|---|
| `error` | Error establishing connection or communicating with upstream |
| `timeout` | Timeout connecting/sending/reading per corresponding directive |
| `invalid_header` | Upstream returned invalid response headers |
| `http_500` | Upstream returned HTTP 500 |
| `http_502` | Upstream returned HTTP 502 |
| `http_503` | Upstream returned HTTP 503 |
| `http_504` | Upstream returned HTTP 504 |
| `http_403`/`http_404` | Can be configured for retry when application semantics fit |

By default Nginx only retries certain situations such as `error` and `timeout`. Explicitly declare the desired policy rather than adding every status just to force a response.

### 4.2. Retry Only While the Response Can Still Be Replaced

Nginx can switch to another upstream only when nothing has been sent to the client yet. Once Nginx begins sending response headers/body to the client, switching to another backend would produce an inconsistent response. The request will instead end in an error/truncated response rather than retrying.

This is why `slow-body` and `drop-after-header` tests behave differently from `delay-before-header`.

### 4.3. Limiting Retry Attempts

**proxy_next_upstream_tries** caps the number of attempts to pass a request across upstreams. This cap prevents a single request from hopping across too many backends and spiking latency uncontrollably.

**proxy_next_upstream_timeout** caps the total time window Nginx is allowed to keep passing the request to subsequent upstreams. Configure both attempt count and total retry duration.

### 4.4. Retry Is Not Active Health Checking

A request can fail and be retried. That does not mean Nginx runs periodic probes to verify backends are healthy. NGINX Open Source primarily provides passive failure handling; NGINX Plus provides active health checks in supporting configurations.

### 4.5. Non-Idempotent Requests

Methods like POST/PATCH typically produce side effects. If Nginx sends a request to backend A, backend A commits the data, and the connection resets before the response reaches Nginx, retrying to backend B can execute the side effect a second time.

By default, Nginx does not pass non-idempotent requests to another upstream once the request has already been sent upstream, unless the **non_idempotent** parameter is configured. Never enable this parameter carelessly.

For safe business retries:

- Prefer retrying GET/HEAD or operations with idempotent semantics.
- Use idempotency keys in the application for create/update operations.
- Store operation results by idempotency key so duplicate requests do not cause new side effects.
- Determine whether the backend could have committed before the response was lost.
- Never use proxy retries as a substitute for transaction design.

### 4.6. Retries Can Amplify Load During Overload

When one backend slows down, retries send additional traffic to other backends. If every request retries repeatedly, the system can amplify traffic (a retry storm). Cap attempt counts, set timeouts, use client backoff, and enforce circuit breakers/rate limiting at appropriate layers.

## 5. Passive Health Checks and Upstream Failover

### 5.1. NGINX Open Source

NGINX Open Source provides passive failure handling via upstream server parameters such as **max_fails** and **fail_timeout**:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

Nginx observes failures from live requests. After the configured number of failures within `fail_timeout`, the server may be considered unavailable for a period of time.

If an upstream group has only a single server, `max_fails` and `fail_timeout` may not mark the server unavailable the same way as with multiple servers. Verify behavior for your specific group and version.

### 5.2. Backup Servers

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=1 fail_timeout=10s;
    server 10.20.0.12:8080 backup;
}
```

Backup servers are chosen only when primary servers cannot handle requests based on upstream state. `backup` is not an active health checker; live requests remain the failure signal in OSS.

### 5.3. NGINX Plus Active Health Checks

NGINX Plus supports active health checks when configured appropriately. Probes can periodically check backends without waiting for user requests to fail. Syntax, context, and capabilities depend on release/edition; consult the corresponding NGINX Plus documentation.

Do not copy Plus directives into NGINX Open Source if the binary does not support them.

### 5.4. What Should a Health Endpoint Check?

A readiness endpoint may verify:

- The process has started.
- The application can accept requests.
- Essential dependencies are ready.
- The instance is not draining.
- The current version/config can serve.

Health endpoints should not perform heavy work or depend on every non-essential subsystem if that would mark the entire fleet down whenever a secondary dependency hiccups.

## 6. Observing Failures with Access Logs and Error Logs

### 6.1. Logging Upstream Variables

A diagnostic access log:

```nginx
log_format upstream_diag
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'client="$remote_addr" '
    'method="$request_method" '
    'uri="$uri" '
    'status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';

access_log /var/log/nginx/upstream-diag.log upstream_diag;
```

In production, use JSON format with `escape=json` when structured ingestion is needed; this lesson uses a human-readable format for the lab.

### 6.2. Upstream Variables

| Variable | Meaning |
|---|---|
| `$upstream_addr` | Server addresses tried |
| `$upstream_status` | Status received from each attempt |
| `$upstream_connect_time` | Time to connect to upstream |
| `$upstream_header_time` | Time to receive response headers |
| `$upstream_response_time` | Time to receive response |
| `$request_time` | Total request duration in Nginx |

On retries, upstream variables may hold multiple values corresponding to multiple attempts. Keep the raw strings in logs; do not assume every request has only a single upstream address/status.

### 6.3. Error Logs

You can temporarily raise the log level in a lab:

```nginx
error_log /var/log/nginx/error.log info;
```

Error logs reveal `connection refused`, `upstream timed out`, `prematurely closed connection`, `invalid header`, or `no live upstreams`.

Do not enable broad debug logging in production without controlling disk volume and sensitive data exposure. After investigating, restore the operational log level.

### 6.4. Cross-Checking Three Sources

When a request fails, cross-check:

1. Client: status, total time, connect time, start-transfer time, and curl errors.
2. Nginx: access log, error log, upstream address/status/timing.
3. Backend: did the request reach the process, when did processing start, were side effects committed, and why did the socket close?

A single log source is rarely enough to distinguish client aborts from upstream failures.

## 7. Client-Side Testing Tools

### 7.1. Basic curl

```bash
curl -i http://127.0.0.1:18083/single/ok
```

Option **-i** prints response headers along with the body. **-v** displays connection and HTTP exchange details:

```bash
curl -v http://127.0.0.1:18083/single/ok
```

### 7.2. Measuring Timing

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} connect=%{time_connect} starttransfer=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:18083/single/ok
```

- `time_connect`: time to finish connecting to Nginx.
- `time_starttransfer`: time to first response byte.
- `time_total`: total time for curl to receive the response.

These measurements run from client to Nginx, not backend processing time alone.

### 7.3. Client-Side Time Limits

```bash
curl --max-time 2 -i \
  http://127.0.0.1:18083/single/delay-header?seconds=8
```

curl cancels the operation when `max-time` is exceeded. Nginx can log 499 if the client closes before Nginx finishes. Use this timeout to test client aborts, not to conclude the upstream returned 504.

### 7.4. Sending Multiple Requests

You can use a shell loop to generate multiple requests:

```bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null -w '%{http_code}\n' \
    http://127.0.0.1:18083/retry/drop-before
done
```

Do not generate heavy load on production without a test window and clear bounds. The lab binds only to loopback.

## 8. Designing the Test Matrix

Before writing tests, define scenarios, conditions, and expected results.

| Scenario | How to trigger | Expected result without retry |
|---|---|---|
| Healthy backend | `GET /ok` | 200 |
| Connection refused | Stop listener or use unbound port | Typically 502 |
| Close before response headers | Backend accepts then closes | Typically 502 |
| HTTP 503 | Backend returns valid status 503 | 503 |
| Slow response headers | Backend sleeps before `send_response` | 504 if exceeding `proxy_read_timeout` |
| Slow body between chunks | Gap between chunks exceeds read timeout | Response may be truncated if partially sent |
| Close after response headers | Backend sends headers/partial body then closes | Client may see partial response/reset |
| Client abort | `curl --max-time` shorter than backend duration | Nginx typically logs 499 |
| Primary fails, backup healthy | Matching retry condition | Response from backup, typically 2xx |

### 8.1. Test Each Failure Type Individually

Do not combine multiple faults in an initial test. Test one scenario at a time to identify which status and logs correspond to each cause.

### 8.2. Test Both Retry Off and Retry On

Every fault should have two checks:

- Retry off: confirms the raw error and Nginx response.
- Retry on: confirms whether Nginx attempts the next server.

If you test only retry on, a backup backend can mask primary failures and leave operators unaware the first backend is broken.

### 8.3. Test After Response Has Started

Compare `delay-header` against `slow-body`/`drop-after-header`. Pre-header delays can retry when conditions allow. Once headers/body have been sent to the client, retrying cannot safely replace the response.

## 9. Nginx Configuration for Fault Testing

Lab example using a primary backend and a backup. Addresses bind only to loopback in the lab.

```nginx
worker_processes 1;
pid /tmp/nginx-upstream-fault-lab/nginx.pid;
error_log /tmp/nginx-upstream-fault-lab/logs/error.log info;

events {
    worker_connections 512;
}

http {
    log_format upstream_diag
        'time="$time_iso8601" '
        'request="$request" '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /tmp/nginx-upstream-fault-lab/logs/access.log upstream_diag;

    upstream primary_only {
        server 127.0.0.1:19090;
    }

    upstream fault_pool {
        server 127.0.0.1:19090 max_fails=1 fail_timeout=10s;
        server 127.0.0.1:19091 backup;
    }

    server {
        listen 127.0.0.1:18083;
        server_name upstream-fault-lab.local;

        location /single/ {
            proxy_connect_timeout 1s;
            proxy_send_timeout 3s;
            proxy_read_timeout 2s;
            proxy_next_upstream off;
            proxy_pass http://primary_only/;
        }

        location /retry/ {
            proxy_connect_timeout 1s;
            proxy_send_timeout 3s;
            proxy_read_timeout 2s;

            proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://fault_pool/;
        }
    }
}
```

In `/single/`, retries are disabled to observe primary errors. In `/retry/`, Nginx is allowed to try the backup on errors/timeouts or listed HTTP statuses, provided the response has not started sending to the client and retry limits permit.

## 10. Lab: Python Fault Server and Nginx Primary/Backup

This lab creates two Python backends:

- **Primary** on port 19090: has normal endpoints and fault-simulating endpoints.
- **Backup** on port 19091: returns healthy responses to test failover.

Nginx listens on port 18083. Files reside in `/tmp/nginx-upstream-fault-lab`. Never reuse ports, PIDs, configs, or log paths of production Nginx.

**Requirements:** Linux lab with Nginx including HTTP proxy module, Python 3, and curl. Servers bind only to `127.0.0.1`.

### 10.1. Creating the Directory

```bash
mkdir -p /tmp/nginx-upstream-fault-lab/logs
```

### 10.2. Creating the Python Fault Server

Save `/tmp/nginx-upstream-fault-lab/fault_server.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json
import socket
import sys
import time

ROLE = sys.argv[1]
PORT = int(sys.argv[2])

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        # Log only path, without query string or credentials.
        path = urlsplit(self.path).path
        print("role=%s method=%s path=%s" %
              (ROLE, self.command, path), flush=True)

    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    def close_socket(self):
        self.close_connection = True
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.connection.close()
        except OSError:
            pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # Backup always returns a healthy response to verify failover.
        if ROLE == "backup":
            self.send_json(200, {
                "role": ROLE,
                "result": "served_by_backup",
                "path": path
            })
            return

        if path == "/ok":
            self.send_json(200, {
                "role": ROLE,
                "result": "ok"
            })
            return

        if path == "/drop-before":
            # Accept TCP then close before sending HTTP response.
            self.close_socket()
            return

        if path == "/delay-header":
            try:
                delay = float(query.get("seconds", ["5"])[0])
            except ValueError:
                delay = 5.0
            time.sleep(max(0.0, min(delay, 20.0)))
            self.send_json(200, {
                "role": ROLE,
                "result": "delayed_header",
                "delay": delay
            })
            return

        if path == "/slow-body":
            try:
                gap = float(query.get("gap", ["5"])[0])
            except ValueError:
                gap = 5.0

            first = b"first-"
            second = b"second"
            body_length = len(first) + len(second)

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(body_length))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(first)
            self.wfile.flush()

            time.sleep(max(0.0, min(gap, 20.0)))

            try:
                self.wfile.write(second)
                self.wfile.flush()
            except OSError:
                pass

            self.close_connection = True
            return

        if path == "/drop-after-header":
            # Send headers and partial body then close socket.
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "20")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"partial")
            self.wfile.flush()
            self.close_socket()
            return

        if path == "/status":
            try:
                status = int(query.get("code", ["503"])[0])
            except ValueError:
                status = 503

            if status < 400 or status > 599:
                status = 503

            self.send_json(status, {
                "role": ROLE,
                "result": "configured_status",
                "status": status
            })
            return

        self.send_json(404, {
            "role": ROLE,
            "error": "not_found"
        })

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
server.daemon_threads = True
print("role=%s listening=127.0.0.1:%s" % (ROLE, PORT), flush=True)
server.serve_forever()
```

The primary server simulates pre-header drops, delayed headers, inter-chunk gaps, and closing after sending a partial response. The backup server returns 200 to demonstrate failover. This is a local fault fixture, not a production server.

### 10.3. Running Primary

Open terminal A:

```bash
python3 /tmp/nginx-upstream-fault-lab/fault_server.py primary 19090
```

### 10.4. Running Backup

Open terminal B:

```bash
python3 /tmp/nginx-upstream-fault-lab/fault_server.py backup 19091
```

Keep both terminals open. Confirm both servers are bound to loopback.

### 10.5. Creating Nginx Config

Save the contents from Section 9 to `/tmp/nginx-upstream-fault-lab/nginx.conf`. Ensure PID, error log, and access log paths all stay inside the lab directory.

### 10.6. Checking and Starting Nginx

```bash
nginx -t \
  -c /tmp/nginx-upstream-fault-lab/nginx.conf \
  -p /tmp/nginx-upstream-fault-lab/
```

If valid:

```bash
nginx \
  -c /tmp/nginx-upstream-fault-lab/nginx.conf \
  -p /tmp/nginx-upstream-fault-lab/
```

If `unknown directive` occurs, check binary/modules and version. Do not use these commands to alter any running host Nginx service.

### 10.7. Testing Healthy Backend

```bash
curl -i http://127.0.0.1:18083/single/ok
```

Expect HTTP 200 and JSON with `role` `primary`.

### 10.8. Testing Connection Close Before Response

```bash
curl -i http://127.0.0.1:18083/single/drop-before
```

Because `/single/` disables retry, Nginx typically returns 502. Inspect the error log to see the upstream closing the connection before response headers.

### 10.9. Testing Failover When Primary Closes Socket

```bash
curl -i http://127.0.0.1:18083/retry/drop-before
```

Nginx can retry the backup under the `error` condition. Expect a 200 response with `role` `backup`. Access logs may show multiple upstream attempts in upstream variables.

### 10.10. Testing HTTP 503

```bash
curl -i 'http://127.0.0.1:18083/single/status?code=503'
```

Retry is off, so the client receives HTTP 503 from primary.

Try the retry route:

```bash
curl -i 'http://127.0.0.1:18083/retry/status?code=503'
```

Since `http_503` is listed in `proxy_next_upstream`, Nginx can switch to backup if nothing has been sent to the client yet and retry tries/timeout remain. Expect 200 from backup.

### 10.11. Testing Slow Response Headers

```bash
curl -i 'http://127.0.0.1:18083/single/delay-header?seconds=5'
```

Location `/single/` has `proxy_read_timeout 2s`. Primary waits 5 seconds before sending headers; Nginx typically returns 504.

Try failover:

```bash
curl -i 'http://127.0.0.1:18083/retry/delay-header?seconds=5'
```

Nginx can time out primary and retry backup within the configured `proxy_next_upstream_timeout`. Expect 200 from backup if retry time remains.

### 10.12. Testing Mid-Body Disconnect

```bash
curl -i http://127.0.0.1:18083/single/drop-after-header
```

Primary sends HTTP 200 headers and partial body, then closes the socket. Nginx cannot replace the response via backup after starting to send the response to the client. The client may see a truncated body or connection error; Nginx logs record early upstream closure.

Test gap between chunks:

```bash
curl -i 'http://127.0.0.1:18083/single/slow-body?gap=5'
```

With `proxy_read_timeout 2s`, a 5-second pause between chunks exceeds the timeout. Because headers and the first chunk may already have been sent to the client, the result is typically a truncated response/connection close rather than a clean 504 response. This is an essential test distinguishing pre-header timeouts from mid-body timeouts.

### 10.13. Testing Client Abort

```bash
curl --max-time 1 -i \
  'http://127.0.0.1:18083/single/delay-header?seconds=8'
```

curl cancels the request after one second while primary sleeps eight seconds. Nginx typically logs 499 upon detecting the client closed before completion. Compare timestamps in the access log and primary log.

### 10.14. Testing Connection Refused

Stop the primary terminal with Ctrl+C. Then call:

```bash
curl -i http://127.0.0.1:18083/single/ok
```

Nginx cannot connect to primary and typically returns 502. Over the retry pool:

```bash
curl -i http://127.0.0.1:18083/retry/ok
```

Nginx can pick backup if primary is marked failed/unavailable or retry conditions apply. Observe error logs and upstream variables.

Restart primary after the test to continue other exercises.

### 10.15. Reading Access and Error Logs

```bash
tail -n 50 /tmp/nginx-upstream-fault-lab/logs/access.log
tail -n 50 /tmp/nginx-upstream-fault-lab/logs/error.log
```

Cross-check final status, upstream address/status, and connect/header/response times. When retries occur, upstream fields may hold multiple attempts. Primary/backup logs show which backend actually received the request.

### 10.16. Stopping the Lab

Stop lab Nginx cleanly:

```bash
nginx -s quit \
  -c /tmp/nginx-upstream-fault-lab/nginx.conf \
  -p /tmp/nginx-upstream-fault-lab/
```

Once Nginx exits, stop Python primary and backup with Ctrl+C in their respective terminals. Confirm lab processes have stopped before removing directories. Do not use `nginx -s stop` to test graceful behavior.

## 11. Testing Side-Effect Requests and Safe Retries

### 11.1. Why Is GET Easier to Retry Than POST?

GET/HEAD are generally designed to be idempotent or safe per HTTP semantics. If a response is lost, the client/proxy can retry without causing extra business mutations.

POST typically creates resources or triggers actions. If the backend commits and the response is lost, retrying can create duplicate resources or charge twice.

### 11.2. Do Not Enable non_idempotent Carelessly

Example not to use by default:

```nginx
proxy_next_upstream error timeout non_idempotent;
```

The `non_idempotent` parameter allows retrying certain non-idempotent requests already sent upstream. Consider it only when the application implements idempotency protection and retry semantics have been proven.

### 11.3. Application-Level Idempotency Keys

Clients can send a unique `Idempotency-Key` for an operation. The backend stores the key alongside the operation result inside a transaction. On duplicate requests with the same key, the backend returns the stored result instead of executing the side effect again.

Nginx merely forwards the header; it does not implement idempotency logic itself.

### 11.4. Testing Response Loss After Commit

A valuable test has the backend commit a transaction, then intentionally close the connection before sending a response. Verify:

- How many times business data was written.
- Whether the client retried.
- Whether the proxy retried.
- Whether the idempotency key prevented duplicates.
- Whether logs correlate attempts via request ID.

Do not inspect only status 502/504; verify the actual state in the business system.

## 12. Advanced Testing and Fault Injection

### 12.1. Testing by Layer

| Test layer | Example | Goal |
|---|---|---|
| Config validation | `nginx -t` | Catch syntax and file reference errors |
| Component test | Python fault handler | Produce controlled responses/statuses |
| Proxy integration | curl through Nginx | Verify status, retries, and timeouts |
| End-to-end | Client → LB → Nginx → app | Check the full timeout chain |
| Resilience test | Stop a backend | Verify failover and capacity |
| Load/fault test | Delays + concurrent requests | Detect retry storms and queue saturation |

### 12.2. Network Fault Injection

In an isolated test environment, tools like Toxiproxy or Linux traffic control can simulate latency, packet loss, bandwidth caps, and connection resets. Never apply network impairments on production hosts or shared interfaces without an isolated test window.

### 12.3. Concurrency Testing

A fault behaves differently under concurrent requests:

- Slow primary causes many requests to retry simultaneously.
- Backup becomes overloaded by concentrated traffic.
- Connection pools fill up.
- Queue depth rises.
- Clients retry in waves.

Monitor p95/p99 latency, 5xx, active connections, backend CPU/memory, and queue depth. Never rely solely on a single curl check.

### 12.4. Bounded Chaos Testing

Chaos testing needs an explicit blast radius, duration, stop conditions, and owner. Start in local/staging, limit instance counts, and maintain rollback procedures. Never intentionally kill production backends to test an unverified hypothesis.

## 13. Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Immediate 502 | Connection refused or reset | Error log, port/listener, backend process |
| 502 after backend accepted | Backend closed before response or invalid headers | Backend log, `upstream prematurely closed` |
| 504 after fixed interval | `proxy_connect`/`read` timeout | Compare timeout setting with actual timing |
| 503 from backend | Application reporting unavailable/maintenance | Upstream status/body, readiness |
| 499 in access log | Client closed request | Client timeout, abort, browser/network |
| Retry did not happen | Condition unmatched or response already sent | `proxy_next_upstream`, timing, error log |
| POST executed twice | `non_idempotent` retry or client retry | Idempotency key, backend transactions |
| Backup takes all requests | Primary marked unavailable or unhealthy | `max_fails`/`fail_timeout`, primary logs |
| Primary still gets requests after errors | Passive failure window or uncounted failure type | Upstream group, fail conditions, request logs |
| Slow header returns 504 | Backend didn't send headers within read timeout | `upstream_header_time`, app logs |
| Slow body returns 200 yet truncated | Timeout/close after headers already sent | curl output, `Content-Length`, error log |
| Curl times out and Nginx logs 499 | Client deadline shorter than proxy deadline | `curl --max-time`, `request_time` |
| Retries inflate latency | Too many attempts or overly long per-attempt timeout | `proxy_next_upstream_tries`/`timeout` |
| Retry storm | All requests retrying onto backup together | Error rate, retry count, backend saturation |
| Nginx logs `no live upstreams` | No healthy servers left in group | Health/failure state, upstream config |
| Test fails to reproduce fault | Fault server in wrong network namespace/path | Bind address, container network, routing |
| Nginx rejects directive | Unsupported version/module | `nginx -V`, package/modules |
| Upstream fields hold multiple values | Request tried multiple peers | Keep raw string and cross-check error log |

### 13.1. Read Error Logs Before Raising Timeouts

If you see `upstream timed out`, check whether it occurred during connect, send, or read. Raising every timeout blindly only makes requests hang longer and ties up connections longer.

### 13.2. Separating Backend Errors from Network Errors

Connection refused usually points to no listener or an active reject. Timeouts typically suggest dropped packets, backends failing to accept/respond in time, or slow network paths. Resets can stem from backend crashes, process socket closes, firewalls, or intermediaries. Combine packet/network telemetry with application logs when needed.

### 13.3. Verifying Retries with Upstream Variables

If final status is 200 yet `upstream_status` lists multiple attempts, the request failed on primary and succeeded on backup. That is crucial signal; looking only at final status hides primary outages.

### 13.4. Do Not Raise Timeouts to Mask Hung Backends

Timeouts must reflect SLOs and legitimate processing durations. Hung backends must be investigated; raising timeouts will not cure deadlocks, queue saturation, or dependency failures.

## 14. Applied Exercises with Answers

### Exercise 1. Connection Refused

Nginx cannot connect to the upstream port because nothing is listening. What status is typically returned?

**Answer:** 502 Bad Gateway. Check process, port, network namespace, and error log.

### Exercise 2. Slow Response Headers

The backend connects successfully yet sends no headers within `proxy_read_timeout`. Typical status?

**Answer:** 504 Gateway Timeout if no response was sent to the client yet.

### Exercise 3. Client Abort

Curl uses `--max-time` and closes the connection before Nginx finishes. Which status might Nginx log?

**Answer:** 499 in the access log. This is an internal log status, not an HTTP response sent to the client.

### Exercise 4. 502 vs. HTTP 502

Do both situations always originate from the same source?

**Answer:** No. Nginx can generate 502 itself on upstream connection/response failures, or the upstream can return a valid HTTP 502.

### Exercise 5. proxy_read_timeout

Does this directive measure total response time or the interval between reads?

**Answer:** The interval between two consecutive read operations from the upstream.

### Exercise 6. proxy_send_timeout

What does this directive limit?

**Answer:** The interval between two consecutive write operations when Nginx sends a request to the upstream.

### Exercise 7. Retry After Headers

The backend sent response headers and part of the body, then closed the socket. Can Nginx retry to a backup to replace the response?

**Answer:** Cannot retry once the response has started sending to the client; the client may see a truncated response or reset.

### Exercise 8. proxy_next_upstream

Does this directive run periodic health probes on its own?

**Answer:** No. It decides when the current request may fail over to another upstream.

### Exercise 9. POST Retries

Why can retrying POST create duplicate side effects?

**Answer:** The backend may have committed before the response was lost. Retrying requires idempotency protection at the application layer.

### Exercise 10. non_idempotent

Should `non_idempotent` be added to every API location?

**Answer:** No. Use it only when business logic provides idempotency protection and retry semantics have been tested.

### Exercise 11. max_fails

Which type of health check do `max_fails`/`fail_timeout` represent in NGINX OSS?

**Answer:** Passive failure handling based on real traffic, not periodic active probes.

### Exercise 12. Backup Server

What does the `backup` parameter mean?

**Answer:** The server is used only when primary servers are unavailable based on upstream state.

### Exercise 13. Retry Storms

Why can excessive retries make an outage worse?

**Answer:** They amplify traffic toward surviving backends, raising queues/latency and potentially overloading backup servers.

### Exercise 14. Slow Body

A backend emits chunks every 8 seconds and `proxy_read_timeout` is 10 seconds. Can the total response last longer than 10 seconds?

**Answer:** Yes, because the timeout measures gaps between consecutive reads, not total response duration.

### Exercise 15. upstream_status

Why can `upstream_status` contain multiple statuses?

**Answer:** Nginx tried multiple upstream peers via retries or multiple upstream groups; each attempt can contribute a value.

### Exercise 16. 503

The backend returns a valid HTTP 503. Should this be treated as a connection failure?

**Answer:** No. It is an HTTP response from the backend; you can configure `http_503` retries if semantics and retryability match.

### Exercise 17. Error Logs

The access log shows only 502. Where do you look for the cause?

**Answer:** Error logs, upstream address/status/timing, and backend logs to separate refused, reset, invalid header, or timeout.

### Exercise 18. Fault Tests

Is a failover test verifying a 200 response from backup sufficient?

**Answer:** No. You must confirm primary actually failed, Nginx retried, upstream variables/logs show the attempts, and the backend suffered no duplicate side effects.

## 15. Upstream Failure Testing Checklist

### Environment and Test Data

- [ ] Fault server binds only to loopback or an isolated lab network.
- [ ] Healthy baseline endpoint exists.
- [ ] Endpoint closing connection before response exists.
- [ ] Endpoint delaying headers exists.
- [ ] Endpoint sending slow chunked body exists.
- [ ] Endpoint dropping after sending headers/partial body exists.
- [ ] Endpoint returning HTTP 5xx exists.
- [ ] Backup backend exists for retry/failover tests.
- [ ] PID/config/log paths isolated from production Nginx.

### Timeouts and Retries

- [ ] `proxy_connect_timeout` tested independently.
- [ ] `proxy_send_timeout` understood as inter-write gap.
- [ ] `proxy_read_timeout` understood as inter-read gap.
- [ ] Client deadlines compared against proxy/backend deadlines.
- [ ] `proxy_next_upstream` conditions explicitly declared.
- [ ] `proxy_next_upstream_tries` and `proxy_next_upstream_timeout` bounded.
- [ ] Tested both retry off and retry on.
- [ ] Verified no retry occurs after response begins sending to client.
- [ ] Non-idempotent requests have explicit policy.
- [ ] Retry storms and backup saturation evaluated.

### Observation and Results

- [ ] Access logs capture status and `request_time`.
- [ ] Logs capture `upstream_addr`/status/connect/header/response times.
- [ ] Error logs detailed enough during test window.
- [ ] Backend logs show which server received requests.
- [ ] Distinguished 502, 503, 504, and 499.
- [ ] Verified actual retries via upstream variables.
- [ ] Tested client aborts and response truncation.
- [ ] Verified side effects/idempotency for write requests.
- [ ] Confirmed status, latency, and backend health post-recovery.

### Operational Safety

- [ ] No fault injection run in production without approval/test window.
- [ ] Blast radius, duration, and stop conditions defined.
- [ ] Broad debug logging not left on outside needed window.
- [ ] No tokens/passwords/sensitive request bodies logged.
- [ ] Fault servers and lab Nginx stopped after testing.
- [ ] No test ports or processes left running outside the lab.

## 16. Summary

Upstream testing must distinguish connection failures, invalid responses, HTTP 5xx, timeouts, and client aborts. **502** generally relates to upstream connection/response failures; **504** occurs when an upstream exceeds a timeout; **499** is logged by Nginx when the client closes the request before completion. A valid HTTP 503 from a backend is a distinct response from failing to connect to that backend.

Nginx timeouts govern individual phases: `proxy_connect_timeout` for connecting, `proxy_send_timeout` for gaps between request writes, and `proxy_read_timeout` for gaps between response reads. `proxy_read_timeout` is not a total deadline. For streaming, test silent gaps between chunks and reconnect policies.

`proxy_next_upstream` can retry certain errors/statuses before sending begins to the client. Retries must limit attempt counts/duration and match request semantics. Crucially, never retry side-effecting operations carelessly; use idempotency keys and transaction logic in the application. Retry storms can overload surviving backends.

Good testing verifies client responses, Nginx access/error logs, upstream variables, and backend logs together. The fault server lab reproduces pre-header drops, slow headers, slow bodies, connection closes, HTTP 503, and primary/backup failover. After recovery, confirm error rates/latency return to baseline and shut down all lab processes.

## References

- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — Logging](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — Debugging log](https://nginx.org/en/docs/debugging_log.html)
- [NGINX — NGINX Plus health checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [curl — man page](https://curl.se/docs/manpage.html)
- [Python — http.server](https://docs.python.org/3/library/http.server.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
