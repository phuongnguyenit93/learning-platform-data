# Reusing Connections and Reducing TCP/TLS Setup Overhead

## 1. Why Reuse Connections?

Every new connection incurs overhead. For TCP, client and server must perform a handshake before exchanging data. Over HTTPS, both sides must also negotiate TLS, verify certificates, and derive session keys. For small requests, connection setup time can exceed content processing time.

A reverse proxy like Nginx typically has two connection hops:

1. **Client → Nginx:** browser or application opens a connection to Nginx's HTTP/HTTPS listener.
2. **Nginx → upstream:** Nginx opens a connection to the backend to forward the request.

If every request creates new TCP connections on both hops, the system repeats handshakes, consuming CPU, source ports, and socket resources. As traffic grows, connection churn increases latency and puts unnecessary load on backends.

Nginx supports several distinct mechanisms:

- HTTP keepalive keeps an open TCP connection so multiple HTTP requests share it.
- Upstream keepalive maintains a pool of idle connections from Nginx workers to backends.
- TLS session resumption reduces TLS overhead when a new TLS connection still must be created.
- HTTP/2 multiplexing allows multiple HTTP streams to share a single TCP connection.
- TCP keepalive probes check whether a peer is still responsive on an idle connection; this differs from HTTP keepalive.

In the **NETWORK_PROXY_NGINX** module, these mechanisms reduce connection setup time, lower latency, and reduce backend load. Effectiveness depends on connection retention durations, requests per connection, worker limits, and upstream capacity.

**Learning Objectives:** after this lesson, learners can distinguish client keepalive, upstream keepalive, TLS session resumption, and TCP keepalive; configure the corresponding directives; measure reuse via logs and OS tools; and balance connection reuse against socket resources.

## 2. Connection Types and Reuse Mechanisms

| Mechanism | Which Connection Is Retained or Reused? | Overhead Reduced |
| --- | --- | --- |
| Client-side HTTP keepalive | TCP connection between client and Nginx | TCP handshake for subsequent requests |
| Upstream keepalive | TCP connection between Nginx and backend | TCP handshake and upstream connection setup |
| TLS session resumption | TLS session between two TLS endpoints | Part of TLS handshake/key-exchange cost |
| HTTP/2 multiplexing | Multiple HTTP streams over one TCP connection | Number of TCP connections needed for concurrent requests |
| TCP `SO_KEEPALIVE` | Probes peer on an idle TCP connection | Detects some dead peers; does not automatically reuse connections |

### 2.1. Two-Hop Reverse Proxy Diagram

~~~mermaid
flowchart LR
    C["Client / Browser"] <-->|"HTTP keepalive or HTTP/2"| N["Nginx"]
    N <-->|"Upstream keepalive pool"| U["Backend"]
    C -.->|"TLS session resumption"| N
    N -.->|"TLS session resumption if upstream uses HTTPS"| U
~~~

HTTP keepalive and TLS session resumption solve different problems. If a TCP connection stays open, the next request avoids a new TCP handshake. If the connection closed, TLS session resumption helps a fresh TLS connection establish faster.

### 2.2. Cost of a New Connection

For a new TCP connection, a handshake usually takes one SYN/SYN-ACK/ACK exchange. Over HTTPS, a TLS handshake follows. TLS 1.3 can often finish a full handshake in one round trip after TCP setup; TLS 1.2 typically requires more round trips. Actual time depends on RTT, ciphers, authentication, CPU, and client/server negotiation.

When reusing connections, the system avoids most of this setup cost. However, long-lived open connections still consume sockets, file descriptors, memory, and worker connection slots.

## 3. Client-Side HTTP Keepalive

### 3.1. Configuring Connection Retention

Nginx can keep client-side HTTP connections open after completing a response:

~~~nginx
http {
    keepalive_timeout 65s;
    keepalive_requests 1000;
    keepalive_time 1h;
}
~~~

| Directive | Meaning |
| --- | --- |
| `keepalive_timeout` | Maximum time Nginx keeps an idle connection waiting for the next request |
| `keepalive_requests` | Maximum requests processed on one connection before Nginx closes it after a response |
| `keepalive_time` | Maximum total duration a connection is used to serve requests; once exceeded, it closes after a subsequent request |

