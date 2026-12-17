# SNI and Serving Multiple Domains on the Same Address in Nginx

In the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, a common requirement is using **a single public IP address and port 443 to serve multiple HTTPS websites**, such as `app.example.test`, `api.example.test`, and `admin.example.test`. Each website may use its own certificate, proxy configuration, backend, logging, and access policy.

Nginx solves this by coordinating **Server Name Indication (SNI)** during the TLS handshake and **HTTP virtual hosts** during request processing. SNI lets the server know which domain the client intends to access **before selecting the certificate to send**; HTTP `Host` or `:authority` then participates in choosing the virtual host that handles the request once the secure connection is established.

This lesson connects SNI to practical Nginx operations: `listen 443 ssl`, `server_name`, `default_server`, `ssl_certificate`, `ssl_certificate_key`, `proxy_pass`, `upstream`, HTTPS, access control, and logging. It also clarifies how SNI relates to caching, WebSocket, gRPC, and backends behind a reverse proxy.

After studying this lesson, you will be able to:

- Explain why one IP can serve multiple HTTPS names with different certificates.
- Distinguish DNS, TCP destination, TLS SNI, certificate SAN, and HTTP `Host`/`:authority`.
- Write Nginx configs with multiple `server` blocks sharing a single HTTPS address/port.
- Predict behavior when a client omits SNI, sends an unknown SNI, or sends a Host differing from SNI.
- Configure a safe default virtual host and understand the limits of `ssl_reject_handshake`.
- Distinguish SNI on **client → Nginx TLS** from SNI on **Nginx → HTTPS upstream TLS**.
- Generate test certificates and verify both certificates and responses using `curl --resolve` and `openssl s_client`.
- Diagnose certificate errors, misrouted virtual hosts, invalid hostnames, TLS proxying, and IPv4/IPv6 configurations.

## 1. The Problem: Multiple Websites, One IP and Port 443

Suppose all three domains resolve to the same IP address:

```text
app.example.test    A    203.0.113.10
api.example.test    A    203.0.113.10
admin.example.test  A    203.0.113.10
```

The address `203.0.113.10` belongs to the documentation example range, not a production IP.

In this system, every client connects to **`203.0.113.10:443`**. Yet when a client asks for `https://app.example.test`, it must see a valid certificate for `app.example.test`; when it asks for `https://api.example.test`, it must see a valid certificate for `api.example.test`.

```mermaid
flowchart LR
    B1["Browser: app.example.test"] --> N["Nginx<br/>203.0.113.10:443"]
    B2["Browser: api.example.test"] --> N
    B3["Browser: admin.example.test"] --> N
    N --> A["app_backend"]
    N --> P["api_backend"]
    N --> D["admin_backend"]
```

If Nginx relied solely on **destination IP**, all three connections look identical at the TCP layer. HTTP has the `Host` header to distinguish websites, but the TLS certificate must be sent **before Nginx can read the encrypted HTTP request**.

SNI is the mechanism that identifies the intended domain right inside the TLS handshake.

### 1.1. Why Is HTTP Host Not Enough?

A simplified HTTPS sequence:

```text
1. DNS: client resolves app.example.test → 203.0.113.10
2. TCP: connects to 203.0.113.10:443
3. TLS: client sends ClientHello (usually with SNI=app.example.test)
4. TLS: Nginx selects and sends certificate for the matching name
5. TLS: client verifies certificate and completes secure connection
6. HTTP: client sends GET / with Host: app.example.test (or :authority)
7. HTTP: Nginx selects route/location and serves or proxies backend
```

If the server waited until step 6 to discover the domain name, it would already be too late to pick the certificate at step 4. SNI provides the hostname **early enough**.

### 1.2. SNI Does Not Create IPs or DNS Records

SNI does not fix DNS by itself. For a client to reach a website, the domain must still resolve to an address the client can connect to.

| Component | Example | Responsibility |
|---|---|---|
| DNS A/AAAA | `app.example.test → 203.0.113.10` | Selects the network address |
| TCP destination address | `203.0.113.10:443` | Identifies the Nginx listener |
| TLS SNI | `app.example.test` | Hints the TLS server name for certificate/config selection |
| X.509 certificate SAN | `DNS:app.example.test` | Proves hostname identity per client verification |
| HTTP Host / :authority | `app.example.test` | Selects HTTP virtual host and route |
| HTTP URI | `/api/items` | Selects location/path handling the request |

No single component can replace all the others.

## 2. What Is SNI Actually?

**Server Name Indication (SNI)** is a TLS extension inside `ClientHello`. The client can include the DNS name it intends to connect to, for example:

```text
ClientHello
  server_name extension:
    host_name: api.example.test
```

Nginx reads this name during the TLS handshake and selects the certificate configuration of the virtual server matching the declared name.

SNI solved a historical problem: before clients widely supported SNI, HTTPS websites requiring different certificates usually needed separate IPs or a single certificate covering multiple domains.

### 2.1. Is SNI Encrypted?

In traditional TLS, the SNI in `ClientHello` is typically observable on the wire, even though HTTP requests are encrypted once the handshake finishes. Therefore, **SNI is not a mechanism to keep the website name secret**.

Modern TLS mechanisms like **Encrypted ClientHello (ECH)** aim to conceal certain ClientHello fields when both client and infrastructure support it. Do not assume all Nginx builds, TLS libraries, CDNs, or browsers use ECH; support scope and TLS termination architecture must be verified separately.

### 2.2. SNI Is Not User Authentication

A client can choose whatever SNI value it sends. Sending `admin.example.test` in ClientHello **does not prove** the request comes from an administrator, nor does it prove the user is authorized for the admin system.

SNI is used to select the server-side TLS identity. User policies must rely on authentication, authorization, mTLS where appropriate, network controls, and backend enforcement—never solely on an SNI string.

### 2.3. SNI Normally Carries DNS Names, Not Literal IP Addresses

When a client accesses `https://203.0.113.10/`, many clients do not send an IP address in SNI. Even if Nginx selects a default certificate, the browser still expects a certificate valid **for that IP address** when the URL uses an IP.

A certificate with only `DNS:app.example.test` is not automatically valid for `https://203.0.113.10`. Authenticating a literal IP via certificate requires an appropriate **IP Address** SAN and a valid trust chain.

Consequently, do not use direct IP access as the sole test for evaluating hostname-based website SNI.

## 3. At What Stages Does Nginx Select a Virtual Server?

An HTTPS request goes through multiple stages, and virtual server selection can be influenced by multiple pieces of information:

1. **Listener by IP and port:** a connection to `203.0.113.10:443` falls into the group of `server` blocks matching that address/port.
2. **Default server:** before knowing the domain name or when no name matches, Nginx has a default server for that listen group.
3. **SNI in the TLS handshake:** if the client sends a name matching `server_name`, Nginx can select that server's certificate/TLS context.
4. **HTTP request line / Host / :authority:** after the handshake, the HTTP request provides a hostname used to choose the HTTP virtual server.
5. **URI and `location`:** Nginx picks a location within the final HTTP server and runs `return`, static files, `proxy_pass`, `grpc_pass`, or the corresponding handler.

