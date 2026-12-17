# Operating WebSocket, SSE, and gRPC Through a Reverse Proxy

## 1. Lab Objectives and Practical Context

An Nginx reverse proxy can sit in front of multiple backends and forward different application protocols. WebSocket maintains a bidirectional connection after an HTTP Upgrade; Server-Sent Events (SSE) pushes a unidirectional event stream from server to client; gRPC uses HTTP/2, protobuf, and trailers to execute RPCs.

These three protocols have different connection lifecycles and data transport patterns. Standard HTTP proxy settings may fall short:

- WebSocket requires forwarding Upgrade and Connection headers, speaking HTTP/1.1 to the upstream, and setting timeouts suitable for long-lived connections.
- SSE requires streaming the response, disabling response buffering, and ensuring the backend flushes every event.
- gRPC requires HTTP/2 on the client side and the `grpc_pass` directive for Nginx to forward RPCs to a gRPC backend.

This hands-on lab builds a setup with three independent backends and one Nginx reverse proxy. You will send WebSocket echoes, receive SSE events, and call unary/server-streaming gRPC through Nginx. The lab uses local HTTP for WebSocket/SSE and TLS + HTTP/2 for gRPC to highlight protocol requirements clearly.

This lesson belongs to the **Hands-on Lab** chapter of the **NETWORK_PROXY_NGINX** module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

### Expected Outcomes

After completing this lab, you will be able to:

1. Describe request and protocol paths between client, Nginx, and backends.
2. Configure WebSocket proxying with Upgrade, Connection, and HTTP/1.1.
3. Keep SSE responses streaming event-by-event by disabling proxy buffering.
4. Configure a TLS/HTTP/2 listener and `grpc_pass` for gRPC.
5. Test WebSocket, SSE, unary gRPC, and server-streaming gRPC with appropriate clients.
6. Distinguish errors caused by handshakes, timeouts, buffering, TLS, and gRPC statuses.
7. Read access/error logs to pinpoint issues in Nginx versus upstreams.
8. Apply security and operational practices for long-lived connections.

## 2. Lab Architecture

~~~text
                         Client tools
              +--------------+--------------+
              |              |              |
            wscat           curl          grpcurl
              |              |              |
           ws://          http://         https://
              |              |              |
              +--------------+--------------+
                             |
                    Nginx reverse proxy
                    127.0.0.1:18080
                    127.0.0.1:18443
                             |
             +---------------+---------------+
             |               |               |
          /ws/            /events       /demo.Greeter/
             |               |               |
        WebSocket             SSE          gRPC HTTP/2
        backend:9001      backend:9002    backend:9003
~~~

Routes in the lab:

| Client URL | Client-Side Protocol | Nginx Directive | Backend |
| --- | --- | --- | --- |
| ws://127.0.0.1:18080/ws/ | HTTP/1.1 Upgrade then WebSocket | proxy_pass | websocket:9001 |
| http://127.0.0.1:18080/events | HTTP streaming | proxy_pass, proxy_buffering off | sse:9002 |
| https://localhost:18443/demo.Greeter/SayHello | TLS + HTTP/2 + gRPC | grpc_pass | grpc:9003 |
| https://localhost:18443/demo.Greeter/WatchEvents | TLS + HTTP/2 + gRPC streaming | grpc_pass | grpc:9003 |

Nginx and all three backends share a Docker Compose network. Only Nginx publishes ports to the host loopback; backend ports are not published directly. This ensures requests genuinely traverse the reverse proxy.

## 3. Differences Between WebSocket, SSE, and gRPC

| Characteristic | WebSocket | SSE | gRPC |
| --- | --- | --- | --- |
| Transmission direction | Bidirectional | Server to client | Unary or bidirectional streaming per RPC |
| Typical transport | TCP via HTTP Upgrade; WebSocket frames post-handshake | HTTP response stream | HTTP/2 |
| Data format | Text or binary frames | UTF-8 text in event stream format | Protobuf or matching codec |
| Connection | Long-lived | Long-lived | Each RPC uses an HTTP/2 stream |
| Nginx proxy | proxy_pass | proxy_pass | grpc_pass |
| Key settings | Upgrade/Connection, proxy_http_version 1.1 | proxy_buffering off, timeouts and flush | HTTP/2, grpc_pass, grpc timeouts |
| Test clients | wscat, websocat | curl -N, browser EventSource | grpcurl, generated client |

### 3.1. WebSocket Handshake

The client starts with an HTTP/1.1 request carrying headers such as:

~~~http
GET /ws/ HTTP/1.1
Host: localhost
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: ...
~~~

If the handshake is valid, the server returns status `101 Switching Protocols` and the connection switches to WebSocket frames. From then on, client and server exchange data bidirectionally over the same connection.

`Upgrade` and `Connection` are hop-by-hop headers. A reverse proxy must explicitly set them when forwarding requests upstream; do not assume they pass through automatically like ordinary headers.

### 3.2. SSE Event Stream

SSE uses an HTTP response with Content-Type `text/event-stream`. Each event can take the form:

~~~text
id: 17
event: update
data: {"state":"ready"}

~~~

A blank line terminates an event. Lines starting with a colon are comments and can act as heartbeats. Browser clients typically consume SSE via `EventSource`; `curl` can display the stream for manual testing.

SSE is a one-way stream from server to client. If the application needs clients to send data back, use a separate HTTP endpoint or a bidirectional protocol such as WebSocket/gRPC streaming.

### 3.3. gRPC and HTTP/2

gRPC maps RPC methods onto HTTP/2 streams. Request paths typically take the form:

~~~text
/package.Service/Method
~~~

Payloads are typically protobuf-framed; responses can conclude with `grpc-status` in HTTP/2 trailers. Consequently, HTTP status 200 does not guarantee the RPC succeeded: inspect gRPC status and message using `grpcurl` or a gRPC client.

Nginx uses `grpc_pass` to forward requests to gRPC upstreams. The standard HTTP `proxy_pass` directive does not substitute for `grpc_pass` on gRPC services.

## 4. Preparing the Environment

Required:

- Docker Engine and Docker Compose plugin.
- OpenSSL to generate lab certificates.
- `wscat` or `websocat` to test WebSocket.
- `curl` to test SSE.
- `grpcurl` to test gRPC.

If you lack `wscat` and have Node.js, install it via `npm install -g wscat`. `grpcurl` offers prebuilt binaries or can be installed with Go per the official guide linked at the end. Python does not need to be installed on the host because the Python backends run inside containers.

Check tools:

~~~bash
docker --version
docker compose version
openssl version
curl --version
python3 --version
~~~

Check `grpcurl` and `wscat` if installed:

~~~bash
grpcurl -version
wscat --help
~~~

In Windows PowerShell 5.1, `curl` may be an alias; use `curl.exe` to invoke the curl binary. `mkdir`/`cat` commands in this lesson use POSIX-style shells and can run in WSL or Git Bash. When saving files in an editor, save as UTF-8 without BOM. In Windows PowerShell 5.1, `Set-Content -Encoding utf8` writes a BOM; if using here-strings, select BOM-less encoding via .NET or use PowerShell 7.

## 5. Creating the Directory Structure

From a new working directory:

~~~bash
mkdir -p nginx-stream-lab/app/proto nginx-stream-lab/certs
cd nginx-stream-lab
~~~

Final structure:

~~~text
nginx-stream-lab/
├── compose.yaml
├── nginx.conf
├── certs/
│   ├── lab.crt
│   └── lab.key
└── app/
    ├── Dockerfile
    ├── requirements.txt
    ├── ws_server.py
    ├── sse_server.py
    ├── grpc_server.py
    └── proto/
        └── greeter.proto
~~~

Lab files are strictly for learning and contain no production data or credentials.

## 6. Creating the Backends

### 6.1. Shared Dockerfile