These directives apply to client-side connections in the HTTP context. They do not configure upstream connection pools.

Version note: `keepalive_requests` dates from Nginx 1.15.3; `keepalive_time` dates from 1.19.10. On older versions, omit unsupported directives and validate syntax with `nginx -t`.

### 3.2. Choosing Appropriate Timeouts

Too short a timeout forces clients to reopen TCP/TLS connections frequently. Too long a timeout leaves many idle sockets consuming worker connection slots and file descriptors.

For example:

- Websites making sequential requests for HTML, CSS, JavaScript, and images benefit from a sufficiently long keepalive timeout.
- APIs with intermittent traffic may need a moderate timeout to avoid holding idle sockets too long.
- Mobile networks that change frequently may drop idle connections before server timeouts expire.

Measure requests per connection and idle connection counts to choose values. Never raise timeouts purely to reduce handshakes while ignoring socket limits.

### 3.3. Limiting Requests per Connection

`keepalive_requests` caps requests per connection. A large value lets connections stay reused longer, yet very long-lived connections retain memory and can prolong state-related issues or leaks.

`keepalive_time` adds a connection age cap. This periodically recycles connections without closing them after every request.

When Nginx closes a connection after finishing a response, the client can open a new connection if more requests remain. That is normal behavior, not necessarily an error.

## 4. HTTP/2 and Multiplexing

HTTP/1.1 keepalive allows sequential reuse of a TCP connection. HTTP/2 extends this model with multiplexing: multiple streams can run concurrently over the same TCP connection.

~~~mermaid
flowchart TB
    A["One TCP connection"] --> B["HTTP/2 connection"]
    B --> S1["Stream 1: HTML"]
    B --> S2["Stream 3: CSS"]
    B --> S3["Stream 5: JavaScript"]
    B --> S4["Stream 7: Image"]
~~~

With HTTP/2, browsers do not need separate TCP connections per resource. This reduces handshakes and utilizes connections better.

### 4.1. Enabling HTTP/2

On modern Nginx versions supporting the `http2` directive in the `server` context:

~~~nginx
server {
    listen 443 ssl;
    http2 on;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
}
~~~

Check your Nginx version before using this syntax. Older versions used the `http2` parameter on the `listen` directive; declaration syntax changed across releases.

The `http2 on` directive was added in Nginx 1.25.1. On older versions, use that release's syntax and plan migration when upgrading.

### 4.2. Limiting Concurrent Streams

HTTP/2 allows many concurrent streams, yet the server still needs limits to protect resources:

~~~nginx
http {
    http2_max_concurrent_streams 128;
}
~~~

This limit controls concurrent streams per HTTP/2 connection, not TCP connection count or requests per second. Choose the value based on RAM, worker capacity, workload, and client behavior.

### 4.3. HTTP/2 Does Not Remove All TCP Limits

HTTP/2 multiplexing cuts TCP connection counts, yet all streams still share one TCP connection. TCP-level packet loss can stall multiple streams on that connection. Worker connections, socket buffers, TLS CPU, and stream limits still need monitoring.

HTTP/3 runs over QUIC/UDP instead of TCP; do not use TCP backlog to directly explain HTTP/3 connection behavior.

## 5. Upstream Keepalive to Backends

### 5.1. Why Maintain an Upstream Pool?

In a reverse proxy, if Nginx opens a fresh TCP connection to the backend per request, the backend endures heavy handshake and socket churn. Upstream keepalive retains idle connections so subsequent requests can reuse them.

### 5.2. Configuring HTTP Upstreams

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;

    keepalive 64;
    keepalive_requests 1000;
    keepalive_time 1h;
    keepalive_timeout 60s;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
~~~

Key components:

- `keepalive 64` retains up to 64 idle connections in each worker's cache for this upstream group.
- `keepalive_requests` caps requests served over a single upstream connection.
- `keepalive_time` caps the connection's active lifetime.
- `keepalive_timeout` sets how long an idle connection stays in the pool.
- `proxy_http_version 1.1` speaks HTTP/1.1 to the upstream.
- `proxy_set_header Connection ""` clears the default `Connection` header so the upstream can maintain a persistent connection.

