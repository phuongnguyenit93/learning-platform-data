# TLS Errors Caused by SNI, Certificate Chains, and Upstream Verification

A website can resolve DNS cleanly and open TCP port 443 yet still fail TLS because Nginx selects the wrong certificate, the certificate does not match the hostname, an intermediate CA is missing, or Nginx does not trust the HTTPS backend's certificate. These failures surface in different ways: browsers report certificate name mismatch, `curl` reports `unable to get local issuer certificate`, Nginx logs `upstream SSL certificate verify error`, or the reverse proxy returns 502.

This lesson belongs to the **Troubleshooting** chapter of the **NETWORK_PROXY_NGINX** module. It focuses on determining whether the fault lies in client-to-Nginx TLS or Nginx-to-upstream TLS, then checking SNI, hostnames, certificate chains, trust stores, and upstream verification settings. You will practice using OpenSSL, `curl`, and Nginx directives in a lab environment.

After this lesson, you will be able to:

- Explain SNI and how Nginx selects a certificate upon receiving a TLS ClientHello.
- Distinguish SNI, HTTP `Host`, certificate subject/SAN, and the upstream name to verify.
- Read certificate chains and spot missing intermediates, wrong ordering, expiry, or untrusted CAs.
- Inspect client-to-Nginx TLS and Nginx-to-upstream TLS as two independent connections.
- Configure `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and `proxy_ssl_trusted_certificate`.
- Use OpenSSL and `curl` to reproduce errors, gather evidence, and verify fixes.
- Handle mTLS, certificate rotation, and common TLS failures without disabling verification in production.

## 1. Identifying Which TLS Connection Is Failing

### 1.1. Two TLS Sessions in a Reverse Proxy

When Nginx terminates client TLS and proxies to an HTTPS backend, two separate handshakes occur:

~~~text
Browser / curl
      |
      | TLS session A
      | SNI = api.example.test
      v
Nginx :443
      |
      | TLS session B
      | SNI = catalog.internal.example
      v
Backend HTTPS :8443
~~~

TLS session A protects the client-to-Nginx connection. Nginx presents the certificate for the public hostname, e.g., `api.example.test`. Errors on this leg are typically observed directly by the client.

TLS session B protects the Nginx-to-backend connection. Nginx acts as a TLS client, so it must send the appropriate SNI and verify the backend certificate against configured CA/hostname rules. Errors on this leg appear in the Nginx error log and can cause clients to receive 502.

Never assume that because client-facing TLS works, upstream TLS works too. The two sessions can use different hostnames, certificates, CAs, protocols, and trust stores.

### 1.2. Isolating by Symptom

| Symptom | First Connection to Check |
|---|---|
| Browser reports invalid certificate before page loads | Client → Nginx or fronting TLS terminator |
| `curl https://api.example.test` reports hostname mismatch | Certificate presented at public endpoint and SNI sent by client |
| Page loads yet API through Nginx returns 502 | Nginx → upstream, or another connection/protocol error |
| Nginx logs `upstream SSL certificate verify error` | Backend certificate chain/hostname/trust |
| Direct call to HTTPS backend works yet proxy fails | SNI, CA bundle, hostname verify, or client certificate in Nginx |
| Only one hostname on the same IP returns the wrong certificate | SNI/`server_name`/default server and certificate selection |

Record URL, hostname, port, timestamp, client source, response status, and error logs. Testing by IP can yield different results than testing by hostname because SNI and hostname verification depend on the target name.

### 1.3. Standard Diagnostic Sequence

Follow this order so you do not alter multiple factors at once:

1. Confirm DNS/IP address and TCP reachability.
2. Send the exact SNI to the exact IP and retrieve the certificate the server actually presents.
3. Inspect SAN/hostname, validity dates, and issuer of the leaf certificate.
4. Confirm the server sends all intermediate certificates in proper chain order.
5. Determine whether the client trust store trusts the root CA.
6. If the fault is upstream, check the SNI/hostname/CA Nginx uses to verify the backend.
7. Update configuration, run `nginx -t`, perform a controlled reload, and re-run the same test case.

Never use `curl -k` or disable upstream verification as a fix. You may use it once in a lab to isolate verification issues, but that result does not prove the connection is secure.

## 2. TLS Handshake and the Role of SNI

### 2.1. SNI Is Sent Before the HTTP Request

SNI (Server Name Indication) is an extension inside the TLS ClientHello. The client sends its intended hostname so the server can select the right certificate when multiple hostnames share an IP/port.

The TLS handshake happens before Nginx reads the HTTP request. Therefore, the HTTP `Host` header is not yet present when Nginx must present a certificate. Nginx cannot use the HTTP `Host` header to pick a certificate for an already-underway handshake.

Example with two names sharing an IP:

- `shop.example.test` needs a certificate with a matching SAN.
- `api.example.test` needs another certificate or a SAN certificate covering both.

The client sends SNI `api.example.test`; Nginx selects the matching TLS server config/certificate. Only after the handshake completes does the HTTP request carry the `Host` header.

### 2.2. How Nginx Selects the Server and Certificate

Nginx first matches listener address/port; SNI helps select the matching server block during the TLS phase. If SNI is absent or matches no name, the certificate of the default server for that address/port may be presented.