```mermaid
flowchart TD
    TCP["TCP arrives at IP:443"] --> LISTEN["Group servers by listen address:port"]
    LISTEN --> DEF["Listener's default server"]
    DEF --> SNI{"ClientHello has matching SNI?"}
    SNI -->|Yes| CERT["Select matching TLS server / certificate"]
    SNI -->|No| DEFCERT["Use TLS default or reject handshake"]
    CERT --> HS["TLS handshake"]
    DEFCERT --> HS
    HS --> HOST["Read HTTP Host or :authority"]
    HOST --> HTTP["Select matching HTTP virtual server"]
    HTTP --> LOC["Select location"]
    LOC --> PROXY["Return content / reverse proxy"]
```

This diagram shows the primary decisions; it does not mean Nginx finishes one step and never inspects the server name again. Some directives are evaluated very early when only the default server is known; some apply after SNI; others can be affected by the name in the HTTP request.

**Crucial consequence:** a certificate already sent during the handshake **cannot be swapped retroactively by reading the Host header afterward**.

### 3.1. `listen` Groups Servers by Address/Port

Example:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;
    # default certificate ...
}

server {
    listen 443 ssl;
    server_name app.example.test;
    # app certificate ...
}

server {
    listen 443 ssl;
    server_name api.example.test;
    # api certificate ...
}
```

All three servers share port 443, while each can configure its own certificate and routes.

If the system also uses IPv6, inspect the `[::]:443` listener, bindings, and corresponding default server as well. Do not assume an IPv4 configuration automatically means the IPv6 listener has the same set of virtual hosts.

### 3.2. `server_name` Matches Names

Example:

```nginx
server_name app.example.test www.app.example.test;
```

One server block can serve multiple names. Nginx does not require one server block per domain, nor does each server block need its own IP.

Still, **the certificate used must cover every valid hostname clients access**. Adding `www.app.example.test` to `server_name` does not automatically add it to the certificate.

### 3.3. `default_server` Belongs to the Listener, Not a Special Name

In this config:

```nginx
listen 443 ssl default_server;
server_name _;
```

`default_server` marks the default server for that listen address/port combination. The string `_` is simply a `server_name` value with no built-in wildcard meaning. **It is not a catch-all symbol for every domain**.

If `default_server` is omitted, the first server in the listen group becomes the default. To avoid depending on include order and block order, declare the default intentionally.

## 4. Two HTTPS Virtual Hosts on One IP

Suppose there are two public names:

- `app.example.test` → reverse proxy to web app at `127.0.0.1:9001`.
- `api.example.test` → reverse proxy to API at `127.0.0.1:9002`.

Sample configuration, assuming certificates and private keys already exist:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9001;
    }

    upstream api_backend {
        server 127.0.0.1:9002;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }
    }

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://api_backend;
        }
    }
}
```

Key points:

- Both blocks specify `listen 443 ssl;` so they can share the same IP/port.
- SNI `app.example.test` selects the app certificate.
- SNI `api.example.test` selects the API certificate.
- HTTP Host and routing ensure requests reach the proper virtual server.
- `proxy_pass` to two different upstreams **is not** what picks the client-facing certificate; it runs after the TLS handshake.

**This is an `http`-level fragment, not a standalone Nginx file:** it requires proper `main`/`events` structure and valid cert/backend resources. If placing into a `conf.d/*.conf` file included inside `http`, keep the content at the appropriate context without nesting another `http` block.

### 4.1. Can One Certificate Serve Multiple Names?

Yes. If a certificate's SAN list includes both `app.example.test` and `api.example.test`, both virtual servers can reference the same certificate if management policy permits.

However, separating certificates helps when:

- Two teams own them or have different renewal cycles.
- You want to limit private key sharing scope.
- One domain needs its own validation/identity policy.
- You may migrate one domain to different infrastructure later.

Conversely, a multi-domain SAN certificate can be convenient when domains share lifecycle and trust boundaries.

## 5. Certificate SAN, Common Name, and Wildcard

HTTPS clients verify the hostname against identities inside the certificate, specifically the **Subject Alternative Name (SAN)** list. A certificate signed by a trusted CA that does not cover the hostname will still be rejected by browsers.

### 5.1. SAN for Two Websites

For example, a certificate containing:

```text
Subject Alternative Name:
    DNS:app.example.test
    DNS:api.example.test
```

can be used for both hostnames, provided other conditions like CA chain, validity dates, and signing algorithms are accepted by the client.

### 5.2. Wildcard Certificate

A certificate containing:

```text
DNS:*.example.test
```

typically covers **one child label**, such as:

- `app.example.test`
- `api.example.test`
- `admin.example.test`

Yet it does not automatically cover:

- `example.test` (apex).
- `v1.api.example.test` (two labels deep).
- `other.example.org` (a different domain).

If both apex and wildcard are needed, the certificate usually must contain **two matching SANs**, such as `DNS:example.test` and `DNS:*.example.test`.

### 5.3. Nginx `server_name` Wildcards Are Not Wildcard Certificates

Nginx allows different `server_name` forms, including:

```nginx
server_name app.example.test;
server_name *.example.test;
server_name mail.*;
server_name ~^user[0-9]+\.example\.test$;
```

These are **virtual host matching rules**, whereas wildcard certificates and SANs follow separate validation rules enforced by TLS clients.

For example, an Nginx config can match multiple names via regex, yet if the certificate is valid only for `app.example.test`, browsers accessing `user42.example.test` will still reject TLS.

### 5.4. `server_name` Precedence Order

When a hostname matches multiple `server_name` rules on the same listen group, Nginx follows a typical precedence order:

1. Exact name.
2. Longest wildcard starting with `*`, e.g., `*.example.test`.
3. Longest wildcard ending with `*`, e.g., `mail.*`.
4. First matching regex in configuration order.

Example:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;
    # certificate valid for api.example.test
}

server {
    listen 443 ssl;
    server_name *.example.test;
    # matching wildcard certificate
}
```

`api.example.test` matches exact, so the exact configuration takes precedence. `blog.example.test` can fall into the wildcard block if the certificate actually covers that name.

**Do not use `server_name` regexes to "fix" certificate errors:** regexes select blocks; they do not expand certificate SANs.

## 6. Clients Without SNI and Default Certificates

Not every TLS connection carries SNI. Some older clients, raw tools, or direct IP connections may omit the hostname.

When Nginx receives no name in ClientHello, it starts with the **default TLS server** for that address/port and can send the default server's certificate.

Suppose:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate /etc/nginx/tls/default/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default/privkey.pem;

    location / {
        return 421;
    }
}
```

If a client visits `https://unknown.example.test` with no matching configuration:

1. SNI will not match any named server.
2. Nginx uses the default TLS server and default certificate.
3. The client may reject the certificate because SAN does not cover the hostname.
4. Only if the client finishes TLS and sends an HTTP request does Nginx get a chance to return HTTP 421.

**Key point:** `return 421;` does not replace a valid certificate. If TLS validation fails, the client may abort before receiving any HTTP response.

### 6.1. How Should the Default Certificate Be Chosen?

There are several approaches:

- Use a valid certificate for a fallback hostname if that is intentional.
- Use a dedicated certificate for the default server and serve no sensitive content.
- Use **TLS handshake rejection** for unrecognized names if the Nginx version supports it.

Never let the default virtual host accidentally proxy to a dashboard, internal API, or broadly privileged service simply because the domain didn't match.

### 6.2. `ssl_reject_handshake`

