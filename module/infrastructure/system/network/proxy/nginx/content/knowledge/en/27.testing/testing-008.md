# Testing WebSocket, SSE, gRPC, and TCP/UDP Proxies with the Right Tools

## 1. Why Does Each Protocol Require Its Own Testing Approach?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics. When deploying these protocols, a simple HTTP GET returning 200 is not enough to prove the entire communication path works.

Each protocol establishes connections and exchanges data differently:

- **WebSocket** begins with an HTTP Upgrade (or extended CONNECT when running WebSocket over HTTP/2 in supporting architectures), then exchanges bidirectional frames over a long-lived connection.
- **SSE (Server-Sent Events)** uses a long-lived HTTP response, typically with `Content-Type: text/event-stream`; the server pushes events over time while the client mostly receives unidirectional data.
- **gRPC** runs over HTTP/2, encodes messages with Protobuf, and can return an RPC status different from the response's HTTP status.
- **TCP proxy** forwards byte streams between client and upstream; Nginx stream does not need to parse HTTP content inside.
- **UDP proxy** forwards datagrams; UDP has no connection handshake like TCP, and sending once does not prove a datagram reached the backend or produced a response.

Therefore, you must pick protocol-aware tools, verify the exact layer under test, and observe both sides of Nginx. This lesson builds a testing matrix covering handshakes, payloads, timeouts, reconnects, streaming, TLS, logs, and metrics.

### Learning Objectives

After this lesson, you will be able to:

1. Choose appropriate tools for WebSocket, SSE, gRPC, TCP, and UDP.
2. Distinguish open-port checks from proving the application actually works.
3. Test WebSocket handshakes, bidirectional frames, ping/pong, and reconnects.
4. Test SSE response headers, event framing, heartbeats, and buffering.
5. Test gRPC over HTTP/2, reflection, health service, unary, and streaming RPCs.
6. Test TCP proxies with connect checks and payload checks.
7. Test UDP proxies with echo applications or protocol clients such as `dig`.
8. Distinguish TLS termination at Nginx from TLS passthrough via stream.
9. Read access logs, error logs, and stream logs to pinpoint failure points.
10. Build a test matrix covering success, failure, timeout, retry, and concurrency.

## 2. Identifying the Layer Under Test

Before running tools, map the request path:

~~~text
WebSocket / SSE / gRPC client
            |
            | HTTP(S), HTTP/2, Upgrade, stream
            v
         Nginx HTTP
            |
            | proxy_pass / grpc_pass
            v
      Application backend


TCP / UDP client
            |
            | raw TCP connection / UDP datagram
            v
        Nginx stream
            |
            | proxy_pass
            v
       TCP / UDP backend
~~~

A test may target any of these layers:

| Layer | Question to answer | Example tools |
| --- | --- | --- |
| DNS | Which address does the hostname resolve to? | `dig`, `nslookup` |
| TCP connect | Can the client open a TCP connection to Nginx? | `nc`, `ncat`, `socat` |
| TLS | Are certificate, SNI, and ALPN correct? | `openssl s_client`, `curl` |
| HTTP | Are method, path, headers, and status correct? | `curl`, Postman |
| WebSocket | Did Upgrade succeed and do bidirectional frames flow? | `websocat`, `wscat` |
| SSE | Does the response stream stay open and emit events continuously? | `curl -N` |
| gRPC | Do HTTP/2, Protobuf, and RPC methods work? | `grpcurl`, `grpc-health-probe` |
| TCP payload | Does the byte stream reach the backend and respond properly? | `nc`, `socat`, application client |
| UDP payload | Are datagrams forwarded and answered per protocol? | `dig`, `socat`, `nc -u` |
| Nginx internals | Which upstream did the request/session traverse and how long did it take? | access log, error log, stream log |

### 2.1. Distinguishing Listener Checks from Functional Checks

Example:

~~~bash
nc -vz -w 2 nginx.example.test 443
~~~

This command checks TCP connectivity to port 443. It does not prove TLS handshakes, HTTP routing, WebSocket Upgrade, gRPC methods, or backends all work.

Similarly, UDP has no handshake. A tool reporting a datagram was sent does not prove the server received or processed that datagram.

For every test, record:

- Target endpoint: Nginx public listener, internal service, or direct backend.
- Protocol: HTTP/1.1, HTTP/2, WebSocket, SSE, gRPC, TCP, or UDP.
- Expected result: status, headers, messages, frames, RPC status, or payload.
- Deadlines: connect, response, and idle wait times.
- Evidence: client output, Nginx logs, and backend logs.

## 3. Checking Nginx Configuration and Modules Before Testing

Before concluding a protocol is broken, verify the binary includes the required modules and the configuration is loaded.

~~~bash
nginx -v
nginx -V
nginx -t
nginx -T
~~~

- `nginx -v` shows the version.
- `nginx -V` shows build parameters and compiled-in modules.
- `nginx -t` validates syntax and ability to open referenced files.
- `nginx -T` prints the effective configuration, including included files.

Commonly involved modules:

| Feature | Module/configuration |
| --- | --- |
| HTTP reverse proxy and WebSocket | `ngx_http_proxy_module` |
| SSE | `ngx_http_proxy_module` and upstream response streaming |
| gRPC | `ngx_http_grpc_module`; common build flag is `--with-http_grpc_module` |
| HTTP/2 | `ngx_http_v2_module`; build flag is `--with-http_v2_module` |
| TCP/UDP proxy | `ngx_stream_module`; build flag is `--with-stream` |
| Stream TLS termination | `ngx_stream_ssl_module`; build flag is `--with-stream_ssl_module` |

Some modules can be built dynamically. In that case, load the module with `load_module` in the `main` context and ensure the module file matches the binary. Module names/paths vary by package.

For gRPC, verify the binary has the required HTTP/2 and gRPC modules. For TCP/UDP, verify the stream module. Do not infer module presence purely from image or package names.

## 4. Recommended Testing Tools

