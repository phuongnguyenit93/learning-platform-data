# SNI-Based Routing with ssl_preread and Observability Limits

In the **NETWORK_PROXY_NGINX** module, Nginx can sit in front of multiple TLS services sharing a single IP address and TCP port, forwarding each connection to the corresponding backend. When Nginx does not need to decrypt TLS and only needs to select a backend by the hostname the client sends in the TLS handshake, the **stream SSL preread** module provides that capability.

**SNI (Server Name Indication)** is a TLS extension allowing a client to send its target hostname right inside the ClientHello message. The `ssl_preread on;` directive of the Nginx stream module instructs Nginx to read the ClientHello to extract fields such as:

- `$ssl_preread_server_name`: hostname sent by the client in SNI.
- `$ssl_preread_alpn_protocols`: list of application protocols advertised by the client via ALPN, such as `h2` and `http/1.1`.
- `$ssl_preread_protocol`: highest TLS version supported by the client as indicated in ClientHello.

Nginx can use these variables inside `map` to select a TCP upstream, then forward the TLS connection intact via `proxy_pass` in the `stream` context. The backend behind Nginx performs the TLS handshake, presents its certificate, and processes the application protocol.

This is **SNI-based TLS passthrough**. Nginx inspects metadata present in ClientHello, yet does not decrypt HTTP and cannot read URIs, cookies, headers, gRPC methods, or payloads. SNI is a client-supplied routing signal, not proof of identity or access authorization.

This lesson focuses on SNI routing with `ssl_preread` while clarifying crucial observability limits when Nginx acts as a TCP/UDP proxy. The material connects to virtual hosts, upstreams, load balancing, TLS/HTTPS, timeouts, logging, security, and diagnosing backend issues.

After this lesson, you can:

- Describe where SNI and ALPN appear inside a TLS ClientHello.
- Distinguish TLS passthrough, TLS termination, and TLS re-encryption.
- Configure a stream `map` to pick an upstream based on SNI.
- Handle missing SNI, unmatched SNI, and fail-closed default routes.
- Use `$ssl_preread_server_name`, `$ssl_preread_alpn_protocols`, and `$ssl_preread_protocol` accurately.
- Understand observability limits: why stream preread cannot read HTTP URIs, headers, cookies, statuses, or gRPC methods.
- Recognize the impact of ECH, QUIC/HTTP/3, STARTTLS, and clients omitting SNI.
- Configure preread timeouts/buffers, stream timeouts, logging, and upstream load balancing.
- Test using OpenSSL and curl on an Nginx lab with multiple TLS backends.
- Analyze risks of trusting SNI for authorization or using uncontrolled dynamic upstreams.

## 1. Where Does SNI Appear in TLS?

When a client initiates a TLS connection, it sends a **ClientHello** message. This message carries parameters needed to negotiate TLS, which can include cipher suites, extensions, supported versions, ALPN, and SNI.

A simplified ClientHello may carry:

```text
ClientHello
  supported_versions: TLS 1.3, TLS 1.2
  server_name: app.example.test
  ALPN protocols: h2, http/1.1
  cipher_suites: ...
```

SNI tells the server which hostname the client wants to reach, which is especially useful when multiple domains share one IP and port 443. Without SNI, the server may have to fall back to a default certificate or default configuration.

### 1.1. SNI is not HTTP Host

SNI is transmitted inside the TLS ClientHello before the TLS handshake completes and before any HTTP request is sent. HTTP `Host` or the HTTP/2 `:authority` pseudo-header appears at the HTTP layer after TLS is established.

| Element | Timing | Example | Purpose |
|---|---|---|---|
| DNS | Before connection or during resolution | `app.example.test → 203.0.113.10` | Find IP address |
| SNI | TLS ClientHello | `app.example.test` | Inform TLS endpoint of intended hostname |
| ALPN offer | TLS ClientHello | `h2,http/1.1` | Advertise application protocols client supports |
| Certificate SAN | TLS handshake | `DNS:app.example.test` | Let client verify hostname identity |
| HTTP Host / :authority | After TLS handshake | `app.example.test` | Route HTTP request |
| URI path | Inside HTTP request | `/api/orders` | Select resource/route at HTTP layer |

Nginx stream with `ssl_preread` observes only what can be extracted from ClientHello. It does not wait for an HTTP request to read `Host` or URI.

### 1.2. SNI has no port, path, or query

SNI carries a hostname, e.g., `api.example.test`. It does not carry:

- TCP port.
- URI path such as `/v1/orders`.
- Query string such as `?page=2`.
- Cookies or `Authorization` header.
- User identity or tenant authorization.

Thus, a stream proxy can route `api.example.test` to one backend, yet cannot route `api.example.test/admin` and `api.example.test/public` to two different backends using `ssl_preread`.

### 1.3. SNI is client-asserted information

A client can send any SNI string it chooses. Nginx can use SNI as a lookup key in a managed routing table, yet must never treat that name as proof the user is authorized to access the service.

A client can connect to your IP and send SNI `admin.example.test` even without administrative privileges. The backend must still enforce authentication and authorization based on real identity; the server certificate must also be verified by the client.

## 2. TLS Passthrough with stream ssl_preread

In the passthrough model, Nginx does not terminate TLS. It reads ClientHello to choose a backend, then forwards the TCP stream containing the TLS handshake to the backend.

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant N as Nginx stream
    participant A as Backend A
    C->>N: TCP connect
    C->>N: TLS ClientHello (SNI=app.example.test)
    Note over N: ssl_preread reads SNI/ALPN/version
    N->>A: Open TCP to upstream A
    N->>A: Forward intact ClientHello
    A-->>C: ServerHello + Certificate + TLS handshake
    Note over A,C: TLS terminates between client and backend
    C->>A: Encrypted application data
    Note over N: Nginx only relays bytes, does not decrypt HTTP
