# Timeouts, Connection Limits, and TCP/UDP Session Lifecycle

## 1. Problem: Keeping Proxy Sessions Open Long Enough Without Holding Resources Forever

In the **NETWORK_PROXY_NGINX** module, Nginx does more than forward HTTP and gRPC. With the **stream module**, Nginx can also act as a TCP and UDP proxy for services such as DNS, database proxies, syslog, MQTT, game servers, internal services, and custom binary protocols.

A TCP/UDP session through Nginx has a different lifecycle and timeout behavior from an HTTP request:

```text
                 TCP / UDP client
                       |
                       | TCP connection or UDP datagram
                       v
                +-------------+
                |    NGINX    |
                | stream      |
                | proxy       |
                +-------------+
                       |
                       | upstream connection
                       v
                +-------------+
                |   backend   |
                +-------------+
```

Nginx must decide:

- How long to wait when connecting to an upstream?
- How long may a session stay silent before closing?
- How many concurrent sessions may a single client hold?
- For UDP, how many client datagrams and how many response datagrams make up a session?
- When one TCP side closes its sending direction, can the other side continue sending data?
- When a backend or client disappears, how do you observe and release resources?

If timeouts are too short, valid sessions can be dropped while the application is waiting or transferring data. If timeouts are too long, idle connections can hold file descriptors, sockets, memory, and session state unnecessarily. If connection limits are too low, users behind NAT may be affected; if too high, one source can exhaust proxy capacity.

This lesson focuses on the TCP/UDP lifecycle in Nginx stream, timeout and session-limit directives, tuning values by protocol, and a lab observing active, idle, and closing sessions.

After this lesson, learners can:

1. Distinguish stream TCP proxies from stream UDP proxies and HTTP reverse proxies.
2. Explain **proxy_connect_timeout**, **proxy_timeout**, **proxy_send_timeout**, and how they differ from HTTP timeouts.
3. Distinguish TCP keepalive, application-layer heartbeats, and Nginx idle timeouts.
4. Understand TCP FIN, half-close, RST, and the lifecycle of a proxied session.
5. Understand UDP pseudo-sessions, **proxy_requests**, **proxy_responses**, and expiration timing.
6. Limit concurrent sessions with **limit_conn_zone** and **limit_conn**.
7. Configure TCP/UDP upstreams, log session durations, and diagnose faults.
8. Verify behaviors with TCP echo and UDP echo labs running on loopback.

## 2. How Does a Stream Proxy Differ from an HTTP Proxy?

### 2.1. HTTP proxy works with requests/responses

In an HTTP reverse proxy, Nginx understands HTTP structure: request line, headers, body, status, and concepts such as keepalive or HTTP/2 streams. Directives like **proxy_read_timeout** and **proxy_send_timeout** apply to the HTTP proxy module.

Example:

```nginx
location /api/ {
    proxy_pass http://app_pool;
    proxy_connect_timeout 2s;
    proxy_read_timeout 15s;
}
```

### 2.2. Stream proxy forwards TCP streams or UDP datagrams

In the stream context, Nginx does not parse application protocols inside payloads. It forwards data at the transport layer:

- TCP is a connection-oriented, ordered byte stream with retransmission.
- UDP consists of datagrams without a TCP handshake, where each datagram preserves message boundaries.
- Nginx can maintain one TCP connection to the client and one TCP connection to the upstream.
- For UDP, Nginx manages a **logical session** bound to the client endpoint and upstream socket, even though UDP has no transport connection in the TCP sense.

Stream configuration is placed in a **stream {}** block in the **main context**, at the same level as **http {}**:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 127.0.0.1:9000;
        proxy_pass tcp_backend;
    }
}
```

Do not put **stream {}** inside **http {}**. Include filenames and include locations depend on the OS Nginx packaging.

### 2.3. Confirm the stream module is available

The stream module can be statically built or supplied as a dynamic module. Check:

```bash
nginx -v
nginx -V
nginx -T
```

Look for **--with-stream** or **--with-stream=dynamic** in build details. If the module is dynamic, the config may need to load it using **load_module** in the main context, using the path from the installed package.

If Nginx reports unknown directive `stream` or rejects `proxy_pass` in the stream context, check modules and block placement. Never solve it by moving stream directives into `http`.

## 3. Lifecycle of a TCP Session Through Nginx

### 3.1. Two connections bridged through the proxy

When a client opens a TCP connection to Nginx, Nginx accepts the client socket and establishes a separate connection to the upstream:

```text
Client                 NGINX                      Upstream
  |                       |                           |
  |--- TCP connect ------>|                           |
  |                       |--- TCP connect ---------->|
  |                       |<-- connect success -------|
  |<-- proxy session ---->|                           |
  |                       |                           |
  |==== byte stream =====>|==== byte stream =========>|
  |<==== byte stream =====|<==== byte stream =========|
  |                       |                           |
  |--- FIN -------------->|                           |
  |                       |--- FIN (per half-close) ->|
  |                       |<==== remaining data ======|
  |                       |                           |
  |                       |--- close session ---------|
