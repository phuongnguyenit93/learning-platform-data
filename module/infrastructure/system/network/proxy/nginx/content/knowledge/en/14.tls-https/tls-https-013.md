# Distinguishing proxy_ssl_server_name, proxy_ssl_name, and Host Sent to Upstream

## 1. The Problem: TLS Connects Successfully, Yet Nginx Still Returns 502 or the Backend Selects the Wrong Website

A system uses Nginx as a reverse proxy:

~~~mermaid
flowchart LR
    C["Client\nhttps://shop.example.com"] -->|"TLS hop 1"| N["Nginx\nshop.example.com"]
    N -->|"TLS hop 2"| U["HTTPS backend\n10.0.2.21:443"]
    U --> APP["API / application"]
~~~

Nginx needs to forward requests to `https://api.internal.example`. During operations, the following symptoms may occur:

- The client accesses Nginx over HTTPS successfully, yet the API route returns **502 Bad Gateway** and the error log records an upstream certificate verification failure.
- Nginx completes the TLS handshake with the backend successfully, yet the backend returns a default page, **404**, or redirects to an unintended hostname.
- An `upstream` group named `api_pool` uses multiple servers with certificates for `api.internal.example`; Nginx mistakenly validates the name `api_pool`.
- The administrator adds `proxy_set_header Host $host;` to "fix SNI", yet the backend certificate still does not match.
- The administrator enables `proxy_ssl_server_name on;` without enabling upstream certificate verification, resulting in an encrypted connection **without verifying backend identity**.

The root cause is that **three domain-name concepts are being collapsed into one**:

1. `proxy_ssl_server_name`: **whether to send TLS SNI to the upstream**.
2. `proxy_ssl_name`: **the name used to verify the upstream certificate**, which is also the name placed in TLS SNI when SNI sending is enabled.
3. `proxy_set_header Host ...`: **the HTTP Host value received by the application/backend** after the TLS connection is established.

These three mechanisms belong to **two different protocol layers**: TLS and HTTP. They may use the same name to simplify operations, but they are not required to have the same value.

This lesson belongs to the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module. The content relates to configuring Nginx as a web server and reverse proxy using virtual hosts, `location`, `upstream`, load balancing, and HTTPS; it also addresses implications for WebSocket, gRPC, caching, access control, rate limiting, logging, and backend diagnostics.

### Learning Objectives

After this lesson, learners can:

1. Clearly distinguish the meaning, default value, and scope of effect of the three directives.
2. Identify the hostname across the **client URL**, `proxy_pass`, upstream DNS, **TLS SNI**, **certificate validation**, and **HTTP Host**.
3. Configure an HTTPS upstream **with identity verification**, avoiding confusing encryption with authentication.
4. Understand why using an `upstream` group name or an IP literal may require explicitly configuring `proxy_ssl_name`.
5. Design upstream naming when using multiple backends, multiple SNI virtual hosts, or dynamic backend selection via variables.
6. Test each variable independently using `openssl s_client`, `curl --resolve`, and an Nginx lab with two certificates.
7. Diagnose TLS-caused 502 errors, HTTP Host misrouting issues, and resolver errors not directly related to SNI.
8. Operate safely with a trust store, private CA, certificate rotation, and proper logging.

## 2. Identifying Two Independent TLS/HTTP Hops

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant B as Backend HTTPS
    C->>N: TLS ClientHello / SNI shop.example.com
    N-->>C: Certificate for shop.example.com
    C->>N: HTTP GET /api/items, Host shop.example.com
    Note over N: location selects HTTPS proxy_pass
    N->>B: TLS ClientHello / SNI api.internal.example
    B-->>N: Certificate for api.internal.example
    Note over N: Verify chain, hostname, validity if verify is enabled
    N->>B: HTTP GET /api/items, Host per proxy_set_header
    B-->>N: HTTP response
    N-->>C: HTTP response over inbound TLS
~~~

In the diagram:

- **TLS hop 1 (client → Nginx):** Nginx uses `listen ... ssl`, `ssl_certificate`, and `ssl_certificate_key` to present a certificate to the client. `server_name`/SNI helps select the virtual host and certificate.
- **TLS hop 2 (Nginx → backend):** Nginx acts as a **TLS client**; `proxy_pass https://...`, `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and CA trust apply to this hop.
- **HTTP hop 2:** only after upstream TLS is established does Nginx send the HTTP request with `Host` assigned according to `proxy_set_header` or the default value.

**Do not use a valid certificate on hop 1 to infer that hop 2 is verified.** Nginx can serve public HTTPS properly while failing to verify an HTTPS upstream, or while connecting to the wrong backend.

## 3. Comparison Table of the Three Most Important Directives

| Directive | What does it control? | Protocol layer | Default / typical value |
| --- | --- | --- | --- |
| `proxy_ssl_server_name on` | Enables sending **Server Name Indication (SNI)** during the Nginx → upstream TLS handshake. | **TLS** | Defaults to **`off`** in the HTTP proxy module. |
| `proxy_ssl_name api.internal.example` | Name used to verify the upstream certificate; name used for SNI when `proxy_ssl_server_name` is enabled. | **TLS** | Defaults based on `$proxy_host`. |
| `proxy_set_header Host api.internal.example` | Sets the HTTP `Host` header received by the upstream application. | **HTTP** | If not overridden, the Nginx proxy module typically uses `Host $proxy_host`. |

Two additional directives **cannot be omitted when discussing TLS verification**:

~~~nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
~~~

`proxy_ssl_verify` determines **whether to verify the upstream certificate**. In the HTTP proxy module, its default is **`off`**. `proxy_ssl_trusted_certificate` provides the CA certificates that Nginx uses to verify the upstream. If a multi-level intermediate chain needs to be verified, `proxy_ssl_verify_depth` and the actual chain must also be considered.

**Enabling `proxy_ssl_server_name on` does not automatically enable `proxy_ssl_verify on`.** SNI helps the backend choose the right certificate/virtual host; it does not by itself guarantee that the certificate is trusted.

### Mnemonic Formula

~~~text
proxy_ssl_server_name = whether to send the TLS SNI name?
proxy_ssl_name        = TLS name to verify and to send in SNI.
proxy_set_header Host = HTTP name that the backend/application will receive.

proxy_ssl_verify      = does Nginx actually verify the certificate?
proxy_ssl_trusted_certificate = which CA does Nginx trust during verification?
~~~

These are five **separate** questions. Changing only one field may change behavior at one layer, without automatically fixing errors at the other layers.

## 4. proxy_ssl_server_name: Enabling or Disabling TLS SNI?

### 4.1. When Does SNI Apply?

**Server Name Indication** is an extension in TLS ClientHello. It allows a TLS server to choose the appropriate certificate or TLS configuration when **multiple hostnames share the same IP address and port**.

For example, an Nginx backend serves both names:

~~~text
10.0.2.21:443
  ├─ api.internal.example     → certificate A
  └─ dashboard.internal.example → certificate B
~~~

When the Nginx reverse proxy connects to the backend over HTTPS, sending `SNI=api.internal.example` helps the backend present certificate A instead of the default certificate of that listener.

In Nginx HTTP proxy:

~~~nginx
proxy_ssl_server_name on;
~~~

enables sending the TLS name; the default is usually:

~~~nginx
proxy_ssl_server_name off;
~~~

### 4.2. What Happens If SNI Is Not Enabled?

The backend may still accept the TLS connection, but it will select a certificate based on the **default TLS server** or its own policy. If that certificate lacks a SAN for the name Nginx needs to verify, TLS verification may fail.

However, **missing SNI does not always cause an error**:

- If the backend has only one HTTPS virtual host and its default certificate matches the name, TLS can still succeed.
- If Nginx has `proxy_ssl_verify` turned off, the handshake may succeed even with a mismatched certificate name; that **does not mean the connection is identity-verified**.
- With some backends that do not use SNI to select a certificate, enabling SNI does not change the certificate returned.

**Conclusion:** enable SNI when the backend requires a specific hostname or when consistent configuration is desired, but inspect the actual certificate and enable identity verification as required by security policy.

### 4.3. SNI Is Not the HTTP Host

TLS ClientHello is processed **before** the HTTP request. A backend may select a certificate from SNI, then use the HTTP Host to select the virtual host/tenant/route.

~~~text
TLS SNI:  api.internal.example
HTTP Host: shop.example.com
~~~

This can be an intentional setup: the backend's TLS certificate is valid for the internal hostname, while the application routes based on the public hostname. However, if the backend only accepts `Host: api.internal.example`, it may return 404 or serve a different vhost.

Do not say "SNI is the value of the Host header", because these are **two fields from two different protocols**.

## 5. proxy_ssl_name: The Name Used in Upstream TLS

An explicit example:

~~~nginx
location /api/ {
    proxy_pass https://10.0.2.21:443;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_set_header Host api.internal.example;
}
~~~

Nginx opens a TCP connection to `10.0.2.21:443` while using `api.internal.example` in TLS SNI and to match the upstream certificate when verification is enabled. Having an IP as the TCP target does not require the certificate to carry an IP SAN if **the identity configured for verification is explicitly a DNS hostname**.

**Security note:** using a hostname for verification while connecting to a chosen IP still requires trusting that the IP belongs to a legitimate backend. Verification protects against a backend lacking a matching certificate signed by a trusted CA, while CA, DNS/routing, and egress controls are also required.

### 5.1. Default Value Is $proxy_host

The HTTP proxy module uses a default equivalent to:

~~~nginx
proxy_ssl_name $proxy_host;
~~~

`$proxy_host` reflects the upstream name/address taken from the `proxy_pass` configuration under Nginx semantics. Do not assume it is always a hostname inside the certificate's SAN.

For example:

~~~nginx
upstream api_pool {
    server 10.0.2.21:443;
    server 10.0.2.22:443;
}

location /api/ {
    proxy_pass https://api_pool;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

Here the name in `proxy_pass` is **`api_pool` — an upstream group name**, not the certificate hostname of `10.0.2.21` or `10.0.2.22`. If the backends both have certificates for `api.internal.example`, relying on the default name can produce a **hostname mismatch** or unexpected SNI.

Explicit configuration:

~~~nginx
location /api/ {
    proxy_pass https://api_pool;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host api.internal.example;
}
~~~

Now the **verified TLS name** no longer depends on the logical name `api_pool`. The requirement is that **every server in the pool** must be able to present a valid certificate for `api.internal.example`, or else separate pools / per-backend TLS name designs are needed.

### 5.2. proxy_ssl_name Affects Both Verification and SNI

These two scenarios are easy to overlook:

~~~nginx
# Sets the verification name, but does not send SNI.
proxy_ssl_name api.internal.example;
proxy_ssl_server_name off;
proxy_ssl_verify on;
~~~

Nginx still uses `api.internal.example` to **verify** the certificate when verification is enabled, yet **does not send SNI**. If the backend picks a non-matching default certificate, verification may fail.

~~~nginx
# Sends SNI with the specified name, but does not verify the certificate.
proxy_ssl_name api.internal.example;
proxy_ssl_server_name on;
proxy_ssl_verify off;
~~~

The backend may select the certificate with the right name based on SNI, yet Nginx **does not check upstream identity**. Never treat the second case as proof that mutual trust is established.

### 5.3. proxy_ssl_name Is a Hostname, Not a URL

Write:

~~~nginx
proxy_ssl_name api.internal.example;
~~~

Do not write:

~~~nginx
# Semantically wrong: this is not a URL for proxy_ssl_name.
proxy_ssl_name https://api.internal.example:443/path;
~~~

`proxy_ssl_name` expects a **DNS name suitable for TLS hostname verification and SNI**, not a scheme, path, or query string. The connection port belongs in `proxy_pass`/`upstream`; the HTTP path belongs in the request URI and application.

If a per-request name is needed, variables may be used, provided every value is **selected from a trusted hostname allowlist** and verified with a matching certificate. Never take an arbitrary URL sent by a client directly as a TLS name or backend destination.

## 6. proxy_set_header Host: The HTTP Name Forwarded to the Backend

An upstream HTTPS application may rely on the HTTP Host to:

- Select a website/tenant by virtual host.
- Generate `Location` redirects or absolute URLs.
- Validate origin, CSRF, cookie domain, or allowed hosts.
- Route the request to the right backend API.
- Emit logs/metrics by served hostname.

The directive:

~~~nginx
proxy_set_header Host api.internal.example;
~~~

makes the upstream receive an HTTP Host such as `api.internal.example`. It does **not**:

- Send TLS SNI in place of `proxy_ssl_server_name`.
- Enable TLS certificate verification.
- Change the IP address Nginx connects to.
- Make a certificate missing a SAN suddenly valid.
- Alter the HTTP Host of the request the client originally sent to Nginx.

### 6.1. The Default Host Is Not Necessarily the Client Host

Under the HTTP proxy module's default configuration, the Host sent upstream usually corresponds to:

~~~nginx
proxy_set_header Host $proxy_host;
~~~

With `proxy_pass https://api_pool;`, `$proxy_host` corresponds to the specified upstream name, **not necessarily** `shop.example.com` from the client. If the backend needs the public hostname, it must be explicitly configured.

Comparison:

| Configuration | HTTP Host seen by backend | When appropriate |
| --- | --- | --- |
| `proxy_set_header Host $proxy_host;` | Host derived from the `proxy_pass` target per Nginx mechanics. | Backend accepts the corresponding upstream hostname. |
| `proxy_set_header Host $host;` | Host resolved by Nginx from the request/virtual host. | Backend serves the application under the public hostname. |
| `proxy_set_header Host $http_host;` | Inbound Host value nearly verbatim, possibly including port. | Only when appropriate trust/normalization controls are verified. |
| `proxy_set_header Host api.internal.example;` | Fixed internal Host. | Backend requires a specific internal HTTP virtual host. |

**Recommendation:** do not choose `$http_host` merely to "preserve it as-is" while skipping Host validation. It is client-influenced input, may include a port, and can affect backend routing, redirects, or security policy.

### 6.2. Same SNI, Two Different HTTP Hosts

Suppose the backend certificate has SAN `DNS:api.internal.example`:

~~~nginx
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;
proxy_ssl_verify on;
~~~