Nginx versions supporting `ssl_reject_handshake` can reject the TLS handshake at the default server:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_reject_handshake on;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
```

This configuration illustrates clear intent: valid names are handled in dedicated virtual hosts; default connections do not proceed with normal TLS acceptance.

`ssl_reject_handshake` has been available since Nginx **1.19.4**. Verify your binary, version, and existing listeners before using it in production. Do not blindly paste it if doing so breaks legitimate non-SNI clients your system still must support.

A default server rejecting handshakes can cause health checks connecting only by IP without SNI to fail. TLS probes must be configured to send the proper server name.

### 6.3. No SNI Does Not Guarantee Nginx Returns the Default HTTP Server's Response

Even when the initial handshake uses the default certificate, the subsequent HTTP request can still carry a Host matching another virtual server. Depending on configuration and processing stages, the HTTP request can still be routed to the virtual server matching Host.

What cannot be changed after the handshake is **the certificate already sent**. Thus, a non-SNI client could receive the default certificate yet receive HTTP content from a specific host if it ignores TLS verification errors.

When debugging, observe **the TLS certificate** and **the HTTP response** separately; do not deduce one entirely from the other.

## 7. SNI Differs from HTTP Host and `:authority`

SNI and HTTP Host usually contain the same hostname in an ordinary browser request, yet they **are not the same data field**:

| Property | SNI | Host / :authority |
|---|---|---|
| Where does it live? | TLS ClientHello | HTTP request protected by TLS |
| When does it appear? | Before certificate is sent | After TLS handshake |
| Primary role | Select TLS identity/certificate | Select HTTP virtual host/route |
| Client-controllable? | Yes | Yes |
| Can it include a port? | SNI DNS hostname omits port | HTTP authority can include port |
| Can they differ? | Yes | Yes |
| Usable for user auth? | No | No |

For example, a request can have:

```text
TLS SNI: app.example.test
HTTP Host: api.example.test
GET /v1/items HTTP/1.1
```

This can arise in deliberate testing, unusual proxy setups, or HTTP/2 connection coalescing across origins when protocol/certificate conditions allow.

### 7.1. Nginx Can Select the Certificate by SNI and the HTTP Virtual Host by Host

Suppose a client connects with SNI `app.example.test` and then sends Host `api.example.test` after the TLS handshake. Nginx may use the app TLS certificate, then choose the API HTTP virtual host for the request based on Host.

That discrepancy is not identity authentication. If a system checks only SNI without checking Host, routing, and final access control, flaws can arise—especially in multi-tenant environments.

### 7.2. Variables That Aid Diagnosis

Nginx provides helpful variables:

| Variable | Role |
|---|---|
| `$ssl_server_name` | Server name from client SNI, if present |
| `$host` | HTTP hostname resolved by Nginx from request/header or fallback rules |
| `$http_host` | Raw HTTP Host header content, may include port |
| `$server_name` | Primary server name of the processing HTTP virtual server |
| `$ssl_protocol` | Negotiated TLS protocol |
| `$ssl_cipher` | Negotiated cipher |
| `$scheme` | Scheme seen by Nginx on the current connection/request |

A diagnostic log format:

```nginx
log_format tls_vhost
    'client=$remote_addr '
    'sni="$ssl_server_name" '
    'http_host="$http_host" host="$host" '
    'server="$server_name" '
    'tls="$ssl_protocol" cipher="$ssl_cipher" '
    '"$request" status=$status';
```

`log_format` is declared inside `http`; this snippet is not a standalone file.

### 7.3. Should You Always Enforce SNI == HTTP Host?

In some systems, operators want to flag requests with mismatched SNI/Host. However, **a simple string comparison is insufficient for every case**:

- Host may include a port or differ in uppercase/lowercase.
- `$host` falls back when a request lacks Host.
- A multi-origin SAN certificate allows HTTP/2 connection reuse under protocol rules, so a stream's `:authority` need not match the initial connection's SNI.
- Nginx may sit behind another TLS-terminating proxy; SNI on the current hop is no longer the original client's SNI.
- Special routes like health checks or internal proxies may follow contracts different from browsers.

Do not unconditionally paste `if ($ssl_server_name != $host) { return 403; }` into every server and consider it complete protection. Design an **allowed host/origin policy** and verify against HTTP/1.1, HTTP/2, and real clients. When a request targets an authority that the connection cannot validly serve, **HTTP 421 Misdirected Request** is appropriate in relevant scenarios.

**For multi-tenant data, the backend must still verify tenant and permissions on the actual request.** Routing by SNI or Host does not replace authorization.

## 8. Selecting Certificates During the TLS Handshake

A TLS certificate is sent during the handshake, so certificate selection occurs **before Nginx sees HTTP content**.

### 8.1. Using Different Certificates per Server Block

```nginx
server {
    listen 443 ssl;
    server_name alpha.example.test;

    ssl_certificate /etc/nginx/tls/alpha/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/alpha/privkey.pem;
}

server {
    listen 443 ssl;
    server_name beta.example.test;

    ssl_certificate /etc/nginx/tls/beta/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/beta/privkey.pem;
}
```

Nginx uses SNI to find the matching server on the listener and selects the configured certificate for that server.

**Do not** try putting `if` inside `location` to choose a certificate. By the time `location` runs, the TLS handshake has already happened.

### 8.2. Certificate Chain and Private Key

The two directives serve distinct roles:

- `ssl_certificate`: points to the certificate (usually proper fullchain) Nginx sends to clients.
- `ssl_certificate_key`: points to the matching private key, which must be strictly protected.

A valid certificate with a mismatched private key can stop Nginx from loading the config. A certificate missing its intermediate chain can prevent some clients from verifying even when the domain matches.

When editing multiple virtual hosts, verify **every cert/key pair** exists, is readable, and has the right SANs.

### 8.3. Limits on Per-Server TLS Settings

Some TLS options are evaluated very early in the handshake before Nginx has enough info to pick an SNI server. Per Nginx documentation, `ssl_protocols` should be configured on the listener's **default server** because OpenSSL may inspect the protocol list before SNI-based config selection takes effect.

Guiding example:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate /etc/nginx/tls/default/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
}
```

TLSv1.3 availability depends on the Nginx build and TLS library. Do not assume completely different protocol policies per hostname on a shared listener will all apply cleanly across all TLS clients.

### 8.4. Certificates Are Not Backend Routes

A server can use one SAN certificate covering `app.example.test` and `api.example.test` while proxying each name to a different backend. Conversely, separate certificates can proxy to the same upstream.

Design two separate layers:

1. **TLS identity:** clients receive a certificate matching the URL hostname.
2. **HTTP routing:** requests are forwarded to the right app/backend with matching security policies.

## 9. Self-Contained Lab: Two HTTPS Names on One Port

This lab demonstrates certificate selection **and** virtual host selection when two names point to **the same loopback IP**:

- `alpha.test` → `127.0.0.1:18443`, alpha certificate.
- `beta.test` → `127.0.0.1:18443`, beta certificate.
- One Nginx instance with three server blocks: default, alpha, and beta.
- Each block returns a distinct marker to distinguish HTTP routing.

`.test` domains are reserved for testing. Both self-signed certificates are strictly for lab use, **not** for production websites.

### 9.1. Prepare Dedicated Directories

On Linux with Nginx and OpenSSL installed:

```bash
mkdir -p /tmp/nginx-sni-lab/certs
mkdir -p /tmp/nginx-sni-lab/logs
```

