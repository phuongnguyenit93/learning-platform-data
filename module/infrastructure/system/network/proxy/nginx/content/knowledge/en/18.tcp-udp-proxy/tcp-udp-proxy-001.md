# Boundary Between http and stream Contexts in Nginx

In the **NETWORK_PROXY_NGINX** module, Nginx can serve websites and APIs over HTTP/HTTPS while also forwarding other network protocols such as PostgreSQL, Redis, DNS, syslog, or custom TCP/UDP services. To configure it properly, you need to understand the two top-level contexts **`http`** and **`stream`** in the Nginx configuration tree.

- **`http`** handles HTTP at the application layer. Nginx understands the request line, method, URI, headers, cookies, virtual hosts, and responses; from there it can select `server`, `location`, cache, auth, and proxy backends.
- **`stream`** handles TCP streams or UDP sessions at the transport layer. Nginx forwards network data between the client and the upstream without needing to understand the HTTP content or inner application protocol.

These two contexts share some identically named directives, such as `server`, `upstream`, `listen`, `proxy_pass`, and `access_log`, yet their **meanings, modules, and configuration scopes differ**. Placing an HTTP directive inside `stream`, or vice versa, can cause `nginx -t` to report errors or route traffic at the wrong layer.

This lesson helps you identify the right context before configuring Nginx as a web server, HTTP/HTTPS reverse proxy, or TCP/UDP proxy. The content also connects to virtual hosts, `location`, upstream, load balancing, TLS/SNI, timeouts, logging, and diagnosing backend errors.

After this lesson, you can:

- Read the Nginx configuration tree and distinguish `main`, `events`, `http`, and `stream`.
- Explain why `location`, `server_name`, and `proxy_set_header` belong to HTTP, whereas `proxy_timeout` and `ssl_preread` belong to stream.
- Distinguish an application-layer HTTP reverse proxy from a transport-layer TCP/UDP proxy.
- Configure HTTP virtual hosts and stream servers on separate listeners.
- Recognize conflicts when HTTP and stream attempt to bind the same TCP address/port.
- Distinguish TLS termination in HTTP from TLS passthrough using SNI preread in stream.
- Understand stream TCP sessions and UDP pseudo-sessions, timeouts, and upstream selection.
- Inspect the stream module and dependent modules in the Nginx binary.
- Build a lab running an HTTP server and a TCP proxy side by side on test ports.
- Diagnose context mismatches, missing modules, port conflicts, protocol mismatches, and timeouts.

## 1. The Nginx Configuration Tree and the Position of http/stream

Nginx uses a configuration tree with nested contexts. Directives are only valid in specific contexts; where a directive is placed is part of the configuration's meaning.

Simplified structure:

```nginx
# Main context
worker_processes auto;

events {
    # Event handling
}

http {
    # HTTP module configuration

    upstream web_backend {
        # HTTP upstream peers
    }

    server {
        # HTTP virtual server

        location / {
            # HTTP request routing
        }
    }
}

stream {
    # Stream module configuration

    upstream tcp_backend {
        # TCP/UDP upstream peers
    }

    server {
        # TCP/UDP listener and proxy behavior
    }
}
```

`http` and `stream` are **two sibling top-level contexts**, typically declared inside the main context. `events` is another top-level context. Do not place `stream` inside `http`, do not place `http` inside `stream`, and do not place `location` inside a stream server.

```mermaid
flowchart TD
    M["main context"] --> E["events"]
    M --> H["http"]
    M --> S["stream"]
    H --> HU["upstream (HTTP)"]
    H --> HS["server (HTTP virtual host)"]
    HS --> L["location"]
    S --> SU["upstream (TCP/UDP)"]
    S --> SS["server (stream listener)"]
```

### 1.1. Main context

The main context contains directives that control the process and how Nginx loads configuration, for example:

- `worker_processes`
- `worker_rlimit_nofile`
- `error_log`
- `pid`
- `load_module`

The `events`, `http`, and `stream` blocks are declared at this level. `load_module`, if needed to load a dynamic module, must be placed in the main context, before the contexts that use that module.

### 1.2. Events context

`events` controls certain aspects of worker connection processing:

```nginx
events {
    worker_connections 2048;
}
```

`worker_connections` limits the number of connections each worker can open; HTTP client connections, stream client connections, and upstream connections all need to be counted in capacity planning. This is a connection-layer limit, not the number of HTTP requests or gRPC streams.

### 1.3. HTTP context

`http` holds configuration for the HTTP module:

```nginx
http {
    include mime.types;

    upstream web_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://web_backend;
        }
    }
}
```

Inside the HTTP context you can declare:

- `upstream`: HTTP backend group.
- `server`: HTTP virtual host/listener.
- `location`: chooses how to handle URIs.
- `map`, `log_format`, `limit_req_zone`, `proxy_cache_path`, and many other HTTP settings.

### 1.4. Stream context

`stream` holds TCP/UDP proxy configuration:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 127.0.0.1:19000;
        proxy_pass tcp_backend;
    }
}
```

Inside the stream context you can declare:

- `upstream`: TCP/UDP backend group.
- `server`: TCP or UDP listener and forwarding behavior.
- `map`: variable mapping used within stream.
- `log_format`, `access_log`: TCP/UDP session logging.
- Stream directives such as `proxy_timeout`, `proxy_connect_timeout`, `ssl_preread`.

Stream has no HTTP `location`, HTTP `server_name`, HTTP request method, or HTTP cookie routing.

## 2. Two Contexts Handle Two Different Kinds of Work

| Criterion | `http` | `stream` |
|---|---|---|
| Primary operating layer | Application layer (HTTP) | Transport layer (TCP/UDP) |
| Unit of processing | HTTP request/response | TCP connection or UDP session |
| Understands URI | Yes | No |
| Understands HTTP method | Yes | No |
| Reads HTTP headers/cookies | Yes, after HTTP is decoded | No |
| Virtual host by `server_name` | Yes | No HTTP server_name |
| `location` | Yes | No |
| HTTP cache | Yes | Not an HTTP proxy cache |
| HTTP auth/rate limit | Corresponding HTTP modules | Use appropriate stream/network policies |
| Proxy to HTTP backend | `proxy_pass http://...` | Does not process as an HTTP request |
| Proxy TCP service | Does not use HTTP proxy module | Yes |
| Proxy UDP service | Does not use HTTP proxy module | Yes |
| TLS | HTTP TLS termination | Stream TLS termination or passthrough |
| SNI routing | Selects HTTP TLS virtual server | Can preread SNI to select TCP upstream |
| Log | Request, URI, status, upstream | Protocol/session, bytes, duration, peer |
| Examples | Websites, REST APIs, HTTP/2, gRPC | PostgreSQL TCP, Redis TCP, DNS UDP, syslog UDP |

