# Role of Nginx at the TLS Termination Point

## 1. What Is a TLS Termination Point?

In a web system, clients typically access `https://app.example.test` to exchange data over **HTTPS** (HTTP protected by TLS). When Nginx serves as the **TLS termination point**, Nginx itself accepts the TLS connection, presents the certificate, completes the cryptographic handshake, and decrypts TLS records to process the HTTP request.

Example e-commerce application deployment:

```text
Browser (HTTPS)
       |
       | TLS established with Nginx
       v
Nginx (TLS endpoint + HTTP reverse proxy)
       |
       | Internal HTTP or separate HTTPS to backend
       v
Application (API, frontend, WebSocket, gRPC...)
```

**Key point:** Nginx terminates TLS on the **client → Nginx** hop. The **Nginx → upstream** hop is a separate connection, which may use unencrypted HTTP or a newly established HTTPS connection. You must not conclude that "the entire path is secure" simply because the browser displays the HTTPS padlock.

This lesson belongs to the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module. The content is set in the practical context of Nginx acting as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; it also connects to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

**Expected outcomes:** learners can explain the TLS protection boundary, certificate and private key responsibilities, the roles of SNI/ALPN, HTTP→HTTPS design, how to send the scheme to the backend, the differences between termination/re-encryption/passthrough, and how to verify using `openssl`, `curl`, and logs.

## 2. Nginx Simultaneously Holds Two Roles Across Two Connections

On the external side, Nginx is a **TLS server**. After the handshake completes, it acts as an **HTTP server** to the client. On the internal side, it can simultaneously act as an **HTTP client** when sending requests to the application.

```mermaid
flowchart LR
    C["Browser / API client"]
    N["Nginx<br/>TLS server + HTTP reverse proxy"]
    B["HTTP backend"]
    C -->|"TLS 1.2/1.3; HTTPS"| N
    N -->|"HTTP/1.1; no TLS"| B
    B -->|"HTTP response"| N
    N -->|"HTTPS response"| C
```

Example when a client calls `GET /api/orders`:

1. The client connects to the IP address/HTTPS port that Nginx listens on, typically TCP 443.
2. The client sends a TLS ClientHello, which may include **SNI** (hostname) and an **ALPN** list (supported application protocols).
3. Nginx selects the matching HTTPS configuration, sends the certificate chain, and performs the TLS handshake steps to establish session keys.
4. Once TLS is established, Nginx receives the HTTP request **inside the encrypted connection**.
5. Nginx uses `server_name`, `location`, access policies, and `proxy_pass` to decide how to handle it.
6. Nginx creates a **new** upstream request to the backend, which may be unencrypted or over a separate TLS session.
7. Nginx receives the backend response and sends it back to the client over the external TLS connection.

If the client uses **HTTP/2 over TLS** while the backend only supports HTTP/1.1, Nginx can still serve traffic normally: these are two separate connections/protocols.

### What Does "Decryption at Nginx" Mean?

Because Nginx performs encryption/decryption at its endpoint, it can inspect the method, URI, headers, and body after TLS. This enables Nginx to:

- Select `location /api/`, `/assets/`, or `/`.
- Apply `limit_req`, `limit_conn`, `allow`/`deny`, and appropriate authentication policies.
- Route `proxy_pass` to an `upstream` and use load balancing.
- Add, remove, or normalize HTTP headers.
- Perform gzip, buffering, caching, or static file serving as needed.
- Write access logs with URI, status, and upstream timing.

This is **different from TLS passthrough**, where Nginx does not decrypt HTTP at the HTTP layer for the forwarded stream.

## 3. TLS Handshake at Nginx: Steps to Understand

You do not need to memorize every field of a TLS packet to configure Nginx, but you do need to know the endpoint's responsibilities:

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS endpoint
    participant A as HTTP backend
    C->>N: TCP connect / TLS ClientHello (SNI, ALPN)
    N-->>C: ServerHello, certificate, TLS handshake messages
    C->>C: Verify domain name, CA, validity period, signature, and policy
    C-->>N: Complete TLS handshake, establish session keys
    C->>N: HTTP request over TLS
    N->>A: HTTP request (or separate HTTPS)
    A-->>N: HTTP response
    N-->>C: HTTP response protected by TLS