Ensure these paths do not collide with production configs/certificates. Private key read permissions must suffice for the Nginx process without exposing them to other users.

### 9.2. Generate Self-Signed Certificates with SAN

Certificate for alpha:

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout /tmp/nginx-sni-lab/certs/alpha.key \
  -out /tmp/nginx-sni-lab/certs/alpha.crt \
  -days 2 \
  -subj "/CN=alpha.test" \
  -addext "subjectAltName=DNS:alpha.test"
```

Certificate for beta:

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout /tmp/nginx-sni-lab/certs/beta.key \
  -out /tmp/nginx-sni-lab/certs/beta.crt \
  -days 2 \
  -subj "/CN=beta.test" \
  -addext "subjectAltName=DNS:beta.test"
```

`-addext` is supported in modern OpenSSL versions; if an older version lacks support, generate the certificate using an equivalent extension config file. Do not omit SAN and expect modern browsers to accept a Common-Name-only certificate.

Both commands create unencrypted private keys without passphrases for convenience in an **isolated lab**. In production, use proper secret storage/control, CA-trusted certificates, and renewal workflows.

Inspect SANs:

```bash
openssl x509 -in /tmp/nginx-sni-lab/certs/alpha.crt -noout -text
openssl x509 -in /tmp/nginx-sni-lab/certs/beta.crt -noout -text
```

Locate `X509v3 Subject Alternative Name` and confirm each certificate shows the expected name.

### 9.3. Complete Lab Nginx Configuration

Save `/tmp/nginx-sni-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-sni-lab/nginx.pid;
error_log /tmp/nginx-sni-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format tls_lab
        'sni="$ssl_server_name" '
        'host="$host" http_host="$http_host" '
        'selected="$server_name" '
        'tls="$ssl_protocol" '
        '"$request" status=$status';

    access_log /tmp/nginx-sni-lab/logs/access.log tls_lab;

    # Default server for loopback:18443.
    # Uses alpha certificate as fallback for lab only.
    server {
        listen 127.0.0.1:18443 ssl default_server;
        server_name _;

        ssl_certificate /tmp/nginx-sni-lab/certs/alpha.crt;
        ssl_certificate_key /tmp/nginx-sni-lab/certs/alpha.key;

        default_type text/plain;

        location / {
            return 421 "default virtual host\n";
        }
    }

    # First HTTPS name.
    server {
        listen 127.0.0.1:18443 ssl;
        server_name alpha.test;

        ssl_certificate /tmp/nginx-sni-lab/certs/alpha.crt;
        ssl_certificate_key /tmp/nginx-sni-lab/certs/alpha.key;

        default_type text/plain;

        location / {
            return 200
                "virtual_host=alpha\n"
                "sni=$ssl_server_name\n"
                "host=$host\n"
                "selected=$server_name\n";
        }
    }

    # Second HTTPS name, same IP/port.
    server {
        listen 127.0.0.1:18443 ssl;
        server_name beta.test;

        ssl_certificate /tmp/nginx-sni-lab/certs/beta.crt;
        ssl_certificate_key /tmp/nginx-sni-lab/certs/beta.key;

        default_type text/plain;

        location / {
            return 200
                "virtual_host=beta\n"
                "sni=$ssl_server_name\n"
                "host=$host\n"
                "selected=$server_name\n";
        }
    }
}
```

**Points to verify:**

- All three server blocks share `listen 127.0.0.1:18443 ssl`.
- Only one block is marked `default_server` for that listener.
- Alpha and beta each have their own cert/key pair.
- Responses print `$ssl_server_name` (TLS) and `$host` (HTTP).
- No external backend is used: the lab focuses on SNI/virtual hosts, so all responses are returned directly.

This is a full configuration for a standalone lab instance, not a snippet to paste into a `conf.d` file already inside `http`.

### 9.4. Check and Start the Right Instance

Verify syntax/certificate paths:

```bash
nginx -t \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

`nginx -t` checks syntax and certain resources; it **does not start the instance**. Once the port is confirmed free, the process can read the private keys, and you are in a lab environment:

```bash
nginx \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Do not launch another process if the lab instance is already running. When editing configuration, test/reload using the right `-c`/`-p` and isolated PID instead of touching production Nginx.

### 9.5. Use `curl --resolve` Instead of Editing DNS

`curl --resolve` forces the client to use a specified IP for the URL hostname while preserving the URL hostname for SNI and certificate validation.

Test alpha intentionally trusting its self-signed certificate:

```bash
curl --noproxy '*' -i \
  --resolve alpha.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/alpha.crt \
  https://alpha.test:18443/
```

Test beta:

```bash
curl --noproxy '*' -i \
  --resolve beta.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/beta.crt \
  https://beta.test:18443/
```

`--cacert` uses the self-signed certificate as a lab trust anchor; self-signed leaf acceptance may vary across curl TLS backends/versions. If your tool rejects a non-CA leaf, use an appropriate lab trust store/CA or observe strictly with `-k` inside the isolated environment.

**Expected:**

| URL in curl | Target IP | Typical SNI | Expected Certificate | HTTP Marker |
|---|---|---|---|---|
| `https://alpha.test:18443/` | `127.0.0.1` | `alpha.test` | Alpha | `virtual_host=alpha` |
| `https://beta.test:18443/` | `127.0.0.1` | `beta.test` | Beta | `virtual_host=beta` |

This demonstrates SNI: both URLs use **the same listener** yet return two distinct certificates.

### 9.6. Inspect SNI and Certificates Using `openssl s_client`

Inspect alpha handshake only:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername alpha.test \
  -showcerts < /dev/null
```

Test beta:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername beta.test \
  -showcerts < /dev/null
```

`-servername` sets SNI in ClientHello. `-showcerts` prints the certificate chain sent by the server. This command does not send an HTTP GET automatically; it primarily inspects TLS.

To verify hostname and trust for the test certificate, pass matching flags such as `-verify_hostname` and `-CAfile`:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername beta.test \
  -verify_hostname beta.test \
  -CAfile /tmp/nginx-sni-lab/certs/beta.crt \
  < /dev/null
```

When using verification flags, check the **verification result**, not merely that a TCP/TLS connection opened. A network-level handshake alone does not prove the client accepts the hostname or chain.

### 9.7. Test Without Sending SNI

On OpenSSL versions supporting `-noservername`:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -noservername \
  -showcerts < /dev/null
```

In this lab, the default certificate is configured as **alpha**, so a connection without SNI typically receives the alpha certificate. If your OpenSSL lacks `-noservername`, try omitting `-servername` when `-connect` uses a literal IP; check the output to confirm the client sent no SNI.

Because no HTTP request is sent above, you cannot conclude the client would receive the `default virtual host` body. To test HTTP fallback, issue a request with an unmatched Host after TLS finishes.

### 9.8. Test an Unknown Name

```bash
curl --noproxy '*' -k -i \
  --resolve gamma.test:18443:127.0.0.1 \
  https://gamma.test:18443/
```

`gamma.test` is not declared in the lab. SNI matches neither alpha nor beta, so the default TLS server sends the alpha certificate; skipping certificate validation with `-k` and sending Host gamma routes the HTTP request to the default server and returns 421.

**Never use `-k` in production.** It disables certificate verification and fits only deliberate diagnostic actions in controlled environments.

