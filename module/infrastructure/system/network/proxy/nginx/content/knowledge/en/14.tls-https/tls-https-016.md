# Handling Expired Certificates, Hostname Mismatches, or Missing Trust Chains in Nginx

In the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, Nginx may serve multiple HTTPS domains, terminate TLS from browsers, and open a new TLS connection to a backend. In that setup, a certificate error can make a website unreachable **even when the backend is healthy and `proxy_pass` configuration has not changed**.

Three common incident categories are:

1. **Expired or not-yet-valid certificates:** the current time falls outside the `notBefore`–`notAfter` validity window.
2. **Hostname mismatch certificates:** the name in the client's requested URL is not covered by the certificate's Subject Alternative Name (SAN) list.
3. **Missing trust chains:** the server sends insufficient intermediate certificates, or the client lacks/distrusts the CA needed to build a path from the server certificate to a trust anchor.

These failure modes can occur on the **client → Nginx** hop or on the **Nginx → HTTPS upstream** hop. Fixes differ accordingly: renew certificates, select the right certificate via SNI, send complete intermediate CAs, update trust stores, or configure upstream TLS naming/verification.

This lesson connects TLS diagnostics with practical Nginx operation as a web server and reverse proxy using virtual hosts, `location`, `upstream`, load balancing, and HTTPS. The principles also apply when protecting caching, WebSocket (WSS), gRPC, access control, rate limiting, logging, and TLS-enabled backends. **Never disable TLS verification as a production solution**; the objective is to locate root causes and restore properly authenticated connections.

## Learning Objectives

After completing this lesson, you can:

- Describe the roles of the leaf certificate, intermediate CA, root CA, SAN, validity window, and private key.
- Distinguish expiry, hostname mismatch, and missing chain errors using evidence from `openssl`, `curl`, and browsers.
- Inspect the certificate **actually sent** for a given hostname/SNI on each IPv4/IPv6 address.
- Configure `ssl_certificate` with a fullchain file paired properly with `ssl_certificate_key`; understand how it differs from `ssl_trusted_certificate`.
- Diagnose and configure TLS verification on the Nginx → HTTPS backend hop using `proxy_ssl_*`.
- Run a lab using a self-created root CA, intermediate CA, and leaf certificate to demonstrate missing intermediates and SAN mismatches.
- Design workflows for renewal, deployment, post-reload verification, expiration monitoring, and controlled rollback.

## 1. What Does HTTPS Verify?

When a client calls `https://app.example.test`, TLS does more than establish an encrypted channel. The client must also verify that **the connected server genuinely holds an authorized identity for the hostname in the URL**.

```mermaid
sequenceDiagram
    participant C as Browser / curl
    participant N as Nginx HTTPS
    participant A as CA / Trust Store
    C->>N: TCP 443 + TLS ClientHello, SNI app.example.test
    N-->>C: Leaf certificate + intermediates
    Note over C: Verify SAN, dates, signature, CA chain, and TLS policy
    C->>A: Consult trust anchors already present on client
    Note over C: Send HTTP request only if verification passes or explicitly allowed
    C->>N: GET / HTTP/1.1, Host: app.example.test
    N-->>C: HTTP response / reverse proxy result
```

Crucially, **the certificate is sent during the TLS handshake, before Nginx handles any HTTP request**. Thus, when a certificate is wrong or expired, the client can abort immediately at TLS without sending any `GET`. In such cases, Nginx's HTTP access log may contain no corresponding request line.

### 1.1. Core Conditions for a Client to Accept a Certificate

A TLS client enforcing standard verification checks at least:

- The certificate is within its validity window.
- SAN contains a hostname matching the URL or matching IP literal if accessed by IP.
- Signatures and CA chain lead to a **root/trust anchor trusted by the client**.
- Both certificate and CAs carry valid permissions for TLS servers (such as Extended Key Usage `serverAuth` and related CA constraints).
- The certificate is not rejected by client security policies, such as weak algorithms or enforced revocation checks.
- The server proves possession of the corresponding private key during the TLS handshake.
- Both client and server agree on supported protocol/ciphers.

**Not every TLS failure falls into the three categories in this lesson.** For instance, mismatched TLS versions, certificate/key mismatches, OCSP failures, firewall drops on handshake packets, or unreachable port 443 can all break HTTPS too.

### 1.2. DNS, SNI, HTTP Host, and SAN Are Not the Same Field

| Component | Example | Purpose |
|---|---|---|
| DNS `A` / `AAAA` | `app.example.test → 203.0.113.10` | Determines connection IP |
| SNI | `app.example.test` | Selects TLS virtual server/certificate before HTTP |
| Certificate SAN | `DNS:app.example.test` | Binds certificate to verified hostname |
| HTTP `Host` or `:authority` | `app.example.test` | Selects HTTP virtual host/route |
| `proxy_pass` | `http://app_backend` | Selects HTTP backend after TLS completes |

The `203.0.113.0/24` range and `.test` domain names in this lesson are illustrative examples only. Never copy example IPs into live deployments.

## 2. Certificate Chain: Leaf, Intermediate, Root

The server's certificate is normally a **leaf certificate**: for example, a cert for `app.example.test`. The leaf is signed by an intermediate CA; that intermediate CA is signed by a root CA or higher CA up to an appropriate trust anchor.

```mermaid
flowchart TD
    R["Root CA<br/>trusted on client"] --> I["Intermediate CA<br/>authorized to sign certificates"]
    I --> L["Leaf certificate<br/>SAN: app.example.test"]
    L --> N["Nginx HTTPS"]
    N --> C["TLS client verifies chain"]
```

Typical layout:

```text
Client trust store:
  Root CA                         (pre-installed trust anchor)

Nginx sends in TLS handshake:
  Leaf: app.example.test          (ssl_certificate)
  Intermediate CA                 (follows immediately after leaf)
```

The Root CA normally **does not need** to be sent by Nginx in the certificate chain because clients must already hold the corresponding trust anchor or another trust path they accept.

### 2.1. "Full Chain" Does Not Mean Bundling Every Certificate Found

In standard Nginx configuration, `fullchain.pem` consists of:

```text
-----BEGIN CERTIFICATE-----
... leaf certificate for app.example.test ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... intermediate CA that signed the leaf ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... higher-level intermediate, if needed ...
-----END CERTIFICATE-----
```

**Order matters:** leaf first, followed by the proper intermediates. Never append the private key into the chain file just to bundle files together; keep the private key at its own separately protected path.

Some platforms build chains differently or fetch intermediates automatically, yet you must never rely on a specific browser's workaround to conclude the server is configured cleanly. Test with tools against an explicit trust store.

### 2.2. Intermediate Certificates vs. Root CA

| Type | Who typically holds it | Sent by server? | Role |
|---|---|---|---|
| Leaf/server certificate | Nginx | Yes | Proves server hostname and public key |
| Intermediate CA | Nginx or accompanying chain | Usually yes | Bridges leaf to a trusted CA path |
| Root CA/trust anchor | Client's trust store | Usually no need to send | Root trusted by client |
| Private key | Server/secret store only | **Never sent as a certificate** | Proves key ownership |

