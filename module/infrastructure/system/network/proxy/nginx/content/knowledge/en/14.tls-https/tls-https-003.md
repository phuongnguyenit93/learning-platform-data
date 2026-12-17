# Configuring Listen for HTTPS and Attaching Certificates to Virtual Hosts

## 1. The Problem: One Nginx, Multiple HTTPS Websites

In the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, Nginx does more than accept HTTP to serve static files or forward to backends. Acting as an application gateway, Nginx can also **terminate TLS connections**: browsers connect over HTTPS, Nginx presents a certificate matching the domain, decrypts the HTTP request, and handles it directly or uses `proxy_pass` to a backend application.

This lesson focuses on three directly related tasks:

1. Opening an **HTTPS listener** using `listen ... ssl`.
2. Attaching a **server certificate** with `ssl_certificate` and its **matching private key** with `ssl_certificate_key`.
3. Placing them inside the right **`server { ... }` virtual host** so Nginx presents the appropriate certificate when multiple domains share one IP/port.

Minimal example:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

This block is a production **structural template** and cannot run without real certificates, keys, DNS, and a backend. Nginx serves HTTPS successfully only when the certificate/key are valid, Nginx is permitted to read the files, the domain name matches, and clients trust the certificate chain.

Learning objectives after this lesson:

- Distinguish an HTTPS listener from an HTTP listener, understanding that the TLS handshake happens **before HTTP request processing**.
- Write `listen 443 ssl;`, `server_name`, `ssl_certificate`, and `ssl_certificate_key` accurately inside a virtual host.
- Distinguish **certificate**, **private key**, **CA chain**, **SAN**, **SNI**, and **default server**.
- Create and test two HTTPS virtual hosts on loopback using lab-only self-signed certificates.
- Verify which certificate Nginx presents using `curl --resolve --cacert` and `openssl s_client -servername`.
- Diagnose missing files, wrong keys, wrong hostnames, missing intermediate CAs, HTTP/HTTPS port mismatches, and TLS version errors.
- Understand the difference between client-side TLS and HTTPS to upstream backends in a reverse proxy deployment.

This content supports subsequent parts of the module: virtual hosts, `location`, upstream/load balancing, caching, WebSocket, gRPC, access control, logging, and backend troubleshooting.

## 2. Which Layers Make Up HTTPS?

An HTTPS request typically goes through two stages:

```text
Browser / curl                           NGINX
        |                                  |
        | 1. TCP connect to IP:443         |
        |--------------------------------->|
        | 2. TLS ClientHello + SNI         |
        |--------------------------------->|
        | 3. Certificate, TLS handshake    |
        |<-------------------------------->|
        | 4. HTTP request over TLS channel |
        |--------------------------------->|
        |                                  |
        |              select server/location, process
        |                                  |
        | 5. TLS-encrypted HTTP response   |
        |<---------------------------------|
```

**TLS** protects the transport channel and authenticates the server identity via certificates. **HTTP** is the application protocol running inside that channel. Nginx must select a certificate during the TLS handshake, **before** reading the HTTP `Host` header.

This can be visualized as:

```text
https://app.example.com/orders
  |
  +-- DNS: app.example.com -> gateway IP
  +-- TCP: connect to IP:443
  +-- TLS: verify certificate for app.example.com
  +-- HTTP: GET /orders, Host: app.example.com
  +-- Nginx: select location and serve/proxy response
```

**Simply changing `http://` to `https://` in a URL does not configure HTTPS.** The listener must enable TLS, Nginx must have a certificate/key, and the client must be able to verify server identity.

### 2.1. Relationship Between DNS, SNI, and Host

| Component | Stage | Purpose |
| --- | --- | --- |
| DNS | Before connection | Resolves IP so the client can open a TCP connection |
| `listen` IP and port | TCP | Selects the Nginx listener accepting the connection |
| SNI (Server Name Indication) | TLS ClientHello | Helps the server pick the certificate/TLS virtual host for the hostname |
| Certificate and SAN | TLS | Proves the public key is bound to the issued server name |
| HTTP `Host` / HTTP/2 `:authority` | HTTP after TLS | Used to select the HTTP virtual host/application route |
| `location` | HTTP inside `server` | Determines static serving, `proxy_pass`, or other handlers |

DNS returning the right IP does not guarantee the certificate has a matching SAN. SNI and HTTP Host normally share the URL hostname, yet they are not the same field; testing tools can set them independently. Do not use an HTTP Host header to assume the TLS handshake verified the right certificate.

## 3. Essential HTTPS Directives

### 3.1. `listen ... ssl`

```nginx
listen 443 ssl;
```

The `listen` directive declares the address and port on which a virtual host accepts connections. The `ssl` parameter specifies that the listener **speaks TLS/HTTPS**, rather than plain HTTP.

Common examples:

```nginx
listen 443 ssl;                 # IPv4 / default config address
listen [::]:443 ssl;            # IPv6 when host has IPv6 configured
listen 127.0.0.1:18443 ssl;     # Dedicated loopback port for lab
```