```

This model **simplifies** the TLS 1.2/1.3 sequence. A certificate does not directly "encrypt the entire HTTP response": TLS uses negotiated session keys to encrypt data, while the private key/certificate participates in proving identity and protecting the handshake according to the algorithm suite.

The client verifies:

- Whether the certificate is valid for the **hostname** being accessed (SAN/domain).
- Whether a trust chain can be built from the server certificate through intermediate CAs to a trust store.
- Whether the certificate is within its validity period and meets the client's verification requirements.
- Whether the handshake negotiates an acceptable TLS version/cipher suite/algorithm.

Nginx must keep the **private key** secure. A normal client only receives the public certificate and handshake messages, **never the private key**.

**Limitations of TLS:** TLS protects the network connection against eavesdropping/undetected tampering and authenticates the endpoint via PKI, but it does not prevent a backend application from having SQL injection vulnerabilities, flawed authorization, caching responses for the wrong user, or storing logs containing sensitive data.

## 4. Certificate, Private Key, and Full Chain: What Must Nginx Manage?

In an HTTP module HTTPS configuration:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

| Component | Role | Operational Principle |
| --- | --- | --- |
| `ssl_certificate` | Path to PEM containing the server certificate and required certificate chain | Server certificate comes first, intermediate CAs follow; do not include root CA unnecessarily |
| `ssl_certificate_key` | Private key corresponding to the certificate | Grant read permission only to the required process; do not put in Git/repo/logs |
| `server_name` | Hostnames served by the server block | Does not replace the requirement that the cert must be valid for the hostname |
| `listen 443 ssl` | Specifies the socket accepting TLS in the HTTP context | `ssl` here is a `listen` parameter, not the legacy `ssl on;` directive |
| Client trust store | Where the client stores trusted CAs | Not a single file that Nginx can impose on every client |

In production, a certificate chain usually consists of **leaf cert + intermediate CA cert(s)**. If an intermediate is omitted, some clients will report `unable to get local issuer certificate` even though other browsers may have cached the intermediate and still connect.

**A valid certificate does not make a private key safe if file permissions are too broad.** Lock down file permissions, backups, secrets access control, and rotation procedures. The Nginx master process must be able to read the key to start/reload, while workers run under the granted application privileges.

### Self-Signed Certificates vs. CA-Trusted Certificates

- **Self-signed**: useful for labs, but clients do not trust them by default unless the cert/CA is added to the trust store.
- **Publicly trusted CA certificate**: suitable for public hostnames after completing domain validation and chain setup.
- **Internal CA**: suitable for backend/enterprise networks if the relevant clients are configured to trust that CA.

**Do not use `curl -k`/`--insecure` as an operational solution**; it skips certificate verification and can mask a misconfiguration or a man-in-the-middle attacker.

## 5. SNI, `server_name`, and HTTPS Virtual Hosts

Multiple domains can arrive at the same IP/port 443:

```text
api.example.test ───┐
                    ├── 203.0.113.10:443 ──> Nginx HTTPS
shop.example.test ──┘                            |
                                                 +--> HTTP routing
```

**SNI (Server Name Indication)** is part of the TLS ClientHello that allows the client to indicate its intended hostname **before the HTTP request is decrypted**. Nginx uses SNI and the HTTPS server configuration to select the certificate and related settings; after the handshake, the HTTP request's `Host` must still be handled at the HTTP layer.

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api-key.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop-key.pem;

    location / {
        proxy_pass http://127.0.0.1:4173;
    }
}
```

The cert/key files must exist, match the hostname, and be readable. If an older client **does not send SNI**, Nginx may select the certificate of the default server for that address/port pair. That can cause a hostname mismatch error if the default certificate does not cover the domain the client wants to access.

**SNI and HTTP Host are not a single field.** Cases can exist where SNI and Host differ. If security policy requires them to be consistent, appropriate checks must be enforced; do not rely on server block selection as proof that every domain name has been verified.

### Default Server and Policy for Unexpected SNI

Some systems want to reject handshakes for unserved domain names:

```nginx
# For Nginx versions supporting ssl_reject_handshake.
server {
    listen 443 ssl default_server;
    ssl_reject_handshake on;
}
```

Use according to your requirements and Nginx version. A default server without a certificate does not fit every version or client; test with clients both with and without SNI, load balancers, health probes, and operational rules.

## 6. ALPN: Nginx Selects HTTP/1.1 or HTTP/2 After TLS

**ALPN** is an extension in the TLS handshake used to negotiate the application protocol for the external connection, such as `http/1.1` and `h2` (HTTP/2). HTTP/2 uses ALPN when running over TLS in common deployments.

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Syntax for ngx_http_v2_module since Nginx 1.25.1:
    http2 on;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

**Requirements:** `http2 on;` has been available since version **1.25.1** and requires the HTTP/2 module to be built/loaded. Older versions commonly used `listen 443 ssl http2;`; do not mix syntax across versions without checking.

Even if the client selects `h2`, Nginx can still make **HTTP/1.1 requests to the upstream** via `proxy_pass`. ALPN between the client and Nginx does not negotiate on behalf of the Nginx → backend connection.

### HTTPS Does Not Automatically Mean HTTP/2 or HTTP/3

- **HTTPS** describes HTTP protected by TLS, without requiring HTTP/2.
- HTTP/1.1 can run over TLS.
- HTTP/2 typically runs over TLS on a TCP connection to Nginx.
- HTTP/3 runs over **QUIC/UDP**, which has separate configuration and build support; it is not automatically enabled by adding `listen 443 ssl`.

**Principle:** distinguish TLS version, HTTP version, and transport; do not infer one from the name of another.

## 7. Three Common Architectures: Termination, Re-Encryption, and Passthrough

These three choices share the same client entry point but have different trust boundaries.

### Model A — TLS Termination Followed by Internal HTTP

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS"| N["Nginx<br/>decrypts HTTP"]
    N -->|"HTTP plaintext"| B["Backend"]
```

Strengths: Nginx centralizes certificates, routing, caching, WAF/ACL, logging, and load balancing. The backend does not have to handle TLS on this hop.

In return, data from Nginx to the backend is **unencrypted in transit**. This can be reasonable when the backend is on loopback/Unix socket or a protected private network with a clear threat model; do not automatically treat a VPC/private subnet as proof that everything inside is trustworthy.

### Model B — Termination at Nginx, Then TLS to Upstream

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS TLS A"| N["Nginx<br/>decrypt + route"]
    N -->|"HTTPS TLS B"| B["Backend<br/>TLS server"]
```

Nginx **decrypts TLS A** to process HTTP, then opens a **new TLS B** connection using `proxy_pass https://...`. Certificates and trust/hostname verification on the two connections are managed separately.

This is **TLS re-encryption**, not "the original TLS preserved end-to-end." Data is decrypted inside Nginx; Nginx is a trusted entity capable of reading the content and issuing a new request.

### Model C — TLS Passthrough to Backend

```mermaid
flowchart LR
    C["Client"] -->|"TLS to backend"| N["Nginx stream TCP<br/>no HTTP decryption"]
    N -->|"Forward TLS records"| B["Backend<br/>TLS endpoint"]
```