A self-signed certificate acting as a root CA is not automatically trusted by browsers. Having Nginx transmit that root during the handshake **cannot force clients to trust it**.

## 3. Fast Identification of the Three Error Groups

| Error group | Common symptom | What needs fixing? |
|---|---|---|
| Expired | `notAfter` has passed; browser reports certificate date invalid | Renew/reissue, deploy new cert, and reload |
| Not yet valid | `notBefore` is in the future relative to client clock | Check clocks and validity dates; reissue if wrong |
| Hostname mismatch | SAN lacks URL hostname; wrong/default certificate served | Match `server_name`/SNI, certificate SAN, and DNS/listener |
| Missing intermediate | Client cannot chain up to trusted root | Send leaf + intermediates in proper order |
| Untrusted root CA | Cert from private CA rejected by client | Configure **client** trust store properly or use trusted CA |
| Key/certificate mismatch | Nginx fails config load or handshake fails | Pair matching certificate and private key |
| Upstream TLS verify failure | Nginx returns 502 despite valid frontend HTTPS | Inspect Nginx → backend TLS, trust, and SNI |

Browsers label certificate errors differently. `curl` often prints a generic certificate verification failure, so inspect further with `openssl` or logs to pinpoint the exact cause.

**Never conclude a certificate is "good" merely because `curl -k` returns HTTP 200.** `-k` skips verification, bypassing the primary check covered in this lesson.

## 4. First Step: Identify Where TLS Terminates

Before editing Nginx files, map the real network path:

```text
Model A:
Browser --HTTPS--> Nginx --HTTP--> Backend

Model B:
Browser --HTTPS--> CDN/LB --HTTP--> Nginx --HTTP--> Backend

Model C:
Browser --HTTPS--> Nginx --HTTPS--> Backend

Model D:
Browser --TLS passthrough--> TCP LB --> Nginx HTTPS
```

- In **A**, the certificate seen by browsers comes directly from the Nginx frontend.
- In **B**, the certificate seen by browsers belongs to the CDN/LB, not the Nginx HTTP origin.
- In **C**, there are **two independent TLS handshakes**: browser verifies Nginx; Nginx may verify the backend.
- In **D**, the TCP LB passes the TLS handshake straight to Nginx, so Nginx still selects the frontend certificate via SNI.

If users hit a bad certificate on a public URL while TLS terminates at a CDN, editing `ssl_certificate` on the Nginx HTTP origin **may change nothing**. Fix the exact TLS endpoint clients connect to.

### 4.1. Check DNS and Multiple Endpoints

```bash
dig app.example.test A
dig app.example.test AAAA
```

Results may return multiple IPs (IPv4/IPv6) or CDN edge addresses. After a deployment, some nodes may serve the new certificate while others still serve the old one.

To test **a specific IP** while preserving SNI and public hostname verification, use `curl --resolve`:

```bash
curl -v \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

`--resolve` steers only the TCP destination to the test IP; the URL stays `app.example.test` so the client uses that hostname for SNI and verification. Replace the sample IP with the actual IP of the endpoint under test.

### 4.2. Never Guess From Certificates on Disk

A file `/etc/nginx/tls/new/fullchain.pem` may look completely valid while running Nginx still serves an old certificate because:

- The instance was not properly reloaded/restarted.
- The virtual server's `ssl_certificate` points to a different file.
- An IPv6 listener or default virtual host selects a different certificate.
- A CDN/LB terminates TLS in front of Nginx.
- Multiple Nginx nodes were updated unevenly.
- Older workers are still draining active TLS connections during graceful reload.

To verify what clients actually receive, inspect **the certificate over the network against the exact hostname/IP/SNI**.

## 5. Error 1: Expired or Not-Yet-Valid Certificates

An X.509 certificate specifies two timestamps:

- `notBefore`: start of validity.
- `notAfter`: end of validity.

If verification time falls outside that range, TLS clients reject the certificate.

### 5.1. Check the Certificate on Disk

```bash
openssl x509 \
  -in /etc/nginx/tls/app/fullchain.pem \
  -noout -dates -serial -subject -issuer
```

Illustrative output:

```text
notBefore=Nov  1 00:00:00 2026 GMT
notAfter=Jan 30 23:59:59 2027 GMT
subject=CN = app.example.test
issuer=CN = Example Intermediate CA
```

Values above are illustrative only. Common OpenSSL builds display certificate timestamps in UTC/GMT. When analyzing incidents, check both **client and server clocks**, paying attention to time zones; certificate times are not Vietnam local time.

**Note:** `openssl x509 -in fullchain.pem` normally reads only **the first certificate** in the PEM file—meaning the leaf if `fullchain.pem` is ordered correctly. It does not inspect every intermediate or prove the server transmits the chain properly.

### 5.2. Check Upcoming Expiration

`openssl x509 -checkend` checks whether a certificate expires within a given future window.

Example for 30 days:

```bash
openssl x509 \
  -in /etc/nginx/tls/app/fullchain.pem \
  -checkend 2592000 \
  -noout
```

`2592000` equals `30 × 24 × 60 × 60` seconds.

- Exit code `0`: the certificate remains valid after that interval based on `notAfter`.
- Non-zero exit code: the certificate has already expired, will expire within that interval, or an error occurred.

Do not rely on `-checkend` alone to declare chain, SAN, or key valid; it checks only expiration per command arguments.

### 5.3. Inspect the Live Certificate Served Over the Network

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  -verify_return_error \
  < /dev/null
```

Options:

- `-connect`: destination address and port.
- `-servername`: SNI guiding Nginx to pick the virtual host.
- `-showcerts`: prints all certificates sent by the server.
- `-verify_hostname`: tells OpenSSL to validate hostname match.
- `-verify_return_error`: exits non-zero if verification fails.
- `< /dev/null`: tests the handshake without waiting for interactive HTTP input.

With OpenSSL, trust-anchor verification depends on the trust store visible to OpenSSL; for private CAs, supply `-CAfile` or `-CApath` explicitly.

Messages may include:

```text
verify error:num=10:certificate has expired
```

However, **one error code is not a complete diagnosis**. Inspect the leaf's `notAfter` **over the live connection**, the SNI sent, and every certificate returned. An expired intermediate can also break chain validation even when the leaf itself has not expired.

### 5.4. Skewed Clocks Create False Validity Errors

If a browser, host, or container has a significantly wrong clock:

- The client may judge a valid cert as not yet valid or expired.
- ACME issuance/renewal flows can hit timestamp/token failures.
- Logs display misleading incident timestamps.

Do not rush to reissue a certificate when certificate dates are valid and only the test machine's clock is skewed. Verify NTP sync and UTC time first.

### 5.5. How to Fix an Expired Certificate

1. Identify the exact hostname, listener, and certificate being served.
2. Identify the issuing CA and management flow: ACME/certbot, ingress, cloud LB, CDN, or enterprise CA.
3. Renew/reissue the certificate **with all required SANs**.
4. Verify the matching private key and complete fullchain file.
5. Place updated files at deployment paths with proper permissions.
6. Run `nginx -t`; if valid, reload **the right instance**.
7. Re-verify the live certificate over the network with hostname/SNI and active verification.
8. Monitor handshake errors, request rates, and rollback readiness.