Use `listen [::]:443 ssl;` only when the host has proper IPv6 and you genuinely intend to accept IPv6 connections; do not expose lab ports externally by accident.

The legacy `ssl on;` directive is obsolete and removed in modern Nginx versions. Use **the `ssl` parameter in `listen`**, rather than copying `ssl on;` from old guides.

### 3.2. `server_name`

```nginx
server_name app.example.com;
```

`server_name` defines the hostnames served by a virtual host, for example:

```nginx
server_name app.example.com www.example.com;
```

However, **`server_name` does not issue certificates**. The certificate must include the domain names clients access, typically in the **Subject Alternative Name (SAN)** extension. If a user visits `www.example.com` while the certificate only lists `app.example.com`, the browser will still report a hostname mismatch.

### 3.3. `ssl_certificate` and `ssl_certificate_key`

```nginx
ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
ssl_certificate_key /etc/nginx/private/app.key;
```

- `ssl_certificate`: PEM file containing the **server certificate** and optionally intermediate certificates along the CA chain.
- `ssl_certificate_key`: PEM file containing the **private key** matching the certificate's public key.
- Both directives are typically placed inside `server` and can also appear in the `http` context for shared defaults depending on design.

Do not confuse `ssl_certificate_key` with a CA certificate, and never put private keys into public/static paths, Git, debug artifacts, or emails. If a private key is leaked, treat it as a security incident and rotate/reissue the key and certificate per procedure.

### 3.4. A Self-Contained HTTPS Virtual Host

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location = /health {
        default_type text/plain;
        return 200 "HTTPS ready\n";
    }
}
```

This example can answer `/health` without a backend. When a request succeeds over TLS, the user gets HTTP 200. Still, a passing `nginx -t` only proves valid syntax and readability of certain required resources—**not** that browsers trust the certificate or DNS points accurately.

## 4. Certificates, Private Keys, and Trust Chains

An X.509 server certificate carries identity information, a public key, validity dates, and a digital signature. Browsers verify several crucial conditions:

1. The certificate is within its validity window.
2. The hostname in the URL is covered by the certificate, typically via **SAN**.
3. The signature/certificate chains to a **CA trusted by the client**.
4. The certificate chain and policy checks pass per client rules.
5. During the TLS handshake, the server demonstrates possession of the matching private key.

### 4.1. Leaf, Intermediate, and Root

```text
Root CA (already trusted by client)
         |
         v
Intermediate CA
         |
         v
Leaf certificate: app.example.com
         |
         v
Matching private key: resides only on server
```

In production, `ssl_certificate` usually points to a **fullchain PEM** containing the leaf certificate **first**, followed by required intermediate CAs. The root CA is normally already in the client's trust store and usually need not be included in fullchain.

An example structure looks like:

```text
-----BEGIN CERTIFICATE-----
[Leaf PEM for app.example.com]
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
[Intermediate CA PEM]
-----END CERTIFICATE-----
```

This is an illustration, not a real certificate to copy and run. If the order in the file is wrong or an intermediate is missing, some clients may fail to build a trust chain even though the HTTPS listener is open.

Never point `ssl_certificate` to a private key, nor `ssl_certificate_key` to a certificate.

### 4.2. SAN Matters More Than Common Name

A certificate issued for:

```text
DNS:app.example.com
DNS:api.example.com
```

can be used for both names if a public CA and other conditions hold. But if the certificate only has SAN `DNS:app.example.com`, it is **not automatically** valid for `api.example.com`.

Wildcard certificates like `*.example.com` have specific matching rules and do not automatically cover arbitrary subdomain levels. When designing virtual hosts, explicitly specify which hostnames belong in SAN and avoid issuing certificates covering unneeded names.

### 4.3. Keys Must Be Readable Yet Never Public

A common Linux pattern:

```bash
sudo chown root:root /etc/nginx/private/app.key
sudo chmod 600 /etc/nginx/private/app.key
```

The Nginx master process typically starts with sufficient privilege to read private keys before spawning workers. Actual permissions vary by container environment, systemd, rootless deployment, or secrets manager. Grant **the minimum privilege required** for the Nginx process, instead of setting `chmod 777` or exposing the key over HTTP.

**Public certificates** can be shared; **private keys** must never be shared to "check a certificate."

## 5. Multiple HTTPS Virtual Hosts and SNI

Suppose Nginx has one IP/port and two domain names:

```text
app.example.com   ----\
                       \           203.0.113.10:443
                        >-------- NGINX
                       /          |           |
admin.example.com ----/           v           v
                              app server   admin server