### 9.9. Test SNI Differing from HTTP Host

```bash
curl --noproxy '*' --http1.1 -k -i \
  --resolve alpha.test:18443:127.0.0.1 \
  -H 'Host: beta.test' \
  https://alpha.test:18443/
```

Here:

- URL hostname and SNI are `alpha.test`.
- HTTP Host is deliberately set to `beta.test`.
- The handshake certificate is selected via alpha.
- The HTTP virtual host handling the request can be selected via beta.

Check the output and logs showing `sni="alpha.test"`, `host="beta.test"`, `selected="beta.test"` under the lab config, rather than assuming SNI and Host always agree.

This is a **diagnostic probe**, not a request pattern applications should ask users to send.

### 9.10. Read Logs

```bash
tail -n 30 /tmp/nginx-sni-lab/logs/access.log
tail -n 30 /tmp/nginx-sni-lab/logs/error.log
```

Look for fields:

- `sni`: name sent in the TLS handshake, if any.
- `host` and `http_host`: HTTP hostname.
- `selected`: server name of the processing virtual server.
- `tls`: negotiated protocol.
- `status`: final HTTP status.

Avoid logging session tokens, Authorization headers, or personal data when the goal is only inspecting SNI. In production, manage log retention and access permissions.

### 9.11. Tear Down the Lab

After testing completes:

```bash
nginx -s quit \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Delete `/tmp/nginx-sni-lab` only after confirming the instance has stopped. Never aim `nginx -s quit` at a production PID/config by mistake.

## 10. When Front Nginx Reverse-Proxies to an HTTPS Backend

There are two **TLS hops** in this architecture:

```mermaid
flowchart LR
    C["Client<br/>SNI app.example.test"] -->|"TLS #1"| N["Nginx front"]
    N -->|"TLS #2<br/>SNI api.internal.test"| U["HTTPS upstream"]
```

If Nginx terminates TLS from the browser and creates a new TLS connection to the backend, **client-side SNI and upstream-side SNI are two independent values that can differ**.

- **TLS #1:** client → Nginx; client sends SNI, Nginx picks public certificate.
- **TLS #2:** Nginx → backend; Nginx acts as TLS client and must decide what SNI to send and how to verify the backend certificate.

### 10.1. `proxy_ssl_server_name`

With HTTP proxying to an HTTPS upstream:

```nginx
location /api/ {
    proxy_pass https://api.internal.test:9443;
    proxy_ssl_server_name on;
}
```

`proxy_ssl_server_name on;` enables sending a server name via TLS SNI when Nginx connects upstream. The default for this directive is `off` in standard Nginx versions; do not assume Nginx always sends SNI to the backend simply because the URL starts with `https://`.

When a backend serves multiple HTTPS virtual hosts on one IP, omitting SNI on the second hop can cause the backend to return its default certificate or default virtual host even when **frontend SNI was completely right**.

### 10.2. `proxy_ssl_name`

Example with a logical upstream group `backend_tls`:

```nginx
http {
    upstream backend_tls {
        server 10.20.0.21:9443;
        server 10.20.0.22:9443;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass https://backend_tls;

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.test;

            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

            proxy_set_header Host api.internal.test;
        }
    }
}
```

In this example:

1. Frontend selects the certificate for `app.example.test` when the client sends that SNI.
2. Nginx picks an IP from `backend_tls`.
3. Nginx opens a TLS connection to the backend and sends **SNI `api.internal.test`**.
4. With `proxy_ssl_verify on;` and a valid trust store, Nginx verifies the upstream certificate against `proxy_ssl_name`.
5. The HTTP Host sent upstream is explicitly set to `api.internal.test`.

**Do not set `proxy_ssl_name` to a backend IP merely because the TCP target is an IP.** The name used for SNI/verification should match the valid DNS identity on the upstream certificate.

### 10.3. `proxy_ssl_verify on` Matters

Enabling SNI **does not mean** backend identity has been verified. In HTTP proxy, `proxy_ssl_verify` normally defaults to `off`; to protect the Nginx → backend connection against wrong destinations or impersonation, configure:

```nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
proxy_ssl_server_name on;
proxy_ssl_name api.internal.test;
```

This requires the right CA, certificate chain, and matching SAN for the upstream. Consider `proxy_ssl_verify_depth` if the CA chain has multiple tiers. If the backend certificate is invalid, requests will fail with an upstream TLS error rather than silently skipping verification.

### 10.4. Must Backend HTTP Host and Backend SNI Always Match?

Not necessarily, though keeping them consistent is usually good design. A backend may expect Host `api.internal.test` to route to the right virtual host while the public URL remains `app.example.test`. Sending both internal SNI and internal Host as above is a clear choice.

Never assume that:

```nginx
proxy_set_header Host $host;
```

automatically turns on `proxy_ssl_server_name` or fixes `proxy_ssl_name`. HTTP headers and TLS extensions belong to **two different phases**.

## 11. SNI in Systems with CDNs, Ingress, and TLS Termination

Another architecture:

```text
Browser --TLS--> CDN/LB --HTTP--> Nginx --HTTP--> Backend
```

Here the CDN/LB terminates browser TLS. The Nginx behind it receives HTTP with no TLS handshake from the browser, so `$ssl_server_name` at Nginx **does not reflect the original client's SNI** the way a direct HTTPS listener sees it.

To route by public name, use an HTTP Host properly controlled by the upstream proxy. To pass metadata about the original connection, establish a trusted header contract with the edge proxy; do not accept arbitrary client-supplied headers as proof of SNI.

A different topology:

```text
Browser --TLS passthrough--> TCP load balancer --> Nginx HTTPS
```

Here the TCP load balancer does not terminate TLS, so Nginx still sees the original ClientHello/SNI and selects the certificate for the public hostname.

### 11.1. TLS Passthrough vs. TLS Termination

| Topology | Who Chooses Browser Certificate? | Does Nginx See Original SNI Directly? |
|---|---|---|
| Browser → Nginx HTTPS | Nginx | Yes, if client sends it |
| Browser → CDN TLS termination → Nginx HTTP | CDN | No, Nginx receives HTTP |
| Browser → LB TLS termination → new Nginx HTTPS | LB for TLS #1; Nginx for TLS #2 | Only sees SNI sent by LB in TLS #2 |
| Browser → TCP LB passthrough → Nginx HTTPS | Nginx | Yes, if LB forwards the raw TLS handshake |

This is why missing SNI cannot be diagnosed solely by checking the hostname in the browser. You must know **where TLS actually terminates**.

### 11.2. `stream ssl_preread` When Avoiding TLS Termination

In some architectures, Nginx at the `stream` layer can inspect the SNI name from ClientHello using `ngx_stream_ssl_preread_module` to route TCP to different TLS servers **without decrypting HTTP**.

Conditional module illustration:

```nginx
stream {
    map $ssl_preread_server_name $tls_target {
        app.example.test   127.0.0.1:9443;
        api.example.test   127.0.0.1:9543;
        default            127.0.0.1:9643;
    }

    server {
        listen 443;
        proxy_pass $tls_target;
        ssl_preread on;
    }
}
```

In this model:

- Nginx stream does not send a certificate to the browser.
- The TLS handshake passes through to the target TLS backend.
- HTTP module `server_name`, `location`, and `proxy_cookie_*` **do not operate on unencrypted-visibility-less TCP streams**.
- Functionality depends on `ngx_stream_ssl_preread_module` and valid stream configuration.