Version note: upstream `keepalive_requests` and `keepalive_timeout` date from Nginx 1.15.3; `keepalive_time` dates from 1.19.10. Verify your running version before using the full example.

### 5.3. The `keepalive` Directive Does Not Cap Total Connections

`keepalive 64` is the maximum number of idle connections retained in **each worker's** pool, not the total active connections to the backend.

With 8 workers and one upstream group, the pool can hold up to roughly `8 × 64 = 512` idle connections if traffic and backends create enough connections to populate it. With multiple upstream groups, each group has its own per-worker pool.

Connections actively processing requests are outside the idle count retained by `keepalive`. Therefore, total connections to a backend can far exceed the `keepalive` number.

### 5.4. Configuring HTTP Version and the `Connection` Header

For upstream keepalive to work, the upstream must support persistent connections and Nginx must send an appropriate HTTP version. The example explicitly sets HTTP/1.1 and clears the hop-by-hop `Connection` header.

Do not forward the client's `Connection` header blindly. It is a hop-by-hop header and may carry `close`, breaking upstream connection reuse.

### 5.5. Keepalive and Load Balancing

Upstream keepalive works with standard load-balancing algorithms. Once connections are created and pooled, later requests may reuse an idle connection to a previous peer instead of opening a new TCP connection.

This lowers handshakes, yet also means connection distribution and request distribution are not identical. One peer may retain more idle connections than another. Monitor actual per-backend load rather than looking solely at peer selection at connection creation time.

## 6. Limiting Connections to Upstreams

The `max_conns` directive on upstream servers limits concurrent connections to a backend:

~~~nginx
upstream app_backend {
    zone app_backend 64k;

    server 10.0.0.11:8080 max_conns=200;
    server 10.0.0.12:8080 max_conns=200;

    keepalive 64;
}
~~~

`zone` shares upstream state across workers. Using `max_conns` without a shared zone applies the limit per worker; total connections across Nginx can exceed the declared value. A shared zone tracks state across all workers together.

`max_conns` caps active connections to a peer. When combined with `keepalive`, idle pooled connections must still be factored into backend capacity; total connections may exceed `max_conns` depending on Nginx connection handling and version. Read docs for your running version and measure live sockets before treating it as an absolute cap on all sockets.

Do not set `max_conns` below concurrency demand without understanding the consequences. Backends may be healthy while Nginx has to queue or fail over requests to another peer.

## 7. TLS Session Resumption for Client-Side HTTPS Connections

HTTP keepalive avoids opening new TCP connections. When a connection still must be opened, TLS session resumption reduces handshake overhead.

### 7.1. Shared Session Cache

~~~nginx
http {
    ssl_session_cache shared:TLS:20m;
    ssl_session_timeout 10m;
}
~~~

`shared:TLS:20m` creates a session cache shared across workers. Workers can look up sessions created by other workers, raising reuse when clients open new connections to the same Nginx instance.

This shared memory zone is shared only across workers of a single Nginx instance; it does not automatically synchronize session caches across multiple independent Nginx nodes. Across multi-node clusters, consider safely managed/rotated shared ticket keys or suitable routing.

`ssl_session_timeout` sets how long a session remains valid for resumption. Choose a value aligning with security policy, traffic, and reconnect patterns.

### 7.2. Session Tickets

TLS session tickets are another mechanism letting clients resume TLS sessions without requiring the server to store full per-session state conventionally. When using tickets across multiple workers or Nginx instances, implement a secure strategy for managing and rotating ticket keys.

Ticket keys are cryptographic secrets. Never commit keys into public repositories, logs, or training materials. When rotating keys, account for ticket lifetimes and client resumption across nodes.

### 7.3. Session Resumption Is Not HTTP Keepalive

| Scenario | New TCP Handshake? | Full TLS Handshake? |
| --- | --- | --- |
| Same HTTP keepalive connection | No | No |
| Connection closed, TLS session resumes | Yes | No, uses resumed handshake |
| Connection closed, session not resumed | Yes | Yes |