Create `app/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app

ENV PYTHONUNBUFFERED=1
~~~

### 6.2. Declare Dependencies

Create `app/requirements.txt`:

~~~text
websockets==14.2
grpcio==1.68.1
grpcio-tools==1.68.1
~~~

Compose builds the same image for all three backends. Pinning versions helps reproduce lab results across runs; when upgrading dependencies, check compatibility between `grpcio` and `grpcio-tools`.

### 6.3. WebSocket Echo Server

Create `app/ws_server.py`:

~~~python
import asyncio
from websockets.asyncio.server import serve


async def echo(websocket):
    async for message in websocket:
        await websocket.send(f"echo: {message}")


async def main():
    async with serve(echo, "0.0.0.0", 9001):
        print("WebSocket server listening on :9001", flush=True)
        await asyncio.Future()


asyncio.run(main())
~~~

The server receives each WebSocket message and sends back the content prefixed with `echo:`. The `websockets` library sends periodic pings by default to detect dead connections; ping/pong also helps keep connections alive across proxies with inactivity timeouts.

### 6.4. SSE Server

Create `app/sse_server.py`:

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer
import time


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path != "/events":
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        try:
            for number in range(1, 11):
                event = f"id: {number}\ndata: event-{number}\n\n".encode()
                chunk = f"{len(event):X}\r\n".encode() + event + b"\r\n"
                self.wfile.write(chunk)
                self.wfile.flush()
                time.sleep(1)

            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            print("SSE client disconnected", flush=True)

    def log_message(self, fmt, *args):
        print("sse:", fmt % args, flush=True)


HTTPServer(("0.0.0.0", 9002), Handler).serve_forever()
~~~

The server emits 10 events, one second apart. The body is split into HTTP/1.1 chunks and flushed after each event so streaming can be observed. The `X-Accel-Buffering: no` header also tells Nginx not to buffer the response; the location block still explicitly sets `proxy_buffering off`.

This is a simple demo server handling one request sequentially at a time. Production applications need a server with appropriate concurrency, heartbeats, reconnect semantics, and subscriber management.

### 6.5. Define the gRPC Service

Create `app/proto/greeter.proto`:

~~~protobuf
syntax = "proto3";

package demo;

service Greeter {
  rpc SayHello (HelloRequest) returns (HelloReply);
  rpc WatchEvents (WatchRequest) returns (stream Event);
}

message HelloRequest {
  string name = 1;
}

message HelloReply {
  string message = 1;
}

message WatchRequest {
  int32 count = 1;
}

message Event {
  int32 sequence = 1;
  string message = 2;
}
~~~

The service defines one unary RPC `SayHello` and one server-streaming RPC `WatchEvents`. The package name and service/method names are used in gRPC request paths.

### 6.6. Write the gRPC Server

Create `app/grpc_server.py`:

~~~python
from concurrent import futures
import time
import grpc

import greeter_pb2
import greeter_pb2_grpc


class Greeter(greeter_pb2_grpc.GreeterServicer):
    def SayHello(self, request, context):
        name = request.name or "learner"
        return greeter_pb2.HelloReply(message=f"Hello, {name}!")

    def WatchEvents(self, request, context):
        count = max(0, min(request.count, 10))
        for number in range(1, count + 1):
            if not context.is_active():
                return
            yield greeter_pb2.Event(
                sequence=number,
                message=f"event-{number}"
            )
            time.sleep(1)


server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
greeter_pb2_grpc.add_GreeterServicer_to_server(Greeter(), server)
server.add_insecure_port("0.0.0.0:9003")
server.start()

print("gRPC server listening on :9003", flush=True)
server.wait_for_termination()
~~~

The backend listens on plaintext HTTP/2 inside the Docker network. TLS is terminated at Nginx on the client side; Nginx uses `grpc_pass grpc://` to proxy HTTP/2 to the backend. In production, TLS/mTLS can be used between proxy and backend when internal security policies require it.

## 7. Configuring the Nginx Reverse Proxy

### 7.1. Create nginx.conf

Create `nginx.conf` in the lab root directory:

~~~nginx
worker_processes auto;
pid /var/run/nginx.pid;
error_log /dev/stderr info;

events {
    worker_connections 1024;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server websocket:9001;
    }

    upstream sse_backend {
        server sse:9002;
    }

    upstream grpc_backend {
        server grpc:9003;
    }

    log_format protocol_lab
        '$remote_addr [$time_local] "$request" $status '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time';

    access_log /dev/stdout protocol_lab;

    server {
        listen 8080;
        server_name localhost;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 1h;
            proxy_send_timeout 1h;
        }

        location = /events {
            proxy_pass http://sse_backend;
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header Connection "";

            proxy_buffering off;
            proxy_cache off;
            gzip off;

            proxy_read_timeout 75s;
        }

        location / {
            return 404;
        }
    }

    server {
        listen 8443 ssl;
        http2 on;
        server_name localhost;

        ssl_certificate /etc/nginx/certs/lab.crt;
        ssl_certificate_key /etc/nginx/certs/lab.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location /demo.Greeter/ {
            grpc_pass grpc://grpc_backend;
            grpc_set_header Host $host;

            grpc_read_timeout 1h;
            grpc_send_timeout 1h;
        }

        location / {
            return 404;
        }
    }
}
~~~

Key highlights:

- `map` produces the right `Connection` value: `Upgrade` when the client sends an `Upgrade` header, and `close` when absent.
- WebSocket uses `proxy_http_version 1.1` and forwards `Upgrade`/`Connection`.
- SSE sets `proxy_buffering off` so Nginx forwards events immediately upon receipt from upstream. `proxy_cache off` avoids caching streams; `gzip off` makes flushing easy to observe in the lab.
- gRPC uses a TLS listener with HTTP/2 and `grpc_pass` to the gRPC upstream.
- Access logs record upstream address/status and request timings to aid diagnostics.