```

Nginx can observe ClientHello, but once the backend is selected, TLS traffic flows as an opaque TCP stream. The backend's certificate goes directly to the client through Nginx.

### 2.1. Nginx needs no certificate for a passthrough listener

A stream passthrough config typically looks like:

```nginx
stream {
    server {
        listen 443;
        ssl_preread on;
        proxy_pass app_tls_backend;
    }
}
```

Here:

- `listen 443;` creates a TCP listener.
- No `ssl` parameter is present in `listen` because stream does not terminate TLS at the listener.
- `ssl_preread on;` enables ClientHello reading.
- `proxy_pass` selects the TCP upstream.
- No `ssl_certificate` or `ssl_certificate_key` is declared on the passthrough listener.

The backend must support TLS and return a certificate matching the requested hostname. If the backend speaks only plaintext HTTP, forwarding raw TLS bytes to it will not produce valid HTTPS.

### 2.2. The client verifies the backend's certificate

Because the backend terminates TLS, the client receives the certificate from the backend. The client must verify:

- The SAN covers the URL hostname.
- The certificate is within its validity period.
- The chain leads to a trusted CA.
- The backend proves possession of the matching private key.
- The protocol and algorithms satisfy the client's TLS policy.

Nginx stream passthrough does not verify certificates on the client's behalf. If the backend certificate is wrong or expired, the client sees TLS errors just as if connecting directly to the backend.

### 2.3. One IP address, multiple TLS backends

Suppose three hostnames:

```text
app.example.test  → app TLS backend
api.example.test  → API TLS backend
db.example.test   → service TLS backend
```

All three names can resolve to the same Nginx IP. Nginx reads SNI and picks the matching backend. Each backend holds a certificate whose SAN covers the hostname it serves.

Note: if all domains need Nginx to decrypt HTTP for URI routing, caching, or header injection, passthrough cannot satisfy that requirement. In that case, terminate TLS at Nginx or an HTTP gateway behind it.

## 3. Checking the ssl_preread Module

The `ngx_stream_ssl_preread_module` provides the `ssl_preread` directive and preread variables. This module is not built by default in every Nginx binary; inspect the exact package and running binary.

### 3.1. Check version and build options

```bash
nginx -v 2>&1
nginx -V 2>&1
```

Look for the build option:

```text
--with-stream_ssl_preread_module
```

Also verify the stream module:

```text
--with-stream
```

Some packages ship modules dynamically; build output and module file paths depend on the distribution. Do not assume the module is available just because `nginx -V` shows certain stream options.

### 3.2. Load dynamic modules in the right context

If the package supplies the stream module dynamically, it may need loading in the main context:

```nginx
load_module modules/ngx_stream_module.so;

events {
    worker_connections 2048;
}

stream {
    # stream configuration
}
```

`modules/ngx_stream_module.so` is an illustrative path. Use the real path from your package/modules path. Never place `load_module` inside `http` or `stream`.

The SSL preread module may be bundled with the stream module per package design; check your binary's documentation. Never invent or guess dynamic module filenames.

### 3.3. Test the directive after loading the module

A minimal test config confirms availability:

```nginx
stream {
    server {
        listen 127.0.0.1:18443;
        ssl_preread on;
        proxy_pass 127.0.0.1:19443;
    }
}
```

Then run:

```bash
nginx -t
```

If you see `unknown directive "ssl_preread"`, the module is not built/loaded or a different binary is running. If you see `"stream" directive is not allowed here`, check context placement: `stream` must be a top-level block in the main context, sibling to `http` and `events`.

## 4. Variables Provided by ssl_preread

The preread module provides three key variables:

| Variable | Content | Interpretation limits |
|---|---|---|
| `$ssl_preread_server_name` | SNI hostname in ClientHello | May be empty if client sends no SNI or info cannot be read |
| `$ssl_preread_alpn_protocols` | List of protocols client advertises via ALPN | Client offer list, not the final negotiated protocol |
| `$ssl_preread_protocol` | Highest TLS version client supports per ClientHello | Not the negotiated TLS version with the backend |

### 4.1. $ssl_preread_server_name

If a client sends:

```text
server_name = api.example.test
```

then `$ssl_preread_server_name` holds that value. Nginx can use this variable in `map` to look up an upstream.

If the client sends no SNI, the variable can be empty. This happens with legacy clients, direct connections using IP literals, or clients/protocols that omit the SNI extension.

### 4.2. $ssl_preread_alpn_protocols

A client might advertise:

```text
h2,http/1.1
```

`$ssl_preread_alpn_protocols` reflects the protocols proposed by the client. Nginx does not yet know which protocol the backend will choose because the TLS handshake does not terminate at Nginx.

If routing by ALPN, remember this decision is based on the **offer**. The backend may still pick another protocol from the list or select no ALPN at all.

### 4.3. $ssl_preread_protocol

This variable indicates the highest SSL/TLS version supported by the client according to ClientHello, such as `TLSv1.3` or `TLSv1.2`. This is client-advertised data, not proof that the handshake succeeded or that the server negotiated that version.

Never use this variable to claim the backend accepted TLS 1.3. Confirming the actual negotiated version requires observing the TLS endpoint terminating the handshake or the client after handshake completion.

### 4.4. Empty values and absent data

When a variable is empty, never infer a default hostname or protocol implicitly. Design an explicit default branch:

- Client omits SNI → default route or reject.
- Client omits ALPN → branch independent of ALPN.
- Client sends no TLS ClientHello → expected preread metadata is absent; the connection may time out or close depending on flow.

## 5. SNI-Based Routing Using map and upstream

A common pattern uses `map` to translate SNI hostnames into upstream group names.

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app.example.test  app_tls;
        api.example.test  api_tls;
        default           127.0.0.1:9445;
    }

    upstream app_tls {
        server 10.20.0.11:443;
        server 10.20.0.12:443;
    }

    upstream api_tls {
        server 10.30.0.11:443;
        server 10.30.0.12:443;
    }

    server {
        listen 443;
        ssl_preread on;

        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass $tls_backend;
    }
}
```

In this example:

1. Nginx accepts a TCP connection on port 443.
2. The preread module inspects ClientHello and reads SNI.
3. `map` picks `app_tls`, `api_tls`, or the default address.
4. `proxy_pass` connects to the selected peer.
5. The TLS handshake proceeds between client and backend.

The default endpoint `127.0.0.1:9445` illustrates a fail-closed path; lab/production setups should use a managed reject sink or explicit rejection policy. If nothing listens on that address, Nginx fails to connect and logs an upstream error. Never let a default route accidentally point to a sensitive backend.

### 5.1. Map string matching

Hostnames declared in `map` are typically matched case-insensitively. For example, `APP.EXAMPLE.TEST` and `app.example.test` can match the same entry.

Explicitly list allowed hostnames rather than letting arbitrary SNI values become dynamic upstream hostnames to resolve. An allowlist prevents routing to unintended services and mitigates SSRF or unauthorized internal access risks.

### 5.2. Wildcards in map