Never copy private keys or certificates into unmanaged directories just to apply a "quick fix".

## 6. Error 2: Hostname Mismatch

Suppose a client visits:

```text
https://api.example.test/v1/items
```

Yet the server sends a certificate containing only:

```text
Subject Alternative Name:
    DNS:app.example.test
```

That certificate is not valid for `api.example.test` merely because both hostnames resolve to the same IP.

### 6.1. SAN Is the Primary Check

```bash
openssl x509 \
  -in /etc/nginx/tls/api/fullchain.pem \
  -noout -subject -ext subjectAltName
```

Example certificate valid for multiple names:

```text
X509v3 Subject Alternative Name:
    DNS:api.example.test, DNS:api-alt.example.test
```

Most modern HTTPS clients validate hostnames strictly via SAN. **Do not rely on Common Name (CN) in place of SAN** for modern deployments; a CN-only certificate is likely to be rejected.

### 6.2. Typical Mismatch Scenarios

| Client URL | Certificate SAN | Valid hostname match? |
|---|---|---|
| `https://app.example.test` | `DNS:app.example.test` | Yes |
| `https://api.example.test` | `DNS:app.example.test` | No |
| `https://api.example.test` | `DNS:*.example.test` | Usually yes |
| `https://example.test` | `DNS:*.example.test` | No (does not cover apex) |
| `https://v2.api.example.test` | `DNS:*.example.test` | No (does not cover two levels) |
| `https://203.0.113.10` | `DNS:app.example.test` | No |
| `https://203.0.113.10` | `IP Address:203.0.113.10` | Can match if other checks pass |

SANs match **hostname/IP identity**, not ports, URI paths, or query strings. Adding `location /api/` in Nginx cannot make a certificate valid for `api.example.test`.

### 6.3. Wildcards Do Not Match All Subdomain Depths

A certificate carrying SAN:

```text
DNS:*.example.test
```

normally matches `app.example.test` and `api.example.test`, but does not match `example.test` or `v1.api.example.test`.

If a site needs both the apex and one subdomain level:

```text
DNS:example.test
DNS:*.example.test
```

Both SANs must be issued by the CA and validated by clients. Meanwhile, `server_name *.example.test;` in Nginx is a **virtual-host matching rule**, and does not expand certificate SANs.

### 6.4. Missing or Wrong SNI Makes Nginx Pick Another Certificate

If Nginx defines:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate /etc/nginx/tls/default/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default/privkey.pem;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate /etc/nginx/tls/api/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api/privkey.pem;
}
```

a client sending SNI `api.example.test` normally gets the API certificate. A client sending no SNI, or an unmatched name, receives the default certificate.

Test with SNI:

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername api.example.test \
  -showcerts \
  < /dev/null
```

Test without SNI using a tool that supports it:

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -noservername \
  -showcerts \
  < /dev/null
```

`-noservername` requires OpenSSL support. On older builds, omitting `-servername` when `-connect` specifies an IP often serves as a test, though packet inspection of ClientHello is safer when confirming no SNI was sent.

**Do not confuse the default certificate with a domain's dedicated certificate.** Always specify the right SNI when diagnosing a domain.

### 6.5. HTTP Host Cannot Change an Already-Sent Certificate

A client may connect with SNI `app.example.test` and then send HTTP:

```http
GET /v1 HTTP/1.1
Host: api.example.test
```

Because the certificate was already selected **before the HTTP request**, a different Host cannot make Nginx rewind the handshake and swap certificates. HTTP routing may follow Host, while TLS identity remains fixed to the original SNI/default server.

When debugging, log `$ssl_server_name`, `$host`, and `$server_name` separately. Never treat SNI/Host as user or tenant authentication; the backend must authorize requests independently.

### 6.6. Correct DNS Does Not Guarantee Reaching the Right Virtual Host

A domain may have the right A record yet fail because:

- IPv6 listeners are missing while clients prefer AAAA.
- Virtual hosts on that address lack `server_name` for the domain.
- An upstream proxy/CDN in front serves a different certificate.
- Multiple Nginx instances sit behind a load balancer and only a subset updated.
- You tested on a different port than configured in `listen`.

Use `curl --resolve` against each candidate IP while keeping the URL hostname intact to separate DNS/network routing from certificate/vhost problems.

## 7. Error 3: Missing Intermediates or Incomplete Trust Chain

Suppose Nginx sends only the leaf:

```text
Leaf: app.example.test
Issuer: Example Intermediate CA
```

The client trusts a Root CA yet lacks the intermediate and cannot fetch it elsewhere. Consequently, the client fails to build a chain from leaf to root and aborts the handshake.

### 7.1. Observable Symptoms

`openssl s_client` may print messages such as:

```text
verify error:num=20:unable to get local issuer certificate
verify error:num=21:unable to verify the first certificate
```

There is no strict one-to-one mapping between a single line and a single cause. These errors also occur when the trust store lacks the root, a wrong intermediate is served, cross-signing does not match, or CA extensions are misconfigured.

Distinguish among:

- **Missing intermediate:** the server omitted a bridging certificate in the chain.
- **Untrusted root:** the signing root CA or trust anchor is not trusted by the client.
- **Wrong intermediate:** the server sent an intermediate that does not belong to a trusted signing path.
- **Expired intermediate:** an intermediate CA certificate in the chain expired.
- **Chain policy error:** `basicConstraints`, `keyUsage`, EKU, or signature algorithm violates policy.

### 7.2. Inspect Certificates Actually Sent by the Server

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  < /dev/null
```

The `Certificate chain` section and PEM blocks show what the server transmitted. Seeing only the leaf is a strong signal of a missing intermediate **when the leaf was signed by an intermediate and the client requires it to build the chain**.

Do not assume every single-certificate response is broken: a cert might be signed directly by a client's trust anchor, or the client may hold the intermediate locally. Test against a known trust store—ideally reproducing the failing client environment.

### 7.3. Point `ssl_certificate` to a Fullchain

Nginx configuration should reference a file containing leaf + required intermediates:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

If the CA provides `cert.pem` and `chain.pem` separately, build `fullchain.pem` in the **exact order**:

```bash
cat cert.pem chain.pem > fullchain.pem
```

Run this only after confirming both files hold the right PEM leaf and intermediate(s) under your certificate management rules; never blindly concatenate arbitrary files from unverified sources.

Normally omit the root CA from the served chain file. Clients must already trust the root via their trust store or trust-anchor mechanism.

### 7.4. `ssl_certificate` Differs From `ssl_trusted_certificate`

This is easy to confuse:

```nginx
ssl_certificate /etc/nginx/tls/app/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/app/privkey.pem;
ssl_trusted_certificate /etc/nginx/tls/app/trusted-ca.pem;
```

- `ssl_certificate` controls the certificate/chain **sent to TLS clients** during server authentication.
- `ssl_trusted_certificate` configures CAs trusted by Nginx for features like client-cert verification or OCSP response validation depending on setup; **it does not substitute for including intermediates in `ssl_certificate`**.

Thus, when browsers report a missing intermediate, adding `ssl_trusted_certificate` while leaving `ssl_certificate` pointing only to the leaf **will not resolve the error**.