The `http2 on` directive was introduced in Nginx 1.25.1. The lab uses the Nginx 1.27 image, which supports this syntax. On older Nginx releases, the common syntax is `listen 8443 ssl http2;`; check version-specific documentation and deprecation warnings before applying.

### 7.2. Why Do Timeouts Differ?

WebSockets keep connections open for long periods. `proxy_read_timeout` is the maximum interval between two consecutive reads from the upstream, not the total session duration. If the application sends no data or pings for longer than the timeout, Nginx may close the connection.

SSE is also a long-lived response. Backends should emit periodic heartbeat comments, e.g.:

~~~text
: keepalive

~~~

The heartbeat interval must be shorter than `proxy_read_timeout` and any idle timeouts on upstream load balancers/CDNs. The lab SSE server emits an event every second, so it never hits the timeout.

gRPC streaming can also be long-lived. `grpc_read_timeout` and `grpc_send_timeout` likewise govern intervals between reads/writes rather than total RPC duration. Clients can set per-RPC deadlines separately.

## 8. Generating a TLS Certificate for the gRPC Listener

The lab uses a self-signed certificate for hostname `localhost`. Create `certs` and run:

~~~bash
mkdir -p certs

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout certs/lab.key \
  -out certs/lab.crt \
  -days 2 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
~~~

The certificate contains Subject Alternative Names for `localhost` and `127.0.0.1`. `grpcurl` commands use the IPv4 loopback address because Compose publishes only on `127.0.0.1`; the `-insecure` flag skips CA verification in this self-signed lab. For full certificate verification, you can trust `lab.crt` and use a hostname/IP matching the SAN.

If OpenSSL does not support `-addext`, configure SANs via an extension file per your installed OpenSSL version's docs. Do not omit SAN and expect clients to verify hostnames solely by Common Name.

Protect `lab.key`. Never commit private keys or use this self-signed certificate in production. Production should use certificates from a trusted CA, automated renewal, and proper private-key access control.

## 9. Creating Docker Compose

Create `compose.yaml` in the root directory:

~~~yaml
services:
  websocket:
    build: ./app
    command: ["python", "/app/ws_server.py"]
    expose:
      - "9001"

  sse:
    build: ./app
    command: ["python", "/app/sse_server.py"]
    expose:
      - "9002"

  grpc:
    build: ./app
    command:
      - sh
      - -c
      - >-
        mkdir -p /tmp/generated &&
        python -m grpc_tools.protoc
        -I/app/proto
        --python_out=/tmp/generated
        --grpc_python_out=/tmp/generated
        /app/proto/greeter.proto &&
        PYTHONPATH=/tmp/generated python /app/grpc_server.py
    expose:
      - "9003"

  nginx:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:18080:8080"
      - "127.0.0.1:18443:8443"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
      - "./certs:/etc/nginx/certs:ro"
    depends_on:
      - websocket
      - sse
      - grpc
~~~

Compose builds the same Dockerfile for all three backends. The `grpc` service generates Python stubs from `greeter.proto` into `/tmp/generated` and then starts the server. Nginx reaches backends by service name on the Compose network; backends need not publish ports to the host.

`depends_on` controls only container startup order and does not guarantee applications are ready to accept connections. If you test immediately after `up` and hit 502 or `UNAVAILABLE`, inspect backend logs and retry once servers report listening.

## 10. Starting Up and Verifying Configuration

In `nginx-stream-lab`:

~~~bash
docker compose config
docker compose build
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Inspect logs:

~~~bash
docker compose logs --tail=100 websocket sse grpc nginx
~~~

Expected:

- WebSocket server listening on :9001.
- SSE server starts listening on :9002.
- gRPC server listening on :9003.
- Nginx reports `configuration file syntax is ok` and `test is successful`.

If Nginx fails to start, check certificate mount errors, upstream names, `http2` syntax, or `nginx.conf`. If backends fail to start, check pip dependencies and gRPC stub generation.

## 11. Testing WebSocket Through Nginx

### 11.1. Connect With wscat

In a new terminal, run:

~~~bash
wscat -c ws://127.0.0.1:18080/ws/
~~~

If the handshake succeeds, the client displays a connected status. Enter:

~~~text
hello nginx
~~~

Expected reply:

~~~text
< echo: hello nginx
~~~