Nginx `map` supports wildcard masks such as `*.example.test` or `.example.test` in matching rules. Example:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        .example.test  tenant_tls;
        default        127.0.0.1:9445;
    }
}
```

The `.example.test` mask matches both the root domain and subdomains per `map` rules. When using wildcards, verify the exact hostname scope covered so unauthorized hostnames are not inadvertently routed to a tenant backend.

In multi-tenant platforms, generate allowlists from a trusted configuration source and verify domain ownership before adding routes.

### 5.3. Regex and evaluation priority

`map` supports regex when more complex matching is required. However, broad regexes can match unintended hostnames. Prefer exact matches for critical hostnames; if regex is needed, keep ordering and scope tight, and test boundary names.

Do not use regex merely to avoid maintaining a hostname list if doing so makes policy harder to audit.

### 5.4. Map values can name upstream groups

The values `app_tls` and `api_tls` in the example reference upstream groups declared in the stream context. When `proxy_pass` receives a variable matching a declared upstream group name, Nginx uses that group.

If the variable yields a dynamic hostname not matching an upstream group, Nginx may require a `resolver` per stream proxy rules. Never allow arbitrary client SNI strings to become DNS targets that Nginx connects to; allow only controlled values.

### 5.5. Default routes must be designed intentionally

The default route runs when:

- The client omits SNI.
- SNI is absent from the map table.
- SNI is empty or fails to match any allowed entry.

Options:

- Route to a default TLS endpoint serving only safe public content.
- Route to a dedicated reject sink that closes connections.
- Apply an explicitly tested rejection policy.

Never default unknown SNIs to an admin backend, database, or the first tenant. A sloppy default route can leak services across hostnames.

## 6. ALPN-Based Routing and Its Limits

Beyond SNI, Nginx can read the client-advertised ALPN list. For instance, a client supporting HTTP/2 and HTTP/1.1:

```text
h2,http/1.1
```

A map can select different backends based on the offer:

```nginx
stream {
    map $ssl_preread_alpn_protocols $alpn_backend {
        ~\bh2\b          h2_tls_backend;
        ~\bhttp/1\.1\b   http1_tls_backend;
        default          fallback_tls_backend;
    }

    upstream h2_tls_backend {
        server 10.20.0.11:443;
    }

    upstream http1_tls_backend {
        server 10.20.0.12:443;
    }

    upstream fallback_tls_backend {
        server 10.20.0.13:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $alpn_backend;
    }
}
```

This example only illustrates reading the offered ALPN string. If combining SNI and ALPN, build a map or routing structure reflecting explicit hostname/protocol policies; avoid routing to a backend solely because the client offered a protocol the backend does not support.

### 6.1. Offered ALPN is not negotiated ALPN

Suppose a client sends `h2,http/1.1`. The backend might pick `h2`, pick `http/1.1`, or fail the handshake. Nginx stream preread does not know the final choice because the handshake terminates at the backend.

Therefore, ALPN routing chooses a backend solely from **the list of protocols the client claims to support**. It cannot verify which protocol was actually selected or whether requests conform to that protocol.

### 6.2. Offered TLS version is not the final outcome either

Likewise, `$ssl_preread_protocol` reflects what the client offered. Even if the client supports TLS 1.3, the backend may negotiate TLS 1.2 depending on configuration/capabilities. Never use the preread variable as audit proof of the final TLS version.

## 7. Load Balancing Behind an SNI Route

SNI selects the service group; the upstream group picks a peer within that group.

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app.example.test  app_tls;
        default           127.0.0.1:9445;
    }

    upstream app_tls {
        server 10.20.0.11:443 weight=2;
        server 10.20.0.12:443 weight=1;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

By default, Nginx stream upstreams use Round Robin. Other algorithms can be configured as appropriate:

```nginx
upstream app_tls {
    least_conn;
    server 10.20.0.11:443;
    server 10.20.0.12:443;
}
```

Or key hashing:

```nginx
upstream app_tls {
    hash $remote_addr consistent;
    server 10.20.0.11:443;
    server 10.20.0.12:443;
}
```

### 7.1. One TCP connection pins to one peer

In TCP passthrough, Nginx picks a backend for the connection. The entire TLS handshake and all encrypted data afterward flow through that same peer. Nginx does not distribute individual HTTP requests inside one TLS connection across multiple backends.

If an HTTP/2 connection carries many streams, all of those streams stay inside the same TLS/TCP connection and reach the chosen backend. To balance individual HTTP requests/streams at the application layer, terminate TLS and process HTTP in Nginx or a capable gateway.

### 7.2. Hashing and source IP

`hash $remote_addr consistent;` can give peer stability by source IP, yet multiple users may appear behind one NAT/proxy IP and all hash to the same peer.

Moreover, the client IP seen by Nginx may be an upstream load balancer's address. If real-client affinity is needed, design a trusted address source and Proxy Protocol or equivalent mechanism; do not trust HTTP headers inside stream.

### 7.3. Passive failure detection

Peer parameters can be configured:

```nginx
upstream app_tls {
    server 10.20.0.11:443 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:443 max_fails=2 fail_timeout=10s;
}
```

This marks peers failed based on upstream connection/communication failures as defined by the module. It is not a periodic active health check against application endpoints. With a single peer, marking it unavailable is limited and creates no real failover.

### 7.4. Backends still select certificates from the original SNI

In passthrough, Nginx forwards the original ClientHello to the backend. The TLS backend still sees the client's SNI and can use it to pick a certificate. Thus, routing to the right backend IP still causes client errors if the backend lacks the matching virtual host/certificate.

Verify both sides:

- Nginx picked the right upstream.
- The backend served the right certificate and protocol for the original SNI.

## 8. Observability Limits: What Nginx Sees and What It Cannot See

This is the core limitation of TLS passthrough.

| Information | Observable with Stream + ssl_preread? | Explanation |
|---|---|---|
| Client IP/port | Yes | From TCP socket, depending on upstream proxies |
| Destination listener/port | Yes | Nginx knows the listening socket |
| SNI hostname | Yes, if ClientHello sends it and it is readable | `$ssl_preread_server_name` |
| ALPN client offer | Yes, if ClientHello includes ALPN | `$ssl_preread_alpn_protocols` |
| Highest TLS version supported by client | Extractable from ClientHello | `$ssl_preread_protocol`, not negotiated version |
| Certificate sent by server | No | Backend terminates TLS and sends certificate |
| Negotiated TLS version | No | Backend and client complete the handshake |
| HTTP method | No | Inside encrypted application data |
| HTTP Host / :authority | No | Occurs after TLS handshake |
| URI path/query | No | Inside encrypted HTTP request |
| Cookie/Authorization | No | Inside encrypted HTTP headers |
| HTTP status | No | Inside encrypted HTTP response |
| gRPC service/method/status | No | Inside HTTP/2/gRPC payload and trailers |
| WebSocket path/message | No | Inside application data |
| Request/response body | No | Inside TLS application data |
| Backend business health | Not directly | Requires application-layer probes/monitoring |

### 8.1. Why cannot HTTP Host be seen?

In TLS passthrough, once ClientHello is forwarded to the backend, the rest of the TLS handshake takes place between client and backend. After completion, HTTP requests are encrypted. Nginx stream only relays bytes and possesses no TLS session keys to decrypt them.

Therefore, stream access logs have no `$host` or `$request_uri` variables like HTTP access logs. Those variables belong to the HTTP module and cannot inspect requests inside an encrypted TCP tunnel.

### 8.2. Cannot route by path or headers

This requirement cannot be fulfilled using SNI preread:

```text
app.example.test/public  → backend A
app.example.test/admin   → backend B
```

Both URLs share SNI `app.example.test`. The URI appears only after the TLS handshake. Nginx stream selects the exact same SNI route for both connections.

To route by path, header, cookie, or gRPC method, TLS must be decrypted at a layer authorized to process HTTP/gRPC.

### 8.3. Cannot confirm HTTP response success

A TCP tunnel may establish cleanly and transfer many bytes while the backend application returns HTTP 500, gRPC `UNAVAILABLE`, or business errors. Stream proxy cannot inspect that content.

`$status` in stream logs reflects the stream module's session status, not the tunnelled application's HTTP status. Use application metrics/logs or a dedicated health probe to check business health.

## 9. Special Edge Cases: ECH, QUIC, STARTTLS, and No-SNI

### 9.1. Client sends no SNI

Some clients omit SNI, such as legacy clients or certain connections via IP literals. In that case `$ssl_preread_server_name` can be empty.

Decide explicitly:

- Is there a default TLS backend for legacy clients?
- Is there a safe public default service?
- Should connections without SNI be rejected?
- Should a dedicated listener serve legacy clients?

Never let an empty hostname route automatically to a sensitive backend. Test no-SNI behavior with a suitable TLS client.

### 9.2. Encrypted ClientHello (ECH)

In classic TLS, SNI inside ClientHello is visible on the wire. **Encrypted ClientHello (ECH)** encrypts sensitive ClientHello parts, including the real name (inner ClientHello), in supporting deployments.

When ECH is used:

- An intermediate observer may see only the outer ClientHello and public name.
- The true hostname the client intends to reach may not appear as readable SNI.
- `$ssl_preread_server_name` may reflect the public name or observable outer info, not necessarily the origin hostname.
- Routing by real SNI at a passthrough layer may become impossible unless Nginx is authorized to decrypt ECH.

Never assume SNI will remain plaintext across all future TLS architectures. When real-hostname routing is needed, consider terminating TLS/ECH at an authorized edge or using a different topology/port/service discovery model.

### 9.3. HTTP/3 and QUIC

HTTP/3 runs over QUIC over UDP; the TLS 1.3 handshake is carried inside QUIC CRYPTO frames. It is not a TLS record stream over TCP like standard HTTP/1.1 or HTTP/2 HTTPS.

The `ngx_stream_ssl_preread_module` reads TLS ClientHello on TCP streams; that TCP SNI preread config cannot route QUIC/HTTP/3 over UDP in the same way.

To proxy HTTP/3/QUIC, use a genuinely QUIC/HTTP/3-capable component. Do not enable `listen ... udp` and assume `ssl_preread on;` reads SNI out of QUIC datagrams.

### 9.4. STARTTLS

Protocols such as SMTP, IMAP, or LDAP begin with plaintext exchanges, and the client sends a `STARTTLS` command to upgrade to TLS. ClientHello appears only **after** the initial plaintext dialogue.

Stream TLS preread is not a general STARTTLS parser. It does not issue STARTTLS to backends or run a protocol state machine waiting for a mid-session ClientHello.

For STARTTLS services, use a protocol-aware proxy, separate listeners/ports, or another tested architecture. Never route by SNI at connection start when the first bytes are not ClientHello.

### 9.5. Non-TLS TCP traffic

If a client sends a plaintext protocol to a listener with `ssl_preread on;`, the module finds no valid ClientHello to parse. The connection may wait in preread until timeout or route unexpectedly.

Do not share one TLS passthrough listener across plaintext HTTP, SSH, plaintext SMTP, and TLS without an explicit protocol classification mechanism.

## 10. Preread Buffer and Timeout

To inspect ClientHello, Nginx must receive enough data before picking an upstream. ClientHello can span multiple TCP segments or records; the full message does not always arrive in a single read.

Two stream core directives matter here:

- `preread_buffer_size`: buffer size used during the preread phase.
- `preread_timeout`: maximum duration for the preread phase.

Example:

```nginx
stream {
    server {
        listen 443;
        ssl_preread on;

        preread_buffer_size 16k;
        preread_timeout 5s;

        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass $tls_backend;
    }
}
```

Exact values should match real ClientHellos and load. Do not bloat buffers or timeouts just to mask slow or abnormal clients.

### 10.1. Large ClientHello messages

Clients can send numerous extensions, cipher lists, or long ALPNs, enlarging ClientHello. If the preread buffer is insufficient under required conditions, Nginx may fail to extract expected fields.

When troubleshooting:

1. Check module version/build.
2. Capture a ClientHello trace in a test environment.
3. Inspect logs and preread timing.
4. Check current buffer size.
5. Adjust modestly, then test with real clients and concurrent load.

Do not allocate megabyte buffers for every connection because of one abnormal client. Each connection sitting in the preread phase holds buffer memory while waiting.

### 10.2. Preread timeout and slow clients

A client may open a TCP connection and send ClientHello slowly or send nothing. `preread_timeout` caps waiting during the preread phase. Too high a value lets unrouted connections hold resources longer; too low a value drops legitimate slow-network clients or large handshakes.

Pick timeouts matching network conditions and SLAs. Monitor connections in preread, timeout counts, and unusual client sources if metrics exist.

### 10.3. Proxy timeout after preread

`proxy_timeout` belongs to the stream proxy module and controls the interval between successive read/write operations inside the stream session. It differs from `preread_timeout`:

| Directive | Phase | Purpose |
|---|---|---|
| `preread_timeout` | Before selecting upstream | Wait for sufficient data to preread |
| `proxy_connect_timeout` | Nginx → upstream connect | Limit time to open backend connection |
| `proxy_timeout` | During proxy session | Limit inactivity gap between I/O operations |

A long-lived TLS connection is valid when steady traffic flows; timeouts should reflect application behavior and idle session policy.

## 11. Logging: Observing SNI Without Decrypting TLS

Stream logs can record preread variables to verify routing:

```nginx
stream {
    log_format sni_trace
        'time="$time_iso8601" '
        'client=$remote_addr:$remote_port '
        'protocol=$protocol '
        'sni="$ssl_preread_server_name" '
        'alpn="$ssl_preread_alpn_protocols" '
        'client_tls_offer="$ssl_preread_protocol" '
        'status=$status '
        'upstream="$upstream_addr" '
        'sent=$bytes_sent '
        'received=$bytes_received '
        'session_time=$session_time';

    access_log /var/log/nginx/sni-stream.log sni_trace;
}
```

### 11.1. Meaning of log variables

| Variable | Meaning |
|---|---|
| `$remote_addr` | Client address seen by Nginx |
| `$remote_port` | Client source port |
| `$protocol` | Stream session TCP or UDP |
| `$ssl_preread_server_name` | SNI read from ClientHello |
| `$ssl_preread_alpn_protocols` | ALPN protocols advertised by client |
| `$ssl_preread_protocol` | Highest TLS version supported by client per ClientHello |
| `$upstream_addr` | Selected/attempted upstream address |
| `$status` | Stream session status per module |
| `$bytes_sent` | Bytes sent to client |
| `$bytes_received` | Bytes received from client |
| `$session_time` | Stream session duration |

Stream access logs are normally written when a session ends. A long-lived TCP tunnel may not appear in the final log until closed; use connection monitoring/metrics to track active sessions.

### 11.2. Logged SNI is client-supplied data

SNI helps track misrouting, yet SNI logs do not prove the client owns the domain or is authorized for that tenant. A client can send a forged SNI intentionally.

Do not treat SNI logs as standalone authorization audit proof. Combine TLS/client certificate identity, application auth, backend logs, and network policies.

### 11.3. Do not log payloads looking for HTTP requests

In passthrough, post-handshake payloads are encrypted. Stream access logs cannot capture HTTP paths or bodies. Never enable HTTP variables like `$request`, `$host`, or HTTP `$status` inside stream log formats; those belong to the HTTP module.

If HTTP observability is required, terminate TLS at an authorized gateway with proper logging policies—while still avoiding logging tokens, cookies, or sensitive payloads.

### 11.4. Logging and privacy

SNI can reveal hostnames users visit. Depending on the environment, hostnames may expose tenant names or internal services. Restrict log read permissions, retention, export, and sharing per system privacy policy.

## 12. TLS Passthrough, Termination, and Re-encryption

Three models are commonly confused:

### 12.1. TLS passthrough

```text
Client --intact TLS--> Nginx stream --TCP tunnel--> TLS Backend
```

- The backend terminates TLS.
- Nginx reads only select ClientHello metadata if preread is enabled.
- The client verifies the backend's certificate.
- Nginx does not read HTTP requests/responses.

### 12.2. TLS termination at Nginx HTTP

```text
Client --TLS--> Nginx HTTP (decrypt)
                    |
                    +--HTTP--> Backend
