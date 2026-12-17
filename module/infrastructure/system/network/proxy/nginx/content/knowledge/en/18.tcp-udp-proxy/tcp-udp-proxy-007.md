# TLS Termination and TLS Passthrough at the Stream Layer

## 1. Two Ways to Place TLS Termination in Nginx

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends. Beyond HTTP reverse proxying, Nginx also has the **stream module** to forward TCP and UDP connections at the transport layer.

When a client opens a TLS connection to Nginx, two architectures are common:

- **TLS termination:** Nginx owns the TLS termination endpoint. Nginx receives the handshake, presents the certificate, decrypts the data, and forwards the decrypted TCP stream to the backend. If needed, Nginx can initiate a new TLS session on the upstream hop.
- **TLS passthrough:** Nginx does not decrypt TLS. It reads part of the ClientHello to inspect observable fields such as SNI or ALPN, selects a backend, and forwards the raw TLS stream intact. The backend terminates TLS and presents its certificate to the client.

High-level diagram:

~~~text
A. TLS TERMINATION

Client -- TLS --> Nginx [decrypt TLS]
                       |
                       +-- TCP plaintext --> Backend
                       |
                       +-- new TLS --------> Backend (if upstream TLS enabled)


B. TLS PASSTHROUGH

Client ======== intact TLS ========> Nginx stream
                                           |
                                           +== intact TLS ==> Backend
                                                              [decrypt TLS]
~~~

Where TLS termination sits determines **which component holds the private key, verifies client certificates, sees decrypted data, and enforces TLS policy**.

### Learning Objectives

After this lesson, you can:

- Distinguish TLS termination from TLS passthrough at the stream layer.
- Configure a stream server to terminate TLS using `listen ... ssl`, certificates, and private keys.
- Configure TLS passthrough with `ssl_preread`, SNI, and `proxy_pass`.
- Understand ClientHello inspection limits and cases where SNI is absent.
- Distinguish stream proxies from HTTP reverse proxies and gRPC proxies.
- Re-encrypt the Nginx → backend hop with TLS when required.
- Identify where client certificate verification takes place in each architecture.
- Understand PROXY protocol, TCP/UDP, and stream timeouts.
- Test certificates, SNI, backend selection, logging, and connection errors.

## 2. The Stream Module Operates at the TCP/UDP Layer

Nginx has two processing groups to distinguish:

| Group | Module/context | What does Nginx understand? | Examples |
| --- | --- | --- | --- |
| HTTP reverse proxy | `http {}` | HTTP requests, methods, URIs, headers, status, cookies, and HTTP/2 per module | Web servers, REST APIs, WebSocket, gRPC |
| TCP/UDP proxy | `stream {}` | TCP byte streams or UDP datagrams, connection state, and transport details | TLS passthrough, SMTP, TCP databases, UDP DNS, MQTT |
| TLS in stream | Stream SSL module | TLS handshake and TLS data at the termination point | TLS-enabled TCP services |
| TLS preread in stream | Stream SSL preread module | Certain readable fields in ClientHello without decrypting the TLS session | Routing by SNI/ALPN |

The `stream {}` block sits in the **main context**, alongside `http {}`, never inside HTTP `http`, `server`, or `location` blocks.

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    # Web server and HTTP reverse proxy configuration.
}

stream {
    # TCP/UDP proxy configuration.
}
~~~

A stream proxy forwards byte streams. It does not understand HTTP methods, URL paths, cookies, JSON, protobuf, or gRPC methods. Therefore, stream excels at forwarding an intact TLS connection or custom TCP protocol, but does not replace the HTTP module when application-layer processing is needed.

### 2.1. Modules required in your Nginx build

The relevant modules are often not built by default in every Nginx package:

- **Stream core:** `--with-stream`.
- **Stream SSL:** `--with-stream_ssl_module`.
- **Stream SSL preread:** `--with-stream_ssl_preread_module`.

Vendors may package modules dynamically rather than statically. Inspect the actual binary:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Look for build options relating to `stream`, `stream_ssl`, and `stream_ssl_preread`. If using dynamic modules, check `load_module` settings in the main context and the exact module paths from your installed package.

Stream core and stream SSL modules date back to Nginx 1.9.0; the SSL preread module arrived in **Nginx 1.11.5**. Per source-build docs, these modules are not built by default. When deploying on older Nginx builds or vendor-compiled packages, verify actual features rather than relying solely on version numbers.

Do not infer module availability simply because `nginx -t` succeeded on an old HTTP configuration. When modules are missing, Nginx may report `unknown directive "stream"` or `unknown directive "ssl_preread"`.

## 3. TLS Termination: Nginx Decrypts TLS Before Proxying

In a termination architecture, Nginx accepts the TLS connection from the client and completes the handshake at the stream listener. The hostname's certificate and private key reside on Nginx.

Example TCP service using TLS on client port 7443:

~~~nginx
stream {
    upstream application_tcp {
        server 10.20.1.11:7000;
        server 10.20.1.12:7000;
    }

    server {
        listen 7443 ssl;

        ssl_certificate     /etc/nginx/tls/service-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/service-privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_connect_timeout 5s;
        proxy_timeout 10m;

        proxy_pass application_tcp;
    }
}
~~~

Processing flow:

1. The client connects to Nginx on port 7443.
2. Nginx presents the certificate and completes the TLS handshake.
3. Nginx decrypts data received from the client.
4. The stream proxy forwards decrypted application bytes to the TCP backend on port 7000.
5. Data returned by the backend is re-encrypted by Nginx in the TLS connection back to the client.

In this example, the Nginx → backend hop is **unencrypted TCP**. Only use this when the backend network and security requirements permit it.

### 3.1. Certificate and private key live on Nginx

With TLS termination:

- The client verifies the certificate presented by Nginx.
- Nginx requires read access to the matching private key.
- Nginx selects TLS protocols/ciphers per configuration and TLS library.
- Nginx can request a client certificate if mTLS is enabled.
- The backend does not participate directly in the client's TLS handshake.

The `ssl_certificate` file should contain the leaf certificate first, followed by the appropriate intermediate chain. `ssl_certificate_key` must be the matching private key. Protect keys using least-privilege permissions; never place private keys in repositories, web roots, or logs.

### 3.2. Termination does not mean Nginx understands the application protocol

Even after Nginx decrypts TLS, when using the **stream module**, Nginx still handles data as a byte stream. It does not parse inner HTTP requests.

For example, if a client sends HTTPS/HTTP to a stream TLS listener, Nginx can decrypt it and forward plaintext HTTP bytes to the backend. However, Nginx stream will not automatically:

- Match `location` blocks for `/api/` or `/admin/`.
- Modify HTTP `Host`, `X-Forwarded-For`, or cookies.
- Enforce HTTP authentication.
- Log HTTP methods, paths, and statuses in an HTTP access log.
- Use `proxy_cache`, `proxy_set_header`, or `grpc_pass`.

If the goal is terminating HTTPS for a website and reverse proxying by hostname/path, use the **HTTP module**:

~~~nginx
http {
    upstream web_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.com;

        ssl_certificate /etc/nginx/tls/app-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app-privkey.pem;

        location / {
            proxy_pass http://web_backend;
        }
    }
}
~~~

This is HTTP TLS termination, distinct from stream TLS termination. When HTTP routing, URL-based auth, header manipulation, or gRPC proxying is required, choose the appropriate application module.

## 4. Re-Encrypting the Nginx-to-Backend Hop After Termination

You can terminate client TLS at Nginx and then open a new TLS session to the backend. This is **TLS termination + TLS re-encryption**:

~~~text
Client
  |
  | TLS session 1
  v
Nginx [decrypts TLS session 1]
  |
  | TLS session 2
  v
Backend [decrypts TLS session 2]
~~~

In the stream module, configure upstream TLS using `proxy_ssl_*` directives:

~~~nginx
stream {
    upstream secure_application {
        server app-1.internal.example:7443;
        server app-2.internal.example:7443;
    }

    server {
        listen 7443 ssl;

        ssl_certificate /etc/nginx/tls/public-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/public-privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_pass secure_application;

        proxy_ssl on;
        proxy_ssl_server_name on;
        proxy_ssl_name app.internal.example;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 3;

        proxy_connect_timeout 5s;
        proxy_timeout 10m;
    }
}
~~~

Directive roles:

| Directive | Role |
| --- | --- |
| `listen 7443 ssl` | Terminates client TLS at Nginx. |
| `ssl_certificate` | Certificate Nginx presents to clients. |
| `ssl_certificate_key` | Private key corresponding to the client-facing certificate. |
| `proxy_pass` | Selects the TCP upstream. |
| `proxy_ssl on` | Enables TLS on the Nginx → upstream connection. |
| `proxy_ssl_server_name on` | Sends SNI to the TLS backend. |
| `proxy_ssl_name` | Backend name used for SNI and certificate verification. |
| `proxy_ssl_verify on` | Enables backend certificate verification. |
| `proxy_ssl_trusted_certificate` | CA bundle used to verify the backend certificate. |
| `proxy_ssl_verify_depth` | Certificate chain verification depth. |

**Do not confuse the two sets of directives:** `ssl_certificate` and `ssl_certificate_key` govern client → Nginx TLS; `proxy_ssl_*` govern Nginx → backend TLS.

In the stream module, `proxy_ssl` is off by default; `proxy_ssl_verify` and `proxy_ssl_server_name` are also off by default. When backends use TLS in production, explicitly enable certificate verification and SNI, set `proxy_ssl_name` to match the SAN, and configure trusted CAs. Never disable verification just to mask certificate errors.

## 5. Mutual TLS at the Termination Point

When Nginx terminates TLS, it can require clients to present a certificate and verify it against a trusted CA.

~~~nginx
stream {
    upstream private_tcp_service {
        server 10.20.1.11:7000;
    }

    server {
        listen 7443 ssl;

        ssl_certificate /etc/nginx/tls/server-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/server-privkey.pem;

        ssl_client_certificate /etc/nginx/ca/client-ca.pem;
        ssl_verify_client on;
        ssl_verify_depth 2;

        proxy_pass private_tcp_service;
    }
}
~~~

In this configuration:

- Nginx presents its server certificate to the client.
- The client must present a certificate signed by the trusted CA.
- Nginx verifies the client certificate during the TLS handshake.
- Clients without a valid certificate cannot complete the connection per policy.

Variables such as `$ssl_client_verify`, `$ssl_client_s_dn`, and `$ssl_client_serial` expose certificate details in the stream context for logging or matching config logic.

### 5.1. Nginx verifying a certificate does not mean the backend receives the identity

Because stream proxy does not parse the application protocol, Nginx does not automatically insert HTTP headers or gRPC metadata carrying certificate subjects into the TCP payload.

If the backend needs the client identity, an explicit mechanism is required, such as:

- Having the backend perform end-to-end mTLS via TLS passthrough.
- Using an application protocol with signed/authenticated identity fields.
- Using an application-layer gateway capable of forwarding identity over a trusted channel.
- Using an out-of-band authenticated metadata mechanism with access controls.

Never assume the backend knows the client certificate solely because Nginx verified it at the previous hop. If using PROXY protocol or a custom identity channel, the backend must support and verify the sender.

## 6. TLS Passthrough: Nginx Does Not Decrypt TLS

In TLS passthrough, Nginx forwards the TCP connection containing the TLS handshake and encrypted data directly to the backend. Nginx can use **SSL preread** to inspect certain ClientHello fields before forwarding.

~~~text
Client
  |
  | TLS ClientHello (SNI, ALPN...)
  v
