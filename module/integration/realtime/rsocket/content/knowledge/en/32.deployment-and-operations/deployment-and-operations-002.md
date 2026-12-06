# Configuring Reverse Proxies and Load Balancers for Long-Lived Connections

RSocket typically maintains a bidirectional connection for a long duration. Over that single connection, the client and server can multiplex multiple request-response, request-stream, request-channel, or fire-and-forget streams. Therefore, reverse proxy and load balancer configurations must account for the entire connection lifecycle, bidirectional traffic, and recovery when a node stops serving.

The first thing to determine is the transport used by the application. RSocket running directly over TCP and RSocket running over WebSocket are proxied differently. TCP requires a connection-layer proxy; WebSocket starts with an HTTP handshake and then transitions into a long-lived bidirectional channel. Misapplying an HTTP configuration to TCP or omitting WebSocket Upgrade headers typically prevents the connection from being established.

~~~mermaid
flowchart LR
    C["RSocket client"]
    L4["L4 proxy / TCP load balancer"]
    L7["HTTP reverse proxy"]
    A1["RSocket node A"]
    A2["RSocket node B"]
    C -->|"RSocket frames over TCP"| L4
    C -->|"HTTP Upgrade, then WebSocket frames"| L7
    L4 --> A1
    L4 --> A2
    L7 --> A1
    L7 --> A2
~~~

## 1. Distinguishing TCP and WebSocket Before Configuration

| Characteristic | RSocket over TCP | RSocket over WebSocket |
|---|---|---|
| Initial connection | Opens TCP socket, then exchanges RSocket Setup | HTTP handshake, then transitions to WebSocket |
| Suitable proxy | L4 TCP proxy, load balancer TCP mode, or RSocket-aware proxy | HTTP reverse proxy supporting WebSocket Upgrade |
| HTTP Upgrade headers | Not used | Must be forwarded properly |
| Post-connection data | RSocket frames over TCP | RSocket frames inside WebSocket binary frames |
| TLS | Can use TLS pass-through or terminate and re-encrypt to backend | WSS is typically terminated at edge or forwarded with TLS to backend |

With raw TCP, the proxy must forward socket bytes to a backend. You cannot place a standard HTTP location block in front of an RSocket TCP port and expect the proxy to understand the protocol. If you want to terminate TLS at the load balancer, both the listener and upstream must be configured in the corresponding TCP/TLS mode.

With WebSocket, the client sends an HTTP request with headers such as:

~~~http
GET /rsocket HTTP/1.1
Host: rsocket.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: <random-key>
Origin: https://app.example.com
~~~

The server accepts the handshake with HTTP 101 Switching Protocols. Afterward, the connection becomes a bidirectional WebSocket; RSocket frames are transmitted inside WebSocket. The proxy must use HTTP/1.1 for this handshake style and forward both the Upgrade and Connection headers. These are hop-by-hop headers, so an HTTP proxy may strip them unless explicitly configured to forward them.

Some infrastructure supports WebSocket over HTTP/2 via the Extended CONNECT mechanism. Use that mechanism only when the client, proxy, and server all support it; the HTTP/1.1 Upgrade configuration in the example below is the widely compatible choice.

## 2. Setting Appropriate Timeouts for Long-Lived Connections

Short timeouts are often the reason active connections get dropped after a fixed interval. Timeouts must be checked at every layer: client, reverse proxy, load balancer, firewall, NAT, and server. If just one layer has an idle timeout shorter than the others, the connection can be closed.

Distinguish timeout types before setting values:

| Timeout Type | Meaning | How to Choose |
|---|---|---|
| Connect timeout | Time allowed to establish a connection to the backend | Set short, suited to opening TCP/TLS in the internal network |
| Handshake timeout | Time to complete HTTP/WebSocket handshake or RSocket Setup | Sufficient for auth and initialization, yet bounded to drop hung connections |
| Idle timeout | Period with no data before closing the connection | Greater than the keepalive interval plus safety margin |
| Read/send timeout | Time between read or write operations as defined by the proxy | Check exact semantics of the proxy product; do not assume it is total request duration |
| Drain timeout | Time allowed for existing connections to finish when a node stops accepting new ones | Based on actual session duration and reconnect policy |

RSocket has a protocol-level KEEPALIVE mechanism. Both sides can send keepalive frames to confirm the peer is still alive; Setup carries information about the keepalive interval and max lifetime. For example, an application might start testing with a 20-second interval and a 90-second max lifetime, then tune based on network latency and infrastructure policy.

The proxy idle timeout must be longer than the largest observable gap between keepalive frames, plus margin for jitter, high load, and latency. Do not copy a fixed number across every environment: verify whether the proxy measures idle time on one or both directions and whether keepalives actually traverse that path.