```

- Nginx holds frontend certificates/private keys.
- Nginx terminates TLS.
- Nginx reads HTTP Host, URI, headers, cookies, and can cache/auth/rate-limit.
- The backend may receive plaintext HTTP or a separate TLS connection depending on config.

### 12.3. TLS re-encryption

```text
Client --TLS #1--> Nginx (decrypt)
                     |
                     +--TLS #2--> HTTPS backend
```

- Nginx terminates frontend TLS.
- Nginx opens a new TLS connection to the backend.
- There are two independent certificate identity/trust decisions.
- Nginx can verify the backend certificate using corresponding proxy SSL directives.

### 12.4. Comparison table

| Capability | Stream passthrough | HTTP termination | HTTP re-encryption |
|---|---|---|---|
| Nginx decrypts frontend TLS | No | Yes | Yes |
| Nginx needs frontend private key | No | Yes | Yes |
| Route by SNI | Yes | Yes via TLS virtual server | Yes |
| Route by HTTP URI | No | Yes | Yes |
| Read HTTP headers/cookies | No | Yes | Yes |
| HTTP cache/auth/rate limit | No | Yes | Yes |
| Backend receives original client TLS | Yes | No | No, Nginx opens a new TLS session |
| Client verifies certificate of | Backend | Nginx | Nginx |
| Nginx verifies backend certificate | No in passthrough | No if backend is plaintext HTTP | Can be enabled |
| HTTP access log | No HTTP request semantics | Yes | Yes |

Pick the model matching your requirements. If the goal is sharing one IP:443 across multiple TLS services without inspecting application traffic, SNI passthrough fits. If WAF, caching, URI routing, or gateway auth is needed, TLS termination at an authorized layer is mandatory.

## 13. Listener Conflicts and Multi-Service Architecture on Port 443

A single TCP listener can normally be owned by only one endpoint on a given IP/port. You cannot have an independent HTTP server and stream server bind the same IP:443 and expect both to receive traffic.

Architecturally invalid example:

```nginx
http {
    server {
        listen 0.0.0.0:443 ssl;
    }
}