Nginx stream [reads ClientHello, does not decrypt TLS]
  |
  | Selects upstream by SNI
  v
Backend [receives intact TLS, completes handshake]
~~~

Minimal configuration:

~~~nginx
stream {
    upstream app_tls {
        server 10.20.1.11:443;
        server 10.20.1.12:443;
    }

    server {
        listen 443;

        ssl_preread on;
        proxy_pass app_tls;

        proxy_connect_timeout 5s;
        proxy_timeout 1h;
    }
}
~~~

Note:

- `listen 443` has **no** `ssl` parameter; Nginx does not terminate TLS.
- `ssl_preread on` instructs Nginx to read required fields from ClientHello.
- `proxy_pass` forwards the TCP connection to the backend.
- The backend presents the certificate and completes the TLS handshake with the client.
- Nginx holds no website private key in this passthrough setup.

Do not add `ssl_certificate` to a passthrough server just because you see port 443. Enabling TLS termination on the listener changes the architecture completely.

## 7. Routing TLS Passthrough by SNI

SNI (Server Name Indication) is a TLS ClientHello extension allowing the client to indicate the hostname it intends to reach. The Nginx SSL preread module exposes this value via **$ssl_preread_server_name**.

A single Nginx listener can use SNI to select a backend:

~~~nginx
stream {
    map $ssl_preread_server_name $selected_tls_backend {
        api.example.com  api_tls_backend;
        mail.example.com mail_tls_backend;
        db.example.com   db_tls_backend;
        default          fallback_tls_backend;
    }

    upstream api_tls_backend {
        server 10.20.1.11:443;
        server 10.20.1.12:443;
    }

    upstream mail_tls_backend {
        server 10.20.2.11:443;
    }

    upstream db_tls_backend {
        server 10.20.3.11:443;
    }

    upstream fallback_tls_backend {
        server 10.20.9.10:443;
    }

    server {
        listen 443;

        ssl_preread on;
        proxy_pass $selected_tls_backend;

        proxy_connect_timeout 5s;
        proxy_timeout 1h;
    }
}
~~~

Nginx performs:

1. Accepts the TCP connection.
2. Reads ClientHello via SSL preread.
3. Extracts the hostname from SNI.
4. Uses `map` to select a declared upstream name.
5. Forwards the intact TLS TCP stream to that upstream.
6. The backend receives the original handshake and presents its certificate.

### 7.1. map must use controlled values

The map above translates allowed hostnames to static upstreams. This is far safer to control than turning a client-supplied hostname directly into an arbitrary upstream address.

Do not turn Nginx into an open proxy by using untrusted SNI input as an arbitrary connection destination. Route only to declared upstreams or a controlled set of destinations.

### 7.2. SNI is not authentication

Clients supply SNI themselves. SNI assists routing, but does not prove the client is authorized to access the hostname or backend.

The backend must still enforce TLS certificates, mTLS, authentication, and authorization as needed. A client can send another service's SNI to probe routing; therefore, apply firewalls, policies, safe default backends, and backend controls.

### 7.3. When clients omit SNI

If ClientHello lacks SNI, `$ssl_preread_server_name` is empty. The map takes the `default` branch.

Decide explicitly:

- Route to a safe default backend with restricted policy.
- Reject at the network/application layer by routing to a rejecting sink.
- Use a dedicated IP/port if legacy clients do not support SNI.
- Monitor the rate of no-SNI connections before changing policy.

Do not assume every TLS client sends SNI or every connection on port 443 can be routed by hostname.

### 7.4. Encrypted ClientHello (ECH)

With ECH, the part of ClientHello containing the real target name can be encrypted. An intermediary observing only the outside may not see the inner SNI. In that case, SSL preread cannot route by the encrypted name in the usual way; it may see only an outer/public name or lack expected details.

If ECH is in play, coordinate routing with DNS/ECH configuration and explicit fallback behavior. Never treat SNI preread as guaranteed to expose the origin hostname under all modern TLS setups.

## 8. Routing by ALPN and ClientHello Metadata

Beyond SNI, the SSL preread module can read:

- **$ssl_preread_alpn_protocols:** list of ALPN protocols advertised by the client in ClientHello.
- **$ssl_preread_protocol:** highest TLS version advertised by the client in ClientHello.

The ALPN variable was introduced in **Nginx 1.13.10**; the protocol variable in **Nginx 1.15.2**. The protocol value reflects the highest SSL/TLS version advertised by the client in ClientHello, not the final version negotiated with the backend.

ALPN (Application-Layer Protocol Negotiation) lets the client list application protocols it wishes to negotiate, such as `h2` or `http/1.1`.

You can use `map` to route connections advertising matching ALPN values:

~~~nginx
stream {
    map $ssl_preread_alpn_protocols $alpn_backend {
        ~\bh2\b          h2_tls_backend;
        ~\bhttp/1[.]1\b  http1_tls_backend;
        default          fallback_tls_backend;
    }

    upstream h2_tls_backend {
        server 10.20.1.11:443;
    }

    upstream http1_tls_backend {
        server 10.20.2.11:443;
    }

    upstream fallback_tls_backend {
        server 10.20.9.10:443;
    }

    server {
        listen 443;

        ssl_preread on;
        proxy_pass $alpn_backend;
    }
}
~~~

This routes based on the ALPN list offered by the client, **not proof that the backend successfully negotiated that protocol**. The backend still chooses ALPN during the TLS handshake.

### 8.1. Routing by both SNI and ALPN

You can map by hostname first and then apply another map for ALPN, or combine variables in a map. Test edge cases:

- Client sends SNI without ALPN.
- Client advertises both `h2` and `http/1.1`.
- Client sends a hostname not in the allowlist.
- Client sends no SNI.
- Backend does not support the ALPN requested by the client.