### 7.5. Do Not Distribute Root CAs Arbitrarily

With private PKI, distributing CA trust to clients must follow organizational policy, CA key governance, and device scope. Installing an unvetted root CA into trust stores widens trust excessively.

For public Internet websites, use a certificate issued by a CA trusted by target clients with a proper chain, rather than telling users to "click bypass" or install an unknown CA.

## 8. Common Diagnostic Commands

### 8.1. Inspect Dates and SAN in a Certificate File

```bash
openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -dates
openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -ext subjectAltName
openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -issuer -subject -serial
```

These commands read primarily the first leaf certificate. They are **insufficient** to prove Nginx actually serves the chain or clients verify it.

### 8.2. Inspect the Certificate on a Live HTTPS Endpoint

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  -verify_return_error \
  < /dev/null
```

Note: OpenSSL builds differ in display options and default trust stores. With private CAs, add `-CAfile` pointing to the trusted test root CA. Check **verify return code**, certificate chain, SANs, and expiration dates.

### 8.3. Verify via `curl` With TLS Validation Enabled

```bash
curl -v --noproxy '*' \
  https://app.example.test/
```

To target a specific IP:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

When signed by a private CA, supply the vetted CA:

```bash
curl -v --noproxy '*' \
  --cacert /path/to/approved-root-ca.pem \
  https://app.example.test/
```

**Never use `-k` or `--insecure` as a "fix".** It skips certificate checks for controlled lab inspection only, without proving server verification succeeds.

### 8.4. Distinguishing Output Across Tools

| Tool | What it shows | What it does not prove |
|---|---|---|
| `openssl x509 -in file` | Certificate attributes inside the file | That this certificate is being served |
| `nginx -t` | Syntax and referenced resources loadable | That SAN/expiry/chain will be trusted by clients |
| `openssl s_client -servername ...` | Live TLS handshake and certificate chain | That HTTP routing works if no HTTP was sent |
| `curl -v URL` | TLS validation, HTTP status, body from client view | Exact individual intermediates without deeper inspection |
| `dig` | DNS addresses returned | Which certificate Nginx serves on that address |
| Nginx access log | HTTP request reached handling/logging | That clients finished TLS when no request arrives |
| Nginx error log | TLS, key, upstream, or handshake errors logged | Every browser's client-side rejection detail |

## 9. Configuring Nginx Correctly for Each Role

A normal HTTPS server:

```nginx
http {
    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

This is a **fragment inside the `http` context**, not a complete standalone Nginx config. Running it requires valid `events`, `http`, backend, certificate/private key paths, and permissions.

### 9.1. What `nginx -t` Validates

```bash
nginx -t
```

This catches syntax issues, unreadable cert/key files, and mismatched key pairs. However, **it does not substitute for TLS client verification**: an expired certificate or wrong hostname still passes `nginx -t` as long as Nginx can load it.

In short: **passing `nginx -t` does not prove browsers will trust the certificate.**

### 9.2. Reload the Exact Instance After Replacing Certificates

After updating certificate files, test and reload the running process:

```bash
nginx -t
nginx -s reload
```

This command illustrates the concept. If Nginx runs under systemd, Docker, Kubernetes, or custom `-c`/`-p` paths, manage **that exact instance**. Avoid accidentally reloading a different production Nginx.

After reloading, new workers serve the updated config/certificate while older workers may drain existing connections briefly during graceful transition. **Verify the certificate over the network after reload**, rather than inspecting only files on disk.

### 9.3. Multiple Certificates on One IP

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate /etc/nginx/tls/api/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api/privkey.pem;
}
```

Nginx selects the certificate via SNI. If `api` receives `app`'s certificate, check **SNI**, `server_name`, `listen` directives, and `default_server`, rather than blindly swapping the API file.

### 9.4. IPv4 and IPv6 Are Two Separate Paths to Test

DNS may return:

```text
app.example.test A    203.0.113.10
app.example.test AAAA 2001:db8::10
```

If IPv4 and IPv6 listeners or server blocks fall out of sync, IPv6-preferring clients may get a different certificate than IPv4 clients.

Check both address families and listeners:

```nginx
listen 443 ssl;
listen [::]:443 ssl;
```

Avoid duplicate `default_server` flags on the same address:port. Test real IPv4 and IPv6 connectivity instead of assuming an IPv6 listener exists just because AAAA records exist.

## 10. HTTPS Backends: TLS Can Fail on the Second Hop

A valid HTTPS frontend can still return 502 if Nginx connects to an HTTPS backend and **fails to verify the upstream certificate**.

```mermaid
flowchart LR
    C["Browser"] -->|"TLS #1: verifies app.example.test"| N["Nginx"]
    N -->|"TLS #2: verifies api.internal.test"| B["HTTPS backend"]
```

In this setup:

```text
Browser --HTTPS--> Nginx --HTTPS--> Backend
```

there are two TLS sessions, two certificate identities, and potentially two distinct CA trust stores.

### 10.1. Verified HTTPS Upstream Configuration

```nginx
http {
    upstream api_backend_tls {
        server 10.20.0.21:9443;
        server 10.20.0.22:9443;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass https://api_backend_tls;

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.test;
            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
            proxy_ssl_verify_depth 2;

            proxy_set_header Host api.internal.test;
        }
    }
}
```

Explanation:

- `proxy_pass https://...`: Nginx acts as TLS client toward the upstream.
- `proxy_ssl_server_name on;`: sends SNI when connecting to the backend.
- `proxy_ssl_name api.internal.test;`: name used for SNI and upstream certificate verification.
- `proxy_ssl_verify on;`: enables upstream certificate verification (usually defaults to `off`; enable explicitly for TLS server authentication).
- `proxy_ssl_trusted_certificate ...;`: CA Nginx trusts to verify backend certificates.
- `proxy_ssl_verify_depth`: limits chain verification depth; set according to your PKI.
- `proxy_set_header Host`: HTTP Host sent to the backend; does not automatically enable TLS SNI.

Even when TCP connects to `10.20.0.21`, the backend certificate may carry SAN `DNS:api.internal.test`. Therefore set `proxy_ssl_name` to the proper DNS identity rather than letting verification fall back arbitrarily to an IP or pool name.

### 10.2. Three Errors on the Upstream Hop

| Upstream TLS error | Client-side symptom | Fix |
|---|---|---|
| Backend leaf expired | Nginx may return 502 or gateway error | Renew backend certificate and reload backend TLS |
| Backend SAN mismatches `proxy_ssl_name` | Nginx rejects verification | Align TLS identity name and backend certificate SAN |
| Backend omits intermediate or Nginx lacks private root | Upstream TLS validation fails | Fix backend fullchain or approved trust store on Nginx |

**Never fix this with `proxy_ssl_verify off;` in production.** Doing so lets Nginx connect while abandoning server identity checks, defeating TLS server authentication.

### 10.3. `ssl_trusted_certificate` Does Not Replace `proxy_ssl_trusted_certificate`

The two directives serve distinct roles:

- `ssl_trusted_certificate`: used in the SSL config of **Nginx acting as a TLS server**, for relevant CA verification features.
- `proxy_ssl_trusted_certificate`: CA trusted by **Nginx acting as a TLS client** when verifying HTTP upstream certificates.