You can still choose either:

~~~nginx
# Backend validates against the internal host:
proxy_set_header Host api.internal.example;
~~~

or:

~~~nginx
# Backend keeps the public hostname:
proxy_set_header Host $host;
~~~

Both can establish a **valid TLS handshake**, yet the application may return different responses based on the HTTP Host. A request through Nginx returning 404 with no upstream TLS error is usually a signal to check the Host/URI/application route, rather than immediately changing `proxy_ssl_name`.

## 7. Matrix of SNI, Verification Name, and Host

Suppose the backend at `10.0.2.21:443` has two TLS virtual hosts:

~~~text
SNI=api.internal.example      → certificate api.internal.example
SNI=default.internal.example  → certificate default.internal.example
No SNI                        → certificate default.internal.example
~~~

Nginx wants to verify a certificate for `api.internal.example`, trusts the CA, and has `proxy_ssl_verify on`. Under a backend that selects certificates as shown:

| `proxy_ssl_server_name` | `proxy_ssl_name` | HTTP Host | Outcome to watch for |
| --- | --- | --- | --- |
| `on` | `api.internal.example` | `api.internal.example` | TLS can be valid, HTTP routes to internal host. |
| `on` | `api.internal.example` | `shop.example.com` | TLS can still be valid; HTTP routing/redirect depends on app. |
| `off` | `api.internal.example` | `api.internal.example` | Backend may return the default cert, causing a hostname mismatch. |
| `on` | `wrong.internal.example` | `api.internal.example` | Different SNI, wrong cert selected or verify name mismatch. |
| `on` | `api.internal.example` | `api.internal.example`, but `proxy_ssl_verify off` | SNI sent, **no identity verification**. |
| `on` | default name `api_pool` | `api.internal.example` | Certificate may lack SAN `api_pool`; risk of 502 on verify. |

The table **does not assert that every backend behaves identically**. Some backends use one certificate with multiple SANs, or do not select vhosts by SNI/Host; this is a matrix to **isolate the three variables during testing**, not a conclusion drawn solely by reading syntax.

### Testing Rules

1. Test TLS in isolation using `openssl s_client -servername ...` against the exact backend.
2. Check the certificate chain and hostname with `-verify_hostname`, `-verify_return_error`, and a trusted CA.
3. Check HTTP Host using a client sending a request after TLS, or check backend logs/echoed Host values.
4. Only then test the outcome when the request passes through the Nginx reverse proxy.
5. Cross-check the Nginx error log to distinguish TLS verify failures from valid HTTP 404/503 responses.

## 8. Sample Secure Configuration: Public Hostname Differs from Backend TLS Hostname

This illustrates a configuration for an API behind Nginx:

~~~nginx
upstream order_api_tls {
    server 10.0.2.21:443;
    server 10.0.2.22:443;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    # Client → Nginx TLS.
    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;

    location /api/ {
        proxy_pass https://order_api_tls;

        # Nginx → upstream TLS.
        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
        proxy_ssl_verify_depth 2;

        # HTTP to the backend application.
        proxy_set_header Host api.internal.example;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
~~~

**Assumptions to verify before production use:**

- Both backends `10.0.2.21:443` and `10.0.2.22:443` exist, are reachable from Nginx, and actually serve HTTPS.
- Both hold certificates containing a matching SAN for `api.internal.example`, signed by a CA in `internal-ca.pem` or a CA chain trusted by that file.
- Public `ssl_certificate`/`ssl_certificate_key` form a valid pair for `shop.example.com`.
- The backend understands `Host: api.internal.example`. If the application needs `shop.example.com`, change Host intentionally and test redirects/cookies/CORS.
- `proxy_pass https://order_api_tls;` has no URI component. For unrewritten requests, the backend normally receives the original path such as `/api/orders/42`. If the API needs the `/api/` prefix stripped, design explicit URI mapping rather than tweaking Host/SNI to fix routing.
- `X-Forwarded-For` from clients must not be trusted by default; if behind a CDN/LB, configure Real IP and trust chains per your infrastructure.

### Checking From Another Angle

You can configure an upstream using a DNS hostname directly:

~~~nginx
location /api/ {
    proxy_pass https://api.internal.example;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    proxy_set_header Host api.internal.example;
}
~~~

For ordinary static configurations, Nginx can use the hostname in `proxy_pass` as the default SSL name, yet **explicitly declaring `proxy_ssl_name api.internal.example;` remains helpful** when auditing TLS identity or switching to a named upstream or dynamic target.

## 9. Multiple Backends, Each With Its Own Certificate: Is One Verify Name Enough?

An upstream pool has:

~~~nginx
upstream api_pool {
    server api-a.internal.example:443;
    server api-b.internal.example:443;
}
~~~

Suppose:

- Server A only has certificate `DNS:api-a.internal.example`.
- Server B only has certificate `DNS:api-b.internal.example`.
- Neither certificate carries a shared SAN `api.internal.example`.

If configured with:

~~~nginx
proxy_ssl_name api.internal.example;
proxy_ssl_verify on;
~~~

verification will fail if the selected peer's certificate **does not cover** that shared name. Nginx does not magically swap `proxy_ssl_name` per upstream member merely because the pool has multiple `server` lines.

### Design Options

1. **A shared TLS service identity:** issue certificates covering `api.internal.example` to all backends that Nginx may select, paired with appropriate CA/secrets policies. This is the simplest option if every node is authorized to represent the same service.
2. **Separate pools or separate locations:** each group/route has a `proxy_ssl_name` matching its certificate, combined with intentional routing and failover.
3. **Select a TLS hostname via an allowlist:** use `map`/variables alongside a corresponding backend selection mechanism, without constructing hostnames from uncontrolled request data.
4. **Redesign certificate/node identity management:** if policy mandates per-node certificates, choose a connection/technology pattern capable of verifying each selected peer, rather than assuming a single static name can validate distinct per-node certificates.

**The workaround "turn off `proxy_ssl_verify` so the pool works" is not recommended.** It hides TLS identity inconsistencies and weakens assurances about which backend is actually reached.

### When Backends Do Not Serve the Same HTTP Hostname

Even with a shared certificate, backend A and B may still differ in HTTP virtual host configuration. TLS success does not prove that `Host`, URI, cookies, or service version are compatible. Verify responses and logs on **every node** during rollout.

## 10. When proxy_pass Contains Variables: DNS, SNI, and Host Must All Be Designed

An example safer than taking the upstream URL directly from a query parameter:

~~~nginx
# In the http context:
map $host $backend_host {
    default          "";
    app.example.com  app.internal.example;
    api.example.com  api.internal.example;
}
~~~

In the server block handling those allowed hostnames:

~~~nginx
server {
    listen 8080;
    server_name app.example.com api.example.com;

    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    if ($backend_host = "") {
        return 421;
    }

    location / {
        proxy_pass https://$backend_host$request_uri;

        proxy_ssl_server_name on;
        proxy_ssl_name $backend_host;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

        proxy_set_header Host $backend_host;
    }
}
~~~

This is an **illustrative example**. DNS `10.0.0.53` is only a placeholder IP and must be replaced with your actual internal resolver; certificates for each hostname in the allowlist must be valid against the configured CA. `if` in this example is used **only for `return` at server context**, not for complex rewrite logic.

This configuration keeps the relationships clear:

~~~text
Client Host (already allowlisted)
       ↓ map
$backend_host = approved backend name
       ├─ proxy_pass https://...  → name to resolve via DNS and connect to
       ├─ proxy_ssl_name         → TLS SNI/verification name
       └─ proxy_set_header Host  → HTTP name received by backend
~~~

If the goal is to keep the **public HTTP Host** instead of the internal host, change **only** the Host line:

~~~nginx
proxy_set_header Host $host;
~~~

That **does not change `proxy_ssl_name`**: the TLS name remains the backend identity verified by Nginx.

### Pitfalls With Dynamic proxy_pass

- When `proxy_pass` uses variables producing a runtime DNS hostname that does not match a named upstream, Nginx usually requires a `resolver`. Missing `resolver` can cause runtime 502 errors even though `nginx -t` succeeds.
- URI mapping when `proxy_pass` contains variables **differs** from the automatic prefix replacement of a static `proxy_pass` with a URI path. `$request_uri` preserves the original URI, whereas `$uri$is_args$args` reflects the current URI/query after rewrites.
- Never use `proxy_pass $arg_url;` or `proxy_pass https://$http_host;` on a public endpoint: this can create SSRF/open proxy vulnerabilities.
- Protect egress networking, DNS, and hostname ownership. Even an allowlisted host whose DNS resolves to an unexpected IP remains risky if certificates/trust/network paths are uncontrolled.
- When selecting tenant/host from the request, HTTP Host also affects cache keys, redirects, cookie domains, and authorization. Distinct SNI/Host combinations must be thoroughly tested.

## 11. Upstream TLS Verification: Requirements to Avoid Trusting the Wrong Machine

An upstream TLS configuration with identity guarantees needs at minimum:

~~~nginx
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;

proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
proxy_ssl_verify_depth 2;
~~~

### 11.1. What Is the Trusted Certificate File?

`proxy_ssl_trusted_certificate` points to a file containing CA certificates used by Nginx as trust anchors when verifying the upstream chain. This file is **not the backend's private key** and is not the same as `ssl_certificate` that Nginx serves to browsers.

If the backend certificate is issued by a private CA:

~~~text
Lab/Company Root CA (trusted by Nginx)
          ↓
Intermediate CA (when present)
          ↓
Backend leaf certificate
    SAN: api.internal.example
~~~

Nginx acting as TLS client needs sufficient CA information/bundle and an appropriate verification depth. The backend should send the leaf + needed intermediate(s) as a standard chain. The Root CA is normally the trust anchor already present in the trusted file; simply sending a root over TLS does not make clients trust it automatically.

### 11.2. proxy_ssl_verify_depth

`proxy_ssl_verify_depth` limits the certificate chain depth verified. When the chain has one or more intermediates, the default value may not fit; for example:

~~~nginx
proxy_ssl_verify_depth 2;
~~~

The value should match the real CA hierarchy rather than being raised arbitrarily or treated as a fix for a wrong certificate or untrusted CA.

### 11.3. Encrypted TLS Does Not Automatically Mean Authenticated

Compare:

~~~nginx
# Encrypts the upstream hop without checking peer identity.
proxy_pass https://api.internal.example;
proxy_ssl_verify off;
~~~

with:

~~~nginx
# Encrypts and requires identity verification.
proxy_pass https://api.internal.example;
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
~~~

The TLS connection in the first snippet may encrypt traffic, yet without certificate verification Nginx lacks a critical guarantee that it is talking to the intended service. The second snippet enforces chain and hostname verification as configured.

**Never use `proxy_ssl_verify off` as a long-term operational workaround to bypass SNI/CA/hostname errors.** Fix the root cause directly, such as a missing certificate SAN, wrong trust file, wrong backend default cert, or inconsistent upstream pool configuration.

## 12. Self-Contained Lab: Two TLS Virtual Hosts on One IP, One Reverse Proxy in Front

This lab lets you **observe firsthand** the difference between SNI, verify name, and HTTP Host:

- One Nginx instance listening on `127.0.0.1:18080` as an **HTTP reverse proxy frontend**.
- Two backend HTTPS virtual hosts sharing **the same address/port `127.0.0.1:18443`**.
- The default TLS backend has a certificate for `default.backend.lab.test`.
- The API TLS backend has a separate certificate for `api.backend.lab.test`.
- A self-signed lab CA **trusted only in the test environment**.
- Frontend routes vary `proxy_ssl_server_name`, `proxy_ssl_name`, and `proxy_set_header Host` for comparison.

The goal is not public frontend HTTPS, but isolating **Nginx → upstream TLS**. Adding HTTPS on the frontend would introduce an unnecessary extra client → Nginx TLS handshake for this experiment.

**Prerequisites:** Nginx, OpenSSL, and curl installed on the test machine; ports 18080/18443 available; permission to create lab files and edit Nginx on the lab machine. Commands are provided for **hands-on learner execution**, without creating extra files inside the lesson workspace.

### 12.1. Create a Private CA Strictly for the Lab

In an isolated lab directory:

~~~bash
mkdir -p nginx-sni-lab
cd nginx-sni-lab

# Lab Root CA: never add to a production system trust store.
openssl req -x509 -newkey rsa:3072 -nodes \
  -keyout lab-ca.key -out lab-ca.crt -days 7 -sha256 \
  -subj "/CN=Nginx SNI Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

chmod 600 lab-ca.key
~~~

This command requires OpenSSL support for `-addext`; on older versions, use an equivalent OpenSSL config file. The Root CA private key `lab-ca.key` is strictly for **signing lab test certificates**—do not copy it into Nginx directories.

### 12.2. Create the API Backend Certificate

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout api.key -out api.csr \
  -subj "/CN=api.backend.lab.test"

chmod 600 api.key
~~~

Create `api.ext` in the lab directory:

~~~ini
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:api.backend.lab.test
~~~

Sign the certificate:

~~~bash
openssl x509 -req -in api.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out api.crt -days 3 -sha256 -extfile api.ext
~~~

Certificate `api.crt` has a SAN for `api.backend.lab.test`. The Subject CN is illustrative; **SAN is the decisive factor in modern hostname verification**.

### 12.3. Create a Default Backend Certificate With a Different Name

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout default.key -out default.csr \
  -subj "/CN=default.backend.lab.test"

chmod 600 default.key
~~~

Create `default.ext`:

~~~ini
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:default.backend.lab.test
~~~

Sign with the same CA:

~~~bash
openssl x509 -req -in default.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAserial lab-ca.srl \
  -out default.crt -days 3 -sha256 -extfile default.ext
~~~

Having **two certificates with different SANs** is necessary so the lab reveals backend certificate selection by SNI.

### 12.4. Inspect Both Leaf Certificates and Key Pairs

~~~bash
openssl x509 -in api.crt -noout -subject -issuer -dates \
  -ext subjectAltName

openssl x509 -in default.crt -noout -subject -issuer -dates \
  -ext subjectAltName
~~~

Verify chain and hostname:

~~~bash
openssl verify -CAfile lab-ca.crt -purpose sslserver \
  -verify_hostname api.backend.lab.test api.crt

openssl verify -CAfile lab-ca.crt -purpose sslserver \
  -verify_hostname default.backend.lab.test default.crt
~~~

Both individual checks should succeed if certificate generation was correct. Test a wrong name to observe the failure:

~~~bash
openssl verify -CAfile lab-ca.crt -purpose sslserver \
  -verify_hostname wrong.backend.lab.test api.crt
~~~

Expect a **hostname mismatch**, even though certificate `api.crt` is validly signed by the lab CA.

Check key matching by comparing the SHA-256 hashes of the public keys derived from the leaf cert and private key:

~~~bash
openssl x509 -in api.crt -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in api.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Both hashes must match. Never print or write private keys into logs.

### 12.5. Install Certificates Where Nginx Can Read Them

Example for an Nginx master running with appropriate permissions on Linux:

~~~bash
sudo install -d -m 755 /etc/nginx/tls-lab

sudo install -o root -g root -m 644 lab-ca.crt \
  /etc/nginx/tls-lab/ca.crt
sudo install -o root -g root -m 644 api.crt \
  /etc/nginx/tls-lab/api.crt
sudo install -o root -g root -m 644 default.crt \
  /etc/nginx/tls-lab/default.crt

sudo install -o root -g root -m 600 api.key \
  /etc/nginx/tls-lab/api.key
sudo install -o root -g root -m 600 default.key \
  /etc/nginx/tls-lab/default.key
~~~

Do not copy `lab-ca.key` into Nginx. The CA private key belongs in separate administrative storage, and the root CA `ca.crt` is a **public certificate** used as the trust anchor for the Nginx frontend.

### 12.6. Nginx Backend: Two HTTPS Virtual Hosts on the Same Socket

Place the following blocks in a file included by `http`, for example a lab file under `conf.d` if the main configuration includes `conf.d/*.conf`:

~~~nginx
# Default TLS backend when no matching SNI is provided.
server {
    listen 127.0.0.1:18443 ssl default_server;
    server_name default.backend.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/default.crt;
    ssl_certificate_key /etc/nginx/tls-lab/default.key;

    location / {
        default_type text/plain;
        return 200 "backend=default sni=$ssl_server_name host=$host uri=$request_uri\n";
    }
}

# TLS backend for the API hostname.
server {
    listen 127.0.0.1:18443 ssl;
    server_name api.backend.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/api.crt;
    ssl_certificate_key /etc/nginx/tls-lab/api.key;

    location / {
        default_type text/plain;
        return 200 "backend=api sni=$ssl_server_name host=$host uri=$request_uri\n";
    }
}
~~~

`$ssl_server_name` on the backend reflects the hostname sent by the TLS client in SNI, if present. `$host` reflects the HTTP Host resolved by the backend Nginx. Including both fields in the body lets learners observe **SNI and Host differing**.

**Note:** certificate selection happens during the TLS handshake based on SNI/default, whereas HTTP virtual server selection can be influenced by the HTTP Host/request. Therefore, when intentionally sending a Host that differs from SNI, inspect both the certificate presented to `openssl s_client` and the body/route returned by the backend; never assume one completely dictates the other.

### 12.7. Nginx Frontend: Four Upstream TLS Test Routes

Define the upstream group and frontend server inside the same `http` context:

~~~nginx
log_format sni_upstream_lab
    'host=$host path="$request_uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time"';

upstream sni_lab_pool {
    server 127.0.0.1:18443;
}

server {
    listen 127.0.0.1:18080;
    server_name front.lab.test;

    access_log /var/log/nginx/sni-lab-access.log sni_upstream_lab;
    error_log  /var/log/nginx/sni-lab-error.log warn;

    # A: Correct SNI, correct verify, correct internal HTTP Host.
    location /good/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name api.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.backend.lab.test;
    }

    # B: TLS still uses the API name, but HTTP Host is public.
    location /public-host/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name api.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host $host;
    }

    # C: Do not send SNI, yet still verify against the API name.
    location /no-sni/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name off;
        proxy_ssl_name api.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.backend.lab.test;
    }

    # D: Send a wrong TLS name, keep HTTP Host unchanged.
    location /wrong-name/ {
        proxy_pass https://sni_lab_pool;

        proxy_ssl_server_name on;
        proxy_ssl_name wrong.backend.lab.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/ca.crt;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.backend.lab.test;
    }

    location = /health-front {
        default_type text/plain;
        return 200 "nginx-frontend-ok\n";
    }
}
~~~