| Tool | Protocol/capability | When to use |
| --- | --- | --- |
| `curl` | HTTP/HTTPS, headers, uploads, SSE, and HTTP/2 checks | Checking status/headers, downloading responses, watching streams. |
| `websocat` | WebSocket client and data relay | Interactive frames, testing ws/wss, and bidirectional messaging. |
| `wscat` | Terminal WebSocket client | Manual send/receive messages, handshake checks. |
| `grpcurl` | gRPC reflection, unary and streaming RPC | Testing services/methods, Protobuf requests, and RPC statuses. |
| `grpc-health-probe` | gRPC Health Checking Protocol | Checking `SERVING`/`NOT_SERVING` status. |
| `openssl s_client` | TLS, SNI, certificates, and ALPN | Investigating HTTPS, gRPC TLS, or TCP TLS passthrough. |
| `nc`/`ncat` | TCP connect and simple payloads; some builds support UDP | Checking listeners and simple text protocols. |
| `socat` | TCP/UDP relay and sending/receiving payloads | Creating test clients/servers and checking datagrams. |
| `dig` | DNS over UDP/TCP | Testing UDP proxy for DNS and real protocol responses. |
| `tcpdump` | Observing packets on network interfaces | Determining whether packets reach Nginx/backend and responses return. |

Select tool versions supporting the protocol under test. Flag syntax for `nc`/`ncat` and `websocat` can vary across operating systems; check `--help` on the installed build before scripting commands.

## 5. Preparing the Environment and Test Backends

A meaningful test needs a backend with deterministic behavior. Avoid testing against arbitrary backends whose responses are unknown.

Prepare test endpoints or services:

- WebSocket echo: receives a message and echoes back the exact message.
- SSE counter: emits events with `id` and `data` periodically.
- gRPC service: exposes reflection or provides proto files, implements Health service, and has at least one unary RPC.
- TCP echo: reads bytes from the client and sends those bytes back.
- UDP echo or DNS test server: receives datagrams and returns valid protocol responses.

Environment diagram:

~~~text
Test runner
    |
    +----> Nginx public endpoint
    |           |
    |           +----> WebSocket backend
    |           +----> SSE backend
    |           +----> gRPC backend
    |           +----> TCP backend
    |           +----> UDP backend
    |
    +----> Backend direct endpoint (comparison)
~~~

Test the backend directly first to confirm it is healthy. Then run the same test through Nginx. If the direct test succeeds while the Nginx test fails, focus on listeners, locations, proxy directives, headers, TLS, and timeouts.

## 6. Testing WebSocket

WebSocket establishes a long-lived bidirectional connection. With WebSocket over HTTP/1.1, the client sends an Upgrade request; on success, the server returns **101 Switching Protocols**, and both sides exchange WebSocket frames.

### 6.1. Nginx Reverse Proxy Configuration for WebSocket

`Upgrade` and `Connection` are hop-by-hop headers, so they must be forwarded explicitly.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 10.20.1.21:8080;
    }

    server {
        listen 8080;
        server_name ws.example.test;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;

            proxy_read_timeout 1h;
            proxy_send_timeout 1h;
        }
    }
}
~~~

`map` sits in the `http` context. If the client sends no `Upgrade`, `Connection` is set to `close`; if `Upgrade` is present, Nginx forwards `upgrade`.

`proxy_read_timeout` is the maximum interval between two consecutive reads from the upstream. It is not the absolute lifetime of the WebSocket. If there is no data or heartbeat within this window, the connection may close.

### 6.2. Testing WebSocket with websocat

Connect to the endpoint:

~~~bash
websocat -v ws://127.0.0.1:8080/ws/
~~~

With WSS:

~~~bash
websocat -v wss://ws.example.test/ws/
~~~

Once connected, type a message to send and observe the echo response. Press Ctrl+C to close the session.

You can also use `wscat`:

~~~bash
wscat -c ws://127.0.0.1:8080/ws/
~~~

The expected handshake result is `101 Switching Protocols`. With TLS, certificates must be trusted by the client; do not disable TLS verification in production tests.

### 6.3. Testing the Handshake with curl

Curl can send an HTTP Upgrade request to inspect response headers, though it is not a full interactive WebSocket frame tool:

~~~bash
curl --http1.1 -i -N \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  http://127.0.0.1:8080/ws/
~~~

Expect a `101 Switching Protocols` response with corresponding Upgrade headers. Use `websocat` or `wscat` to test frames, ping/pong, and close frames.

### 6.4. WebSocket Test Matrix

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| Valid handshake | `websocat`/`wscat` connects to right path | 101 and client enters connected state. |
| Wrong path | Connect to non-existent path | 404 or response per application routing. |
| Backend down | Stop echo backend in lab | Nginx returns appropriate gateway error and error log notes upstream failure. |
| Send small message | Send short text | Backend receives and echoes exact payload. |
| Send large message | Send payload within system limits | Complete message; if over limit, client gets error/close per policy. |
| Ping/pong | Use ping-capable client or wait for heartbeat | Pong/heartbeat received and connection stays alive. |
| Idle timeout | Send no traffic longer than configured timeout | Connection closes per timeout or stays open via heartbeat. |
| Reconnect | Drop network or restart backend then reconnect | Client detects close and reconnects with backoff. |
| Concurrent clients | Open multiple simultaneous sessions | No connection/file descriptor errors beyond design threshold. |
| WSS | Connect via TLS and right hostname | Certificate, SNI, and handshake all valid. |

### 6.5. Common Failures

- 400/426: Upgrade request or version unacceptable to server.
- 404: location/path mismatch or missing backend route.
- 502: Nginx cannot connect to backend or received invalid response.
- 504/connection closed after idle period: timeout or missing heartbeat.
- Connection opens yet no messages flow: backend protocol/application logic or frame handling bug.
- Fails only through Nginx: check HTTP version, `Upgrade`/`Connection` headers, and proxy timeouts.

WebSocket can use a different mechanism when running over HTTP/2. Do not copy HTTP/1.1 Upgrade configurations verbatim for HTTP/2 extended CONNECT architectures; verify the Nginx version and client/backend capabilities.

The configuration in this section tests WebSocket over HTTP/1.1 Upgrade. Do not assume your Nginx build supports WebSocket extended CONNECT over HTTP/2; if the system requires that mode, explicitly verify feature support in the actual Nginx or gateway version and run matching tests.

## 7. Testing SSE (Server-Sent Events)

SSE uses a long-lived HTTP response for the server to push events server-to-client. Clients typically send `Accept: text/event-stream`, the server responds with `Content-Type: text/event-stream`, and emits text-formatted events.

A simple event:

~~~text
id: 101
event: update
data: {"state":"ready"}

~~~

An event ends with a blank line. Without the blank line, the client may not dispatch the event.

### 7.1. Nginx Configuration for SSE

~~~nginx
upstream sse_backend {
    server 10.20.1.22:8080;
}

server {
    listen 8080;
    server_name events.example.test;

    location /events/ {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;

        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;

        proxy_read_timeout 1h;
    }
}
~~~

`proxy_buffering off` makes Nginx forward response chunks to the client as soon as they arrive from the upstream instead of waiting for full buffers or response completion. This is crucial for event streams.