Example:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://shop_backend;
    }
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;

    location / {
        proxy_pass http://api_backend;
    }
}
~~~

If a client sends an SNI other than those two hostnames, Nginx can present the listener's default server certificate. That typically causes hostname mismatch even when DNS points to the right IP.

You can declare an explicit default server to manage unmatched requests. On Nginx versions supporting `ssl_reject_handshake` (1.19.4+), handshakes lacking a matching server name can be rejected:

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_reject_handshake on;
}
~~~

If you must support legacy clients without SNI or default hostnames, design a default certificate/server for compatibility instead of enabling rejection mechanically.

### 2.3. SNI vs. HTTP Host

| Component | Timing / Location | Purpose |
|---|---|---|
| DNS hostname | Pre-connection | Resolves destination address |
| SNI | TLS ClientHello | Selects TLS virtual server/certificate |
| Certificate SAN | Inside server-presented certificate | Verifies server identity |
| HTTP Host | Post-TLS handshake | Selects HTTP virtual host/routing |
| Upstream SNI | Nginx-to-backend TLS handshake | Selects TLS certificate/server at backend |
| `proxy_ssl_name` | Nginx proxy module config | Name used for SNI (when enabled) and upstream cert verification |

A request can carry the right HTTP `Host` yet wrong SNI, causing Nginx to present a different certificate before seeing `Host`. Conversely, an upstream may receive the right HTTP `Host` yet fail TLS handshake because Nginx sent the wrong SNI.

In reverse proxy config, `proxy_set_header Host ...` controls the HTTP `Host` sent to the backend; it does not automatically override `proxy_ssl_name`.

### 2.4. Testing SNI with OpenSSL

Use `-servername` to send SNI explicitly:

~~~bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.example.test \
  -showcerts \
  -verify_return_error
~~~

Replace IP and hostname with lab values. Inspect the certificate chain, subject/issuer, and verify result. `-showcerts` displays certificates sent by the server during the handshake; it does not prove the chain is trusted.

Compare against a handshake without SNI:

~~~bash
openssl s_client -connect 203.0.113.20:443 -showcerts
~~~

If the presented certificate differs, the server selects certificates via SNI. The no-SNI result is useful for checking the default server, though it does not accurately simulate clients accessing normal hostnames.

### 2.5. Testing SNI Before DNS Cutover

Use `curl --resolve` to force a hostname to a specific IP while preserving URL hostname, SNI, and HTTP `Host`:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.20 \
  https://api.example.test/health
~~~

This helps test new nodes before updating DNS or compare multiple edge IPs. Using a URL like `https://203.0.113.20/` with only a `Host` header prevents curl from sending the intended SNI and causes hostname verification to check the IP instead.

## 3. Certificate Hostnames and SANs

### 3.1. Subject and Subject Alternative Name

Leaf certificates must include a Subject Alternative Name (SAN) matching the hostname verified by the client or Nginx. Do not rely on Common Name (CN) as a replacement for SAN in modern systems.

Example SANs:
- `DNS:api.example.test`
- `DNS:shop.example.test`
- `DNS:*.apps.example.test`

Wildcards normally cover exactly one leftmost hostname label. `*.apps.example.test` matches `api.apps.example.test`, yet does not match `v1.api.apps.example.test` or `apps.example.test`.

Hostname verification checks the target name against SAN entries per TLS client rules. A certificate can have a valid chain and valid dates yet still be rejected due to SAN mismatch.

### 3.2. Inspecting SAN, Issuer, and Validity Dates

~~~bash
openssl x509 -in server-leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

Check:
- Subject/SAN includes the right hostname.
- Issuer is the expected CA.
- `notBefore` and `notAfter` are valid against system time.
- Fingerprint matches the newly issued/deployed certificate.
- Certificate was not swapped between staging and production.

Skewed system clocks can make certificates appear not yet valid or expired from the client's perspective. Compare UTC clocks across client, Nginx host, and backend.

### 3.3. Common Hostname Errors

| Error | Example | Fix |
|---|---|---|
| SAN missing hostname | Client calls `api.example.test`, SAN lists only `www.example.test` | Reissue certificate with proper SAN |
| Wildcard not deep enough | SAN `*.example.test`, client calls `v2.api.example.test` | Issue specific SAN or right-level wildcard |
| Upstream uses internal name while cert has public name | Nginx verifies `catalog.service.local`, cert has `catalog.example.com` | Use SAN hostname present in cert with matching route/DNS |
| SNI mismatch | Nginx sends default SNI differing from backend vhost | Set `proxy_ssl_server_name on` and right `proxy_ssl_name` |
| Accessed by IP | Certificate has DNS SANs only, no IP SAN | Access via DNS name; do not force IP hostname checks |
| Stale certificate on one node | One edge returns new cert, another returns old cert | Check distribution, reload, and every node/LB target |

### 3.4. Verifying Hostnames with OpenSSL and curl

If OpenSSL supports `-verify_hostname`, verify the specific hostname with trusted CA:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile trusted-roots.pem
~~~

With `curl`, hostname verification uses the URL. If using a custom CA:

~~~bash
curl --cacert trusted-roots.pem \
  https://api.example.test/health
~~~