The core distinction: **HTTP understands HTTP messages; stream forwards data of a network session.**

### 2.1. HTTP proxy knows what the request is asking for

An HTTP request might contain:

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Cookie: session=...
Accept: application/json
```

The Nginx HTTP module can use Host, URI, method, headers, and request variables to:

- Select a virtual host.
- Select a `location`.
- Serve static files.
- Forward to an API/backend.
- Apply auth, rate limiting, or caching.
- Log the request path, status, and processing time.

### 2.2. Stream proxy does not need to understand application content

A TCP client might send bytes to PostgreSQL, Redis, SSH, or a custom protocol. The stream module forwards bytes between the client socket and the upstream socket:

```text
Client TCP socket
      |
      v
Nginx stream listener
      |
      v
TCP upstream socket
      |
      v
Application protocol server
```

Nginx stream does not need to understand SQL, Redis commands, or SSH packets. That lets a stream proxy configuration work across many TCP protocols, but it also means it cannot apply HTTP `location`, read cookies, or cache HTTP responses.

### 2.3. UDP has no TCP connection

UDP does not perform a TCP handshake and does not have persistent connections under TCP semantics. The stream module still manages a **processing session** for datagrams, bound to the client address and lifetime according to Nginx's mechanism.

Therefore, terms like stream session and timeout appear in UDP logs/configurations, but UDP should not be described as a TCP connection. Datagrams can be lost, duplicated, or arrive out of order depending on the network and application.

## 3. Directives with the Same Name but Different Contexts

Some directive names appear in both HTTP and stream. You should not conclude two directives have the same semantics just by looking at their names.

| Directive | In HTTP | In stream |
|---|---|---|
| `server` | HTTP virtual host, usually with `server_name` and `location` | TCP/UDP listener/session handler |
| `upstream` | Group of HTTP backends | Group of TCP/UDP peers |
| `listen` | HTTP listener, e.g. 80/443 | TCP/UDP listener, may include `udp` parameter |
| `proxy_pass` | Forwards an HTTP request to an HTTP upstream | Forwards a TCP stream or UDP session |
| `proxy_connect_timeout` | Timeout to connect to HTTP upstream | Timeout to connect to stream upstream |
| `access_log` | Logs HTTP requests | Logs stream sessions |
| `log_format` | Formats logs with HTTP variables | Formats logs with stream variables |
| `map` | Creates variables in request/HTTP context | Creates variables per stream session |
| `ssl`/certificate directives | TLS for HTTP server | TLS for stream listener, if supported by module |

Having the same name does not mean a directive can be placed in any context. Check the **module and context documented for each directive**.

### 3.1. Example: two kinds of proxy_pass

HTTP:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

Stream:

```nginx
stream {
    server {
        listen 15432;
        proxy_pass database_backend;
    }
}
```

In HTTP, `proxy_pass` resides in `location` and forwards an HTTP request. In stream, `proxy_pass` resides in a stream server and forwards a TCP/UDP session to an upstream.

### 3.2. HTTP-only directives

The following directives are examples belonging to the HTTP module and are not used in a stream server:

- `location`
- `server_name`
- `root`, `alias`, `try_files`
- `proxy_set_header`
- `proxy_cache`, `proxy_cache_key`
- `limit_req_zone`, `limit_req`
- `client_max_body_size`
- `grpc_pass`, `fastcgi_pass`

### 3.3. Stream-only directives

The following directives belong to the stream module or stream submodules:

- `proxy_timeout`
- `proxy_responses` (controls the expected number of upstream datagrams in a UDP session)
- `proxy_requests` (limits the number of client datagrams in a UDP session per configuration)
- `ssl_preread`
- `ssl_preread_server_name` (variable provided by the preread module)
- `proxy_half_close` (manages half-close of a TCP stream, when supported by the version/module)

Do not try to use HTTP's `proxy_read_timeout` instead of `proxy_timeout` in stream, or use `client_body_timeout` to control a UDP session. Choose the directive matching the protocol and context.

## 4. HTTP server and stream server Are Not the Same Type of Server

The word `server` appears in both contexts, but their purpose differs.

### 4.1. HTTP server: virtual host

```nginx
http {
    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass http://api_backend;
        }

        location / {
            root /srv/www/app;
        }
    }
}
```

An HTTP server can be selected by address/port, SNI in the TLS handshake, and HTTP request host name. `location` then selects a handler by URI.

### 4.2. Stream server: transport listener

```nginx
stream {
    upstream postgres_backend {
        server 10.20.0.11:5432;
        server 10.20.0.12:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass postgres_backend;
    }
}
```

The stream server listens on TCP port 15432 and forwards the session to a peer in `postgres_backend`. It does not know whether a request is `SELECT`, `INSERT`, or any SQL operation. Database authentication and authorization remain the responsibility of PostgreSQL and related systems.

### 4.3. No location in stream

The following configuration is invalid:

```nginx
stream {
    server {
        listen 15432;

        location /admin/ {
            proxy_pass postgres_backend;
        }
    }
}
```

A stream server does not receive HTTP URIs to match. If you need to distinguish applications at the transport layer, you can use readable metadata and the corresponding module, such as SNI preread with TLS ClientHello. You cannot use the `/admin/` path in stream to select a backend when the payload is encrypted HTTP/TLS.

## 5. HTTP upstream and stream upstream

Both contexts can declare peer groups using `upstream`, but peers are used for their respective proxy type.

### 5.1. HTTP upstream

```nginx
http {
    upstream web_pool {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
        keepalive 32;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://web_pool;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
        }
    }
}
```

HTTP upstream works alongside HTTP features such as proxy headers, request routing, caching, and HTTP load balancing. `keepalive 32` in an HTTP upstream configures the per-worker cache of idle upstream connections; it is not a cap on total active connections.

### 5.2. Stream upstream

```nginx
stream {
    upstream tcp_pool {
        server 10.20.0.21:5432;
        server 10.20.0.22:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_pool;
    }
}
```

A stream upstream selects a peer to serve a TCP session. Nginx forwards that session's data to the selected peer. It does not re-select a backend for each HTTP request inside a single TCP session.

### 5.3. Load balancing means different things by traffic type

With HTTP, a keep-alive client can send multiple requests and Nginx can select an upstream per request according to the configuration. With stream TCP, a connection session is pinned to the chosen upstream peer; subsequent bytes of that same session continue going to that peer.

With UDP, Nginx manages datagrams according to the stream module's session and timeout/peer selection mechanisms. Do not assume every datagram always triggers an independent new upstream selection.

Algorithms like Round Robin, `least_conn`, or hash should be chosen based on workload characteristics and the module. With stateful TCP protocols, switching backends mid-way can break the session; a stream proxy does not migrate an active TCP session to another peer.

## 6. Modules: HTTP and Stream Must Be Supported Separately

HTTP core is usually available in common Nginx builds, whereas the stream module may not be built or installed in some packages.

Common stream modules:

| Module | Role |
|---|---|
| `ngx_stream_core_module` | Stream context, listeners, upstreams, and TCP/UDP handling |
| `ngx_stream_proxy_module` | TCP/UDP forwarding to upstreams |
| `ngx_stream_ssl_module` | TLS termination and TLS to upstreams in stream |
| `ngx_stream_ssl_preread_module` | Reads certain TLS ClientHello fields such as SNI/ALPN without terminating TLS |

### 6.1. Inspecting the binary

```bash
nginx -v 2>&1
nginx -V 2>&1
```

Inspect the build options. Common compile options include:

```text
--with-stream
--with-stream=dynamic
--with-stream_ssl_module
--with-stream_ssl_preread_module
```

General meaning:

- `--with-stream`: builds the stream module statically into the binary.
- `--with-stream=dynamic`: builds the stream module as a dynamic module.
- `--with-stream_ssl_module`: enables TLS capabilities for stream if appropriately supported/built.
- `--with-stream_ssl_preread_module`: enables the TLS ClientHello preread module.

Not every package uses these exact options; some distributions package modules separately. Check the build/package details of the exact binary running.

### 6.2. Loading a dynamic module

If stream is packaged as a dynamic module, Nginx needs to load it in the **main context**:

```nginx
load_module modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