Do not assume HTTP/2 traffic is guaranteed simply because the client advertised `h2`. With TLS passthrough, Nginx does not inspect HTTP/2 frames to verify request content.

## 9. Comparing Termination and Passthrough

| Criterion | TLS termination in Nginx stream | TLS passthrough via Nginx stream |
| --- | --- | --- |
| Where does the TLS handshake terminate? | Nginx | Backend |
| Who presents the server certificate to the client? | Nginx | Backend |
| Where does the server private key reside? | Nginx | Backend |
| Does Nginx decrypt payloads? | Yes, after TLS handshake | No |
| Can Nginx read SNI before handshake? | Can select cert/handshake per TLS config | Can use `ssl_preread` to route |
| Can Nginx verify client certificates? | Yes, if mTLS is enabled on Nginx | No; backend verifies end-to-end TLS |
| Nginx → backend hop | Plaintext TCP or new TLS | Intact TLS stream |
| Does Nginx stream understand HTTP paths/headers? | No | No |
| Can Nginx alter HTTP headers? | Not in stream proxy | No |
| Same certificate needed on backend? | Not required | Backend must hold matching certificate |
| Good when backend must manage its own TLS? | Less suited | Suitable |
| Can TLS policy be centralized at the edge? | Yes | No; backend owns TLS responsibility |

### 9.1. When to choose termination?

Suitable when:

- You want centralized certificate management at the edge.
- You want client certificate verification at Nginx.
- You want to offload TLS handshake CPU from backends.
- The post-decryption application protocol is a TCP protocol that stream proxy can forward.
- Upstream re-encryption is required to protect internal network hops.

If HTTP semantics need to be processed after decryption, choose the HTTP module rather than stream termination.

### 9.2. When to choose passthrough?

Suitable when:

- Backends must directly own private keys and TLS policies.
- End-to-end TLS to the service is required.
- Multiple apps carry distinct certificates and need SNI-based routing.
- Backends must verify client certificates directly.
- Nginx only needs to pick a destination via SNI/ALPN and forward TCP.

In exchange, Nginx cannot enforce policies based on encrypted contents such as URL paths, HTTP headers, user tokens, or gRPC methods.

## 10. TLS Passthrough Is Not an HTTP Reverse Proxy

A common misconception is thinking Nginx can still route by HTTP path after routing by SNI.

For example, a client accesses:

~~~text
https://api.example.com/orders/123
~~~

In TLS passthrough, Nginx can see **api.example.com** in ClientHello and route the connection to the API backend. However, `/orders/123` sits inside TLS ciphertext. Nginx stream cannot read that path.

Likewise, Nginx cannot use stream passthrough to:

- Select a backend by HTTP `Host` header inside TLS.
- Route `/api/` to backend A and `/admin/` to backend B.
- Insert `X-Forwarded-For` into HTTP requests.
- Validate JWTs in the HTTP `Authorization` header.
- Cache HTTP responses.
- Route by gRPC service/method based on HTTP/2 paths.

When those features are needed, terminate TLS in the HTTP module:

~~~nginx
http {
    upstream api_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    upstream admin_backend {
        server 10.20.2.11:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.com;

        ssl_certificate /etc/nginx/tls/app-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app-privkey.pem;

        location /api/ {
            proxy_pass http://api_backend;
        }

        location /admin/ {
            proxy_pass http://admin_backend;
        }
    }
}
~~~

For gRPC, use an HTTP/2 listener and `grpc_pass` in the HTTP module. The `http2 on` directive arrived in Nginx 1.25.1; older versions typically use the `http2` parameter on `listen`. Stream passthrough can forward TLS to a gRPC server, but cannot inspect gRPC methods or metadata.

## 11. PROXY Protocol When Nginx Sits Between a Load Balancer and Backend

In some topologies, Nginx receives TCP connections from a load balancer. In that case, the peer address Nginx sees is the load balancer, not the end client.

PROXY protocol lets an upstream proxy send source/destination address metadata at the start of the TCP connection. Nginx stream can:

- Receive PROXY protocol from a load balancer via the `proxy_protocol` parameter on `listen`.
- Send PROXY protocol to a backend via the `proxy_protocol on` directive.

Example where Nginx receives PROXY protocol from a load balancer:

~~~nginx
stream {
    upstream tls_backend {
        server 10.20.1.11:443;
    }

    server {
        listen 443 proxy_protocol;

        ssl_preread on;
        proxy_pass tls_backend;
    }
}
~~~

This configuration assumes **every connection to this listener arrives through a load balancer sending PROXY protocol**. Direct clients without a PROXY header will not form a valid TLS stream on this listener.

Example where Nginx sends PROXY protocol to a backend:

~~~nginx
stream {
    upstream tls_backend {
        server 10.20.1.11:443;
    }

    server {
        listen 443;
        ssl_preread on;

        proxy_protocol on;
        proxy_pass tls_backend;
    }
}
~~~

The backend must support PROXY protocol and be configured to parse this header before protocol bytes. If the backend lacks support, PROXY header bytes will corrupt the TLS handshake.

In stream proxy, **proxy_protocol on** sends PROXY protocol version 1 in text format. Starting in **Nginx 1.31.4**, **proxy_protocol v2** can send the binary format if the backend supports it. Match the format to the backend's capabilities; never enable v2 merely because an upstream listener used a different PROXY protocol version.

### 11.1. PROXY protocol is not an HTTP header

PROXY protocol is transmitted at the beginning of a TCP connection, not inside HTTP headers or gRPC metadata. Not every backend understands it automatically. Enable it only when the backend is configured for the same version/format.

### 11.2. Do not trust arbitrary PROXY protocol sources

A client could forge a fake PROXY header if allowed to connect directly to a listener expecting PROXY protocol. Restrict access to that port to trusted load balancers using firewalls/security groups and network design. Never expose a PROXY protocol listener directly to the Internet without a trust boundary.

## 12. Timeouts and TCP Connection Lifecycle in Stream