Session resumption still requires a new TCP connection. It cuts TLS cost without eliminating the TCP handshake.

### 7.4. TLS 1.3 and 0-RTT

TLS 1.3 supports PSK resumption and can enable early data (0-RTT) when both client and server allow it. Early data carries replay risks: requests may be replayed under certain network conditions.

Never enable 0-RTT for state-changing requests such as payments, order creation, fund transfers, or data updates unless the application implements anti-replay protection. Consider early data only for safe, replayable requests after evaluating the risks.

## 8. TLS from Nginx to HTTPS Upstreams

When backends speak HTTPS, Nginx acts as a TLS client on the upstream hop. Two ways reduce overhead:

- Keep TCP/TLS connections open with upstream keepalive.
- If a new connection must open, use TLS session reuse when supported by the upstream.

### 8.1. Configuring an HTTPS Upstream

~~~nginx
upstream secure_backend {
    server 10.0.0.21:8443;
    server 10.0.0.22:8443;

    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_pass https://secure_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_session_reuse on;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
        proxy_ssl_verify_depth 2;
    }
}
~~~

Each TLS directive has a distinct role:

| Directive | Role |
| --- | --- |
| `proxy_ssl_server_name on` | Sends SNI during the TLS handshake to upstream |
| `proxy_ssl_name` | Sets the name used for SNI and certificate hostname verification |
| `proxy_ssl_session_reuse on` | Enables reusing TLS sessions on new upstream TLS connections if supported |
| `proxy_ssl_verify on` | Enables upstream certificate verification |
| `proxy_ssl_trusted_certificate` | Specifies the trusted CA used to verify upstream certificates |
| `proxy_ssl_verify_depth` | Limits certificate chain verification depth |

In this example, the upstream group has multiple servers, so certificates must be valid for `backend.internal.example`. If each peer uses a different certificate name, design hostnames/SNI and upstream groups accordingly.

### 8.2. Keepalive and TLS Session Reuse Work Differently

If upstream keepalive reuses an open TCP connection, no new TLS handshake happens at all. When the connection closed and Nginx opens a new HTTPS connection, `proxy_ssl_session_reuse` helps resume the TLS session.

Consequently, upstream keepalive generally eliminates both TCP and TLS handshakes for subsequent requests on reused connections. TLS session reuse only reduces TLS cost on fresh connections.

### 8.3. Never Disable Certificate Verification to Optimize

Never set `proxy_ssl_verify off` to suppress connection errors or gain speed. Certificate verification confirms Nginx connects to the genuine backend. Fix CA trust, hostnames/SNI, certificate chains, and expiration instead.

If the upstream uses mTLS, configure a client certificate/key for Nginx. Protect private keys using strict file permissions and your environment's secret management.

## 9. TCP Keepalive Probes Differ from HTTP Keepalive

The names look similar, yet the two mechanisms differ:

| Mechanism | Effect |
| --- | --- |
| HTTP keepalive | Keeps a TCP connection open to receive more HTTP requests |
| TCP `SO_KEEPALIVE` | Sends TCP-layer probes to detect whether an idle peer has disappeared |

TCP keepalive does not let a connection serve more HTTP requests once HTTP closed it. Nor does it replace application timeouts or health checks.

### 9.1. Enabling TCP Keepalive on a Listener

Nginx can enable the `SO_KEEPALIVE` socket option for client connections:

~~~nginx
server {
    listen 443 ssl so_keepalive=on;
}
~~~

On supported operating systems, you can specify probe parameters using Nginx syntax:

~~~nginx
server {
    listen 443 ssl so_keepalive=30m::10;
}
~~~

Syntax follows `keepidle:keepintvl:keepcnt`; fields may be omitted per Nginx rules. Exact values and behavior depend on the OS.

### 9.2. Enabling TCP Keepalive on Upstream Sockets

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_socket_keepalive on;
}
~~~

`proxy_socket_keepalive` enables `SO_KEEPALIVE` on sockets connecting to upstreams. It helps the kernel detect dead peers on idle connections; it creates no pool and does not enable HTTP persistent connections.