```

This is not a single end-to-end TCP connection. Nginx terminates TCP from the client, opens a separate TCP connection to the upstream, and relays data between both sides.

Consequently:

- The client → Nginx and Nginx → upstream TCP handshakes are two separate connection establishments.
- TCP sequence numbers, congestion control, and retransmissions are independent per hop.
- Nginx may close one hop due to a timeout or failure on the other hop.
- The backend normally sees Nginx as the source address unless another protocol or configuration passes client details.

### 3.2. Primary states

A proxied TCP session can pass through:

1. **No connection:** the client has not opened a socket to Nginx yet.
2. **Client connected:** Nginx has accepted the connection from the client.
3. **Connecting upstream:** Nginx is establishing a connection to the backend.
4. **Bidirectional relay:** both sides exchange data.
5. **Half-closed:** one side has sent FIN, while the opposite data direction can remain active if the proxy permits.
6. **Closed:** both directions end or the proxy closes the session due to timeout, error, or policy.

If Nginx cannot connect to the upstream, the client may see a closed or reset connection depending on timing and error type. Not every upstream error can be represented as HTTP 502, because a stream proxy does not construct HTTP responses for arbitrary TCP protocols.

### 3.3. FIN vs. RST

- **FIN** signals that one side has no more bytes to send in that direction. The other side may still send data.
- **RST** resets the connection, typically tearing down TCP state immediately rather than closing gracefully.
- **Timeout** is a decision by Nginx or the OS when no progress occurs within configured limits.
- **Process shutdown** can close sockets even before timeouts expire.

An application may finish sending a request, half-close its write side, and keep waiting for a response. If the proxy closes both directions immediately upon seeing the first FIN, request-then-response protocols can break.

## 4. Stream Proxy Timeouts

### 4.1. proxy_connect_timeout

**proxy_connect_timeout** limits how long Nginx waits to establish a connection with an upstream:

```nginx
stream {
    server {
        listen 127.0.0.1:19000;
        proxy_pass 127.0.0.1:19001;

        proxy_connect_timeout 3s;
    }
}
```

This directive applies to the phase where Nginx opens the upstream connection. It does not cap total session duration and is not the timeout for the client-to-Nginx TCP handshake.

If the backend is not listening, blocked by a firewall, or overloaded on `accept()`, upstream connect may fail or time out. Inspect error logs, listener state, and the network path.

The default is typically 60 seconds; practical limits also depend on the OS and connection mechanics. Nginx documents that this value cannot usually exceed 75 seconds.

### 4.2. proxy_timeout

In stream proxy, **proxy_timeout** is the timeout between two successive read or write operations on client or upstream connections. If no data is transmitted within the configured interval, the session is closed.

```nginx
server {
    listen 127.0.0.1:19000;
    proxy_pass tcp_backend;

    proxy_connect_timeout 2s;
    proxy_timeout 60s;
}
```

**This is an idle timeout between I/O operations, not a maximum lifetime for the whole session.**

For example, with **proxy_timeout 60s**:

- If the client sends data steadily, the session can live longer than 60 seconds.
- If the backend sends responses or heartbeats steadily, the session can continue.
- If both sides stay silent for over 60 seconds, Nginx may close the session.
- A stream lasting hours can persist as long as data keeps flowing and other network layers allow it.

The default **proxy_timeout** in stream proxy is commonly 10 minutes. Avoid leaving the default unchanged without considering protocol type and session cost.

### 4.3. proxy_send_timeout

**proxy_send_timeout** limits the interval between two successive write operations transmitting data from Nginx to the upstream:

```nginx
server {
    listen 127.0.0.1:19000;
    proxy_pass tcp_backend;

    proxy_send_timeout 10s;
}
```

It is not the total time to transfer all data. If the upstream fails to read or consume data fast enough so Nginx cannot write further within the specified window, the connection may be closed.

When designing, distinguish:

- **proxy_connect_timeout:** upstream connection establishment.
- **proxy_send_timeout:** wait interval between writes to the upstream.
- **proxy_timeout:** wait interval between read/write operations on client and upstream connections.

### 4.4. Stream does not use proxy_read_timeout like HTTP

Inside **stream {}**, the general timeout for read/write operations is **proxy_timeout**. Do not take **proxy_read_timeout** from an HTTP location and place it in a stream server.

| HTTP proxy module | Stream proxy module |
| --- | --- |
| proxy_connect_timeout | proxy_connect_timeout |
| proxy_send_timeout | proxy_send_timeout |
| proxy_read_timeout | proxy_timeout for session read/write wait intervals |
| HTTP request/response | TCP byte stream or UDP datagram session |

Identically named directives can carry module-specific context meanings. Place them in the right context and verify with **nginx -t**.

## 5. TCP Keepalive, Heartbeats, and Proxy Timeouts

These three mechanisms are frequently confused.

### 5.1. OS-level TCP keepalive

TCP keepalive is a socket mechanism that can send probes when a connection is idle to detect unresponsive peers or broken paths. In Nginx stream:

- **so_keepalive** on `listen` configures the `SO_KEEPALIVE` option for the listening socket.
- **proxy_socket_keepalive on;** enables `SO_KEEPALIVE` on the outbound connection from Nginx to the upstream.

Example:

```nginx
stream {
    server {
        listen 127.0.0.1:19000 so_keepalive=on;
        proxy_pass tcp_backend;

        proxy_socket_keepalive on;
        proxy_timeout 60s;
    }
}
```

Probes and when probing begins depend on the operating system. Enabling `SO_KEEPALIVE` does not mean Nginx detects a dead peer within seconds; default kernel intervals can be quite long.

### 5.2. Application-layer heartbeats

Heartbeats are data sent periodically by the application protocol itself. Examples:

- MQTT PINGREQ/PINGRESP.
- Database protocol keepalives or health queries.
- Custom protocol ping/pong messages.
- Game session heartbeats.

Heartbeats can prove the application at the other end is still processing messages, whereas TCP keepalive only checks TCP-layer responsiveness.

If **proxy_timeout** is 60 seconds and the protocol sends a heartbeat every 20 seconds, the session avoids idle timeout closure as long as heartbeats actually traverse the proxy on the monitored direction.

### 5.3. Proxy timeout

**proxy_timeout** is Nginx's policy for intervals without read/write operations. It can close a session even when TCP keepalive is enabled if no application data flows within the configured window.

```text
TCP keepalive:
    TCP-layer probe checking peer/path reachability

