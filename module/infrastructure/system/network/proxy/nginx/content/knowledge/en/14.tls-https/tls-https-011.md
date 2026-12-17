# Encrypting Nginx-to-Upstream Connections With HTTPS

## 1. Why Client-Side HTTPS Does Not Protect the Path to the Backend

When Nginx acts as a reverse proxy, requests cross multiple independent hops:

```text
Browser
    │ HTTPS (TLS hop 1)
    ▼
Nginx reverse proxy / TLS termination
    │ HTTP or HTTPS? (hop 2)
    ▼
Backend API
    │
    ▼
Database / internal services
```

Many deployments enable HTTPS from browsers to Nginx yet use `proxy_pass http://backend;`. That **decrypts TLS at Nginx** and sends plain HTTP to the app. If the internal network lacks expected isolation, requests or responses can be observed, tampered with, or misrouted on the Nginx–backend hop.

To encrypt this hop, Nginx's HTTP proxy module supports **`proxy_pass https://...;`**. Two distinct requirements apply:

1. **Encryption:** Nginx-to-upstream traffic travels over TLS.
2. **Server authentication:** Nginx verifies the backend certificate, trusted CA chain, and **target server identity** to avoid connecting to an impostor.

Switching `http://` to `https://` while skipping certificate verification leaves protection incomplete—especially in multi-tenant networks, cloud environments, or anywhere DNS/path spoofing risks exist.

This lesson belongs to the **TLS and HTTPS** chapter of the `NETWORK_PROXY_NGINX` module: hands-on Nginx as web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; connecting to caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

**Learning Objectives**

After this lesson, learners can:

1. Pinpoint which hops are TLS-protected under TLS termination versus TLS re-encryption.
2. Configure `proxy_pass https://...` for a single backend or an `upstream` group.
3. Enable upstream certificate verification using `proxy_ssl_verify`, `proxy_ssl_trusted_certificate`, `proxy_ssl_name`, and `proxy_ssl_server_name`.
4. Distinguish HTTP `Host`, SNI name, and certificate verification name; handle proxying via IP or upstream group names.
5. Apply internal CAs, cert chains, mTLS, and per-hop TLS constraints.
6. Build an HTTPS backend lab in Nginx and verify it with OpenSSL and `curl`.
7. Read error logs to diagnose cert, SNI, protocol mismatch, handshake, and timeout errors.
8. Design security controls suited to multi-backend scaling and certificate rotation.

## 2. Three Connection Models: TLS Termination, Re-Encryption, and Passthrough

### 2.1. TLS Terminates at Nginx, Upstream Uses HTTP

```text
Client === HTTPS/TLS ===> Nginx --- HTTP ---> Backend
          encrypted          no TLS on second hop
```

Example:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
    }
}
```

Nginx accepts, verifies/decrypts client-side TLS traffic, and forwards HTTP to the backend. You cannot assume the internal hop is encrypted just because the public URL starts with `https://`.

On a single host where proxy and backend share loopback or a Unix-domain socket, internal HTTP can be a deliberate choice. Across machines or pods over a network, assess trust boundaries and transit-encryption requirements.

### 2.2. TLS Re-Encryption: Re-Encrypting to the Backend

```text
Client === HTTPS/TLS ===> Nginx === HTTPS/TLS ===> Backend
       TLS Session A            TLS Session B
```

Example:

```nginx
location /api/ {
    proxy_pass https://api-backend.example.internal;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-ca.pem;
    proxy_ssl_verify_depth 2;
}
```

These are **two independent TLS sessions**. Nginx reads requests and performs routing, header rewriting, caching, or access control between them. Thus, TLS re-encryption **is not unbroken browser-to-backend TLS preserving the client's original TLS session**; Nginx terminates and initiates each TLS hop.

The main goal is protecting each hop—including the Nginx–backend network—and authenticating the receiving server.

### 2.3. TLS Passthrough Is a Different Model

Using Nginx's `stream` module to forward TCP/TLS **without decrypting** at Nginx is **TLS passthrough**, distinct from `proxy_pass https://...` in the HTTP proxy module.

```text
Client ===== TLS session NOT terminated at proxy =====> Backend
                  Nginx stream/TCP forward
```

With passthrough, Nginx cannot normally inspect HTTP headers, cookies, or URIs for HTTP `location` routing, caching, or `X-Forwarded-*` rewriting. Never mix `stream proxy_pass` configs with `http proxy_pass` examples.

### Model Selection Table

| Model | Client → Nginx | Nginx → Backend | Does Nginx Read HTTP? |
|---|---|---|---|
| Termination + HTTP | HTTPS | HTTP | Yes |
| Termination + HTTPS | HTTPS | HTTPS | Yes |
| Client HTTP + upstream HTTPS | HTTP | HTTPS | Yes |
| TLS passthrough | TLS passes through proxy | TLS reaches backend | Not via standard HTTP proxy |

The third pattern is common in **labs** to isolate upstream HTTPS verification. Plaintext lab inputs must never be treated as full client–proxy security for production.

## 3. Minimum Prerequisite: The Backend Must Actually Speak HTTPS

Changing one line from:

```nginx
proxy_pass http://127.0.0.1:9000;
```

to:

```nginx
proxy_pass https://127.0.0.1:9000;
```

**does not** magically convert an HTTP backend into HTTPS. The target port must accept TLS handshakes, backed by a server cert/key or a TLS-terminating sidecar/proxy in front of the app.

If port 9000 speaks only HTTP, Nginx attempts a TLS handshake there and fails; clients usually see **502 Bad Gateway** if no healthy fallback exists.