The `proxy_socket_keepalive` directive dates from Nginx 1.15.6. On older versions, omit the directive and configure keepalive at the OS layer or upgrade as planned.

### 9.3. When Should It Be Used?

TCP keepalive probes help long-lived connections traversing firewalls/NAT or networks prone to silent peer drops. However, probes use kernel timers and can take minutes to detect a dead peer. If rapid failure detection is needed, use appropriate application timeouts, health checks, or reconnect logic.

Do not arbitrarily set probe intervals too short. Excessive probes generate background traffic and add load on systems with millions of sockets.

## 10. Measuring Connection Reuse

Do not judge effectiveness merely by enabling directives. Observe requests per connection, new connection rates, TCP/TLS setup times, and sockets actually accepted by backends.

### 10.1. Logging Requests per Client Connection

Nginx provides variables:

- `$connection`: connection serial number assigned by the worker.
- `$connection_requests`: number of requests handled through the current connection.
- `$ssl_session_reused`: indicates whether the client TLS session was resumed.
- `$ssl_protocol` and `$ssl_cipher`: negotiated TLS protocol and cipher.

Example:

~~~nginx
http {
    log_format connection_metrics
        '$time_iso8601 '
        'remote=$remote_addr '
        'remote_port=$remote_port '
        'request="$request" status=$status '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'ssl_reused=$ssl_session_reused '
        'ssl_protocol=$ssl_protocol '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        access_log /var/log/nginx/connection-metrics.log connection_metrics;
    }
}
~~~

When multiple requests share the same client address/port and connection identifier while `connection_requests` increments, the client is reusing the connection. Note `$connection` is a per-worker counter, not a globally unique ID across Nginx. For TLS, `$ssl_session_reused` reports session resumption for the current connection's handshake; `r` denotes a reused session, while `.` denotes no reuse.

### 10.2. Measuring Upstream Timings

You can log additional variables:

~~~nginx
log_format upstream_metrics
    '$request status=$status '
    'upstream_addr="$upstream_addr" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time"';
~~~

`$upstream_connect_time` measures connection establishment time to the upstream; over HTTPS, this may include the TLS handshake. When upstream connections are reused, connect time can be near zero or absent as a fresh setup.

This is an indirect indicator, not a dedicated upstream keepalive HIT flag. Cross-check against backend accepted connections, backend request counts, and socket states.

### 10.3. Using `curl` to Measure Connections and TLS

With HTTPS:

~~~bash
curl -sS -o /dev/null \
  -w 'connect=%{time_connect} tls=%{time_appconnect} total=%{time_total} new_connections=%{num_connects}\n' \
  https://app.example.test/ \
  https://app.example.test/ \
  https://app.example.test/
~~~

When `curl` reuses a connection within the same command run, subsequent transfers avoid creating new connections. `num_connects` and the `time_connect`/`time_appconnect` milestones help observe this behavior. Results also depend on curl build, HTTP version, redirects, and server responses.

Do not compare one cold request against one warm request and draw conclusions if workload, DNS, network path, or caching differs. Run multiple iterations under consistent test conditions.

### 10.4. Testing TLS Session Resumption

Use the OpenSSL client to observe session reuse if your OpenSSL build supports `-reconnect`:

~~~bash
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -reconnect
~~~

Read session details in the output and inspect Nginx's `$ssl_session_reused` log field. Results depend on TLS version, ticket/cache policy, OpenSSL, and client session caching.

### 10.5. Inspecting Sockets on the OS

~~~bash
ss -s
ss -tan state established
ss -tan state time-wait
ss -lntp
~~~

On the backend, filter sockets by service port to see how many connections Nginx holds open. Compare connection counts against request rates and worker counts. A backend accepting far fewer connections than request volume is likely benefiting from upstream keepalive.

Never rely on raw `ESTABLISHED` socket counts alone to conclude effective reuse. Sockets may belong to multiple clients, upstream groups, or other apps; filter by address, port, PID, and time.

## 11. Selecting Timeouts and Pool Sizes

### 11.1. Parameters Operate in Different Scopes

