# Upstream Groups, Load Balancing, and Failure Detection in Stream

A system has three database servers, caches, or internal TCP services. Nginx accepts client connections and forwards them to a server in the group. When one backend stops listening, new connections must be routed to healthy peers; when that backend recovers, it must rejoin in a controlled manner. Achieving this requires understanding **stream upstreams**, connection-level load-balancing algorithms, and how Nginx detects failed peers.

In Nginx, a stream proxy operates at the transport layer: it forwards TCP streams or UDP datagrams without needing to understand the inner application protocol. An upstream group is declared inside the `stream` context and referenced by `proxy_pass`. This mechanism differs from HTTP upstreams: stream picks a backend per **TCP connection or UDP session**, not per individual HTTP request inside a single connection.

This lesson belongs to the **TCP/UDP Proxy** chapter of the `NETWORK_PROXY_NGINX` module. The module covers configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends. The focus here is **stream upstream groups, backend selection, connection limits, passive/active failure detection, and failover behavior for TCP/UDP**.

After studying this lesson, you can:

- Distinguish `stream { }` from `http { }` and stream upstreams from HTTP upstreams.
- Create TCP/UDP backend groups with `upstream` and forward using `proxy_pass`.
- Explain weighted round-robin, `least_conn`, `hash consistent`, `random`, and `backup`.
- Design `max_conns`, `zone`, `max_fails`, `fail_timeout`, and `down` states.
- Distinguish passive health checks in Nginx OSS from active health checks in NGINX Plus.
- Understand conditions and limits of `proxy_next_upstream`, `proxy_next_upstream_tries`, and `proxy_next_upstream_timeout`.
- Explain why an already-established TCP connection cannot automatically fail over to another backend mid-stream.
- Distinguish UDP sessions from TCP connections, and understand the effects of `proxy_requests`, `proxy_responses`, and `proxy_timeout`.
- Log stream sessions, inspect selected backends, connection times, and transferred bytes.
- Practice load balancing and failover using Nginx with two TCP echo backends.

## 1. Stream Proxy and HTTP Proxy Solve Two Different Problems

Nginx can process both HTTP at the application layer and TCP/UDP at the transport layer. They use different contexts, modules, and directives.

```mermaid
flowchart TB
    C["Client"] --> N["Nginx"]
    N --> H["http { }<br/>ngx_http_proxy_module"]
    N --> S["stream { }<br/>ngx_stream_proxy_module"]
    H --> W["Web/API backend<br/>HTTP request/response"]
    S --> T["TCP service<br/>DB, SSH, SMTP, TLS"]
    S --> U["UDP service<br/>DNS, syslog, custom UDP"]
```

| Criterion | HTTP reverse proxy | Stream proxy |
| --- | --- | --- |
| Context | `http` | `stream` |
| Main module | `ngx_http_proxy_module` | `ngx_stream_proxy_module` |
| Unit of processing | HTTP request | TCP connection or UDP session |
| Forwarding directive | `proxy_pass http://...` / `https://...` | `proxy_pass address` |
| Routing | `server_name`, `location`, URI, headers | Listener/port, stream variables, SNI preread when additionally configured |
| Understands HTTP status/headers | Yes | No if plain TCP passthrough |
| Suitable protocols | HTTP/1.1, HTTP/2 via HTTP module | TCP, UDP, UNIX-domain socket |
| Load balancing | Selects upstream per request | Selects upstream per connection/session |
| Logging | Typically per request | Typically per session |

For instance, an Nginx HTTP proxy can read `/api/orders` and route the request to an API backend. An Nginx stream proxy forwards a TCP connection to a database port; it does not know which bytes are SQL statements, query results, or transactions.

### 1.1. A TCP connection selects a backend once

When a client connects to a stream listener, Nginx selects an upstream peer and opens a connection to that peer. Once connected, data is relayed bidirectionally between the client and backend.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Nginx stream
    participant B1 as Backend A
    participant B2 as Backend B
    C->>N: TCP connect
    N->>B1: Pick peer A, connect
    B1-->>N: TCP connected
    N-->>C: Connection served
    C->>N: Byte stream
    N->>B1: Relay byte stream
    B1-->>N: Response bytes
    N-->>C: Relay response
    Note over N,B2: Backend B does not receive later parts of the same connection
```

Nginx does not split an already-open TCP stream across multiple backends packet by packet. Once a connection is established to Backend A, all subsequent bytes of that session pass through Backend A until the session ends or errors.

This matters for stateful protocols such as PostgreSQL, MySQL, Redis, SSH, SMTP, or TLS passthrough. Switching backends mid-session destroys protocol state and cannot preserve the session.

### 1.2. Connection-level load balancing vs. request-level load balancing

An HTTP/2 client can send multiple requests over a single connection; an HTTP proxy can choose backends per request depending on configuration and upstream mechanics. Stream TCP does not see application request boundaries.

```text
HTTP proxy:
  Client connection X
    ├── HTTP request /a -> Backend 1
    ├── HTTP request /b -> Backend 2
    └── HTTP request /c -> Backend 1

Stream proxy:
  TCP connection X
    ├── byte 1..N -> Backend 1
    └── byte N+1..M -> Backend 1
```

Consequently, a very long-lived TCP connection holds an active slot on its chosen backend. Round robin cannot rebalance that existing connection when backend load shifts.

## 2. Enabling the Stream Module and Using the Right Context

The core `ngx_stream_core_module` has existed since Nginx 1.9.0, yet **it is not built by default** in every binary. When building from source, enable it with:

```bash
./configure --with-stream
```

It can also be built as a dynamic module using the corresponding build flag, such as `--with-stream=dynamic`, and then loaded with `load_module` in the main context using the package's exact path. Packaging and module filenames vary by distribution.

Check the binary:

```bash
nginx -v
nginx -V
nginx -t
```

In `nginx -V`, verify the configure arguments include `--with-stream` or matching dynamic module configuration. Seeing a package named nginx-full or nginx-mod-stream does not replace verifying that the running binary actually includes the module.

### 2.1. stream sits alongside http

An overall configuration looks like:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    # Web server and HTTP reverse proxy.
    server {
        listen 8080;
        location / {
            return 200 "HTTP service\n";
        }
    }
}

stream {
    # TCP/UDP proxy and stream upstreams.
    upstream tcp_services {
        server 10.0.0.11:5432;
        server 10.0.0.12:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_services;
    }
}
```