### Scheme and Port Distinctions

- `http://`: plaintext HTTP between Nginx and upstream.
- `https://`: HTTP inside a TLS connection between Nginx and upstream.
- Port 443 is standard convention for HTTPS, **not mandatory**; e.g., `https://127.0.0.1:9443` works cleanly if the backend listens HTTPS on 9443.
- Whether `proxy_pass` includes a trailing URI (`https://backend` vs. `https://backend/`) still affects **path mapping** per proxy module rules, independent of encryption.

```nginx
# In a prefix location, preserves /api/orders when unrewritten.
location /api/ {
    proxy_pass https://backend.example.internal;
}

# In a prefix location, replaces /api/ with /.
location /api/ {
    proxy_pass https://backend.example.internal/;
}
```

Both use upstream HTTPS, yet the backend receives different paths. Proper TLS does not fix 404s caused by unintended `proxy_pass` prefix replacement.

## 4. TLS Encryption and Identity Verification Are Two Separate Tasks

A TLS client must validate the upstream server certificate:

1. The certificate is within its validity dates and not rejected by policy.
2. The certificate chain leads to a **trusted CA** in Nginx's configured upstream trust store.
3. Signatures, key usage, chain depth, and other verification constraints pass.
4. The expected **upstream DNS/IP identity** matches the certificate, typically via **Subject Alternative Name (SAN)**.

For instance, if the backend serves TLS for `api-backend.example.internal`, its cert needs a matching SAN like `DNS:api-backend.example.internal`. A cert with only `DNS:other.internal` does not become valid merely because both live on the same internal network.

### Notable Nginx Defaults

Per `ngx_http_proxy_module` documentation:

| Directive | Documented Default | Meaning |
|---|---|---|
| `proxy_ssl_verify` | `off` | By default **does not verify** upstream certificates |
| `proxy_ssl_server_name` | `off` | By default **does not send SNI** to upstream |
| `proxy_ssl_name` | `$proxy_host` | Name used for cert verification and SNI when enabled |
| `proxy_ssl_verify_depth` | `1` | Limits certificate chain depth |
| `proxy_ssl_session_reuse` | `on` | Permits TLS session reuse per module rules |
| `proxy_ssl_protocols` | `TLSv1.2 TLSv1.3` in current docs | Allowed TLS versions for HTTPS proxying |

**Conclusion:** `proxy_pass https://...;` **is not enough** to ensure the backend is authenticated. Explicitly enable `proxy_ssl_verify on;` and configure both CA trust and server name.

Setting `proxy_ssl_verify off;` to "silence certificate errors" hides misconfigurations and breaks anti-spoofing guarantees. Never rely on it as a permanent production fix.

### Trusted CA Is Not a Private Key

`proxy_ssl_trusted_certificate /path/ca.pem;` points to a PEM file holding **trusted CA certificates** used to verify the **upstream server's** certificate.

It is NOT:

- The public certificate on Nginx's `listen 443 ssl` port.
- Nginx's or the backend's private key.
- An upstream name or IP.
- A command telling Nginx to blindly trust arbitrary self-signed certs.

With an internal CA, manage root/intermediate CAs cleanly and issue certs with accurate SANs. Even with a public CA backend, explicitly point Nginx to the right managed trust bundle.

## 5. Key `proxy_ssl_*` Directives

| Directive | Scope / Meaning |
|---|---|
| `proxy_pass https://...;` | Uses HTTPS when connecting to HTTP upstream |
| `proxy_ssl_verify on;` | Enables verification of upstream-presented cert |
| `proxy_ssl_trusted_certificate file;` | Specifies trusted PEM CA certs |
| `proxy_ssl_verify_depth N;` | Limits accepted certificate chain depth |
| `proxy_ssl_server_name on;` | Enables sending TLS SNI extension |
| `proxy_ssl_name name;` | Selects name for cert verification and SNI |
| `proxy_ssl_protocols TLSv1.2 TLSv1.3;` | Limits TLS versions on upstream link where supported |
| `proxy_ssl_ciphers ...;` | Selects OpenSSL-style cipher suites; depends on TLS version |
| `proxy_ssl_session_reuse on;` | Enables TLS session reuse to cut handshake cost |
| `proxy_ssl_certificate file;` | **Client** cert Nginx presents to upstream for mTLS |
| `proxy_ssl_certificate_key file;` | Private key matching Nginx's client cert |
| `proxy_ssl_crl file;` | References CRL for upstream revocation checks if used |
| `proxy_set_header Host ...;` | Sets HTTP Host/authority for upstream logic; **never replaces SNI** |

Most `proxy_ssl_*` directives work in `http`, `server`, or `location`. Check inheritance carefully so a location doesn't override critical settings or leave `proxy_ssl_verify off` overly broad.

**Do not confuse contexts:** `ssl_certificate` and `ssl_certificate_key` apply to Nginx **accepting TLS** (ingress/server). `proxy_ssl_certificate` and `proxy_ssl_certificate_key` apply when Nginx is a **TLS client** to an upstream, typically for mTLS.

### Name, SNI, and Host: Three Distinct Concepts

Suppose Nginx connects to internal IP `10.0.0.21:9443`, while the backend certificate holds SAN `DNS:service.internal.test`.

```nginx
location / {
    proxy_pass https://10.0.0.21:9443;

    proxy_ssl_server_name on;
    proxy_ssl_name service.internal.test;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-root.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host service.internal.test;
}
```

Breakdown:

| Setting | Value | Function |
|---|---|---|
| `proxy_pass` | `https://10.0.0.21:9443` | TCP/TLS destination socket |
| `proxy_ssl_name` | `service.internal.test` | Name Nginx checks against cert; sent as SNI if enabled |
| `proxy_ssl_server_name` | `on` | Sends that name in TLS ClientHello/SNI |
| `proxy_set_header Host` | `service.internal.test` | HTTP header received by app post-handshake |

**SNI does not equal HTTP Host.** SNI travels inside the TLS handshake so upstream picks the right cert/TLS vhost; Host is HTTP data arriving after TLS is up. Editing `Host` alone will not fix a cert name mismatch if `proxy_ssl_name` remains an IP or unmatched group name.

Some apps still need the **public** Host rather than the internal TLS name—for instance, to generate public absolute URLs. Design `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and trusted proxies intentionally rather than setting every header equal to the cert name.

## 6. Sample Config: Nginx Re-Encrypting to One Backend

Conceptual full example, assuming valid issued certificates and CA file:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Client -> Nginx certificate.
    ssl_certificate     /etc/nginx/tls/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app-private.key;

    location /api/ {
        # Backend listens HTTPS only on port 9443.
        proxy_pass https://api-backend.internal.test:9443;

        # Authenticate Backend in TLS hop 2.
        proxy_ssl_server_name on;
        proxy_ssl_name api-backend.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 2;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        # HTTP headers sent after TLS establishes.
        proxy_set_header Host api-backend.internal.test;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

**Assumptions of the example:**

- `api-backend.internal.test` resolves cleanly from Nginx.
- The backend genuinely serves HTTPS on port 9443.
- The backend certificate has SAN `api-backend.internal.test`, valid chain, and is unexpired.
- The CA file holds trusted CAs to verify the backend.
- Nginx's public cert exists and its private key is properly secured.
- `$remote_addr` represents the true client IP only without another proxy in front; `X-Forwarded-For` policy must fit your trust boundary.

This protects **two HTTP/TLS hops**. It does not automatically secure backend-to-database traffic or application logic.

### When Connecting to Backends by IP Over HTTPS

If a backend has only an internal IP, Nginx can connect by IP **while** verifying a specific DNS name via `proxy_ssl_name`. Avoid "we proxy by IP so turn off verify"; define a proper TLS service identity instead.

Certificates can also carry `IP Address:10.0.0.21` in SAN if IP verification is desired, using a true IP-type SAN rather than `DNS:10.0.0.21`. For multi-node upstream pools, a shared service DNS identity is usually easier to manage cleanly.

## 7. Hands-On Lab: Creating an Internal CA and Backend Certificate

This lab runs one Nginx with **two server blocks**: an HTTPS backend on `127.0.0.1:19443` and a front reverse proxy on `127.0.0.1:18080`. It isolates **Nginx → backend TLS**. Curl → frontend uses loopback HTTP in the lab—not an end-to-end production pattern.

**Prerequisites:** Nginx HTTP module with SSL/proxy SSL, OpenSSL, and curl; ports 18080/19443 free. Commands below are instructions for learners on an authorized lab machine, not actions already run during authoring.

### 7.1. Create Lab Directory and Private CA

```bash
mkdir -p /tmp/nginx-upstream-tls
cd /tmp/nginx-upstream-tls
umask 077

openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 2 \
  -keyout ca.key -out ca.crt \
  -subj "/CN=Nginx Local Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

This creates a **self-signed test-only CA**. `ca.key` is the **CA private key** and must stay secret; `ca.crt` is the CA certificate used as the lab trust anchor. Never use this CA in production, leak the private key, or add it to system-wide trust stores.

`-addext` requires supporting OpenSSL; on older versions use an OpenSSL config file with equivalent extensions rather than dropping CA/SAN constraints for convenience.

### 7.2. Generate Key and CSR for `backend.test`

```bash
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout backend.key -out backend.csr \
  -subj "/CN=backend.test"
```

The backend cert must carry a **Subject Alternative Name** matching the verification/SNI name.

```bash
cat > backend.ext <<'EOF'
subjectAltName=DNS:backend.test
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

openssl x509 -req -in backend.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out backend.crt -days 2 -sha256 -extfile backend.ext
```

`backend.crt` is the server cert signed by the lab CA; `backend.key` is the backend's private key. Protect file permissions; Nginx master must be able to read the private key when loading config.

### 7.3. Verify Certificate Before Configuring Nginx

```bash
openssl verify -CAfile ca.crt backend.crt
openssl x509 -in backend.crt -noout -subject -issuer -dates
openssl x509 -in backend.crt -noout -ext subjectAltName
```

Expect `openssl verify` to print `backend.crt: OK` and SAN `DNS:backend.test`.

**Important:** `openssl verify -CAfile` checks CA chain validity only—it does not replace TLS hostname checks. Next we verify hostname matching with `openssl s_client -verify_hostname` and Nginx `proxy_ssl_name`.

The cert is valid for just **2 days** to keep lab lifecycle tight; once expired, verifying tests should fail as intended. Never alter clocks or disable verification to hide expired certs.


## 8. Lab: Configuring HTTPS Backend and Verifying Nginx Proxy

### 8.1. Nginx Backend Listening on HTTPS

After generating `ca.crt`, `backend.crt`, and `backend.key` in Section 7, add this server block to an Nginx config loaded inside `http`:

```nginx
# Simulated HTTPS backend on loopback.
server {
    listen 127.0.0.1:19443 ssl;
    server_name backend.test;

    ssl_certificate     /tmp/nginx-upstream-tls/backend.crt;
    ssl_certificate_key /tmp/nginx-upstream-tls/backend.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location = /healthz {
        default_type text/plain;
        return 200 "backend=https\ntls_protocol=$ssl_protocol\ntls_cipher=$ssl_cipher\nhost=$host\nrequest_uri=$request_uri\n";
    }

    location / {
        default_type text/plain;
        return 200 "backend=https\nuri=$request_uri\n";
    }
}
```

`$ssl_protocol` and `$ssl_cipher` in the **backend server block** reflect the TLS session **backend Nginx received** from the proxy—useful to confirm the proxy didn't send plaintext HTTP.

Files in `/tmp` are strictly for labs. In production, store certs/keys in durable paths with least-privilege permissions and automated rotation. If Nginx master cannot read `backend.key`, `nginx -t` fails; never make private keys world-readable.

### 8.2. Frontend Nginx Connecting Over HTTPS and Verifying Backend

Add a **second server block** inside the same `http` context:

```nginx
# Frontend reverse proxy listening on loopback HTTP for lab only.
server {
    listen 127.0.0.1:18080;
    server_name front.test;

    location / {
        proxy_pass https://127.0.0.1:19443;

        # Backend TLS identity differs from IP address.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.test;

        # Enable verification trusting only the lab CA.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /tmp/nginx-upstream-tls/ca.crt;
        proxy_ssl_verify_depth 2;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        # HTTP Host sent after TLS completes.
        proxy_set_header Host backend.test;

        proxy_connect_timeout 5s;
        proxy_read_timeout 15s;
    }
}
```

This config uses:

- **Target socket:** `127.0.0.1:19443`.
- **TLS/SNI name:** `backend.test`.
- **Trusted cert:** backend cert signed by `ca.crt` with matching SAN.
- **Backend HTTP Host:** `backend.test`.
- **Upstream scheme:** HTTPS (not HTTP).

Both server blocks can run inside **one Nginx process**; they represent two separate roles, not an un-terminated TLS tunnel. When Nginx executes `proxy_pass`, Nginx acts as TLS client toward the internal HTTPS server.