The backend should return `Content-Type: text/event-stream` and may send `Cache-Control: no-cache`. Upstreams can send `X-Accel-Buffering: no` to ask Nginx to disable buffering for a specific response, unless configuration ignores this header.

Do not confuse `curl -N` with `proxy_buffering off`: `curl -N` disables buffering on curl's side, whereas `proxy_buffering off` controls buffering in Nginx.

### 7.2. Testing SSE with curl

~~~bash
curl -i -N \
  -H 'Accept: text/event-stream' \
  -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8080/events/
~~~

Expect:

- Status 200.
- `Content-Type: text/event-stream`.
- Connection stays open.
- Events appear progressively over time, not batched until the server closes the connection.

To bound test duration on Linux:

~~~bash
timeout 20s curl -i -N \
  -H 'Accept: text/event-stream' \
  http://127.0.0.1:8080/events/
~~~

The command exits after roughly 20 seconds; the client closing when the timer expires does not automatically indicate a server error.

### 7.3. SSE Test Matrix

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| Valid headers | curl with `Accept: text/event-stream` | 200 and matching Content-Type. |
| First event | Observe after opening stream | Event arrives within expected window. |
| Event framing | Check `id`/`event`/`data` and blank line | Client parses event cleanly. |
| Real-time streaming | Compare backend emit time and client receipt time | Not buffered until end of response. |
| Heartbeat | Keep stream open past idle timeout | Comments/heartbeats keep connection alive if supported by app. |
| Reconnect | Disconnect client then reconnect | Server accepts new connection; client can send `Last-Event-ID`. |
| Backend stops | Stop SSE backend | Nginx logs/closes stream; client detects disconnect. |
| Slow client | Read data at controlled slow rate | Observe buffering, memory, and backpressure. |
| TLS | Access over HTTPS | Certificate and stream both valid. |

### 7.4. Last-Event-ID and Reconnect

SSE supports an `id` field in events. Upon reconnect, browser `EventSource` can send a `Last-Event-ID` header so the server resumes from the last received event.

Verify:

1. Receive an event with an `id`.
2. Disconnect the client.
3. Reconnect using a `Last-Event-ID`-capable client or send the header manually.
4. Confirm the backend resumes at the right point or returns an appropriate state.

Nginx forwards request headers to upstreams per standard proxy behavior unless altered by config. The application must still implement event storage/replay logic; Nginx does not manage event IDs itself.

### 7.5. Notes When Testing SSE

- SSE is a long-lived HTTP response, not bidirectional WebSocket.
- `proxy_read_timeout` controls the wait interval between reads from upstream; heartbeats prevent idle timeouts.
- A fronting CDN/load balancer may enforce its own timeout.
- If events arrive in batches, check buffering in the application, Nginx, CDN, and client.
- If a browser receives no events, check `Content-Type`, CORS, TLS, response framing, and DevTools Console/Network tabs.
- Do not use `curl -I` to test an event stream because HEAD does not receive a response body stream.

## 8. Testing gRPC

gRPC typically runs over HTTP/2 and uses Protobuf for message encoding. An RPC can be unary, server streaming, client streaming, or bidirectional streaming.

The Nginx HTTP gRPC module uses the `grpc_pass` directive to forward RPCs to gRPC backends.

### 8.1. gRPC Configuration Over HTTP/2

Example where Nginx terminates TLS at the edge and connects via plaintext HTTP/2 to a backend inside a trusted network:

~~~nginx
upstream grpc_backend {
    server 10.20.1.30:50051;
}

server {
    listen 8443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/server.crt;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        grpc_pass grpc://grpc_backend;
        grpc_set_header Host $host;
        grpc_set_header X-Request-ID $request_id;

        grpc_connect_timeout 3s;
        grpc_send_timeout 30s;
        grpc_read_timeout 30s;
    }
}
~~~

The `http2 on` directive was introduced in Nginx 1.25.1. For older versions, the common syntax is `listen 8443 ssl http2;`; check documentation for your exact version before applying.

`grpc://` uses plaintext HTTP/2 to the upstream. If the upstream uses TLS, configure `grpcs://` and verify certificates/SNI per environment policy.

gRPC timeouts must suit RPC durations. Long-lived streaming RPCs may require longer timeouts and heartbeats/keepalives at the appropriate layer.

### 8.2. Checking HTTP/2 and ALPN

Check TLS ALPN:

~~~bash
openssl s_client \
  -connect grpc.example.test:8443 \
  -servername grpc.example.test \
  -alpn h2
~~~

Expect negotiated protocol `h2`. If HTTP/2 fails to negotiate, gRPC clients may fail even though the TLS handshake succeeded.

You can check HTTP/2 with curl:

~~~bash
curl -v --http2 --cacert ca.crt https://grpc.example.test:8443/
~~~

This checks HTTP/2/TLS capability at the endpoint; it does not replace a valid gRPC RPC.

### 8.3. Testing gRPC with grpcurl

If the backend enables server reflection:

~~~bash
grpcurl -plaintext 127.0.0.1:50051 list
~~~

Through Nginx TLS:

~~~bash
grpcurl -cacert ca.crt grpc.example.test:8443 list
~~~

If the server disables reflection, supply proto files:

~~~bash
grpcurl \
  -plaintext \
  -import-path ./proto \
  -proto service.proto \
  127.0.0.1:50051 \
  package.Service/Method
~~~

Send a unary request:

~~~bash
grpcurl \
  -plaintext \
  -d '{"name":"nginx-test"}' \
  127.0.0.1:50051 \
  package.Greeter/SayHello
~~~

For TLS endpoints with a custom CA, pass `-cacert` pointing to the trusted CA. Do not use certificate verification bypass options in production tests.

### 8.4. Testing the gRPC Health Checking Protocol

If the backend implements `grpc.health.v1.Health`:

~~~bash
grpcurl -plaintext \
  -d '{"service":""}' \
  127.0.0.1:50051 \
  grpc.health.v1.Health/Check
~~~

Or:

~~~bash
grpc-health-probe -addr=127.0.0.1:50051
~~~

Expect status `SERVING`. The Health service must be implemented by the backend; Nginx does not automatically create a gRPC health endpoint.

