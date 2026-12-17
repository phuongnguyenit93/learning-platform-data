# Forwarding TCP Connections to a Single Upstream

## 1. How Can Nginx Proxy TCP Outside HTTP?

Nginx is widely known as a web server and HTTP reverse proxy. Beyond HTTP, Nginx also includes the **Stream module** to forward TCP (and UDP) streams at the transport layer. When acting as a TCP proxy, Nginx accepts a TCP connection from a client, opens another TCP connection to an upstream, and relays data bidirectionally between the two sockets.

Suppose an internal TCP application runs on port 9101. Instead of connecting directly to the application, the client goes through Nginx on port 9100:

```mermaid
flowchart LR
    C["TCP client"]
    N["Nginx Stream<br/>TCP proxy :9100"]
    B["TCP upstream<br/>127.0.0.1:9101"]
    C <-->|"TCP connection A"| N
    N <-->|"TCP connection B"| B
```

Nginx creates **two independent TCP sessions**:

- Session A: client ↔ Nginx.
- Session B: Nginx ↔ backend.

Nginx relays bytes received from one side to the other. The backend sees the TCP connection arriving from Nginx (Nginx's source address) unless a separate mechanism is used to pass original client details.

This lesson belongs to the **TCP/UDP Proxy** chapter of the **NETWORK_PROXY_NGINX** module. The module covers practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

**Learning objectives:** understand the Stream context and module requirements, configure a TCP listener and a single upstream, verify the bidirectional data path, choose suitable timeouts/keepalive settings, recognize limits regarding HTTP headers and client IP, and diagnose failures across both hops.

## 2. How Does a TCP Proxy Differ from an HTTP Reverse Proxy?

| Characteristic | HTTP reverse proxy (`http`) | TCP proxy (`stream`) |
| --- | --- | --- |
| Processing layer | HTTP application layer | TCP transport stream |
| Primary configuration | `http { server { location { ... }}}` | `stream { server { ... }}` |
| Routing | Host, URI, method, headers, cookies | Listener IP/port; can use metadata such as TLS SNI with the right module |
| Data handling | Nginx parses HTTP requests/responses | Nginx relays a byte stream without parsing arbitrary application protocols |
| HTTP headers | Can read/modify `Host`, `X-Forwarded-*` | Does not understand or add HTTP headers |
| TLS | Can terminate HTTPS or proxy HTTPS | Can passthrough TLS; or terminate/initiate TLS with the Stream SSL module |
| Protocols | HTTP/1.1, HTTP/2, WebSocket, gRPC via corresponding modules | PostgreSQL wire protocol, SMTP, SSH, TLS ciphertext, and other TCP protocols |
| URL-based caching | Can use HTTP proxy cache | No HTTP URL/cache semantics in TCP stream proxy |

**Key takeaway:** A TCP proxy does not know what `GET /api`, a cookie, or a JSON message is. If the inner payload is HTTPS, Nginx stream by default can forward the TLS bytes without decrypting; if the payload is a database protocol, Nginx does not understand SQL statements.

Do not place `location`, `proxy_set_header`, `proxy_cache`, or `proxy_http_version` inside `stream {}`. Those directives belong to the HTTP module. Conversely, Stream's `proxy_timeout` is not HTTP proxy's `proxy_read_timeout`.

## 3. Stream Module: Checking Whether Nginx Supports TCP Proxying

The Stream core module has existed since Nginx 1.9.0, yet **it is not built by default in every binary**. When compiling Nginx from source, the module is enabled with `--with-stream`; some distributions supply it as a separate dynamic module.

Check the current build:

```bash
nginx -V 2>&1
```

In the output, look for `--with-stream` or the corresponding dynamic module configuration. `nginx -V` reports the binary's configure arguments; for dynamic modules, also check `load_module` and installed module files.

If your distribution provides Stream as a dynamic module, declare `load_module` in the **main context**, before other configuration blocks. The path below is illustrative; the actual path varies by package/OS:

```nginx
# Main context, placed before http {} and stream {}.
load_module modules/ngx_stream_module.so;
```

If the module is statically built or automatically loaded by the package, do not add a duplicate `load_module`. If `nginx -t` reports `unknown directive "stream"`, inspect the module/package instead of placing `stream {}` inside `http {}`.

### Distinguishing the Stream module from the HTTP module

An Nginx binary can support HTTP without supporting Stream. Having `proxy_pass` work inside `http {}` does not prove `stream {}` works too.

- `ngx_stream_core_module`: provides `stream`, `server`, `listen`, and TCP/UDP configuration.
- `ngx_stream_proxy_module`: provides `proxy_pass`, `proxy_connect_timeout`, `proxy_timeout`, and stream proxy directives.
- `ngx_stream_ssl_module`: provides TLS termination and TLS to upstreams in Stream.
- `ngx_stream_ssl_preread_module`: reads ClientHello metadata such as SNI/ALPN without terminating TLS; it is a separate module and not built by default.

## 4. Placement of `stream {}` and Minimal Configuration Structure

`stream {}` is a **main context block**, at the same level as `http {}` and `events {}`. Do not place it inside `http {}` or an HTTP `server {}`.

Skeleton example:

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_backend;
    }
}