If a backend uses a private CA, updating only the frontend's `ssl_certificate` will not make Nginx trust the backend. Inspect trust on the second TLS hop directly.

### 10.4. gRPC and WebSocket

When proxying WebSocket over HTTPS/WSS, the TLS handshake happens before HTTP Upgrade. A bad certificate stops the connection immediately; if the certificate succeeds yet WebSocket still fails, check `Upgrade`, `Connection`, and timeouts.

With `grpc_pass`, upstream TLS settings belong to the gRPC module—such as `grpc_ssl_server_name`, `grpc_ssl_name`, `grpc_ssl_verify`, and `grpc_ssl_trusted_certificate`—which perform parallel functions but **are not interchangeable with `proxy_ssl_*`**. Use the exact directives of the active module/protocol.

## 11. Self-Contained Lab: Simulating Missing Intermediates and Hostname Mismatches

This lab creates a **test root CA**, **test intermediate CA**, and issues a **leaf certificate** for `app.lab.test`. Nginx listens on `127.0.0.1:18443`.

We test sequentially:

1. Nginx sends only the leaf → client trusts root yet **lacks the intermediate** → verification fails.
2. Nginx sends leaf + intermediate → client builds the chain to the specified root CA → verification succeeds.
3. Client requests hostname `other.lab.test` against the cert holding SAN `app.lab.test` → hostname verification fails.
4. Use `-checkend` to detect an upcoming expiration without waiting days to simulate a meaningful check.

**Lab security:** all generated keys stay strictly inside `/tmp/nginx-tls-chain-lab` on the test machine. Never add the lab root CA to production trust stores, never commit private keys to repositories, and never expose lab ports to the Internet.

### 11.1. Prepare Directories

```bash
mkdir -p /tmp/nginx-tls-chain-lab/certs
mkdir -p /tmp/nginx-tls-chain-lab/logs
cd /tmp/nginx-tls-chain-lab/certs
```

The lab assumes Linux with Nginx, modern OpenSSL, and curl. In real runs, cert/key read permissions and log write permissions must allow access for the Nginx user, and paths/ports must not conflict with any production instance.

### 11.2. Create a Test Root CA

```bash
openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -keyout root.key \
  -out root.crt \
  -days 30 \
  -subj "/CN=Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Using `-nodes` leaves the private key unencrypted for unattended lab scripts, **not as a production root CA protection pattern**. In real PKI, root keys require strict protective controls.

`-addext` requires OpenSSL support; on older builds, use an extensions config file instead.

### 11.3. Create a Test Intermediate CA

Create key and CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout intermediate.key \
  -out intermediate.csr \
  -subj "/CN=Lab Intermediate CA"
```

Create intermediate extensions file:

```bash
cat > intermediate.ext <<'EOF'
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Sign intermediate with root:

```bash
openssl x509 -req -in intermediate.csr \
  -CA root.crt -CAkey root.key -CAcreateserial \
  -out intermediate.crt -days 20 -sha256 \
  -extfile intermediate.ext
```

The intermediate carries `CA:TRUE` with `pathlen:0`, prohibiting subordinate CAs beneath it along that path while allowing it to sign leaf certificates.

### 11.4. Create a Leaf for `app.lab.test`

Create key and CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout app.key \
  -out app.csr \
  -subj "/CN=app.lab.test"
```

Create leaf extensions file:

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

Sign leaf with intermediate:

```bash
openssl x509 -req -in app.csr \
  -CA intermediate.crt -CAkey intermediate.key -CAcreateserial \
  -out app.crt -days 7 -sha256 \
  -extfile app.ext
```

Inspect leaf:

```bash
openssl x509 -in app.crt -noout -dates -issuer -subject -ext subjectAltName
```

At creation, the leaf has SAN `DNS:app.lab.test`, signed by the intermediate with a 7-day lifetime. **Never use these self-created certs/keys in production.**

### 11.5. Verify the Trust Path Offline

Before deploying to Nginx, verify the leaf with both root and intermediate supplied:

```bash
openssl verify \
  -CAfile root.crt \
  -untrusted intermediate.crt \
  -verify_hostname app.lab.test \
  app.crt
```

If creation succeeded and OpenSSL supports those flags, output reads:

```text
app.crt: OK
```

This checks **the chain you explicitly passed**; it does not yet prove Nginx is configured to send the intermediate to clients.

### 11.6. Intentionally Configure Nginx Without the Intermediate

Create `/tmp/nginx-tls-chain-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-tls-chain-lab/nginx.pid;
error_log /tmp/nginx-tls-chain-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    server {
        listen 127.0.0.1:18443 ssl default_server;
        server_name app.lab.test;

        # INTENTIONALLY BROKEN in step 1: sends leaf only.
        ssl_certificate /tmp/nginx-tls-chain-lab/certs/app.crt;
        ssl_certificate_key /tmp/nginx-tls-chain-lab/certs/app.key;

        default_type text/plain;
        location / {
            return 200 "hello from app.lab.test\n";
        }
    }
}
```

Test syntax:

```bash
nginx -t \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

If valid and the port is free, start the **isolated test instance**:

```bash
nginx \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

`nginx -t` still **reports success** despite the missing intermediate because Nginx loads the leaf/key pair without knowing whether client trust stores can build the chain. This is exactly the symptom to demonstrate.

### 11.7. Test Connecting When the Intermediate Is Missing

Curl trusts only the lab root CA:

```bash
curl --noproxy '*' -v \
  --resolve app.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-tls-chain-lab/certs/root.crt \
  https://app.lab.test:18443/
```

Expectation: when the server sends only the leaf and the client lacks the intermediate, TLS verification normally fails because no chain can be built from leaf to the trusted root.

Inspect closely with OpenSSL:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -CAfile /tmp/nginx-tls-chain-lab/certs/root.crt \
  -verify_hostname app.lab.test \
  -verify_return_error \
  -showcerts \
  < /dev/null
```

In the output, the server's certificate list contains only `app.crt`. Some clients/frameworks download or cache intermediates automatically; interpret test outcomes against the exact trust store and lab setup.

### 11.8. Fix With Properly Ordered Fullchain

Build the fullchain file:

```bash
cd /tmp/nginx-tls-chain-lab/certs
cat app.crt intermediate.crt > fullchain.pem
```

Change **only one line** in the lab Nginx config:

```nginx
ssl_certificate /tmp/nginx-tls-chain-lab/certs/fullchain.pem;
```

Keep unchanged:

```nginx
ssl_certificate_key /tmp/nginx-tls-chain-lab/certs/app.key;
```

Test and reload the lab instance:

```bash
nginx -t \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/

nginx -s reload \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

Re-run the `curl --cacert root.crt` command from earlier. With valid chain and SAN, the client verifies successfully and receives:

```text
hello from app.lab.test
```

This is the key takeaway: **no need to swap the lab root CA or disable verification; simply configure the server to send the trusted intermediate along the chain**.

### 11.9. Test a Hostname Mismatch Error

Client requests a different name:

```bash
curl --noproxy '*' -v \
  --resolve other.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-tls-chain-lab/certs/root.crt \
  https://other.lab.test:18443/
```