The configuration deliberately uses **`proxy_pass https://sni_lab_pool;`** to clarify: `sni_lab_pool` is the **upstream group** name, whereas `api.backend.lab.test` is the **TLS name to verify**.

Each location uses `proxy_pass` without a URI part so the backend receives the original request path in non-rewritten requests. That avoids introducing URI-prefix replacement as a confounding variable in the SNI/Host test.

### 12.8. Validate and Reload the Configuration

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Only reload when `nginx -t` succeeds.** For Nginx containers or non-systemd environments, use the corresponding Nginx management mechanism.

Expected listeners: `127.0.0.1:18080` and `127.0.0.1:18443`. If a port is already in use, adjust the port and **update every reference across the lab**. Do not expose demo frontends/backends on unprotected public ports.

### 12.9. Control Baseline: Direct HTTPS Connection to the Backend With Matching SNI

In the directory containing `lab-ca.crt`:

~~~bash
curl -i --cacert lab-ca.crt \
  --resolve api.backend.lab.test:18443:127.0.0.1 \
  https://api.backend.lab.test:18443/test
~~~

Expect the certificate to be verified and the Nginx backend to return HTTP 200 with a body like:

~~~text
backend=api sni=api.backend.lab.test host=api.backend.lab.test uri=/test
~~~

Test the default SNI/certificate:

~~~bash
curl -i --cacert lab-ca.crt \
  --resolve default.backend.lab.test:18443:127.0.0.1 \
  https://default.backend.lab.test:18443/test
~~~

Expect the default certificate to be valid for `default.backend.lab.test` and the response to come from the default backend vhost.

### 12.10. Inspect the SNI-Selected Certificate With OpenSSL

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.backend.lab.test \
  -CAfile lab-ca.crt \
  -verify_hostname api.backend.lab.test \
  -verify_return_error \
  </dev/null
~~~

To view the presented leaf certificate:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.backend.lab.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -ext subjectAltName
~~~

Test omitting SNI, strictly inside the lab:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -noservername \
  -CAfile lab-ca.crt \
  -verify_hostname api.backend.lab.test \
  -verify_return_error \
  </dev/null
~~~

Because the default backend uses a certificate **valid only for `default.backend.lab.test`**, verifying against `api.backend.lab.test` without SNI is expected to fail with a hostname mismatch.

`-noservername` requires an OpenSSL version that supports it; otherwise use a client that genuinely sends no SNI and inspect `ClientHello`/certificate. Do not draw conclusions solely from omitting `-servername` across arbitrary tools/versions if the tool auto-populates SNI from another parameter.

### 12.11. Route A: SNI, Verify Name, and HTTP Host All Correct

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/good/orders/42
~~~

Expected result is HTTP 200 with a body containing:

~~~text
sni=api.backend.lab.test host=api.backend.lab.test
~~~

The backend reports URI `/good/orders/42` because the configuration does not replace prefixes. `$upstream_addr` in the frontend log is `127.0.0.1:18443`.

**Significance:** the proxy sends the proper TLS SNI so the backend picks the API certificate, verifies the name via the lab CA, and forwards the internal HTTP Host to the application.

### 12.12. Route B: Correct SNI, Public HTTP Host

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/public-host/orders/42
~~~

Upstream TLS still uses SNI and verify name `api.backend.lab.test`, while **the HTTP Host sent by Nginx is `front.lab.test`**. The response may differ from route A because the backend virtual host may select a server block by Host. Seeing the default vhost or 404 demonstrates **the TLS certificate succeeded while HTTP routing did not match**.

Inspect the body to confirm that `sni=...` and `host=...` can differ. Never alter certificates just because an HTTP route behaves differently than expected.

### 12.13. Route C: SNI Disabled While Still Verifying the API Hostname

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/no-sni/orders/42
~~~

In this two-certificate lab design, the backend selects the default certificate when SNI is absent. Nginx still expects a certificate valid for `api.backend.lab.test`, so the request typically returns **502 Bad Gateway** due to a **hostname verification failure** on the Nginx → upstream hop.

This proves: **`proxy_ssl_name` can still determine the verify name even when `proxy_ssl_server_name off`**; omitting SNI causes the backend to present a different certificate.

### 12.14. Route D: Wrong TLS Name Despite Correct Backend Host Header

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/wrong-name/orders/42
~~~

Nginx uses `wrong.backend.lab.test` as the verify/SNI name. Neither backend certificate carries that SAN. Therefore, with verify enabled, the request is expected to return **502** because the certificate does not match the expected TLS identity.

**This cannot be fixed by `proxy_set_header Host api.backend.lab.test;`.** The HTTP Host header is sent **after** the TLS handshake, whereas certificate verification has already failed.

### 12.15. Correlating Logs and Cleanup

~~~bash
sudo tail -n 70 /var/log/nginx/sni-lab-access.log
sudo tail -n 70 /var/log/nginx/sni-lab-error.log
~~~

Types of upstream TLS error messages that may appear:

~~~text
upstream SSL certificate does not match "api.backend.lab.test"
SSL_do_handshake() failed ...
upstream SSL certificate verify error ...
~~~

These are only **illustrative message patterns**, not guaranteed verbatim across every OpenSSL/Nginx version. Distinguish certificate mismatch, CA verify errors, and TLS handshake protocol errors using full log lines.

After the lab, remove the test configuration and certificates/keys according to system procedures, and run `nginx -t` before reloading. **Never install the lab CA as a production root trust**; do not leave lab ports open to the Internet.

## 13. Reading Logs: TLS Failures Have No Valid Backend HTTP Status Yet

When Nginx cannot verify the upstream certificate, the backend may **never receive an HTTP request**. The client may receive 502 from Nginx while the backend access log has no matching request.

A useful log format in `http`:

~~~nginx
log_format tls_upstream_debug
    'host="$host" request="$request" '
    'client_status=$status upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'upstream_time="$upstream_response_time"';

server {
    listen 127.0.0.1:8080;
    server_name debug.lab.test;

    access_log /var/log/nginx/tls-upstream-debug.log tls_upstream_debug;
    error_log /var/log/nginx/tls-upstream-error.log info;

    location / {
        proxy_pass https://api_tls_pool;
    }
}
~~~

This logging snippet is an **illustrative sample**; `upstream api_tls_pool` and complete TLS verify/name settings must be declared in actual use. Do not take a snippet lacking trust/verify settings verbatim as a production HTTPS configuration.

| Field | Information provided | Limitations |
| --- | --- | --- |
| `$status` | Status Nginx records toward the client. | 502 can be generated by Nginx, not necessarily returned by the backend. |
| `$upstream_addr` | Upstream IP:port contacted. | Does not directly display TLS SNI. |
| `$upstream_status` | Status of upstream attempts, if any. | On TLS handshake/verify failures, do not infer from a single value that the backend returned an HTTP status line. |
| `$upstream_connect_time` | Time to establish the upstream connection. | A successful TCP connection does not prove TLS verification succeeded. |
| `$upstream_header_time` | Time to receive headers, if any. | Headers may be absent when TLS fails. |
| `$upstream_response_time` | Upstream request handling time per module. | May span multiple phases/retries; not solely API processing time. |
| Error log | Specific errors on handshake, verify, certificate name, CA, and socket. | Must be correlated with the exact request/instance/timestamp. |

If a request retries across multiple upstreams, `$upstream_addr` and `$upstream_status` may contain multiple entries. A TLS failure can happen on one node while another node later succeeds; inspect the full attempt sequence.

### Which Nginx Variable Measures SNI Sent to Upstream?

Variables like `$ssl_server_name` inside an Nginx HTTP server normally reflect **the SNI Nginx received from the client on the client → Nginx hop**, not the name Nginx sent to the backend. Do not log `$ssl_server_name` on the frontend and conclude it is the upstream SNI.

To verify upstream SNI, inspect:

1. The effective `proxy_ssl_name`/`proxy_ssl_server_name` values in the running configuration;
2. Logs or echoed `$ssl_server_name` **on the backend TLS server**;
3. The certificate/backend vhost selected when testing independently with `openssl s_client`;
4. Verify results and the frontend Nginx error log.

This is especially important when the frontend accepts HTTPS for `shop.example.com` while sending upstream SNI `api.internal.example` — the two values **are allowed to differ**.

## 14. HTTP Host, Redirects, Cookies, and Application Constraints

Even when upstream TLS is verified successfully, changing the HTTP Host can affect many behaviors.

### 14.1. Redirects and Absolute URLs

If the backend receives:

~~~http
Host: api.internal.example
~~~

it may respond with:

~~~http
HTTP/1.1 302 Found
Location: https://api.internal.example/login
~~~

A public client using `https://shop.example.com` may not be able to reach the internal address. Solutions should prefer teaching the backend its **public base URL** via a trusted configuration, or having Nginx apply explicit `Location` rewrite rules via an appropriate `proxy_redirect`.

Do not change `proxy_ssl_name` to `shop.example.com` just to make the backend generate public redirects if the upstream certificate does not cover that name. **The TLS name is an identity protecting the connection, not a tool for constructing public URLs.**

### 14.2. Cookies, CORS, and Tenant Routing

HTTP Host can influence `Set-Cookie: Domain=...`, CORS allowed origins, session routing, or multi-tenant logic. When configuring `proxy_set_header Host $host`, enforce a policy accepting only valid client Hosts to prevent host header injection or misrouting tenants.

A sound model separates:

~~~text
TLS upstream identity: api.internal.example
HTTP public hostname: shop.example.com
Authorized tenant identity: from verified session/token
~~~

Never treat Host alone as proof of tenant identity or data access rights.

### 14.3. X-Forwarded-Proto and Scheme

If the client uses HTTPS to Nginx and Nginx proxies HTTPS to the backend, `$scheme` in the HTTP frontend is normally `https`. If the client uses HTTP to Nginx and Nginx proxies HTTPS to the backend, the client request's `$scheme` remains `http`. That matters if the backend builds public redirects.