In this model, the backend is the actual TLS endpoint. Nginx can forward TCP/UDP in `stream` and, when the appropriate module is available, peek at **SNI/ALPN in ClientHello** to select a backend without decrypting HTTP content.

**Nginx cannot normally apply `location /api/`, `proxy_cache`, HTTP header rewriting, or body inspection** when it only forwards TLS ciphertext. This model fits when the backend must own the TLS key or when policy mandates TLS all the way to the final application.

| Criterion | Terminate + HTTP | Terminate + HTTPS | TLS Passthrough |
| --- | --- | --- | --- |
| Nginx holds private key for external TLS | Yes | Yes | Not necessarily |
| Nginx reads URI/HTTP headers | Yes | Yes | No |
| Uses `location`, HTTP cache, URI-based rate limiting | Yes | Yes | Not at the HTTP layer of ciphertext |
| TLS encrypts backend hop | No | Yes, if verified properly | Yes, between client and backend |
| Backend certificate | Not required | Required for TLS B | Required for client TLS |
| Nginx can log HTTP URI | Yes | Yes | No when purely passthrough |

There is no "absolutely secure" model. Choose based on HTTP observability requirements, key ownership, backend capabilities, and network boundaries.

## 8. Basic HTTPS Configuration: Nginx as HTTP TLS Endpoint

The example below illustrates a production virtual host **with an already-issued certificate** and an internal HTTP backend:

```nginx
# HTTP block redirecting to HTTPS; placed in the http context.
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

# TLS endpoint block.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Explicit protocol policy on compatible builds.
    ssl_protocols TLSv1.2 TLSv1.3;

    # Session reuse helps reduce part of the handshake cost.
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://127.0.0.1:4173;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Key explanations:

1. `listen 443 ssl` starts the HTTPS listener; Nginx requires a valid certificate and private key.
2. `ssl_protocols TLSv1.2 TLSv1.3` restricts TLS versions; the build/OpenSSL must support TLS 1.3.
3. `ssl_session_cache` enables TLS session reuse via supported mechanisms; it does not cache HTTP responses.
4. `proxy_pass http://...` creates an HTTP request **without TLS** to the internal upstream.
5. `X-Forwarded-Proto $scheme` informs the backend that the request external to Nginx was received over HTTPS (when Nginx directly terminates TLS).
6. `proxy_http_version 1.1` controls the **upstream HTTP version**, not the TLS version or the client's HTTP version.
7. `return 308` on the HTTP port is a **redirect to the client**. It does not encrypt the initial HTTP request the client already sent.

**Implementation note:** the example assumes backends 3000/4173 actually run on the same host/network namespace. When Nginx runs in a separate container, `127.0.0.1` only points to the Nginx container and will not automatically reach another backend container.

For services included into `http`, only add `server` blocks at the appropriate level; do not nest a new `http { ... }` block inside `http`.

## 9. TLS Policy: Version, Ciphers, Sessions, and CPU Cost

### Choosing TLS Versions

Use TLS 1.2 and TLS 1.3 in Nginx/OpenSSL environments that support them:

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
```

**Do not enable SSLv3 or TLS 1.0/1.1 just to make an old client work** without analyzing security requirements and obtaining an approved exception. Since Nginx 1.27.3, official documentation notes that default TLS protocols changed to TLS 1.2/1.3 for supporting builds; older versions had different historical defaults. Therefore, check `nginx -V` and version-specific documentation rather than memorizing fixed defaults.

### Cipher Suites

`ssl_ciphers` configures cipher groups as understood by OpenSSL for applicable protocols, but **TLS 1.3 cipher suites are managed differently** from many older cipher syntaxes. Do not copy legacy lists containing RC4/3DES just because they appear in historical docs. If custom configuration is needed, evaluate it alongside the OpenSSL version, security policy, and supported client set.

### Session Resumption

```nginx
ssl_session_cache shared:SSL:10m;
ssl_session_timeout 10m;
```

Session resumption can reduce handshake overhead. It **does not guarantee every reconnect will reuse a session**; it depends on the client, TLS 1.2/1.3, ticket/key rotation, timeouts, and Nginx conditions. `ssl_session_tickets`, if used, requires a proper ticket key policy; enable/disable according to operational goals rather than applying an old trick across every version.

### TLS 1.3 0-RTT

Early data/0-RTT carries a **replay** risk, especially for state-changing requests. Do not enable it solely for lower TTFB. If a system allows early data, it must enforce anti-replay policies and distinguish HTTP methods/idempotency.

**Summary:** Nginx terminating TLS is responsible for cryptography policy, CPU resources, session state RAM, certificates, and handshake errors; this is an infrastructure function, not just a line like `ssl on`.

## 10. HTTP → HTTPS and HSTS: Redirects Do Not Replace TLS

A typical configuration has two server blocks:

```nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Illustrates only a short HSTS rollout phase.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

**A 308 redirect** instructs the client to re-request over HTTPS. The initial HTTP request is still unprotected by TLS, so users typing HTTP directly on an untrusted network face risk on the first hop. **HSTS** helps browsers remember to use HTTPS on subsequent visits after receiving the header over a valid HTTPS connection.

- `max-age=300` is a 5-minute testing phase, **not a default production policy**.
- Only increase the duration and add `includeSubDomains`/`preload` after inventorying all subdomains and recovery procedures; those settings can cause a wide outage if any host lacks valid HTTPS.
- The HSTS header must be sent in an **HTTPS response**; do not treat HSTS over HTTP as a trustworthy signal.
- `add_header ... always` ensures the header appears on many error statuses as well; check **`add_header` inheritance** rules when child locations declare other headers.
- Canonical URL redirects must preserve query strings accurately (`$request_uri`) and avoid building URLs from an untrusted Host header if it could lead to an open redirect.