stream {
    # stream config
}
```

The module path is just an example; the actual location depends on the package and `--modules-path`. Some installations use separate include files to load modules. Do not place `load_module` inside `http` or `stream`.

If the stream module depends on dynamic submodules, those must also be loaded properly per the package. Do not assume a `.so` file exists just because documentation shows an example.

### 6.3. Checking syntax and modules

After verifying the modules:

```bash
nginx -t
nginx -T
```

- `nginx -t`: validates the configuration and many referenced resources.
- `nginx -T`: validates and prints the effective configuration along with included files.

If you see:

```text
unknown directive "stream"
```

either the binary does not support/load the stream module, or you are invoking a different binary than expected.

If you see:

```text
"stream" directive is not allowed here
```

check the block placement. `stream` must be a top-level context, not nested inside `http`.

## 7. Listeners and Address/Port Conflicts

A listener belongs to a transport endpoint. HTTP and stream TCP both use TCP sockets, so two independent blocks cannot bind the same IP address and TCP port as if each block owned its own separate listener.

Conflicting example:

```nginx
http {
    server {
        listen 0.0.0.0:443 ssl;
        server_name app.example.test;
    }
}

stream {
    server {
        listen 0.0.0.0:443;
        proxy_pass tls_backend;
    }
}
```

Both attempt to use TCP `0.0.0.0:443`. This configuration typically causes a bind error on startup/reload or cannot serve as two independent listeners.

### 7.1. Choosing the architecture

| Goal | Suitable implementation |
|---|---|
| Nginx terminates HTTPS and routes by Host/URI | Use HTTP `server { listen 443 ssl; }` |
| Forward intact TLS to multiple TLS backends by SNI | Use a TCP stream listener and `ssl_preread` |
| Public HTTP/HTTPS and TCP database proxy | Use separate listeners, e.g., HTTP 443 and stream TCP 15432 |
| TCP and UDP sharing port number 53 | Separate TCP 53 and UDP 53 listeners can be configured since the transport protocols differ, if the OS and bind addresses allow |
| HTTP on one IP, stream TCP on another IP on the same port | Possible if the two listeners bind two distinct specific IP addresses that exist on the host |

### 7.2. HTTP TLS termination and stream TLS passthrough cannot co-own one socket

With HTTP TLS termination, Nginx receives TLS, decrypts it, and then parses the HTTP request.

With stream TLS passthrough, Nginx accepts the TCP connection, reads part of the ClientHello if preread is enabled, and forwards the raw TLS bytes intact to the backend. The backend is what terminates TLS.

These two architectures require different ownership of the same endpoint. If you want both HTTP termination and TLS passthrough on the same IP:443, another routing layer/architecture must be explicitly designed; you cannot simply declare both listeners binding the same socket.

## 8. HTTP Routing: Nginx Understands Request and Response

HTTP reverse proxy example:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }

        location /health {
            return 200 "ok\n";
        }
    }
}
```

The Nginx HTTP module can:

1. Receive an HTTP request.
2. Select a virtual host by listener, SNI/Host, and server name rules.
3. Select a location by URI.
4. Apply auth, rewrite, rate limiting, or caching.
5. Send the request to an HTTP upstream.
6. Receive the response, process headers/body, and return it to the client.

### 8.1. URI and location

`location /api/` only has meaning inside an HTTP server. Nginx understands the request path and selects a location using exact/prefix/regex rules. Stream has no concept of paths at the transport layer.

### 8.2. Headers and cookies

An HTTP proxy can use:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

These headers are sent to the HTTP backend. A stream proxy does not create HTTP headers or modify cookies because it does not interpret the payload as HTTP messages.

### 8.3. Cache and HTTP status

The HTTP module can use proxy cache, cache keys, response status, and headers such as `Cache-Control`. Stream proxy lacks HTTP response semantics to apply `proxy_cache`; if caching of TCP application data is needed, a component that understands that protocol must be used.

## 9. Stream TCP Proxy: Forwarding a Network Session

A stream TCP proxy can be used for non-HTTP services:

```nginx
stream {
    upstream redis_backend {
        server 10.20.0.31:6379;
    }

    server {
        listen 127.0.0.1:16379;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass redis_backend;
    }
}
```

The client connects to Nginx on port 16379. Nginx connects to the Redis backend and forwards bytes within the TCP session.

### 9.1. One TCP session is bound to one upstream peer

Once Nginx selects a backend for a session, data for that session continues to be forwarded to the chosen peer. Nginx does not inspect individual Redis commands to select a backend per command, nor does it move an open TCP session between peers when load changes.

If routing by Redis command, SQL query, or business message is required, a protocol-aware proxy or an application layer providing that capability is needed.

### 9.2. Client IP and Proxy Protocol

Backends typically only see Nginx's IP address when connections are proxied over plain TCP. If original client info needs to be passed along, you can consider Proxy Protocol when both Nginx and the backend support it and are configured with appropriate trust.