Common directives:

| Directive | Meaning |
| --- | --- |
| `proxy_connect_timeout` | Maximum time for Nginx to establish a connection to the upstream. |
| `proxy_timeout` | Maximum interval between successive read/write operations on either side of the connection. |
| `proxy_socket_keepalive` | Enables TCP `SO_KEEPALIVE` on the socket connecting to the upstream. |
| `proxy_buffer_size` | Proxy data buffer size in stream. |
| `proxy_half_close` | Controls TCP half-close support in versions supporting this directive. |

Example:

~~~nginx
stream {
    upstream tcp_service {
        server 10.20.1.11:7000;
    }

    server {
        listen 7443 ssl;

        ssl_certificate /etc/nginx/tls/server-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/server-privkey.pem;

        proxy_connect_timeout 5s;
        proxy_timeout 30m;
        proxy_socket_keepalive on;

        proxy_pass tcp_service;
    }
}
~~~

`proxy_timeout` is not the maximum total lifetime of a connection. It governs the gap between successive read/write operations; a TCP stream with steady periodic traffic can live much longer.

### 12.1. TCP SO_KEEPALIVE vs. proxy_timeout

- `proxy_timeout` is an Nginx timeout on read/write activity.
- `proxy_socket_keepalive on` enables OS-level TCP keepalive probes on the upstream socket.
- TCP keepalive is not an application heartbeat.
- TCP keepalive does not replace Nginx timeouts or application health checks.

If a backend or firewall closes idle connections after 60 seconds, enabling `SO_KEEPALIVE` alone will not keep the connection alive if OS timers have not probed yet or middleboxes enforce their own rules.

### 12.2. Long-lived connections require capacity planning

TLS passthrough and TCP tunnels can hold sockets open for extended periods. Plan for:

- Concurrent connections.
- Worker count and `worker_connections`.
- Process and OS file descriptor limits.
- Sockets on both client and upstream sides.
- Memory buffers and TLS state on backends and Nginx.
- Idle timeouts on load balancers/firewalls/NAT.
- Backlog, connection rate, and reconnect storms.

`worker_connections` limits connections per worker, not simply end users; a single proxied connection normally uses both a client socket and an upstream socket.

## 13. UDP Proxy and Limits Compared to TLS/TCP

The Stream module also supports UDP proxying. Example UDP DNS:

~~~nginx
stream {
    upstream dns_servers {
        server 10.20.1.53:53;
        server 10.20.1.54:53;
    }

    server {
        listen 53 udp;

        proxy_timeout 5s;
        proxy_responses 1;

        proxy_pass dns_servers;
    }
}
~~~

UDP has no TCP handshake and does not maintain a byte-stream connection the way TCP does. Nginx creates UDP session state based on source/destination addresses and timeouts to match datagrams with upstreams.

Notes:

- `listen ... udp` must be declared for UDP listeners.
- `proxy_responses` can specify expected UDP responses per session in request/response models.
- `proxy_timeout` controls the wait time between datagram operations.
- DNS can use TCP or UDP depending on size, truncation, and client behavior.
- Standard TLS runs over TCP; DTLS and QUIC work differently. Do not enable a stream SSL TCP listener assuming it handles TLS-over-UDP or QUIC.

HTTP/3/QUIC is handled by Nginx's corresponding HTTP/3 features and TLS/QUIC builds, not standard `stream` `ssl` directives.

## 14. Logging and Observing Stream Connections

A stream log format can record connection details:

~~~nginx
stream {
    log_format stream_access
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'protocol=$protocol '
        'status=$status '
        'bytes_sent=$bytes_sent '
        'bytes_received=$bytes_received '
        'session_time=$session_time '
        'upstream_addr=$upstream_addr '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_bytes_sent=$upstream_bytes_sent '
        'upstream_bytes_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-access.log stream_access;

    upstream tls_backend {
        server 10.20.1.11:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass tls_backend;
    }
}
~~~

Useful variables:

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Address of peer connecting to Nginx. |
| `$protocol` | Transport protocol, e.g. TCP or UDP. |
| `$status` | Stream-layer session status. |
| `$bytes_sent` | Bytes sent to client. |
| `$bytes_received` | Bytes received from client. |
| `$session_time` | Duration of stream session. |
| `$upstream_addr` | Selected upstream address. |
| `$upstream_connect_time` | Time to connect to upstream. |
| `$upstream_bytes_sent` | Bytes sent to upstream. |
| `$upstream_bytes_received` | Bytes received from upstream. |

**Stream access logs are normally written when a session ends.** For long-lived TLS/TCP connections, logs may appear only after the client/backend closes the connection or a timeout triggers. To track open connections in real time, combine OS metrics, Nginx status/monitoring, and backend counters.

### 14.1. SNI and logging

`$ssl_preread_server_name` can be logged in stream logs when SSL preread is enabled. Consider privacy and hostname sensitivity; avoid logging unnecessary sensitive data.

Example:

~~~nginx
stream {
    log_format tls_route
        'remote=$remote_addr '
        'sni=$ssl_preread_server_name '
        'alpn=$ssl_preread_alpn_protocols '
        'protocol=$ssl_preread_protocol '
        'upstream=$upstream_addr '
        'status=$status '
        'session_time=$session_time';

    access_log /var/log/nginx/tls-route.log tls_route;
}
~~~

SNI logging shows why `map` picked a specific backend. If SNI is empty, inspect the client handshake and the `default` branch.

### 14.2. Cannot log HTTP status in stream passthrough

In TLS passthrough, Nginx does not decrypt HTTP. It does not know whether the backend returned HTTP 200, 404, or 500. Stream logs reflect only transport/connection state observed by Nginx. To see HTTP status or gRPC status, use backend telemetry or a TLS termination point that understands the application protocol.

## 15. Security and Trust Boundaries

### 15.1. For TLS termination