| Parameter | Scope | What It Controls |
| --- | --- | --- |
| HTTP `keepalive_timeout` | Client → Nginx | How long an idle client connection stays open |
| HTTP `keepalive_requests` | Client → Nginx | Maximum requests per client connection |
| HTTP `keepalive_time` | Client → Nginx | Maximum age of a connection in use |
| Upstream `keepalive` | Nginx → backend | Idle connections retained in pool per worker |
| Upstream `keepalive_timeout` | Nginx → backend | How long an idle upstream connection stays in the pool |
| Upstream `keepalive_requests` | Nginx → backend | Maximum requests per upstream connection |
| `ssl_session_timeout` | TLS session | How long a session can be resumed |
| TCP `SO_KEEPALIVE` | TCP socket | Probe schedule to detect dead idle peers |

Directive names may overlap while contexts and hops differ. Putting `keepalive_timeout` in the HTTP `server` context does not configure the upstream pool; the same directive inside `upstream` governs the upstream pool.

### 11.2. Estimating Idle Upstream Connections

Suppose:

- 6 Nginx workers.
- One upstream group.
- Upstream `keepalive` set to 40.

The theoretical maximum idle connections in the pool is:

\[
6 \times 40 = 240
\]

With 3 upstream groups using identical settings, the idle pool can reach about 720 connections. This is the pool's maximum capacity, not guaranteed open connections.

Add active in-flight connections, other Nginx instances, and direct client/backend traffic when calculating backend connection limits.

### 11.3. Aligning Timeouts with the Backend

If a backend actively closes keepalive connections after 30 seconds idle, setting Nginx's upstream `keepalive_timeout` much higher offers no gain; Nginx may pick a connection already closed by the peer and have to retry.

Coordinate timeouts:

- Nginx should not hold idle connections longer than backend policies permit.
- Backends must have enough file descriptors and RAM for pools across all Nginx workers/instances.
- Rotate connections before hitting backend age or request limits.
- Health checks and retries should not generate abnormal load when peers close connections.

### 11.4. Balancing Reuse and Resources

| Setting | Benefit | Cost / Risk |
| --- | --- | --- |
| Long idle timeout | Higher reuse chance | More idle sockets retained |
| Large upstream pool | Fewer new connections during bursts | Backends must hold more idle sockets |
| High requests per connection | Amortizes handshakes across many requests | Long-lived connections need lifecycle rotation |
| Large TLS session cache | Higher resumption rate | Consumes shared memory |
| High HTTP/2 stream limit | More concurrent requests per TCP connection | Higher per-connection concurrency and RAM |

Never optimize latency in isolation while ignoring file descriptors, RAM, backend connection caps, and load-distribution fairness.

## 12. Common Issues

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Backend receives nearly one connection per request | Upstream keepalive off or peer closes connections | Upstream `keepalive`, HTTP version, and `Connection` header |
| Upstream connections keep closing | `Connection: close` header or mismatched timeouts | `proxy_set_header` and backend keepalive timeout |
| TLS handshakes remain frequent | Upstream TCP connections closing often or sessions not resuming | Upstream connect time, SSL logs, backend connection rate |
| Nginx retains too many idle sockets | Keepalive timeout/pool size too large | `ESTABLISHED` sockets, worker FDs, backend idle connections |
| 502 after connection reuse | Backend/firewall closed idle socket or timeout mismatch | Error logs, socket states, peer timeouts |
| TLS sessions fail to resume | Session cache/ticket policy, node routing, or client behavior | `ssl_session_reused`, cache, ticket key policy |
| Clients frequently open new connections | Low `keepalive_timeout` or intermediate proxy/LB closing sockets | Compare `connection_requests` and client timing |
| HTTP/2 has few connections yet high latency | Stream concurrency, TCP loss, or slow upstream | Monitor streams, TCP retransmissions, upstream timings |
| TCP keepalive fails to detect dead peers fast enough | Kernel probe intervals too long | Check sysctls and use proper timeouts/health checks |

### 12.1. Upstream Keepalive Not Working

Verify step by step:

1. Is `keepalive` declared inside the right `upstream` group?
2. Does the proxy `location` point to that exact `upstream` group?
3. Does Nginx send HTTP/1.1 to the backend?
4. Is the `Connection` header cleared to avoid forwarding `close`?
5. Does the backend support persistent connections?
6. Does the backend actively close connections due to idle timeouts or request limits?
7. Is Nginx unexpectedly creating extra upstream groups or separate pools?

### 12.2. TLS Sessions Failing to Resume

Check TLS version, session cache, ticket key rotation, session lifetime, and whether clients preserve session state. In multi-node clusters, clients may land on a different node; if session state/tickets are not shared securely, resumption rates will drop.

Never share ticket keys by checking them into a repository manually. Use proper secret management and controlled key rotation.

## 13. Benchmarking Workflow

To evaluate reuse, compare two configurations under identical workloads:

1. **Baseline:** current client and upstream keepalive config.
2. **Reuse enabled:** enable or tune client keepalive, upstream pools, and TLS session resumption.
3. Keep client count, request mix, payloads, backends, TLS version, and duration identical.
4. Warm up the system before sampling; record cold-start and steady-state separately.
5. Measure p50/p95/p99 latency, throughput, TCP connection rate, TLS handshake rate, upstream accepted connections, CPU, RAM, and FDs.
6. Repeat enough times to avoid random noise conclusions.
7. Ramp concurrency in steps and stop if error rates or resources breach safe thresholds.

A good change typically cuts connection/handshake rates and maintains or improves latency without pushing idle sockets, FDs, or backend memory over budget.

## 14. Lab Practice

### 14.1. Prepare the Upstream

Run a simple HTTP backend supporting persistent connections. Record accepted connections and handled requests. If the backend has access logs, log connection IDs or peer ports to spot multiple requests sharing one socket.

### 14.2. Configure Nginx Upstream Keepalive

~~~nginx
upstream lab_backend {
    server 127.0.0.1:9000;
    keepalive 16;
    keepalive_requests 200;
    keepalive_timeout 30s;
}