Never keep `-k`/`--insecure` in final verification tests. If tests only pass with `-k`, record it as an unresolved trust/hostname/chain failure.

## 4. Certificate Chains and Trust Stores

### 4.1. Components of a Certificate Chain

A TLS server typically presents:
1. **Leaf/server certificate:** certificate whose SAN matches the hostname requested by the client.
2. **Intermediate CA certificate(s):** intermediate CAs signing the leaf or next intermediate.
3. **Root CA:** trust anchor trusted by the client; typically already in the client's trust store so the server does not need to send it.

The chain must link from the leaf through intermediates to a root CA the client trusts. Servers omitting intermediates often cause some clients to fail with `unable to get local issuer certificate` or `unable to verify the first certificate`, even while another browser succeeds via cached intermediates or AIA fetching.

### 4.2. Fullchain File Ordering

The certificate file used by Nginx in `ssl_certificate` should place the leaf first, followed by intermediate certificate(s):

~~~text
-----BEGIN CERTIFICATE-----
[leaf certificate for api.example.test]
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
[intermediate CA certificate]
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
[another intermediate if required]
-----END CERTIFICATE-----
~~~

Never put private keys inside the fullchain file. The root CA normally does not need to be appended to the server-sent chain. Use the exact bundle issued by the CA and confirm order via subject/issuer rather than guessing from filenames like `cert.pem`, `chain.pem`, or `bundle.pem`.

### 4.3. Inspecting Certificates Sent by the Server

Fetch the chain via a handshake with SNI:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -showcerts </dev/null
~~~

Count how many certificates the server sends and save each to a file to inspect subject/issuer. `-showcerts` shows what the server sent, whereas the verify result depends on OpenSSL's local trust store.

Inspect each certificate:

~~~bash
openssl x509 -in intermediate.pem -noout -subject -issuer -dates
openssl x509 -in server-leaf.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

If the leaf's issuer is intermediate A, the chain must contain intermediate A; if A is signed by intermediate B, include B up to an appropriate trust anchor.

### 4.4. Verifying a Chain Independently

Given:
- `server-leaf.pem`: leaf certificate.
- `intermediates.pem`: intermediate certificates.
- `root-ca.pem`: trusted root CA.

Run:

~~~bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediates.pem \
  server-leaf.pem
~~~

An `OK` output confirms OpenSSL builds the chain to the supplied trust anchor. This does not replace hostname checking; use `-verify_hostname` in `s_client` or an equivalent tool to verify SANs. If a CA bundle contains multiple roots, test against the real client's trust store to avoid false confidence.

### 4.5. Distinguishing Chain Errors from Hostname Errors

| Verify Error / Indicator | Possibility to Check |
|---|---|
| `unable to get local issuer certificate` | Missing intermediate or client lacks trusted root CA |
| `unable to verify the first certificate` | Server-sent chain incomplete or does not reach trust anchor |
| `self-signed certificate` | Self-signed cert or private/root CA not yet trusted |
| `hostname mismatch` | SAN does not match the name client/Nginx is verifying |
| `certificate has expired` | Leaf or intermediate expired |
| `certificate is not yet valid` | `notBefore` in the future or wrong system clock |
| `unsupported certificate` / `no suitable signature algorithm` | Algorithm, key type, or TLS library policy incompatible |

One error can stem from multiple causes. Save the exact verify code/message and presented chain before altering trust stores.

### 4.6. Checking Whether the Private Key Matches the Certificate

Nginx needs the private key corresponding to the leaf certificate. Compare normalized public keys extracted from both:

~~~bash
openssl x509 -in server-leaf.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in server.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Both digests must match. The second command reads the private key; if encrypted, OpenSSL prompts for a passphrase. Never print private keys to terminals or logs. Inspect key files only in authorized environments.

### 4.7. Client Trust Stores

Clients do not automatically trust every CA a server presents. Trust stores vary:
- Browsers may use built-in stores or OS trust stores.
- `curl` uses a CA bundle configured at build/runtime per platform.
- OpenSSL CLI uses dedicated CA files/paths or system defaults.
- Container images may lack CA certificates packages.
- Java or application runtimes may use separate trust stores.

If browsers succeed while an app/container fails, compare the trust stores of both environments. For private CAs, distribute root CAs via trusted administrative channels to the right clients/runtimes. Never add leaf certificates to trust stores as a temporary fix for broken chains.

## 5. Client-to-Nginx TLS

### 5.1. Configuring Certificates for a Virtual Host

Example server block:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://api_backend;
    }
}
~~~

`ssl_certificate` points to the leaf plus ordered intermediates; `ssl_certificate_key` points to the matching private key. `ssl_protocols` sets accepted TLS versions; align with security baselines and client compatibility.

Ensure Nginx workers/masters have required permissions to read certificates/keys per deployment model. Keep private key permissions minimal. Never place keys inside web roots or HTTP-accessible paths.

### 5.2. Distinguishing File-Loading Errors from Handshake Errors

- `nginx -t` fails opening certificate/key: check path, permissions, PEM format, passphrase, and key/certificate pairing.
- Nginx starts yet clients see the wrong certificate: check SNI, server blocks, default server, and actual fullchain file.
- Only some clients fail: check chain completeness, trust stores, protocol/cipher compatibility, and client clocks.
- Clients see old certificates after rotation: check files on every node/container and reload processes serving traffic.