- Protect private keys on Nginx.
- Use valid certificate chains and supported TLS protocols.
- Enable mTLS if client certificates are required.
- Verify upstream TLS if re-encrypting the backend hop.
- Block direct access to backends if backends trust only Nginx.
- Never assume stream can inject HTTP headers to pass identity.
- Log just enough metadata; never log sensitive payloads.

### 15.2. For TLS passthrough

- The backend owns certificates, private keys, TLS policies, and mTLS.
- Nginx uses only readable ClientHello fields for routing.
- SNI is not authentication or authorization.
- Use allowlist maps and a safe default backend.
- Never construct arbitrary upstreams directly from client input.
- Restrict listener ports via firewalls/security groups.
- Backends must handle TLS directly and authenticate clients as needed.

### 15.3. TLS 1.3 and observability limits

SSL preread does not decrypt TLS 1.3. It reads only fields present in ClientHello. Once the handshake proceeds, most protocol traffic is encrypted. Stream preread cannot read HTTP headers, server certificates in the handshake, or application data.

With ECH, the real SNI can be hidden. When clients omit SNI, hostname routing is unavailable. With ALPN, Nginx sees only the client's offered list, not the final negotiated protocol.

### 15.4. Preventing misrouting and service exposure

- Create a dedicated default upstream for unrecognized hostnames.
- Route `default` to a rejecting backend or controlled endpoint.
- Never point `default` to sensitive admin services.
- Restrict which upstreams Nginx can reach.
- Control who can edit `map`/upstream configs.
- Monitor empty-SNI or invalid-hostname connection counts.
- Verify backends cannot be reached directly bypassing the design.

## 16. Lab A: TLS Passthrough Routing by SNI

This lab uses two independent TLS backends. Each holds its own certificate and terminates TLS itself. Nginx simply reads SNI and forwards TCP.

### 16.1. Diagram

~~~text
Client
  |
  | TLS ClientHello: api.lab.test
  v
Nginx stream :443
  |
  | ssl_preread reads SNI
  v
Map: api.lab.test
  |
  v
Backend A :8443 [TLS termination]

Client
  |
  | TLS ClientHello: mail.lab.test
  v
Nginx stream :443
  |
  | ssl_preread reads SNI
  v
Map: mail.lab.test
  |
  v
Backend B :8443 [TLS termination]
~~~

### 16.2. Prerequisites

- Nginx with stream core and stream SSL preread modules.
- Two lab backends listening for TLS on port 8443.
- Backend A has a certificate with SAN `api.lab.test`.
- Backend B has a certificate with SAN `mail.lab.test`.
- Nginx listening on port 443.
- Lab DNS or hosts file pointing both hostnames to Nginx's IP.
- Firewalls permitting only required lab flows.

### 16.3. Stream configuration

~~~nginx
stream {
    map $ssl_preread_server_name $tls_target {
        api.lab.test  api_lab;
        mail.lab.test mail_lab;
        default       fallback_lab;
    }

    upstream api_lab {
        server 127.0.0.1:8443;
    }

    upstream mail_lab {
        server 127.0.0.1:9443;
    }

    upstream fallback_lab {
        server 127.0.0.1:10443;
    }

    log_format sni_lab
        'remote=$remote_addr '
        'sni=$ssl_preread_server_name '
        'protocol=$ssl_preread_protocol '
        'alpn=$ssl_preread_alpn_protocols '
        'upstream=$upstream_addr '
        'session_time=$session_time '
        'status=$status';

    access_log /var/log/nginx/sni-lab.log sni_lab;

    server {
        listen 443;

        ssl_preread on;
        proxy_connect_timeout 5s;
        proxy_timeout 5m;

        proxy_pass $tls_target;
    }
}
~~~

Ports 8443, 9443, and 10443 are lab placeholders. Never point `fallback_lab` to sensitive services.

### 16.4. Verify SNI and backend certificates

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -s reload
~~~

Test connecting with the first hostname:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername api.lab.test \
  -showcerts
~~~

If backend A was selected, the certificate presented to the client must be backend A's certificate. Test the second hostname:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername mail.lab.test \
  -showcerts
~~~

The expected result is the certificate from backend B. Nginx holds neither hostname's certificate in this passthrough configuration.

### 16.5. Test missing SNI and unknown SNI

~~~bash
# Do not send servername.
openssl s_client -connect 127.0.0.1:443

# Send a hostname not in the map.
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername unknown.lab.test
~~~

Both cases enter `fallback_lab`. Inspect the SNI log and confirm fallback enforces a safe policy.

### 16.6. Test backend failure

Temporarily stop backend A in the lab, then connect to `api.lab.test`. Observe:

- Nginx logs a connect error or timeout.
- Backend B can still serve `mail.lab.test`.
- Nginx cannot complete TLS on backend A's behalf.
- The client receives a connection failure because the upstream is unavailable.

Never stop a production backend to run this exercise.

## 17. Lab B: TLS Termination in Nginx Stream

This lab uses an unencrypted TCP echo service as the backend. Clients connect via TLS to Nginx; Nginx decrypts and forwards plaintext bytes to the echo service.

### 17.1. Diagram

~~~text
TLS client
   |
   | TLS
   v
Nginx stream :7443 [TLS termination]
   |
   | Plaintext TCP
   v
TCP echo backend :7000
~~~

### 17.2. Prerequisites

- Nginx with stream core and stream SSL modules.
- Lab certificate for hostname `tcp.lab.test`.
- TCP echo backend listening on `127.0.0.1:7000`.
- Nginx able to bind `127.0.0.1:7443`.
- Test client supporting TLS and TCP data exchange.

### 17.3. Configuration