### 8.5. gRPC Test Matrix

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| HTTP/2 ALPN | `openssl s_client` with `-alpn h2` | Negotiated protocol is `h2`. |
| Reflection | `grpcurl list` | Lists services if reflection enabled. |
| Proto fallback | `grpcurl` with `-proto` and `-import-path` | Loads services/methods from proto. |
| Health | `grpcurl Health/Check` or `grpc-health-probe` | `SERVING` when backend is ready. |
| Unary RPC | `grpcurl` calls method with JSON payload | Receives Protobuf response decoded to JSON. |
| Wrong method | Call non-existent method | Appropriate gRPC status, typically `UNIMPLEMENTED`. |
| Invalid payload | Send JSON violating schema | Client/tool reports encode error or RPC `INVALID_ARGUMENT` per server handling. |
| Backend unavailable | Stop gRPC backend in lab | Gateway error and Nginx error log indicate upstream failure. |
| Server streaming | Call method returning multiple messages | Client receives all messages in order. |
| Client/bidi streaming | Send multiple messages over stream | Backend processes stream properly and returns result. |
| Deadline | Send RPC with short deadline | RPC ends on deadline, typically `DEADLINE_EXCEEDED` if expired. |
| TLS trust | Use right/wrong CA | Right CA succeeds; wrong CA is rejected. |

### 8.6. HTTP Status and gRPC Status Are Different

An RPC can receive HTTP status 200 yet end with a non-OK gRPC status in the `grpc-status` trailer. For example, an application returning `NOT_FOUND` or `UNAVAILABLE` can still use HTTP 200 at the transport layer.

Therefore, do not inspect only the HTTP status in access logs. Use `grpcurl` or a gRPC client to read the RPC status and message. When Nginx logs are needed for troubleshooting, combine request ID, upstream address, timing, and application logs.

### 8.7. Common gRPC Errors

- `UNAVAILABLE`: backend/network unavailable, connection reset, or gateway error.
- `DEADLINE_EXCEEDED`: RPC exceeded deadline or timed out at a hop.
- `UNIMPLEMENTED`: method/service does not exist or routed wrongly.
- `UNAUTHENTICATED` / `PERMISSION_DENIED`: authentication/authorization failure.
- `RESOURCE_EXHAUSTED`: quota, message size, or resource limit reached.
- HTTP 502/504 from Nginx: inspect gRPC upstream connect/read, HTTP/2, and backend logs.

gRPC can use trailers to convey the final status. Standard HTTP tools may not interpret RPC statuses completely.

## 9. Testing TCP Proxies with Nginx Stream

A TCP proxy forwards raw byte streams. Nginx stream does not parse HTTP methods, URIs, or HTTP statuses at the application layer.

### 9.1. TCP Proxy Configuration

The `stream` block sits at the `main` level alongside `http`, not inside `http`.

~~~nginx
stream {
    upstream tcp_backend {
        server 10.20.1.40:9000;
    }

    server {
        listen 9000;
        proxy_connect_timeout 3s;
        proxy_timeout 1m;
        proxy_pass tcp_backend;
    }
}
~~~

- `listen 9000` opens a TCP listener.
- `proxy_connect_timeout` limits time to connect to the upstream.
- `proxy_timeout` limits the interval between two successive read/write operations in the proxy session.
- `proxy_pass` specifies the upstream.

If the stream module is built dynamically, load it in the `main` context. Check `nginx -V` and `nginx -T`.

### 9.2. Testing TCP Connect

~~~bash
nc -vz -w 2 127.0.0.1 9000
~~~

A successful result proves the TCP handshake to the Nginx listener succeeded. It does not prove Nginx can connect to the upstream or that data is forwarded properly.

### 9.3. Testing Payload with a TCP Echo Service

If the backend is an echo service, send a payload:

~~~bash
printf 'hello-nginx\n' | nc -w 2 127.0.0.1 9000
~~~

Expect the backend to echo back the exact payload. Timeout/stdin-close syntax differs across netcat variants; if the command does not terminate cleanly, use `socat` or a protocol-specific client.

With `socat`:

~~~bash
printf 'hello-nginx\n' | socat -T2 - TCP:127.0.0.1:9000
~~~

A TCP service with a binary protocol requires a client that understands its framing, byte order, and handshake. Sending arbitrary text strings is not a valid test for every TCP service.

### 9.4. Testing TLS Passthrough

If the backend terminates TLS itself and Nginx stream merely forwards TCP:

~~~bash
openssl s_client \
  -connect 127.0.0.1:9000 \
  -servername tcp.example.test
~~~

The client performs the TLS handshake straight through Nginx to the backend. The presented certificate is the backend's certificate, not Nginx's HTTP server certificate.

This is TLS passthrough. If Nginx terminates TLS at the HTTP or stream layer, the certificate seen by the client is Nginx's certificate and the upstream leg is configured separately.

### 9.5. TCP Test Matrix

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| Listener open | `nc -vz` Nginx host port | TCP handshake succeeds. |
| Upstream down | Stop backend in lab | Nginx cannot establish upstream session; stream/error log records failure. |
| Payload echo | Send test string to echo backend | Exact bytes returned. |
| Large payload | Send payload within design limits | No data loss/truncation; latency and memory stable. |
| Half-close | Client closes write side while awaiting response | Behavior matches protocol and backend. |
| Idle timeout | Leave session without data | Session closes per `proxy_timeout` or peer timeout. |
| TLS passthrough | `openssl s_client` through stream listener | Handshake and backend certificate valid. |
| Concurrent sessions | Open multiple parallel connections | Does not exhaust `worker_connections`/file descriptors beyond thresholds. |
| Client disconnect | Disconnect client mid-session | Upstream session released per proxy behavior. |

## 10. Testing UDP Proxies with Nginx Stream

UDP forwards individual datagrams, has no handshake, and has no reliable connection concept like TCP. Nginx stream creates logical sessions based on datagram exchanges and timeouts.

### 10.1. UDP Proxy Configuration

Example proxying DNS over UDP:

~~~nginx
stream {
    upstream dns_backend {
        server 10.20.1.53:53;
    }

    server {
        listen 5353 udp;
        proxy_connect_timeout 2s;
        proxy_timeout 5s;
        proxy_responses 1;
        proxy_pass dns_backend;
    }
}
~~~

`listen 5353 udp` opens a UDP listener. `proxy_responses 1` tells Nginx to expect one response datagram from the upstream per logical session in this simple DNS example. Adjust the value to the protocol; do not apply one fixed response count to every UDP protocol.

### 10.2. Testing UDP DNS with dig

~~~bash
dig @127.0.0.1 -p 5353 example.com A +time=2 +tries=1
~~~

Expect a valid DNS response with proper question/answer sections and DNS status. Compare the same query directly against the DNS backend to separate backend issues from proxy issues.