Nginx can keep older workers alive during graceful reload. Test endpoints across every IP/replica to confirm all edges present the new certificate.

### 5.3. Inspecting Listeners and Server Names

Use effective config:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Look for:
- `listen 443 ssl` on the right address/port.
- `server_name` matching hostnames.
- `ssl_certificate` and `ssl_certificate_key` for the server block.
- Any `default_server` catching unintended requests.
- Include files declaring overlapping listeners/server names.

Test against every hostname and load balancer IP. `nginx -T` shows loaded config, yet live handshake tests confirm which certificate the server actually presents.

### 5.4. Verifying with curl and OpenSSL

~~~bash
curl -v https://api.example.test/health

openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_return_error \
  -showcerts </dev/null
~~~

If the endpoint uses a private CA, add `--cacert root-ca.pem` for `curl` and `-CAfile root-ca.pem` for OpenSSL. Never drop the hostname from the URL just to force commands to pass; the hostname is part of the test.

### 5.5. SNI to Edge Load Balancers/CDNs

If DNS points to a CDN or external load balancer, the certificate seen by clients may belong to the TLS terminator in front of Nginx. In that case:
- Check DNS A/AAAA/CNAME records and actual IPs.
- Check SNI/certificate at each edge endpoint.
- Determine whether TLS terminates at CDN/LB or passes through to Nginx.
- Check the origin certificate if the LB connects over HTTPS to Nginx.
- Do not swap origin Nginx certificates if the fault actually sits at the CDN edge.

Use `curl --resolve` or `openssl s_client -connect IP:443 -servername hostname` to test each TLS termination point individually.

## 6. Nginx-to-HTTPS-Upstream TLS

### 6.1. Why Can Upstream TLS Fail Even When the Backend Is Reachable?

When configuring `proxy_pass https://...`, Nginx opens a TLS client connection to the upstream. All of these must align simultaneously:
- Backend address/port is reachable.
- Compatible TLS protocol/ciphers.
- Accurate SNI sent if the backend selects certificates by hostname.
- Verification name matches a SAN in the backend certificate.
- Backend chain reaches a CA trusted by Nginx.
- If the backend requires mTLS, Nginx presents a valid client certificate/key.

Any mismatch prevents Nginx from sending HTTP requests upstream and returns 502 to the client.

### 6.2. Key proxy_ssl Directives

| Directive | Role | Default to Watch |
|---|---|---|
| `proxy_ssl_server_name` | Enables sending SNI in upstream TLS handshake | Defaults to `off` |
| `proxy_ssl_name` | Name used for SNI and upstream certificate verification | Defaults to `$proxy_host` |
| `proxy_ssl_verify` | Enables upstream certificate verification | Defaults to `off` |
| `proxy_ssl_trusted_certificate` | CA certificate file for verifying upstream | Must point to matching trust bundle |
| `proxy_ssl_verify_depth` | Maximum verification chain depth | Defaults to `1` |
| `proxy_ssl_protocols` | Allowed TLS protocols for upstream connections | Must align with policy/backend |
| `proxy_ssl_certificate` | Client certificate sent upstream for mTLS | Unneeded unless upstream requires mTLS |
| `proxy_ssl_certificate_key` | Private key matching client certificate | Protect like any private key |

Never confuse `ssl_certificate` with `proxy_ssl_certificate`: the former configures the server certificate Nginx presents to clients; the latter configures the client certificate Nginx presents to an upstream requiring mutual TLS.

### 6.3. Configuring Hostname Verification for Upstreams

Suppose the backend has DNS name `catalog.internal.example`, its certificate SAN contains that exact name, and it is signed by a private CA:

~~~nginx
upstream catalog_backend {
    server 10.20.0.15:8443;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;

    location /catalog/ {
        proxy_pass https://catalog_backend;

        proxy_ssl_server_name on;
        proxy_ssl_name catalog.internal.example;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca-bundle.pem;
        proxy_ssl_verify_depth 3;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;

        proxy_set_header Host catalog.internal.example;
    }
}
~~~

Here:
- Nginx opens TCP to `10.20.0.15:8443`.
- `proxy_ssl_name` sets TLS identity to `catalog.internal.example`.
- `proxy_ssl_server_name on` transmits that name in SNI.
- `proxy_ssl_verify on` enforces certificate validation.
- `proxy_ssl_trusted_certificate` supplies trusted CAs to build the chain.
- `proxy_set_header Host` sets the HTTP `Host` header received by the backend app.

HTTP `Host` and TLS identity may differ depending on application design. Set HTTP `Host` per backend routing needs while keeping TLS identity aligned with backend certificate SANs. Using an IP as the transport target does not mean Nginx must verify the certificate against an IP.

### 6.4. Common Failures When SNI Is Missing

If a backend serves multiple hostnames on one IP:port, a handshake without SNI receives the default certificate. Nginx may fail with certificate name mismatch or unexpected chain errors.

Test directly:

~~~bash
openssl s_client \
  -connect 10.20.0.15:8443 \
  -servername catalog.internal.example \
  -verify_hostname catalog.internal.example \
  -verify_return_error \
  -CAfile internal-ca-bundle.pem