OS-level TCP keepalive and RSocket KEEPALIVE are two different mechanisms. TCP keepalive is usually controlled at the socket layer and may have a very long default interval. RSocket KEEPALIVE operates at the protocol layer and can detect an unresponsive peer within the application-chosen timeframe. When using WebSocket, make sure WebSocket ping/pong frames and RSocket keepalives are not confused; they belong to two different protocol layers.

Do not set every timeout to infinity. Dead connections can hold file descriptors, memory, and load balancer slots for a long time. Choose intentional timeouts, enable appropriate keepalives, and measure disconnect rates before raising limits.

## 3. Handling Buffering and Backpressure

An RSocket connection can carry data continuously in both directions. Excessive buffering at the proxy increases latency, consumes memory, and hides slow consumers. For HTTP reverse proxies, disable response buffering and request buffering on the WebSocket route if the proxy product applies those options to this path. Once WebSocket Upgrade succeeds, many proxies switch to tunnel mode; verify actual behavior for your proxy version.

Do not use proxy buffers as unbounded queues. Limit frame/payload sizes, connection counts, buffer memory, and data ingestion rates. At the application layer, use RSocket and Reactor request-N/backpressure so consumers request an amount of data matching their processing capacity. RSocket backpressure does not automatically protect a proxy configured to buffer unboundedly.

During testing, include cases with slow consumers, large payloads, long-lived streams, and mid-transfer disconnections. Observe latency, memory, queued items, and subscription cancellation behavior. For request-channel, test both the client-to-server and server-to-client directions.

## 4. Load Balancing and Affinity

A typical load balancer selects a backend when a physical connection is established. Once a TCP socket or WebSocket Upgrade is bound to a node, all RSocket streams over that connection continue going to that node. Network-layer load balancers do not see individual request-responses or items in a request-stream to distribute them to other nodes.

This has three consequences:

1. Round-robin or least-connections algorithms balance the number of connections, not necessarily the number of streams, messages, or CPU usage. One connection may carry many heavy streams while another sits nearly idle.
2. A client opening only a single long-lived connection will not automatically distribute load across all backends. If higher parallelism is needed, consider a bounded client connection pool and measure resource impact.
3. When a client reconnects, the load balancer may select a different node. If RSocket session state only lives in memory on the old node, RESUME or session-bound application state may fail to recover.

Not every system needs sticky sessions. If the server does not keep session state required across independent connections, distributing new connections via least-connections or round-robin is usually enough. If resume relying on local state is needed, use affinity based on a stable key or design a shared state store compatible with the deployed resume mechanism. Affinity cannot save a session if the old node is completely lost and state only existed on that node.

With multiple connections from the same client, consistent hashing by tenant or client key can be used if business requirements dictate routing those connections to the same node. The key must be authenticated and must not be taken directly from an arbitrary client-supplied header. Test distribution with multiple clients and multiple connections; a test using a single connection cannot evaluate a load balancing algorithm.

## 5. Health Checks and Graceful Connection Draining

Health checks must answer the exact question the load balancer needs:

- A TCP connect check confirms the port accepts connections, but does not prove the application completes RSocket Setup or can handle requests.
- An HTTP readiness endpoint can check application status and dependencies needed to accept new sessions. For example, use the Spring Boot Actuator readiness endpoint if the application integrates and properly secures it.
- A WebSocket handshake check confirms the route and Upgrade work. A successful handshake still does not prove RSocket Setup, metadata authentication, or request handlers work.
- A liveness check answers whether the process is alive; liveness should not be used in place of readiness.

When deploying a new version or shutting down a node, perform draining in order:

1. Mark the node not ready so the load balancer stops sending new connections to that node.
2. Keep existing connections open for the configured drain window. Monitor active connection counts and session durations.
3. If business logic requires it, send an application-level maintenance signal so clients prepare to reconnect. With WebSocket, a close handshake with an appropriate code such as 1001 (Going Away) can be performed; with raw TCP, close the transport gracefully in a way the client understands. RSocket does not provide a universal GOAWAY frame to replace the entire drain workflow.
4. Once the drain window expires, close remaining connections, stop the server, and let clients reconnect using exponential backoff with jitter.
5. If RSocket RESUME is enabled, test both the case where the same node is selected again and the case where the old node is gone. Consider resume successful only when required session state remains accessible.

In Kubernetes, readiness can remove a pod from Service endpoints before the process terminates. Combine readiness, `preStop`, and `terminationGracePeriodSeconds` so the effective wait time suffices for the drain policy. Do not assume that removing a pod from endpoints automatically closes connections already forwarded to that pod by a proxy.

## 6. Resource Limits and System Protection

Long-lived connections consume resources even when no messages flow. Define limits at both the edge proxy and the RSocket server:

| Limit | Reason to Control |
|---|---|
| Total connections and max connections per IP/tenant | Prevent exhausting file descriptors, sockets, and memory |
| Connection creation rate and concurrent handshakes | Reduce impact of reconnect storms or misbehaving clients |
| Time to complete handshake and authentication | Drop half-open connections or slow metadata senders |
| Concurrent streams/interactions | Limit the work a single connection can generate |
| Max frame and payload size | Prevent oversized memory allocations |
| Buffers, queues, and message rates | Protect slow consumers and prevent memory accumulation |
| Max connection lifetime if required by business policy | Prevent indefinite sessions and assist node rotation |

Per-IP limits must account for NAT, upstream proxies, and corporate networks: many users may appear behind a single IP address. Prefer quotas by authenticated identity or tenant where possible. Enforce concurrent limits at both the edge and the application so a misconfiguration at one layer does not leave the other unprotected.

Do not retry every error at high speed. Clients need exponential backoff, jitter, and retry limits. For non-idempotent operations such as certain fire-and-forget commands or channel messages, design idempotency keys or application-level acknowledgements before retrying automatically, avoiding duplicate processing after reconnect.

## 7. Security When Placing a Proxy in Front of RSocket

- Use TLS for external connections. For RSocket TCP, choose TLS pass-through or terminate at the proxy and re-encrypt to the backend according to internal security requirements. For WebSocket, use WSS and forward to the backend only over a trusted network or internal TLS.
- If service-to-service authentication is needed, consider mutual TLS between the proxy and backend. Manage certificates, rotation, and hostname/SNI checks at the exact TLS termination layer.
- For WebSocket, validate Origin against an allowlist when the client model requires protection against unauthorized websites opening connections. Origin does not replace user authentication.
- Authenticate at handshake and/or RSocket metadata per design. An HTTP proxy only sees handshake headers; if TLS is encrypted end-to-end, the proxy cannot inspect internal RSocket metadata or payloads.
- Only trust X-Forwarded-For and X-Forwarded-Proto from trusted proxies. Strip or overwrite client-supplied values at the edge. With TCP pass-through, use PROXY protocol only when both proxy and backend are configured to support it; do not send PROXY protocol to a server that does not understand it.
- Do not log sensitive payloads or tokens. Record connection ID, authenticated tenant, normalized peer address, and error codes needed for investigation.

## 8. Nginx Configuration Examples

The following snippets are reference templates. Place `stream` and `http` blocks at the top-level context of `nginx.conf`; Nginx must have the `stream` module installed if proxying TCP. Replace backend addresses, TLS certificates, paths, and timeouts for your real environment.

### 8.1. Proxying RSocket TCP at the Stream Layer

~~~nginx
stream {
    upstream rsocket_tcp_nodes {
        least_conn;
        server 10.0.1.11:7000 max_fails=3 fail_timeout=10s;
        server 10.0.1.12:7000 max_fails=3 fail_timeout=10s;
    }

    server {
        listen 7000;
        proxy_pass rsocket_tcp_nodes;
        proxy_connect_timeout 5s;
        proxy_timeout 1h;
    }
}
~~~

This snippet forwards TCP to a backend chosen when the connection starts. If clients use TLS, the configuration above can forward the TLS stream intact when the backend performs TLS termination. If you want Nginx to terminate TLS, configure a stream listener with SSL and appropriate certificates, and decide whether to re-encrypt the upstream connection. The one-hour timeout is illustrative only; keepalives must occur more frequently than this idle timeout.

### 8.2. Reverse Proxy for RSocket over WebSocket

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream rsocket_ws_nodes {
        least_conn;
        server 10.0.1.11:8080;
        server 10.0.1.12:8080;
    }

    server {
        listen 443 ssl;
        server_name rsocket.example.com;

        # Declare ssl_certificate and ssl_certificate_key here.

        location /rsocket {
            proxy_pass http://rsocket_ws_nodes;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_connect_timeout 5s;
            proxy_read_timeout 3600s;
            proxy_send_timeout 3600s;

            proxy_buffering off;
            proxy_request_buffering off;
        }
    }
}
~~~

In this example, Nginx receives WSS on port 443, forwards the HTTP/1.1 handshake to the backend, and keeps the channel open after Upgrade succeeds. `proxy_read_timeout` and `proxy_send_timeout` must exceed the expected inactivity gap between frames, accounting for RSocket keepalives. If this route serves WebSocket, verify the server's URL mapping matches `/rsocket` exactly.

If using HAProxy for TCP, frontend/backend must be in `mode tcp`, with an algorithm like `leastconn` and appropriate TCP health checks enabled. For WebSocket, HAProxy typically handles Upgrade in `mode http` and needs a sufficiently long tunnel timeout. Regardless of the product used, verify timeout, health check, drain, and connection limit behavior on the deployed version; directive names are not strictly equivalent across proxies.