Do not equate a `stream` example with an HTTP reverse proxy using `listen 443 ssl`. Both architectures serve different needs.

## 12. HTTPS Redirects, HSTS, and SNI

Systems with multiple HTTPS virtual hosts often redirect HTTP port 80 to HTTPS:

```nginx
server {
    listen 80;
    server_name app.example.test;
    return 301 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
```

An HTTP-to-HTTPS redirect is an **HTTP response**; afterward, the client opens a new HTTPS connection and normally sends SNI matching the target URL.

### 12.1. Do Not Rely on Uncontrolled Host for Redirects

The pattern:

```nginx
return 301 https://$host$request_uri;
```

can work in configurations locked down to valid hostnames, but if Host comes from untrusted input and a default server catches any name, it risks redirecting to an unintended hostname.

When maintaining a fixed domain list, redirecting to an **explicitly declared** hostname in the virtual server is easier to control. Ensure the HTTPS website has a valid certificate for the target hostname as well.

### 12.2. HSTS Does Not Fix Certificate Errors

`Strict-Transport-Security` instructs browsers to prefer HTTPS for a domain with an established policy. Example:

```nginx
add_header Strict-Transport-Security "max-age=31536000" always;
```

Yet HSTS **does not replace** a valid TLS certificate or SNI. If `api.example.test` has a broken certificate, enabling HSTS can make errors even harder for users to work around.

Do not enable `includeSubDomains` or `preload` domain-wide before inventorying every subdomain, certificate, and long-term HTTPS operational plan.

### 12.3. HTTP/2 and Multiple Domains

With HTTP/2, one TLS connection can carry multiple request streams. Under certain conditions, clients can reuse a connection across multiple origins permitted by the certificate and connection policy.

This reinforces the principle: **SNI is sent when establishing the TLS connection**, whereas HTTP `:authority` is attached to each request/stream. Therefore, you cannot assume every HTTP/2 request on a connection has `:authority` identical to the initial SNI.

Nginx can return HTTP 421 when a connection is used for an origin the server cannot properly serve over it. Test this behavior with real clients/protocols rather than only sending HTTP/1.1.

## 13. Common Errors and Root-Cause Identification

| Symptom | Possibilities to Check | Investigation Method |
|---|---|---|
| `app.example.test` receives `api.example.test`'s cert | SNI omitted, `server_name` mismatch, or unexpected default server | `openssl s_client -servername`, `curl --resolve`, listen/`server_name` |
| Certificate sent, yet browser reports name mismatch | SAN lacks URL hostname | `openssl x509 -text`, inspect SAN |
| Browser reports self-signed/untrusted | CA untrusted or missing chain | Chain and trust store, not just SNI |
| IP access reports certificate mismatch | Cert has only DNS SAN, URL uses IP | Use real hostname or valid IP SAN cert |
| Name returns another website's content | Wrong HTTP Host/`:authority` or `server_name`/route | Log `$ssl_server_name`, `$host`, `$server_name` |
| Unknown name hits default app | Default server proxies to app instead of rejecting/falling back | Review `default_server` and fallback policy |
| Nginx fails to start after adding HTTPS vhost | Wrong cert/key/path, duplicate listen/config, syntax | `nginx -t`, error log |
| After TLS termination, Nginx lacks original SNI | TLS already terminated at CDN/LB | Redraw topology and Host source |
| Frontend cert right, upstream HTTPS fails | Second TLS hop omits SNI, wrong verify name/CA | `proxy_ssl_server_name`, `proxy_ssl_name`, upstream log |
| HTTP/2 returns 421 on some requests | Connection reuse/origin authority rejected | Check SNI/authority/certificate and client |
| IPv4 works, IPv6 serves wrong cert | Different IPv6 listen/default server | Check `listen [::]:443 ssl` and AAAA |
| Only some domains fail after renewal | Wrong fullchain file or new cert not loaded | Check SAN, paths, reload right instance |
| WebSocket works on domain A, fails on B | HTTP route, Upgrade/Connection headers, or cert/Host | Test handshake and virtual host |
| HTTP ↔ HTTPS redirect loop | Scheme seen behind TLS offload differs from browser | Trusted X-Forwarded-Proto from proxy and redirect policy |
| Strict SNI=Host breaks HTTP/2 requests | Valid connection coalescing or proxy topology | Compare client protocol and 421 policy |

### 13.1. Wrong Certificate Yet Request Reaches Right Backend

These are two independent layers. Clients typically verify the certificate **before** sending an HTTP request. A tool using `curl -k` can reach the right backend and return 200 despite a bad certificate. That does not prove the site is secure or that normal browsers will accept the connection.

Hence, test **both TLS validation and HTTP routing**.

### 13.2. Right Certificate Yet Wrong Website Content

If SNI picks the right certificate yet the HTTP virtual server's Host or `server_name` is misconfigured, the client can receive content from another website on the same IP.

In that scenario, do not immediately issue another certificate; log and inspect server selection at the HTTP layer, `location` blocks, and `proxy_pass`.

### 13.3. Never Route Every Unknown Hostname to a Default Admin Backend

A default server proxying unrecognized hostnames to `admin_backend` increases exposure of unintended applications. Define clear policies for unsupported hostnames: reject handshakes where supported by version, or serve a safe fallback cert/HTTP response without sensitive content.

## 14. Layered Troubleshooting: DNS → TCP → TLS → HTTP → Upstream

When a domain fails, walking in order prevents fixing the wrong layer.

### 14.1. DNS Layer

```bash
dig app.example.test A
dig app.example.test AAAA
```

Check whether the hostname points to the right load balancer/Nginx address. Behind a CDN, DNS may point to the CDN instead of the Nginx host IP.

### 14.2. TCP/Listener Layer

Verify the exact address/port listening in config and OS state. A server with:

```nginx
listen 127.0.0.1:18443 ssl;
```

listens only on loopback and will not accept direct Internet client connections to a public IP. This is intentional for a lab, **not a public service configuration**.

### 14.3. TLS/SNI/Certificate Layer

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername app.example.test \
  -showcerts < /dev/null
```

The address above is illustrative; substitute your real environment IP. Inspect the sent certificate and verify hostname/CA/expiry with appropriate tools.

### 14.4. HTTP Vhost Layer

```bash
curl -i \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

If the certificate is valid and networking is correct, inspect response headers/body and logs for the selected server. Do not use `-k` to declare the TLS step passing.

### 14.5. Upstream/Backend Layer

If TLS and the virtual host are right yet the API returns 502/504, inspect `proxy_pass`, `$upstream_addr`, `$upstream_status`, timeouts, upstream certificates (if HTTPS), and the backend.

Browser SNI cannot fix a stopped backend or an unresolved internal upstream DNS name.

## 15. Operating Multiple Domains and Certificates

### 15.1. Adding a New HTTPS Domain

A controlled workflow:

1. Confirm which listener the new domain's DNS will target.
2. Prepare a certificate with the domain's SAN, private key, and chain.
3. Create or update an HTTP `server` with exact `listen` and `server_name`.
4. Attach the cert/key to the right server.
5. Configure `location`, `proxy_pass`/`grpc_pass`, and auth, caching, and rate-limit policies.
6. Verify the default server does not intercept the new domain by mistake.
7. Run `nginx -t` and apply config to the right instance.
8. Test cert/HTTP response via `curl --resolve` and `openssl s_client -servername` before cutting over DNS if needed.
9. Monitor error/access logs, TLS failures, and backend statuses after go-live.
10. Maintain certificate renewal workflows and expiry alerting.