~~~

Compare against a handshake without `-servername`. If the presented certificate changes, the backend selects certificates by SNI. Enable `proxy_ssl_server_name on` and set `proxy_ssl_name` to the backend's hostname.

### 6.5. Failures Caused by Default proxy_ssl_name

When `proxy_pass` points to an upstream group named `catalog_backend`, default `$proxy_host` is typically absent from the backend certificate SAN. The backend returns a valid certificate for `catalog.internal.example`, yet Nginx verifies it against the upstream group name.

Explicitly set `proxy_ssl_name catalog.internal.example`. Then verify both SNI and hostname verification. Do not modify certificate SANs just to match an arbitrary upstream group name if that name is not the backend's real TLS identity.

### 6.6. Failures Caused by CA Bundles and Upstream Chains

If the backend uses a private CA, the Nginx host/container must hold a trust bundle containing the trusted root CA, and the backend chain must supply required intermediates. `proxy_ssl_trusted_certificate` must point to an appropriate PEM file, not a private key or a bare leaf without a trust anchor.

Check:
- CA bundle matches the environment (staging/production).
- File contains valid PEM certificates and is readable by Nginx workers.
- Backend sends complete intermediates.
- Root CA in the bundle is organizationally trusted.
- Verify depth suffices for the actual chain.
- Backend certificate is unexpired and SAN matches `proxy_ssl_name`.

Never arbitrarily drop leaf certificates into trust bundles to bypass chain failures. Update trust anchors through controlled PKI/secret distribution processes.

### 6.7. Upstream TLS Errors in the Error Log

Messages you may encounter:
- `upstream SSL certificate verify error`: chain/issuer/hostname verification failed.
- `upstream SSL certificate does not match`: verification name mismatches certificate.
- `SSL_do_handshake() failed`: upstream handshake failed; could be SNI, protocol, CA, client cert, or server-side policy.
- `connect() failed`: TCP/DNS/route/firewall error before TLS handshake completed.
- `upstream timed out`: determine whether timeout hit during connect, handshake, or response wait; do not assume a certificate error.

## 7. Testing the Upstream Independently of Nginx

### 7.1. Using OpenSSL with Exact IP, SNI, and CA

~~~bash
openssl s_client \
  -connect 10.20.0.15:8443 \
  -servername catalog.internal.example \
  -verify_hostname catalog.internal.example \
  -verify_return_error \
  -showcerts \
  -CAfile internal-ca-bundle.pem </dev/null
~~~

This simulates the TLS handshake to the backend with explicit SNI and hostname verification. If it fails from Nginx's own environment, fix DNS/network/CA/hostname before touching proxy directives.
If the backend requires mTLS, supply lab client certificate/key per backend policy:

~~~bash
openssl s_client \
  -connect 10.20.0.15:8443 \
  -servername catalog.internal.example \
  -verify_hostname catalog.internal.example \
  -verify_return_error \
  -CAfile internal-ca-bundle.pem \
  -cert nginx-client.pem \
  -key nginx-client.key
~~~

Never put production private keys into shell history or shared environments.

### 7.2. Using curl to Test the Backend

~~~bash
curl -v \
  --resolve catalog.internal.example:8443:10.20.0.15 \
  --cacert internal-ca-bundle.pem \
  https://catalog.internal.example:8443/health
~~~

`--resolve` keeps the URL hostname and SNI while forcing connection to the selected IP. This tests a specific backend node without altering DNS. For mTLS backends, `curl` supports `--cert` and `--key` with appropriate lab credentials.

### 7.3. Distinguishing DNS, TCP, and TLS Errors

| Step | Tool / Evidence | Interpretation |
|---|---|---|
| DNS | `getent hosts`/`nslookup`/`dig` | Does the name resolve to the expected address |
| TCP | `nc -vz host port` or equivalent TCP check | Is the port reachable from the Nginx host/container |
| TLS/SNI | `openssl s_client -connect ... -servername ...` | Does the backend accept the handshake and pick the right cert |
| Chain | `-showcerts`, `-CAfile`, `-verify_return_error` | Does the chain reach a trusted CA |
| Hostname | `-verify_hostname` or `curl` via hostname URL | Does SAN match the verified name |
| HTTP | `curl` after TLS verify succeeds | Does the backend return valid HTTP status/body |

Run commands inside Nginx's network namespace/container whenever possible. Tests from a laptop may pass while an Nginx pod lacks access to DNS or trust files.

## 8. Mutual TLS (mTLS) and Client Certificates

### 8.1. Distinguishing Both mTLS Directions

mTLS requires both sides to verify each other's certificates:
- **Client → Nginx:** Nginx requests a client certificate; Nginx validates it against a configured CA.
- **Nginx → upstream:** Backend requests a client certificate from Nginx; Nginx presents its client certificate/key when opening the upstream TLS session.

Both directions use distinct directive sets. Never use `proxy_ssl_certificate` for the certificate Nginx presents to browsers.

### 8.2. Nginx Verifying Client Certificates

Example server requiring certificates from clients:

~~~nginx
server {
    listen 443 ssl;
    server_name partner.example.test;

    ssl_certificate     /etc/nginx/tls/partner.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/partner.key;

    ssl_client_certificate /etc/nginx/ca/partner-client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location /partner-api/ {
        proxy_pass http://partner_backend;
    }
}
~~~

`ssl_client_certificate` supplies the CA used to verify client certificates and may be sent in `CertificateRequest`. `ssl_verify_client on` mandates a client certificate. If missing, expired, or untrusted chain, handshakes/requests fail per config and TLS version.

### 8.3. Nginx Presenting a Client Certificate to Upstream

If an HTTPS backend requires mTLS, add client certificate/key to upstream configuration:

~~~nginx
location /private-api/ {
    proxy_pass https://secure_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name secure.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;

    proxy_ssl_certificate     /etc/nginx/tls/nginx-client.fullchain.pem;
    proxy_ssl_certificate_key /etc/nginx/tls/nginx-client.key;
}
~~~

Nginx still must verify the backend's server certificate; presenting a client certificate does not replace `proxy_ssl_verify`. The backend must trust the CA that issued Nginx's client certificate, and backend policies must authorize that identity.

### 8.4. Diagnosing mTLS Errors

| Symptom | Check |
|---|---|
| Handshake reports client certificate required | Nginx/upstream demands a cert; verify direction and client cert/key config |
| `unknown ca` | Receiver does not trust CA signing client cert or client sent incomplete chain |
| `bad certificate` | Invalid cert, wrong purpose/key usage, expired, or violates policy |
| Client cert expired | Check `notAfter` and rotation procedures |
| Nginx cannot read client key | Check path, file permissions, PEM/passphrase, and key pairing |
| Backend accepts cert yet rejects identity | Check SAN/subject, EKU, issuer, and backend identity mapping |

Never share private keys across multiple services as a quick fix. Every workload should have managed certificate identities and lifecycles.

## 9. TLS Symptom and Cause Matrix

| Symptom | Common Cause | Evidence to Gather | Fix Direction |
|---|---|---|---|
| Browser reports certificate name mismatch | SNI picked wrong server/cert or SAN mismatch | SNI, SAN, cert fingerprint | Fix `server_name`/SNI or issue cert with proper SAN |
| Single hostname on shared IP fails | Missing server block, default server took request | `openssl s_client` with/without SNI | Inspect listeners, `server_name`, and `default_server` |
| `unable to get local issuer certificate` | Missing intermediate or trust root absent | `-showcerts`, issuer chain, CA bundle | Deploy ordered fullchain and place trust root properly |
| `certificate has expired` | Leaf/intermediate expired or skewed clock | `notBefore`/`notAfter`, UTC clock | Renew cert, fix clock |
| Upstream TLS returns 502 | Nginx failed to verify backend cert or handshake failed | Nginx error log, OpenSSL from Nginx host | Fix SNI/name/CA/protocol/mTLS root cause |
| Backend returns default certificate | Nginx omitted SNI or sent wrong SNI | Compare handshakes with/without SNI | Enable `proxy_ssl_server_name`, set `proxy_ssl_name` |
| Valid backend cert fails verify mismatch | Default `proxy_ssl_name` uses upstream group name, misses SAN | Verify name in logs, SAN, and upstream config | Set `proxy_ssl_name` to DNS SAN |
| Nginx fails loading config after cert renewal | Wrong path, key mismatch, permissions, or bad PEM | `nginx -t`, file metadata, public key digest | Fix pair/path/permissions then test |
| Single replica serves stale certificate | Cert not distributed/reloaded evenly | Test each IP/pod, fingerprint | Complete rollout/reload across all replicas |
| Browser OK, app container fails | Runtime trust store differs from browser | CA path and runtime trust config | Install private/root CA into the right trust store |
| mTLS reports `unknown ca` | Receiver distrusts CA signing client cert | Client chain and receiver CA config | Update CA trust or send complete client chain |
| Handshake failure after TLS upgrade | Incompatible protocol/cipher/key algorithm | TLS version, cipher, server/client logs | Align TLS policies and upgrade legacy components |

### 9.1. Reading Error Logs in Context

Pull logs matching timestamp/request ID:
- Pre-HTTP errors appear in client-facing handshakes and may lack normal access log entries.
- Upstream errors include `upstream:` in error logs and clients typically get 502.
- A single request can make multiple upstream attempts; logs may list multiple statuses/addresses.
- `SSL_do_handshake() failed` states only that the handshake failed, not the sole cause.

Temporarily raise log verbosity in labs or approved short windows. Debug logs grow huge and capture sensitive metadata; do not leave enabled broadly on loaded systems.

### 9.2. Quick Diagnostic Commands

~~~bash
# Public endpoint certificate, sending exact SNI
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts

# Inspect SAN and validity dates of a leaf file
openssl x509 -in server-leaf.pem -noout -subject -issuer -dates -ext subjectAltName

# Verify chain against private root and intermediates
openssl verify -CAfile root-ca.pem -untrusted intermediates.pem server-leaf.pem

# Call public endpoint using custom CA
curl -v --cacert root-ca.pem https://api.example.test/health

# Check Nginx configuration
sudo nginx -t
sudo nginx -T
~~~

Save redacted output into incident records. Never store private keys, passphrases, bearer tokens, or session cookies alongside diagnostic logs.