Send a few more messages to confirm bidirectional traffic. Exit with Ctrl+C or the client's quit command.

If using `websocat`:

~~~bash
websocat ws://127.0.0.1:18080/ws/
~~~

Type a line and observe the echo response.

### 11.2. Verify the Handshake

A successful handshake yields response status `101 Switching Protocols`. Use verbose output from wscat/websocat or browser developer tools to inspect request/response headers.

Verify key headers:

- Request contains `Upgrade: websocket`.
- Request contains `Connection: Upgrade`.
- Response has status `101`.
- Valid `Sec-WebSocket-Accept` returned by the server.

If Nginx returns 400, 404, or 502, inspect Nginx and backend logs. A normal HTTP 200 is not a successful WebSocket handshake.

### 11.3. Test Timeouts and Ping/Pong

Keep the connection open for more than a minute. The WebSocket server uses the library's default ping/pong to keep the connection active. If the client or proxy still closes the connection, check `proxy_read_timeout`, `proxy_send_timeout`, application ping intervals/timeouts, load balancer/CDN idle timeouts, and firewall/NAT connection tracking.

Do not reflexively set infinite timeouts. Choose timeouts according to heartbeat rates, session requirements, and resource limits.

## 12. Testing SSE Through Nginx

### 12.1. Receive the Event Stream With curl

Run:

~~~bash
curl -i -N --max-time 15 http://127.0.0.1:18080/events
~~~

The `-N` flag disables output buffering in curl so events appear immediately upon arrival. Expected response begins with:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache
~~~

Then events appear one by one, for example:

~~~text
id: 1
data: event-1

id: 2
data: event-2

id: 3
data: event-3

~~~

The lab sends 10 events roughly one second apart and then closes the response. There is no need for `-L` because the endpoint does not redirect.

### 12.2. Distinguish Streaming from Buffered Responses

Observe display timing. If all 10 events appear at once after roughly 10 seconds, some layer is buffering the response. Verify the Nginx location sets `proxy_buffering off`, the backend flushes after each event, the backend returns `Content-Type: text/event-stream`, the response is not cached, gzip/compression or a CDN is not buffering, and the client disabled output buffering with `curl -N`.

Nginx can buffer differently across locations; confirm requests actually hit `location = /events`. Upstream `X-Accel-Buffering: no` can tell Nginx to disable buffering, yet explicit configuration in the location makes behavior easier to control.

### 12.3. Heartbeats and Reconnects

Browser SSE clients automatically handle reconnects when connections close and can use the `retry` field to suggest wait intervals. Production backends should send heartbeat comments to keep connections alive past idle timeouts and include event IDs so clients can send `Last-Event-ID` on reconnect.

Nginx `proxy_read_timeout` is measured by the period without data from the upstream. If the backend stays silent longer than the timeout, Nginx may close the response. Set the heartbeat interval shorter than timeouts across every proxy layer along the path.

## 13. Testing gRPC Over TLS and HTTP/2

### 13.1. Confirm TLS ALPN Negotiates HTTP/2

Run:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername localhost \
  -alpn h2
~~~

In the output, look for negotiated ALPN protocol `h2`. If ALPN `h2` is absent, inspect the listener, Nginx version, TLS configuration, and OpenSSL client.

### 13.2. Call a Unary RPC

From the `nginx-stream-lab` root directory:

~~~bash
grpcurl -insecure \
  -proto app/proto/greeter.proto \
  -d '{"name":"Nginx"}' \
  127.0.0.1:18443 \
  demo.Greeter/SayHello
~~~

Expected JSON response:

~~~json
{
  "message": "Hello, Nginx!"
}
~~~

`grpcurl` reads the proto file to learn the service schema, sends the RPC over TLS/HTTP2, and displays the protobuf response as JSON. The `-insecure` flag only skips certificate verification in this self-signed lab; it still uses TLS. Never use this flag in production.

### 13.3. Call a Server-Streaming RPC

~~~bash
grpcurl -insecure \
  -proto app/proto/greeter.proto \
  -d '{"count":3}' \
  127.0.0.1:18443 \
  demo.Greeter/WatchEvents
~~~

Expect three response messages sequentially with sequence 1, 2, 3 and messages `event-1`, `event-2`, `event-3`. Each message arrives roughly one second apart.

This is a server-streaming RPC: the client sends one request and receives multiple response messages on the same RPC stream. With bidirectional streaming, both client and server can send multiple messages; define a bidirectional stream RPC in the proto and test with a client that supports it.

### 13.4. HTTP Status and gRPC Status