```

Nginx can choose different certificates using **SNI** in TLS ClientHello:

```nginx
server {
    listen 443 ssl default_server;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name admin.example.com;

    ssl_certificate     /etc/nginx/certs/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/admin.key;

    location / {
        proxy_pass http://127.0.0.1:3001;
    }
}
```

For a client sending SNI `app.example.com`, Nginx selects the app certificate. For SNI `admin.example.com`, it selects the admin certificate. Both share port 443.

### 5.1. What Does `default_server` Mean?

`default_server` selects the default virtual host for the **corresponding listen address/port**. When a client sends no SNI or sends an SNI matching no configured virtual host, the default server's certificate is typically presented during the TLS handshake.

This does **not** mean the default certificate becomes valid for any hostname. Browsers still verify SAN. If a client accesses a name not covered by the certificate, a certificate error is the expected outcome.

Only one virtual host can be marked `default_server` for a given address/port combination. Declaring two default servers for the same listen causes `nginx -t` to fail.

### 5.2. Selecting Certificates via SNI Differs from HTTP Routing

Configuration selection happens at multiple points:

```text
TCP accept IP:port
    |
    +-- default virtual server for the listen socket
    |
TLS ClientHello
    |
    +-- SNI selects TLS server/certificate
    |
TLS handshake completes
    |
HTTP request, Host/:authority
    |
    +-- processes HTTP virtual host and location
```

Not all settings can change at the same moment. For instance, TLS protocol version selection via `ssl_protocols` happens very early. Per Nginx guidance, when configuring `ssl_protocols` across multiple virtual hosts sharing a listener, set the protocol policy on the corresponding **default server**, because the TLS library may inspect the default server's settings before SNI-based selection finishes.

If SNI and HTTP Host differ, routing and the presented certificate may not align in meaning. Do not treat an HTTP 200 response as proof that the client verified the hostname properly. In multi-tenant systems with strict isolation needs, design explicit policies for mismatched Host/SNI.

### 5.3. Two Certificates Are Not Always Needed

If a single certificate has SANs for both `app.example.com` and `admin.example.com`, both virtual hosts can share that certificate and private key, provided you accept the resulting key-access scope and operational policy.

Conversely, to isolate secrets, renewal cycles, or domains belonging to separate teams, use distinct certificates per virtual host.

## 6. Lab: Creating Two HTTPS Virtual Hosts on Loopback

This lab runs on Linux with Nginx, OpenSSL, and curl; it requires no public DNS and no Node.js backend. The goal is to verify **HTTPS listeners, certificates, and SNI** using two test domains.

Addresses and resources:

| Component | Lab Value |
| --- | --- |
| Nginx listener | `127.0.0.1:18443` |
| Virtual host A | `app.lab.test` |
| Virtual host B | `admin.lab.test` |
| Certificate A | `/etc/nginx/tls-lab/app.crt` |
| Private key A | `/etc/nginx/tls-lab/app.key` |
| Certificate B | `/etc/nginx/tls-lab/admin.crt` |
| Private key B | `/etc/nginx/tls-lab/admin.key` |

**`.test` domains and self-signed certificates are strictly for lab use.** Self-signed certificates are not trusted by browsers by default; never copy lab private keys to production servers and never use self-signed certs in place of valid CA certificates on public websites.

### 6.1. Check Nginx and OpenSSL

```bash
nginx -v
nginx -V
openssl version
curl --version
sudo nginx -T
```

In `nginx -V` output, check that the Nginx build includes the HTTPS/TLS module (typically `--with-http_ssl_module`) and note the TLS library version. If `listen ... ssl` complains about a missing SSL module, generating cert files will not fix the build error.

The lab example uses an OpenSSL version supporting `req -addext`, generally present in OpenSSL 1.1.1 and later. Nginx/OpenSSL installation steps differ by OS; this lesson does not require replacing production packages.

### 6.2. Create a Directory for Private Keys

On the lab machine:

```bash
sudo install -d -m 700 /etc/nginx/tls-lab
```

The directory should be accessible only to administrative accounts and processes needing to read keys. Never store private keys inside `root`/static directories servable by Nginx to the Internet.

### 6.3. Generate Self-Signed Certificates with Matching SANs

For host A:

```bash
sudo openssl req -x509 -newkey rsa:2048 -nodes -days 7 \
  -keyout /etc/nginx/tls-lab/app.key \
  -out /etc/nginx/tls-lab/app.crt \
  -subj "/CN=app.lab.test" \
  -addext "subjectAltName=DNS:app.lab.test"
```

For host B:

```bash
sudo openssl req -x509 -newkey rsa:2048 -nodes -days 7 \
  -keyout /etc/nginx/tls-lab/admin.key \
  -out /etc/nginx/tls-lab/admin.crt \
  -subj "/CN=admin.lab.test" \
  -addext "subjectAltName=DNS:admin.lab.test"