If Nginx sits behind a TLS-terminating LB/CDN, Nginx's `$scheme` may be `http` even though the public client used HTTPS. In that case, use a scheme-detection policy from **trusted** proxies; never trust an arbitrary client-supplied `X-Forwarded-Proto` header.

## 15. Impact on WebSocket, SSE, gRPC, and Caching

### 15.1. WebSocket Over an HTTPS Upstream

If a backend uses WebSocket over TLS, Nginx still needs the right TLS SNI and HTTP Host before the upgrade request:

~~~nginx
location /ws/ {
    proxy_pass https://api.internal.example;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_http_version 1.1;
    proxy_set_header Host api.internal.example;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 1h;
}
~~~

This is a **simplified illustrative snippet for a WebSocket-only route**, not a complete configuration handling both HTTP and WebSocket on one location; if both must be supported, use `map $http_upgrade $connection_upgrade` in the `http` context to shape the Connection header. TLS verification failure before the HTTP handshake will prevent WebSocket establishment even when `Upgrade` is configured properly.

### 15.2. SSE Does Not Require HTTP Upgrade

SSE is a standard `text/event-stream` response. SSE concerns like `proxy_buffering`, heartbeats, and `proxy_read_timeout` belong to a **different layer** than SNI/Host, though unverified upstream TLS will prevent SSE **from starting**. Do not add `Upgrade: websocket` just to fix an SSE TLS failure.

### 15.3. gRPC Uses grpc_pass, Not proxy_pass

gRPC over HTTP/2/TLS has its own directives and mechanics such as `grpc_pass`, `grpc_ssl_server_name`, and `grpc_ssl_name` (depending on module/version). **Do not copy `proxy_ssl_*` verbatim into a `grpc_pass` location and assume they apply identically to HTTP proxy.** Separating SNI, TLS verification, and HTTP/2 `:authority` still holds conceptually, while exact syntax must match the running gRPC module.

### 15.4. Cache Key and Host

A cache key based solely on URI can mix responses across multiple hostnames/tenants. Changing `proxy_set_header Host` can cause the backend to return different data; inspect `proxy_cache_key`, cache policy, Authorization/cookies, and `$upstream_cache_status`. Selecting SNI/Host does not by itself isolate caches safely for private user data.

## 16. Security When Accepting Dynamic SNI/Host and Hostnames

**Never let clients decide the upstream hostname/TLS target** by direct interpolation:

~~~nginx
# Unsafe on a public reverse proxy.
proxy_pass https://$arg_target;
proxy_ssl_name $arg_target;
proxy_set_header Host $arg_target;
~~~

Clients could force Nginx to contact internal networks or disallowed hostnames (**SSRF/open proxy**), while also subverting Host logic or caching. Even with `proxy_ssl_verify on`, an attacker-controlled hostname can hold a **valid certificate for that hostname**, so verification **does not turn an arbitrary backend into an authorized backend**.

Safe design requires:

1. **Allowlist** hostnames/ports/schemes; never use client-supplied URLs as arbitrary network destinations.
2. **Scoped CA trust** per policy; private CAs should issue certificates only to authorized backends.
3. **Block egress** to networks/ports outside valid upstreams wherever SSRF risk exists.
4. **Verify SAN/CA** for every selected backend.
5. **Accept only valid HTTP Hosts** and never use Host as a user authentication factor.
6. **Protect private keys** of both backends and the Nginx TLS frontend, and enforce rotation.
7. **Monitor DNS changes** and resolved upstream IPs when using dynamic hostnames.
8. **Test multiple nodes** during failover so no backend ends up skipping TLS verification due to differing certificate configuration.

### TLS SNI Does Not Encrypt Hostnames Under All Conditions

In many standard TLS connections, the SNI name is observable in ClientHello network metadata. Do not treat `proxy_ssl_name` as a way to hide backend hostnames from the network. Mechanisms such as ECH, where supported, have their own scope and prerequisites; they are not automatically enabled merely by using TLS or Nginx HTTPS proxying.

## 17. Symptom-Based Diagnosis: Fixing the Right Layer

| Symptom | Primary suspect | Verification step |
| --- | --- | --- |
| 502, log states `upstream SSL certificate does not match ...` | `proxy_ssl_name` differs from the SAN in the backend-presented certificate. | Check verify name, SAN, and certificate using the exact SNI. |
| 502 with `proxy_ssl_verify on`, works when verify is off | Certificate hostname/CA/chain issue; disabling verify merely hides the fault. | Run `openssl s_client` with the right CA; inspect exact error log. |
| 502 only when using named upstream `api_pool` | Default `$proxy_host` is the pool name, not the backend's TLS identity. | Set `proxy_ssl_name` explicitly and check all peers. |
| 502 on only one backend under round robin | Certificate/CA/SNI or HTTPS port of one peer differs from the rest. | Log `$upstream_addr`, test each peer with SNI/cert. |
| No SNI yet TLS still connects | Backend uses a matching default cert or verification is disabled. | Read default certificate, enable verify, and validate name. |
| TLS handshake succeeds yet HTTP 404 | Backend routes by HTTP Host/URI or application lacks the endpoint. | Log Host on backend, echo URI, check virtual host. |
| Backend redirects to an internal hostname | HTTP Host or public base URL is misaligned. | Check `Location`, Host, `proxy_redirect`/backend config. |
| Only public clients hit cert mismatch | Client → Nginx/CDN TLS has the wrong certificate, not necessarily upstream. | Inspect SNI/hostname at each TLS termination point. |
| Nginx logs `no resolver defined to resolve ...` | `proxy_pass` has a variable hostname without a runtime DNS resolver. | Check `resolver`, actual DNS, and upstream type. |
| Nginx fails to connect to upstream IP | Firewall, port, container namespace, backend refused/timeout. | Test network from Nginx, inspect `$upstream_addr`. |
| IP-based test reports mismatch | Client used IP while certificate has a DNS SAN. | Keep URL hostname, use `curl --resolve` or `openssl -servername`. |
| Frontend `$ssl_server_name` log mismatches upstream | That variable records SNI **sent by client to Nginx**, not SNI sent to backend. | Observe `$ssl_server_name` on backend TLS or check config. |
| Changing Host breaks cache/tenant | Cache key/application partitions data by Host. | Audit cache policy, allowed hosts, session, auth. |
| Old error persists after reload | Wrong Nginx instance/included file, reload failed, other node unchanged. | `nginx -T`, service logs, inspect each IP/peer. |

### Do Not Lump 502 and 404 Into "SSL Error"

An upstream certificate verification error normally happens **before any HTTP response** arrives from the backend. Nginx may generate 502. HTTP 404 is a valid response from the backend application/web server after HTTP is processed.

If the backend itself returns a **valid 502** because its own downstream dependency failed, the Nginx frontend may pass that status back to the client. Looking only at `$status=502` does not identify the fault source; combine `$upstream_status` and the error log.

## 18. Upstream TLS Deployment and Verification Workflow