If the DNS server is configured for TCP fallback on large or truncated responses, test TCP DNS separately on the corresponding TCP listener. UDP and TCP are two distinct test paths.

### 10.3. Testing UDP with socat or netcat

If the backend is a UDP echo service, use `socat`:

~~~bash
printf 'udp-probe\n' | socat -T2 - UDP:127.0.0.1:5354
~~~

Or certain netcat builds:

~~~bash
printf 'udp-probe\n' | nc -u -w 1 127.0.0.1 5354
~~~

These commands prove a round trip only if the server echoes a response and the client receives the payload back. UDP has no handshake; receiving no response could mean packet loss, firewall drops, silent server, or invalid protocol payload.

### 10.4. UDP Test Matrix

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| UDP listener | Send datagram to Nginx port | Packet received; do not infer success solely from send command. |
| DNS query | `dig` via Nginx UDP listener | Valid DNS response received. |
| Backend down | Stop DNS/UDP backend | Query times out; stream log shows session/upstream if logged. |
| Invalid payload | Send protocol-invalid datagram | Backend ignores or returns protocol error; Nginx does not return HTTP status. |
| Response count | Test protocol with known response count | `proxy_responses` matches and session ends cleanly. |
| Timeout | Send datagram when backend does not reply | Session closes per `proxy_timeout` or configured behavior. |
| Packet loss | Simulate packet loss in lab | Measure loss rate and client/protocol retry behavior. |
| Large payload | Send datagram within protocol/path MTU limits | No unexpected fragmentation or packet drops. |
| Concurrent clients | Spawn multiple UDP clients in test env | Session/resource usage remains within limits. |

### 10.5. What UDP Does Not Guarantee

- UDP does not guarantee packet delivery.
- UDP does not guarantee datagram ordering.
- UDP does not automatically retransmit lost packets.
- A successful UDP send on the client only means the datagram was handed to the local network stack.
- No response is insufficient to conclude Nginx failed to forward; packet captures or backend logs are required.

For DNS, NTP, syslog, or other UDP protocols, use protocol-aware clients rather than netcat alone. Determine how many response datagrams a single request can produce.

## 11. TLS Termination vs. TLS Passthrough During Testing

The two architectures have different observation points:

| Architecture | Where is TLS decrypted? | Which certificate does the client see? | What does Nginx understand? |
| --- | --- | --- | --- |
| HTTP reverse proxy TLS termination | Nginx HTTP server | Nginx's certificate | HTTP paths, headers, statuses, and upstreams. |
| Stream TLS termination | Nginx stream with SSL module | Nginx's certificate | Stream-level TCP/TLS sessions; does not automatically parse HTTP. |
| Stream TLS passthrough | Backend | Backend's certificate | Nginx forwards TCP; can use SNI preread if matching module is configured. |
| TLS from Nginx to upstream | Nginx opens outbound TLS connection | Client still sees edge certificate; Nginx must verify upstream certificate per config | Nginx decrypts client-side request then re-encrypts to upstream. |

Test:

- Certificates, hostnames, and SNI.
- TLS protocols/ciphers per policy.
- ALPN `h2` when needed for gRPC.
- Trust chains and expiry.
- Behavior when upstream certificates are invalid.
- Client disconnects and handshake timeouts.
- Logs at the exact TLS termination layer.

Do not treat `-k` or `-insecure` as a pass in production. You may use it in a lab to isolate trust errors from routing errors, while clearly noting that certificate verification was skipped.

## 12. Logging and Metrics When Testing Protocols

### 12.1. HTTP Access Logs

For WebSocket, SSE, and gRPC, HTTP access logs are typically written when the request/response completes or the connection closes. A long-lived WebSocket/SSE session may have no access log entry immediately after the handshake succeeds; the log line appears only when the session ends.

Example format:

~~~nginx
http {
    log_format protocol_test
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" $status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/protocol-access.log protocol_test;
}
~~~

Do not log raw `Authorization`, `Cookie`, tokens, or sensitive query strings. Use request IDs when correlating logs with backends.

### 12.2. Stream Access Logs

TCP/UDP proxies use the stream log module and the `stream` context, not HTTP access log formats.

~~~nginx
stream {
    log_format stream_test
        '$remote_addr [$time_local] '
        '$protocol $status '
        'sent=$bytes_sent received=$bytes_received '
        'session_time=$session_time '
        'upstream=$upstream_addr '
        'connect_time=$upstream_connect_time '
        'upstream_sent=$upstream_bytes_sent '
        'upstream_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-access.log stream_test;

    # upstream/server blocks go here
}
~~~

Stream variables help inspect protocol, byte counts, session duration, and upstreams. For UDP, session log entries do not correspond one-to-one with every datagram; interpret them according to session behavior and protocol.

### 12.3. Metrics to Track

- Active connections and new session rate.
- WebSocket handshake success/failure rate.
- Reconnect counts and abnormal closures.
- Open SSE streams and lifetimes.
- gRPC call rate, RPC statuses, latency, and message sizes.
- TCP connect failures, session durations, bytes sent/received.
- UDP datagram/response rate, timeouts, and packet loss where measurable.
- Nginx worker connections, file descriptors, CPU, and memory.
- Backend queues, connection pools, restarts, and dependency latency.

Nginx access logs are not a complete source for counting individual WebSocket frames or SSE events. For message-level metrics, instrument the application or protocol telemetry.

## 13. Testing Timeouts, Reconnects, and Concurrent Load

Long-lived connections must be tested over time, not just with a single handshake check.

| Protocol | Timeouts to check | Behaviors to test |
| --- | --- | --- |
| WebSocket | `proxy_read_timeout`, LB/CDN timeouts, and heartbeats | Hold idle, send ping/pong, reconnect after disconnect. |
| SSE | `proxy_read_timeout` and fronting proxy timeouts | Hold stream long, heartbeat, `Last-Event-ID`, and slow clients. |
| gRPC | RPC deadlines, `grpc_read_timeout`, client/LB timeouts | Slow unary, long streaming, short/long deadlines. |
| TCP | `proxy_connect_timeout`, `proxy_timeout` | Slow connect, idle, half-close, and backend restart. |
| UDP | `proxy_timeout`, protocol retry/response timeout | No response, slow response, packet loss, and duplicate datagrams. |

### 13.1. Concurrent Load

Ramp session counts gradually and observe:

- Nginx `worker_connections` and file descriptor counts.
- Connection limits at load balancers and backends.
- Memory buffers and temporary file usage.
- CPU under TLS encryption.
- Number of reset or timed-out sessions.
- Backend queues and connection pools.