Do not place `stream { }` inside `http { }`. Both are top-level contexts, usually placed in the main config file or in files included at the main context. If your installation splits files across packages, verify the exact include location before placing blocks.

### 2.2. Basic stream proxy syntax

```nginx
stream {
    upstream database_pool {
        server 10.0.0.11:5432;
        server 10.0.0.12:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass database_pool;
    }
}
```

- `listen 15432;` accepts TCP connections on port 15432.
- `upstream database_pool` declares candidate backends.
- `proxy_pass database_pool;` forwards connections to a peer in the group.
- `proxy_connect_timeout 3s;` limits time to establish the upstream connection.
- `proxy_timeout 1h;` limits the interval between two successive read/write operations on client or upstream connections; it is not an absolute session lifetime limit.

To accept UDP, add `udp` to the listener, e.g., `listen 15353 udp;`. Listener and upstream protocols must match the target service.

## 3. Declaring Upstream Groups

An upstream group bundles multiple backend addresses under one name:

```nginx
stream {
    upstream app_tcp {
        server 10.0.1.11:9000;
        server 10.0.1.12:9000;
        server 10.0.1.13:9000;
    }

    server {
        listen 9000;
        proxy_pass app_tcp;
    }
}
```

Within `stream`, an `upstream` can contain:

- IPv4/IPv6 addresses with ports.
- Hostnames with ports.
- UNIX-domain sockets.
- Servers with weights and connection limits.
- Backup peers or peers marked `down`.

A hostname can resolve to multiple IP addresses, in which case those addresses are treated as separate servers per module rules. If runtime DNS tracking is needed, check `resolve` and `resolver` support for your Nginx version.

### 3.1. Using hostnames and runtime DNS

Example upstream configuration with a DNS resolver:

```nginx
stream {
    resolver 10.0.0.53 valid=30s;

    upstream app_pool {
        zone app_pool 64k;
        server app.service.internal:9000 resolve;
    }

    server {
        listen 9000;
        proxy_pass app_pool;
    }
}
```

The `resolve` parameter tracks IP address changes for the hostname and updates the upstream without reloading when module/version conditions are met. In Nginx OSS, broader support for this parameter arrived in **1.27.3**; older versions may have edition restrictions. The upstream must define a shared memory zone and have an appropriate resolver.

The DNS resolver must be a trusted source on a protected network. Monitor TTLs, cache lifetimes, DNS failures, and backend IP shifts; runtime DNS does not replace application health checks.

### 3.2. A group can mix socket types

Example upstream combining TCP and a UNIX-domain socket:

```nginx
stream {
    upstream local_services {
        server 127.0.0.1:7001;
        server unix:/run/service-b.sock;
    }

    server {
        listen 7000;
        proxy_pass local_services;
    }
}
```

This configuration only makes sense if both endpoints serve the same protocol/service contract. Never mix peers with incompatible application protocols in the same group just because they both speak TCP.

## 4. Load-Balancing Algorithms in Stream Upstreams

By default, Nginx uses **weighted round-robin**. Other algorithms can be configured inside `upstream`.

### 4.1. Weighted round-robin

```nginx
upstream api_tcp {
    server 10.0.1.11:9000 weight=3;
    server 10.0.1.12:9000 weight=1;
}
```

When all peers are ready and many new connections arrive, expected selection proportions approximate:

- Backend A: 3 shares.
- Backend B: 1 share.

With 400 new connections under ideal conditions, expect roughly 300 connections to A and 100 to B. This is a selection ratio by weight, not a guarantee of equal bytes, business requests, or CPU usage.

If A receives connections lasting hours, active connection counts can diverge considerably even though new connections are distributed proportionally by weight.

### 4.2. least_conn

```nginx
upstream tcp_least {
    least_conn;

    server 10.0.1.11:9000 weight=2;
    server 10.0.1.12:9000 weight=1;
}
```

`least_conn` selects the peer with the fewest **active connections**, factoring in weights. If multiple peers tie, Nginx uses weighted round-robin to break the tie.

Appropriate when:

- Connections are long-lived and vary in duration.
- Each connection consumes noticeable resources.
- Active connection count is a useful load signal.

Limitations:

- A connection transferring very few bytes and a connection transferring heavy traffic each count as one active connection.
- It does not measure CPU, memory, internal queues, or application latency.
- It does not rebalance already-open connections.

### 4.3. hash and consistent hashing

```nginx
upstream tcp_hash {
    hash $remote_addr consistent;

    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    server 10.0.1.13:9000;
}
```

`hash` maps a key to a peer. With `$remote_addr`, connections from the same source IP tend to route to the same backend while the peer set stays unchanged.

When adding or removing servers:

- Standard hashing can remap many keys.
- `consistent` uses consistent hashing (ketama), typically remapping only a small fraction of keys on membership changes.

Keep in mind:

- Multiple users behind NAT may share one public IP and concentrate on one backend.
- A client may change source addresses when switching networks.
- Hashing does not synchronize session state.
- If a peer fails or is removed from the group, keys can map to a different peer.

Consistent hashing helps reduce how many clients change peers when membership changes, but does not replace application replication or shared state.

### 4.4. random and random two least_conn

```nginx
upstream tcp_random {
    random two least_conn;

    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    server 10.0.1.13:9000;
}
```

`random` picks a peer randomly factoring in weights. With `random two least_conn`, Nginx randomly picks two peers and selects whichever of the two has fewer active connections.

This can reduce comparison overhead across very large groups, though you should measure your real workload. Never assume it always beats `least_conn` or round-robin.

### 4.5. Comparing algorithm choices