## 10. Certificate Rotation and Trust Updates

### 10.1. Safe Certificate Rotation Workflow

When certificates approach expiry or rotate:
1. Issue the new certificate with exact SANs for hostnames and complete chain.
2. Verify validity dates, issuer, SANs, and public key pairing prior to distribution.
3. Place certificate/key at exact secret paths, keeping private key permissions tight.
4. Run `nginx -t` to confirm Nginx reads files and configuration is valid.
5. Reload Nginx per deployment procedure; watch old workers exit gracefully.
6. Test handshakes with SNI from every node/IP and compare fingerprints.
7. Monitor error logs, TLS handshake errors, and client reports after the change.

Never swap certificate and private key files in two unsynchronized steps while Nginx reloads. Use atomic deployments/symlink releases or secret mounts so Nginx always reads a matching pair.

### 10.2. Rotating an Upstream CA

When rotating a private upstream CA:
- Define an overlap window between old and new CAs.
- Update trust bundles to include both CAs during transition if policy allows.
- Distribute the bundle to all Nginx instances/containers.
- Check read permissions and PEM formatting.
- Reload so Nginx loads the updated trust bundle.
- Verify every upstream node presents the new chain and Nginx validates it.
- Once all backends finish migrating, remove the old CA from the bundle on schedule.

Switching the upstream CA before Nginx trusts the new CA causes 502s. Keeping the old CA indefinitely widens trust boundaries unnecessarily. Plan overlap and revocation intentionally.

### 10.3. Monitoring Certificate Expiry

Monitor at minimum:
- Hostname/SAN and issuer.
- Expiration date and time remaining.
- Fingerprint/serial to detect certificate swaps.
- Which certificate each node/replica actually serves.
- Chain/hostname verification results from critical network vantage points.
- Rotation status of client certificates and upstream CAs.

Alert early enough before expiry to allow issuance, approvals, and rollouts. Across many virtual hosts or upstreams, certificate inventories should track hostname, owner, secret path, and renewal mechanism.

### 10.4. Reloading and Confirming After Changes

For standalone Nginx:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Reload only signals the master process to load new config; verify running processes applied it and endpoints serve the new certificate. Check:
- Error logs show zero certificate/key loading failures.
- Every IP/replica returns the new fingerprint.
- SNI for every hostname returns the right certificate.
- Upstream verification continues succeeding.
- Live HTTP requests succeed through the proxy.

For Nginx Ingress Controller, certificate/Secret updates and reloads depend on the controller implementation. Verify the controller consumed the Secret, logs show no errors, and every replica serves the new certificate; do not mechanically run standalone reload commands inside controller pods.

## 11. Scenario-Based Diagnostic Labs

### 11.1. Lab A: Nginx Presents the Wrong Certificate Across Multiple Hostnames

**Context:** Two hostnames `shop.lab.example` and `api.lab.example` resolve to one IP. Calling the API returns the shop certificate.

Steps:
1. Run `openssl s_client` with `-servername api.lab.example` and record subject/SAN/fingerprint.
2. Repeat with `-servername shop.lab.example`.
3. Repeat without SNI to inspect the default certificate.
4. Cross-reference against `listen 443 ssl`, `server_name`, and `ssl_certificate` server blocks.
5. Fix the server block/certificate or default server as intended.
6. Run `nginx -t`, reload, and re-run the exact initial commands.

**PASS:** Each SNI receives the certificate with the right SAN; unconfigured hostnames follow the expected default policy.

### 11.2. Lab B: HTTPS Backend Fails Without Proper SNI

**Context:** Backend `10.20.0.15:8443` serves multiple virtual hosts; the valid certificate has SAN `catalog.lab.internal`, yet Nginx returns 502.

Steps:
1. From Nginx's environment, run OpenSSL with `-connect 10.20.0.15:8443` and `-servername catalog.lab.internal`.
2. Repeat without SNI to observe the default certificate.
3. Verify the valid certificate's SAN and chain against the lab CA bundle.
4. Check Nginx has `proxy_ssl_server_name on` and `proxy_ssl_name catalog.lab.internal`.
5. Enable `proxy_ssl_verify on` and point `proxy_ssl_trusted_certificate` to the CA bundle.
6. Check HTTP `Host` sent to the backend independently of TLS SNI.
7. Run `nginx -t`, reload, and invoke the route through Nginx.

**PASS:** Nginx sends the right SNI, passes chain/hostname verification, and proxied requests return backend responses.

### 11.3. Lab C: Missing Intermediate Certificate

**Context:** One client reports `unable to get local issuer certificate`, while another client still connects.

Steps:
1. Retrieve the server-sent certificate chain via `openssl s_client -showcerts`.
2. Inspect issuer/subject to identify the missing intermediate.
3. Run `openssl verify -CAfile root-ca.pem -untrusted intermediates.pem leaf.pem` to confirm chain validity when the intermediate is supplied.
4. Fix the fullchain file ordering leaf first, then intermediate(s).
5. Run `nginx -t`, reload, and re-verify from clients/containers using standard trust stores.

**PASS:** The server presents the full required chain and clients trusting the root CA verify the hostname without disabling verification.

### 11.4. Lab D: Private Upstream CA and Certificate Rotation