Never generate heavy load against production endpoints without limits, a test window, and operational approval. In labs, set clear client/session caps and abort if error rates or resources exceed thresholds.

### 13.2. Retries and Idempotency

WebSocket reconnects may open new sessions; applications must define how state recovers. SSE can use `Last-Event-ID`. gRPC clients may retry per service config or application logic. TCP/UDP protocols have their own retry semantics.

Nginx cannot guarantee exactly-once business execution on its own. For write requests or RPCs with side effects, design idempotency keys and retry semantics in the application.

## 14. Comprehensive Release Test Matrix

| Group | Smoke test | Functional test | Failure test | Performance/soak |
| --- | --- | --- | --- | --- |
| WebSocket | Handshake 101 | Text/binary frames, ping/pong, close | Backend down, idle timeout, reconnect | Concurrent long-lived sessions |
| SSE | 200 + event-stream | Event framing, heartbeat, `Last-Event-ID` | Buffering, backend disconnect, timeout | Many long-lived open streams |
| gRPC | HTTP/2 + health SERVING | Unary and streaming methods | Deadline, unavailable, invalid method, TLS trust | RPC concurrency and latency |
| TCP | TCP connect | Echo/protocol payload | Upstream refused/reset, idle timeout | Concurrent sessions and throughput |
| UDP | Protocol query | Echo/DNS response | No response, malformed datagram, packet loss | Datagram rate, loss, and session resources |

A test is marked PASS only after comparing actual outputs against pre-recorded expected results. Never mark pass merely because the client command exited 0; verify actual payload/response/status.

## 15. Testing Workflow in CI/CD

A test pipeline can be divided into stages:

1. Validate Nginx config with `nginx -t`.
2. Start Nginx and test backends in an isolated network.
3. Run HTTP smoke tests per virtual host.
4. Run WebSocket handshake and message echo tests.
5. Run SSE stream and verify events arrive before the deadline.
6. Run gRPC health, unary, and method tests.
7. Run TCP connect and payload echo tests.
8. Run UDP protocol queries or echo round trips.
9. Run controlled failure injection: stop backend, timeout, invalid certificate.
10. Collect access/error/stream logs and correlate request IDs.
11. Run concurrency/soak tests within defined limits.
12. Archive results, Nginx version, module/build flags, and test artifacts.

CI tests should use deterministic backends. If tests rely on public DNS, the Internet, or external services, separate them into integration tests and define behavior when external dependencies are unavailable.

## 16. Lab A: WebSocket and SSE

### 16.1. Preparing Nginx

Configure two upstreams:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    upstream ws_backend {
        server 127.0.0.1:9101;
    }

    upstream sse_backend {
        server 127.0.0.1:9102;
    }

    server {
        listen 127.0.0.1:8080;

        location /ws/ {
            proxy_pass http://ws_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_read_timeout 60s;
        }

        location /events/ {
            proxy_pass http://sse_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection '';
            proxy_buffering off;
            proxy_cache off;
            proxy_read_timeout 60s;
        }
    }
}
~~~

Start two lab backends: a WebSocket echo on port 9101 and an SSE counter on port 9102.

### 16.2. Testing WebSocket

~~~bash
websocat -v ws://127.0.0.1:8080/ws/
~~~

Send multiple messages, observe echoes, ping/pong, and connection closure. Stop the backend and retry connecting to verify gateway errors and logs.

### 16.3. Testing SSE

~~~bash
timeout 15s curl -i -N \
  -H 'Accept: text/event-stream' \
  http://127.0.0.1:8080/events/
~~~

Verify status, `Content-Type`, event IDs, and intervals between events. If events appear only at the very end, check buffering at both the backend and Nginx.

### 16.4. Completion Criteria

- WebSocket receives 101 and echoes messages accurately.
- SSE returns 200, right `Content-Type`, and events arrive progressively over time.
- When the backend stops, the client detects disconnection.
- Nginx logs and backend logs correlate via timestamp/request ID.

## 17. Lab B: gRPC Through Nginx

### 17.1. Preparation

Need a gRPC backend with:

- Reflection or proto files.
- Health service.
- One unary RPC.
- If possible, a server-streaming RPC.

Nginx listens with TLS/HTTP2 on a lab port and uses `grpc_pass` to the backend.

### 17.2. Testing the Backend Directly

~~~bash
grpcurl -plaintext 127.0.0.1:50051 list
~~~

If reflection is disabled, pass `-proto` and `-import-path`. Check health:

~~~bash
grpcurl -plaintext \
  -d '{"service":""}' \
  127.0.0.1:50051 \
  grpc.health.v1.Health/Check
~~~

### 17.3. Testing Through Nginx

~~~bash
grpcurl -cacert ca.crt grpc.example.test:8443 list
~~~

Invoke a unary method using the matching proto:

~~~bash
grpcurl -cacert ca.crt \
  -d '{"name":"nginx-lab"}' \
  grpc.example.test:8443 \
  package.Greeter/SayHello
~~~

### 17.4. Completion Criteria

- TLS handshake and ALPN `h2` succeed.
- Reflection or proto descriptor loads properly.
- Health service reports `SERVING`.
- Unary RPC returns the expected response.
- When the backend stops, the client receives an RPC/gateway error and logs contain upstream evidence.
- Short deadlines produce reproducible timeout results.

## 18. Lab C: TCP and UDP Stream Proxy

### 18.1. Preparing the TCP Echo Backend

Run a TCP echo server in the lab environment on port 9201. Nginx stream configuration:

~~~nginx
stream {
    upstream tcp_echo_backend {
        server 127.0.0.1:9201;
    }

    server {
        listen 9200;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
        proxy_pass tcp_echo_backend;
    }
}
~~~

### 18.2. Testing TCP

~~~bash
nc -vz 127.0.0.1 9200
printf 'tcp-probe\n' | socat -T2 - TCP:127.0.0.1:9200
~~~

Confirm the echoed payload matches sent data. Stop the backend and retry; inspect the stream error log.

### 18.3. Preparing the UDP DNS Backend

Example Nginx forwarding to a lab DNS resolver:

~~~nginx
stream {
    upstream dns_backend {
        server 127.0.0.1:5353;
    }

    server {
        listen 5354 udp;
        proxy_timeout 3s;
        proxy_responses 1;
        proxy_pass dns_backend;
    }
}
~~~

Do not reuse a listener port already declared in another server block. When combining the TCP and UDP examples into one file, place all `upstream` and `server` blocks inside a single `stream` context.

### 18.4. Testing UDP

~~~bash
dig @127.0.0.1 -p 5354 example.com A +time=2 +tries=1
~~~