## 9. Pre-Production Testing

Perform testing from the client side through the exact hostname and load balancer that will be used in production:

1. Verify TCP reachability to the RSocket port. Tools like `nc` only prove a socket can open; they do not prove RSocket Setup succeeds.
2. If TLS is enabled, verify certificates, hostname/SNI, and trust chain. For instance, `openssl s_client` can test TLS handshake but does not test RSocket requests.
3. For WebSocket, verify the handshake returns HTTP 101, the route is correct, and Upgrade/Connection headers are forwarded. Generic WebSocket tools only prove the handshake; a real RSocket client is required to verify Setup and RSocket frames.
4. Use a real RSocket client to run request-response, request-stream, request-channel, and fire-and-forget through the proxy. Verify metadata, authentication, and errors propagate properly.
5. Keep connections open longer than the expected idle timeout, let client/server send keepalives, and verify the proxy does not close connections unexpectedly. Repeat under network latency or packet loss within test bounds.
6. Simulate slow consumers and large payloads to observe backpressure, buffers, memory, and frame/payload limits.
7. Open multiple independent connections to evaluate backend distribution. A single long-lived connection is insufficient to evaluate load balancing.
8. Mark one node unready and deploy a new version. Confirm new connections go to healthy nodes, old connections drain per policy, and clients reconnect with backoff.
9. Abruptly stop a node to test real failure conditions. Distinguish normal reconnect from RESUME; verify session state and idempotency of resent operations.
10. Test Origin, TLS/mTLS, expired tokens, connection limits, payload limits, and quota-exceeded behavior.

## 10. Monitoring and Troubleshooting

Monitor metrics at both the proxy and the application simultaneously. Useful indicators include open connections per node, new connections and reconnects, connection duration, handshake successes/failures, timeouts, resets, TLS errors, active streams, request latency, cancel/error counts, message rates, payload sizes, buffers/queues, CPU, heap, and file descriptors. For WebSocket, record the HTTP 101 handshake rate and error responses prior to Upgrade.

| Symptom | Causes to Check |
|---|---|
| WebSocket returns 400/426 or no 101 | Missing Upgrade/Connection, proxy using wrong HTTP version, route or backend lacks WebSocket enabled |
| WebSocket returns 404 | Path mapping mismatch between proxy and server |
| TCP opens but RSocket Setup fails | Transport mismatch, TLS mode mismatch, protocol or authentication error |
| Connections drop after an almost fixed interval | Idle timeout at proxy, LB, firewall, or NAT; keepalives not getting through |
| Connections only drop during server deployments | Incorrect readiness/draining, termination grace period too short, or node closed early |
| One node takes high load despite least-connections enabled | Few connections, varying load per connection, or client holding a single long-lived connection |
| Reconnect succeeds but resume fails | Client landed on a different node or resume state not shared/restored |
| Streams lag and memory grows | Buffering, unbounded queues, slow consumer, or backpressure not applied |
| Many new connections fail simultaneously | Reconnect storm, connection/handshake limits, file descriptor exhaustion, or overloaded backend |

When investigating a disconnect, correlate timestamps and connection IDs across client, proxy, and server. Note which node received the connection, close reason, elapsed time since the last frame, and effective timeouts at each layer. Avoid concluding the server failed solely from a 502/504 code at the proxy; inspect upstream logs and node status at the same timestamp.

## 11. Operational Configuration Checklist

- [ ] Determined whether transport is TCP or WebSocket and selected the matching proxy type.
- [ ] WebSocket handshake uses HTTP/1.1 Upgrade and forwards Upgrade/Connection properly.
- [ ] Idle/read/send timeouts at all layers are compatible with the RSocket keepalive interval plus safety margin.
- [ ] Buffers, frame/payload sizes, connection counts, stream counts, and handshake rates are bounded.
- [ ] Backpressure is tested with slow consumers and long-lived streams.
- [ ] Load balancing algorithm is evaluated at the connection level; affinity is enabled only when session state requires it.
- [ ] Readiness, health checks, and graceful draining are tested in an actual deployment.
- [ ] Client reconnect uses backoff/jitter; retryable operations are protected against duplicate processing.
- [ ] TLS, Origin, authentication, forwarded headers, and sensitive data logging are reviewed.
- [ ] Dashboards and alerts cover connection count, disconnect reason, timeouts, handshake failures, and node resources.

A solid proxy configuration keeps connections stable, distributes new connections intentionally, and allows nodes to leave the system without disrupting active sessions. Timeout values, limits, and affinity policies must be validated under realistic load, reconnect testing, and the system's own deployment workflow.