~~~nginx
stream {
    upstream echo_backend {
        server 127.0.0.1:7000;
    }

    log_format termination_lab
        'remote=$remote_addr '
        'protocol=$protocol '
        'status=$status '
        'upstream=$upstream_addr '
        'bytes_in=$bytes_received '
        'bytes_out=$bytes_sent '
        'session_time=$session_time';

    access_log /var/log/nginx/termination-lab.log termination_lab;

    server {
        listen 127.0.0.1:7443 ssl;

        ssl_certificate /etc/nginx/tls-lab/tcp-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls-lab/tcp-privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_connect_timeout 3s;
        proxy_timeout 60s;

        proxy_pass echo_backend;
    }
}
~~~

### 17.4. Verify handshake and data

~~~bash
sudo nginx -t
sudo nginx -s reload

openssl s_client \
  -connect 127.0.0.1:7443 \
  -servername tcp.lab.test
~~~

After the TLS handshake completes, type a test string and confirm the echo backend returns it. Nginx decrypts TLS and forwards bytes to the backend. The backend needs no awareness of TLS on the client hop, though it must speak the plaintext protocol used in the lab.

### 17.5. Test re-encryption

If the echo backend is replaced by a TLS TCP server, add:

~~~nginx
proxy_ssl on;
proxy_ssl_server_name on;
proxy_ssl_name echo.internal.example;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca-lab/backend-ca.pem;
~~~

Nginx initiates a new TLS session to the backend. The backend needs a valid certificate matching the verified name. Clients still see the public certificate presented by Nginx.

## 18. Troubleshooting: Common Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `unknown directive "stream"` | Stream module not built/loaded | Check `nginx -V`, packages, and dynamic modules. |
| `unknown directive "ssl_preread"` | Missing stream SSL preread module | Check build option `--with-stream_ssl_preread_module`. |
| `unknown directive "ssl"` in stream server | Missing stream SSL module or wrong context | Check `--with-stream_ssl_module` and server placement. |
| Passthrough returns unexpected certificate | SNI map picked wrong backend or backend default cert | Check `$ssl_preread_server_name`, map, and backend certs. |
| All hostnames hit default | Client omitted SNI or map did not match | Log SNI, check hostnames and default branch. |
| Nginx returns handshake failure in termination | Bad cert/key, file permissions, protocol, or TLS library | Check error log, chain, key, and `nginx -t`. |
| Passthrough handshake times out | Backend not listening, firewall, or bad route | Check upstream connectivity and `proxy_connect_timeout`. |
| Backend TLS receives invalid data | Nginx terminated TLS while backend still expects TLS, or unsupported PROXY header | Check whether backend expects plaintext or TLS; verify `proxy_ssl` and PROXY protocol. |
| Backend receives TLS without SNI | Nginx did not enable upstream SNI during re-encryption | Check `proxy_ssl_server_name` and `proxy_ssl_name`. |
| Upstream TLS verify fails | Wrong CA, SAN, chain, or verification name | Check `proxy_ssl_trusted_certificate`, `proxy_ssl_name`. |
| HTTP paths fail to route in stream | Stream cannot read encrypted HTTP or has no HTTP parser | Use the HTTP module when path/header routing is needed. |
| Backend does not see client certificate | Nginx terminated TLS and stream does not inject identity into app protocol | Use passthrough or build a trusted identity channel. |
| PROXY protocol breaks handshake | One side sends PROXY header, other side does not expect it | Align both sides and restrict trusted peers. |
| Connection closes after idle gap | `proxy_timeout`, backend, or middlebox idle timeout | Compare timeouts and protocol heartbeats. |
| UDP query gets no reply | Missing `listen udp`, wrong upstream, `proxy_responses`, or timeout | Inspect datagram flow and stream logs. |
| Stream access log missing | Session has not closed yet | Check open connections and real-time metrics. |
| Wrong SNI under ECH | Inner ClientHello name is encrypted | Check ECH/public name and fallback routing. |

### Diagnostic Workflow

1. Determine whether the listener belongs to `http` or `stream`.
2. Verify Nginx includes stream core, stream SSL, and SSL preread modules as needed.
3. Determine who is the TLS endpoint: Nginx or backend.
4. For passthrough, inspect SNI, ALPN, map branches, and default backend.
5. For termination, inspect certificates, keys, protocols, and file permissions.
6. If re-encrypting, inspect `proxy_ssl`, SNI, verification, and CA trust.
7. Confirm whether the backend expects plaintext, TLS, or PROXY protocol.
8. Inspect `proxy_connect_timeout`, `proxy_timeout`, and middlebox idle timeouts.
9. Use `openssl s_client` to verify which certificate the client actually receives.
10. Inspect stream access/error logs, byte counts, and session durations.
11. If HTTP path/header or gRPC method routing is required, reconsider the module and TLS termination point.
12. Never treat SNI or client IP as proof of user authentication.

## 19. Pre-Production Design Checklist

### For TLS termination

- Nginx has the stream SSL module or uses the HTTP module as required.
- Certificate SANs cover client-facing hostnames.
- Private keys are protected and readable by Nginx.
- TLS protocols/ciphers match policy and TLS library.
- If mTLS is required, client CA and `ssl_verify_client` are properly configured.
- Plaintext upstream hops are used only where permitted; enable TLS re-encryption when needed.
- When re-encrypting, enable backend certificate verification, SNI, and CA trust.
- Restrict direct backend access so trust boundaries cannot be bypassed.
- Logging and monitoring avoid exposing sensitive data.

### For TLS passthrough

- Nginx includes the stream SSL preread module.
- Clients send SNI or an empty-SNI routing fallback exists.
- Maps select only controlled upstreams.
- The default backend exhibits safe behavior.
- Backends own certificates/keys and TLS policies.
- Backends perform mTLS/authentication when needed.
- Clear understanding that Nginx cannot inspect HTTP headers/paths or gRPC metadata inside TLS.
- ECH/ALPN and legacy clients are tested.
- Firewalls restrict ports/backends and never allow SNI to create an open proxy.
- Metrics exist for connection counts, session duration, upstream failures, and unknown SNIs.