http {
    # Existing web/HTTP configuration.
}
```

On systems that already use `http {}` and include files, keep the proper context. Some packages support separate stream includes, such as `include /etc/nginx/stream-conf.d/*.conf;` placed **inside `stream {}`**. Only use an include path if the system's main configuration already declares it; do not assume every Nginx installation includes a `stream-conf.d` directory.

To inspect the effective configuration, `nginx -T` displays included files. The output may contain internal paths or sensitive values, so do not share it verbatim in public places.

## 5. Configuring a Single TCP Upstream

Basic example:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 0.0.0.0:9100;
        proxy_pass tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 5m;
    }
}
```

Explanation:

- `upstream tcp_backend`: declares a named upstream group; this lesson has only **one server** in the group.
- `server 127.0.0.1:9101`: TCP backend address.
- `listen 0.0.0.0:9100`: Nginx accepts connections on all IPv4 interfaces on port 9100. In a lab environment, you can bind `127.0.0.1` to allow connections only from the host itself.
- `proxy_pass tcp_backend`: forwards TCP connections to the declared upstream group.
- `proxy_connect_timeout 3s`: limits the time to establish the connection to the upstream.
- `proxy_timeout 5m`: limits the interval between successive read/write operations on the client or upstream connection; if no data passes within that period, the session is closed.

With a single upstream, you can write the address directly in `proxy_pass`:

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;
    }
}
```

Using a named upstream helps manage backends clearly or add peers later; direct `proxy_pass` suits small examples. In Stream, `proxy_pass` takes a host/IP and port or a UNIX-domain socket; it does not take a URL path like HTTP `proxy_pass`.

## 6. How Does One TCP Proxy Session Unfold?

Suppose a client connects to `Nginx:9100` and the backend listens on `127.0.0.1:9101`:

1. The kernel receives the client's TCP SYN and completes the TCP handshake with the Nginx listener.
2. An Nginx worker accepts the client socket.
3. Nginx selects the `tcp_backend` upstream.
4. Nginx opens **a new TCP connection** from Nginx's source address to the backend.
5. Once the upstream connection succeeds, Nginx relays data client → backend and backend → client.
6. When one side closes the connection, Nginx handles closing/half-close per configuration and socket state; finally the session ends and the stream log is written.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Nginx Stream
    participant B as TCP backend
    C->>N: TCP connect :9100
    N->>B: TCP connect :9101
    B-->>N: TCP connect established
    C->>N: Application bytes
    N->>B: Forward bytes
    B-->>N: Response bytes
    N-->>C: Forward response
    C-->>N: Close
    N-->>B: Close / propagate session end
```

This is a **TCP-layer proxy**, not pure NAT. Nginx creates a new connection, so the peer address observed by the backend is normally Nginx's address. It can also apply timeouts, buffers, connection limits, and session logging at the Stream layer.

## 7. TCP Listener: Bind Address, Port, and Reachability

The `listen` directive in Stream specifies the address/port where Nginx accepts connections:

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;
    }

    server {
        listen 192.0.2.10:9200;
        proxy_pass 192.0.2.20:9201;
    }
}
```

- `127.0.0.1:9100`: loopback only; suitable for labs or local services.
- `192.0.2.10:9200`: binds to a specific IPv4 interface.
- `0.0.0.0:9100` or `listen 9100;`: listens on matching IPv4 interfaces.
- `[::]:9100`: IPv6 wildcard listener; whether it accepts IPv4-mapped traffic depends on `ipv6only` and the OS.
- `unix:/run/service.sock`: UNIX-domain socket instead of a TCP network socket.

**Do not bind wildcards out of habit** if the service only needs internal access. A wildcard listener can inadvertently expose a TCP port on a public interface; firewalls, security groups, and network policies still need to be configured independently.

### TCP and UDP must be distinguished right at the listener

In Stream, `listen 9100;` defaults to TCP. To accept UDP, you must declare `listen 9100 udp;` and proxy via datagrams. This lesson configures only TCP; do not add the `udp` parameter to TCP examples.

A TCP listener does not automatically forward UDP on the same port. TCP is an ordered byte stream; UDP uses datagrams with message boundaries and different session semantics.

## 8. Timeouts, Buffers, and TCP Keepalive

TCP sessions can remain open for a long time without transmitting data. Stream proxy provides dedicated directives to manage timing and sockets.

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;

        proxy_connect_timeout 3s;
        proxy_timeout 5m;
        proxy_buffer_size 16k;
        proxy_socket_keepalive on;
    }
}
```

| Directive | Effect | Notes |
| --- | --- | --- |
| `proxy_connect_timeout` | Time to establish connection to upstream | Default 60 seconds; actual time depends on OS and typically cannot exceed 75 seconds |
| `proxy_timeout` | Time between successive read/write operations on client or upstream socket | Default 10 minutes; not total session lifetime |
| `proxy_buffer_size` | Buffer size used to read data from client and upstream | Default 16 KiB; only tune after measuring workload |
| `proxy_socket_keepalive` | Enables `SO_KEEPALIVE` on socket going to upstream | Default off; uses OS TCP keepalive settings when enabled |

**Timeout is not synonymous with application-layer idle timeout.** `proxy_timeout 5m` closes a session when no read/write activity occurs within that period. A protocol with periodic heartbeats or pings can keep the session alive; if heartbeats are too infrequent, Nginx may close the session before the application detects a dead peer.

TCP keepalive is a kernel probe mechanism to detect some unresponsive peer connections. It does not replace business heartbeats, does not guarantee instant disconnect detection, and probe timing depends on OS/socket options. You can configure `so_keepalive` on the listener to affect the client-facing socket, while `proxy_socket_keepalive` affects the upstream-facing socket.

### Choosing timeouts by protocol

- Database connection pools can hold idle connections for a long time; Nginx timeouts must align with the pool and server.
- SSH or interactive protocols can have long periods of silence; choose timeouts per session policy.
- TCP tunnels transferring files must avoid timeouts shorter than legitimate transfer pauses.
- Services with built-in heartbeats must align heartbeat intervals across Nginx, load balancers, and firewalls.

Do not set huge timeouts just to "never disconnect." Hanging connections hold file descriptors, worker connection slots, socket memory, and backend resources.

## 9. Client Address at the Backend and PROXY Protocol

Because Nginx opens a new TCP connection to the upstream, the backend normally sees **Nginx's source IP**, not the original client IP.

```text
Client 198.51.100.25:53000
       |
       | TCP
       v
Nginx 10.0.0.5:9100
       |
       | new TCP connection
       v
Backend 10.0.1.20:9101

Backend sees peer as 10.0.0.5
```

If the backend needs the original IP/port, **PROXY protocol** can be used. This is a metadata header at the start of the TCP connection, not an HTTP header, and is not supported by every application automatically.

### Nginx receiving PROXY protocol from a load balancer

```nginx
stream {
    server {
        # Only accept connections from an LB that sends PROXY protocol.
        listen 10.0.0.5:9100 proxy_protocol;
        proxy_pass 127.0.0.1:9101;
    }
}
```

When a listener enables `proxy_protocol`, the immediate peer must send a valid PROXY protocol header before application data. Ordinary TCP clients connecting to this listener may fail to parse and be closed. Only enable it when the ingress really is a load balancer/proxy sending PROXY protocol.

Nginx provides `$proxy_protocol_addr` and `$proxy_protocol_port` when the listener enables PROXY protocol. Those values are metadata supplied by the upstream proxy; trust them only when the listener is protected so **only trusted proxies** can connect.

If you want to replace `$remote_addr`/`$remote_port` with the address from the PROXY header, you need `ngx_stream_realip_module` and `set_real_ip_from` for trusted proxies. This module is not built by default; verify the binary or package before using it. If you only need to log the forwarded address, you can log `$proxy_protocol_addr` directly without altering the socket's peer address.

### Nginx sending PROXY protocol to a backend

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;
        proxy_protocol on;
    }
}
```

`proxy_protocol on` instructs Nginx to send PROXY protocol version 1 to the backend before payload bytes. The backend must support and be configured to read this header. If the backend expects the application protocol right from the first byte, the PROXY header will break the protocol handshake.

Nginx supports receiving PROXY protocol v1/v2 depending on version; sending v2 has its own version milestone. When configuring multiple products, verify both sides use the same version and semantics. Do not enable PROXY protocol on one side and assume the other side auto-detects it.

**PROXY protocol is not authentication.** It carries connection information; anyone able to reach the listener and forge a header can claim a different source IP unless protected by network ACLs or an authentication layer.

## 10. TLS Passthrough: Forwarding Intact TLS to the Backend

A common TCP proxy use case is forwarding HTTPS/TLS to an application server so **the backend terminates TLS itself**. Nginx Stream simply relays the TLS bytes over TCP:

```mermaid
flowchart LR
    C["TLS client"]
    N["Nginx Stream<br/>TCP passthrough"]
    B["Backend TLS endpoint"]
    C -->|"TLS handshake + encrypted records"| N
    N -->|"forward bytes intact"| B
```

Basic configuration:

```nginx
stream {
    server {
        listen 443;
        proxy_pass 10.0.1.20:443;
        proxy_connect_timeout 3s;
        proxy_timeout 10m;
    }
}
```

- `listen 443` is a TCP listener; without `ssl`, Stream does not terminate TLS on the listener.
- `proxy_pass 10.0.1.20:443` forwards TCP bytes to the TLS backend server.
- The backend presents the certificate and holds the TLS private key.
- The client verifies the backend's certificate just like a normal TLS connection.
- Nginx cannot read the HTTP path, cookies, headers, or encrypted content.

If you need to choose a backend by TLS hostname while still not decrypting content, `ssl_preread` can read SNI from ClientHello. That module only inspects ClientHello metadata; it **does not validate hostnames and does not decrypt TLS**. With a single upstream, SNI preread is not needed for forwarding.

### TLS passthrough vs. TLS termination

| Criterion | TCP passthrough | TLS termination at Nginx Stream |
| --- | --- | --- |
| Listener | `listen 443;` | `listen 443 ssl;` |
| Server certificate/private key | Held by backend | Held by Nginx |
| Nginx reads payload after TLS | No | Sees decrypted data at the stream layer |
| Backend receives | Intact TLS bytes | Plaintext data after TLS, unless upstream TLS is enabled |
| HTTP routing by URI | No | Also no; Stream still does not parse HTTP |
| Client → backend TLS | Single TLS session | Nginx terminates the outer session; backend may receive plaintext or a separate TLS session |

Do not confuse TLS passthrough with an HTTPS HTTP reverse proxy. When Nginx Stream only forwards TLS bytes, it cannot apply `location /api/` or alter HTTP headers.

## 11. Separate TLS from Nginx to Upstream (Re-encryption)

A stream proxy can also terminate TLS at Nginx and then establish **a new TLS connection** to the backend. The Stream SSL module is required:

```nginx
stream {
    server {
        listen 443 ssl;

        ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/server.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_pass 10.0.1.20:9443;

        proxy_ssl on;
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/pki/backend-ca.pem;
    }
}
```

Nginx now maintains two separate TLS sessions:

1. The client verifies the certificate presented by Nginx; Nginx uses its own private key as the TLS server.
2. Nginx acts as a TLS client to the backend, verifying the backend certificate against the configured CA and server name.

**`proxy_ssl_verify` is off by default** in Stream proxy. Turning on `proxy_ssl on` only enables TLS to the upstream; you also need `proxy_ssl_verify on`, a trusted CA, and an appropriate SNI/name to verify the backend. Omitting verification means Nginx encrypts traffic without verifying it is talking to the right backend server.

The example above is a TCP stream TLS proxy, not an HTTP proxy. Even if the decrypted data happens to be HTTP, Nginx Stream still does not parse URIs or headers. If L7 routing/caching/auth is needed, use an HTTP reverse proxy.

## 12. SNI Preread: Reading ClientHello Without Terminating TLS

When multiple TLS hostnames share the same IP/port, Stream can use `ngx_stream_ssl_preread_module` to read SNI from ClientHello and choose an upstream. This is an extended capability; the example below illustrates the mechanism, whereas a single-upstream setup can use a fixed `proxy_pass`.

```nginx
stream {
    map $ssl_preread_server_name $tls_target {
        app.example.test  10.0.1.20:443;
        api.example.test  10.0.1.30:443;
        default           10.0.1.40:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_target;
    }
}
```

The SSL preread module is not built by default; it requires `--with-stream_ssl_preread_module` or the corresponding dynamic module. Check your binary and modules before using it.

SNI is a value **sent by the client in ClientHello**. Nginx can use it as a routing signal, but it does not prove the client owns or is authorized for that hostname. Do not use SNI for authorization or pass untrusted values into filenames/paths. Clients that omit SNI fall into the `default` branch.

## 13. Access Control and Protecting TCP Listeners

A TCP proxy exposes a network port that may front a database, SSH, or internal protocol. Restrict access paths:

- Bind only the necessary interface address rather than wildcard when possible.
- Use firewalls/security groups to allow only approved client sources or load balancers.
- If the listener accepts PROXY protocol, permit only trusted load balancers to connect.
- If the protocol supports TLS, use appropriate passthrough or TLS termination; never assume a private network is always safe.
- Manage timeouts, connection limits, and rate limits according to Stream module/OS capabilities.
- Do not expose database/admin ports publicly just because Nginx can proxy TCP.

The Stream access module (built with Stream unless explicitly disabled at build time) can enforce IP-based allow/deny rules:

```nginx
stream {
    server {
        listen 10.0.0.5:9100;
        allow 10.0.2.0/24;
        deny all;
        proxy_pass 10.0.1.20:9101;
    }
}
```

These directives filter by the source address Nginx sees. If an LB sits in front, that address may be the LB rather than the real client. When using PROXY protocol, distinguish the socket peer address from the client metadata passed by the proxy and protect the ingress accordingly.

Do not use HTTP headers like `X-Forwarded-For` in Stream TCP; Stream does not parse HTTP headers. Even if the payload happens to carry HTTP, you still need the HTTP module to inspect headers structurally.

## 14. Logging and Observing TCP Sessions

HTTP access logs and Stream access logs are configured separately. In Stream, Nginx can log metadata about a **TCP session**, such as client address, protocol, byte counts, and session duration.

```nginx
stream {
    log_format tcp_session
        '$remote_addr [$time_local] $protocol $status '
        'sent=$bytes_sent received=$bytes_received '
        'duration=$session_time upstream=$upstream_addr';

    access_log /var/log/nginx/tcp-access.log tcp_session;
    error_log  /var/log/nginx/tcp-error.log info;

    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 5m;
    }
}
```

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Address of the peer connecting directly to the Nginx listener |
| `$protocol` | Transport protocol, in this lesson TCP |
| `$status` | Stream session processing outcome |
| `$bytes_sent` | Bytes sent by Nginx back to the client |
| `$bytes_received` | Bytes received by Nginx from the client |
| `$session_time` | Session duration in seconds |
| `$upstream_addr` | Selected upstream address |

If the listener receives PROXY protocol, you can also log `$proxy_protocol_addr` to record the client address passed by the LB. Understand the difference between the direct peer and the address in the PROXY header.

**Stream access logs are normally written when a session ends**, not each time a chunk of data is forwarded. A TCP tunnel lasting hours may produce only one log record upon closing. For real-time visibility, combine OS metrics, monitoring, and application/backend event logs.

Do not arbitrarily log TCP payloads. They may contain passwords, transaction data, or sensitive details; access logs should focus on session metadata and sizes/durations.

## 15. Single Upstream: Connection Failures and Health Behavior

This lesson configures **a single upstream peer**. If the backend stops listening, Nginx has no alternative peer to fail over to. Clients can still be accepted at the Nginx listener, yet the upstream connection will fail.

Example:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
```

If the backend stops:

- Clients can still complete the TCP handshake with the Nginx listener.
- Nginx attempts to connect to `127.0.0.1:9101`.
- If the backend refuses or does not respond, the proxy session fails.
- The stream log may record status 502 when the upstream cannot be selected or connected.
- Once the backend recovers, new connections can succeed; previously failed sessions do not revive themselves.

### Passive failure parameters and single-peer limitation

Stream upstream supports `max_fails` and `fail_timeout` to mark a peer unavailable after a configured number of failed connection attempts within a time window. However, Nginx documentation specifies that **if an upstream group has only a single server, `max_fails` and `fail_timeout` are ignored; that server is never marked unavailable**.

Therefore, in this lesson, when the sole backend goes down, Nginx still attempts to connect to the same peer on new sessions and each connection attempt may fail. Those two parameters do not create failover or temporarily stop selecting the server in a single-peer configuration.

With multi-peer upstreams, passive failure detection helps Nginx avoid a failing peer during `fail_timeout` and try another peer. That is failure detection driven by live traffic, not independent periodic probing.

Periodic active health checks for Stream upstreams are provided by the `ngx_stream_upstream_hc_module` in NGINX Plus. Do not copy the `health_check` directive into OSS configurations without verifying edition/module support.

## 16. Lab: Running a TCP Echo Backend and Proxying Through Nginx

This lab tests bidirectional TCP data using Node.js on the same host. Both backend and listener bind only to loopback to avoid opening test ports to external networks.

### Step 1 — Create the TCP echo server

Create `tcp-echo.js`:

```javascript
const net = require("node:net");

const server = net.createServer((socket) => {
  console.log("Client connected:", socket.remoteAddress, socket.remotePort);
  socket.setNoDelay(true);
  socket.write("TCP echo ready\r\n");

  socket.on("data", (chunk) => {
    console.log("Received:", chunk.toString("utf8"));
    socket.write(chunk);
  });

  socket.on("end", () => {
    console.log("Client ended its write side");
  });

  socket.on("close", () => {
    console.log("Connection closed");
  });

  socket.on("error", (error) => {
    console.error("Socket error:", error.message);
  });
});

server.listen(9101, "127.0.0.1", () => {
  console.log("TCP echo backend listening on 127.0.0.1:9101");
});
```

Run the backend in a separate terminal:

```bash
node tcp-echo.js
```

The backend prints a message when a client connects and echoes back received bytes.

### Step 2 — Configure the Stream proxy

If Nginx does not yet have a Stream context, add a `stream` block in the **main context**, alongside `events` and `http`. If `stream` already exists, add `upstream` and `server` to the existing block.

```nginx
stream {
    upstream tcp_echo_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_echo_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
```

Make sure no other process or HTTP listener occupies `127.0.0.1:9100`. Do not nest the `stream` block inside `http`.

### Step 3 — Validate and reload Nginx

```bash
sudo nginx -t
sudo nginx -T
```

Reload via the service manager only when the configuration is valid:

```bash
sudo systemctl reload nginx
```

If Nginx does not use systemd, reload using your running package/container mechanism. `nginx -T` can display all included configs; do not share the output publicly if it contains sensitive values.

### Step 4 — Test the TCP connection through the proxy

Create `tcp-client.js`:

```javascript
const net = require("node:net");

const socket = net.createConnection({
  host: "127.0.0.1",
  port: 9100
});

socket.setEncoding("utf8");

socket.on("connect", () => {
  console.log("Connected to Nginx TCP proxy");
  socket.write("hello through nginx\n");
});

socket.on("data", (data) => {
  console.log("Received:", JSON.stringify(data));
  if (data.includes("hello through nginx")) {
    socket.end();
  }
});

socket.on("end", () => {
  console.log("Server ended the connection");
});

socket.on("error", (error) => {
  console.error("TCP client error:", error.message);
});
```

Run:

```bash
node tcp-client.js
```

Expected output includes the `TCP echo ready` banner and the echoed string `hello through nginx`. The backend terminal also logs the received data. The client connected to Nginx port 9100, and Nginx opened a separate connection to backend port 9101.

### Step 5 — Compare direct connection vs. connection via Nginx

Change the client port to `9101` to test the backend directly, then switch it back to `9100` to test via the proxy. Comparing both tests isolates backend issues from Stream configuration errors.

If `nc` is available:

```bash
nc -v 127.0.0.1 9100
```

Type a line of text and observe the echo. On Windows, you can use the Node.js client above; `Test-NetConnection 127.0.0.1 -Port 9100` only checks TCP reachability, not echo content.

### Step 6 — Test with the upstream stopped

Stop the Node echo server while keeping Nginx running. Run the client again:

```bash
node tcp-client.js
```

The connection to the Nginx listener may be accepted before Nginx discovers the upstream is unavailable. The client will see an error or closed connection depending on timing; the error log and Stream access log help pinpoint the failure at upstream connect. Restart the Node server and retry to confirm the proxy path recovers for new sessions.

**End of lab:** stop the client/backend, remove the lab configuration from Nginx if no longer needed, and run `nginx -t` after reverting. Do not leave non-loopback test listeners open on shared hosts.

## 17. Hop-by-Hop TCP Proxy Troubleshooting

| Symptom | Possible cause | Verification method |
| --- | --- | --- |
| `unknown directive "stream"` | Stream module missing from binary or dynamic module not loaded | `nginx -V`, `load_module`, module package |
| `nginx -t` reports context error | `stream` placed inside `http`, or directive in wrong context | `stream {}` in main context; check placement of `map`/`upstream`/`server` |
| `bind() ... address already in use` | Port already used by another process/listener | `ss -lntp`, change lab port or free the intended service listener |
| Client cannot connect to listener | Wrong bind IP/interface, firewall, or Nginx not reloaded | `ss -lntp`, firewall/security group, service status |
| Client connects to Nginx but upstream refuses | Backend not running, wrong IP/port, or loopback in different namespace | `ss -lntp` on backend, test connectivity from Nginx host/container |
| `upstream timed out` | Upstream did not finish connect or stream session silent too long | Distinguish `proxy_connect_timeout` vs. `proxy_timeout`; inspect error log |
| Session closes after idle period | `proxy_timeout` expired between reads/writes | Check protocol heartbeat and timeouts across all proxies/firewalls |
| Backend sees peer as Nginx IP | Normal behavior of a two-TCP-connection proxy | Use PROXY protocol if backend supports it and trust boundary is protected |
| Backend reports malformed protocol | PROXY protocol sent but backend does not parse it, or version mismatch | Disable `proxy_protocol on` or configure backend for matching version |
| TLS client reports handshake error | Backend lacks TLS, wrong port, or passthrough/termination confused | Identify TLS endpoint; test `openssl s_client` against right port |
| Upstream TLS verify fails | Wrong CA, hostname/SNI, chain, or expiry | `proxy_ssl_name`, `proxy_ssl_trusted_certificate`, `proxy_ssl_verify on` |
| `ssl_preread` reports unknown directive | SSL preread module not built/loaded | `nginx -V`, module package and `--with-stream_ssl_preread_module` |
| No access log immediately after connect | Stream logs are typically written when the session closes | Close client and recheck log; use metrics for real-time tracking |
| Status 502 in Stream log | Upstream could not be selected or connected | Check backend availability and upstream address |
| Backend receives bytes but responds wrong | Nginx relays TCP bytes without understanding the application protocol | Compare payload/protocol version and test backend directly |

### Distinguishing timeouts

- `proxy_connect_timeout` applies only while Nginx establishes the connection to the upstream.
- `proxy_timeout` applies to the interval between successive read/write operations on the client or upstream connection.
- Application timeouts, TCP keepalive, firewalls, NAT, and load balancers are separate mechanisms; a session can be closed by any layer.

Do not raise every timeout to hours when facing a connection error. If the backend port is closed, raising `proxy_timeout` will not make the upstream connection succeed.

### Quick verification commands

```bash
# TCP listeners and owning processes
ss -lntp

# Check backend from the Nginx host
nc -vz 127.0.0.1 9101

# View active TCP sessions
ss -tan

# Check configuration and effective configuration
nginx -t
nginx -T
```

`nc -vz` only checks TCP connectivity, not the application protocol or TLS. For TLS backends, use `openssl s_client` with the appropriate SNI/CA. For binary protocols, use a dedicated client to verify the actual handshake.

## 18. Self-Check Exercises and Suggested Answers

**Exercise 1.** Nginx Stream listens for TCP on port 9100 and proxies to backend 9101. How many independent TCP connections exist?

*Hint:* Two connections: client → Nginx and Nginx → backend.

**Exercise 2.** The backend sees Nginx's IP as the remote address. Is this a configuration error?

*Hint:* No. Nginx initiates a new connection. If the backend needs the original IP, consider PROXY protocol and compatible backend configuration.

**Exercise 3.** Why cannot `location /api/` be placed inside `stream {}`?

*Hint:* A stream proxy forwards TCP bytes and does not parse HTTP URIs. Use the HTTP module when path/header routing is needed.

**Exercise 4.** Does `proxy_timeout 5m` mean every TCP connection closes after exactly 5 minutes?

*Hint:* No. It is the interval between successive read/write operations; data transfer activity resets this interval.

**Exercise 5.** How does `proxy_connect_timeout` differ from `proxy_timeout`?

*Hint:* One limits the time to establish the upstream connection; the other limits the idle interval between read/write operations within a session.

**Exercise 6.** The backend does not support PROXY protocol, yet Nginx enables `proxy_protocol on`. What can happen?

*Hint:* The backend receives metadata header bytes instead of expected protocol bytes and may fail the handshake or report malformed protocol.

**Exercise 7.** Does `listen 9100 proxy_protocol` allow ordinary TCP clients to connect?

*Hint:* The listener expects a PROXY protocol header from the upstream peer. Clients not sending the header may fail parsing; only enable when a trusted ingress sends this protocol.

**Exercise 8.** Does TLS passthrough allow Nginx to read `Host` or `/api/`?

*Hint:* No. Nginx only forwards TLS ciphertext; SNI preread can read ClientHello metadata but does not decrypt HTTP.

**Exercise 9.** Is `proxy_ssl on` enough to verify the backend certificate?

*Hint:* No. You also need `proxy_ssl_verify on`, a trusted CA, and an appropriate SNI/server name.

**Exercise 10.** A single upstream goes down. Will `max_fails=2 fail_timeout=10s` automatically route requests to another server?

*Hint:* There is no alternative peer, so failover cannot happen. Passive failure parameters do not create a standby backend.

**Exercise 11.** Why does the Stream access log not appear immediately after a TCP client connects?

*Hint:* Session logs are usually written when the session ends; a long tunnel may have no record until it closes.

**Exercise 12.** Can `X-Forwarded-For` pass the client IP through a TCP stream proxy?

*Hint:* Not in the way an HTTP proxy does. Stream does not parse or insert HTTP headers; use PROXY protocol if both sides support it.

## 19. Implementation Checklist and Conclusion

- [ ] Verified the Nginx binary/package includes the Stream module; checked `nginx -V` and dynamic modules if needed.
- [ ] Placed `stream {}` in the main context, not nested inside `http {}`.
- [ ] Chose the right listener IP/port; avoided wildcard binds if only internal access is needed.
- [ ] Declared a single upstream properly and verified the backend actually listens on the chosen address/port.
- [ ] Used `proxy_connect_timeout` for the connect phase and `proxy_timeout` for the idle gap between I/O operations.
- [ ] Tuned buffers/socket keepalive only after measuring; did not adjust buffers blindly.
- [ ] Understood the backend sees Nginx's source IP by default; used PROXY protocol only when both sides support it.
- [ ] If passing through TLS, let the backend hold certificates/private keys and did not expect Nginx to read HTTP.
- [ ] If terminating/re-encrypting TLS in Stream, protected the server key and enabled upstream certificate verification with CA/SNI.
- [ ] If using SNI preread, confirmed the separate module is built/loaded and did not treat SNI as authentication.
- [ ] Restricted the listener with firewalls/security groups and allow/deny per the trust boundary.
- [ ] Configured Stream access/error logs, protected logs, and understood records normally appear when sessions close.
- [ ] Tested with a TCP echo client, simulated backend down, inspected error logs, and tested direct connectivity.
- [ ] Ran `nginx -t` before reload; verified the new listener and prepared a rollback plan.

**Conclusion:** An Nginx Stream TCP proxy accepts a TCP connection from a client, opens a separate TCP connection to the upstream, and relays bytes bidirectionally between them. The core configuration is `stream { server { listen ...; proxy_pass ...; }}`; key boundaries include the Stream module, listener address, upstream reachability, `proxy_connect_timeout`, and `proxy_timeout`. Because the proxy creates a new connection, the backend normally sees Nginx's address; PROXY protocol can pass client metadata when both sides support it and the listener is protected. For TLS, decide clearly between passthrough and termination/re-encryption. Understanding this TCP boundary helps you pick the right module, avoid misapplying HTTP directives, and diagnose faults accurately at each hop.

### Official References

- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): `stream` context, `listen`, worker connections, and Stream variables.
- [NGINX — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): `proxy_pass`, timeouts, buffers, PROXY protocol, and TLS to upstreams.
- [NGINX — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html): TLS termination in Stream.
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html): reading SNI/ALPN from ClientHello without terminating TLS.
- [NGINX — ngx_stream_access_module](https://nginx.org/en/docs/stream/ngx_stream_access_module.html): allow/deny by source address.
- [NGINX — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): Stream access log and log format.
- [NGINX — ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html): upstream peers and passive failure parameters.
- [NGINX — ngx_stream_upstream_hc_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_hc_module.html): NGINX Plus active health checks for Stream upstreams.
- [NGINX — ngx_stream_realip_module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html): trusting PROXY protocol from source proxies and replacing effective client addresses.
- [HAProxy — The PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): PROXY protocol connection metadata format.