Never judge an RPC solely by HTTP status. Some gRPC errors are reported in `grpc-status` and `grpc-message` trailers while the HTTP status may still be 200. Use `grpcurl` to inspect RPC codes such as `OK`, `INVALID_ARGUMENT`, `UNAVAILABLE`, or `DEADLINE_EXCEEDED`.

If `grpcurl` reports `Unavailable`, verify Nginx can reach the backend and the backend is listening on the right port. If it reports `DeadlineExceeded`, check client deadlines, `grpc_read_timeout`, backend processing, and network latency.

## 14. Inspecting Logs and Pinpointing Failure Layers

### 14.1. Read Logs by Service

~~~bash
docker compose logs --tail=200 nginx
docker compose logs --tail=100 websocket
docker compose logs --tail=100 sse
docker compose logs --tail=100 grpc
~~~

Nginx's access log includes status, upstream address, upstream status, `request_time`, and `upstream_response_time`. For long-lived connections, log entries are typically written when the request/connection finishes; do not assume logs are missing while a WebSocket/SSE stream is still open.

### 14.2. Verify the Loaded Configuration

~~~bash
docker compose exec nginx nginx -T
docker compose exec nginx nginx -t
~~~

Look for `proxy_http_version`, `proxy_set_header Upgrade`, `proxy_set_header Connection`, `proxy_buffering`, `proxy_read_timeout`, `grpc_pass`, `grpc_read_timeout`, and `http2`.

If host files changed yet the container did not mount them properly or was not reloaded, Nginx may still run the old config. After editing, validate syntax and reload:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

## 15. Production Operational Requirements

### 15.1. TLS and Trust Boundaries

The lab uses `ws://` and `http://` on loopback to simplify observing handshakes and streaming. Production requires WSS and HTTPS to protect data, cookies, tokens, and metadata in transit. For gRPC, use TLS on public listeners; consider mTLS between Nginx and backends if internal security policy requires mutual authentication.

Never use the lab's self-signed certificate in live environments. Manage private keys, certificate renewals, and TLS protocol/cipher settings per organizational policy.

When WebSocket/SSE run over TLS, place their locations inside the HTTPS server block and use `wss://` or `https://` URLs on clients. HTTP/1.1 WebSocket handshakes still need `Upgrade`/`Connection` headers toward upstreams.

### 15.2. Authentication, Authorization, and Origin

- Authenticate clients before accepting a WebSocket upgrade.
- Validate `Origin` against an allowlist when applications run in browsers; `Origin` does not replace authentication.
- Avoid placing bearer tokens in query strings when safer header/cookie options exist, as URLs may appear in logs.
- Enforce authorization per channel/topic and per gRPC method.
- For SSE, protect private streams from shared caches and verify permissions on reconnect.

### 15.3. Resource Control

Long-lived connections hold workers, sockets, and backend resources for extended periods. Ensure:

- Concurrent connection limits per user/IP/tenant where appropriate.
- Consistent inactivity timeouts and heartbeats across client, Nginx, load balancer, and backend.
- Message/frame size limits in the application.
- Rate limits on handshakes and HTTP control endpoints.
- Deadlines on gRPC RPCs and business-aligned stream duration caps.
- Backpressure, queue limits, and policies for slow subscribers or backends.

HTTP request rate limiting does not automatically limit WebSocket message counts after the handshake completes. Frame/message rate limiting must be enforced in the application or a supporting gateway.

### 15.4. Logging and Observability

Do not write sensitive payloads, cookies, authorization tokens, or full gRPC metadata into access logs. Log request ID, route, status, upstream, duration, close reasons if supplied by the app, and message/byte counts in appropriate metrics.

For long-lived connections, request logs usually appear when the stream/session closes. Combine with live metrics to monitor:

- Active WebSocket connections and session duration.
- SSE subscribers, reconnects, events sent, and disconnects.
- gRPC calls by method, status, latency, and stream duration.
- Upstream connection errors, timeouts, and Nginx 5xx counts.
- Memory, file descriptors, and `worker_connections`.

### 15.5. Intermediate Proxy Layers

If Nginx sits behind a CDN or load balancer, verify that layer supports WebSocket, streaming responses, and HTTP/2/gRPC. Check idle timeouts, response buffering, maximum connection durations, TLS termination, and forwarded headers at each hop.

A valid Nginx configuration can still be broken by a CDN buffering SSE, a load balancer prematurely closing WebSockets, or a gateway lacking HTTP/2 gRPC support.

## 16. Extension Exercises