server {
    listen 8080;
    server_name localhost;

    location / {
        proxy_pass http://lab_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

Validate with `nginx -t`, then reload the lab instance.

### 14.3. Send Multiple Requests on One Client Handle

~~~bash
curl -sS -o /dev/null \
  -w 'connect=%{time_connect} new=%{num_connects} total=%{time_total}\n' \
  http://127.0.0.1:8080/ \
  http://127.0.0.1:8080/ \
  http://127.0.0.1:8080/
~~~

Observe new connections reported by `curl` and connections accepted by the backend. When upstream keepalive works, the backend accepts fewer TCP connections than total proxied requests.

### 14.4. Experiment with Timeouts and Pool Sizes

1. Record backend accepted connections with a pool of 16.
2. Reduce the pool to 2 and repeat the exact workload.
3. Reduce upstream `keepalive_timeout` and observe connection churn.
4. Compare backend accepted connections, latency, Nginx FDs, and idle sockets.
5. Restore the lab configuration once done.

Never run heavy benchmarks against production backends or third-party services.

## 15. Scenario Exercises and Solutions

### Exercise 1 — HTTP Keepalive vs. Upstream Keepalive

Nginx keeps browser connections open for 60 seconds. Does that mean Nginx reuses connections to the backend?

**Answer:** no. Client keepalive only governs the client → Nginx leg. Configure upstream keepalive separately inside the `upstream` block with matching HTTP version/`Connection` headers.

### Exercise 2 — Does Upstream Pool 32 Mean 32 Connections Total?

Nginx runs 4 workers and the upstream declares `keepalive 32`.

**Answer:** the pool retains up to 32 idle connections per worker. Theoretical total idle connections can reach `4 × 32 = 128` for that upstream group, excluding active connections.

### Exercise 3 — Why Clear the `Connection` Header?

**Answer:** `Connection` is a hop-by-hop header. Clearing it in HTTP/1.1 upstream configurations enables persistent connections; forwarding `close` makes the backend close the connection after responding.

### Exercise 4 — Does TLS Session Reuse Eliminate the TCP Handshake?

**Answer:** no. Once a connection closes, session resumption still establishes a new TCP connection. It only reduces TLS handshake overhead. Only HTTP keepalive avoids the TCP handshake for subsequent requests on the same connection.

### Exercise 5 — Does TCP `SO_KEEPALIVE` Keep an HTTP Connection Open for Requests?

**Answer:** no. `SO_KEEPALIVE` sends TCP-layer probes to detect dead peers. HTTP keepalive keeps the connection open for subsequent HTTP requests.

### Exercise 6 — Why Does Upstream Connect Time Drop After Enabling Keepalive?

**Answer:** Nginx reuses open connections and avoids establishing new TCP/TLS connections as often. However, connect time is indirect evidence; compare backend accept counts and socket metrics.

### Exercise 7 — Backend Closes Idle Connections After 15 Seconds

Nginx upstream `keepalive_timeout` is set to 60 seconds.

**Answer:** mismatched timeouts. Nginx may pick a connection already closed by the peer, triggering errors on reuse. Set Nginx's timeout shorter than or equal to the backend policy and verify reconnect handling.

### Exercise 8 — Enabling 0-RTT on an Order-Creation API

**Answer:** do not enable it unless the application implements anti-replay protection. Early data can be replayed; consider it only for safe requests with suitable semantics.

## 16. Implementation Checklist

- [ ] Distinguished client HTTP keepalive from upstream keepalive.
- [ ] Tuned `keepalive_timeout`, `keepalive_requests`, and `keepalive_time` for the workload.
- [ ] Enabled upstream `keepalive` in the right upstream groups.
- [ ] Set appropriate HTTP version and cleared the hop-by-hop `Connection` header.
- [ ] Estimated idle pools across worker counts and upstream groups.
- [ ] Balanced pool size against file descriptors, RAM, and backend connection limits.
- [ ] Coordinated upstream keepalive timeouts with backend timeouts.
- [ ] Configured TLS session cache/tickets per security and rotation policies.
- [ ] Enabled `proxy_ssl_session_reuse` when HTTPS upstreams need session resumption.
- [ ] Enabled SNI and upstream certificate verification; never disable verification for speed.
- [ ] Distinguished TLS session resumption from TCP connection reuse.
- [ ] Enabled TCP `SO_KEEPALIVE` only when dead-peer detection on idle sockets is needed.
- [ ] Monitored `connection_requests`, `ssl_session_reused`, and upstream connect times.
- [ ] Measured backend accepted connections, idle sockets, CPU, memory, and FDs.
- [ ] Benchmarked identical workloads and kept a rollback plan.
- [ ] Avoided 0-RTT on state-changing operations lacking replay protection.

## 17. Conclusion

Reusing connections reduces TCP/TLS setup overhead, provided the right mechanism is chosen for each leg. HTTP keepalive keeps client-to-Nginx connections open; upstream keepalive pools connections from Nginx to backends; TLS session resumption reduces TLS handshake overhead when new connections are opened; and TCP `SO_KEEPALIVE` probes idle sockets to detect dead peers.

In reverse proxies, enable upstream `keepalive` in the proper upstream group, configure HTTP/1.1 appropriately, and clear the hop-by-hop `Connection` header. Pool size specifies idle connections per worker, not a total connection cap. When backends use HTTPS, configure SNI and certificate verification; session reuse does not replace TCP keepalive or upstream pools.

Measure effectiveness via connection requests, TLS session reuse, upstream connect time, backend accept counts, socket metrics, and p95/p99 latency. Longer retention cuts handshakes yet holds more sockets, FDs, and RAM. Benchmark with identical workloads and balance settings against actual Nginx and backend capacities.

## 18. References

- [Nginx — HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `keepalive_timeout`, `keepalive_requests`, `keepalive_time`, and HTTP/2 stream limits.
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `keepalive` pool, `keepalive_requests`, `keepalive_time`, `keepalive_timeout`, `max_conns`, and `zone`.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_http_version`, `proxy_set_header`, `proxy_socket_keepalive`, and `proxy_ssl_session_reuse`.
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_session_cache`, `ssl_session_timeout`, session tickets, and TLS settings.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing, streams, and connection management.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshakes, PSK resumption, and early data.
- [Linux — tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP socket options and `SO_KEEPALIVE`.