Example:

```nginx
stream {
    server {
        listen 15432;
        proxy_pass database_backend;
        proxy_protocol on;
    }
}
```

The `proxy_protocol on;` directive tells Nginx to send a Proxy Protocol header to the upstream. The backend must be configured to read this format; otherwise, it may treat the header as application data and corrupt the protocol.

Proxy Protocol is not HTTP `X-Forwarded-For`. It is sent at the connection layer before application data. Do not enable it arbitrarily when the backend does not support it.

### 9.3. Half-close and TCP sessions

One TCP side can close its sending direction while still receiving data in the other direction (half-close). For certain protocols, this behavior is important. Stream proxy provides the `proxy_half_close` directive in supported versions to control keeping half-closed connections open.

Do not toggle it by guesswork; verify the backend protocol, Nginx version, and behavior when the client sends FIN. A proxy closing a half-open connection at the wrong moment can cause the application to lose the final response or hold sessions too long.

## 10. Stream UDP Proxy: Datagrams and Session Timeouts

UDP has no handshake like TCP. The Nginx stream module can receive datagrams and forward them to a UDP upstream:

```nginx
stream {
    upstream dns_backend {
        server 127.0.0.1:5353;
    }

    server {
        listen 127.0.0.1:15353 udp;

        proxy_timeout 5s;
        proxy_responses 1;
        proxy_pass dns_backend;
    }
}
```

The example assumes a lab DNS backend receives queries on UDP 5353. The client sends a DNS query to Nginx UDP 15353; Nginx forwards it to the backend.

### 10.1. The udp parameter in listen

`listen 127.0.0.1:15353 udp;` declares a UDP listener. Without `udp`, a stream listener defaults to TCP. TCP and UDP are two distinct transports, so the same port number can host two separate sockets if the bind address/port is allowed by the OS.

### 10.2. A UDP session is not a TCP connection

Nginx manages a session to associate client datagrams with upstream activity and lifetime. `proxy_timeout` in stream controls the inactivity interval between successive read/write operations; it is not an absolute deadline for every query.

`proxy_responses 1;` illustrates the case where one request datagram expects one response datagram. Do not apply this value to every UDP protocol: some protocols return multiple datagrams, return none, or have their own session mechanism.

### 10.3. UDP has its own operational limitations

When using a UDP proxy, consider:

- Datagrams can be lost, duplicated, or arrive out of order.
- Datagram sizes and MTU/path fragmentation limits.
- Concurrent session count and session retention time.
- Expected number of responses per protocol.
- Rate limiting/anti-abuse at the network or application layer.
- Retransmission mechanisms if required by the application; Nginx does not turn UDP into a reliable protocol like TCP.

## 11. TLS in HTTP and stream

TLS can be handled in either context, but behavior after TLS decryption differs.

### 11.1. HTTP TLS termination