| Algorithm | Primary criterion | Suitable when | Caveats |
| --- | --- | --- | --- |
| Weighted round-robin | Weight and new connection turns | Backends differ in capacity, connections are relatively short | Does not reflect actual duration/load |
| least_conn | Active connection count, weighted | Long connections or uneven durations | Does not measure byte rate or CPU |
| hash key | Key value | Stable mapping by client/IP/key needed | NAT causes skew; peer changes trigger remaps |
| hash consistent | Consistent hashing | Want fewer remaps when adding/removing peers | Does not guarantee state/session persistence |
| random | Random selection by weight | Large peer groups, probabilistic distribution | Short-term variance |
| random two least_conn | Two random peers, then fewer connections | Connection-aware balancing with low selection cost | Still does not measure application health |

`least_time` is an advanced feature; in the stream module, edition/version availability differs and prior to Nginx 1.31.0 it was part of the commercial subscription. Do not put it in general configurations unless you confirm the binary supports it.

## 5. Backup, Down, and Weight Parameters

### 5.1. backup servers

```nginx
upstream primary_with_backup {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;

    server 10.0.1.99:9000 backup;
}
```

`backup` marks a peer for use only when primary peers are unavailable. While primaries work, new connections distribute among primaries. When all primaries are unavailable per upstream state, Nginx can use the backup.

`backup` does not imply the standby peer is warm or has synchronized application state. Backup backends must be operated and tested separately.

According to stream upstream docs, `backup` cannot be combined with `hash` or `random` load-balancing methods. If you need `backup`, choose a compatible method such as round-robin or `least_conn`.

### 5.2. down

```nginx
upstream api_tcp {
    server 10.0.1.11:9000;
    server 10.0.1.12:9000 down;
}
```

`down` marks a peer as excluded from selection. Use it during planned maintenance or to take a peer out of configuration. It differs from an unhealthy status set by passive/active health checks: `down` is an intentional static declaration.

### 5.3. Weight is not max connections

```nginx
upstream api_tcp {
    server 10.0.1.11:9000 weight=4 max_conns=200;
    server 10.0.1.12:9000 weight=1 max_conns=80;
}
```

- `weight` influences peer selection ratios.
- `max_conns` caps concurrent connections to a peer.
- `max_fails` and `fail_timeout` control passive failure state.

Each parameter addresses a different concern. High weight does not cap connections; `max_conns` does not give a server more CPU; passive failure does not verify business logic.

## 6. Connection Limits and Shared Memory Zones

### 6.1. max_conns caps active connections

```nginx
upstream db_pool {
    zone db_pool 64k;

    server 10.0.1.11:5432 max_conns=300;
    server 10.0.1.12:5432 max_conns=300;
}
```

`max_conns` sets the maximum concurrent connections Nginx can open to a peer. The default `0` means no limit.

Without a shared memory zone on the upstream group, the limit may apply per worker process. With multiple workers, total connections can exceed what you expected if you only read one number without considering scope.

### 6.2. zone shares state across workers

```nginx
upstream db_pool {
    zone db_pool 64k;

    server 10.0.1.11:5432 max_conns=300;
    server 10.0.1.12:5432 max_conns=300;
}
```

`zone` allocates shared memory holding the upstream group's configuration and runtime state so workers share common state. This is important when using `max_conns` and features requiring group-wide state.

Do not confuse two concepts:

- A shared zone allows workers to share runtime state.
- A shared zone in NGINX OSS does not by itself provide an API to dynamically alter backend membership like certain commercial features.

### 6.3. Calculating a connection budget

Suppose an Nginx instance has 4 workers, an upstream has two backends, each backend has `max_conns=300`, and `zone` is enabled. The expected active connection cap applies at the shared group/peer scope, not 300 per worker.

When planning capacity, account for:

- Client → Nginx connections.
- Nginx → backend connections.
- Number of workers and Nginx instances.
- File descriptors per worker/process.
- Backend connection limits.
- Long-lived sessions like databases, SSH tunnels, or TCP streams.
- Connection bursts during backend restarts or client reconnects.

`max_conns` does not limit how many clients can enter Nginx; it limits upstream connections to peers. When no eligible peer remains, clients may be rejected/closed or wait depending on config and state.

## 7. Passive Failure Detection: max_fails and fail_timeout

Nginx OSS stream upstreams support passive health checking: Nginx observes failures occurring during real connection attempts to peers.

```nginx
upstream tcp_pool {
    zone tcp_pool 64k;

    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
}
```

The two parameters work together:

- `max_fails=2`: number of failed communication attempts recorded within the fail window.
- `fail_timeout=10s`: both the window over which failures are counted and how long the peer is considered unavailable once the threshold is reached.

Defaults per stream upstream documentation: `max_fails=1` and `fail_timeout=10s`. `max_fails=0` disables counting failed attempts.

### 7.1. Which failures count?

In stream upstreams, an unsuccessful communication attempt is defined as an error or timeout **while establishing a connection with the server**. This has an important implication:

- TCP connect refused.
- TCP connect timeout.
- Network error while opening the connection.

Nginx stream does not understand the underlying application protocol. If TCP connect succeeds yet the database returns an SQL error, SSH authentication fails, or the app sends malformed data, the stream proxy does not treat that as a business health failure.

### 7.2. Peer unavailability is temporary

Once the failure threshold is hit, the peer is deemed unavailable for `fail_timeout`. Afterward, Nginx can try it again on new connections. If the peer has recovered, successful connects restore it to rotation per passive logic.

Passive checks do not send periodic probes when traffic is absent. If a backend dies while idle, Nginx will not necessarily detect it immediately; the failure is observed when the next connection arrives.

### 7.3. Single-server groups are a special case

If an upstream group contains **only a single server**, `max_fails` and `fail_timeout` are ignored; that sole peer is never marked unavailable by this mechanism. Passive failover requires at least two eligible peers to shift traffic elsewhere.

That is why you cannot put a single-peer upstream group and expect `max_fails` to act as a health check and recover service availability.

### 7.4. Passive health checks vs. active probes

| Characteristic | Passive health check | Active health check |
| --- | --- | --- |
| When checked | During live connections | On a periodic schedule |
| Signal source | Observed connect errors/timeouts | Probes actively sent by Nginx |
| Requires client traffic? | Yes | No client traffic needed |
| Checks application semantics? | Not for plain stream TCP | Possible if probe/match is designed for it |
| NGINX OSS | Yes | Stream active health checks are not in OSS |
| NGINX Plus | Yes | Has active health check module |