Application heartbeat:
    Application-layer message checking session/service liveness

Nginx proxy_timeout:
    Closes session if no I/O activity occurs within allowed time
```

The three mechanisms complement one another, but do not replace one another.

### 5.4. Choosing heartbeats and timeouts with margin

If heartbeats are emitted every 30 seconds, do not set **proxy_timeout 30s** equal to the exact interval. Jitter, schedulers, queues, and network delays can make a heartbeat arrive slightly late.

For instance, with a 20-second heartbeat, you might start testing **proxy_timeout 60s**, then measure the actual p99 heartbeat gap and adjust. That is only an example; base choices on protocol traits and dead-session detection requirements.

## 6. TCP Half-Close and proxy_half_close

### 6.1. Why is half-close needed?

Some protocols use TCP in this sequence:

1. The client finishes sending a request.
2. The client sends FIN to indicate it will send no more data.
3. The client keeps waiting for the backend to return results.
4. The backend sends the response and only then closes its own sending direction.

If the proxy closes both connections immediately upon receiving FIN from the client, the backend's response can be lost.

### 6.2. proxy_half_close

Nginx stream supports:

```nginx
server {
    listen 127.0.0.1:19000;
    proxy_pass tcp_backend;

    proxy_half_close on;
    proxy_timeout 60s;
}
```

**proxy_half_close on;** keeps the remaining connection direction open when one side has closed its write direction. Once both directions close or the session ends by another condition, Nginx frees the session.

This directive was introduced in Nginx 1.21.4. Check your version before using it. The default is **off**.

### 6.3. Not every protocol needs half-close

For protocols with half-close semantics, enabling this option may be necessary. For protocols that do not use half-close, the default may fit well.

Do not enable it merely to keep connections open longer: it can keep sessions alive longer after one side stops sending, requiring sensible timeouts and session limits to manage resources.

## 7. Limiting Concurrent Connections

### 7.1. limit_conn_zone and limit_conn

The stream module can limit concurrent connections/sessions per key. Example using client IP address:

```nginx
stream {
    limit_conn_zone $binary_remote_addr zone=per_client:10m;

    upstream tcp_pool {
        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:19000;

        limit_conn per_client 20;

        proxy_pass tcp_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 60s;
    }
}
```

- **limit_conn_zone** creates shared memory across workers and defines the counting key.
- **$binary_remote_addr** is the compact binary form of the source address.
- **zone=per_client:10m** allocates a shared memory zone named `per_client`.
- **limit_conn per_client 20** limits concurrent sessions per key in the server config.

In stream, the limit applies to Nginx-managed connections/sessions. For UDP, that is the logical session Nginx creates, not each individual datagram counted as a new TCP connection.

### 7.2. Concurrency limit vs. connection creation rate limit

**limit_conn** limits **sessions existing at the same time** per key. It does not directly cap how many times a client creates sessions per second.

A client can open and close many sessions sequentially without exceeding the concurrency limit. To mitigate connection churn or cap session creation rate, combine firewalls, load balancers, network protections, and appropriate rate controls.

### 7.3. Choosing an appropriate key

Using **$binary_remote_addr** is the baseline choice, but consider:

- Many users behind the same NAT may share one IP and hit the same limit together.
- Clients arriving through a TCP/UDP load balancer may cause Nginx to see only the LB's address.
- If using PROXY protocol, accept it only from trusted LB addresses and configure RealIP properly.
- Never use arbitrary client-controllable metadata as a key if clients can spoof it.
- For protocols with authenticated identities, consider better keys if Nginx can extract them safely; a plain stream proxy does not understand every protocol identity automatically.

### 7.4. Estimating resources

Session limits should reflect actual load and resources:

- Each TCP session holds a client-side socket and an upstream socket.
- Nginx requires file descriptors, connection state, and buffers.
- A UDP pseudo-session also consumes state and associated sockets while active.
- Long-lived sessions raise concurrent session counts even at low request rates.
- One client behind NAT may represent many real devices.

With $N$ concurrent TCP sessions, related sockets typically total roughly two per session, plus listener sockets, upstream keepalives, and administrative connections. This is only an initial estimate; measure on a live system and compare against **worker_connections**, process/OS file descriptor limits, and upstream caps.

### 7.5. Example separate limits for TCP and UDP

```nginx
stream {
    limit_conn_zone $binary_remote_addr zone=stream_per_ip:10m;

    upstream tcp_pool {
        least_conn;
        server 10.10.0.11:9000;
        server 10.10.0.12:9000;
    }

    server {
        listen 0.0.0.0:9000;

        limit_conn stream_per_ip 30;
        proxy_connect_timeout 2s;
        proxy_timeout 120s;
        proxy_pass tcp_pool;
    }

    upstream udp_pool {
        server 10.10.0.21:5353;
        server 10.10.0.22:5353;
    }

    server {
        listen 0.0.0.0:5353 udp;

        limit_conn stream_per_ip 100;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
        proxy_pass udp_pool;
    }
}
```

The numbers 30 and 100 are purely illustrative. This UDP server assumes a one-request-datagram and one-response-datagram model; do not copy it verbatim for every UDP protocol.

## 8. UDP Session Lifecycle

### 8.1. UDP has no TCP handshake

UDP has no SYN/SYN-ACK/ACK, FIN, or RST under TCP mechanics. The client sends a datagram to Nginx's address/port. Nginx creates a logical session to forward datagrams to the upstream and forward responses back.

```text
UDP client             NGINX stream                UDP backend
    |                       |                           |
    |--- datagram #1 ------>|                           |
    |                       |--- datagram #1 ---------->|
    |                       |<-- response #1 -----------|
    |<-- response #1 -------|                           |
    |                       |                           |
    |--- datagram #2 ------>|--- datagram #2 ---------->|
    |                       |<-- response #2 -----------|
    |<-- response #2 -------|                           |
    |                       |                           |
    |         no datagrams within timeout period        |
    |                       |                           |
    |                Nginx closes pseudo-session        |