```

Parameter meanings:

- `req -x509`: generates a self-signed X.509 certificate for lab use.
- `-newkey rsa:2048`: generates a new 2048-bit RSA key (adequate for demonstration; production must follow current cryptographic standards).
- `-nodes`: generates an unencrypted private key without a passphrase so lab Nginx can load it non-interactively. Protect the file using strict permissions for this reason.
- `-days 7`: limits the test certificate validity to 7 days.
- `-subj`: sets the subject Common Name.
- `-addext "subjectAltName=..."`: attaches the SAN modern clients use to verify hostnames.

Never use these commands to issue certs for someone else's `example.com` or real public hostnames. Operating a real website requires domain ownership validation and a trusted CA.

Protect the files:

```bash
sudo chmod 600 /etc/nginx/tls-lab/app.key
sudo chmod 600 /etc/nginx/tls-lab/admin.key
sudo chmod 644 /etc/nginx/tls-lab/app.crt
sudo chmod 644 /etc/nginx/tls-lab/admin.crt
```

In this lab model, Nginx master runs with sufficient privilege to read keys. If running rootless Nginx, adjust permissions/secret mounts securely for the actual user rather than opening private key permissions system-wide.

### 6.4. Inspect SAN, Expiry Date, and Key/Cert Pair

```bash
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -noout -subject -issuer -dates -ext subjectAltName

openssl x509 -in /etc/nginx/tls-lab/admin.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Expect SANs to show `DNS:app.lab.test` and `DNS:admin.lab.test`, respectively. Each self-signed certificate's issuer matches its subject or bears the same entity identity depending on generation, which **does not mean public CAs trust the certificate**.

Check that certificate A remains valid for at least one day from the test time:

```bash
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -checkend 86400 -noout
```

`-checkend 86400` specifies 86,400 seconds. If the certificate will expire within that window, the command reports accordingly and returns a non-zero exit code.

To verify that the certificate's public key matches the private key, compare public key hashes:

```bash
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -pubkey -noout | openssl dgst -sha256

sudo openssl pkey -in /etc/nginx/tls-lab/app.key \
  -pubout | openssl dgst -sha256
```

Both public key hashes must match. **Never print the private key** or copy it into logs. `nginx -t` also validates loading and pairing certificates/keys when SSL configuration is active.

## 7. Complete Nginx Configuration for Two HTTPS Hosts

Assume `/etc/nginx/conf.d/tls-lab.conf` is included inside `http { ... }`. Confirm with `sudo nginx -T`; do not wrap an extra `http` block inside a file already included within `http`.

```nginx
# Default virtual host on 127.0.0.1:18443.
server {
    listen 127.0.0.1:18443 ssl default_server;
    server_name app.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/app.crt;
    ssl_certificate_key /etc/nginx/tls-lab/app.key;

    # Place TLS protocol policy on the default server.
    ssl_protocols TLSv1.2 TLSv1.3;

    location = /health {
        default_type text/plain;
        return 200 "app.lab.test HTTPS OK\n";
    }

    location / {
        default_type text/plain;
        return 404 "app route not found\n";
    }
}

# Second virtual host: separate certificate and separate content.
server {
    listen 127.0.0.1:18443 ssl;
    server_name admin.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/admin.crt;
    ssl_certificate_key /etc/nginx/tls-lab/admin.key;

    location = /health {
        default_type text/plain;
        return 200 "admin.lab.test HTTPS OK\n";
    }

    location / {
        default_type text/plain;
        return 404 "admin route not found\n";
    }
}
```

Analysis:

- Both virtual hosts listen on **the loopback address and port 18443** with TLS, not exposed to the public Internet.
- Each server declares its `server_name` and an `ssl_certificate`/`ssl_certificate_key` pair.
- Host A is **`default_server`** for deterministic behavior when clients omit SNI or send an unmatched SNI.
- `ssl_protocols TLSv1.2 TLSv1.3;` sits in the default server to avoid inconsistent version configs on the same listener. If the lab Nginx/OpenSSL build lacks TLS 1.3 support, verify capability first or adjust the protocol policy for compatibility.
- Both `location = /health` endpoints confirm which virtual host handled the request without depending on an HTTP backend.
- Port 18443 differs from standard HTTPS port 443 yet functions identically as HTTPS when URLs specify `https://...:18443`.

Avoid having **a listener without a certificate**. Without a valid cert/key pair on an HTTPS server, Nginx typically errors during config check or loading rather than inventing a valid certificate.

### 7.1. Why Not Use `listen 443` Immediately in the Lab?

Port 443 might already serve another site or be monitored. Using `127.0.0.1:18443`:

- requires no DNS edits;
- requires no Internet access;
- avoids conflicts with production HTTPS;
- allows testing SNI, certificates, and hostnames via `curl --resolve`.

After finishing the lab, you can translate the design to public `listen 443 ssl;` and `listen [::]:443 ssl;` if the system has IPv4/IPv6 alongside valid production certificates. Never leave test private keys on a public endpoint.

## 8. Syntax Checking and Safe Reloading

First:

```bash
sudo nginx -t
```

A success message indicates valid syntax and that Nginx can load configs/certs under test conditions. Next, while Nginx is running:

```bash
sudo systemctl reload nginx
```

On systems without systemd, run the appropriate reload command, such as:

```bash
sudo nginx -s reload
```

Ensure the Nginx process is running and the config/PID paths match the active installation before reloading. If `nginx -t` fails, **do not reload**—fix the reported error first.

Check listeners:

```bash
sudo ss -lntp
```

Look for `127.0.0.1:18443` in the output. If absent, check the service status, reload command, and how config files are included.

### 8.1. Why Test with a Client After Reload?