**Context:** Backend rotates CA from `internal-root-old.pem` to `internal-root-new.pem`.

Steps:
1. Record the current verify error and backend fingerprint/issuer.
2. Build a lab bundle containing both old and new roots.
3. Point `proxy_ssl_trusted_certificate` to that bundle and reload.
4. Confirm Nginx verifies the backend after the backend switches to the new certificate.
5. Remove the old CA from the bundle once all nodes have migrated and policy allows.
6. Re-send requests through Nginx and check error logs.

**PASS:** Zero downtime of Nginx trust during transition; after removing the old CA, the backend continues verifying against the new root.

## 12. TLS Troubleshooting Checklist

### 12.1. Client → Nginx

1. Which IP/port and TLS terminator is the client actually connecting to?
2. Does SNI sent in ClientHello match the hostname?
3. Did Nginx pick the right server block/default server?
4. Does the leaf certificate SAN match the hostname?
5. Is the certificate valid (unexpired) and are client/server clocks synced to UTC?
6. Does the fullchain file contain the leaf first followed by all intermediates?
7. Does the client trust store contain the right root CA?
8. Does the private key match the certificate and is it readable by Nginx?
9. Have all nodes/replicas loaded the new certificate after rotation?

### 12.2. Nginx → Upstream

1. Is backend DNS/IP/port reachable from the exact Nginx container/host?
2. Does the backend use SNI to select virtual hosts/certificates?
3. Is `proxy_ssl_server_name on` enabled when needed?
4. Does `proxy_ssl_name` match a SAN in the backend certificate?
5. Is `proxy_ssl_verify on` enabled?
6. Does `proxy_ssl_trusted_certificate` contain trusted CAs and is it readable?
7. Does the backend send all intermediates and is verify depth sufficient?
8. Does the backend require mTLS? Does Nginx have the right client certificate/key?
9. Does the HTTP `Host` sent to the backend match routing needs independently of TLS identity?
10. Do error logs and OpenSSL tests from Nginx's network namespace match?

### 12.3. Post-Fix

- Record certificate fingerprint, issuer, SAN, and validity dates before/after.
- Save the reproducing OpenSSL/curl commands and post-fix results.
- Run `nginx -t` before reloading.
- Test every hostname/SNI and every node/replica.
- Verify live HTTP responses through the reverse proxy.
- Confirm verification remains enabled; never leave `-k`, `--insecure`, or verify off as a lingering workaround.
- Document root cause, blast radius, fix, and rollback steps.

## 13. Practice and Self-Check Exercises

1. Why does the TLS handshake occur before Nginx receives the HTTP `Host` header?
2. What is SNI and during which stage of the TLS handshake is it sent?
3. If a client omits SNI, which certificate might Nginx present?
4. Distinguish SNI, HTTP `Host`, and certificate SAN.
5. Why can accessing by IP yield different results from accessing by hostname?
6. How does `curl --resolve` help before DNS switches to a new IP?
7. Which hostnames does a certificate with SAN `*.apps.example.test` match and fail to match?
8. Distinguish leaf, intermediate, and root CAs.
9. Why do servers normally send leaf and intermediates without needing to send the root CA?
10. In what order must certificates appear in a fullchain file?
11. Distinguish `hostname mismatch` from `unable to get local issuer certificate`.
12. Why might a browser succeed while `curl` or a container fails?
13. How do you verify a private key matches a leaf certificate?
14. Which two TLS directions do `ssl_certificate` and `proxy_ssl_certificate` serve?
15. What does `proxy_ssl_server_name` do and what is its default?
16. How does `proxy_ssl_name` affect upstream SNI and hostname verification?
17. Why can the default `proxy_ssl_name` fail when `proxy_pass` references an upstream group?
18. What risk does `proxy_ssl_verify` defaulting to `off` carry?
19. Which CAs should `proxy_ssl_trusted_certificate` contain?
20. Why is a correct HTTP `Host` header insufficient for the backend to choose the right TLS certificate?
21. Distinguish `ssl_client_certificate` from `proxy_ssl_certificate`.
22. The backend requires mTLS; which additional files/directives must Nginx configure?
23. When an upstream CA rotates, why is a trust overlap window required?
24. Outline steps using OpenSSL to separate DNS, TCP, SNI, chain, and hostname errors.
25. Design a runbook handling a 502 caused by upstream certificate verify errors, including evidence, fix, and post-reload verification.

Once finished, record **hostname/SNI**, **IP/port**, **certificate fingerprint**, **SAN/issuer/dates**, **server-sent chain**, **trusted CA**, **proxy_ssl_name**, **proxy_ssl_verify**, **error logs**, **OpenSSL/curl output**, and post-fix test results. A TLS incident is resolved only when the original failing request succeeds with certificate verification enabled.

## 14. References

- [NGINX SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [NGINX proxy module — HTTPS upstream and proxy_ssl directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
- [OpenSSL verify](https://docs.openssl.org/3.0/man1/openssl-verify/)
- [OpenSSL x509](https://docs.openssl.org/3.0/man1/openssl-x509/)
- [RFC 6066 — TLS Extensions, including Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066)
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525)
- [curl TLS certificate verification](https://curl.se/docs/sslcerts.html)