~~~mermaid
flowchart TD
    A["Identify backend IP, DNS,\nupstream group, and cert SANs"] --> B["Choose proxy_ssl_name\nfor every peer"]
    B --> C["Enable SNI if backend needs it"]
    C --> D["Enable verify, CA trust,\nand appropriate verify depth"]
    D --> E["Set HTTP Host per\napplication contract"]
    E --> F["nginx -t"]
    F --> G{"Config valid?"}
    G -->|"No"| H["Fix syntax/files/keys"]
    H --> F
    G -->|"Yes"| I["Reload in test environment"]
    I --> J["curl through frontend +\nopenssl s_client to backend"]
    J --> K{"Both TLS and HTTP\nroute correct?"}
    K -->|"No"| L["Isolate DNS, TCP,\nTLS SNI/verify, HTTP Host/URI"]
    L --> H
    K -->|"Yes"| M["Test every peer and\nroll out with monitoring"]
~~~

### Configuration Change Checklist

1. Identify the public hostname and certificate for **client → Nginx**; do not mix them with backend hostnames.
2. Identify whether `proxy_pass` uses an IP literal, static hostname, `upstream` name, or variable-based dynamic hostname.
3. Inspect the SANs of **every backend certificate** that could be selected.
4. Set `proxy_ssl_name` to the actual TLS identity; do not rely on a logical pool name if certificates do not cover it.
5. Enable `proxy_ssl_server_name on` when SNI is needed; confirm the backend selects the intended certificate.
6. Enable `proxy_ssl_verify on`, supply the correct trusted CA, and set `proxy_ssl_verify_depth` to match the chain.
7. Set `proxy_set_header Host` according to the backend contract; test redirects, cookies, and tenant routing.
8. If the target uses dynamic hostnames, configure `resolver` for Nginx's network and verify DNS resolution.
9. Run `nginx -t` before reloading; inspect error logs and real HTTP requests after reload.
10. Test every backend peer across TLS and Host/URI; verify failover, retries, and long-lived streams.
11. Log `$upstream_addr`/`$upstream_status` and TLS error details without logging secrets/tokens.
12. Keep a synchronized rollback for certificates/trust/config if changes break upstream calls, rather than disabling verification outside controlled security procedures.

## 19. Self-Check Questions

**Question 1.** What does `proxy_ssl_server_name on;` cause Nginx to send during the TLS handshake to an upstream?

**Question 2.** Does `proxy_ssl_name api.internal.example;` cause Nginx to send HTTP `Host: api.internal.example`?

**Question 3.** The backend certificate only has `DNS:api.internal.example`, while `proxy_pass https://api_pool;`. Why might the default `proxy_ssl_name` fail?

**Question 4.** Is `proxy_ssl_server_name on;` enough to ensure Nginx verifies backend identity? Which directives are missing?

**Question 5.** You enable `proxy_ssl_verify on;` without a suitable `proxy_ssl_trusted_certificate`. What can happen?

**Question 6.** Nginx connects to IP `10.0.2.21`, yet must verify a certificate for `api.internal.example`. What should `proxy_ssl_name` be set to?

**Question 7.** Upstream TLS succeeds with `proxy_ssl_name api.internal.example`; the backend returns 404 when given public Host `shop.example.com`. Should `proxy_ssl_name` be changed to the public Host?

**Question 8.** A backend has two TLS virtual hosts on the same socket. Omitting SNI may cause the backend to present which certificate?

**Question 9.** Why can `proxy_set_header Host $host;` and `proxy_ssl_name api.internal.example;` validly coexist?

**Question 10.** If an upstream group has two peers, each holding a certificate only for its own individual hostname, what error can a single fixed `proxy_ssl_name` cause?

**Question 11.** Does `$ssl_server_name` on the Nginx frontend show the SNI sent to the upstream?

**Question 12.** Why does disabling `proxy_ssl_verify` allow HTTPS upstream connections without proving backend identity?

**Question 13.** A frontend request returns 502 with an error log about `no resolver defined`. Should you immediately change HTTP Host or CA trust?

**Question 14.** Can `curl --resolve` connect to a chosen IP while still verifying the certificate against the URL hostname?

**Question 15.** Why is `proxy_pass https://$arg_target; proxy_ssl_name $arg_target;` risky on a public proxy even with certificate verification enabled?

**Question 16.** When gRPC runs through `grpc_pass`, does it automatically use the HTTP proxy module's `proxy_ssl_*` directives?

**Question 17.** In the lab, route `/no-sni/` expects the API TLS name while sending no SNI. Why can it return 502?

**Question 18.** When changing the upstream HTTP Host, which application components besides routing need inspection?

### Reference Answers

1. Nginx sends the **TLS Server Name Indication** extension in ClientHello carrying the configured name.
2. **No.** `proxy_ssl_name` controls the TLS name, whereas HTTP Host is set via `proxy_set_header Host` or the default.
3. `api_pool` is an upstream group name, not necessarily a DNS SAN in the leaf certificate. Declare the real TLS certificate name explicitly.
4. **No.** You need `proxy_ssl_verify on` and appropriate CA trust, checking hostname/chain.
5. Chain verification may fail or the verification setup may be invalid; a trusted CA file and proper certificate chain are required.
6. `proxy_ssl_name api.internal.example;`, together with SNI/verify/trust per the contract.
7. **Not automatically.** TLS identity and HTTP Host are distinct; fix routing/allowed hosts or the Host header per the application contract.
8. The listener's default certificate or whichever certificate backend policy selects when SNI is absent.
9. TLS protects internal backend identity, while the public HTTP Host tells the application which hostname the client used.
10. A peer not covered by the shared hostname will fail certificate hostname verification; design a shared SAN or separate verification routes.
11. **No.** That variable normally indicates the SNI sent by the client to the Nginx frontend; inspect upstream SNI on the backend or in config.
12. Because TLS may encrypt traffic without verifying that the peer certificate is signed by a trusted CA and matches the expected hostname.
13. No. That is a runtime dynamic-hostname DNS resolution error on Nginx; check `resolver`, DNS, and target first.
14. Yes. `--resolve` overrides the connection IP in curl while preserving the URL hostname for SNI and verification.
15. Letting clients pick the hostname/network target creates SSRF/open proxy risks; an attacker-owned hostname still has a valid certificate for itself.
16. **No.** Check the gRPC module's own directives, such as `grpc_ssl_name`/`grpc_ssl_server_name` depending on version.
17. The backend picks the default certificate, which lacks the API name's SAN; Nginx verifies against the API name and therefore fails.
18. `Location` redirects, cookie Domain/Path, CORS, tenant selection, cache keys, CSRF/allowed hosts, sessions, and audit logs.

**Conclusion:** for HTTPS upstreams, clearly separate **`proxy_ssl_server_name` (controls sending SNI)**, **`proxy_ssl_name` (controls the name used for verification and SNI)**, and **`proxy_set_header Host` (controls the HTTP hostname received by the backend)**. For a secure connection, add **`proxy_ssl_verify on`**, CA trust, and valid chains/SANs. When troubleshooting, inspect in order: **DNS/address → TLS SNI → certificate/trust → HTTP Host → URI/application**; never use an HTTP header to fix a TLS verification failure, and never disable verification to mask misconfiguration.