**Do not confuse lab ports with production:** HTTPS normally uses port 443. When testing on port 8443, the redirect must include that port in the target URL unless an external proxy/port mapping exists.

## 11. Path to the Backend: Plain HTTP or Separate HTTPS?

A configuration terminating TLS externally while forwarding internal HTTP:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

**Does not encrypt** data on that hop. If the backend resides on another host, traffic crossing switches/VPCs/cluster overlays can still be exposed under certain threat models. To encrypt the backend hop, use upstream HTTPS **with certificate verification**.

```nginx
location /api/ {
    proxy_pass https://backend.internal.example:8443;
    proxy_http_version 1.1;

    # Name used for upstream TLS SNI and certificate verification.
    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;

    # Enable upstream certificate verification; do not trust by default.
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host backend.internal.example;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Requirements: `backend.internal.example` must have DNS, IP/port, a TLS server, and a valid certificate signed by a CA in `internal-ca.pem`; Nginx must have permission to read the CA file. In many applications, the backend expects the `Host` header to be the public host (for example `app.example.test`) rather than an internal host; in that case, configure `Host` per the application contract while keeping the upstream TLS verification name matching the certificate.

**Be careful:** per Nginx documentation, `proxy_ssl_verify` defaults to `off`. Writing `proxy_pass https://...` **is not enough to ensure Nginx verifies the upstream hostname/certificate**. Enable `proxy_ssl_verify on`, configure the appropriate CA and SNI, and never use `proxy_ssl_verify off` to hide certificate errors.

### Two Separate TLS Systems

| Property | Client → Nginx | Nginx → HTTPS Backend |
| --- | --- | --- |
| TLS server | Nginx | Backend |
| TLS client | Browser/app client | Nginx |
| Certificate presented | App's public cert | Internal backend cert |
| Certificate verification | Verified by browser/client | Verified by Nginx when verify is enabled |
| SNI | Client-facing public name | Backend's `proxy_ssl_name` |
| Cipher/TLS session | Session A | Session B, independent |
| HTTP headers | Decrypted client request | New request generated by Nginx |

Because data passes through Nginx memory as decrypted HTTP, this is **re-encryption**, not end-to-end encryption unreadable by Nginx.

## 12. When Nginx Sits Behind a Load Balancer That Already Terminated TLS

Another common architecture:

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS"| LB["CDN / LB<br/>TLS termination"]
    LB -->|"Internal HTTP"| N["Nginx HTTP"]
    N -->|"HTTP or HTTPS"| B["Backend"]
```

Here, **the load balancer is the client-facing TLS endpoint**, while Nginx receives HTTP from the LB. If Nginx inspects `$scheme` on the incoming connection, it will be `http`, even though the original browser used HTTPS.

Common headers:

- `X-Forwarded-Proto: https`: the request scheme observed at the LB hop.
- `X-Forwarded-For`: the chain of client/proxy IPs traversed.
- `Forwarded: for=...;proto=https`: the RFC 7239 standard form.

**Do not trust these headers solely because of their names.** A client can also send `X-Forwarded-Proto: https` itself on an HTTP connection. Only accept such metadata when **the direct peer is a trusted LB/CDN**, the upstream layer stripped/overwrote forged values, and Nginx cannot be reached via a path that bypasses the LB.

If the LB is the sole ingress source and has a contract to send clean headers, for example:

```nginx
# Only for ingress from a verified LB; do not use on public-facing Nginx directly.
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
}
```

On an Nginx receiving HTTPS directly from browsers, **prefer `$scheme`** when setting `X-Forwarded-Proto` because Nginx itself knows the connection protocol it accepted. For Nginx behind a TLS-offloading LB, you need a trust policy to propagate the original scheme. Check for both redirect loops and how the backend constructs URLs/cookies.

### Why Can Infinite Redirect Loops Occur?

1. Browser calls `https://app.example.test` at the LB.
2. LB terminates TLS and forwards HTTP to Nginx.
3. Backend/Nginx sees `$scheme=http` and returns a redirect to `https://app.example.test`.
4. Browser follows the redirect, going through LB → HTTP → Nginx again, causing a loop.

Do not fix this by "blindly trusting every `X-Forwarded-Proto`" on a public listener. Place the HTTPS redirect rule at **the true entry endpoint**, propagate a trusted scheme across hops, and only redirect when the request genuinely arrived over HTTP by design.

## 13. Mutual TLS (mTLS): Verifying the Client Too

Standard server TLS authenticates the **server** to the client. If you also need to authenticate **clients via certificates**, Nginx can be configured for mTLS at the TLS termination point.