`nginx -t` **does not** verify the entire network path, hostname, SNI, or client trust store. Config syntax can be valid while browsers still warn because:

- the certificate is not trusted by a CA;
- the hostname in the URL is missing from SAN;
- the certificate is expired or not yet valid;
- an intermediate is missing from the chain;
- the client's clock is skewed.

Client-side TLS testing is therefore mandatory.

## 9. Using `curl --resolve` to Test HTTPS and SNI

`curl --resolve` maps `hostname:port` to a specific IP **for a single curl invocation**. The URL keeps the hostname, allowing curl to send the right **SNI** and verify the certificate hostname properly.

### 9.1. Test the App Virtual Host

```bash
curl --noproxy '*' -i \
  --cacert /etc/nginx/tls-lab/app.crt \
  --resolve 'app.lab.test:18443:127.0.0.1' \
  'https://app.lab.test:18443/health'
```

Expected output:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

app.lab.test HTTPS OK
```

Additional headers like `Server` and `Date` may appear. Key takeaways:

1. The URL begins with **`https://`**.
2. `curl` completes TLS verification because the self-signed lab cert was passed as the trust source via `--cacert`.
3. The certificate's SAN includes `app.lab.test`.
4. The body confirms the app virtual host handled the route.

With a **public CA certificate**, pointing `--cacert` to the leaf is unnecessary if the client has a suitable trust store. In this lab, `--cacert app.crt` simply explicitly trusts the generated self-signed certificate.

### 9.2. Test the Admin Virtual Host

```bash
curl --noproxy '*' -i \
  --cacert /etc/nginx/tls-lab/admin.crt \
  --resolve 'admin.lab.test:18443:127.0.0.1' \
  'https://admin.lab.test:18443/health'
```

Expected output:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

admin.lab.test HTTPS OK
```

Both requests hit **the same IP:port**, yet the certificate/SNI differs and the HTTP responses come from two distinct virtual hosts.

### 9.3. Intentionally Test a Mismatched Trust Store

If you omit `--cacert` in the lab:

```bash
curl --noproxy '*' -i \
  --resolve 'app.lab.test:18443:127.0.0.1' \
  'https://app.lab.test:18443/health'
```

Curl typically fails verifying the self-signed certificate (often error code 60). That is expected for certificates not trusted by a public CA.

You may use `curl -k`/`--insecure` **only to isolate connectivity bugs in a lab environment**, but:

- `-k` disables certificate verification, including hostname and trust-chain checks;
- curl returning HTTP 200 with `-k` does not prove TLS is secure;
- **never** leave `-k` in scripts or production runbooks as a fix.

If the cert is known good yet the client does not trust the CA, the fix is establishing a valid CA/trust chain, not skipping verification.

### 9.4. HTTP Host Differing from TLS SNI

For example, sending a different HTTP Host while keeping the URL `app.lab.test`:

```bash
curl --noproxy '*' -i \
  --cacert /etc/nginx/tls-lab/app.crt \
  --resolve 'app.lab.test:18443:127.0.0.1' \
  -H 'Host: admin.lab.test' \
  'https://app.lab.test:18443/health'
```

TLS SNI/certificate verification stays tied to the URL hostname `app.lab.test`, whereas HTTP Host is altered to `admin.lab.test`. Depending on how Nginx selects virtual hosts and security configs, the HTTP response may reflect the other Host. This test demonstrates that **the Host header is not SNI**. Never use "changing Host" tricks to bypass TLS identity checks.

## 10. Inspecting the Live Certificate with `openssl s_client`

Curl is handy for checking a complete request. `openssl s_client` focuses directly on the **TLS handshake**, SNI, and the certificate presented by the server.

### 10.1. Send App SNI

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -verify_hostname app.lab.test \
  -CAfile /etc/nginx/tls-lab/app.crt \
  -verify_return_error < /dev/null
```

Meaning of flags:

- `-connect`: chooses IP:port.
- `-servername`: sends SNI to Nginx.
- `-verify_hostname`: verifies the certificate hostname.
- `-CAfile`: trusts the self-signed lab certificate.
- `-verify_return_error`: treats TLS verification failures strictly.

When successful, inspect the certificate chain section and verification message, typically `Verify return code: 0 (ok)`. Do not rely solely on an open TCP socket as proof of successful TLS authentication.

### 10.2. Send Admin SNI

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername admin.lab.test \
  -verify_hostname admin.lab.test \
  -CAfile /etc/nginx/tls-lab/admin.crt \
  -verify_return_error < /dev/null
```

Passing `-CAfile app.crt` for admin will fail verification because the two self-signed certificates differ. Passing `-verify_hostname app.lab.test` on an admin request should trigger a mismatch against the selected cert.

### 10.3. Inspect the SAN of the Certificate Currently Served by Nginx

```bash
openssl s_client -connect 127.0.0.1:18443 \
  -servername admin.lab.test < /dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -ext subjectAltName