Compare responses when querying the backend directly versus through Nginx. If it times out, check UDP listener, firewall, routing, upstream DNS, and packet captures.

### 18.5. Completion Criteria

- TCP connect to Nginx listener succeeds.
- TCP echo returns the exact payload.
- UDP DNS query receives a valid DNS response.
- When backend does not respond, client times out within the expected limit and Nginx stream logs record the session.
- Distinguish TCP connect failures from UDP non-responses.

## 19. Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| WebSocket does not get 101 | Missing Upgrade/Connection headers, wrong HTTP version, or wrong route | `websocat -v`, Nginx config, and upstream logs. |
| WebSocket 101 yet no messages | Backend/frame logic or client sending invalid payload | Test backend directly and try another client. |
| WebSocket closes after idle period | `proxy_read_timeout` or CDN/LB timeout | Check heartbeats and timeouts at every hop. |
| WebSocket 502 | Backend not listening on port or connection reset | Error log, upstream address, and backend listener. |
| SSE returns 200 yet no events | Backend not emitting events, wrong Content-Type, or framing error | `curl -iN` directly to backend. |
| SSE events arrive in bursts | Buffering at Nginx, upstream, CDN, or application | `proxy_buffering off`, `X-Accel-Buffering`, and check each hop. |
| SSE disconnects periodically | Idle timeout or missing heartbeat | Check `proxy_read_timeout` and LB/CDN timeouts. |
| SSE reconnect misses events | Application fails to handle `Last-Event-ID` | Check event IDs and backend replay logic. |
| gRPC reports protocol error | HTTP/2/ALPN not negotiated or wrong upstream protocol | `openssl s_client -alpn h2`, `grpcurl`, and `http2` config. |
| `grpcurl list` fails | Reflection disabled or missing descriptor | Use proto file with `-import-path`/`-proto`. |
| gRPC `UNAVAILABLE` | Backend/network unavailable or gateway failure | `grpcurl` direct, Nginx error log, backend health. |
| gRPC `DEADLINE_EXCEEDED` | Client deadline or proxy/upstream timeout | Compare RPC deadline and `grpc_read_timeout`. |
| gRPC HTTP 200 yet RPC fails | Non-zero `grpc-status` trailer | Use `grpcurl`/gRPC client to read RPC status. |
| TCP connect works yet payload fails | Only listener is up; protocol/backend broken | Test echo/protocol directly against backend. |
| TCP connect refused | Listener not running or wrong port | `ss -lntp`, `nginx -T`, stream error log. |
| TCP session closes on idle | `proxy_timeout` or backend/client timeout | Check idle intervals and protocol keepalives. |
| TLS passthrough presents wrong cert | SNI/backend routing or TLS terminated at wrong layer | `openssl s_client` with `-servername`, check stream routing. |
| UDP client sends yet gets no response | UDP has no handshake; backend/firewall/protocol may be silent | `dig`/`socat` against echo server, `tcpdump` at Nginx and backend. |
| UDP DNS query times out | Wrong upstream/port, UDP firewall, or DNS backend silent | `dig` directly to backend, `tcpdump` UDP port 53. |
| UDP responses lost | Packet loss, NAT/timeout, or wrong response count | Capture both sides, check `proxy_responses` and `proxy_timeout`. |
| Stream log missing expected entries | Viewing HTTP access log or session still open | Check stream `access_log` and session state. |
| Nginx reports unknown directive `grpc_pass` | gRPC module absent or unloaded | `nginx -V`, `load_module`, and `nginx -t`. |
| Nginx reports unknown directive `stream` | Stream module absent or unloaded | `nginx -V`, `load_module`, and module packages. |

### Short Diagnostic Workflow

1. Identify the exact protocol and listener under test.
2. Check DNS and TCP connectivity if the protocol runs over TCP.
3. For TLS, verify certificate, SNI, and ALPN.
4. Check effective config with `nginx -T` and syntax with `nginx -t`.
5. Test the backend directly with a client of the same protocol.
6. Test through Nginx with the exact same payload and timeouts.
7. Read HTTP access/error logs or stream logs in the right context.
8. Correlate backend logs, request IDs, timestamps, and upstream addresses.
9. Check timeouts, buffering, reconnects, retries, and resource limits.
10. Re-test after fixing and record expected/actual results.

## 20. Pre-Release Testing Checklist

### Configuration and Environment

- [ ] Nginx version and required modules confirmed.
- [ ] `nginx -t` passes and `nginx -T` reflects intended configuration.
- [ ] Listeners, ports, protocols, and TLS termination match architecture.
- [ ] Test backends behave deterministically and can be tested directly.
- [ ] DNS, firewalls, and routes verified from the right network namespace.

### WebSocket

- [ ] Handshake returns 101.
- [ ] Bidirectional messages and large payloads within limits work.
- [ ] Ping/pong, close, and reconnects tested.
- [ ] Idle timeouts and heartbeats appropriate.
- [ ] TLS/WSS certificates and SNI valid.

### SSE

- [ ] Response returns 200 and `Content-Type: text/event-stream`.
- [ ] Events have valid framing and arrive progressively.
- [ ] Buffering controlled at Nginx and other proxies.
- [ ] Heartbeat, idle timeout, and `Last-Event-ID` tested.
- [ ] Backend disconnect and client reconnect behave as expected.

### gRPC

- [ ] HTTP/2 and ALPN `h2` succeed.
- [ ] Reflection or proto files configured.
- [ ] Health service reports `SERVING`.
- [ ] Unary and required streaming modes tested.
- [ ] RPC status/trailers, deadlines, and TLS trust verified.

### TCP/UDP

- [ ] TCP connect and payload/protocol tests run separately.
- [ ] TCP timeouts, idle, half-close, and backend failures tested.
- [ ] UDP tests use protocol clients or verifiable echo responses.
- [ ] UDP send success is not treated as round-trip success.
- [ ] UDP timeouts, packet loss, and response counts evaluated.
- [ ] Stream logs enabled and read in the right context.

### Operations

- [ ] Access/error/stream logs capture needed data without leaking credentials.
- [ ] Connection, latency, error rate, and resource metrics monitored.
- [ ] Concurrency/soak tests kept within safe bounds.
- [ ] Failure tests have rollback plans and stay scoped.
- [ ] Test results archived alongside Nginx version, image, and config.

## 21. Exercises and Self-Check Questions

### Exercise 1. Choosing Tools

One endpoint accepts WebSocket, one SSE, one gRPC service, and one DNS UDP proxy. Select the right tool for each endpoint and state what outcome to observe.