```nginx
# Example Nginx HTTP mTLS: only use when an internal client CA exists.
server {
    listen 443 ssl;
    server_name private.example.test;

    ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server-key.pem;

    ssl_client_certificate /etc/nginx/pki/client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

When mTLS policy is enabled, the client must present a certificate chain that Nginx can verify against the configured CA and conditions. However, **mTLS does not automatically determine API permissions**: identity from the certificate must be mapped into business-level authentication/authorization.

Variables like `$ssl_client_verify` and `$ssl_client_fingerprint` can be used for logging or controlled policy enforcement. **Do not automatically forward the entire certificate/client identity to the backend** if the backend does not need it: it may contain personal/sensitive data, and the backend must ensure it only trusts headers generated by Nginx.

mTLS on **Nginx → backend** is a separate configuration (proxy client certificate/key plus server certificate verification), and does not automatically occur just because clients use mTLS to Nginx:

```nginx
# Illustration of mTLS on the HTTPS upstream hop.
location /internal/ {
    proxy_pass https://backend.internal.example:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;

    proxy_ssl_certificate     /etc/nginx/pki/nginx-client.pem;
    proxy_ssl_certificate_key /etc/nginx/pki/nginx-client-key.pem;
}
```

On this hop, the backend authenticates **Nginx as a TLS client**. Nginx may also have authenticated external browsers/clients in an independent TLS session. The two authentications have different goals and trust chains.

## 14. TLS Passthrough in `stream`: Limits on HTTP Visibility

If the goal is for the backend to own the end-to-end TLS session, Nginx can use stream proxying to **forward TLS TCP** instead of terminating TLS in the HTTP server.

```nginx
# Configured in the main context, NOT inside http {}.
# Requires stream and stream_ssl_preread modules to be built/loaded.
stream {
    map $ssl_preread_server_name $tls_target {
        api.example.test 127.0.0.1:9443;
        default          127.0.0.1:9444;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_target;
    }
}
```

This example selects a backend based on **SNI read from ClientHello** without decrypting the request. Nginx does not need a private key for TLS passthrough because the TLS handshake is completed by the backend.

**Distinguish carefully:**

- `ssl_preread on` is not the `listen 443 ssl` of TLS termination.
- SNI in a standard ClientHello is metadata for initial routing, **not an authenticated client identity**; the name can be spoofed.
- The backend must have the certificate/key and support the forwarded hostname.
- If a client lacks SNI or uses related SNI-concealing technologies, routing by `$ssl_preread_server_name` needs an appropriate fallback.
- With `stream` passthrough, Nginx cannot read the HTTP path, method, cookies, or body, and cannot execute HTTP `location` blocks on encrypted content.
- The `stream` module and `stream_ssl_preread` may not be built by default. Use `nginx -V` to inspect the current binary's capabilities.

An architecture can have both an HTTP TLS termination listener and a stream passthrough listener, **but two independent blocks cannot occupy the exact same IP:port** without a specific listener/routing mechanism. Do not place both examples on `0.0.0.0:443` and expect both to work automatically.

## 15. How TLS Termination Interacts with WebSocket, gRPC, Caching, and Access Control

### WebSocket

Traditional WebSocket starts with an HTTP/1.1 Upgrade handshake:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-key.pem;

    location /ws/ {
        proxy_pass http://127.0.0.1:9010;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

When a client uses **`wss://`** to Nginx, external TLS terminates at Nginx, and Nginx can establish an **unencrypted** WebSocket tunnel to the backend. `wss://` on the client side **does not automatically guarantee** TLS from Nginx to the backend. Upgrade headers and timeouts are WebSocket-specific requirements, not tasks solved by `ssl_certificate` alone.

### gRPC

Traditional gRPC is built on HTTP/2. Nginx can receive gRPC over TLS from clients and proxy it to a gRPC backend using `grpc_pass`:

```nginx
server {
    listen 443 ssl;
    http2 on; # For Nginx >= 1.25.1 with http_v2 module.
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-key.pem;

    location /acme.EchoService/ {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
```

If the gRPC backend must use TLS, configure `grpcs://` and appropriate verification policies from the **gRPC module**. Do not arbitrarily change `proxy_http_version 1.1` to "upgrade" `proxy_pass` to gRPC.

### Cache and Buffering

Only after decrypting HTTPS can Nginx evaluate the HTTP method, URI, response headers, and cache key at the HTTP layer when using `proxy_cache`. Do not mistakenly cache personalized responses, tokens, or sensitive data. When Nginx accepts HTTPS but proxies internal HTTP, both cache policies and access logs must still handle application data safely.

### Rate Limiting and IP Addresses

`limit_req_zone $binary_remote_addr` relies on the client address recognized by Nginx. When TLS terminates at a CDN/LB in front of Nginx, `$remote_addr` may be the proxy's IP. If Real IP is misconfigured, multiple clients share a single key or IPs can be spoofed via headers. **TLS termination and client IP determination are two independent problems** that must be designed together.

## 16. Logging and Observing a TLS Endpoint

A log format for an Nginx HTTP HTTPS server can be declared in `http`:

```nginx
log_format tls_diag
    '$remote_addr "$request" status=$status '
    'tls_version="$ssl_protocol" cipher="$ssl_cipher" '
    'sni="$ssl_server_name" alpn="$ssl_alpn_protocol" '
    'http_proto="$server_protocol" '
    'host="$host" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time upstream_time="$upstream_response_time"';
```

Then inside `server`:

```nginx
access_log /var/log/nginx/tls-access.log tls_diag;
error_log  /var/log/nginx/tls-error.log warn;
```

| Variable | Description | Avoid Misconceptions |
| --- | --- | --- |
| `$ssl_protocol` | TLS version of the client → Nginx connection | Does not tell what TLS version an HTTPS backend uses |
| `$ssl_cipher` | Cipher suite of the established connection | Does not tell the backend cipher |
| `$ssl_server_name` | SNI value sent by the client | Not proof that the client owns the hostname |
| `$ssl_alpn_protocol` | Protocol negotiated via ALPN, if any | Does not confirm the upstream HTTP version |
| `$server_protocol` | HTTP protocol of the request Nginx received | Not the protocol of `proxy_pass` |
| `$upstream_addr` | Backend peer Nginx contacted | Does not automatically verify upstream TLS security |
| `$upstream_status` | Upstream HTTP status if available | Can be empty when failing before HTTP |
| `$upstream_response_time` | Upstream duration | Does not show external TLS handshake time if the request never completed |

**Note:** standard access logs are typically written **after an HTTP request occurs**. If the TLS handshake fails before the client sends HTTP, there may be no corresponding access log entry. In that case, inspect the **error log**, listener metrics, or properly authorized TLS observation tools.