```

Expect to see the subject/SAN of `admin.lab.test`. This inspects the certificate **actively served on the socket**, not merely a file sitting on disk.

### 10.4. Client Sending No SNI

```bash
openssl s_client -connect 127.0.0.1:18443 \
  < /dev/null 2>/dev/null |
  openssl x509 -noout -subject -ext subjectAltName
```

Expect Nginx to present the **app** certificate, since app is `default_server` on listener 18443. If a client requests a different hostname not covered by SAN, it must not implicitly treat the default certificate as valid.

Running one test without SNI and one with explicit SNI shows why a single shared IP can serve multiple certificates without needing multiple port 443s.

## 11. Production Configuration: Fullchain, Domain Names, and Port 443

In an environment with DNS and a valid CA certificate for `app.example.com`, the basic layout is:

```nginx
server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location = /health {
        default_type text/plain;
        return 200 "healthy\n";
    }

    location / {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

This remains a template that must be adapted to your environment; do not copy it verbatim onto the Internet without proper certificates/keys, backends, firewalls, IPv6, and access policies.

Key points:

- `listen 443 ssl;` enables TLS on the listener.
- `listen [::]:443 ssl;` adds IPv6; use only when the host has IPv6 and you intend to expose that listener.
- `default_server` must match your design for multiple virtual hosts sharing an address/port.
- `ssl_certificate` points to the **fullchain** file issued by the CA or ACME client in an Nginx-supported format.
- `ssl_certificate_key` must be the matching private key.
- `server_name` must align with the domains inside the certificate's SAN.
- To serve HTTPS for another hostname on port 443 as well, declare a separate virtual host with its own certificate or use a shared SAN certificate by design.

### 11.1. Redirecting HTTP to HTTPS on Port 80

You can add an HTTP virtual host for redirection:

```nginx
server {
    listen 80;
    server_name app.example.com;

    return 308 https://app.example.com$request_uri;
}
```

`308` is a permanent redirect preserving method/body per HTTP rules. Some systems choose 301 for compatibility; consider legacy client behavior and API endpoints.

Use a **fixed, managed** target hostname rather than reflecting arbitrary untrusted `Host` headers into the redirect target. Note: redirecting HTTP to HTTPS **does not fix** missing certificates, wrong SANs, or untrusted CA chains.

When using ACME HTTP-01 challenges for certificate issuance, ensure challenge routes and redirect rules remain compatible with the ACME tool; avoid editing production HTTP routes haphazardly and breaking renewal.

### 11.2. Client-Side TLS Differs from Backend-Side TLS

This configuration:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

describes:

```text
Client -- HTTPS/TLS --> Nginx -- HTTP --> Backend
```

Nginx **terminates client-side TLS**. The backend connection in this example is plain HTTP on loopback; evaluate risk based on backend location and trusted networks.

To use HTTPS toward the backend as well:

```nginx
location / {
    proxy_pass https://backend.internal.example:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/certs/backend-ca.pem;
}
```

The `proxy_ssl_*` directives govern **Nginx → upstream** TLS, distinct from `ssl_certificate`/`ssl_certificate_key` on the **client → Nginx** listener. If the backend does not support HTTPS, changing `proxy_pass http://...` to `https://...` alone will break connections.

### 11.3. HTTP/2 and Certificates

HTTP/2 on Nginx HTTPS requires a compatible version/module and ALPN negotiation with clients. Since Nginx 1.25.1, the HTTP/2 module provides `http2 on;`, replacing older syntaxes that put `http2` in `listen` (deprecated in newer versions).

Example **only on supporting versions**:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/app.key;

    http2 on;
}
```

Do not add `http2 on;` to an older Nginx version and assume it works; check `nginx -V`, release docs, and `nginx -t`. HTTP/2 does not replace TLS certificate validation and is not mandatory for an HTTP/1.1 HTTPS listener.

## 12. Security: Getting HTTPS Running Is Not Enough to Be Secure

### 12.1. TLS Protocol Versions

Modern setups typically restrict to:

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
```

This choice must align with your Nginx/OpenSSL version and active security policy. Avoid enabling older protocols merely because one outdated client fails to connect without performing a risk assessment. Conversely, do not configure cipher suites unsupported by the build and break `nginx -t`/handshakes.

Choices for ciphers, certificate types, curves, and session resumption depend on security policy and the TLS library. **This lesson does not advocate picking arbitrary cipher lists**; prefer vetted baselines updated to your actual Nginx/OpenSSL build.

### 12.2. HSTS Only After HTTPS Is Proven

You can add to a production HTTPS virtual host:

```nginx
add_header Strict-Transport-Security "max-age=300" always;
```

HSTS instructs browsers to keep using HTTPS for the declared duration. Enable it only once hostnames, certificates, redirects, and renewal are verified. A short `max-age=300` supports controlled rollout; the policy can later be raised per actual requirements.

**Do not** prematurely add `includeSubDomains` or `preload` before confirming all related domains properly serve HTTPS; browsers cache the policy and make rollback difficult. An HSTS header delivered in an HTTP response is not trusted by browsers the way one sent over valid HTTPS is.