```nginx
http {
    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

The HTTP module terminates TLS and then parses the HTTP request. Nginx can select certificates by SNI, read Host, route by URI, process cookies/headers, and proxy to backends.

### 11.2. Stream TLS passthrough with ssl_preread

If you need to forward the TLS handshake intact to the backend, you can use stream and the preread module:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app.example.test   127.0.0.1:9443;
        api.example.test   127.0.0.1:9543;
        default            127.0.0.1:9643;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

Nginx stream reads observable information in the TLS ClientHello, such as SNI, and selects an upstream. The TLS handshake continues to the backend; the backend presents its certificate to the client.

**Nginx stream does not decrypt HTTP in this model.** It cannot select `/api/` or `/admin/`, cannot read cookies, and cannot apply HTTP caching. If the client does not send SNI or SNI is hidden by a mechanism such as Encrypted ClientHello in a compatible environment, SNI-based routing may not have the expected information.

### 11.3. Stream TLS termination

The stream module can also terminate TLS if the build supports it:

```nginx
stream {
    server {
        listen 8443 ssl;

        ssl_certificate /etc/nginx/tls/tcp-service/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/tcp-service/privkey.pem;

        proxy_pass 127.0.0.1:9001;
    }
}
```

In this case, the stream module handles TLS on the listener and forwards decrypted application data to the TCP upstream. It still does not parse HTTP requests itself. If the upstream is an HTTP server, that server receives plaintext HTTP data on the internal port.

### 11.4. Comparing the three TLS handling approaches

| Architecture | Who terminates TLS? | What can Nginx read? | What does the backend receive? |
|---|---|---|---|
| HTTP `listen 443 ssl` | Nginx HTTP module | HTTP request after decryption, Host, URI, headers | HTTP request via upstream |
| Stream `listen 443` + `ssl_preread on` | Backend behind Nginx | Certain ClientHello fields such as SNI/ALPN | Intact TLS handshake/bytes |
| Stream `listen 8443 ssl` | Nginx stream module | TLS session and decrypted TCP data, without parsing HTTP | Plaintext application payload over TCP |

### 11.5. SNI in HTTP differs from SNI preread in stream

In HTTP TLS termination, Nginx selects the TLS virtual server/certificate and then processes the HTTP Host/URI. In stream preread, SNI is only metadata used to pick a TCP upstream; stream does not create HTTP virtual hosts.

Do not confuse the `$ssl_server_name` variable from the HTTP SSL module with `$ssl_preread_server_name` from the stream preread module. They belong to different modules/contexts and are evaluated at different times.

## 12. Timeouts and Logging in Both Contexts

HTTP and stream timeouts reflect different operational units.

| Scenario | HTTP | Stream |
|---|---|---|
| Establishing upstream connection | `proxy_connect_timeout` | `proxy_connect_timeout` |
| Reading upstream response | `proxy_read_timeout` | Do not use this HTTP directive; use `proxy_timeout` |
| Writing request to upstream | `proxy_send_timeout` | Do not use this HTTP directive; use `proxy_timeout` |
| Client sending request headers/body | `client_header_timeout`, `client_body_timeout` | No HTTP headers/body |
| Keeping client keep-alive | `keepalive_timeout` | Not HTTP keep-alive; transport-level TCP/UDP session |
| Logging | HTTP request log | Stream session log |

### 12.1. HTTP timeouts

Example:

```nginx
http {
    server {
        client_header_timeout 10s;
        client_body_timeout 30s;
        send_timeout 30s;

        location /api/ {
            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;
            proxy_pass http://api_backend;
        }
    }
}
```

Read/send timeouts typically measure the interval between successive I/O operations, not the total absolute time for the entire request. For example, a backend continuously sending data within the timeout window can produce a response lasting longer than 60 seconds.

### 12.2. Stream timeouts

```nginx
stream {
    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass tcp_backend;
    }
}
```

`proxy_timeout` controls the time between successive read/write operations in a stream session. It is typically used to manage inactivity for TCP/UDP proxies. A TCP session with steady data can last longer than the timeout value measured from session start.

### 12.3. HTTP access log

```nginx
http {
    log_format http_trace
        'client=$remote_addr '
        'protocol="$server_protocol" '
        'host="$host" '
        'request="$request" '
        'status=$status '
        'request_time=$request_time '
        'upstream="$upstream_addr"';

    access_log /var/log/nginx/http-access.log http_trace;
}
```

HTTP logs can record method, URI, Host, status, request time, and upstream peer. This data is available only because the HTTP module parses the request.

### 12.4. Stream access log

```nginx
stream {
    log_format stream_trace
        'client=$remote_addr '
        'protocol=$protocol '
        'status=$status '
        'sent=$bytes_sent '
        'received=$bytes_received '
        'session_time=$session_time '
        'upstream="$upstream_addr"';

    access_log /var/log/nginx/stream-access.log stream_trace;
}
```

Stream logs record session information such as TCP/UDP protocol, bytes sent/received, duration, and upstream peer. They have no HTTP URI or HTTP response status semantics.

### 12.5. Do not use HTTP logs to draw conclusions about all stream sessions

If a TCP client opens a database connection and holds it for 30 minutes, there will not be an HTTP access log entry for each SQL statement because Nginx stream does not parse SQL. Stream access logs are typically written per session, depending on when the session ends and the log configuration.

## 13. Load Balancing and Health Checking

Both HTTP and stream support upstream groups, but how they interpret traffic differs.

### 13.1. HTTP load balancing

An HTTP proxy can select a peer per request. A keep-alive client can send multiple requests over the same client connection; those requests do not necessarily go to the same upstream unless another affinity/policy is configured.

### 13.2. Stream load balancing

A stream TCP proxy selects a peer per session. A TCP session is stateful; bytes within the same session must go to the same backend for the protocol to work properly. If a backend fails mid-session, Nginx cannot move the rest of the same session to another peer and expect the application to continue normally.

### 13.3. Passive health/failure detection

Peer configuration can use parameters such as:

```nginx
stream {
    upstream tcp_pool {
        server 10.20.0.11:5432 max_fails=2 fail_timeout=10s;
        server 10.20.0.12:5432 max_fails=2 fail_timeout=10s;
    }
}
```

This mechanism is based on upstream communication outcomes as defined by the module; it is not a periodic active health probe. In a group with only one peer, marking a peer failed is limited and does not create a backup backend.

Active health checks from certain commercial products/modules or controllers do not exist automatically just because `upstream` is declared. Verify the specific feature and version.

### 13.4. UDP and load balancing

UDP has no transport-layer connection state, yet Nginx stream still manages a session to process datagrams. Query distribution, response count, inactivity time, and source port can affect session mapping. Test the UDP protocol characteristics directly rather than mechanically applying HTTP request or TCP connection reasoning.

## 14. Common Context Misconfiguration Patterns

### 14.1. Placing location inside stream

Wrong:

```nginx
stream {
    server {
        listen 9000;
        location / {
            proxy_pass backend;
        }
    }
}
```

Reason: a stream server does not parse HTTP URIs.

Fix: if the backend is HTTP, place the listener in `http` and use `location`; if the backend is a TCP protocol, remove `location` and use stream `proxy_pass`.

### 14.2. Placing proxy_set_header inside stream

Wrong:

```nginx
stream {
    server {
        listen 15432;
        proxy_set_header Host $host;
        proxy_pass tcp_backend;
    }
}
```

Reason: `proxy_set_header` belongs to the HTTP proxy module. Stream does not construct HTTP request headers.

Fix: if client metadata needs to be forwarded to a TCP backend, evaluate Proxy Protocol or an application-layer mechanism supported by the backend.

### 14.3. Placing proxy_timeout inside an HTTP location

Wrong:

```nginx
http {
    server {
        location /api/ {
            proxy_timeout 1h;
            proxy_pass http://api_backend;
        }
    }
}
```

Reason: `proxy_timeout` is a stream proxy module directive. HTTP proxy uses directives such as `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout`.

### 14.4. Using grpc_pass inside stream

Wrong:

```nginx
stream {
    server {
        listen 50051;
        grpc_pass grpc_backend;
    }
}
```

Reason: `grpc_pass` belongs to the HTTP gRPC module and processes gRPC requests in the HTTP context. If you want TCP passthrough for a gRPC port, stream can forward the TCP session to the gRPC server, but it will not understand methods, metadata, or gRPC status.

### 14.5. Placing stream inside http

Wrong:

```nginx
http {
    stream {
        server {
            listen 5432;
            proxy_pass database_backend;
        }
    }
}
```

Reason: `stream` is a top-level context and cannot be nested inside `http`.

### 14.6. Using an HTTP upstream inside stream

Do not reference an upstream name just because it was declared in another context. Declare the peer group in the appropriate context:

```nginx
http {
    upstream web_pool {
        server 127.0.0.1:9000;
    }
}

stream {
    upstream tcp_pool {
        server 127.0.0.1:9001;
    }
}
```

Even though the `upstream` syntax looks similar, these are two groups belonging to two different proxy modules. Do not rely on matching names to share groups across contexts.

## 15. Lab: Running an HTTP Server and TCP Stream Proxy in Parallel

This lab creates two separate listeners to observe the boundary between the two contexts:

- HTTP frontend: `127.0.0.1:18080`.
- TCP echo backend: `127.0.0.1:19001`.
- Stream TCP frontend: `127.0.0.1:19002`.
- HTTP server returns text content by URI.
- Stream proxy forwards bytes to the TCP echo backend.

**Requirements:** a Linux test environment with an Nginx build supporting the stream module, curl, netcat, and socat. Ports bind only to loopback. Do not use production configs, PIDs, certificates, or ports.

### 15.1. Prepare the directory

```bash
mkdir -p /tmp/nginx-context-lab/logs
```

Check the module:

```bash
nginx -V 2>&1
```

If the stream module is missing, install the appropriate package/module for your distribution or use a binary with support. Do not add guessed dynamic module paths.

### 15.2. Start the TCP echo backend

In a lab terminal:

```bash
socat -v TCP-LISTEN:19001,bind=127.0.0.1,reuseaddr,fork EXEC:/bin/cat
```

This backend accepts TCP connections and echoes data back. If `socat` is unavailable in your environment, use an equivalent TCP echo server. The backend listens only on loopback for the lab.

### 15.3. Complete Nginx configuration

Save `/tmp/nginx-context-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-context-lab/nginx.pid;
error_log /tmp/nginx-context-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format http_lab
        'HTTP protocol="$server_protocol" '
        'host="$host" request="$request" '
        'status=$status time=$request_time';

    access_log /tmp/nginx-context-lab/logs/http-access.log http_lab;

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        default_type text/plain;

        location / {
            return 200 "HTTP context: uri=$request_uri\n";
        }
    }
}