1. **Change WebSocket path:** move the public route from `/ws/` to `/socket/` and confirm the backend still receives the expected request path. Test behavior when `proxy_pass` has and lacks a URI suffix.
2. **Heartbeat experiment:** alter the WebSocket backend's ping interval and `proxy_read_timeout`. Record when idle connections close without traffic.
3. **SSE heartbeats:** add a comment heartbeat every 10 seconds and raise `proxy_read_timeout`. Use `curl -N` to confirm comments arrive steadily.
4. **SSE reconnect:** add event IDs and `Last-Event-ID` support on the backend; disconnect the client and reconnect to confirm events resume from the cursor.
5. **gRPC deadline:** invoke `WatchEvents` with a deadline shorter than the stream duration. Observe `DEADLINE_EXCEEDED` and backend cancellation handling.
6. **gRPC error mapping:** add an RPC returning `INVALID_ARGUMENT` on invalid input. Use `grpcurl` to read gRPC status and compare against HTTP status in Nginx logs.
7. **TLS validation:** import `lab.crt` into a test trust store or pass the matching CA flag in `grpcurl` to verify the certificate without skipping checks.
8. **Access control:** add authentication to the WebSocket handshake and gRPC metadata; confirm requests missing credentials are rejected before processing data.
9. **Capacity test:** open multiple WebSocket clients in a controlled lab and observe active connections, FDs, and memory; never run this test against production endpoints.
10. **Observability:** add request IDs and protocol-specific metrics, then build dashboards for active sessions, error rates, and latency.

## 17. Cleaning Up the Lab

Stop containers:

~~~bash
docker compose down
~~~

If you need to remove lab-built images, list them first and delete only identified lab images. Avoid broad volume-pruning commands. Delete self-signed certificates when no longer needed:

~~~bash
rm -f certs/lab.key certs/lab.crt
~~~

This command deletes only keys/certificates inside the lab directory. Keep source code if you plan to run follow-up exercises.

## 18. Completion Checklist

### WebSocket

1. Client receives a 101 handshake.
2. Nginx forwards Upgrade and Connection.
3. Upstream uses HTTP/1.1.
4. Client-sent messages are echoed back.
5. Timeouts and ping/pong align with idle timeouts of intermediate proxy layers.

### SSE

6. Response carries Content-Type `text/event-stream`.
7. Events arrive individually, not batched into one final response.
8. `proxy_buffering` and caching are disabled on the stream route.
9. Backend flushes events and sends heartbeats when needed.
10. Clients can reconnect by event ID if the application requires it.

### gRPC

11. TLS listener negotiates ALPN `h2`.
12. Nginx uses `grpc_pass` to the HTTP/2 backend.
13. Unary RPC returns the expected response.
14. Server-streaming RPC delivers all messages.
15. Checked `grpc-status`/trailers and deadlines, not just HTTP status.

### Operations

16. Access/error logs identify upstreams and timings.
17. Secrets, cookies, and sensitive payloads are kept out of logs.
18. Authentication/authorization is enforced for each protocol.
19. Timeouts, connection limits, and backend capacity fit the workload.
20. Docker Compose lab was stopped after practice.

## 19. Self-Check Questions

**Question 1.** Which HTTP status does a successful WebSocket handshake return?

**Question 2.** Why does Nginx need `proxy_http_version 1.1` for WebSocket upstreams?

**Question 3.** What kind of headers are `Upgrade` and `Connection` in HTTP proxying?

**Question 4.** What problem does `map $http_upgrade $connection_upgrade` solve?

**Question 5.** Does `proxy_read_timeout` for WebSockets measure total connection duration or the silent interval between reads?

**Question 6.** What Content-Type does SSE use?

**Question 7.** Why is `proxy_buffering off` needed for SSE?

**Question 8.** What does `curl -N` do when testing SSE?

**Question 9.** How do SSE heartbeat comments help?

**Question 10.** How does SSE differ from WebSocket in data transmission direction?

**Question 11.** What HTTP protocol does gRPC normally run over?

**Question 12.** Which Nginx directive forwards RPCs to a gRPC upstream?

**Question 13.** How do `grpc_pass grpc://` and `grpc_pass grpcs://` differ?

**Question 14.** What does ALPN `h2` confirm during a TLS handshake?

**Question 15.** Why does HTTP status 200 not guarantee a gRPC RPC succeeded?

**Question 16.** Where are `grpc-status` and `grpc-message` usually transmitted?

**Question 17.** What does `grpcurl` need the proto file for in this lab?

**Question 18.** How does a unary RPC differ from a server-streaming RPC?