### 12.3. Private Keys and Certificate Lifecycle

- Store private keys in a secrets store or file readable only by authorized users/processes.
- Never commit `.key` files to repositories, print them in build logs, or bake them into public images.
- Monitor **expiration dates** and test automated renewal well before expiry.
- When using ACME/Let's Encrypt or another CA, ensure the renewal tool updates both the certificate chain and matching key per workflow.
- After certificate files change, verify Nginx **reloaded** the new cert via reload or equivalent mechanism; merely writing new files to disk does not guarantee new connections use them immediately.
- When rotating keys or detecting compromise, evaluate revocation/reissuance and remediate insecure storage locations.

### 12.4. Do Not Assume One IP Hosts Only One Website

SNI lets multiple certificates/virtual hosts share an IP/port. However, an undeclared hostname or an ancient client without SNI may receive the default certificate. In multi-tenant systems, define explicit policies for unrecognized domains and Host/SNI validation to avoid serving unintended content.

Do not rely solely on `server_name _;` assuming all unknown requests are blocked: it is merely a placeholder name, not a magic wildcard rule. Default selection depends on `listen`/`default_server` and server-name matching rules.

## 13. Diagnosing HTTPS Errors Stage by Stage

| Symptom | Possible Cause | Inspection Approach |
| --- | --- | --- |
| `nginx -t` reports `cannot load certificate` | Wrong path, malformed PEM, or unreadable file | Actual file, read permissions, PEM format |
| Reports `key values mismatch` | Certificate does not match private key | Compare cert/key public keys and paths |
| Reports `permission denied` | Nginx cannot read key/cert | File perms, parent directory perms, SELinux/AppArmor/secret mount |
| `unknown directive` / `no "ssl" parameter` | Wrong syntax, missing HTTP SSL module, or unsupported version | `nginx -V`, `listen ... ssl`, `nginx -t` |
| Plain HTTP sent directly to HTTPS port | URL uses `http://...:18443` instead of `https://...:18443` | Check scheme and 400/handshake error |
| `curl: (60) SSL certificate problem` | Untrusted self-signed cert, missing CA chain, or hostname mismatch | Lab `--cacert`, CA chain, SAN |
| App certificate appears when calling admin | Wrong/missing SNI, `server_name` mismatch, or wrong listener/default | `openssl s_client -servername admin...`, `nginx -T` |
| Client says hostname does not match | SAN missing the name in the URL | `openssl x509 -ext subjectAltName` |
| Certificate expired | Not renewed/reloaded with new cert | `openssl x509 -dates`, inspect socket after reload |
| Browser distrusts valid unexpired cert | Missing intermediate in chain or untrusted root | Fullchain and client trust store |
| Handshake fails to agree on TLS version | Client/server lack a shared protocol version | `openssl s_client -tls1_2/-tls1_3`, `ssl_protocols` |
| HTTPS connects, `/api` returns 502 | Client-side TLS good, HTTP backend broken | `proxy_pass`, backend listener, error log |
| Fails only behind CDN/LB | TLS termination or SNI differs across layers | Per-hop TLS diagram, per-hop certificates |
| `nginx -t` OK yet port not listening | File not included, Nginx not running/reloaded, bind failure | `nginx -T`, service status, `ss -lntp` |
| HTTP/2 reports unknown directive | Nginx lacks HTTP/2 module or version differs | `nginx -V`, test without HTTP/2 enabled |

### 13.1. Outside-In Diagnostic Process

1. **DNS/IP/port:** can you reach the exact target address/port?
2. **TLS listener:** does Nginx have `listen ... ssl` and a valid cert/key pair?
3. **SNI/hostname:** what name does the client send, which cert does Nginx present, and does SAN match?
4. **Trust/chain:** does the client trust the CA, is the cert valid in time, and is the chain complete?
5. **HTTP virtual host:** which `server_name` and `location` produce the response?
6. **Upstream (if any):** does the backend use HTTP or HTTPS, and are there 502/504 errors?
7. **Config loading:** did you run `nginx -t`, reload, and verify the live socket after reload?

Do not debug `proxy_pass` before the TLS handshake succeeds: at that point the request has not reached the HTTP reverse proxy layer.

### 13.2. Quick Commands

```bash
# Versions/modules:
nginx -v
nginx -V

# Active configuration:
sudo nginx -t
sudo nginx -T

# Ports and processes:
sudo ss -lntp

# Inspect cert file:
openssl x509 -in /etc/nginx/tls-lab/app.crt \
  -noout -subject -dates -ext subjectAltName

# Error log (actual path may vary):
sudo tail -n 100 /var/log/nginx/error.log
```

Do not share raw `nginx -T` output if the configuration contains secrets, auth headers, or internal network details.

## 14. Advanced Practice Exercises

### Exercise 1 — Which Virtual Host Presents Which Certificate?

Run the lab config from Section 7. On the same IP/port `127.0.0.1:18443`:

1. Request `app.lab.test` using `curl --resolve --cacert app.crt`.
2. Request `admin.lab.test` using `curl --resolve --cacert admin.crt`.
3. Use `openssl s_client -servername` to observe each host's certificate SAN.
4. Omit SNI and observe the default certificate.
5. Explain why the server can pick two different certificates without needing two IPs.

### Exercise 2 — Fixing a SAN Mismatch

In the lab, add another hostname like `other.lab.test` pointing to the same listener that is **not in the SAN** of the presented certificate. Use curl with certificate verification enabled. Record the domain error message.

Explain why adding `server_name other.lab.test;` without reissuing/swapping a certificate with the right SAN **does not** automatically fix the mismatch.

### Exercise 3 — Comparing Self-Signed and CA-Issued Certificates

Request `app.lab.test` without `--cacert`, then with `--cacert app.crt`. Compare:

- hostname validity in SAN;
- self-signed signature vs. trust source;
- 200 response appearing only after TLS verification passes;
- why `-k` is a diagnostic tool, not a production solution.

### Exercise 4 — Intentionally Configuring the Wrong Key

In your isolated lab, temporarily change to:

```nginx
ssl_certificate     /etc/nginx/tls-lab/app.crt;
ssl_certificate_key /etc/nginx/tls-lab/admin.key;
```

Run **`sudo nginx -t`** and note the mismatch error; **do not reload** the broken configuration. Restore `app.key`, re-test, and only then reload.

This demonstrates that Nginx needs the private key **matching** the certificate, not just any key file.

### Exercise 5 — Listeners, HTTP, and HTTPS

Compare:

```nginx
# Plain HTTP listener, e.g. on port 18080.
listen 127.0.0.1:18080;

# HTTPS listener, e.g. on port 18443.
listen 127.0.0.1:18443 ssl;
```

Send the matching scheme/port to each listener. Record what happens if you send `http://` to the HTTPS port or `https://` to the HTTP port. Explain why the port number does not enable TLS automatically; the listener configuration dictates the protocol.

### Exercise 6 — HTTPS at Gateway, HTTP at Backend

Suppose an HTTP application runs at `127.0.0.1:3000`. Replace the app location with:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Send a request to `https://app.lab.test:18443/api/health`. The backend must actually have a matching endpoint. If the backend sees `X-Forwarded-Proto: https`, that reflects the client-side connection **to Nginx** being HTTPS—it does not prove the **Nginx → backend** link is TLS-encrypted.

Never unconditionally trust any `X-Forwarded-*` sent by a client; the application needs a trusted proxy model.

### Exercise 7 — Preparing a Production Deployment Checklist

Design for two hostnames, `app.example.com` and `admin.example.com`:

- Select the IP:443 address and default virtual host.
- Choose separate or shared certificates, listing required SANs.
- Determine storage paths for fullchain and private keys, file permissions, and renewal method.
- Determine IPv4/IPv6 listeners, firewall, TLS policy, and HTTP → HTTPS redirects.
- Prepare tests for SNI, chain, hostname, and expiration date.
- Decide whether backends use HTTP or HTTPS and set per-hop TLS policies.
- Prepare rollback and handshake-error monitoring post-deployment.

**Never** accept "succeeding with `curl -k` returning 200" as proof that a production HTTPS site is secure.

## 15. Acceptance Matrix

| Check | Passing Evidence |
| --- | --- |
| HTTPS listener exists | `listen ... ssl` on right port, verified via `ss` and HTTPS curl |
| Certificate and private key exist | `ssl_certificate`/`ssl_certificate_key` point to existing, matching files |
| Right vhost selected | App SNI gets app cert, admin SNI gets admin cert |
| SAN matches URL | Hostname verification succeeds without `-k` |
| Lab cert untrusted by default | Curl fails without `--cacert`; succeeds when explicitly trusting lab cert |
| Default server works | Without SNI, expected default certificate is verified |
| Nginx syntax | `nginx -t` PASS |
| Reverse proxy if present | Client-side TLS and upstream path are clearly separated |
| Security | Private key kept non-public; chain/fullchain and expiry checked |
| Operations | Reload procedure, post-reload testing, and fault isolation documented |
| Explanation | Distinguishes DNS, SNI, HTTP Host, `server_name`, and `location` |

Upon completion, learners must be able to explain **why a single HTTPS listener can serve multiple virtual hosts with different certificates**, and verify the live certificate Nginx presents for each hostname using TLS-verifying tests rather than guessing from filenames.

## 16. References

- [NGINX HTTP SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_certificate`, `ssl_certificate_key`, `ssl_protocols`, and TLS directives.
- [NGINX: Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): certificate configuration, multiple HTTPS servers, and SNI.
- [NGINX HTTP Core Module — listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen): `listen`, `ssl`, and `default_server`.
- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): virtual host selection and request processing.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` and upstream HTTPS via `proxy_ssl_*`.
- [OpenSSL req manual](https://docs.openssl.org/master/man1/openssl-req/): generating CSRs/self-signed certificates with SAN in a lab.
- [OpenSSL s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): TLS connections, SNI, and certificate chain checks.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `--cacert`, `-i`, and `--insecure`.