## 20. Exercises and Self-Check Questions

### Exercise 1. Choosing an architecture

An organization runs three separate TLS services: API, mail, and database. Each backend must retain its own certificates and mTLS policy. Design an SNI-based TLS passthrough route, map hostnames to three upstreams, and describe the default route.

### Exercise 2. Termination and re-encryption

A service needs Nginx to manage public certificates while encrypting internal network traffic. Write a configuration with stream termination on the client side and TLS re-encryption to the backend. Explain the roles of both certificate/key sets and CA trust.

### Exercise 3. HTTP path routing

A team wants to use stream TLS passthrough to route `/api/` to backend A and `/admin/` to backend B. Explain why this is impossible while TLS remains undecrypted. Propose an HTTP module configuration after termination.

### Exercise 4. No SNI

A legacy client omits SNI. Describe the value of `$ssl_preread_server_name`, the selected map branch, and options to support this client.

### Exercise 5. Client certificates

In a passthrough model, the backend must verify client certificates. Which component performs verification? If switching to termination at Nginx, why does the backend not automatically know the client certificate?

### Exercise 6. PROXY protocol

A load balancer sends PROXY protocol to Nginx, and Nginx must forward it to the backend. Write both sides of the configuration and explain what happens if one side is not configured to support it.

### Exercise 7. Upstream TLS verification

Nginx terminates TLS at the edge and connects to a TLS backend whose certificate is issued for `service.internal.example`. Pick matching `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and trusted certificate directives. Why is disabling verification not the right fix?

### Exercise 8. ECH and ALPN

A client sends ECH and ALPN `h2`. Explain which data SSL preread can observe, which data may be hidden, and why client-advertised ALPN does not prove the backend selected HTTP/2.

### Exercise 9. Timeouts and capacity

A service maintains 40,000 long-lived TCP connections. Plan checks for `worker_connections`, file descriptors, memory, `proxy_timeout`, heartbeats, NAT idle timeouts, and reconnect storms.

### Self-Check Questions

1. How does TLS termination differ from TLS passthrough?
2. With termination, which component presents the server certificate?
3. With passthrough, who completes the TLS handshake?
4. In which Nginx context is `stream {}` placed?
5. How does the Stream module differ from the HTTP module in reading requests?
6. Does `ssl_preread on` decrypt all TLS traffic or only inspect ClientHello?
7. Where does `$ssl_preread_server_name` get its value?
8. Why is SNI not authentication?
9. If a client omits SNI, how does `map` handle it?
10. How does ECH affect SNI-based routing?
11. What information can ALPN provide for routing?
12. Why can stream passthrough not route by HTTP path?
13. Which hop uses `proxy_ssl on`?
14. How does `ssl_certificate` differ from `proxy_ssl_certificate`?
15. When is `proxy_ssl_verify on` needed?
16. Who verifies client certificates in TLS passthrough?
17. Why does stream termination not automatically inject an HTTP header with client identity?
18. Where in a TCP connection is PROXY protocol transmitted?
19. Why can a listener expecting PROXY protocol not serve direct plain TCP clients normally?
20. Is `proxy_timeout` the maximum total lifetime of a connection?
21. How does TCP `SO_KEEPALIVE` differ from `proxy_timeout`?
22. How does a UDP proxy's session model differ from a TCP stream?
23. Why might a stream access log appear only when a connection ends?
24. When HTTP/gRPC routing is required, which module should be chosen?

## 21. Key Takeaways

- **TLS termination** ends TLS at Nginx. Nginx holds client-facing certificates/private keys, decrypts data, and forwards plaintext TCP or opens a new TLS session to the backend.
- **TLS passthrough** leaves the TLS stream intact to the backend. Nginx holds no backend private keys and does not decrypt application data.
- **The Stream module** operates at the TCP/UDP layer. Even after stream TLS termination, Nginx still does not understand HTTP methods, paths, headers, or gRPC metadata.
- **SSL preread** reads certain ClientHello fields such as SNI, ALPN, and protocol for routing; it does not decrypt TLS.
- **SNI is not an authenticated identity.** Use allowlist maps and safe default routes; account for clients omitting SNI and for ECH.
- With TLS re-encryption, `proxy_ssl on`, SNI, `proxy_ssl_name`, CA trust, and `proxy_ssl_verify on` protect the Nginx → backend hop.
- mTLS is verified wherever TLS terminates. Passthrough lets the backend verify client certificates; termination at Nginx shifts verification responsibility to Nginx.
- PROXY protocol sends peer addresses at the start of a TCP connection, not as HTTP headers. Both sides must support it, and only controlled senders should be trusted.
- `proxy_timeout` is the wait interval between read/write operations, not a maximum total lifetime cap for a TCP session.
- UDP proxying has its own datagram/session model; TLS over TCP, DTLS, and QUIC are distinct mechanisms.
- When HTTP path/header routing or gRPC method/metadata routing is required, use the HTTP module and terminate TLS at a layer that understands the application protocol.

### Official References for Cross-Checking

- Nginx — Stream core module: https://nginx.org/en/docs/stream/ngx_stream_core_module.html
- Nginx — Stream SSL module: https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html
- Nginx — Stream SSL preread module: https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html
- Nginx — Stream proxy module: https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html
- Nginx — Stream upstream module: https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html
- RFC 6066 — TLS Server Name Indication: https://www.rfc-editor.org/rfc/rfc6066
- RFC 7301 — TLS Application-Layer Protocol Negotiation: https://www.rfc-editor.org/rfc/rfc7301

Addresses, certificates, ports, and timeouts in these examples are illustrative only. When deploying, confirm your Nginx build/modules, TLS library, client/backend capabilities, and network boundaries; test each hostname, SNI, ALPN, default route, and upstream TLS hop individually.