## 8. Failover with proxy_next_upstream

In stream proxy, `proxy_next_upstream on;` (enabled by default) allows passing a client connection to the next peer **when a connection to the upstream cannot be established**.

Example:

```nginx
stream {
    upstream tcp_pool {
        zone tcp_pool 64k;

        server 10.0.1.11:9000 max_fails=1 fail_timeout=10s;
        server 10.0.1.12:9000 max_fails=1 fail_timeout=10s;
        server 10.0.1.13:9000 backup;
    }

    server {
        listen 9000;

        proxy_connect_timeout 2s;
        proxy_next_upstream on;
        proxy_next_upstream_tries 3;
        proxy_next_upstream_timeout 5s;

        proxy_pass tcp_pool;
    }
}
```

- `proxy_next_upstream on` allows trying the next peer if the upstream connection cannot be established.
- `proxy_next_upstream_tries 3` caps the number of tries per directive.
- `proxy_next_upstream_timeout 5s` caps the total time spent trying next peers.
- `proxy_connect_timeout 2s` caps each individual upstream connect attempt.

Per documentation, `proxy_next_upstream` defaults to `on`; tries defaults to `0` (meaning no limit imposed by this directive); timeout defaults to `0` (meaning no failover time cap imposed by the timeout directive).

### 8.1. Failover occurs only before the upstream connection is established

This is the core rule of stream proxying:

```text
Client connect
    |
    v
Nginx selects Backend A
    |
    +-- connect() fails / times out
    |       |
    |       v
    |   Can try Backend B
    |
    +-- connect() succeeds
            |
            v
        Relay TCP byte stream
            |
            +-- Backend A disconnects mid-stream
                    |
                    v
                Session errors/closes
                Nginx does not move the rest
                to Backend B
```

Nginx cannot know how many bytes the backend already processed or whether a transaction committed. Once connected and data begins flowing, transparently jumping to another backend would corrupt application state. Clients must reconnect themselves and the application protocol must handle safe recovery.

### 8.2. Do not confuse stream retry with HTTP request retry

An HTTP proxy can retry a request under specific rules, considering HTTP status, method, and request replayability. A stream proxy only manages a transport connection; it has no awareness of requests/responses in SQL, Redis, SMTP, or custom protocols.

For example, Nginx cannot read a SQL query and replay it on another database after the connection drops. The client application must decide whether a transaction is safe to retry.

### 8.3. Overly broad retries can amplify load when backends struggle

When a backend stops responding, trying many peers for too long increases wait times and puts extra pressure on surviving peers. You should:

- Cap the number of tries.
- Set realistic connect timeouts.
- Maintain a sensible number of standby peers.
- Monitor connect failure rates.
- Limit retries on clients to avoid multiplying retries across layers.
- Avoid having swarms of clients reconnect simultaneously without backoff.

## 9. Active Health Checks in NGINX Plus

NGINX Plus includes `ngx_stream_upstream_hc_module` for periodic upstream health checks. The module requires the upstream group to reside in a shared memory zone.

Example:

```nginx
stream {
    upstream tcp_services {
        zone tcp_services 64k;

        server 10.0.1.11:9000;
        server 10.0.1.12:9000;
    }

    server {
        listen 9000;
        proxy_pass tcp_services;

        health_check interval=5s fails=2 passes=2;
    }
}
```

In this example, NGINX Plus probes periodically. A peer is marked unhealthy once consecutive failed checks reach the threshold, and requires consecutive passes to recover per configuration.

**Edition note:** stream active health checks are a commercial NGINX Plus feature. Do not copy `health_check` into Nginx OSS expecting it to work.

### 9.1. What does a default TCP health check test?

For TCP, the default health check tests whether a connection to the backend can be established. This confirms the port accepts TCP connections, but does not prove:

- The database executes queries successfully.
- Credentials are valid.
- Replicas are caught up.
- The service is ready to process business operations.
- The backend is not overloaded immediately after `accept()`.

For deeper validation, use a properly designed protocol-aware probe or an application-provided health endpoint. The Stream module can use `match` to inspect sent/received bytes where appropriate, provided the probe speaks the protocol cleanly without side effects.

### 9.2. Health checks for UDP have limitations

Stream active health checks also support UDP. By default, the module sends a probe string and expects not to receive ICMP `Destination Unreachable`. That is a basic network signal and does not prove a DNS or UDP application answers business queries properly.

To check payload content, use `match` with `send` and `expect` tailored to the protocol. Ensure the probe does not mutate backend state and responses match expectations.

### 9.3. Interval, fails, passes, and mandatory

Common parameters:

| Parameter | Meaning |
| --- | --- |
| `interval` | Interval between health checks; default 5 seconds |
| `fails` | Consecutive failures to mark unhealthy; default 1 |
| `passes` | Consecutive passes to mark healthy; default 1 |
| `mandatory` | Holds the server in an initial checking state until the first health check completes |
| `persistent` | Where supported, preserves pre-reload up state as the initial state |
| `port` | Specifies the port for health checks if different from the upstream port |
| `udp` | Uses UDP for probes instead of default TCP |
| `match` | References a request/response check block defined in the `stream` context |

### 9.4. slow_start and newly recovered servers

In some commercial features/versions, `slow_start` lets a recovering peer ramp its weight up gradually rather than taking full traffic immediately. This helps when a restarted backend has cold caches, connection pools, or unprimed hot data.

`slow_start` is not generally available in OSS stream upstreams; verify edition/version before using it. Otherwise, phase peers back in manually or via external orchestration.

## 10. UDP Upstreams: Session-Based Load Balancing

TCP and UDP have different semantics. TCP has an established connection; UDP sends datagrams without a transport-layer connection handshake. Nginx stream still creates the **UDP session** concept to bind client datagrams to an upstream peer and return responses to the right client.

Example:

```nginx
stream {
    upstream dns_pool {
        server 10.0.2.11:53;
        server 10.0.2.12:53;
    }

    server {
        listen 53 udp;
        proxy_timeout 20s;
        proxy_pass dns_pool;
    }
}
```