stream {
    server {
        listen 0.0.0.0:443;
        ssl_preread on;
        proxy_pass tls_backend;
    }
}
```

Both attempt to bind the same TCP socket. Pick a single ingress owner:

- HTTP context terminates TLS and handles HTTP.
- Stream context receives TCP/TLS and passes it through.
- Another proxy/LB sits in front distributing traffic to distinct listeners.
- Separate IPs or ports are used if the architecture allows.

### 13.1. Stream passthrough to internal Nginx HTTP instances

Stream can route one hostname to an internal Nginx HTTP instance where TLS is terminated:

```nginx
stream {
    map $ssl_preread_server_name $tls_target {
        www.example.test  127.0.0.1:8443;
        api.example.test  127.0.0.1:9443;
        default           127.0.0.1:9543;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_target;
    }
}
```

The backend listeners on 8443/9443/9543 must serve TLS and matching certificates. Nginx stream only chooses the backend; the downstream HTTP Nginx handles URIs, caching, headers, or APIs.

### 13.2. Single Nginx HTTP frontend for multiple hostnames

If all hostnames need the same HTTP gateway and Nginx can terminate TLS, HTTP virtual hosts are typically simpler:

```nginx
http {
    server {
        listen 443 ssl;
        server_name www.example.test;
        ssl_certificate /etc/nginx/tls/www/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/www/privkey.pem;
        location / {
            proxy_pass http://www_backend;
        }
    }

    server {
        listen 443 ssl;
        server_name api.example.test;
        ssl_certificate /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;
        location / {
            proxy_pass http://api_backend;
        }
    }
}
```

Here the HTTP module handles TLS and Host/URI. There is no need for stream preread merely to pick a certificate or virtual host if Nginx HTTP can do it directly.

## 14. Security and Trust Boundaries

### 14.1. SNI is not authorization

SNI is client-sent data. Never grant access solely because SNI matches a hostname. Backends must authenticate users/services and check permissions per operation.

### 14.2. Hostname allowlists

Use a static map or vetted configuration source to map valid hostnames to upstreams. Never build arbitrary routes from client input, and specifically never pass raw SNI as a dynamic DNS target without controls.

### 14.3. Fail-closed default routes

If SNI is empty or unrecognized, route to a reject endpoint or safe default service. Test the default route with no-SNI clients and unknown SNIs. Avoid pointing default routes to dashboards, admin panels, or shared-secret backends.

### 14.4. TLS passthrough does not verify backend certificates at Nginx

Nginx does not terminate TLS here, so it does not verify the backend server's certificate. The client verifies the certificate sent by the backend. If Nginx must verify backend identity, choose TLS termination/re-encryption or a separate verification mechanism.

### 14.5. Network and session limits

A stream proxy can expose internal TCP services outward. Apply:

- Binding listeners only to needed addresses.
- Firewalls/security groups/network policies.
- Appropriate connection and session duration limits.
- Timeouts for preread, connect, and proxy.
- Monitoring of bytes/sessions/peers.
- Backend protection with authentication/mTLS where appropriate.

### 14.6. SNI routing does not stop domain spoofing

A client can send another domain's SNI. Nginx merely picks a backend from its map. That does not prove the client passed DNS validation or owns the domain. Never treat successful routing as an authentication step.

## 15. Lab: Routing Two TLS Backends by SNI

This lab creates two separate TLS backends, each with a different SAN certificate. Nginx stream listens on one shared port and selects the backend from SNI. Clients verify the certificate returned by the backend, proving TLS passed through intact.

**Requirements:** a test Linux host with Nginx stream + `ssl_preread`, OpenSSL, and curl. The lab uses loopback and non-default ports; never modify production Nginx or expose ports to the Internet.

### 15.1. Prepare directories

```bash
mkdir -p /tmp/nginx-sni-lab/certs
mkdir -p /tmp/nginx-sni-lab/logs
cd /tmp/nginx-sni-lab
```

Check Nginx:

```bash
nginx -V 2>&1
```

Confirm the stream module and SSL preread module are available. If dynamic, load the right modules per package before using `stream` and `ssl_preread`.

### 15.2. Create a test root CA

```bash
cd /tmp/nginx-sni-lab/certs

openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -keyout lab-ca.key \
  -out lab-ca.crt \
  -days 30 \
  -subj "/CN=Lab SNI Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

This CA and private key are strictly for lab use. Never install test CAs into production trust stores or commit private keys to repositories.

### 15.3. Issue separate certificates for each backend

Generate key and CSR for app:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout app.key \
  -out app.csr \
  -subj "/CN=app.lab.test"
```

Create extensions:

```bash
cat > app.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:app.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Sign the app certificate with the lab CA:

```bash
openssl x509 -req -in app.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out app.crt -days 7 -sha256 \
  -extfile app.ext
```

Repeat for API:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout api.key \
  -out api.csr \
  -subj "/CN=api.lab.test"
```

```bash
cat > api.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:api.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

```bash
openssl x509 -req -in api.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out api.crt -days 7 -sha256 \
  -extfile api.ext
```

Verify chains and hostnames before starting backends:

```bash
openssl verify -CAfile lab-ca.crt -verify_hostname app.lab.test app.crt
openssl verify -CAfile lab-ca.crt -verify_hostname api.lab.test api.crt
```

Each backend gets its own SAN leaf certificate signed by the same lab CA. Clients trust the root CA via `lab-ca.crt`; the CA private key is used only for signing and is never placed on Nginx or backend listeners.

### 15.4. Run two TLS backends

Open terminal 1:

```bash
openssl s_server \
  -accept 127.0.0.1:19443 \
  -cert /tmp/nginx-sni-lab/certs/app.crt \
  -key /tmp/nginx-sni-lab/certs/app.key \
  -www
```

Open terminal 2:

```bash
openssl s_server \
  -accept 127.0.0.1:19444 \
  -cert /tmp/nginx-sni-lab/certs/api.crt \
  -key /tmp/nginx-sni-lab/certs/api.key \
  -www
```

Depending on OpenSSL version, `s_server` output may vary. `-www` serves a simple HTTP status page over TLS, enough for testing with curl. Both servers listen only on loopback.

### 15.5. Configure Nginx stream

Save `/tmp/nginx-sni-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-sni-lab/nginx.pid;
error_log /tmp/nginx-sni-lab/logs/error.log notice;

events {
    worker_connections 512;
}

stream {
    map $ssl_preread_server_name $tls_target {
        app.lab.test  app_tls;
        api.lab.test  api_tls;

        # Fail closed: no listener on this port in the lab.
        default       127.0.0.1:19445;
    }

    upstream app_tls {
        server 127.0.0.1:19443;
    }

    upstream api_tls {
        server 127.0.0.1:19444;
    }

    log_format sni_lab
        'client=$remote_addr:$remote_port '
        'sni="$ssl_preread_server_name" '
        'alpn="$ssl_preread_alpn_protocols" '
        'tls_offer="$ssl_preread_protocol" '
        'protocol=$protocol '
        'upstream="$upstream_addr" '
        'status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'session=$session_time';

    access_log /tmp/nginx-sni-lab/logs/access.log sni_lab;

    server {
        listen 127.0.0.1:18443;
        ssl_preread on;

        preread_buffer_size 16k;
        preread_timeout 5s;

        proxy_connect_timeout 2s;
        proxy_timeout 1m;
        proxy_pass $tls_target;
    }
}
```

Port `18443` is the Nginx TCP listener. The TLS backends run on `19443` and `19444`. The default route to `19445` has no listener, so unknown SNIs or no-SNI clients never reach a valid backend.

This config contains only the `stream` context. If your package requires `load_module` for stream, add that directive in the main context at the top of the file using the actual module path.

### 15.6. Validate and start the lab Nginx

```bash
nginx -t \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

If validation passes and the port is free:

```bash
nginx \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Do not run the start command multiple times. When changing configs, always pass `-c` and `-p` to validate/reload the lab instance.

### 15.7. Test routing for app.lab.test

Use OpenSSL to connect to Nginx, send SNI `app.lab.test`, and verify the certificate:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -showcerts \
  -CAfile /tmp/nginx-sni-lab/certs/lab-ca.crt \
  -verify_hostname app.lab.test \
  -verify_return_error \
  < /dev/null
```

Expected result: a certificate with SAN `DNS:app.lab.test` and successful verification. The TLS handshake terminated on the app backend, not in Nginx stream.

Test with curl:

```bash
curl --noproxy '*' -v \
  --resolve app.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/lab-ca.crt \
  https://app.lab.test:18443/
```

If successful, curl receives the status page served by the OpenSSL app backend.

### 15.8. Test routing for api.lab.test

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.lab.test \
  -showcerts \
  -CAfile /tmp/nginx-sni-lab/certs/lab-ca.crt \
  -verify_hostname api.lab.test \
  -verify_return_error \
  < /dev/null
```

Or:

```bash
curl --noproxy '*' -v \
  --resolve api.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/lab-ca.crt \
  https://api.lab.test:18443/
```

The client receives the API backend's certificate. This confirms SNI selected the API upstream and TLS was passed through.

### 15.9. Test hostname mismatch

Send the app SNI while verifying against the API hostname:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -CAfile /tmp/nginx-sni-lab/certs/lab-ca.crt \
  -verify_hostname api.lab.test \
  -verify_return_error \
  < /dev/null
```

TLS connects to the app backend, yet hostname verification must fail because the app certificate does not cover `api.lab.test`. This is a client identity verification failure, not an SNI map fault.

### 15.10. Test unmatched SNI

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername unknown.lab.test \
  < /dev/null
```

The map selects default `127.0.0.1:19445`. Because nothing listens on that port, Nginx cannot connect upstream and logs an error. The client sees a connection reset/closed or connect failure depending on platform.

Test without SNI (with supporting OpenSSL versions):

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -noservername \
  < /dev/null
```

This must also hit the default route. If an older OpenSSL lacks `-noservername`, check your version's flags or use a client able to omit SNI.

### 15.11. Inspect logs

```bash
tail -n 30 /tmp/nginx-sni-lab/logs/access.log
tail -n 30 /tmp/nginx-sni-lab/logs/error.log
```

The access log may look like:

```text
sni="app.lab.test" upstream="127.0.0.1:19443"
sni="api.lab.test" upstream="127.0.0.1:19444"
sni="unknown.lab.test" upstream="127.0.0.1:19445"
```

This is illustrative. Stream sessions may be logged only after the connection ends. Logs confirm route/peer selection, not HTTP status/body inside TLS.

### 15.12. Stop the lab

Stop the lab Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Terminate both `openssl s_server` processes in the lab terminals. Confirm all processes stopped before cleaning up the directory. Never send signals to a production Nginx PID.

## 16. Troubleshooting SNI Preread Errors

| Symptom | Possible cause | Check |
|---|---|---|
| `unknown directive "stream"` | Stream module not built/loaded | `nginx -V`, packages, and dynamic modules |
| `unknown directive "ssl_preread"` | SSL preread module missing | Check `--with-stream_ssl_preread_module` |
| Every hostname hits default | Client omits SNI, wrong map, or unreadable ClientHello | Log `$ssl_preread_server_name`, OpenSSL `-servername` |
| App receives API's certificate | Map points to wrong upstream or backend picked wrong cert | Compare SNI, `$upstream_addr`, and cert SANs |
| TLS handshake fails immediately | Backend has no TLS, wrong port, or incompatible TLS policy | Connect directly to backend, check error log |
| Client receives expired certificate | Backend TLS cert expired | Inspect cert at the backend endpoint |
| Client reports hostname mismatch | Backend cert SAN does not match URL | `-verify_hostname`, SAN, and SNI |
| Nginx fails to connect upstream | IP/port, DNS, firewall, or peer down | `$upstream_addr`, error log, connect timeout |
| Unknown SNI still reaches valid backend | Default route not fail-closed or wildcard map too broad | Inspect map/default and regex/masks |
| ALPN routes wrong | Confused offer with negotiated protocol | Log ALPN offer and verify on backend/client |
| TLS version log causes confusion | Treated `$ssl_preread_protocol` as negotiated version | Remember it is the highest version advertised by client |
| HTTP/3 does not route by SNI | QUIC runs over UDP, not TLS-over-TCP preread | Use a QUIC-aware proxy/HTTP3 terminator |
| ECH client routes wrong | Inner SNI encrypted; Nginx sees only outer/public name | Design routes for ECH-aware edge or separate endpoints |
| STARTTLS does not route | TLS ClientHello is not the first bytes of the session | Use a STARTTLS-aware proxy |
| No-SNI client times out | Unsuitable default route or preread timeout | Check default policy and client behavior |
| Large/fragmented ClientHello times out | Small buffer/timeout or slow client | Inspect preread trace, buffer, and timeout |
| Stream log lacks URI | Nginx does not decrypt HTTP in passthrough | Use HTTP termination/gateway for L7 logs |
| Stream log not written yet | Session still open; access log writes on close | Monitor connection metrics; wait for session close in lab |

### 16.1. Test SNI independently of DNS

Use OpenSSL to connect to a specific IP while specifying SNI:

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername app.example.test \
  -showcerts \
  < /dev/null
```

This isolates DNS lookup from SNI-based routing. IP `203.0.113.10` is an illustrative documentation IP; replace it with an authorized test endpoint.

### 16.2. Test each backend directly

If you suspect Nginx routes properly yet the backend certificate is wrong, connect directly to the backend on an allowed network sending the same SNI:

```bash
openssl s_client \
  -connect 10.20.0.11:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  -verify_return_error \
  < /dev/null
```

If direct connection already fails, fix the backend certificate/TLS. If direct succeeds while through Nginx fails, inspect `map`, upstream, network path, and default route.

### 16.3. Separate routing errors from certificate errors

- Wrong `$upstream_addr`: `map`/route likely selected the wrong peer.
- Right upstream but wrong certificate: issue in backend virtual host/certificate/SNI handling.
- Right certificate but verification fails: CA chain, SAN, expiry, clock skew, or client trust store.
- Cannot connect upstream: port, firewall, DNS, or backend process.
- Handshake succeeds yet HTTP fails: inspect the backend application, because stream cannot see HTTP responses.

## 17. Practice Exercises with Answers

### Exercise 1. Does SNI appear before or after HTTP Host?

A client connects over HTTPS sending SNI `app.example.test`, then sends HTTP Host `api.example.test`. Which field does Nginx stream preread see?

**Answer:** SNI in ClientHello. HTTP Host appears after the TLS handshake and is encrypted; stream passthrough cannot see Host. SNI and Host do not automatically have to match, and the backend/HTTP gateway must handle authority per policy.

### Exercise 2. One IP, two hostnames

`app.example.test` and `api.example.test` both point to one Nginx stream listener on port 443. What mechanism picks the backend?

**Answer:** `ssl_preread` extracts SNI; `map` maps the hostname to an upstream group; `proxy_pass` forwards the TCP session to the selected peer.

### Exercise 3. Does Nginx need a frontend private key?

In TLS passthrough, does Nginx need `ssl_certificate_key`?

**Answer:** No. Nginx does not terminate TLS; the backend sends the certificate and holds the private key. The client verifies the backend certificate.

### Exercise 4. SNI absent in ClientHello

`$ssl_preread_server_name` is empty. Can you assume the client wants the default hostname?

**Answer:** No. The client may simply have omitted SNI. Route via an explicit default policy, or reject if the system requires SNI.