### 15.2. Certificate Renewal

Replacing a certificate file on disk does not mean every new TLS handshake is using the updated certificate. Nginx typically requires a reload per deployment workflow for workers to adopt the new cert/key pair, depending on the configured certificate-loading mechanism.

Always verify the certificate **actively served over the network after reload**, not just the new file on disk.

When multiple Nginx instances sit behind a load balancer, different instances can serve different certificates if updates are out of sync.

### 15.3. Shared vs. Separate Certificates

| Option | Benefit | Trade-off |
|---|---|---|
| One cert per domain | Isolates private key/lifecycle, clear ownership | More certificates and renewal operations |
| Multi-domain SAN cert | Compact when centrally managed | Modifying domain list may require reissuance; shared key |
| Wildcard `*.example.test` | Covers many single-label subdomains | Excludes apex/deeper labels; broad private key blast radius |
| Dynamic cert by name | Useful in multi-tenant systems | Requires key/cert/cache management and version/perf evaluation |

Do not pick a wildcard certificate merely because there are many names: weigh who controls the private key, blast radius on compromise, and organizational issuance/renewal policies.

### 15.4. One IP with Hundreds of Tenants

A single Nginx server can serve many domains, but multi-tenant systems also need:

- DNS and domain ownership management.
- Automated cert issuance/renewal and CA rate-limit awareness.
- `server_name` management avoiding unintended collisions.
- Data/cookie/cache isolation across tenants.
- Validation of allowed hostnames/Hosts and tenant access rights.
- Observability of SNI, HTTP hostname, and upstream routing.
- Connection, handshake-rate, and TLS/HTTP resource limits.

SNI helps **select TLS identity**; it does not handle full tenant management on its own.

## 16. SNI, Cookies, Cache, WebSocket, and gRPC

### 16.1. Cookies

Cookie Domain and Path are evaluated by the browser against **the HTTP/HTTPS URL the browser sees**. A valid certificate for `app.example.test` does not mean a cookie with `Domain=api.example.test` will be sent to `app.example.test`.

When a backend behind Nginx emits `Set-Cookie`, ensure cookie Domain/Path/flags match the public hostname and route; use `proxy_cookie_domain`/`proxy_cookie_path`/`proxy_cookie_flags` as needed.

### 16.2. Proxy Cache

If multiple HTTPS domains pass through the same Nginx, never assume they can share a path-only cache key. For example, `/profile` for two tenants could hold completely different data.

When configuring `proxy_cache_key`, consider scheme, hostname, path, query, auth, and HTTP policies; **SNI does not replace tenant-isolated cache key design**.

### 16.3. WebSocket

Browser WebSockets start with an HTTPS/WSS connection and TLS handshake. SNI helps choose the certificate for `wss://app.example.test/ws`; thereafter, HTTP Upgrade and WebSocket routing rely on the virtual host, location, `Upgrade`/`Connection` headers, and backend.

Once the tunnel is established, SNI does not continue picking backends for individual WebSocket frames.

### 16.4. gRPC and HTTP/2

gRPC normally uses HTTP/2 and can run over TLS. Server certificate/SNI belongs to the TLS step; HTTP `:authority`, service/method path, and `grpc_pass` belong to application routing.

If the gRPC backend also uses TLS, evaluate the appropriate SNI/verification configuration for the **upstream hop** using the corresponding gRPC module directives, rather than blindly copying HTTP proxy `proxy_ssl_*` directives for every case.

## 17. Scenarios to Analyze

### Scenario 1: Two Domains A and B on One IP

DNS for `a.example.test` and `b.example.test` points to the same IP. Each domain has its own certificate, and both HTTP `server` blocks share `listen 443 ssl`.

**Conclusion:** Classic SNI use case. Clients send matching SNI so Nginx selects the certificate before processing Host and URI.

### Scenario 2: Certificate Contains Only Name A

`server_name a.example.test b.example.test;` yet `ssl_certificate` only has SAN `DNS:a.example.test`.

**Conclusion:** Routing accepts both A and B, yet clients visiting B can reject TLS because the certificate does not cover B. Provide a certificate with matching SANs or separate certificates.

### Scenario 3: Client Omits SNI

A client opens TLS to Nginx's IP without SNI, then sends HTTP Host `b.example.test`.

**Conclusion:** The TLS handshake uses the default certificate; afterward, the HTTP request may still be handled by Host B. If the default certificate is invalid for B, standard clients will abort before sending HTTP.

### Scenario 4: App URL, API HTTP Host

TLS SNI is `app.example.test` yet HTTP Host is `api.example.test`.

**Conclusion:** Never assume the two fields always match. Log both `$ssl_server_name` and `$host`; design proper routing and authorization rather than trusting SNI alone.

### Scenario 5: Front Has Right SNI, HTTPS Backend Serves Wrong Certificate

Clients receive the right `app.example.test` certificate, yet front Nginx proxies to an HTTPS backend that returns a default certificate for another name.

**Conclusion:** Check the Nginx → backend TLS hop: `proxy_ssl_server_name`, `proxy_ssl_name`, CA trust, and upstream Host. A valid frontend certificate does not guarantee valid upstream TLS.

### Scenario 6: DNS AAAA Points to a Different Listener

IPv4 reaches Nginx with all vhosts configured; IPv6 hits a listener/default server missing beta.

**Conclusion:** Clients may receive different certificates depending on IPv4/IPv6. Check both A/AAAA records and `listen` groups; SNI only selects within the server set of the listener that actually accepted the connection.

### Scenario 7: CDN Terminates TLS

Browsers send SNI to the CDN; the CDN sends HTTP to the Nginx origin.

**Conclusion:** Origin Nginx does not see the original SNI as a TLS endpoint because traffic arrives over HTTP. Check Host routing and CDN header contracts; do not inspect `$ssl_server_name` on an HTTP origin to measure browser SNI.

### Scenario 8: Website Uses a Wildcard Certificate

Certificate has `DNS:*.example.test`; a new website is `v1.api.example.test`.

**Conclusion:** A single-label wildcard usually does not cover two child labels. Issue a matching SAN such as `DNS:v1.api.example.test` or a certificate with a pattern supported by client rules.

## 18. Practice Exercises with Answers

### Exercise 1. Why Is SNI Needed?

Two HTTPS websites A/B share IP:443, each needing a different certificate. Why is HTTP Host alone insufficient?

**Answer:** The certificate is chosen and sent during the TLS handshake before HTTP Host can be read. SNI sends the hostname in ClientHello so the server can select the certificate early.

### Exercise 2. Placing Directives in the Right Context

```nginx
http {
    server {
        listen 443 ssl;
        server_name alpha.test;
        ssl_certificate /etc/nginx/tls/alpha.crt;
        ssl_certificate_key /etc/nginx/tls/alpha.key;
    }
}
```

Is this the standard way to configure SNI for alpha?

**Answer:** Yes, assuming valid cert/key and listener. SNI requires no separate `sni on` directive in an HTTP virtual server; Nginx matches servers using the client-sent name and `server_name`.

### Exercise 3. Default Server