### 8.3. Validate Config Before Reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19443'
```

**Reload only after `nginx -t` succeeds.** If ports collide, change both `listen` and `proxy_pass` ports together; if certs are missing/unreadable, fix certificate issues before reloading.

Lab `server` blocks must live inside `http`. On many Linux installs, `/etc/nginx/conf.d/*.conf` is already included inside `http`, so do not nest an extra `http { ... }` block inside it.

### 8.4. Verify Backend Directly With `curl`

First test backend TLS **bypassing the frontend proxy**:

```bash
curl --noproxy '*' -i \
  --cacert /tmp/nginx-upstream-tls/ca.crt \
  --resolve backend.test:19443:127.0.0.1 \
  'https://backend.test:19443/healthz'
```

`--resolve` lets curl use `backend.test` for URL/SNI/cert checks while connecting to loopback `127.0.0.1`. `--cacert` specifies our lab CA; **no `-k` needed**.

Expect HTTP 200 and a body like:

```text
backend=https
tls_protocol=TLSv1.3
tls_cipher=TLS_AES_256_GCM_SHA384
host=backend.test
request_uri=/healthz
```

Exact cipher and TLS version **depend on negotiation** between OpenSSL/Nginx and host environment; either `TLSv1.2` or `TLSv1.3` may appear.

### 8.5. Verify Certificate, Hostname, and SNI With OpenSSL

```bash
openssl s_client \
  -connect 127.0.0.1:19443 \
  -servername backend.test \
  -CAfile /tmp/nginx-upstream-tls/ca.crt \
  -verify_hostname backend.test \
  -verify_return_error < /dev/null
```

Check the chain, name, and verification result, e.g., `Verify return code: 0 (ok)`. Do not ignore errors just because TCP opened.

Distinguish:

- `-servername backend.test`: sets **TLS SNI**.
- `-verify_hostname backend.test`: enforces **certificate name check**.
- `-CAfile .../ca.crt`: supplies trusted CA.
- `-connect 127.0.0.1:19443`: socket address.

These are the exact four inputs the Nginx proxy config supplies when connecting to a backend by IP.

### 8.6. Verify the Nginx → Upstream Path

```bash
curl --noproxy '*' -i -H 'Host: front.test' \
  'http://127.0.0.1:18080/healthz'
```

Expect HTTP 200 containing the HTTPS backend body with `tls_protocol=...`. Client curl **uses no TLS to the lab frontend**; TLS occurs on **frontend Nginx → backend Nginx**. That proves the intended behavior.

If direct HTTPS to the backend passes while the frontend returns 502, inspect `proxy_ssl_name`, CA trust, SNI, and frontend error logs.

### 8.7. Controlled Hostname-Mismatch Failure Test

In the **lab**, temporarily change:

```nginx
proxy_ssl_name wrong.test;
```

keeping `proxy_ssl_verify on;` and `proxy_ssl_server_name on;`. After `nginx -t` and reload, request the frontend again. Since the backend cert only has SAN `backend.test`, hostname checks fail and Nginx returns **502**.

**Restore `proxy_ssl_name backend.test;` and reload afterward.** Never turn off `proxy_ssl_verify` to "fix" it; the experiment proves Nginx **actually verifies upstream identity**.

### 8.8. Testing Scheme Mismatch

Another common bug is frontend configuring:

```nginx
# Broken if port 19443 listens only for HTTPS.
proxy_pass http://127.0.0.1:19443;
```

Here the frontend sends plaintext HTTP to a TLS socket, failing requests with 502. Conversely, `https://` to a plaintext HTTP port fails handshake. Always verify the **upstream socket's real protocol** instead of guessing by port number.

### 8.9. Clean Up the Lab

When done, remove **only** the two lab server blocks per config procedures, run `nginx -t`, and reload safely. Delete test files only once no config references them:

```bash
rm -f /tmp/nginx-upstream-tls/backend.crt \
      /tmp/nginx-upstream-tls/backend.csr \
      /tmp/nginx-upstream-tls/backend.key \
      /tmp/nginx-upstream-tls/backend.ext \
      /tmp/nginx-upstream-tls/ca.crt \
      /tmp/nginx-upstream-tls/ca.key \
      /tmp/nginx-upstream-tls/ca.srl
```

Run only inside your lab directory after confirming no other users' files or production data live there. Never copy a lab CA private key to production.

## 9. HTTPS With Multi-Backend `upstream` Groups

In load-balanced setups, `upstream` holds multiple peers:

```nginx
# Inside http context:
upstream secure_app_pool {
    server 10.0.0.11:9443;
    server 10.0.0.12:9443;
    server 10.0.0.13:9443;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-private.key;

    location /api/ {
        proxy_pass https://secure_app_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name api-backend.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api-backend.internal.test;
    }
}
```

Here **`secure_app_pool` is a routing group name**, not necessarily the backend cert name. Without `proxy_ssl_name`, `$proxy_host` defaults to `secure_app_pool`, failing verification against certificates bearing SAN `api-backend.internal.test`.

**Config requirements:** all three backends must present valid TLS certs matching `api-backend.internal.test` signed by the trusted CA. They can hold distinct certs sharing the service name per issuance policy—sharing a single private key is not mandatory. All must speak HTTPS on port 9443.

### Shared Service Identity vs. Per-Node Identity

If the goal is verifying **a shared service identity**, issuing each backend a valid cert for that shared name works cleanly. If security policy mandates verifying **individual per-node identities**, one static `proxy_ssl_name` for the whole pool won't suffice—design service-discovery/mTLS identities or split routing into dedicated named targets.

Never work around it by disabling `proxy_ssl_verify` for the pool.

### DNS and Service Discovery

Targets can be IPs, hostnames, or service names. Across multiple backends, distinguish:

- **Which address to connect to?** Determined by upstream peers and DNS/service discovery.
- **Which name to verify certs against?** Determined by `proxy_ssl_name`.
- **Which SNI to send?** Determined by `proxy_ssl_server_name` and `proxy_ssl_name`.
- **Which Host the app sees?** Determined by `proxy_set_header Host`/proxy defaults.

Adding/removing pool members does not validate the new node's certificate automatically. Provision, verify, and rotate certs before shifting traffic onto new nodes.

## 10. Mutual TLS: When the Backend Also Authenticates Nginx

In one-way TLS, Nginx **verifies the backend's certificate** while the backend skips client certs. With **mutual TLS (mTLS)**, the backend also requires Nginx to present a **client certificate** proving caller identity.

```text
Nginx (TLS client)                      Backend (TLS server)
      │                                          │
      ├──── ClientHello + SNI ──────────────────>│
      │<─── Server certificate ──────────────────┤
      ├─── Verify server CA + SAN                │
      │<─── Client certificate request (if mTLS) │
      ├──── Client certificate + key proof ─────>│
      │                          Backend verifies CA/client identity
      └───────── TLS established ────────────────┘
```

This is a simplified logical diagram, not a byte-for-byte TLS 1.2 or TLS 1.3 trace.

### Nginx Upstream Client Configuration

```nginx
location /api/ {
    proxy_pass https://api-backend.internal.test:9443;

    # Verify backend server:
    proxy_ssl_server_name on;
    proxy_ssl_name api-backend.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/server-ca.pem;
    proxy_ssl_verify_depth 2;

    # Client cert & key identifying Nginx when backend requires mTLS:
    proxy_ssl_certificate     /etc/nginx/mtls/proxy-client.crt;
    proxy_ssl_certificate_key /etc/nginx/mtls/proxy-client.key;
}
```

Here:

- `proxy_ssl_trusted_certificate`: CA verifying the **backend**.
- `proxy_ssl_certificate`: certificate **Nginx presents to the backend**.
- `proxy_ssl_certificate_key`: private key matching Nginx's client cert.
- The client cert must come from a CA trusted by the **backend** with proper key usage/permissions.

Both sides may use separate CAs for server vs. client verification. Having a `.crt` extension is never enough: trust chain, matching SAN/identity, and proper usage extensions are required.

### Conceptual Backend Nginx Example

```nginx
server {
    listen 9443 ssl;
    server_name api-backend.internal.test;

    ssl_certificate     /etc/nginx/tls/backend-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/backend-private.key;

    # CA trusted to verify Nginx's client certificate.
    ssl_client_certificate /etc/nginx/ca/proxy-client-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

This puts a **TLS/mTLS gateway** in front of a localhost HTTP app. The gateway verifies the incoming client certificate; the app behind it does not automatically see full TLS identity unless metadata is passed under strict trust controls.

**mTLS does not replace business authorization:** knowing a request came from a trusted Nginx does not mean every end user behind it may invoke any API. User authentication, app authorization, and session management remain essential.

## 11. Performance, Keepalive, and Limits of HTTPS Proxying

TLS handshakes add cryptographic work and round-trips prior to application data. At high request volumes, fresh connection overhead becomes significant. Nginx supports **TLS session reuse** and **upstream keepalive** per version capabilities.

Example with a secure backend pool:

```nginx
upstream secure_pool {
    server 10.0.0.11:9443;
    server 10.0.0.12:9443;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-private.key;

    location / {
        proxy_pass https://secure_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name secure-backend.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

In this snippet:

- `keepalive 32;` sets the cache of **idle** upstream connections per worker rules, not a hard system-wide cap of 32 sockets.
- `proxy_http_version 1.1;` and clearing `Connection` enable persistent upstream HTTP connections where needed.
- `proxy_ssl_session_reuse on;` is the documented Nginx default, cutting TLS handshake overhead when sessions resume.
- Connection reuse and TLS session reuse are **distinct**: one reuses an open socket, while the other reuses TLS session state.
- Every backend in the pool must hold a valid certificate for `secure-backend.internal.test` per this policy.

### Upstream Is Not HTTP/2 by Default

Clients may speak HTTP/2 to Nginx, yet `proxy_pass https://...` in the HTTP proxy module **does not automatically speak HTTP/2 to the backend**. It uses the HTTP upstream protocol, usually HTTP/1.x per `proxy_http_version`.

For **gRPC** backends over HTTP/2, use `ngx_http_grpc_module`:

```nginx
location /grpc.Service/ {
    grpc_pass grpcs://grpc-backend.internal.test:9443;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc-backend.internal.test;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
```

Illustrative only; align gRPC endpoints/paths with your service. TLS directives here belong to **`grpc_ssl_*`**, not `proxy_ssl_*`. Never blindly use `proxy_pass` for standard gRPC.

### WebSocket Over Upstream HTTPS

With HTTP/1.1 Upgrade WebSockets, backends can serve HTTPS/WSS. Nginx manages per-hop Upgrade headers:

```nginx
# map inside http context:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Inside server:
location /ws/ {
    proxy_pass https://ws-backend.internal.test:9443;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_ssl_server_name on;
    proxy_ssl_name ws-backend.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

    proxy_read_timeout 1h;
}
```

`Upgrade`/`Connection` belong to HTTP/1.1 on the upstream hop. Once upgraded, WebSocket frames do not re-load-balance across backends per message. WebSocket over HTTP/2 uses different connection semantics and not the HTTP/1.1 Upgrade pattern.

## 12. Logging: Pinpointing Where Upstream TLS Fails

When clients receive 502 or 504, status codes alone don't prove a certificate bug. Inspect:

- Error logs on the Nginx running `proxy_pass https://...`.
- Selected backend address.
- Upstream status/timing if reached.
- Backend cert chain, hostname, SNI, and TLS version.
- TCP connectivity, DNS, and firewalls.

Example `log_format` inside `http`:

```nginx
log_format secure_upstream_diag
    'remote=$remote_addr request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time" '
    'request_time=$request_time';
```

Attach inside frontend `server`:

```nginx
access_log /var/log/nginx/secure_upstream.log secure_upstream_diag;
error_log  /var/log/nginx/error.log warn;
```

Meaning:

| Variable | Diagnostic Info |
|---|---|
| `$upstream_addr` | Backend contacted by Nginx; multiple entries if retried |
| `$upstream_status` | Upstream status if received |
| `$upstream_connect_time` | Time to connect upstream; includes TLS handshake where applicable |
| `$upstream_header_time` | Time to receive upstream response headers |
| `$upstream_response_time` | Total upstream response time |
| `$request_time` | Overall Nginx request processing duration |
| `$status` | Status Nginx returned to client; may differ from upstream on retries |

**Never confuse frontend `$ssl_protocol` with upstream TLS.** On a client-TLS Nginx `server`, `$ssl_protocol` tracks **client → Nginx** TLS, not **Nginx → upstream**. In our lab, the backend echoed its own `$ssl_protocol` to observe the second hop.

When upstream handshakes fail before any HTTP response, `$upstream_status` won't reflect an app status. Check `error_log` and probe directly with `openssl s_client` to isolate TLS failures.

### Security Logging Principles

Never log private keys, bearer tokens, session cookies, or full HTTP bodies just to debug. Certificate diagnostics need hostname, timestamp, error code, upstream, and request ID without leaking secrets. Limit verbose debug configs in scope and duration.

## 13. Common Errors When Proxying HTTPS to Backends

| Symptom | Likely Cause | Fix / Check |
|---|---|---|
| `nginx -t` fails when enabling CA | Missing CA file, bad PEM, or unreadable permissions | Verify path, format, permissions; never disable verify |
| 502 with `certificate verify failed` | Untrusted CA, incomplete chain, expired cert, or wrong name | Check error log, `openssl s_client`, `proxy_ssl_trusted_certificate` |
| 502 with hostname mismatch | `proxy_ssl_name` disagrees with cert SAN | Use accurate DNS name; reissue cert with matching SAN |
| 502, backend picks wrong certificate | SNI off or wrong SNI for backend vhost | Set `proxy_ssl_server_name on;` and matching `proxy_ssl_name` |
| 502, `wrong version number`/handshake failure | Speaking HTTPS to plaintext HTTP port or TLS mismatch | Check `proxy_pass` scheme, backend listener, OpenSSL |
| 502, `unknown ca` from upstream | Backend expects mTLS and distrusts Nginx client cert, or other TLS bug | Check client auth CA, `proxy_ssl_certificate`/key, backend logs |
| 502 on only some requests | One pool member lacks valid cert or HTTPS | Inspect `$upstream_addr`; test each backend |
| 504 after connecting | Backend slow or timed out | Check `proxy_connect_timeout`, `proxy_read_timeout`, backend |
| 404/301 despite valid TLS | Wrong Host/URI sent upstream, or backend rewrite/redirect | Check `proxy_set_header Host`, `proxy_pass` trailing URI |
| 403 from backend | App/auth/mTLS gateway denied request; not necessarily client TLS bug | Check backend logs, cert identity, access policy |
| Direct curl HTTPS works, via Nginx returns 502 | Curl and Nginx use different CA/name/SNI | Compare CA, verify hostname, and SNI across both clients |
| Errors right after cert rotation | New cert missing intermediate, different SAN, key mismatch, or un-reloaded peer | Inspect chain, key, rollout timing, and every peer |
| Misreading `$ssl_protocol` on frontend Nginx | Reading client→frontend hop protocol | Check backend `$ssl_protocol` or probe upstream directly |

**Very common mistake:** configuring `proxy_ssl_verify on` alongside `proxy_ssl_server_name on` while thinking SNI alone handles trust. SNI helps upstream choose a cert; it **is not** a trust store and does not substitute for `proxy_ssl_trusted_certificate`.

## 14. Step-by-Step Troubleshooting Workflow

### Step 1 — Identify Model and Failing Hop

Sketch:

```text
Client -> TLS? -> Nginx -> TLS? -> Backend
```

Separate backend 502s from browser-to-Nginx TLS errors. If browsers cannot handshake with the frontend, requests haven't reached HTTP routing yet, so `proxy_pass` is not the primary focus.

### Step 2 — Inspect Active Nginx Config

```bash
sudo nginx -t
sudo nginx -T
```

Locate exact `server`, `location`, `upstream`, and `proxy_ssl_*` directives. Watch for regex locations matching ahead of what you expect. Never post full `nginx -T` dumps publicly.

### Step 3 — Test Port and Protocol Directly

From **the host or network namespace running Nginx**, probe the exact backend IP/port:

```bash
openssl s_client -connect 10.0.0.21:9443 \
  -servername api-backend.internal.test \
  -CAfile /etc/nginx/ca/internal-ca.pem \
  -verify_hostname api-backend.internal.test \
  -verify_return_error < /dev/null
```

Replace sample addresses and CA paths with real ones. Verify both hostname and CA matching Nginx's config—not merely TCP reachability.

### Step 4 — Read Backend Certificate

```bash
openssl s_client -connect 10.0.0.21:9443 \
  -servername api-backend.internal.test \
  -showcerts < /dev/null
```

`-showcerts` prints the chain sent by the peer, **without proving trust by itself**. Pair with CA and hostname verification from Step 3. Test every backend endpoint individually so one broken peer doesn't hide.

### Step 5 — Verify Host and App Post-TLS

Once TLS passes yet HTTP status is wrong, check backend-received `Host` and URI. SNI may be right while invalid HTTP Host hits the wrong virtual host.

### Step 6 — Check Resources and Timeouts

TLS handshakes use CPU, and networked links carry higher RTT than loopback. Check DNS, new connection rates, keepalives, CPU, timeouts, and backend load. Never crank timeouts endlessly to cure cert/config bugs.

### Step 7 — Restore Strict Verification

If you temporarily tested a bad `proxy_ssl_name` in a lab, restore valid name/CA/verify settings immediately. Never leave `proxy_ssl_verify off` or disabled name checks in production just to lower 502 counts.

## 15. Safe Operations: Certificates, Keys, and Rotation

Working upstream encryption at launch isn't enough; certs expire and infrastructure evolves.

**Certificate lifecycle management**

1. **Standardize identities:** define DNS/SANs for backend services and nodes to verify.
2. **Issue from proper CAs:** separate public frontend CAs, internal server CAs, and mTLS client CAs if used.
3. **Protect private keys:** readable only by required processes; never in Git, logs, or insecure channels.
4. **Track expirations:** monitor expiry dates, alert early, and maintain renewal pipelines.
5. **Roll out carefully:** across multi-peer pools, verify new certs on each node before full traffic shift.
6. **Plan CA rotation:** during transitions, trust bundles can hold both approved old and new CAs before retiring the old CA on schedule.
7. **Plan revocation:** use short TTLs/rotation, CRLs, or mechanisms matching security needs and supported features; do not assume all TLS clients check online revocation automatically.
8. **Test rollback:** if a bad SAN/chain ships, know how to revert safely without leaking keys.

**Per-hop security:** Nginx can also sit behind a CDN, gateway, or load balancer. An unencrypted HTTP hop anywhere in the middle means the path **is not** encrypted end-to-end just because Nginx→upstream uses HTTPS. Evaluate the entire path of sensitive data.

**Access control:** TLS protects transport, while `allow`/`deny`, auth, tokens, and backend policies govern who can do what. mTLS authenticates machines/services, not end users directly.

## 16. Exercises and Self-Check Questions

### Exercise 1 — Does Public HTTPS Protect the Upstream?

Given:

```nginx
server {
    listen 443 ssl;
    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location / {
        proxy_pass http://10.0.0.21:9000;
    }
}
```

**Question:** Is Nginx → `10.0.0.21` TLS-encrypted?

**Answer:** No, because `proxy_pass` uses `http://`. Public HTTPS ends at Nginx. To encrypt upstream, the backend must support HTTPS and the proxy must configure `https://` with certificate verification.

### Exercise 2 — HTTPS Without Verification

Given:

```nginx
location / {
    proxy_pass https://backend.internal.test;
}
```

**Question:** Does Nginx verify the backend certificate by default?

**Answer:** No; `proxy_ssl_verify` defaults to `off` per proxy module docs. Enable `proxy_ssl_verify on;`, supply a trusted CA, and verify name/SNI cleanly.

### Exercise 3 — Connecting by IP With a DNS Certificate

Backend sits at `10.0.0.21:9443` with cert `DNS:backend.internal.test`. Complete the TLS lines:

```nginx
location / {
    proxy_pass https://10.0.0.21:9443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
```

**Explanation:** the socket target is an IP, while SNI and hostname verification check the DNS name inside SAN. The CA file must trust the real signing CA.

### Exercise 4 — Right Host, Wrong SNI

```nginx
proxy_pass https://10.0.0.21:9443;
proxy_set_header Host backend.internal.test;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
```

**Question:** Could a certificate name error still happen?

**Answer:** Yes. HTTP Host does not set the verification/SNI name. Without `proxy_ssl_name backend.internal.test;` and `proxy_ssl_server_name on;`, Nginx checks the `proxy_pass` address or the backend picks the wrong cert.

### Exercise 5 — Upstream Group Name Differing From Certificate

```nginx
upstream pool {
    server 10.0.0.11:9443;
    server 10.0.0.12:9443;
}

location / {
    proxy_pass https://pool;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
```

**Question:** If both certs share SAN `DNS:service.internal.test`, what is missing?

**Answer:** Set `proxy_ssl_name service.internal.test;`, enable `proxy_ssl_server_name on;` if needed, and confirm both backends share that chain/SAN. Group name `pool` is not a cert name.

### Exercise 6 — Two CAs in mTLS

Nginx trusts CA X to verify the backend; the backend trusts CA Y to verify Nginx's client cert. Which directives map where?

**Answer:** Nginx's `proxy_ssl_trusted_certificate` points to CA X; `proxy_ssl_certificate`/`proxy_ssl_certificate_key` supply the client cert/key issued by CA Y; backend trusts CA Y and requests client certs. mTLS does not require both sides to share one CA.

### Exercise 7 — Protocol per Hop

Frontend receives HTTPS/TLSv1.3 from browsers and proxies HTTPS/TLSv1.2 to the backend. Which protocol does frontend `$ssl_protocol` reflect?

**Answer:** Browser → frontend, i.e., TLSv1.3 here. Never treat it as proof the upstream uses TLSv1.3. Inspect the backend TLS server or probe upstream directly for the second hop.

### Exercise 8 — Does gRPC Use `proxy_pass https`?

Backend is gRPC over HTTP/2 with TLS. Will `proxy_pass https://grpc-backend` reliably speak the right protocol?

**Answer:** No. gRPC normally requires `grpc_pass grpcs://...` and `grpc_ssl_*` directives; standard `proxy_pass` upstream HTTPS does not turn requests into gRPC/HTTP2 upstream calls.

### Exercise 9 — Valid TLS Yet 404

Client requests `/api/orders`; config:

```nginx
location /api/ {
    proxy_pass https://backend.internal.test/;
}
```

Backend defines only `/api/orders`. Why isn't 404 necessarily a TLS bug?

**Answer:** The trailing `/` in `proxy_pass` strips `/api/` in a standard prefix location, sending `/orders` to the backend. Keep `/api/orders` by dropping the trailing URI (`proxy_pass https://backend.internal.test;`). TLS itself can be completely valid.

### Exercise 10 — Handling Expired Backend Certs

When a backend certificate expires, an operator suggests `proxy_ssl_verify off;` to restore service. Is that an appropriate fix?

**Answer:** Never as a long-term security fix. Issue/deploy a valid certificate, check CA/SAN/clocks, and re-verify. Use proper incident response, failover, or safe rollback depending on severity rather than treating verification bypass as normal operation.

## 17. Deployment Checklist and Official References

Before deploying upstream HTTPS to production, verify:

- [ ] Backend genuinely **listens TLS** on the address/port used by `proxy_pass https://...`.
- [ ] `proxy_ssl_verify on;` is enabled on all protected scopes.
- [ ] `proxy_ssl_trusted_certificate` points to an **approved CA**, never keys or arbitrary certs.
- [ ] `proxy_ssl_name` matches the upstream's real identity SAN.
- [ ] `proxy_ssl_server_name on;` when backends require SNI; SNI and Host managed separately.
- [ ] Certificate chain, expiry, key usage, and verify depth validated.
- [ ] All members of an upstream group hold valid certificates under shared/per-node identity policy.
- [ ] Private keys protected; rotation and expiry alerts active.
- [ ] HTTP Host, forwarded headers, and URI rewrites kept distinct from upstream TLS settings.
- [ ] If using mTLS, Nginx client cert is trusted by backend with proper service authorization.
- [ ] For gRPC/WebSocket, matching module/protocol and headers selected.
- [ ] Validated with `openssl s_client` using exact CA/hostname/SNI plus upstream logging.
- [ ] Audited **every hop** from client through CDN/LB/Nginx to backend.

**Official references:**

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` and all `proxy_ssl_*` directives, defaults, SNI, certificate verification, and mTLS.
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): backend pools, keepalive, and peer selection.
- [Nginx — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): HTTPS listeners and server certificates.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass grpcs://...` and `grpc_ssl_*` directives for gRPC.
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): WebSocket Upgrade and per-hop headers.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): testing handshakes, CAs, SNI, and hostnames.

**Remember:** `proxy_pass https://...` **encrypts the connection to the backend**, yet real security depends on **verifying the right certificate, CA, and server name**. When Nginx accepts public HTTPS and calls upstream HTTPS, those are two separate TLS sessions—each needing independent config, verification, and monitoring. The gap between "encrypted connection" and "authenticated receiving server" defines secure upstream HTTPS.