In the lab, Nginx has one TLS server and one leaf certificate carrying SAN `app.lab.test`. `other.lab.test` is **not in the SAN**, so clients enforcing hostname checks reject the connection even though root and intermediate are valid.

The proper fix issues a certificate covering the needed hostname or configures the matching virtual server/certificate—**not** disabling hostname verification.

### 11.10. Test Upcoming Expiration Warnings Without Waiting

The lab leaf expires in 7 days. Check an 8-day horizon:

```bash
openssl x509 \
  -in /tmp/nginx-tls-chain-lab/certs/app.crt \
  -checkend 691200 \
  -noout
```

`691200` seconds = 8 days. For a newly created 7-day leaf, this check reports that it will no longer be valid after 8 days and exits non-zero.

This tests **upcoming expiration**, rather than issuing an already-expired cert. In environments with skewed clocks or pre-existing certs, read the actual `notAfter` timestamp to interpret properly.

### 11.11. Stop the Lab and Protect Keys

```bash
nginx -s quit \
  -c /tmp/nginx-tls-chain-lab/nginx.conf \
  -p /tmp/nginx-tls-chain-lab/
```

Only after confirming the lab instance has stopped should you remove the test directory safely. `root.key`, `intermediate.key`, and `app.key` are private keys—never publish them or reuse them elsewhere.

## 12. Safely Renewing and Deploying Certificates

Short-lived certificates limit exposure if a private key leaks, yet require reliable automated renewal. Production HTTPS systems need a monitored **issuance/renewal, deployment, and verification** lifecycle.

### 12.1. Certificate Renewal Is More Than Generating New Files

A typical cycle includes:

```mermaid
flowchart TD
    A["Monitor expiration date"] --> B["ACME / CA renews certificate"]
    B --> C["Verify SAN, dates, chain, key"]
    C --> D["Deploy new files to exact TLS endpoint"]
    D --> E["Run nginx -t on target instance"]
    E --> F{"Config valid?"}
    F -->|No| G["Keep old version / roll back files"]
    F -->|Yes| H["Reload target instance"]
    H --> I["Check live cert with SNI, hostname, and chain"]
    I --> J["Monitor errors/latency, finalize change"]
```

When certificates are managed by a CDN, LB, or cloud certificate manager, deployment and reload occur at that platform instead of the Nginx origin. Avoid running two uncoordinated renewal processes against the same domain/endpoint.

### 12.2. ACME Challenges Must Match DNS and Topology

Common ACME challenge types:

| Method | Idea | Key conditions |
|---|---|---|
| HTTP-01 | CA fetches token over HTTP for the domain | Port 80 / challenge route forwarding must hit the right responder |
| DNS-01 | CA verifies a TXT record in DNS | Permission to update DNS TXT; typically required for wildcards |
| TLS-ALPN-01 | CA probes TLS-ALPN over HTTPS | Port 443 infrastructure and ALPN challenge handling supported |

Do not assume a global HTTP → HTTPS redirect automatically works with every proxy challenge layout. Test your system's ACME pipeline. In particular, wildcard issuance normally requires DNS-01 or another CA-supported validation, not single-host HTTP-01.

### 12.3. Renewal With certbot: Operational Example

Where certbot manages certificates, inspect current state:

```bash
certbot certificates
```

Test renewal safely with dry-run/staging where appropriate:

```bash
certbot renew --dry-run
```

These commands are **operational examples**. Do not run them in production before verifying plugin type, permissions, paths, ACME account, and reload hooks. `--dry-run` exercises a simulated flow against ACME staging; it does not fully guarantee live deployment of future real certificates.

After a real certificate updates, run a reliable deploy hook to **reload the exact TLS endpoint** and test the certificate over the network. A passing `certbot renew` does not ensure every reverse proxy, node, and CDN edge is serving the new certificate.

### 12.4. Deploy With Rollback Readiness

A safe procedure:

1. Stage new cert/key/fullchain files inside a managed, permission-restricted area.
2. Validate dates, SANs, issuer, chain, and key pairing before swapping active paths.
3. Update paths/symlinks/secrets atomically; avoid mixing a new leaf with an old private key.
4. Run `nginx -t` before reloading.
5. Reload the right instance and verify over the network.
6. Retain rollback capability in case clients distrust the new cert, SANs are missing, or CA chains are incompatible.
7. Monitor TLS errors across both IPv4/IPv6, every Nginx node, and any HTTPS upstreams.

Never overwrite a PEM file partially in place while Nginx might read it mid-write. Prevent certificate and private key updates from getting out of sync.

## 13. Monitoring Certificates Before Users Report Outages

Checks and metrics worth tracking:

| Signal | Purpose |
|---|---|
| `notAfter` of live served public certificate | Alert ahead of expiration |
| `notBefore` and client/server clocks | Catch not-yet-valid certificates |
| SAN coverage per public hostname | Ensure new domains remain covered |
| Intermediate chain sent by server | Prevent client-specific trust errors |
| Issuer/serial/fingerprint | Spot nodes lagging on old certificates |
| TLS verification across IPv4 and IPv6 | Spot listener skew |
| TLS verification per LB/Nginx node | Spot incomplete rollouts |
| Handshake failure rate | Detect sudden TLS regressions |
| Upstream certificate expiration | Prevent second-hop 502 gateway errors |
| ACME renewal and deploy hook status | Catch renewed-on-disk-but-undeployed certs |

A multi-stage alert schedule (for instance 30/14/7 days remaining plus urgent critical thresholds) helps catch problems early. Exact thresholds depend on cert lifetime, ACME schedule, SLA, and response time. Monitor **both disk/issued artifacts** and **live served certificates**, never just one.

### 13.1. Why Track Fingerprints and Serial Numbers?

If a renewed cert deploys to four of five Nginx instances while one node stays on the old cert, HTTP content checks can pass 200 across all nodes while some clients fail depending on load balancing.

Checking the serial/fingerprint and `notAfter` **on connections to each node** catches uneven rollouts immediately.

### 13.2. Read TLS Logs at the Right Phase

You can configure:

```nginx
log_format tls_trace
    'client=$remote_addr '
    'sni="$ssl_server_name" '
    'host="$host" server="$server_name" '
    'tls="$ssl_protocol" cipher="$ssl_cipher" '
    'status=$status upstream="$upstream_addr" '
    '"$request"';
```

This goes in `http`. Access logs normally record lines only once an HTTP request reaches logging; **when a client rejects a certificate before sending HTTP**, standard access logs may not capture the failure reason. Error logs and client-side probes provide the real evidence.

Messages like `certificate verify failed` when Nginx connects as TLS client to an upstream appear in the error log and produce 502s, distinct from browsers rejecting frontend certificates.

## 14. Production Incident Troubleshooting Runbooks

### 14.1. Browser Reports "certificate expired"

1. Identify the exact hostname and IP address clients hit, including any CDN/LB.
2. Probe with SNI and HTTPS verification to read live `notAfter` over the network.
3. Determine whether the expired certificate is the **leaf or an intermediate**.
4. Check client clock; compare in UTC.
5. If genuinely expired: renew/reissue with the proper SANs and chain.
6. Verify key pair, PEM files, and `nginx -t` on the exact Nginx instance.
7. Reload/deploy to the right TLS endpoint.
8. Re-verify from multiple networks and both IPv4/IPv6 while watching error metrics.