```nginx
server {
    listen 443 ssl default_server;
    server_name _;
}
```

Does `server_name _;` automatically catch every hostname?

**Answer:** No. The listener's `default_server` defines fallback. `_` is merely an arbitrary `server_name` value, not a special wildcard.

### Exercise 4. Wildcard Certificate

A certificate only contains `DNS:*.example.test`. Which names are covered?

- `api.example.test`
- `example.test`
- `v2.api.example.test`

**Answer:** Under standard DNS wildcard rules, `api.example.test` is covered. Apex `example.test` and deeper name `v2.api.example.test` are not automatically covered.

### Exercise 5. Two Differing Name Fields

SNI = `alpha.test`, Host = `beta.test`. Must Nginx always return the beta certificate because Host is beta?

**Answer:** False. The certificate is chosen during the handshake by SNI/default TLS server **before HTTP Host is read**. Afterward, the HTTP request may still be routed to Host beta.

### Exercise 6. Testing SNI with Curl

To test `api.example.test` on a new IP **without altering public DNS**, what should you use?

**Answer:** Use `curl --resolve api.example.test:443:<IP> https://api.example.test/`, keeping normal TLS validation and a valid certificate. The URL hostname is still used for SNI and certificate checks.

### Exercise 7. Does Changing Host Change SNI?

Running `curl -H 'Host: beta.test' https://alpha.test/`. Does TLS SNI become beta?

**Answer:** No. The URL hostname normally determines SNI; `-H Host` changes the HTTP header. Observe TLS and HTTP separately.

### Exercise 8. Connecting by IP

A website has a valid certificate for `app.example.test`; a user opens `https://203.0.113.10` and gets a certificate error.

**Answer:** The URL hostname here is a literal IP. A certificate with only a DNS SAN for `app.example.test` does not prove IP identity. Use the proper domain or a certificate with an appropriate IP SAN if direct IP serving is intended.

### Exercise 9. Upstream TLS

Nginx has:

```nginx
proxy_pass https://backend_tls;
```

The HTTPS backend selects virtual hosts by SNI yet always returns its default certificate. What should you inspect?

**Answer:** Check `proxy_ssl_server_name on;`, `proxy_ssl_name` matching the backend identity, the upstream certificate, and `proxy_ssl_verify`/CA trust. This is the second TLS hop, independent of browser SNI.

### Exercise 10. Multi-Domain SAN Certificate

One certificate contains both `DNS:alpha.test` and `DNS:beta.test`. Must you create two separate certificates for two server blocks?

**Answer:** No. Both servers can reference the same certificate if policy allows, though you still need clear `server_name`/routing configuration.

### Exercise 11. Nginx Behind TLS Termination

A CDN terminates TLS and forwards HTTP to Nginx. Does `$ssl_server_name` on the origin display browser SNI?

**Answer:** Not the way a direct TLS listener sees ClientHello; the origin receives HTTP. Define a proxy contract and do not treat untrusted header data as proof of original SNI.

### Exercise 12. HTTP/2 Authority

A TLS connection is established with SNI `alpha.test`, followed by an HTTP/2 request with `:authority=beta.test` under connection-reuse rules.

**Answer:** SNI belongs to the initial TLS connection; `:authority` belongs to the request. Systems must handle origin/authority properly, potentially returning HTTP 421 if the connection cannot serve the request; never treat `SNI == authority` as an invariant law.

### Exercise 13. Missing Intermediate Error

The certificate SAN matches the name, yet some clients report a chain error.

**Answer:** Inspect the cert/fullchain file and list of intermediate CAs Nginx sends, client trust store, and certificate expiry. SNI selecting the right certificate does not fix a missing chain.

### Exercise 14. Fallback Vhost Serving Admin

A default server runs `proxy_pass http://admin_backend;` for all unmatched hostnames.

**Answer:** This is a risky configuration. The default host should not serve sensitive content; consider rejecting handshakes where supported by version or using a safe HTTP fallback.

### Exercise 15. Adding a New Domain

`server_name new.example.test` was added and DNS points to the right IP, yet browsers still see the old certificate.

**Answer:** Check the new certificate's SAN, `ssl_certificate`/`ssl_certificate_key` pair, virtual server and listen group, config/reload on the right instance, DNS/IPv6, and `openssl s_client -servername new.example.test` output.

## 19. Checklist Before Deploying Multiple HTTPS Vhosts

- [ ] DNS A/AAAA for each hostname points to the right TLS endpoint.
- [ ] Identified exactly where TLS terminates: Nginx, CDN, load balancer, or another upstream.
- [ ] Each `listen` group has an intentionally assigned `default_server`.
- [ ] Each `server_name` lists accurate hostnames with no unintended exact/wildcard/regex collisions.
- [ ] Certificate SANs fully cover all served URL hostnames.
- [ ] Certificate chain and private key form a valid pair, are readable by Nginx, and are protected.
- [ ] Verified wildcard certificates are not mistakenly expected to cover apex or multi-label names.
- [ ] If using `ssl_reject_handshake`, verified Nginx version and confirmed health checks send SNI.
- [ ] Tested clients without SNI, with unknown SNI, and with unconfigured names.
- [ ] Distinguished SNI, `$host`, `$http_host`, and `$server_name` in logs.
- [ ] Checked mismatched HTTP Host vs. SNI and appropriate authority/tenant policies.
- [ ] Confirmed HTTP/2, HTTP/1.1, and connection reuse work as expected.
- [ ] If proxying to HTTPS backends, explicitly configured `proxy_ssl_server_name`, `proxy_ssl_name`, and upstream verification.
- [ ] Configured Host/forwarded headers consistently with TLS termination across hops.
- [ ] Tested WebSocket/gRPC/TLS if those protocols share the hostname or listener.
- [ ] Verified Host/SNI are never relied upon as authentication/authorization mechanisms.
- [ ] Ran `nginx -t`, reloaded the right instance, and verified the certificate actively served.
- [ ] Enabled monitoring for certificate expiry, TLS handshake failures, response statuses, and upstream errors.
- [ ] Prepared a rollback plan and confirmed the default host does not expose internal apps.

## 20. Summary

**SNI enables a single IP address and HTTPS port to serve multiple domain names using different certificates.** Operating inside the TLS ClientHello before any HTTP request arrives, it lets Nginx select the certificate of the virtual server matching `server_name`.

Always keep these distinct:

- **DNS/IP** determines where the client connects.
- **SNI** helps select the TLS server/certificate.
- **Certificate SAN** determines whether the client accepts the hostname identity.
- **HTTP Host or `:authority`** participates in choosing the HTTP virtual server and route.
- **`location`/`proxy_pass`/`grpc_pass`** determines how resources or backends are served.
- **Upstream TLS** is an independent connection with its own SNI/verify policy if Nginx proxies to an HTTPS backend.

For safe configuration, test clients both with and without SNI, default servers, SAN/wildcards, Host differing from SNI, HTTP/2, and certificates across both TLS hops in reverse proxying. **A successful TLS handshake does not prove HTTP routing is right; an HTTP 200 response does not prove the TLS certificate was properly verified.**

## References

- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — Server names](https://nginx.org/en/docs/http/server_names.html)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [NGINX — ngx_http_proxy_module: proxy_ssl_server_name, proxy_ssl_name, and proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name)
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [RFC 6066 — TLS Extensions: Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