Do not log private keys, full Authorization headers, client certificates, or session ticket secrets. TLS debugging variables can still expose infrastructure details, so manage retention and read permissions accordingly.

## 17. Lab Practice: Generating a Self-Signed Certificate and Running HTTPS on Nginx

This lab uses Linux, OpenSSL, Nginx, and Node.js. **Only demonstrate in an environment you are authorized to modify**. Never place test self-signed certificates or echo endpoints revealing internal info on the public Internet.

### Preparation

Assume:

- Nginx has permission to read configurations and keys.
- Port `127.0.0.1:8443` is used for lab HTTPS and `127.0.0.1:8080` for the redirect.
- A Node.js backend listens on `127.0.0.1:3000` on the same host/network namespace.
- The Nginx binary has `ngx_http_ssl_module` and OpenSSL supports TLS 1.2/1.3.

**Step 1 — Generate a self-signed cert/key with the correct SAN**

```bash
sudo install -d -m 755 /etc/nginx/tls-lab

sudo openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -keyout /etc/nginx/tls-lab/server.key \
  -out /etc/nginx/tls-lab/server.crt \
  -days 2 \
  -subj "/CN=app.example.test" \
  -addext "subjectAltName=DNS:app.example.test"

sudo chmod 600 /etc/nginx/tls-lab/server.key
sudo chmod 644 /etc/nginx/tls-lab/server.crt
```

In this example, the private key is readable only by the owner; the directory allows access to the public certificate. The Nginx master or user running Nginx needs appropriate read permissions on the key. In environments with sandboxing/systemd `PrivateTmp`/SELinux/AppArmor, file paths must conform to the corresponding policies. The certificate is valid for only **2 days** for lab use and is **not trusted by public CAs**.

**Step 2 — Start the echo backend**

Create `https-echo.js` in your dedicated lab directory:

```javascript
const http = require("node:http");

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify({
    method: req.method,
    path: req.url,
    host: req.headers.host ?? null,
    forwardedProto: req.headers["x-forwarded-proto"] ?? null,
    forwardedFor: req.headers["x-forwarded-for"] ?? null,
    peer: req.socket.remoteAddress
  }, null, 2) + "\n");
}).listen(3000, "127.0.0.1", () => {
  console.log("Lab backend at http://127.0.0.1:3000");
});
```

Run in another terminal:

```bash
node https-echo.js
```

The `peer` field at the backend is typically Nginx, not the original client IP: the backend sees the **new TCP hop created by Nginx**.

**Step 3 — Configure Nginx on unprivileged ports**

```nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    return 308 https://app.example.test:8443$request_uri;
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls-lab/server.crt;
    ssl_certificate_key /etc/nginx/tls-lab/server.key;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:LAB_TLS:2m;
    ssl_session_timeout 10m;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

This snippet consists of server blocks **in the `http` context**. If the site file already sits under `conf.d` included inside `http`, do not wrap another `http { ... }` around it. Verify before reloading:

```bash
sudo nginx -t
sudo nginx -T
```

Only after `nginx -t` passes, apply using the machine's Nginx management mechanism:

```bash
sudo systemctl reload nginx
```

If reload reports errors due to the key file, port conflicts, missing TLSv1.3 module support, or wrong context, fix the root cause first instead of skipping verification.

**Step 4 — Test the HTTP-to-HTTPS redirect**

```bash
curl -i \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/orders?sort=desc'
```

Expected HTTP `308` response containing the header:

```http
Location: https://app.example.test:8443/api/orders?sort=desc
```

This is a redirect, **not** a TLS handshake on port 8080. If a client does not follow redirects, Nginx will not automatically issue an HTTPS request on the client's behalf.

**Step 5 — Call HTTPS and verify the cert without using `-k`**

Use `--resolve` to map the lab hostname to loopback while preserving accurate SNI/Host:

```bash
curl -i \
  --cacert /etc/nginx/tls-lab/server.crt \
  --resolve app.example.test:8443:127.0.0.1 \
  'https://app.example.test:8443/api/orders?sort=desc'
```

When the self-signed certificate matches the hostname and is explicitly used as a trust anchor for the test, `curl` can verify TLS. If the host's `curl` client does not support that trust policy or the cert path is unreadable, fix the CA/trust/permissions properly rather than adding `-k`.

The echo backend typically receives JSON containing:

```json
{
  "method": "GET",
  "path": "/api/orders?sort=desc",
  "host": "app.example.test",
  "forwardedProto": "https",
  "forwardedFor": "127.0.0.1",
  "peer": "127.0.0.1"
}
```

The key thing to confirm is **`forwardedProto=https` while the backend is actually listening on HTTP**. Thus, Nginx terminated TLS on the outside and proxied a new HTTP request inside. The two `127.0.0.1` occurrences are only because the lab runs on loopback; on multi-host systems, the Nginx peer and client IP can differ.

**Step 6 — Inspect the TLS handshake and certificate**

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -showcerts
```

Observe the cert chain, TLS protocol, cipher, and selected ALPN (if any). The lab example **does not enable HTTP/2**, so it may only select `http/1.1` or no ALPN depending on build/config. The `-alpn h2,http/1.1` flag is the **client's offer**, not proof that the server has HTTP/2 enabled.

Command to inspect certificate details:

```bash
openssl x509 -in /etc/nginx/tls-lab/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

`openssl s_client` alone prints handshake details; check certificate/hostname verification status as well if you want to prove trust. Using `curl --cacert` with the matching hostname is an easy-to-interpret test for the lab.

## 18. Troubleshooting TLS by Failure Type and Boundary

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| `nginx -t` fails to read key | Wrong file permissions or `ssl_certificate_key` path | Check owner/mode, secret mount, error log |
| TLS reports hostname mismatch | Cert SAN lacks the hostname requested by client | Check `openssl x509 -ext subjectAltName`, `curl` hostname, and SNI |
| Client reports untrusted chain | Missing intermediate CA or untrusted self-signed cert | Check fullchain, trust store, and lab `--cacert` |
| `wrong version number` / `HTTP request was sent to HTTPS port` | Sending plaintext HTTP to a TLS socket or vice versa | Compare URL scheme, port, `listen ... ssl` |
| SNI mismatch, wrong domain cert returned | Default server used, client did not send/changed SNI | `openssl s_client -servername ...`, `server_name` |
| HTTP/2 not negotiated | Module not built, `http2 on;` not enabled, ALPN mismatch | `nginx -V`, `curl -v --http2`, `$ssl_alpn_protocol` |
| Client HTTPS succeeds but backend only sees HTTP | This may be intentional termination by design | Check `proxy_pass http://...` and backend echo |
| HTTPS to backend fails verification | Wrong upstream CA/SNI/hostname/chain | `proxy_ssl_verify`, `proxy_ssl_name`, error log |
| `502 Bad Gateway` | Backend down, wrong port/protocol, upstream TLS error | `$upstream_addr`, error log, call backend from Nginx host |
| HTTPS redirect loop behind CDN | LB terminated TLS but downstream thinks original request is HTTP | Check trusted scheme propagation, redirects at each hop |
| `curl -k` succeeds while plain `curl` fails | Certificate verification was skipped | Fix cert/hostname/CA; do not keep `-k` in automation |
| HSTS causes hard-to-rollback outage | Overly broad `max-age`/`includeSubDomains`/preload | Inventory hosts/subdomains, design rollout |
| No access log for TLS-failing client | Handshake fails before HTTP request | Check error log and connection metrics |
| TLS passthrough ignores `location /api/` | Stream does not decrypt HTTP | Choose termination/re-encryption if HTTP routing is needed |
| Client mTLS fails handshake | Client lacks cert or CA/client policy mismatch | Check `ssl_verify_client`, cert chain, and error log |

### Hop-by-Hop Diagnostic Method

1. **DNS, IP, and port:** where is the real client actually connecting?
2. **TCP/QUIC:** right transport protocol? Does Nginx have the matching listener?
3. **TLS:** do cert, SNI, chain, hostname, version, and ALPN pass?
4. **HTTP:** method, Host, URI, `location`, redirects, and headers?
5. **Proxy:** does `proxy_pass` target HTTP or HTTPS, with the right port and URL path?
6. **Backend TLS (if any):** does Nginx verify the upstream cert properly?
7. **Response:** did the error status originate from Nginx or the backend? Are cache/access controls right?

Do not increase `proxy_read_timeout` to fix a certificate mismatch. Do not turn off `proxy_ssl_verify` to fix a backend that is not listening on the port. Fix the exact layer causing the error.

## 19. Operating a TLS Endpoint: Performance and Lifecycle Management

### Handshake Cost and Session Reuse

TLS handshakes consume CPU and add a round-trip before the client sends HTTP. Session resumption, keepalive, and HTTP/2 can reduce connection overhead under suitable conditions. However, a TLS session cache **does not** guarantee lower latency if the bottleneck is the backend database, file I/O, or slow network links.

Metrics to monitor:

- Handshake success/failure rates, negotiated TLS versions, and ciphers.
- New/keepalive connection counts, requests/connection, and resumption where observable.
- Worker CPU/RAM, P95/P99 latency, and error rates.
- Reload counts, key/cert errors, and certificate expiration times.
- Backend response time, upstream connection counts, and TLS errors when re-encrypting.

### Certificate Rotation

Public certificates typically need automated issuance/renewal via an appropriate ACME/CA workflow. Each certificate replacement should:

1. Place the **correct cert/key and intermediate chain** where Nginx can read them.
2. Verify SANs, expiration dates, subject/issuer, and cert/key match.
3. Validate Nginx config with `nginx -t`.
4. Safely reload Nginx and watch for errors.
5. Call HTTPS with a **cert-verifying** client and confirm the new cert is served for each hostname.
6. Monitor expiry continuously rather than waiting for user reports.

Nginx may keep old connections alive inside draining workers after a graceful reload; understand the cert-swap lifecycle and consistency across multiple front-end instances.

### HSTS and Client Compatibility

Do not start production with `preload` or `includeSubDomains` before having a complete domain/subdomain inventory. When tightening TLS policy, test real legacy clients before disabling protocols/ciphers; phase out weak protocols per security policy and an approved communication/migration plan.

### Limits of a TLS Endpoint

TLS only encrypts **the connections it protects**. It does not encrypt temporary files, caches, memory dumps, backups, audit logs, or internal plaintext HTTP requests. At the termination point, Nginx can see HTTP data, so access permissions, access logs, storage, and secret handling must match the application's sensitivity level.

## 20. Self-Check Exercises

**Exercise 1.** A client connects to Nginx with `https://`, and Nginx has `proxy_pass http://127.0.0.1:3000;`. Does the backend receive HTTPS?

*Suggested answer:* No. Nginx terminated TLS and opened a new unencrypted HTTP upstream request. The backend only sees an HTTP connection from Nginx.

**Exercise 2.** If the client uses HTTP/2 over TLS and the backend uses HTTP/1.1, does that violate HTTPS?

*Suggested answer:* No. Client → Nginx and Nginx → backend are two separate HTTP hops; Nginx can translate between versions supported by its modules.

**Exercise 3.** Why is `ssl_certificate_key` needed, and may the private key be sent to clients?

*Suggested answer:* The key is used by the TLS server to prove identity/complete the handshake under the algorithm suite. Clients receive the public certificate, never the private key.