### 14.2. Browser Reports "wrong name / common name invalid"

1. Record the full URL hostname, not merely an IP.
2. Test with SNI via `openssl s_client -servername`.
3. Inspect the SANs in the certificate actually returned.
4. Audit `server_name`, `listen`, `default_server`, and certificate paths.
5. Inspect DNS A/AAAA/CDN records and individual backend nodes.
6. Issue/fix the certificate to cover the URL hostname, or fix the vhost selecting the certificate.
7. Re-verify both TLS validation and HTTP routing; HTTP Host cannot alter an already-chosen certificate.

### 14.3. Client Reports "unable to get local issuer"

1. Inspect the sent chain via `-showcerts`.
2. Check the leaf's issuer and whether the matching intermediate appears in the chain.
3. Verify PEM order: leaf first, intermediates after.
4. Identify the test client's trusted roots.
5. If missing an intermediate, point `ssl_certificate` to a valid fullchain.
6. If missing a trusted root, verify the issuing CA and update trust stores through approved policy; never ask users to disable verification.
7. Re-test from a clean client with an explicit trust store.

### 14.4. Frontend HTTPS Succeeds Yet API Returns 502

1. Test frontend TLS using `curl -v` without skipping verification.
2. Inspect the Nginx error log for upstream connection errors.
3. If upstream uses HTTPS: inspect `proxy_ssl_server_name`/`proxy_ssl_name` and backend certificates.
4. Check `proxy_ssl_trusted_certificate`, verify depth, and the backend's sent chain.
5. If no TLS errors appear: troubleshoot upstream DNS, ports, networking, timeouts, and backend health.
6. Do not blindly replace frontend certificates for every 502.

### 14.5. Only a Subset of Users Sees Errors

Inspect differences across:

- IPv4 vs. IPv6.
- Browser/OS versions and trust stores.
- CDN PoPs or load balancer nodes.
- Whether SNI was sent.
- One alias domain missing from SAN.
- Unreloaded Nginx nodes.
- Root CA additions/removals between old and new clients.
- Corporate TLS-inspection proxies, where permitted and verified.

**Never declare a site healthy everywhere just because `curl` passed on one host.** Chain and trust issues are heavily client-dependent.

## 15. Error Signatures and Diagnostic Clues

| Symptom | Possible cause | Primary evidence |
|---|---|---|
| `NET::ERR_CERT_DATE_INVALID` or equivalent | Leaf/intermediate expired, not yet valid, or skewed clock | Live `-dates` over the wire, UTC clock |
| `NET::ERR_CERT_COMMON_NAME_INVALID` or equivalent | SAN mismatches URL hostname, wrong cert chosen by SNI | `-ext subjectAltName`, `-servername`, DNS/listener |
| `NET::ERR_CERT_AUTHORITY_INVALID` | Untrusted CA, missing chain, or trust policy | `-showcerts`, active trust store/CA |
| `curl: (60) SSL certificate problem` | General verification failure | `curl -v`, OpenSSL verify, SAN/chain/dates |
| `verify error:num=10` | A certificate in the path expired | Identify which leaf/intermediate expired |
| `unable to get local issuer certificate` | Missing intermediate or missing root CA | Server chain, trusted root |
| `nginx -t` private key mismatch error | Key does not match certificate | Verify key/cert match and file permissions |
| Nginx serves old cert after renewal | Missing reload, wrong path, or lagging node | Live network fingerprint, config + worker check |
| Only API domain gets default cert | SNI/`server_name`/listener mismatch | SNI/Host/`default_server` |
| Only IPv6 fails | Different AAAA target or IPv6 TLS vhost | IPv6 test and served certificate |
| Public HTTPS valid, upstream returns 502 | Bad upstream cert or missing trust store | Error log, `proxy_ssl_*` |
| WebSocket `wss://` fails to connect | Wrong TLS identity or HTTP Upgrade failure | Separate TLS failure from HTTP Upgrade |
| Older browsers fail chain checks | Different CA/trust paths or missing alternate chain | Test target client and root store |
| Redirect URL sends user to uncovered domain | App/Nginx generates redirect to hostname absent from SAN | `Location` header and target URL's cert |

Certificate errors during the TLS handshake often **produce no HTTP status code**. Do not hunt for HTTP 404/500 logs to explain handshake rejections.

## 16. "Quick Fixes" to Avoid

### 16.1. Using `curl -k` and Calling It Healthy

```bash
# Lab-only check that skips verification; does NOT prove valid HTTPS:
curl -k https://app.example.test/
```

`curl -k` can still return 200 when certificates are expired, mismatched, or untrusted. Use only during controlled diagnosis, **never as production acceptance criteria**.

### 16.2. Turning Off Upstream Verification

```nginx
# Never use in production to hide upstream TLS errors:
proxy_ssl_verify off;
```

Without server authentication, connections remain encrypted yet fail to confirm backend identity. This does not fix broken SANs, CAs, or intermediates.

### 16.3. Adding Root CA to Fullchain Expecting Clients to Trust It

A root CA sent by a server does not grant itself trust-anchor status. Clients govern trust locally. A certificate chain cannot self-assert "trust me".

### 16.4. Setting Only `ssl_trusted_certificate` to Fix Missing Intermediates

`ssl_trusted_certificate` does not replace sending the chain via `ssl_certificate`. Verify the actual certificate chain configured to be served.

### 16.5. Changing HTTP Host Expecting the TLS Certificate to Swap

The certificate is already chosen during the TLS handshake via SNI/default server. HTTP Host arrives afterwards and cannot re-serve a different certificate on that connection.

### 16.6. Renewing a Cert Without Verifying Deployment

A successful ACME job does not prove:

- Nginx reloaded.
- All nodes received the updated file.
- The new file carries all required SANs.
- Fullchain includes intermediates.
- The new cert pairs with the active private key.
- Clients actually connect to the updated TLS endpoint.

Always verify live over the network and keep independent expiration monitoring.

## 17. Applied Exercises

### Exercise 1. New File on Disk, Old Cert Seen in Browser

**Scenario:** `openssl x509 -in /etc/nginx/tls/app/fullchain.pem -noout -dates` shows valid future dates, yet browsers report expired.

**Answer:** Nginx may not have reloaded, points to another path, DNS/CDN routes to a different TLS endpoint, or a cluster node is stale. Inspect the live cert over the network using SNI and identify the responding IP/node.

### Exercise 2. Wrong Hostname Even When IP Is Right

**Scenario:** `api.example.test` and `app.example.test` both point to `203.0.113.10`. Clients calling API receive a cert containing only `DNS:app.example.test`.

**Answer:** Sharing an IP does not make app's SAN valid for API. Issue a certificate with matching SAN or adjust SNI/vhost selection so the API server serves its proper certificate.

### Exercise 3. Single-Level Wildcard Certificate

**Scenario:** Certificate `DNS:*.example.test` is used for `v1.api.example.test`.

**Answer:** A single-label wildcard does not cover two subdomain labels deep. Issue a SAN covering `v1.api.example.test` or adjust certificate/domain structure.