### Exercise 5. ALPN offer

A client advertises `h2,http/1.1`. Does Nginx preread know whether the backend chose `h2`?

**Answer:** No. The ALPN variable contains the client's offered list. The backend selects the protocol during the TLS handshake; Nginx passthrough cannot observe the final choice.

### Exercise 6. TLS version

`$ssl_preread_protocol` records `TLSv1.3`. Can you conclude the TLS session negotiated TLS 1.3?

**Answer:** No. The variable reflects the highest version supported by the client per ClientHello. The backend may negotiate another version.

### Exercise 7. Routing by URI

You want `app.example.test/admin` and `app.example.test/public` to hit two different backends. Can SNI preread do this?

**Answer:** No. Both share the same SNI. You must terminate TLS at an HTTP gateway to read the URI and route via `location`.

### Exercise 8. Backend certificate mismatch

Nginx routes `api.example.test` to the right backend IP, yet the client receives a certificate whose SAN lists only `app.example.test`. Where is the fault?

**Answer:** The backend's TLS virtual host/certificate does not match the SNI, or the backend chose the wrong certificate. Nginx passthrough does not alter certificates.

### Exercise 9. Unknown SNI

A map's `default` points to the admin backend. What is the risk?

**Answer:** A client sending an arbitrary SNI or no SNI gets routed into a sensitive backend. The default route should fail closed or point to a safe default endpoint, and the backend must enforce independent authentication.

### Exercise 10. HTTP/3 via stream ssl_preread

Can the same TCP SNI preread config route QUIC/HTTP/3 over UDP?

**Answer:** No. QUIC carries the TLS handshake inside QUIC CRYPTO frames over UDP; the SSL preread module inspects TLS ClientHello on TCP streams and is not a QUIC-aware proxy.

### Exercise 11. ECH

A client uses ECH, and Nginx no longer sees the origin hostname as before. Why?

**Answer:** ECH encrypts the inner ClientHello containing the real name. Nginx may see only the outer/public name. An ECH-aware edge or alternative routing architecture is required if the true hostname is needed.

### Exercise 12. STARTTLS

An SMTP client connects in plaintext, receives the greeting, and then issues STARTTLS. Why can stream `ssl_preread` not route by SNI immediately upon connect?

**Answer:** ClientHello appears only after the STARTTLS command, not as the initial bytes. A STARTTLS-aware proxy or dedicated listener design is required.

### Exercise 13. One HTTP/2 connection

A client opens a single HTTP/2 connection and sends 50 streams. Can Nginx stream passthrough distribute those 50 streams across multiple backends?

**Answer:** No. Nginx selects a backend per TCP connection; the entire TLS connection and all streams within it go to the same peer.

### Exercise 14. Logs missing request URI

Why does the stream access log contain only SNI, bytes, and session time?

**Answer:** TLS terminates at the backend. Nginx does not decrypt HTTP requests, so it has no URI, method, or HTTP status. An L7 gateway or application logs are needed for those fields.

### Exercise 15. Is SNI authorization?

A client sends SNI `payments.example.test`. Can you grant permission to invoke the payments API based on that?

**Answer:** No. SNI is merely the hostname requested by the client, not user or business-permission authentication. The backend must enforce authentication and authorization.

### Exercise 16. Preread timeout

A client opens a TCP connection without sending ClientHello. Which directive limits how long preread waits?

**Answer:** `preread_timeout` in the `stream` context. Choose a value that avoids holding resources indefinitely while still accommodating legitimate slow-network clients.

## 18. Implementation Checklist

- [ ] Decided clearly between TLS passthrough and TLS termination.
- [ ] Verified the stream module and `ngx_stream_ssl_preread_module` exist in the binary.
- [ ] `ssl_preread on;` sits inside the stream server on the right TCP listener.
- [ ] `$ssl_preread_server_name` is used as a map key with a hostname allowlist.
- [ ] Default route for empty/unmatched SNI is designed fail-closed.
- [ ] Map values point to controlled upstream groups/addresses; arbitrary SNI is never used as a DNS target.
- [ ] Backend TLS certificates have SANs matching hostnames and chains trusted by clients.
- [ ] Distinguished SNI from HTTP Host, URI, ALPN offer, and negotiated protocol.
- [ ] Did not assume `$ssl_preread_protocol` is the negotiated TLS version.
- [ ] Evaluated ECH, QUIC/HTTP3, STARTTLS, and clients omitting SNI.
- [ ] `preread_buffer_size` and `preread_timeout` suit real ClientHellos.
- [ ] `proxy_connect_timeout` and `proxy_timeout` fit backend sessions.
- [ ] Stream access log records SNI, ALPN offer, upstream, bytes, and session time as needed.
- [ ] Understood stream access logs lack URIs/HTTP statuses and may only write on session close.
- [ ] Verified routing with OpenSSL/curl per hostname and per backend.
- [ ] Tested no-SNI, unknown SNI, certificate mismatch, and upstream down.
- [ ] Did not treat SNI as authorization; backends enforce authentication and authorization.
- [ ] Avoided HTTP/stream listener conflicts on the same IP:port.
- [ ] Ran `nginx -t` and reloaded the right instance.
- [ ] Checked logs/metrics after changes and prepared a rollback plan.

## 19. Summary

`ssl_preread` lets Nginx stream read select fields from a TLS ClientHello—particularly SNI, ALPN offers, and the highest TLS version supported by the client. Pairing `map` with upstream groups lets Nginx choose backends by hostname without terminating TLS.

This fits when sharing one TCP listener across multiple TLS services while preserving the TLS handshake end-to-end to backends. Backends present certificates, negotiate TLS, and process application protocols. Clients verify backend certificates; Nginx stream merely relays the stream.

Its limits must be clear: preread cannot read HTTP Host, URIs, cookies, headers, bodies, HTTP statuses, or gRPC methods. ALPN and TLS version are client offers, not final handshake outcomes. Clients may omit SNI; ECH can conceal the true hostname; QUIC/HTTP3 and STARTTLS do not behave like standard TLS-over-TCP ClientHellos.

SNI is a client-supplied routing signal, not authorization. Use hostname allowlists, fail-closed default routes, controlled upstreams, suitable timeouts/logging, and verify certificates at the proper TLS endpoint. When HTTP inspection or routing is needed, terminate TLS at a gateway authorized to decrypt.

## References

- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [NGINX — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [NGINX — ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html)
- [NGINX — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [NGINX — ngx_stream_map_module](https://nginx.org/en/docs/stream/ngx_stream_map_module.html)
- [RFC 6066 — Transport Layer Security (TLS) Extensions: Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [RFC 9849 — TLS Encrypted Client Hello](https://www.rfc-editor.org/rfc/rfc9849)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