Nginx receives UDP datagrams on port 53, picks an upstream, and relays datagrams/responses. Within the same UDP session, subsequent datagrams stay bound to the chosen peer until the session ends or the binding refreshes per configuration.

### 10.1. Do not assume each UDP datagram triggers a fresh backend pick

Suppose a client sends several DNS queries from the same source endpoint:

```text
Client UDP endpoint
  ├── query 1 ──> DNS backend A
  ├── query 2 ──> DNS backend A
  └── query 3 ──> DNS backend A
```

This illustrates the session model: Nginx maintains the UDP session's binding to the selected upstream. Round-robin does not force changing backends on every single datagram.

Once the session ends, times out, or resets its binding per config, a new session can choose a different peer.

### 10.2. proxy_requests

`proxy_requests` sets the number of client datagrams after which the binding between the client and the current UDP session is dropped; the next datagram can start a new session. Introduced in Nginx 1.15.7, it defaults to `0`.

Example:

```nginx
server {
    listen 53 udp;
    proxy_pass dns_pool;

    proxy_requests 100;
    proxy_timeout 20s;
}
```

`100` illustrates capping client request datagrams before detaching the binding. Choose real values based on the application protocol and how clients reuse source endpoints; never guess values casually since they alter affinity and session behavior.

### 10.3. proxy_responses

`proxy_responses` specifies the number of response datagrams expected from the upstream per client datagram in UDP; it acts as a hint for ending the session. By default, responses are unlimited. Setting `0` means Nginx expects no response, though if a response arrives before the session closes, it is still handled.

Example for a simple query/response service:

```nginx
server {
    listen 15353 udp;
    proxy_pass dns_pool;

    proxy_responses 1;
    proxy_timeout 5s;
}
```

Use `proxy_responses 1` only if the protocol genuinely sends one response datagram per request in line with Nginx's session model. DNS, syslog, UDP streaming, and multi-response or fire-and-forget protocols have different semantics; confirm before configuring.

### 10.4. UDP has no TCP connect failure to rely on

UDP lacks a TCP handshake. Sending a datagram may succeed on the local socket even if the server never processes it or replies never return. Thus, passive failure detection via connect errors provides far less signal than with TCP.

For UDP:

- Firewalls may drop datagrams silently without ICMP.
- Backends may accept requests without replying.
- ICMP Destination Unreachable can appear, yet not every application failure produces ICMP.
- Session timeouts only show inactivity over a period, not proof the backend died.
- Active UDP health checks test basic signals; protocol-specific probes must be custom-built.

For critical UDP services, use external monitoring, application metrics, edition-appropriate active health checks, or dedicated health probes.

## 11. Timeouts, Half-Close, and Session Lifecycle

### 11.1. proxy_connect_timeout

`proxy_connect_timeout` limits how long Nginx waits to establish a connection to the upstream. The default in stream proxy documentation is 60 seconds; you can lower it for internal services with tight latency requirements.

```nginx
server {
    listen 9000;
    proxy_connect_timeout 2s;
    proxy_pass tcp_pool;
}
```

This is connect time, not the maximum allowed lifetime of a TCP session.

### 11.2. proxy_timeout

`proxy_timeout` sets the interval between two successive read/write operations on the client or upstream connection. If no data passes within this window, Nginx closes the connection/session.

```nginx
server {
    listen 9000;
    proxy_connect_timeout 2s;
    proxy_timeout 30m;
    proxy_pass tcp_pool;
}
```

A TCP session can remain open longer than 30 minutes if data continues to flow; conversely, it closes sooner if idle beyond 30 minutes. It is not a total lifetime cap.

### 11.3. proxy_half_close

`proxy_half_close on;` (since Nginx 1.21.4) permits closing each TCP direction independently. When enabled, Nginx keeps proxying until both sides close their respective directions.

This may be required for protocols using TCP half-close: one side finishes sending data while still waiting to read responses. Default is `off`. Enable only when the application relies on half-close semantics and has been tested with both client and backend.

### 11.4. proxy_socket_keepalive

`proxy_socket_keepalive on;` enables TCP `SO_KEEPALIVE` on outbound sockets to the upstream. This is OS-level TCP keepalive, not a load-balancing mechanism or application health check.

TCP keepalive probes can detect unresponsive peers after OS-controlled intervals. Kernel parameters and firewalls still govern behavior; do not confuse it with `proxy_timeout`.

## 12. TLS Passthrough and TLS Termination in Stream

Stream can proxy TCP without decrypting TLS:

```text
TLS client ===== encrypted TCP =====> Nginx stream
                                          |
                                          +==== encrypted TCP ====> TLS backend
```

In TLS passthrough, Nginx relays the byte stream. The backend terminates TLS and manages certificates/sessions. Nginx cannot see HTTP paths or statuses.

Basic configuration:

```nginx
stream {
    upstream tls_backends {
        server 10.0.3.11:443;
        server 10.0.3.12:443;
    }

    server {
        listen 443;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass tls_backends;
    }
}
```

If Nginx must terminate TLS on the stream listener, the Stream SSL module is required along with `listen ... ssl`, certificates, and keys. If Nginx initiates TLS to backends, use `proxy_ssl on;` with appropriate certificate/SNI verification directives. Both directions have distinct settings.

### 12.1. SNI preread to pick a backend without decrypting TLS

With `ngx_stream_ssl_preread_module`, Nginx can read SNI in ClientHello to pick an upstream without terminating TLS. This module requires the appropriate build option and `ssl_preread on;`.