stream {
    log_format stream_lab
        'STREAM client=$remote_addr '
        'protocol=$protocol status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'duration=$session_time upstream="$upstream_addr"';

    access_log /tmp/nginx-context-lab/logs/stream-access.log stream_lab;

    upstream tcp_echo_backend {
        server 127.0.0.1:19001;
    }

    server {
        listen 127.0.0.1:19002;
        proxy_connect_timeout 3s;
        proxy_timeout 30s;
        proxy_pass tcp_echo_backend;
    }
}
```

The configuration shows:

- `http` and `stream` are two sibling blocks.
- HTTP has `server_name` and `location`.
- Stream has `upstream`, `listen`, `proxy_pass`, `proxy_timeout`.
- The two listeners use different ports so they do not contend for the same TCP socket.
- The two access logs record data according to their own models.

If your Nginx version/package requires loading the stream dynamic module, add the proper `load_module` at the top of the file in the main context using the actual path. Do not place this line inside `http` or `stream`.

### 15.4. Validate and start Nginx

```bash
nginx -t \
  -c /tmp/nginx-context-lab/nginx.conf \
  -p /tmp/nginx-context-lab/
```

If validation succeeds and the ports are free:

```bash
nginx \
  -c /tmp/nginx-context-lab/nginx.conf \
  -p /tmp/nginx-context-lab/
```

`nginx -t` only tests the configuration; it does not start the instance. Always use `-c` and `-p` when testing/reloading/stopping to avoid affecting any other Nginx instance.

### 15.5. Test the HTTP listener

```bash
curl -i http://127.0.0.1:18080/hello?name=nginx
```

The expected result is an HTTP response with a body similar to:

```text
HTTP context: uri=/hello?name=nginx
```

Nginx parsed the URI and returned content for the HTTP request. Try another path:

```bash
curl -i http://127.0.0.1:18080/api/items
```

It still enters location `/` because the lab declares only one location. The observation is that the HTTP module can read the URI; stream proxy does not do this.

### 15.6. Test the TCP stream listener

Open another terminal:

```bash
nc 127.0.0.1 19002
```

Type a line such as:

```text
hello over tcp
```

The echo backend returns the data through Nginx. The connection follows this path:

```text
nc client → Nginx stream :19002 → TCP echo :19001
```

Nginx does not parse the text line, does not generate an HTTP response, and has no URI. It only forwards bytes bidirectionally.

If your system's netcat uses different syntax, use an equivalent TCP client. If there is no response, check the socat backend, listener port, error log, and local firewall.

### 15.7. Read both logs

```bash
tail -n 20 /tmp/nginx-context-lab/logs/http-access.log
tail -n 20 /tmp/nginx-context-lab/logs/stream-access.log
```

The HTTP log contains the request URI and HTTP status. The stream log contains protocol, bytes, session duration, and upstream peer. A TCP echo session does not produce an HTTP access log entry because it did not pass through the HTTP listener.

### 15.8. Simulate a missing stream module error

In a copy of the lab configuration, if you omit loading the dynamic module or use a binary without stream support, the `stream` directive may be reported as unknown. Restore the proper module and run `nginx -t` again.

Do not test this by editing production files or stopping an active service. The goal is to recognize build/module errors, not cause an outage.

### 15.9. Stop the lab

Stop the specific lab instance:

```bash
nginx -s quit \
  -c /tmp/nginx-context-lab/nginx.conf \
  -p /tmp/nginx-context-lab/
```

Once you confirm the lab Nginx has stopped, terminate the lab `socat` process. Only clean up the test directory after verifying no processes are using those files/logs/PID.

## 16. Extended Lab: UDP Listener and DNS Proxy

This lab illustrates stream UDP configuration; it requires a test DNS backend listening on UDP port 5353 on loopback.

### 16.1. Configure UDP stream

Add inside the `stream` context:

```nginx
upstream dns_udp_backend {
    server 127.0.0.1:5353;
}