**Exercise 4.** Two HTTPS virtual hosts share IP:443 with different certificates. What does the client use to help Nginx select the right certificate before HTTP Host?

*Suggested answer:* TLS **SNI** in ClientHello, if the client supports it and sends the hostname.

**Exercise 5.** Nginx has `listen 443 ssl;` without `http2 on;` on version 1.25.1+. Is it guaranteed that clients will use HTTP/2?

*Suggested answer:* No. HTTPS does not automatically enable HTTP/2; it requires the module, ALPN, and proper configuration.

**Exercise 6.** Seeing the HTTPS padlock in the browser—does that prove the Nginx → backend hop is secure?

*Suggested answer:* Not enough to conclude. Check whether `proxy_pass` uses `http://` or `https://`, upstream TLS verification, and the network threat model.

**Exercise 7.** Is `proxy_pass https://backend.internal.example;` enough to verify the upstream cert?

*Suggested answer:* No. By proxy module default, `proxy_ssl_verify` is `off`; you must enable verification, CA trust, and matching SNI/name.

**Exercise 8.** Nginx uses `stream { ssl_preread on; }` to route by SNI. Can it use `location /api/` to route by URI?

*Suggested answer:* No. It does not terminate TLS to read the HTTP path; it only inspects ClientHello metadata supported by the module.

**Exercise 9.** A client connects over HTTPS to an LB, and the LB connects over HTTP to Nginx. If Nginx sets `X-Forwarded-Proto $scheme`, what does the backend receive?

*Suggested answer:* Usually `http`, because that is the scheme of the hop arriving at Nginx. Passing the original HTTPS scheme requires metadata from a trusted LB.

**Exercise 10.** Why shouldn't public Nginx trust `$http_x_forwarded_proto` from every request?

*Suggested answer:* Clients can forge XFP themselves, leading to redirects/cookies/authorization based on a spoofed scheme. A controlled ingress/trust boundary is required.

**Exercise 11.** Why does `return 308 https://...` not encrypt the first HTTP request?

*Suggested answer:* A redirect is just an HTTP response telling the client to issue a subsequent request. TLS starts only when the client actually connects to the HTTPS endpoint.

**Exercise 12.** When Nginx acts as an mTLS server, does `ssl_verify_client on;` guarantee the client is allowed to read every API?

*Suggested answer:* No. The certificate authenticates the client, while business-level authorization must still be enforced.

**Exercise 13.** `curl -k` succeeds against Nginx, but `curl --cacert` fails. How should this be handled?

*Suggested answer:* Check SAN/hostname, trust anchor, chain, expiry, and CA. Do not use `-k` as an operational fix.

**Exercise 14.** The browser reports a TLS error, yet Nginx has no access log line. Why?

*Suggested answer:* The TLS handshake can fail **before an HTTP request exists**. Inspect the error log and test the handshake with `openssl s_client`.

## 21. Deployment Checklist and Summary

Before putting an Nginx TLS endpoint into real service:

- [ ] Clearly identify the **TLS termination point** across the client/CDN/LB/Nginx/backend diagram.
- [ ] Choose termination → HTTP, termination → HTTPS, or passthrough based on trust boundaries.
- [ ] Ensure public hostnames, `server_name`, SNI, and certificate SANs align.
- [ ] Protect private keys; provide a complete leaf + intermediate certificate chain.
- [ ] Enable only TLS protocols/cipher suites matching policy and actual build capabilities.
- [ ] Verify HTTP/2 ALPN and `http2 on;` syntax for the specific version/module when needed.
- [ ] Verify HTTP-to-HTTPS port redirects, URI/query preservation, and safe HSTS rollout.
- [ ] If TLS is offloaded at an LB before Nginx, only trust `X-Forwarded-Proto` from a controlled proxy.
- [ ] If using HTTPS to backends, enable and verify `proxy_ssl_verify`, CA, and SNI/name; do not assume `https://` self-verifies.
- [ ] If using mTLS, define the client CA, client identity mapping, and application-layer authorization.
- [ ] If using `stream` passthrough, do not expect Nginx to read or route HTTP URIs.
- [ ] For WebSocket/gRPC, verify upstream protocols/modules separately.
- [ ] Never log secrets/certificate private keys; manage retention of logs and cached/temp data.
- [ ] Run `nginx -t` before reloading; inspect certs with verifying clients and test missing-SNI behavior.
- [ ] Monitor cert expiry, handshake failures, error rates, session resumption, CPU, and backend latency.
- [ ] Test backend failures, expired certs, CDN/LB scheme mismatches, and rollback plans.

**Summary:** When Nginx is the TLS termination point, it owns the **client-side TLS handshake**, certificates/private keys, cryptographic policy, SNI/ALPN selection, and HTTP decryption to apply virtual hosts, `location`, reverse proxying, and application protection. The Nginx → backend hop is established separately and **does not automatically become HTTPS**; if further encryption is required, you must configure upstream TLS and verify certificates. Conversely, if the backend must retain end-to-end TLS, a passthrough architecture prevents Nginx from inspecting HTTP to route by URI. Understanding **the exact boundary TLS actually protects** is the foundation before any advanced HTTPS tuning.

### Official References

- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): certificate/key, chain, SNI, and TLS termination.
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_certificate`, `ssl_protocols`, session cache, mTLS, and TLS variables.
- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): HTTP/2, ALPN, and `http2 on`.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): upstream HTTPS, `proxy_ssl_verify`, `proxy_ssl_name`, and SNI.
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header` and HSTS headers.
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html): inspecting ClientHello SNI/ALPN without terminating TLS.
- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): proxying gRPC via `grpc_pass`/`grpcs`.
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): HTTP Upgrade and tunneling.