### Exercise 2. WebSocket Handshake

A WebSocket client gets 400 instead of 101. Which Nginx headers and directives should you check? Why does `proxy_http_version 1.1` matter for HTTP/1.1 Upgrade?

### Exercise 3. WebSocket Idle

WebSocket connects successfully yet closes after 60 seconds of inactivity. Design checks for `proxy_read_timeout`, CDN/LB timeouts, and heartbeats.

### Exercise 4. SSE Buffering

`curl -N` receives events only when the backend closes the response. Design tests to isolate whether buffering occurs in the application, Nginx, or CDN.

### Exercise 5. SSE Reconnect

A client reconnects yet misses events. Describe how `id` and `Last-Event-ID` work, along with the application's responsibility.

### Exercise 6. gRPC HTTP/2

TLS handshake succeeds yet `grpcurl` reports a protocol error. Outline how to check ALPN `h2`, Nginx HTTP/2 listener, and the gRPC module.

### Exercise 7. gRPC Status

Nginx access logs show HTTP 200 while the client gets gRPC `NOT_FOUND`. Explain why both observations can simultaneously be true.

### Exercise 8. gRPC Reflection

`grpcurl list` fails even though the server serves RPCs. Show how to invoke a method using proto files and describe the required files/import paths.

### Exercise 9. TCP Proxy

`nc -vz` to Nginx succeeds yet the application receives no payload. Design direct backend tests, payload echo, stream logs, and packet captures.

### Exercise 10. UDP Proxy

`nc -u` sends a datagram without errors yet the client gets no response. Why can't you conclude the UDP proxy works? Use `dig` or an echo server to verify round trips.

### Exercise 11. TLS Passthrough

A client connects over TCP successfully yet receives the wrong certificate. Check SNI and determine whether TLS terminates at Nginx or the backend.

### Exercise 12. Release Testing

Design a test matrix including smoke, functional, negative, timeout, and soak tests across all five protocols. Define measurable PASS/FAIL criteria.

### Self-Check Questions

1. Why does HTTP GET 200 not prove WebSocket works?
2. Which status code does a successful WebSocket HTTP/1.1 handshake return?
3. Why is `proxy_http_version 1.1` required for HTTP/1.1 Upgrade?
4. Are `Upgrade` and `Connection` hop-by-hop headers?
5. Does `proxy_read_timeout` measure total WebSocket lifetime or the idle gap between reads?
6. What purpose do ping/pong and heartbeats serve?
7. How does SSE differ from WebSocket in data transmission direction?
8. What structure terminates an SSE event?
9. Why does `curl -N` not replace `proxy_buffering off`?
10. In what situation is `Last-Event-ID` used?
11. Which transport does gRPC typically use?
12. What does ALPN `h2` confirm?
13. Which server feature does `grpcurl list` depend on?
14. When reflection is off, how does `grpcurl` use proto files?
15. Which status does the gRPC Health Checking Protocol report when ready?
16. Can HTTP 200 accompany a gRPC error status?
17. How does `grpc_read_timeout` differ from an RPC deadline?
18. Does a TCP connect check prove payloads reach the backend?
19. At which processing layer does Nginx stream differ from Nginx HTTP?
20. Why does the `stream` block not sit inside the `http` block?
21. Does UDP have a handshake?
22. Why does UDP send success not prove the server received the packet?
23. What does `proxy_responses` control in UDP stream proxying?
24. When should `dig` be used instead of netcat?
25. How does TLS passthrough differ from TLS termination?
26. How can `openssl s_client` verify SNI and ALPN?
27. How do HTTP access logs differ from stream access logs?
28. Why might WebSocket/SSE session logs appear only when the connection ends?
29. Which resources must be monitored during concurrent load tests?
30. Why test the backend directly before testing through Nginx?

## 22. Key Knowledge to Remember

- Choose tools per protocol: `websocat`/`wscat` for WebSocket, `curl -N` for SSE, `grpcurl`/`grpc-health-probe` for gRPC, `nc`/`socat` for TCP, and `dig` or a UDP echo client for UDP.
- Open-port checks verify only part of the path; verify handshakes, payloads, and application responses.
- WebSocket HTTP/1.1 requires `Upgrade`/`Connection` headers and HTTP/1.1 proxying; timeouts must suit heartbeat/idle behavior.
- SSE is a unidirectional HTTP response stream; check `Content-Type`, event framing, proxy buffering, heartbeats, and `Last-Event-ID`.
- gRPC requires HTTP/2, Protobuf, and RPC statuses; HTTP 200 does not mean RPC status `OK`.
- `grpcurl` needs reflection or proto descriptors; health checks work only if the backend implements the gRPC Health service.
- Nginx stream proxies forward TCP/UDP at the transport layer; the `stream` block lives outside the `http` block.
- TCP needs both connect and payload verification; UDP needs round-trip verification via protocol-aware clients or echo services.
- UDP has no handshake and guarantees neither delivery nor order; a successful send does not prove backend processing.
- TLS passthrough forwards TLS to the backend; TLS termination decrypts at Nginx. SNI, certificates, and ALPN must be tested at the right layer.
- HTTP access logs and stream access logs serve two distinct contexts; long-lived WebSocket/SSE connections may log only upon session termination.
- Combine client outputs, Nginx logs, backend logs, packet captures, and metrics before concluding.
- Test matrices must include smoke, functional, failure, timeout, reconnect, and concurrency/soak tests within safe limits.

### Official References for Cross-Checking

- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html
- Nginx — Proxy module: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — gRPC module: https://nginx.org/en/docs/http/ngx_http_grpc_module.html
- Nginx — HTTP/2 module: https://nginx.org/en/docs/http/ngx_http_v2_module.html
- Nginx — Stream module: https://nginx.org/en/docs/stream/ngx_stream_core_module.html
- Nginx — Stream proxy module: https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html
- Nginx — Stream log module: https://nginx.org/en/docs/stream/ngx_stream_log_module.html
- MDN — Server-Sent Events: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events
- gRPC — Core concepts: https://grpc.io/docs/what-is-grpc/core-concepts/
- grpcurl: https://github.com/fullstorydev/grpcurl
- websocat: https://github.com/vi/websocat
- OpenSSL — s_client: https://docs.openssl.org/3.0/man1/openssl-s_client/

Hostnames, IPs, ports, timeouts, and backends in examples are illustrative only. Before production, verify modules/build flags, Nginx version, TLS trust, timeouts across all hops, and actual backend behavior; run protocol-specific tests and cross-check both client outputs and logs before marking a release PASS.