server {
    listen 127.0.0.1:15353 udp;
    proxy_timeout 5s;
    proxy_responses 1;
    proxy_pass dns_udp_backend;
}
```

`proxy_responses 1;` is only suitable if each UDP query expects one response datagram. If the backend or protocol uses a different datagram count, adjust to match the contract. Do not use this configuration for DNS over TCP; DNS over TCP requires a separate TCP listener.

### 16.2. Send a test DNS query

If `dig` is available and the lab backend answers on UDP 5353:

```bash
dig @127.0.0.1 -p 15353 example.test A
```

Nginx receives the UDP datagram on 15353, forwards it to backend 5353, and returns the response to the client. If the query times out, check the UDP backend, port, firewall, and session timeout.

### 16.3. UDP and TCP DNS are two separate listeners

DNS typically supports both UDP and TCP port 53. A proxy setup may need to configure both transports:

```nginx
stream {
    upstream dns_tcp_backend {
        server 127.0.0.1:5353;
    }

    upstream dns_udp_backend {
        server 127.0.0.1:5353;
    }

    server {
        listen 127.0.0.1:15353;
        proxy_pass dns_tcp_backend;
    }

    server {
        listen 127.0.0.1:15353 udp;
        proxy_timeout 5s;
        proxy_responses 1;
        proxy_pass dns_udp_backend;
    }
}
```

The same port number 15353 can be used for TCP and UDP because these are two distinct transport sockets, if the OS and bind address allow. Both must be tested with their respective clients.

## 17. Context-Based Troubleshooting

### 17.1. Nginx fails to start due to unknown directive

Example:

```text
unknown directive "stream"
```

Check:

1. Does the running binary have the stream module?
2. Is the stream module static or dynamic?
3. If dynamic, is `load_module` placed in the main context?
4. Does the module path match the package?
5. Is the running service using a different binary/config than the command you tested?

### 17.2. Directive not allowed in current context

Example:

```text
"location" directive is not allowed here
```

Or:

```text
"proxy_set_header" directive is not allowed here
```

Re-read the context tree. Do not move directives around by name alone; verify the module and protocol goal first.

### 17.3. Bind() failed / address already in use

Example:

```text
bind() to 0.0.0.0:443 failed (98: Address already in use)
```

Check:

- Are HTTP and stream TCP both binding the same address/port?
- Is another Nginx instance or another service using the listener?
- Are multiple server blocks declaring overlapping listeners?
- Are IPv4 and IPv6 configured differently?
- Does a UDP listener collide with another UDP service?

Do not resolve this by randomly changing production ports; first identify who owns the socket and whether the architecture requires HTTP termination or TCP passthrough.

### 17.4. HTTP request sent to a stream TCP port

If you point a browser or curl HTTP at a PostgreSQL/Redis TCP stream proxy, Nginx stream still forwards the bytes to the backend. The backend may return a protocol error or close the connection.

This is not necessarily a stream module error. The client spoke the wrong protocol for the target service.

### 17.5. TCP client cannot connect to upstream

Check:

- Is the backend listening on the right IP/port?
- Does Nginx have a route/firewall path to the backend?
- Does the upstream hostname resolve?
- Connect timeout and peer status?
- Does the backend require TLS or a specific handshake?
- Which peer is recorded in stream access/error logs?

### 17.6. UDP query receives no response

Check:

- Does the listener include the `udp` parameter?
- Is the backend actually listening on UDP or only TCP?
- Does `proxy_responses` match the expected number of responses?
- Is `proxy_timeout` too short?
- Do firewall/NAT allow bidirectional datagrams?
- Are datagrams fragmented/dropped due to MTU?
- Is the DNS query sent to the right port and in valid format?

### 17.7. TLS SNI passthrough selects the wrong backend

Check:

- Is the client sending SNI?
- Is `ssl_preread on;` enabled in the stream server?
- Is `ngx_stream_ssl_preread_module` available?
- Is `map` in the right context with a proper default mapping?
- Does SNI match the map keys exactly?
- Can the selected backend complete TLS and does its certificate match the hostname?

If TLS was already terminated at a CDN/LB in front of Nginx stream, Nginx will not receive the original ClientHello as a TLS passthrough endpoint.

## 18. Security and Operations

### 18.1. Limit network exposure

A stream proxy can expose a TCP/UDP port for a service meant only for internal access. Because stream does not understand application-layer users/sessions, restrict exposure with:

- Binding only the necessary IP addresses.
- Firewalls/security groups/network policies.
- mTLS/TLS when supported by the protocol and module.
- Authentication/authorization at the backend.
- Appropriate connection/rate controls.
- Logs, metrics, and anomaly alerting.

Do not expose a database port to the Internet just because Nginx can proxy TCP.

### 18.2. TLS passthrough does not mean Nginx verifies the backend

In TLS passthrough, Nginx stream does not terminate TLS and typically does not verify the backend's certificate. The TLS client connects through Nginx to the backend, and the client verifies the certificate sent by the backend.

If Nginx stream terminates TLS itself and opens a separate TLS connection to the upstream, client-side TLS verification must be configured separately via the stream SSL module. Do not confuse passthrough with TLS termination or TLS re-encryption.

### 18.3. Do not treat HTTP headers as identity in stream

Stream does not parse HTTP headers. If the backend needs the client IP, Proxy Protocol can be used when both sides support it. If user identity or tenant is needed, it must come from an application-layer/trusted-layer authentication mechanism with an explicit contract; IP or SNI does not replace authorization.

### 18.4. Manage timeouts and long-lived sessions

A database TCP session may last hours; a DNS UDP session may only need a few seconds. Choose timeouts based on protocol characteristics rather than using the same value for every stream.

For long-lived connections, consider connection draining during deploys, concurrent session limits, and behavior when the backend closes connections. A stream proxy cannot migrate an active TCP session to another backend.

### 18.5. Protect logs

HTTP logs can contain URIs, query strings, Host, and client IP. Stream logs can contain IP, port, peer, byte counts, and session duration. Do not arbitrarily log TCP/UDP payloads; data may contain sensitive information or application secrets.

## 19. Context Selection Table by Use Case

| Requirement | Appropriate context | Common directives/mechanisms |
|---|---|---|
| Serving HTML/CSS/JS | `http` | `root`, `try_files`, `location` |
| Reverse proxying REST/HTTP APIs | `http` | `proxy_pass`, `proxy_set_header` |
| HTTPS virtual host by domain | `http` | `listen 443 ssl`, `server_name`, certificates |
| gRPC reverse proxy | `http` | `grpc_pass`, HTTP/2, grpc SSL directives |
| HTTP cache | `http` | `proxy_cache`, cache keys |
| HTTP rate limiting | `http` | `limit_req`, `limit_conn` |
| TCP database proxy | `stream` | `listen`, `proxy_pass`, stream upstream |
| TCP TLS passthrough by SNI | `stream` | `ssl_preread`, `map`, `proxy_pass` |
| UDP DNS proxy | `stream` | `listen ... udp`, `proxy_pass`, `proxy_responses` |
| TLS termination for raw TCP service | `stream` | stream `listen ... ssl`, stream SSL module |
| HTTP WebSocket | `http` | HTTP Upgrade headers and proxy |
| SSH TCP passthrough | `stream` | TCP `listen` and `proxy_pass` |
| Syslog UDP/TCP | `stream` | TCP/UDP listener and upstream |

## 20. Practice Exercises with Answers

### Exercise 1. Why is there no location in stream?

Someone configures:

```nginx
stream {
    server {
        listen 9000;
        location /api/ {
            proxy_pass api_backend;
        }
    }
}
```

Why does Nginx reject it?

**Answer:** A stream server handles TCP/UDP sessions and does not parse HTTP URIs. `location` belongs to an HTTP server. If this is an HTTP API, move the configuration into `http`; if it is a TCP protocol, remove `location` and use stream `proxy_pass` directly.

### Exercise 2. Same name proxy_pass

Are `proxy_pass http://web_pool;` and `proxy_pass db_pool;` the same?

**Answer:** No. They share the directive name but belong to different modules/contexts. In an HTTP location, it proxies an HTTP request; in a stream server, it forwards a TCP/UDP session.

### Exercise 3. Forwarding PostgreSQL

To let clients connect to a database through Nginx without Nginx parsing SQL, which context should be chosen?

**Answer:** `stream`, because PostgreSQL uses a TCP protocol. The backend remains responsible for SQL authentication and authorization.

### Exercise 4. Selecting backend by URI

To route `/api/` to an API backend and `/static/` to a file server, which context should be chosen?

**Answer:** `http`, because it needs to read the HTTP URI and select a location.

### Exercise 5. Sharing port 443

Can you declare an HTTP server `listen 0.0.0.0:443 ssl;` and a stream TCP server `listen 0.0.0.0:443;` so both accept connections on the same IP?