Example:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        api.example.test api_tls;
        shop.example.test shop_tls;
        default fallback_tls;
    }

    upstream api_tls {
        server 10.0.3.11:443;
    }

    upstream shop_tls {
        server 10.0.3.12:443;
    }

    upstream fallback_tls {
        server 10.0.3.13:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

SNI preread reads only necessary handshake metadata; Nginx still cannot read HTTP paths or encrypted payloads. Clients omitting SNI or using ECH can prevent SNI-based selection from working as shown; design a default route and plan accordingly.

## 13. Logging and Observing Stream Upstreams

Stream access logs record **sessions**, not individual HTTP requests. `ngx_stream_log_module` provides useful variables:

```nginx
stream {
    log_format stream_detail
        '$remote_addr [$time_iso8601] '
        'protocol=$protocol status=$status '
        'session_time=$session_time '
        'sent=$bytes_sent received=$bytes_received '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_sent=$upstream_bytes_sent '
        'upstream_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-access.log stream_detail;

    # upstream/server blocks here
}
```

Key fields:

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Client address observed at Nginx |
| `$protocol` | Listener/session protocol, e.g. TCP or UDP |
| `$status` | Session outcome per stream module |
| `$session_time` | Session duration |
| `$bytes_sent` / `$bytes_received` | Bytes sent to client / received from client |
| `$upstream_addr` | Address of selected/attempted upstream peers |
| `$upstream_connect_time` | Time to establish upstream connection |
| `$upstream_bytes_sent` / `$upstream_bytes_received` | Bytes sent to / received from upstream |

`$upstream_addr` may contain multiple addresses if multiple peers were tried. Correlate with `$upstream_connect_time` and error logs to see which attempts failed and which peer ultimately connected.

### 13.1. Session logs do not show application content

Stream proxies do not decode SQL, Redis commands, SSH commands, or arbitrary UDP payloads. Access logs record session metadata and byte counts; confirming business success requires backend logs/metrics.

For example, a successful TCP connect only proves a socket could open, not that a database login or query succeeded. With UDP, bytes sent do not prove the server processed or replied.

### 13.2. Metrics to monitor

- Active TCP connections and UDP sessions.
- New connections over time.
- Connect failures, connect timeouts, and failover tries.
- Rate of abnormally closed sessions.
- Session duration p50/p95/p99.
- Bytes sent/received and throughput.
- Peer selection distribution.
- Number of peers passively marked unavailable.
- Backend accept rate, CPU, memory, queues, and application health.
- UDP packet loss / ICMP / firewall drops if OS or network metrics exist.

Compare Nginx logs with backend metrics; one side alone is rarely conclusive.

## 14. TCP Lab: Load Balancing and Passive Failover

This lab sets up two loopback TCP echo backends, one Nginx stream listener, and an upstream group. It demonstrates:

1. New connections distribute across backends.
2. Each TCP connection stays pinned to the same backend.
3. When one backend stops accepting connections, Nginx can try another peer before the upstream connection is established.

### 14.1. Prerequisites

- Nginx binary with the stream module.
- Python 3.
- A TCP client tool such as `nc` or `ncat`.
- Loopback ports `19001`, `19002`, and `19000` free.

Check Nginx:

```bash
nginx -v
nginx -V
nginx -t
```

If the stream module is dynamic, verify `load_module` config and module path before proceeding.

### 14.2. Create the TCP echo backends

Create `tcp_echo.py`:

```python
import socket
import sys
import threading

label = sys.argv[1]
port = int(sys.argv[2])


def handle_client(conn, address):
    with conn:
        conn.sendall(f"backend={label} peer={address}\n".encode())
        while True:
            data = conn.recv(4096)
            if not data:
                break
            conn.sendall(data)


server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("127.0.0.1", port))
server.listen(100)

print(f"{label} listening on 127.0.0.1:{port}")

while True:
    conn, address = server.accept()
    threading.Thread(
        target=handle_client,
        args=(conn, address),
        daemon=True,
    ).start()
```

Run both backends in separate terminals:

```bash
python tcp_echo.py A 19001
```

```bash
python tcp_echo.py B 19002
```

Each backend sends its label right when a client connects, then echoes received data.

### 14.3. Configure the Nginx stream upstream

Add to the `stream` context:

```nginx
stream {
    log_format tcp_lab
        '$remote_addr protocol=$protocol status=$status '
        'session_time=$session_time upstream=$upstream_addr '
        'connect_time=$upstream_connect_time '
        'sent=$bytes_sent received=$bytes_received';

    access_log /var/log/nginx/tcp-lab.log tcp_lab;

    upstream tcp_lab_pool {
        zone tcp_lab_pool 64k;

        server 127.0.0.1:19001 weight=1
            max_fails=1 fail_timeout=10s;
        server 127.0.0.1:19002 weight=1
            max_fails=1 fail_timeout=10s;
    }

    server {
        listen 127.0.0.1:19000;

        proxy_connect_timeout 1s;
        proxy_timeout 60s;

        proxy_next_upstream on;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 3s;

        proxy_pass tcp_lab_pool;
    }
}
```

All addresses bind to loopback, serving only the local lab. If using a production Nginx install, place the block in a dedicated lab instance or ensure the config file is loaded only in testing environments.

### 14.4. Validate configuration and open connections

```bash
sudo nginx -t
sudo nginx -s reload
```

Open a connection to Nginx:

```bash
nc -v 127.0.0.1 19000
```

Expect the first line to indicate `backend=A` or `backend=B`. Send several strings; the selected backend echoes them back over the same connection.

Open several new terminals/clients to create new TCP connections. With equal weights, new connections distribute relatively evenly under weighted round-robin; a small sample size may not split strictly 50/50.

### 14.5. Observe that a connection stays on the same backend

In one terminal, keep the `nc` connection open. Send multiple lines and observe the initial backend label. All data on that connection keeps relaying to the same backend.

Open a second terminal and create a new connection. Nginx may choose the other backend. This demonstrates that upstream selection happens when creating the session, not per line of data.

### 14.6. Reproduce backend failure and failover

Stop one of the two Python backends (e.g., backend A) using Ctrl+C. Open a new connection to Nginx:

```bash
nc -v 127.0.0.1 19000
```

If Nginx picks A first, connecting to A fails; with `proxy_next_upstream on`, Nginx can try B within the tries/timeout bounds. A's passive failure counter also updates upon the failed connect.

Open repeated new connections during `fail_timeout` to observe peer A temporarily marked unavailable. Once A restarts, after the appropriate interval Nginx retries it and returns A to rotation once connects succeed.

Never use a pre-existing connected session to test failover: that session is already bound to the old backend. You must open a **new connection**.

### 14.7. Cross-check logs

Read the configured stream access log:

```bash
sudo tail -f /var/log/nginx/tcp-lab.log
```

Observe `upstream`, `connect_time`, `session_time`, and byte counts. Nginx's error log helps identify connection refused/timeouts. When backend A is stopped, new connections may show Nginx trying peer A then peer B, depending on selection order and passive state.

### 14.8. Try least_conn

Change the upstream to:

```nginx
upstream tcp_lab_pool {
    zone tcp_lab_pool 64k;
    least_conn;

    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}
```

Open one long-lived connection to Nginx and keep it open. New connections can go to the peer with fewer active connections. Close the held connection and test again.

Short-term outcomes depend on timing and worker counts; the goal is to observe active connection counting, not prove exact ratios over a few tries.

## 15. UDP Lab: Understanding Sessions and Datagrams

A simple UDP lab demonstrates the stream module forwarding datagrams across a session. Create `udp_echo.py`:

```python
import socket
import sys

label = sys.argv[1]
port = int(sys.argv[2])

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", port))

print(f"{label} listening on 127.0.0.1:{port}")

while True:
    data, address = sock.recvfrom(65535)
    response = f"backend={label} received=".encode() + data
    sock.sendto(response, address)
```

Run both backends:

```bash
python udp_echo.py A 19101
```

```bash
python udp_echo.py B 19102
```

Nginx configuration:

```nginx
stream {
    log_format udp_lab
        '$remote_addr protocol=$protocol status=$status '
        'session_time=$session_time upstream=$upstream_addr '
        'sent=$bytes_sent received=$bytes_received';

    access_log /var/log/nginx/udp-lab.log udp_lab;

    upstream udp_lab_pool {
        zone udp_lab_pool 64k;
        server 127.0.0.1:19101;
        server 127.0.0.1:19102;
    }

    server {
        listen 127.0.0.1:19100 udp;
        proxy_timeout 5s;
        proxy_pass udp_lab_pool;
    }
}
```

Load the config after running `nginx -t`. Send datagrams using an available UDP client tool:

```bash
printf 'hello-1' | nc -u -w 1 127.0.0.1 19100
printf 'hello-2' | nc -u -w 1 127.0.0.1 19100
```

`nc -u` behavior varies by implementation; some versions wait for responses, while others close sockets after timeout. Use a Python UDP client to send multiple datagrams from the same socket if you want to observe stable session behavior.

Example Python client:

```python
import socket
import time

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2)

for i in range(3):
    message = f"probe-{i}".encode()
    sock.sendto(message, ("127.0.0.1", 19100))
    try:
        data, address = sock.recvfrom(65535)
        print(data.decode())
    except socket.timeout:
        print("no response")
    time.sleep(0.2)

sock.close()
```

When the same client socket sends consecutive datagrams, replies can come from the same backend due to session binding. Closing the socket and re-running creates a new client endpoint, and the new session may bind to a different peer. This demonstrates session behavior, not a promise that every run alternates strictly A/B.

## 16. Common Mistakes When Configuring Stream Upstreams

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `unknown directive "stream"` | Binary lacks stream core module or dynamic module not loaded | Check `nginx -V`, module package, and `load_module` |
| Placing `stream` inside `http` errors | Wrong context | Place `stream` in main context alongside `http` |
| `upstream` not recognized inside stream | Upstream block placed in wrong context or wrong include | Place `upstream` inside `stream` |
| TCP listener open yet clients do not reach backend | Wrong `proxy_pass`, backend port, or firewall | Test connecting to backend from the Nginx host |
| All connections hit one backend | Existing connections held long, hash key, weights, or other peer unavailable | Open multiple new connections and check upstream logs |
| `least_conn` does not balance bytes evenly | Algorithm counts connections, not throughput | Measure active connections and traffic; pick suitable architecture |
| Peer marked down yet still holds current sessions | TCP sessions established earlier | Open new connections; stream does not migrate running sessions |
| `proxy_next_upstream` does not fail over after mid-stream reset | Retries apply only when upstream connect cannot be established | Design client/app reconnect and resume |
| `max_fails` does not remove sole peer | Group has only one server; parameter ignored | Add standby peer or use external monitoring |
| Passive health check misses outages with no traffic | No live connections generating signals | Use active probes/monitoring |
| Silent UDP backend not marked failed | UDP lacks TCP connect handshake; errors may silently drop | Use active UDP/application probes and metrics |
| Backup peer never chosen | Primaries not marked unavailable or incompatible algorithm | Check peer state and load-balancing algorithm |
| `backup` combined with `hash`/`random` errors | Incompatible features | Use round-robin/`least_conn` or another design |
| `max_conns` exceeded expectations | No `zone`, so limit applied per worker | Use a shared memory `zone` and calculate per instance |
| Workers disagree on peer state | Upstream runtime state not shared | Configure an appropriate `zone` |
| Backend DNS IP changes yet Nginx does not update | Missing `resolve`/`resolver`/`zone` or unsupported version | Verify version and runtime DNS config |
| UDP replies do not reach client | Backend silent, wrong `proxy_responses`, or timeout | Check session, response count, and network path |
| UDP session closes too early | Short `proxy_timeout` or mismatched response semantics | Adjust timeout and `proxy_responses` |
| Client TLS certificate error in passthrough | Backend TLS/cert invalid or Nginx routed to wrong peer | Verify backend certificate, SNI, and routing |
| Stream log missing per-request entries | Stream access log logs sessions, not HTTP requests | Inspect after session ends and verify log module config |
| `health_check` directive fails in OSS | Stream active health checks are an NGINX Plus feature | Use passive checks or external monitoring |
| Recovered backend immediately overloaded | Receives all new traffic right upon recovery | Use `slow_start` if supported by edition or phase ramp-up |

## 17. Production Deployment Checklist

1. **Check modules:** stream core and proxy/upstream modules are in the running binary.
2. **Use the right context:** `stream` alongside `http`; `upstream` inside `stream`.
3. **Know the balancing unit:** TCP connection or UDP session; never assume per-request/datagram balancing.
4. **Pick the algorithm:** round-robin, `least_conn`, `hash consistent`, or `random` matching duration and affinity needs.
5. **Design peers:** weights, `backup`, `down`, `max_conns`, and DNS/socket addresses.
6. **Share state:** use `zone` when shared runtime state across workers or global connection limits are required.
7. **Design passive detection:** `max_fails`/`fail_timeout`; remember the single-server group rule.
8. **Bound failover:** `proxy_next_upstream`, tries, timeout, and connect timeout.
9. **Do not expect session migration:** already-established connections cannot jump to another backend mid-stream.
10. **Distinguish active/passive health:** active stream health checks require NGINX Plus; design protocol-appropriate probes.
11. **Handle UDP separately:** session binding, `proxy_requests`, `proxy_responses`, timeouts, and lack of handshake.
12. **Secure TLS:** if stream terminates TLS or opens upstream TLS, configure certs/SNI/verification per trust boundaries.
13. **Preserve client info:** if using PROXY protocol, enable consistently on both Nginx and backend; never send to unsupported backends.
14. **Set protocol-matched timeouts:** connect timeout, proxy timeout, half-close, and TCP keepalive mean different things.
15. **Observe sessions:** log upstream address, connect time, session time, bytes, and error logs.
16. **Test failures:** stopped backend, network drop, DNS IP change, UDP drop, backend recovery, and client reconnect.
17. **Assess capacity:** active connections, workers, file descriptors, backend limits, and session durations.
18. **Validate before reload:** `nginx -t` and `nginx -T`; deploy to staging before production.

## 18. Practice Exercises with Answers

**Q1.** Can `stream` and `http` be nested inside each other?

**Answer:** No. They are sibling top-level contexts. Stream proxy handles TCP/UDP sessions; HTTP proxy handles HTTP requests.

**Q2.** What algorithm does a stream upstream use by default?

**Answer:** Weighted round-robin. Each server's default weight is 1.

**Q3.** For a TCP stream, does Nginx pick a backend per TCP packet or per connection?

**Answer:** It picks a peer when creating the upstream connection for the client session; subsequent byte streams continue to that peer.

**Q4.** Does `least_conn` choose backends based on active bytes transferred?

**Answer:** No. It considers active connection count and weight; it does not directly measure throughput or CPU.

**Q5.** Does `hash $remote_addr consistent` ensure session state stays synchronized across backends?

**Answer:** No. It only maps keys to peers and reduces remaps on membership changes; replication/session storage is the application's responsibility.

**Q6.** Does `max_fails=2 fail_timeout=10s` mean a server stays permanently disabled after two lifetime errors?

**Answer:** No. It tracks two failures within the `fail_timeout` window and marks the peer unavailable for that duration; afterward it may be retried.

**Q7.** Why cannot a single-peer upstream group rely on `max_fails` to eject that peer?

**Answer:** Nginx ignores `max_fails`/`fail_timeout` when a group has only one server; there is no other peer to fail over to.

**Q8.** Does Nginx OSS include built-in periodic active stream health checks?

**Answer:** No. The stream active health check module is an NGINX Plus feature; OSS provides passive failure detection and can pair with external monitors.

**Q9.** A TCP backend accepted a connection and then reset after receiving partial data. Can Nginx move the remaining session to peer B?

**Answer:** No. Stream failover applies only when the upstream connection cannot be established; once relay starts, the session errors and the client must reconnect per protocol.

**Q10.** What do `proxy_next_upstream_tries 2` and `proxy_next_upstream_timeout 3s` solve?

**Answer:** They limit the number of peer attempts and total time spent trying next peers when an upstream connection cannot be established.

**Q11.** A UDP client sends five datagrams from the same endpoint. Must Nginx send each datagram to a different backend?

**Answer:** No. Nginx creates a UDP session/binding and can keep datagrams of that session on the selected peer; the binding changes only per session lifecycle and settings like `proxy_requests`.

**Q12.** Does `proxy_timeout 30s` cap total TCP session duration at 30 seconds?

**Answer:** No. It caps the interval between successive read/write operations; a session can last longer if data keeps flowing.

**Q13.** Is `proxy_responses 1` suitable for every UDP service?

**Answer:** No. It assumes one expected response datagram per corresponding semantics. Multi-response, zero-response, or streaming UDP protocols need different settings.

**Q14.** Will `max_conns=100` without `zone` across four workers cap total peer connections at 100?

**Answer:** Not necessarily. Without a shared memory zone, the limit applies per worker; the total can be higher. Use `zone` when shared state is needed.

**Q15.** Can `backup` be combined with `hash consistent`?

**Answer:** No, per documented stream upstream limits; `backup` is incompatible with `hash`/`random`. Pick a compatible algorithm.

**Q16.** Does a successful TCP connect health check prove database queries work?

**Answer:** No. It only proves a TCP connection can be established; protocol/application probes or health endpoints are needed to test business readiness.

## 19. Operational Takeaways

Upstream groups in stream have three distinct duties:

```text
1. Load balancing
   Select a peer for a TCP connection or UDP session.

2. Failure detection
   Observe connect errors/timeouts (passive) or periodic probes
   if supported by edition/module (active).

3. Failover
   Try another peer when an upstream connection cannot be established;
   never move an already-running TCP stream to a new peer.
```

Understanding this boundary sets accurate expectations. Nginx stream is an efficient connection forwarder, yet does not understand the internal state of databases, message brokers, or custom protocols. To recover in-flight transactions or streams, applications need their own reconnect, resume, idempotency, and state-sync mechanisms.

**Conclusion:** `ngx_stream_upstream_module` groups backends and selects peers for TCP connections or UDP sessions; weighted round-robin, `least_conn`, `hash`, and `random` serve different distribution criteria. `max_fails`/`fail_timeout` provide passive failure detection in Nginx OSS, while active stream health checks are an NGINX Plus feature. `proxy_next_upstream` can try another peer when an upstream connection cannot be established, yet cannot migrate an already-started TCP stream. For UDP, understand session binding and dedicated timeouts, and pair them with application probes and metrics to assess true health.

## References

- [Nginx — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [Nginx — ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html)
- [Nginx — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [Nginx — ngx_stream_upstream_hc_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_hc_module.html)
- [Nginx — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [Nginx — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html)
- [Nginx — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