```

Nginx tracks the UDP session based on the client endpoint and socket/session state. Subsequent datagrams from the same client endpoint can be processed inside the existing session until it closes or expires.

This is a **proxy-layer pseudo-session**, not a TCP connection, and provides no TCP-like delivery, ordering, or retransmission guarantees.

### 8.2. proxy_timeout for UDP

**proxy_timeout** also governs the wait interval between read/write operations in a UDP session. If no qualifying datagrams occur within the configured window, Nginx closes the logical session and releases state.

For example, UDP DNS may use a timeout of a few seconds:

```nginx
server {
    listen 127.0.0.1:5353 udp;
    proxy_pass dns_upstream;

    proxy_connect_timeout 1s;
    proxy_timeout 5s;

    proxy_requests 1;
    proxy_responses 1;
}
```

The exact duration depends on resolver latency, client retries, and service traits. If set too short, valid replies may arrive late and be dropped; if too long, idle pseudo-sessions linger longer.

### 8.3. proxy_requests

**proxy_requests** sets the number of client datagrams after which Nginx closes/detaches the UDP session:

```nginx
proxy_requests 1;
```

A value of `1` suits a simple single-datagram request/response model. If the protocol needs multiple client datagrams within one session, set the value per design or leave it unlimited by this directive.

This counts **datagrams**, not bytes or application-decoded messages packed inside a datagram.

### 8.4. proxy_responses

**proxy_responses** sets the number of datagrams Nginx expects to receive from the upstream for a UDP session:

```nginx
proxy_responses 1;
```

With one request and one response, setting `1` lets Nginx know when all expected responses have arrived under that model. If left unset, response datagrams are not limited by this directive. Values and usage must match the protocol: some services send multiple responses per request or non-paired data streams.

**proxy_requests** and **proxy_responses** do not replace **proxy_timeout**. The first two count datagrams; **proxy_timeout** caps silence intervals.

### 8.5. A UDP session does not automatically mean one datagram

Some protocols exchange multiple datagrams in one transaction or send multiple transactions from the same client endpoint. Do not set **proxy_requests 1** and **proxy_responses 1** if the protocol needs multiple datagrams over the same pseudo-session.

Conversely, if each query is an independent transaction, capping datagrams and using a short timeout frees state early. Read the protocol specification and observe live traffic before choosing.

### 8.6. NAT and client endpoints

UDP frequently traverses NAT. When a NAT mapping expires or the client changes source port, Nginx may see a new endpoint and create a separate pseudo-session. One logical client can therefore appear as multiple sessions.

Nginx timeouts, NAT/firewall timeouts, and application timeouts must work together. Never assume a NAT mapping remains intact just because Nginx's pseudo-session is still alive, or vice versa.

## 9. Load Balancing TCP and UDP

### 9.1. TCP upstreams

```nginx
stream {
    upstream tcp_pool {
        least_conn;

        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:19000;
        proxy_pass tcp_pool;

        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
```

Nginx picks a peer when establishing the upstream session. Data within the same TCP session goes to that peer for the session's duration. Nginx does not split bytes of a single TCP stream across backends.

### 9.2. UDP upstreams

```nginx
stream {
    upstream udp_pool {
        hash $remote_addr:$remote_port consistent;

        server 127.0.0.1:19053;
        server 127.0.0.1:19055;
    }

    server {
        listen 127.0.0.1:19054 udp;
        proxy_pass udp_pool;

        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
    }
}
```

A UDP pseudo-session binds to the selected peer. Endpoint hashing can keep datagrams of the same session going to the same backend while the session lives.

Round robin, **least_conn**, and hashing each have trade-offs. For UDP, understand the key and pseudo-session lifetime clearly; never assume every datagram is balanced independently.

### 9.3. Sticky routing does not replace a state store

If backends keep session state in process memory, peer restarts or membership changes can lose state. Hash/sticky routing only increases the likelihood of hitting the same peer; it does not preserve data across deploys, failovers, or topology shifts.

For critical sessions, consider shared state, replication, session resumption, or protocol-level reconnect.

## 10. Sample Configurations by Workload Type

### 10.1. Interactive TCP service

Example of an interactive TCP service that may go quiet briefly while a user reads:

```nginx
stream {
    upstream terminal_service {
        server 10.20.0.11:2323;
        server 10.20.0.12:2323;
    }

    server {
        listen 0.0.0.0:2323;

        proxy_pass terminal_service;
        proxy_connect_timeout 3s;
        proxy_timeout 10m;
        proxy_socket_keepalive on;
    }
}
```

A long timeout may be necessary if users pause typing. However, pair it with per-client connection limits, authentication, and network controls; never expose admin services directly to the Internet just to keep long sessions alive.

### 10.2. TCP database proxy

Database connections can stay open a long time with idle pauses depending on pools/applications. Coordinate timeouts with:

- Client connection pool idle timeout.
- Database server-side idle/session timeout.
- OS TCP keepalive.
- Nginx **proxy_timeout**.
- Graceful shutdown/draining during database failover.

Illustrative example:

```nginx
stream {
    upstream db_pool {
        least_conn;
        server 10.30.0.11:5432;
        server 10.30.0.12:5432;
    }

    server {
        listen 127.0.0.1:15432;

        proxy_pass db_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 15m;
        proxy_socket_keepalive on;
    }
}
```

Do not set database timeouts far longer than all client-side timeouts without reason. If Nginx holds sockets open after the application already discarded the pool entry, resources sit tied up needlessly.

### 10.3. Short UDP request/response

A simple UDP request/response service:

```nginx
stream {
    upstream telemetry_udp {
        server 10.40.0.11:8125;
        server 10.40.0.12:8125;
    }

    server {
        listen 0.0.0.0:8125 udp;

        proxy_pass telemetry_udp;
        proxy_timeout 3s;
        proxy_requests 1;
        proxy_responses 1;
    }
}
```

This configuration assumes one client datagram and one response datagram. Some telemetry systems send one-way without responses; in that case adjust **proxy_responses** and session termination accordingly.

### 10.4. One-way UDP telemetry

For UDP that only pushes data to a collector without expecting replies:

```nginx
server {
    listen 0.0.0.0:9125 udp;
    proxy_pass telemetry_collector;

    proxy_timeout 5s;
    proxy_requests 1;
    proxy_responses 0;
}
```

The value `0` indicates no response datagrams are expected under this configuration. Test against the live protocol to be certain clients do not expect replies or acknowledgments.

## 11. Lab: TCP Echo, UDP Echo, and Session Timeouts

The lab runs on Linux with the Nginx stream module, Node.js, and netcat or socat. All services bind to loopback to avoid opening test ports to the network.

### 11.1. Port map

| Component | Address | Role |
| --- | --- | --- |
| Nginx TCP proxy | **127.0.0.1:19000** | TCP client connects here |
| TCP backend A | **127.0.0.1:19001** | Echo server A |
| TCP backend B | **127.0.0.1:19002** | Echo server B |
| Nginx UDP proxy | **127.0.0.1:19054** | Client sends datagrams here |
| UDP backend | **127.0.0.1:19053** | UDP echo server |

### 11.2. Create the Node.js backends

Create **servers.js** in the lab directory:

```javascript
const net = require("node:net");
const dgram = require("node:dgram");

function startTcp(name, port) {
  const server = net.createServer((socket) => {
    console.log(name, "connected", socket.remoteAddress, socket.remotePort);

    socket.on("data", (data) => {
      console.log(name, "received", data.length, "bytes");
      socket.write(Buffer.from(name + ": "));
      socket.write(data);
    });

    socket.on("end", () => {
      console.log(name, "client sent FIN");
    });

    socket.on("close", (hadError) => {
      console.log(name, "closed", { hadError });
    });

    socket.on("error", (error) => {
      console.error(name, "socket error", error.message);
    });
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(name, "listening on", port);
  });
}

startTcp("tcp-A", 19001);
startTcp("tcp-B", 19002);

const udp = dgram.createSocket("udp4");

udp.on("message", (message, remote) => {
  console.log("udp received", message.length, "bytes from",
    remote.address, remote.port);

  const reply = Buffer.concat([
    Buffer.from("udp-echo: "),
    message
  ]);

  udp.send(reply, remote.port, remote.address);
});

udp.on("error", (error) => {
  console.error("udp error", error.message);
});

udp.bind(19053, "127.0.0.1", () => {
  console.log("udp echo listening on 19053");
});
```

Run:

```bash
node servers.js
```

Verify both TCP listeners and the UDP listener started. If ports are in use, pick free ports and update Nginx accordingly.

### 11.3. Configure Nginx stream

Create a stream config file matching your system's layout. Example:

```nginx
stream {
    limit_conn_zone $binary_remote_addr zone=stream_clients:10m;

    upstream tcp_echo_pool {
        least_conn;
        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:19000;

        limit_conn stream_clients 5;

        proxy_pass tcp_echo_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 10s;
        proxy_send_timeout 10s;
        proxy_socket_keepalive on;
    }

    upstream udp_echo_pool {
        server 127.0.0.1:19053;
    }

    server {
        listen 127.0.0.1:19054 udp;

        proxy_pass udp_echo_pool;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
    }
}
```

If the file is included inside an existing **stream {}** block, put only the inner directives without nesting another `stream` block. If the system lacks a stream context yet, add it in the main context and check module loading.

### 11.4. Validate config and listeners

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntup
```

Reload only when **nginx -t** passes:

```bash
sudo systemctl reload nginx
```

If the system does not use systemd, reload via your service manager or Nginx PID. Verify ports 19000 and 19054 are bound on loopback.

### 11.5. Test TCP echo

Using netcat:

```bash
nc 127.0.0.1 19000
```

Enter a line, e.g., `hello tcp`. Expect echoed output prefixed with `tcp-A:` or `tcp-B:`. Open new connections several times to see peer selection.

Netcat has multiple variants; stdin closing or timeout flags differ. You can use `socat` if your system's netcat lacks needed options.

### 11.6. Test TCP idle timeout

Open a connection:

```bash
nc 127.0.0.1 19000
```

Send no data for more than 10 seconds. Nginx is configured with **proxy_timeout 10s**, so the session closes due to lack of read/write activity within this window.

Observe:

- Client terminal reports socket closed or EOF.
- Node.js logs the socket close event.
- Nginx access log records session duration.
- If error logging is active, check the timeout timestamp.

Retry with **proxy_timeout 30s** and observe the difference. This is an idle timeout, not a total session cap.

### 11.7. Test TCP half-close

Some clients can send FIN on their write direction while still reading responses. Use a half-close-capable tool or small client to:

1. Connect to Nginx.
2. Send a complete request.
3. Shut down the socket's write side.
4. Keep reading the response from the backend.

If the protocol requires half-close, test with **proxy_half_close on;** on a supporting Nginx version. Compare against the default **off** and verify whether the backend receives FIN and whether the client reads the response.

Do not use an arbitrary `nc` terminal to draw conclusions about half-close if that tool closes the entire socket when stdin reaches EOF; verify your test client's behavior first.

### 11.8. Test UDP echo

If netcat supports UDP:

```bash
printf 'hello udp\n' | nc -u -w 2 127.0.0.1 19054
```

Or use `socat`:

```bash
printf 'hello udp\n' | socat -T2 - UDP:127.0.0.1:19054
```

Syntax and response handling vary across netcat/socat versions. Expect `udp-echo: hello udp` from the backend through Nginx.

Because the config sets **proxy_requests 1** and **proxy_responses 1**, this tests one request datagram and one response datagram. Send more datagrams from a new session/endpoint and observe sessions recreated per the client tool's lifecycle.

### 11.9. Test UDP idle expiry

Create a UDP client that keeps its socket open, send one datagram, and wait longer than **proxy_timeout 5s**. Nginx's pseudo-session expires after the configured silence interval.

Do not confuse the client process still holding an open UDP socket with Nginx keeping its pseudo-session alive. UDP has no FIN to signal closure; Nginx relies on timeouts, datagram counts, and session state to release resources.

### 11.10. Test connection limits

In the lab, **limit_conn stream_clients 5** caps sessions per client IP. Open multiple concurrent TCP clients from loopback to test. Because all connections share source address `127.0.0.1`, they consume the same quota.

Once the limit is exceeded, Nginx rejects or closes connections per module/version behavior and configured status. Check error/access logs rather than assuming every client receives the exact same error code.

After closing the sessions, open new ones to verify the quota is freed. For UDP, test separately because the counted unit is the Nginx-managed pseudo-session, not individual datagrams.

## 12. Logging and Observing the Session Lifecycle

### 12.1. Log format in the stream context

Nginx stream has its own log format. Example:

```nginx
stream {
    log_format stream_session
        'client=$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'session_time=$session_time '
        'bytes_in=$bytes_received bytes_out=$bytes_sent '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_first_byte=$upstream_first_byte_time '
        'upstream_session=$upstream_session_time';

    access_log /var/log/nginx/stream-access.log stream_session;
}
```

Useful variables:

- **$remote_addr** and **$remote_port**: client endpoint seen by Nginx.
- **$protocol**: session protocol.
- **$status**: session outcome in stream logs.
- **$session_time**: total session duration recorded by Nginx.
- **$bytes_received** and **$bytes_sent**: bytes received from and sent to the client.
- **$upstream_addr**: selected peer address.
- **$upstream_connect_time**: time to establish the upstream connection.
- **$upstream_first_byte_time**: time to first byte from upstream.
- **$upstream_session_time**: duration of upstream interaction.

Not every variable has a value in every scenario, especially for UDP, multiple peers, or errors occurring before upstream connection completes. Check version docs and actual log output.

### 12.2. Distinguishing connect time from session duration

| Metric | Interpretation |
| --- | --- |
| High `upstream_connect_time` | Nginx took long to establish a connection to the backend |
| High `session_time`, low bytes | Long-lived session with little data; could be idle or an interactive protocol |
| High `session_time`, steadily growing bytes | Long active session or stream |
| High `upstream_first_byte_time` | Backend slow to send first byte or process before replying |
| Many sessions ending at the same interval | Possible configured timeout, deploy, LB idle timeout, or network outage |
| Many sessions from one IP | NATed clients, connection pools, or a source opening many sessions |

### 12.3. Do not log payloads indiscriminately

Stream proxies can forward binary data, tokens, credentials, or sensitive payloads. Endpoint metadata, timestamps, byte counts, and upstream addresses are usually sufficient for diagnostics. Never dump full payloads or secrets into access logs without explicit justification and protection controls.

## 13. Troubleshooting TCP/UDP Issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Client TCP connects to Nginx but closes early | Upstream connect failure or timeout | `proxy_connect_timeout`, error log, backend listener |
| TCP session closes after fixed silence | `proxy_timeout` or LB/firewall timeout | Compare log timestamps at Nginx and network layers |
| Backend receives FIN early | Client closed write side, proxy half-close, or shutdown | Packet capture, `proxy_half_close`, socket logs |
| Backend sees RST | Peer/process/network reset | Kernel logs, packet capture, shutdown behavior |
| Many idle sessions tie up resources | Timeout too long or incorrect heartbeats | `session_time`, active sessions, `proxy_timeout` |
| One IP gets connections rejected | Exceeded `limit_conn` or ACL | Limit key, NAT, `limit_conn` logs |
| Connection to backend times out | Firewall, route, backend accept queue, or wrong port | `ss`, `nc`, route, Nginx error log |
| UDP request receives no response | Silent backend, wrong port, packet loss, or response count/timeout | `tcpdump`, `proxy_responses`, backend logs |
| UDP session lives longer than expected | Long `proxy_timeout` or ongoing datagrams | Session logs, packet capture |
| UDP client receives first response but misses later ones | `proxy_responses 1` ended session or client changed endpoint | Check datagram count, session lifecycle |
| Multiple UDP pseudo-sessions for same client | NAT source port changed or client opened multiple sockets | Remote address/port, NAT mapping |
| Nginx reports unknown directive `stream` | Stream module missing or not loaded | `nginx -V`, module package, `load_module` |
| Stream config context error | `stream` inside `http` or wrong module directive | `nginx -t`, check include placement |

### 13.1. Investigation workflow

1. Identify client endpoint, protocol, start time, and end time.
2. Inspect Nginx access logs: **$session_time**, byte counts, and upstream address.
3. Inspect error logs to separate upstream connect failures, timeouts, and config errors.
4. Check backend listeners and active connection counts.
5. For TCP, inspect FIN/RST and socket states with `ss` or packet captures.
6. For UDP, inspect datagram counts, source ports, **proxy_requests**, **proxy_responses**, and **proxy_timeout**.
7. Compare timeouts across firewalls, NAT, load balancers, and applications.
8. Check file descriptor limits, **worker_connections**, and **limit_conn** quotas.

Reference commands:

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntup
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/stream-access.log
```

Log paths depend on the installation. **nginx -T** can display internal configs and sensitive paths; sanitize before sharing.

### 13.2. Packet capture

For TCP:

```bash
sudo tcpdump -ni lo 'tcp port 19000 or tcp port 19001 or tcp port 19002'
```

For UDP:

```bash
sudo tcpdump -ni lo 'udp port 19054 or udp port 19053'
```

Packet captures help pinpoint FIN, RST, retransmissions, request/response datagrams, and silence gaps. Captured payloads can contain sensitive data; restrict interfaces/filters and protect capture files.

## 14. Designing Timeouts and Limits by Workload Type

### 14.1. Short TCP request/response

Example internal service replying in a few hundred milliseconds:

- Short **proxy_connect_timeout** to detect backends not accepting connections quickly.
- **proxy_timeout** comfortably above p99 and jitter.
- **limit_conn** per client or trusted identity.
- Separate processing timeout on the backend.
- Log connect time and session time.

Do not set **proxy_timeout** right at p99 if queue or network variance remains.

### 14.2. Continuous TCP stream

For continuous streams, longer timeouts or protocol heartbeats can be used. Evaluate:

- Data/heartbeat cadence.
- How fast disconnections must be detected.
- Concurrent stream count.
- Reconnect policy.
- How backends drain during deploys.
- Resources held per session.

If the protocol must stay alive even with no payload flowing, too short a **proxy_timeout** breaks valid sessions. Without heartbeats, accept slower dead-peer detection or use TCP keepalive with appropriate kernel tuning.

### 14.3. UDP request/response

For short UDP request/response:

- **proxy_timeout** must exceed legitimate reply latency and jitter.
- **proxy_requests**/**proxy_responses** must match the datagram count of one transaction.
- Account for lost or delayed responses.
- Clients need retries and transaction IDs if supported by the protocol.
- Cap sessions to avoid holding state unnecessarily.

UDP does not guarantee datagram delivery, so a timeout cannot prove the backend never processed the request. A client retrying a datagram can trigger duplicate side effects unless the protocol uses request IDs or deduplication.

### 14.4. NAT, firewalls, and load balancers

Each layer may enforce its own idle timeout:

```text
Client NAT idle timeout
        |
Edge firewall idle timeout
        |
Load balancer TCP/UDP idle timeout
        |
Nginx proxy_timeout
        |
Backend application session timeout
```

If an intermediate layer expires its mapping earlier, Nginx may still keep internal session state while the client no longer has a valid path back to it. Set timeouts with margin and monitor logs across layers. Never assume increasing **proxy_timeout** fixes an expired NAT mapping.

### 14.5. Session limits and worker capacity

**worker_connections** limits the connections one worker can open, counting both client and upstream connections; it is not the number of end users or business RPCs. Total capacity also depends on worker count, OS file descriptors, memory, buffers, upstream capacity, and other listeners.

Setting **limit_conn** is only one layer of protection. Measure:

- Active TCP sessions.
- Active UDP pseudo-sessions.
- Session duration distribution.
- Connection attempts per second at firewalls/LBs.
- File descriptor usage.
- Upstream connection failures.
- CPU and memory per worker.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `proxy_timeout` is the maximum lifetime of a TCP session | False: it is the wait interval between read/write operations |
| `proxy_read_timeout` is used in stream | False: stream uses `proxy_timeout` |
| TCP keepalive replaces `proxy_timeout` | False: one is a socket probe, the other is Nginx's idle policy |
| UDP has no connections so it needs no timeouts | False: Nginx manages pseudo-sessions that must expire |
| One UDP datagram equals one TCP connection | False: datagrams have no TCP handshake; logical sessions are proxy-managed |
| `limit_conn` limits new connections per second | False: it caps concurrent sessions per key |
| `proxy_requests 1` means one byte of request | False: it counts client datagrams |
| `proxy_responses 1` means one HTTP response | False: it counts upstream datagrams |
| FIN means both TCP directions ended | False: FIN closes one side's send direction; reverse traffic may continue |
| Enabling half-close makes sessions never time out | False: `proxy_timeout` and other close conditions still apply |
| Hash/sticky routing keeps sessions alive across restarts | False: it only affects peer selection, not state storage |
| Missing UDP reply means backend never processed it | False: the reply may have been lost after side effects occurred |

## 16. Practice Exercises

### Exercise 1 — Distinguishing timeouts

Explain the differences between **proxy_connect_timeout**, **proxy_send_timeout**, **proxy_timeout**, TCP keepalive, and application heartbeats. Give an example where a session outlives its configured **proxy_timeout** when steady data flows.

### Exercise 2 — Observing TCP idle behavior

Run the TCP echo lab with **proxy_timeout 10s**. Hold the socket idle and measure when Nginx closes the session. Change it to 30 seconds and compare logs.

### Exercise 3 — Testing half-close

Build a TCP client that sends a request, shuts down its write direction, and continues reading the response. Compare **proxy_half_close on** with the default. Explain FIN and the remaining data direction.

### Exercise 4 — One-request one-response UDP session

Configure **proxy_requests 1** and **proxy_responses 1**. Send a datagram, receive the reply, and send another datagram. Observe sessions being created/closed and explain why datagram counts differ from TCP connection counts.

### Exercise 5 — Multi-datagram UDP

Extend the client/server so one transaction sends three datagrams and receives three replies. Set appropriate **proxy_requests** and **proxy_responses** values; try lowering them and observe the session ending early.

### Exercise 6 — Per-IP limits

Configure **limit_conn_zone $binary_remote_addr** and **limit_conn**. Open multiple clients from the same IP, then test from another IP in the lab environment. Explain the impact of NAT when multiple users share one address.

### Exercise 7 — Designing timeouts for a database proxy

A database pool holds long connections; the application has a 5-minute idle timeout and the firewall has a 10-minute idle timeout. Propose **proxy_timeout**, TCP keepalive, and connection draining steps; explain which layers can close the socket first.

### Exercise 8 — Diagnosing lost UDP responses

Send UDP requests while inspecting Nginx logs and `tcpdump`. Reproduce silent backends, replies delayed past **proxy_timeout**, and misconfigured **proxy_responses**. Distinguish packet loss from session expiry.

### Exercise 9 — Capacity estimation

Assume 4 workers, each with **worker_connections 4096**. Estimate the initial theoretical cap when every TCP proxy session consumes one client socket and one upstream socket. Then list the OS, file descriptor, memory, and overhead limits that reduce real-world capacity.

### Acceptance Criteria

- Distinguish HTTP proxies from TCP/UDP stream proxies.
- Correctly explain **proxy_connect_timeout**, **proxy_send_timeout**, and **proxy_timeout**.
- Never confuse idle timeouts with maximum session lifetimes.
- Distinguish TCP keepalive, application heartbeats, and Nginx timeouts.
- Understand FIN, RST, and half-close.
- Describe UDP pseudo-sessions and how **proxy_requests**/**proxy_responses** terminate sessions.
- Configure concurrent session limits using **limit_conn_zone** and **limit_conn**.
- Know the impact of NAT, shared client IPs, and file descriptors.
- Read stream logs and use network tools to determine why a session closed.

## 17. Official References

- [NGINX Stream Core Module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): stream context, TCP/UDP listeners, and session variables.
- [NGINX Stream Proxy Module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): `proxy_connect_timeout`, `proxy_timeout`, `proxy_send_timeout`, `proxy_half_close`, UDP request/response counts.
- [NGINX Stream Limit Conn Module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html): limiting connection counts by key.
- [NGINX Stream Log Module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): access logs and session duration variables.
- [NGINX Stream Upstream Module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html): load balancing and peer selection.
- [Linux socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html): socket options and `SO_KEEPALIVE`.
- [Linux tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP keepalive and TCP behavior.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293): TCP states and termination.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP datagram characteristics.