**Answer:** Not as two ordinary independent listeners. Both try to bind the same TCP socket. You must choose either HTTP TLS termination or stream passthrough for that endpoint, or design separate addresses/IPs/ports.

### Exercise 6. TCP and UDP on the same port

Can TCP 53 and UDP 53 be used on the same address?

**Answer:** Yes, because TCP and UDP are two distinct transport sockets, if the OS and applications allow. In Nginx stream, declare a TCP listener and a separate listener with the `udp` parameter.

### Exercise 7. SNI passthrough

Nginx stream enables `ssl_preread on;` and routes by `$ssl_preread_server_name`. Does Nginx send a certificate to the client?

**Answer:** No, not in the passthrough model. Nginx only reads ClientHello metadata to pick an upstream; the TLS backend sends the certificate and completes the handshake.

### Exercise 8. SNI and HTTP path

Can stream preread route `/admin/` to an admin backend?

**Answer:** No. The URI is inside the HTTP request after the TLS handshake; stream preread only reads certain ClientHello fields like SNI/ALPN. To route by URI, you must terminate TLS and use the HTTP context.

### Exercise 9. TLS frontend and plaintext backend

Browser HTTPS connects to Nginx HTTP, and Nginx proxies plaintext HTTP to the backend. Is this stream?

**Answer:** No. That is HTTP TLS termination and HTTP reverse proxying. The `proxy_pass http://...` scheme belongs in the HTTP context.

### Exercise 10. Missing stream module

`nginx -t` reports `unknown directive "stream"`. Should you put the stream block inside `http` to fix it?

**Answer:** No. Check the binary/package and properly load or install the stream module. Stream is a top-level context and cannot be nested inside `http`.

### Exercise 11. Using proxy_set_header in stream

A TCP backend needs the client IP. Can you add `proxy_set_header X-Forwarded-For ...;` inside stream?

**Answer:** No. Stream does not construct HTTP headers. If the backend supports it, use Proxy Protocol; or use a specifically designed application-layer metadata mechanism.

### Exercise 12. Which timeout applies to a TCP session?

An idle database TCP session closes after a period with no data. Which stream directive should be inspected?

**Answer:** `proxy_timeout`, along with OS/firewall/backend timeouts. `proxy_read_timeout` is an HTTP proxy directive and is not used in stream.

### Exercise 13. UDP returns no response

A DNS UDP listener uses `proxy_responses 1;`, yet the backend does not reply. What needs to be checked?

**Answer:** The backend, port, firewall, timeout, and whether one response actually matches the protocol. `proxy_responses` does not generate responses and does not fix backend errors.

### Exercise 14. TCP load balancing

A TCP session is connected to peer A. When peer B becomes healthier, can Nginx send subsequent bytes of that session to B?

**Answer:** No. A TCP session must maintain state with the same peer. Switching backends requires closing/reconnecting or an application/protocol layer that supports session migration.

### Exercise 15. HTTP 200 in stream logs

A stream session logs a success status. Can you conclude the inner TCP application succeeded at the business level?

**Answer:** No. Stream logs reflect proxy session status at the transport layer. Nginx does not understand the business protocol; backend metrics/logs are required.

### Exercise 16. gRPC in stream

To proxy gRPC without terminating TLS, can stream TCP passthrough be used?

**Answer:** It can forward TCP/TLS to a gRPC server, but Nginx stream will not understand service/method, metadata, or gRPC status. If gRPC-aware routing is needed, use the HTTP context with `grpc_pass`.

## 21. Pre-Configuration Checklist

- [ ] Identified whether traffic is HTTP/HTTPS/gRPC or another TCP/UDP protocol.
- [ ] Identified whether reading URIs/headers is needed or only forwarding the transport session.
- [ ] Placed `http` and `stream` as sibling top-level contexts in main.
- [ ] Checked that the binary/package has the stream module and required submodules.
- [ ] If using a dynamic module, `load_module` is in the main context with the right path.
- [ ] HTTP virtual hosts use `server_name`/`location` properly; stream servers use appropriate listeners and proxying.
- [ ] No `location`, `proxy_set_header`, or `proxy_cache` inside stream.
- [ ] No `grpc_pass`, `proxy_read_timeout`, or HTTP directives inside stream.
- [ ] HTTP upstreams and stream upstreams are declared in their proper contexts.
- [ ] HTTP and stream TCP do not bind the same IP address/port.
- [ ] TCP listeners are not confused with UDP; UDP listeners specify `udp`.
- [ ] Explicitly chose HTTP TLS termination, stream TLS termination, or TLS passthrough.
- [ ] If routing by SNI, the preread module is available and default mapping is handled.
- [ ] Timeouts match either HTTP requests or stream sessions as appropriate.
- [ ] Checked health/failover and the impact of stateful TCP sessions.
- [ ] Logging reflects HTTP requests or stream sessions properly, without confusing the two status types.
- [ ] Limited network exposure and protected backend/private services.
- [ ] Ran `nginx -t`, verified the right instance, and tested real traffic on each listener.

## 22. Summary

`http` and `stream` are two top-level contexts serving two different kinds of proxying:

- **HTTP** understands requests/responses, virtual hosts, URIs, headers, cookies, and statuses. Use it for web servers, REST APIs, HTTP/HTTPS, gRPC, HTTP caching, and application-layer policies.
- **Stream** forwards TCP/UDP sessions. Use it for TCP databases, Redis, SSH, UDP/TCP DNS, and protocols where Nginx does not need to parse application content.

Some directives like `server`, `upstream`, `listen`, `proxy_pass`, and `log_format` share names across both contexts but belong to separate modules and semantics. HTTP has `location` and `server_name`; stream lacks both concepts. Stream TLS preread can route by SNI without decrypting HTTP; HTTP TLS termination can read Host and URI after the handshake.

When designing, identify the protocol and layer you need to inspect first, verify modules, choose the right listeners, avoid binding conflicting TCP addresses/ports, and verify with logs and appropriate clients. **Choosing the right context from the start keeps configurations clean, prevents directive mix-ups, and ensures Nginx handles each layer's proper responsibilities.**

## References

- [NGINX — Beginner's Guide: Configuration File's Structure](https://nginx.org/en/docs/beginners_guide.html#conf_structure)
- [NGINX — Core functionality: Contexts and directives](https://nginx.org/en/docs/ngx_core_module.html)
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [NGINX — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [NGINX — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html)
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [NGINX — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293)
- [RFC 768 — User Datagram Protocol (UDP)](https://www.rfc-editor.org/rfc/rfc768)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