### Exercise 4. Expired or Clock Skew?

**Scenario:** A certificate has `notBefore` today in UTC, while a device whose clock lags two days reports "not yet valid".

**Answer:** Check device clock/NTP synchronization. If the cert truly isn't valid yet in accurate UTC time, review issuance/rollout timing. Never assume "expired" solely from generic date warnings.

### Exercise 5. Missing Intermediate

**Scenario:** Nginx `ssl_certificate` points to an intermediate-signed leaf; the client trusts only the root and lacks the intermediate.

**Answer:** Build/deploy `fullchain.pem` with leaf followed by intermediate in order, reload, and re-verify over TLS. Never embed the private key in the chain.

### Exercise 6. Untrusted Root

**Scenario:** The server sends leaf, intermediate, and self-signed root together, yet public browsers still reject it.

**Answer:** Sending a root does not force browsers to trust it. Obtain a certificate from a CA trusted by target browsers, or distribute private CA trust via approved client policy.

### Exercise 7. `nginx -t` Passes

**Scenario:** Nginx loads its config cleanly, yet browsers reject the cert due to missing hostname SAN.

**Answer:** `nginx -t` does not perform client hostname verification. Test live with `openssl s_client -verify_hostname`, `curl`, and inspect the served cert's SANs.

### Exercise 8. Wrong SNI

**Scenario:** Nginx hosts two HTTPS virtual servers on one IP. Running `openssl s_client -connect IP:443` shows the default server's certificate.

**Answer:** Pass `-servername <hostname>` to send proper SNI. Seeing the default cert without SNI does not prove the domain's virtual host is misconfigured.

### Exercise 9. Frontend Valid, Backend TLS Fails

**Scenario:** Browsers verify the frontend successfully, while Nginx returns 502 on `proxy_pass https://backend_pool;`.

**Answer:** Inspect the error log and second-hop TLS settings: `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, trusted CA, and backend cert/chain. Do not focus solely on frontend certs.

### Exercise 10. Does `ssl_trusted_certificate` Auto-Append Chain Sent to Browsers?

**Answer:** No. It does not replace `ssl_certificate` with a fullchain sent to clients. Check directive roles on the Nginx server and verify with `openssl s_client -showcerts`.

### Exercise 11. Only IPv6 Fails

**Scenario:** Curl over IPv4 receives the new certificate; IPv6 receives the old certificate.

**Answer:** Inspect AAAA records, IPv6 listeners, IPv6 `default_server`/virtual hosts, and responding nodes. Updating one IPv4 vhost file does not guarantee IPv6 paths use the same config.

### Exercise 12. `certbot renew` Succeeds Yet TLS Still Errors

**Answer:** Check deploy hooks/reloads, symlink/secret paths, certificate chains, and the live certificate on every endpoint. Issuance/renewal success does not guarantee active deployment.

### Exercise 13. Using `curl --resolve`

**Question:** Why is `curl --resolve app.example.test:443:IP https://app.example.test/` better than `curl https://IP/` when testing a vhost?

**Answer:** The former keeps the hostname in the URL for SNI and certificate verification while targeting a specific IP. The latter puts an IP literal as the URL identity, omitting DNS SNI and demanding an IP SAN on the cert.

### Exercise 14. Chain Complete Yet Failing for Some Clients

**Answer:** Root trust paths may differ, older CAs may be deprecated/distrusted, client clocks may skew, or EKU/algorithm requirements may vary. Test against the target client's trust store and OS/browser rather than disabling verification.

### Exercise 15. Expired Certificate Still Returns 200

**Scenario:** `curl -k` gets 200 from an endpoint with an expired certificate.

**Answer:** `-k` bypassed certificate validation, so HTTP 200 does not indicate valid TLS identity. Renew/reissue and test without `-k`.

## 18. Incident Closure Checklist

- [ ] Identified the **exact TLS termination point**: Nginx, CDN, LB, or HTTPS upstream.
- [ ] Recorded exact hostname, port, IP, IPv4/IPv6, and SNI.
- [ ] Inspected the certificate **actually sent over the network**, not merely files on disk.
- [ ] Checked `notBefore`, `notAfter`, and UTC clocks.
- [ ] Verified certificate SAN covers the requested URL hostname.
- [ ] Checked default server behavior and no-SNI behavior.
- [ ] Verified leaf, intermediate(s), and root/trust anchor against client policy.
- [ ] Confirmed `ssl_certificate` lists leaf before intermediate(s), with private key protected separately.
- [ ] Confirmed `ssl_trusted_certificate` is not misused in place of a client-facing chain file.
- [ ] Verified matching key pair and passing `nginx -t`.
- [ ] Reloaded **the right instance** and re-verified the live certificate over the network after reload.
- [ ] Verified across all Nginx nodes/PoPs/CDNs and both IPv4/IPv6 where applicable.
- [ ] For HTTPS upstreams, verified `proxy_ssl_server_name`, `proxy_ssl_name`, CA, and verify policy.
- [ ] Never disabled hostname/CA checks via `-k` or `proxy_ssl_verify off` to mask failures.
- [ ] Confirmed HTTP routing/backend health **after TLS verification passed**.
- [ ] Configured expiration monitoring, renewal automation, deploy hooks, and TLS error alerts.
- [ ] Documented rollback procedure and tracked certificate/serial/fingerprint history per endpoint.

## 19. Summary

The three certificate errors—**expiration, hostname mismatch, and missing trust chains**—have distinct diagnostic steps and fixes:

- **Expired / not yet valid:** check `notBefore`/`notAfter`, clocks, and the live certificate; renew/reissue and deploy to the exact TLS endpoint.
- **Hostname mismatch:** compare SAN against the URL hostname; inspect SNI, `server_name`, `default_server`, and DNS/listeners; issue a matching certificate instead of trying to "fix" TLS with HTTP Host.
- **Missing chain or untrusted CA:** inspect leaf/intermediates sent by the server and root CAs trusted by clients; configure `ssl_certificate` with a properly ordered fullchain or update trust stores by policy.

Every check must target **the right TLS hop**. An Nginx frontend with a valid certificate can still hit upstream TLS errors toward an HTTPS backend if the upstream CA/SNI/certificate is invalid. Conversely, public certificate failures may belong to a CDN or LB in front of Nginx rather than the origin.

Finally, an HTTPS incident is resolved only when **clients verify the certificate cleanly, HTTP routing works as intended, and monitoring/safeguards reduce recurrence**. Passing `nginx -t` or getting HTTP 200 with TLS verification disabled is never sufficient proof.

## References

- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — ngx_http_ssl_module: ssl_certificate](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_certificate)
- [NGINX — ngx_http_ssl_module: ssl_trusted_certificate](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_trusted_certificate)
- [NGINX — ngx_http_proxy_module: proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)
- [NGINX — ngx_http_proxy_module: proxy_ssl_server_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name)
- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/)
- [OpenSSL — verify manual](https://docs.openssl.org/master/man1/openssl-verify/)
- [OpenSSL — x509 manual](https://docs.openssl.org/master/man1/openssl-x509/)
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [RFC 6125 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc6125)