**Question 19.** Why are a client deadline and `grpc_read_timeout` two separate settings?

**Question 20.** Why might a WebSocket access log entry appear only after the socket closes?









## 20. Quick Diagnostic Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| WebSocket returns 404 | Wrong location/path or request hit another virtual host | Check URL `/ws/`, Host, and `nginx -T` |
| WebSocket returns 400/426 | Missing/wrong Upgrade headers or backend rejects Upgrade | Inspect Upgrade, Connection, and `proxy_http_version` |
| WebSocket returns 502 | Nginx cannot connect to websocket backend | `docker compose logs websocket nginx`; check port 9001 |
| WebSocket closes after ~60 seconds | Default idle timeout or another proxy layer | Check `proxy_read_timeout`, heartbeats, and LB timeouts |
| SSE returns 404 | URL doesn't match `/events` or wrong backend route | Check exact location and upstream path |
| SSE events appear all in one batch | Nginx/CDN/client/backend buffering | `proxy_buffering off`, flush, `curl -N`, gzip/cache |
| SSE closes when no events arrive | Heartbeat interval longer than `proxy_read_timeout` | Send comment heartbeats and check idle timeouts |
| SSE returns 502 | Backend not ready or wrong upstream port | Check sse logs and upstream address |
| gRPC returns HTTP 404 | Wrong gRPC service path or request missed gRPC location | Check package/service/method path |
| grpcurl reports Unavailable | Nginx cannot reach backend, wrong protocol, or backend not ready | `grpc_pass`, upstream port, backend log |
| grpcurl reports Unimplemented | Method missing or service registered incorrectly | Check proto and generated server code |
| grpcurl reports DeadlineExceeded | Client deadline or timeout between reads/writes | Check deadline, `grpc_read_timeout`, and backend |
| TLS handshake fails | Wrong cert/key, SAN mismatch, or TLS listener error | nginx error log, `openssl s_client`, cert paths |
| ALPN does not negotiate h2 | HTTP/2 not enabled or mismatched client/server TLS config | Check `http2 on`, Nginx version, and OpenSSL |
| Nginx unknown directive http2 | Nginx image too old for `http2 on` syntax | Use a supported version or corresponding legacy syntax |
| gRPC HTTP status 200 yet RPC failed | `grpc-status` trailer reports application error | Use `grpcurl` and read gRPC status/message |

### Reference Answers

1. 101 Switching Protocols.
2. WebSocket handshakes to upstreams use HTTP/1.1 Upgrade.
3. They are hop-by-hop headers; Nginx must explicitly forward them.
4. Produces `Connection: Upgrade` when the request has an Upgrade header, and `close` when absent.
5. The interval between consecutive reads from the upstream.
6. `text/event-stream`.
7. So events are forwarded as received instead of waiting to fill a buffer.
8. Disables curl's output buffering to display streaming data immediately.
9. Keeps connections alive past idle timeouts and helps detect live connections.
10. SSE is unidirectional server-to-client; WebSocket supports bidirectional communication.
11. HTTP/2.
12. `grpc_pass`.
13. `grpc://` uses plaintext HTTP/2 to the upstream; `grpcs://` uses TLS to the upstream.
14. TLS negotiated application protocol `h2`.
15. gRPC status can report an error in trailers even when HTTP status is 200.
16. In HTTP/2 trailers.
17. So `grpcurl` knows the schema to encode/decode protobuf messages.
18. Unary has one request and one response; server-streaming has one request and multiple responses.
19. Client deadline limits RPC duration on the client side; `grpc_read_timeout` limits silent gaps between upstream reads at the proxy.
20. Access logs are normally written when a request/connection completes, so long-lived connections appear only after closing.

## 21. References

- [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — Upgrade, Connection, and tunneling.
- [Nginx Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy buffering, HTTP version, and timeouts.
- [Nginx ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html) — HTTP/2 listeners.
- [Nginx gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) — `grpc_pass`, headers, and gRPC timeouts.
- [WHATWG Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html) — event stream format, reconnect, and Last-Event-ID.
- [MDN Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events) — EventSource API and SSE usage.
- [WebSocket Protocol, RFC 6455](https://www.rfc-editor.org/rfc/rfc6455) — handshake and WebSocket frames.
- [gRPC over HTTP/2 protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md) — HTTP/2 mapping, messages, and trailers.
- [grpcurl](https://github.com/fullstorydev/grpcurl) — tool for invoking and testing gRPC.
- [Docker Compose documentation](https://docs.docker.com/compose/) — build, networking, and lab lifecycle.









