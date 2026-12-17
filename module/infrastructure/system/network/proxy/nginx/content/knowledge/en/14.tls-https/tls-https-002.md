# Certificates, Private Keys, Certificate Chains, and Valid Domain Names

## 1. The Problem: HTTPS Is Enabled, Yet the Browser Still Warns

A website uses Nginx as a reverse proxy for its API and frontend:

~~~mermaid
flowchart LR
    C["Browser\nhttps://shop.example.com"] -->|"TLS 443"| N["Nginx\nTLS termination"]
    N -->|"HTTP or HTTPS"| A["Frontend application"]
    N -->|"HTTP or HTTPS"| B["Backend API"]
~~~

The administrator configured:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Nginx starts, yet users may still encounter:

- **Domain mismatch:** the certificate is valid only for `api.example.com`, while clients access `shop.example.com`.
- **Missing intermediate certificate:** the server sends the leaf certificate without sending the intermediate needed for the client to build a trust chain.
- **Expired or not-yet-valid certificate:** system clock, certificate lifecycle, or renewal process issues.
- **Untrusted self-signed certificate:** the signature itself may be valid, but the client does not trust the corresponding root CA.
- **Mismatched certificate and private key:** Nginx typically fails to load the configuration, or reload fails, leaving an older version serving traffic.
- **Wrong SNI/virtual host:** the client connects to the right IP/port, yet Nginx selects a different certificate.

These errors have distinct causes. **DNS pointing to the right IP does not prove the certificate is valid. Having a private key does not prove the client trusts the CA. Sending the full chain does not fix a hostname mismatch.**

This lesson belongs to the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module: hands-on configuration of Nginx as a web server and reverse proxy with virtual hosts, `location`, upstreams, load balancing, and TLS/HTTPS, while connecting to caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the roles of the **leaf/server certificate**, **private key**, **intermediate certificate**, and **root CA**.
2. Distinguish **domain validation** via Subject Alternative Name (SAN) from **trust chain verification** and **private key possession**.
3. Create a properly ordered `fullchain.pem` bundle and configure Nginx's `ssl_certificate` / `ssl_certificate_key`.
4. Inspect certificate–key pairs, SANs, validity periods, Extended Key Usage, and certificate chains using OpenSSL.
5. Understand the impact of **SNI**, `server_name`, DNS, and multiple HTTPS virtual hosts sharing an IP.
6. Distinguish **client → Nginx** TLS from **Nginx → upstream** TLS when using `proxy_pass https://...`.
7. Practice a lab with a private CA, multi-SAN certificate, Nginx HTTPS, and `curl --cacert --resolve`.
8. Deploy/renew safely, protect private keys, and diagnose common errors without disabling TLS verification.

## 2. Four Components That Must Be Distinguished

~~~mermaid
flowchart TD
    A["Root CA\nTrust anchor on client side"] -->|"Signs / delegates"| B["Intermediate CA\nIntermediate certificate"]
    B -->|"Signs"| C["Leaf certificate\nshop.example.com"]
    C -->|"Matching public key"| D["Private key\nkept only on Nginx server"]
    E["Browser"] -->|"Checks chain + SAN + validity"| C
    E -->|"TLS handshake, verifies using public key"| D
~~~

This diagram is **conceptual**: clients do not receive the private key from the server and never read the private key directly. The TLS handshake uses cryptographic operations proving the server holds the right to use the corresponding private key; newer TLS versions have separate session key exchange mechanisms. The bottom line of the diagram only represents cryptographic verification, not private key exchange.

| Component | What Does It Contain? | Who Usually Holds It? | Sent to the Client? |
| --- | --- | --- | --- |
| **Leaf certificate** | Server identity, SAN, public key, validity period, issuer, CA signature, extensions. | Nginx and received by client during handshake. | **Yes.** |
| **Private key** | Secret key material corresponding to the leaf's public key. | Nginx operator/HSM/secrets manager. | **Never.** |
| **Intermediate certificate** | Public key and certification of the intermediate CA, authorized to sign leaf certs if policy permits. | Issuing CA; Nginx can send it alongside the leaf. | **Usually yes.** |
| **Root CA certificate** | Public key of the trust anchor, usually self-signed. | Client's trust store. | Usually **does not need to be sent** from the server. |

**A certificate is not a private key.** A certificate contains a **public key**, whereas the private key is separate secret material. Both objects can be stored in separate PEM files.

### 2.1. Private Keys Must Be Generated and Protected

A private key can use RSA or elliptic curves such as ECDSA. The goal is not "the longest key at any cost," but strong algorithms and parameters compatible with clients and security policy.

Example RSA private key for a lab:

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:2048 \
  -out server.key
~~~

For production, follow organizational/CA key issuance processes and algorithms—possibly RSA 3072 or ECDSA P-256/P-384 depending on compatibility. Choose settings suited to Nginx, hardware, and real TLS requirements.

Do not send `server.key` via email/chat, commit it to Git, bake it into widely distributed Docker images, or place it inside a web root servable over HTTP.

### 2.2. A Certificate Signing Request (CSR) Is Not Yet a Valid Certificate

A CSR contains the public key, requested attributes, and a signature proving the sender owns the corresponding private key. For example:

~~~bash
openssl req -new \
  -key server.key \
  -out server.csr \
  -subj "/CN=shop.example.com"
~~~

The CA verifies domain control by an authorized method and issues a leaf certificate based on the request/policy. **A CSR does not grant client trust on its own**. A CSR with a valid CN whose issued certificate lacks matching SANs will still fail hostname verification.

In modern systems, pay particular attention to the **SAN in the issued certificate**, not just the CN in the CSR.

## 3. What Does an HTTPS Handshake Verify?

Suppose a client opens `https://shop.example.com`. In a valid TLS handshake, the meaningful steps are:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS server
    C->>N: TCP connect + TLS ClientHello (SNI shop.example.com)
    N-->>C: Select certificate chain for hostname
    Note over C: Check SAN, chain, issuer, validity, usage
    Note over C,N: Cryptographic exchange, prove private key possession
    C->>N: HTTP GET / over TLS connection
    N-->>C: HTTP response protected inside TLS
~~~

This is a simplified diagram, **not a complete TLS 1.2/1.3 message sequence**. However, it highlights a crucial point: hostname/certificate verification occurs **before the client trusts the peer and proceeds with application HTTP exchange**.

A verifying client typically checks:

1. **Identity:** does the SAN match the hostname/IP in the URL?
2. **Trust chain:** is the leaf signed by an appropriate CA, and can a path be built to a root CA trusted by the client?
3. **Validity:** are `Not Before` / `Not After` valid according to the client's clock?
4. **Key usage:** are extensions like `extendedKeyUsage = serverAuth` and `keyUsage` appropriate for a TLS server?
5. **Signatures/algorithms:** does the chain use signatures/algorithms accepted by the client and security policy?
6. **Revocation and policy:** depending on client and context, revocation status, CT, or additional policies may be checked.

**Having a matching certificate and private key alone is not enough to pass all these checks.**

## 4. Leaf Certificate: Identifying the Server via SAN

An X.509 leaf certificate includes fields such as:

~~~text
Subject: CN = shop.example.com
Issuer: CN = Example Intermediate CA
Validity:
    Not Before: ...
    Not After : ...
Subject Public Key Info: ...
X509v3 Subject Alternative Name:
    DNS:shop.example.com
    DNS:www.shop.example.com
X509v3 Extended Key Usage:
    TLS Web Server Authentication
~~~

### 4.1. How Do Subject and SAN Differ?

- **Subject/CN** is an identity attribute in the certificate, historically used to indicate the server hostname.
- **Subject Alternative Name (SAN)** is an extension holding the identities covered by the certificate, such as `DNS:shop.example.com`.
- Modern HTTPS clients rely on **SAN** to verify the hostname. **Do not rely on CN as a dependable fallback** if the certificate lacks a matching SAN.

For example, a certificate containing:

~~~text
DNS:shop.example.com
DNS:www.shop.example.com
~~~

Can be valid for both URLs:

~~~text
https://shop.example.com/
https://www.shop.example.com/
~~~

But it is not automatically valid for:

~~~text
https://api.shop.example.com/
https://other.example.com/
~~~

**Nginx's `server_name` directive does not add names to the certificate**. To serve additional hostnames, you need a certificate whose SAN covers those hostnames or a separate certificate configured for the corresponding virtual host.

### 4.2. One Certificate Can Have Multiple SANs

A certificate can be valid for multiple DNS names:

~~~text
DNS:app.example.com
DNS:api.example.com
DNS:admin.example.com
~~~

This is useful when multiple HTTPS virtual hosts share a certificate. However:

- Names must be accepted by the CA and have ownership validated per the issuance workflow.
- Sharing a certificate/private key expands the blast radius if the private key is compromised.
- Sensitive domains or those belonging to separate operational teams may warrant distinct certificates/keys for security isolation.
- SAN entries appear in the certificate and can be logged in Certificate Transparency systems for public certs; do not rely on public SANs to keep internal hostnames secret.

### 4.3. Wildcards Do Not Match Every Domain Level

A certificate containing:

~~~text
DNS:*.example.com
~~~

typically matches:

~~~text
api.example.com
shop.example.com
~~~

But **does not match**:

~~~text
example.com
v1.api.example.com
~~~

Because under standard hostname certificate validation rules, a wildcard covers only **a single label** in the matching position; it does not represent arbitrary subdomain depth. If you need both the apex domain and subdomains, the certificate should include both:

~~~text
DNS:example.com
DNS:*.example.com
~~~

Do not rely on wildcards at a public suffix like `*.com` or `*.co.uk`; CAs and clients enforce restrictions/policies against such dangerous patterns.

### 4.4. Accessing by IP Also Requires an IP-Type SAN

If a user opens:

~~~text
https://192.0.2.10/
~~~

The client verifies the **IP address in the URL**, not `DNS:shop.example.com`. A certificate needs a matching `iPAddress` SAN for `192.0.2.10` to pass IP identity verification, along with a valid trust chain and validity period.

Do not assume `DNS:192.0.2.10` is reliably equivalent to a properly typed IP SAN. In labs, keep **hostnames in the URL** and use `curl --resolve` to point the hostname to loopback rather than opening `https://127.0.0.1` and masking hostname errors with `-k`.

### 4.5. Internationalized Domain Names and Case Sensitivity

For domains with Unicode characters, verification can involve IDNA/ASCII-compatible encoding (A-label, commonly called punycode) and CA/client policies. When creating production certificates and routing, confirm that **the actual hostname format in the URL, DNS, SAN, SNI, and `server_name`** is consistent; do not assume a Unicode string displayed in a UI matches the SAN byte-for-byte.

DNS names are generally case-insensitive under hostname matching rules, though differences in IDNA normalization and trailing dots should still be tested with real clients.

## 5. Certificate Chain and Root Trust

A public website normally receives a leaf certificate signed by an **intermediate CA**, which in turn is certified by a **root CA**. Browsers/OSes maintain a **trust store** containing policy-approved root CAs.

~~~mermaid
flowchart TD
    R["Root CA certificate\nin client trust store"] -->|"Verifies signature / trust path"| I["Intermediate CA certificate"]
    I -->|"Verifies signature"| L["Leaf certificate\nSAN: shop.example.com"]
    N["Nginx sends certificate chain"] --> L
    N --> I
    C["Client"] -->|"Builds chain to trust anchor"| R
~~~

On the TLS wire, the server usually sends **leaf + intermediate(s)**. The root certificate is already present on the client side, so sending the root from the server is normally unnecessary and will not make an untrusted root trusted.

### 5.1. Common PEM Files

A certificate provider may deliver:

~~~text
leaf.pem
intermediate.pem
root.pem
privkey.pem
~~~

An Nginx HTTP configuration typically uses:

~~~nginx
ssl_certificate     /etc/nginx/tls/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/privkey.pem;
~~~

`fullchain.pem` should contain:

~~~text
-----BEGIN CERTIFICATE-----
... leaf certificate ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... intermediate CA certificate ...
-----END CERTIFICATE-----
~~~

If there are multiple intermediates, the order is generally **leaf first**, followed by the intermediate that signed the leaf, and then any higher intermediates needed. Do not insert the private key into `fullchain.pem`. The root normally does not need to be included.

You can build the bundle from received PEM files:

~~~bash
cat leaf.pem intermediate.pem > fullchain.pem
~~~

**Prerequisite:** verify that the leaf and intermediate actually belong to the same chain and are in the right order; do not blindly concatenate two certificates merely because their filenames look similar.

### 5.2. Missing Intermediates Can Break Some Clients While Others Work

Some browsers or operating systems may cache intermediates or fetch them via AIA information inside the certificate. Thus, one machine connecting successfully **does not prove the server is sending a complete chain for all clients**.

Fresh clients, CLI programs, embedded devices, or environments with minimal trust stores may report:

~~~text
unable to get local issuer certificate
unable to verify the first certificate
certificate verify failed
~~~

This error indicates **failure to build a trust chain** in the client's context, distinct from a **hostname mismatch**. Check the certificate sent by the server, intermediates, and the client's trust store.

### 5.3. Wrong Order Can Prevent Nginx from Loading Config

If `ssl_certificate` points to a bundle starting with an intermediate while `ssl_certificate_key` is the leaf's private key, Nginx may reject the config because the first certificate's public key does not match the configured private key.

Practical rule: **the first certificate in the bundle is the leaf corresponding to `ssl_certificate_key`**. Intermediates for the chain follow after it.

### 5.4. `ssl_trusted_certificate` Does Not Replace `ssl_certificate`

Nginx provides the `ssl_trusted_certificate` directive to specify trusted certificates for verification tasks, such as client certificates or OCSP stapling depending on configuration.

It **does not replace** the requirement to use `ssl_certificate` to present the proper leaf and chain to clients:

~~~nginx
ssl_certificate     /etc/nginx/tls/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/privkey.pem;
~~~

When configuring OCSP stapling or mTLS, verify the verification chain/CA separately; do not assume adding `ssl_trusted_certificate` automatically supplies a missing intermediate to clients.

## 6. Three Separate Checks: Name, Chain, and Private Key

A useful operational question is: "Is this certificate valid for the domain, chain, and private key?" You must perform **three independent checks**.

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| SAN check | The certificate covers the hostname/IP accessed by the client. | Does not prove the CA is trusted or the key matches. |
| Chain check | A signature/delegation path exists to a trusted anchor. | Does not prove the SAN matches the hostname. |
| Key-pair check | Nginx's private key matches the leaf's public key. | Does not prove the CA or hostname is valid. |

### 6.1. Inspect Subject, Issuer, SAN, and Validity with OpenSSL

~~~bash
openssl x509 -in leaf.pem -noout -subject -issuer -dates
openssl x509 -in leaf.pem -noout -ext subjectAltName
openssl x509 -in leaf.pem -noout -text
~~~

Look for:

- `subject=...`: the identity issued to the certificate.
- `issuer=...`: the CA that signed the certificate.
- `notBefore=...` / `notAfter=...`: validity period.
- `X509v3 Subject Alternative Name`: `DNS:...` and `IP Address:...` entries.
- `X509v3 Extended Key Usage`: usually includes `TLS Web Server Authentication` for TLS server leaf certs.

To check only whether it remains valid past a given duration:

~~~bash
# Exit code 0 if the certificate has > 30 days remaining
# (30 * 24 * 60 * 60 = 2592000 seconds).
openssl x509 -in leaf.pem -noout -checkend 2592000
~~~

The threshold must fit monitoring policies, renewal schedules, and deployment lead times. `-checkend` only inspects the expiry of the certificate **in the checked file**; it does not prove the server is actively serving that file.

### 6.2. Compare the Leaf's Public Key Against the Private Key

Never print the private key to stdout or logs. Extract the **public key** from each source, normalize to DER, and hash to compare:

~~~bash
# Public key extracted from certificate:
openssl x509 -in leaf.pem -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

# Public key derived from private key:
openssl pkey -in privkey.pem -pubout -outform DER \
  | openssl dgst -sha256
~~~

**The two hashes must match** if the leaf and private key correspond. This method works across key types supported by OpenSSL, without relying on RSA-only modulus comparisons. If the private key is encrypted, OpenSSL may prompt for a passphrase over an appropriate input channel; never put passphrases into command history.

Illustrative example output:

~~~text
SHA2-256(stdin)= 7d...e1
SHA2-256(stdin)= 7d...e1
~~~

Do not rely on example fingerprint numbers; compare values from the **actual files**. Matching keys still do not prove the certificate has a valid chain or SAN.

### 6.3. Verify the Chain Against a Known Trust Anchor

Suppose you have `leaf.pem`, `intermediate.pem`, and a root certificate `trusted-root.pem` that the organization/tester explicitly trusts:

~~~bash
openssl verify \
  -purpose sslserver \
  -verify_hostname shop.example.com \
  -CAfile trusted-root.pem \
  -untrusted intermediate.pem \
  leaf.pem
~~~

This command builds a chain to the supplied root and verifies hostname/TLS server purpose per OpenSSL support. It suits controlled lab/enterprise chains; **it does not completely replace browser certificate policies** or revocation/CT mechanisms.

For public certificates, use the real client/host trust store or `-CAfile` pointing to a valid CA bundle managed by your organization. Do not grab an arbitrary root file from the Internet and trust everything against it.

## 7. Distinguishing DNS, SNI, Host, and SAN

A hostname appears in multiple places, yet each place performs **a distinct task**:

~~~text
Client URL:
  https://shop.example.com/products
          └──────┬──────┘
            Hostname to verify

Client-side DNS:
  shop.example.com  →  Nginx / LB IP

TLS ClientHello:
  SNI = shop.example.com

Nginx:
  listen 443 ssl;
  server_name shop.example.com;
  ssl_certificate fullchain.pem;

Leaf certificate:
  SAN = DNS:shop.example.com

HTTP:
  Host: shop.example.com

Proxy to backend:
  proxy_pass http://127.0.0.1:3000;
~~~

### 7.1. SNI Selects the Certificate Before HTTP

Nginx can host multiple HTTPS virtual hosts on the same IP:443:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;
    ssl_certificate /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;
    location / { proxy_pass http://127.0.0.1:3000; }
}

server {
    listen 443 ssl;
    server_name api.example.com;
    ssl_certificate /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;
    location / { proxy_pass http://127.0.0.1:4000; }
}
~~~

When a client sends **SNI=api.example.com**, Nginx can select the matching certificate during the TLS handshake. Afterward, HTTP Host still influences request routing. The two names **usually match**, but you should not assume they are always identical, especially with connection reuse, proxies, HTTP/2, or custom clients.

### 7.2. What If the Client Sends No SNI?

When a client omits SNI, Nginx must use the certificate of the **default server** matching the chosen TLS address/port. If the default certificate is not valid for the client's intended hostname, TLS hostname verification will fail.

Therefore, **`default_server` must be designed intentionally**. Never leave a sensitive system's certificate as the default just because it was convenient to configure; nor should you expect Nginx to read HTTP Host first and retroactively change the certificate in the same TLS handshake.

### 7.3. Overriding IP with `curl --resolve` Preserves Proper SNI/Hostname

To test Nginx at a different IP without editing public DNS:

~~~bash
curl -i \
  --resolve shop.example.com:443:192.0.2.10 \
  https://shop.example.com/
~~~

**`192.0.2.10` is only an example address**; replace it with the real test server IP. `--resolve` tells curl which IP to connect to while keeping `shop.example.com` as the URL hostname, so SNI and certificate hostname verification are checked against that hostname.

This is a much better test than calling `https://192.0.2.10` and adding `-k` to bypass identity checks. **`-k`/`--insecure` only skips certificate verification; it does not prove TLS is deployed securely.**

### 7.4. HTTP Host Does Not Create a New SAN

Nginx may accept `Host: shop.example.com` in an HTTP request while presenting a certificate containing only `DNS:api.example.com`. A browser will not accept the certificate merely because the Host header matches. **Identity must be verified in TLS**, not patched with URL rewrites or `proxy_set_header Host`.

## 8. Practical Nginx HTTPS Config: Certificate and Key Are a Pair

An example HTTP server block for a domain that already has a valid certificate:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/shop-https-access.log;
    error_log  /var/log/nginx/shop-https-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Assumptions:** the Nginx build supports the configured TLS versions; the certificate and private key files are valid and unexpired; port 443 is permitted and routed to Nginx. The backend address `127.0.0.1:3000` is purely illustrative, not an existing application.

### Why Is Fullchain Needed?

`ssl_certificate` should point to a file starting with the leaf and including required intermediates so the TLS server can send the proper chain. `ssl_certificate_key` points to **the leaf's private key**.

Do not put an organization's root CA into `ssl_certificate_key`; the key file and certificate file are different materials.

### Is `http2` Mandatory?

No. HTTPS does not require HTTP/2. Modern Nginx versions can use the `http2 on;` directive instead of older syntaxes that placed `http2` inside `listen`. Because this lesson focuses on TLS identity, examples leave HTTP/2 optional to avoid version dependencies; choose HTTP/2 configuration based on Nginx documentation and real client needs.

### Protecting the Private Key on the Server

Example procedure to install a certificate and private key where Nginx runs with a properly privileged master process:

~~~bash
sudo install -d -m 755 /etc/nginx/tls
sudo install -o root -g root -m 644 fullchain.pem \
  /etc/nginx/tls/shop.fullchain.pem
sudo install -o root -g root -m 600 privkey.pem \
  /etc/nginx/tls/shop.privkey.pem
~~~

This is **one Linux deployment pattern**, not applicable verbatim to non-root containers, rootless Nginx, Windows, or HSM-managed secrets. Administrators must ensure **read permission is sufficient for the Nginx process actually loading the key**, while preventing other users/applications from reading or copying the private key.

Never use `chmod 777` to "fix permission errors." Never place private keys in `/usr/share/nginx/html`, public asset folders, or logs. Backups of private keys must also be encrypted with restricted access; rotation requires replacing the matching certificate/key **pair**.

## 9. Renewal, Certificate Replacement, and Rollback

A public certificate has an expiration date; security and availability depend on **real renewal and deployment procedures**, not just having a new file.

### 9.1. Safe Update Workflow

1. **Inspect current files:** SAN, issuer, notAfter, fingerprint, chain, and the path Nginx uses.
2. **Prepare new certificate:** ensure SAN covers every served hostname and the intermediate chain is right.
3. **Verify key match:** compare public keys from the leaf and private key to avoid mismatched pairs.
4. **Verify chain/trust:** test against the trust store or specific CA per contract.
5. **Deploy atomically where possible:** avoid states where the certificate file is new while the key is old; use staging/rename/symlinks managed consistently.
6. **Run syntax and load checks:** `nginx -t` on the right instance, verifying a zero exit code.
7. **Reload safely:** reload only after checks pass; keep a rollback plan for both certificate and key.
8. **Verify the server presents the new certificate:** test with SNI, the right IP/port, and client verification.
9. **Monitor errors:** TLS handshake failures, hostname mismatches, chain errors, connection resets, and expiry monitoring.
10. **Retire old keys per policy** once deployment is confirmed, while preserving rollback capability for the permitted window.

Example:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Use `systemctl` only when Nginx is managed by systemd. In containers or ingress controllers, use the actual management/reload mechanism and test the config of the right instance.

**A passing `nginx -t` does not prove every Nginx instance presents the right certificate for every hostname.** After reload, test with a real client specifying SNI/hostname and IP for each entry point, especially behind multi-node load balancers.

### 9.2. ACME: Renewal Still Requires Domain Validation

ACME-supporting CAs validate domain control using methods such as:

- **HTTP-01:** the CA checks an HTTP challenge per protocol requirements; usually needs a public entry point and compatible challenge routing.
- **DNS-01:** the CA checks a relevant TXT record; commonly used when issuing wildcard certificates under the corresponding ACME policy.
- **TLS-ALPN-01:** validates over TLS using ALPN per the supported protocol.

Systems with complex DNS/proxy layers must ensure challenges reach the right machine/config during validation. Behind a CDN/LB, challenge failures may stem from caching, redirects, firewalls, or routing rather than the private key.

Do not expose DNS API tokens or ACME account secrets in public files, command history, or logs. Successful renewal **does not mean Nginx has reloaded and is serving the new certificate**; verify the live expiry over TLS.

### 9.3. HSTS Should Be Deployed With Control

Once HTTPS is operating stably, systems can use HTTP Strict Transport Security to instruct browsers to use HTTPS for an advertised duration. However, `includeSubDomains` and `preload` have wide impact and can be difficult to reverse quickly. **Do not enable long-lived HSTS to mask an invalid certificate or while subdomains do not yet support HTTPS.**

### 9.4. Monitoring Before Expiration

Monitor at least:

- `notAfter` of the certificate actively served via **SNI on the real endpoint**, not just files on disk.
- Issuance/renewal runs, challenge attempts, key/cert write permissions, and reloads.
- Discrepancies across Nginx replicas or load-balancing zones.
- Intermediate chain and CA issuer/trust changes.
- **Upstream HTTPS** certificates if Nginx connects to backends over TLS.

If a certificate was just replaced yet clients still see the old one, check TLS termination at the CDN/LB, instance caching/state, and which endpoint the client is actually hitting.

## 10. Client → Nginx HTTPS Differs from Nginx → Backend HTTPS

An architecture can have two hops:

~~~mermaid
flowchart LR
    C["Browser\nshop.example.com"] -->|"TLS #1\npublic cert"| N["Nginx"]
    N -->|"TLS #2\nbackend cert"| B["API\norders.internal"]
~~~

Each hop has **its own certificate presenter, hostname/SNI, trust store, and verification policy**.

### 10.1. Nginx Terminates Public TLS, Proxies Internal HTTP

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Here TLS protects only client → Nginx; the Nginx → backend hop is plaintext HTTP. This may fit certain trusted networks with compensating controls, but trust boundaries and organizational data-in-transit policies must be evaluated.

### 10.2. Nginx Proxies HTTPS to the Backend

~~~nginx
location /api/ {
    proxy_pass https://orders.internal.example:443;

    proxy_ssl_server_name on;
    proxy_ssl_name orders.internal.example;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_set_header Host orders.internal.example;
}
~~~

**Key points:**

- The server block's `ssl_certificate` / `ssl_certificate_key` handles **client → Nginx** TLS.
- `proxy_ssl_server_name on` enables SNI on the **Nginx → backend** hop.
- `proxy_ssl_name` specifies the name used for upstream TLS; the backend certificate hostname must match.
- `proxy_ssl_verify on` enables verification of the backend certificate; provide proper trust via `proxy_ssl_trusted_certificate`.
- `proxy_set_header Host` controls the **HTTP Host**, not SNI or certificate verification.

An Nginx server with a completely valid public certificate can still return 502 if the backend certificate has the wrong SAN, lacks CA trust, receives the wrong SNI, or the backend does not support TLS on the selected port.

Upstream certificate verification via `proxy_ssl_verify` is not necessarily enabled by default. Do not deploy upstream HTTPS assuming `https://` alone verifies peer identity; **explicitly configure certificate verification when security requirements demand it**.

## 11. TLS Errors in Multi-Virtual-Host and Multi-Backend Systems

| Situation | Possible Cause | How to Differentiate |
| --- | --- | --- |
| Browser warns `certificate name mismatch` | SAN does not match URL hostname. | Inspect leaf SAN and request SNI. |
| Browser reports `unknown issuer` / `unable to get local issuer` | Client lacks CA trust or server omitted intermediate. | Inspect chain sent on wire and client trust store. |
| `nginx -t` reports private key mismatch | First leaf in bundle does not match configured private key. | Compare public key hashes and fullchain order. |
| Client receives cert for another domain | Wrong/missing SNI, `default_server`, or virtual host mismatch. | `openssl s_client -servername ...`; `curl --resolve`. |
| Only one hostname has TLS error | Missing hostname in SAN, server block uses different cert, or client DNS differs. | Compare each virtual host, SNI, DNS, and received cert. |
| External Nginx HTTPS works, but API returns 502 | Nginx → backend hop has wrong DNS/port/TLS/Host. | Upstream error log, `proxy_ssl_*`, backend logs. |
| Certificate expired despite new file | Reload failed, wrong instance, or CDN/LB still serving old cert. | Check live endpoint and fingerprint/expiry. |
| Only some clients fail chain check | Missing/wrong intermediate, differing trust stores. | Inspect full chain across multiple clean clients. |
| Wildcard does not match deep subdomain | `*.example.com` does not cover `v1.api.example.com`. | Read SAN label-by-label against hostname. |
| DNS switched to new IP and TLS fails | New server lacks matching certificate/virtual host. | `curl --resolve` preserving SNI and hostname. |
| IP access fails with certificate mismatch | Leaf only has DNS SAN, no IP SAN. | Check client URL and IP-type SAN. |
| mTLS fails | Server requires separate client certificate; client omits it or lacks CA trust. | Separate server verification from client authentication. |

**Do not fix these errors by skipping hostname checks, permanently using `curl -k`, or turning off `proxy_ssl_verify`.** Those measures merely suppress signals of broken trust boundaries.

## 12. Reproducible Lab: Private CA, Dual-SAN Certificate, and Nginx

This lab simulates HTTPS with a trust chain **Test Root CA → server certificate**, requiring no public DNS, no purchased certificates, and no production CAs.

Goals:

1. Create a **private CA for lab use only**.
2. Create a server private key and CSR.
3. Issue a leaf certificate with two DNS SANs: `app.lab.test` and `api.lab.test`.
4. Configure Nginx HTTPS on loopback, proxying one route to a simulated backend.
5. Test a CA-trusting client with `curl --cacert`, verifying valid and invalid hostnames.
6. Compare cert/key match and the certificate Nginx actually sends.

**Prerequisites:** Linux lab host with OpenSSL, Nginx, and curl; ports `18443` and `18081` are free; permission to create test files outside documentation sources and edit lab Nginx config. **The file-creation commands below are instructions for the learner**, not worker commands to run on the workspace. Never use lab CA/private keys in production.

### 12.1. Create a Dedicated Directory, CA Private Key, and Root Certificate

In a practice directory with appropriate permissions:

~~~bash
mkdir -p tls-lab
cd tls-lab

# Root CA for testing only, short validity.
openssl req -x509 -new -nodes -newkey rsa:3072 \
  -sha256 -days 7 \
  -keyout lab-ca.key -out lab-ca.pem \
  -subj "/CN=Local Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

chmod 600 lab-ca.key
~~~

`-addext` requires a supporting OpenSSL version; if an older version does not recognize the flag, use an OpenSSL config file instead and inspect the resulting extensions.

**The CA private key `lab-ca.key` is even more sensitive than a website's key**: it can sign other leaf certificates accepted by clients trusting that CA. Do not install a lab root CA into a system-wide/browser trust store indiscriminately. Instead, this lab tells `curl` alone to trust the CA per command via `--cacert`.

### 12.2. Create the Server Private Key and CSR

~~~bash
openssl req -new -nodes -newkey rsa:2048 \
  -keyout lab-server.key -out lab-server.csr \
  -subj "/CN=app.lab.test"

chmod 600 lab-server.key
~~~

The CN in the CSR is set for readability, but **SAN is what modern clients use to verify the hostname**. We will add the SAN to the leaf when signing.

### 12.3. Define SAN and Server Authentication Extensions

Create `server.ext` in the lab directory:

~~~ini
[ server_ext ]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @dns_names

[ dns_names ]
DNS.1 = app.lab.test
DNS.2 = api.lab.test
~~~

Because the lab uses RSA and a TLS server, the example includes `digitalSignature`, `keyEncipherment`, and `serverAuth` for illustration. With other algorithms/configs, suitable extensions may differ; production CAs and clients can enforce stricter policies.

Sign the CSR with the lab root CA:

~~~bash
openssl x509 -req \
  -in lab-server.csr \
  -CA lab-ca.pem -CAkey lab-ca.key -CAcreateserial \
  -out lab-server.crt \
  -days 2 -sha256 \
  -extfile server.ext -extensions server_ext
~~~

Because the lab CA **signs the leaf directly**, the chain is simply leaf → root, **with no intermediate**. Nginx only needs to send the leaf `lab-server.crt`; the client is given `lab-ca.pem` as its trust anchor via `curl --cacert`. In production when the CA has intermediates, use `fullchain.pem` containing leaf then intermediate(s) as shown in Section 5.

### 12.4. Inspect the Certificate Before Placing It in Nginx

~~~bash
openssl x509 -in lab-server.crt -noout -subject -issuer -dates
openssl x509 -in lab-server.crt -noout -ext subjectAltName

openssl verify \
  -CAfile lab-ca.pem \
  -purpose sslserver \
  -verify_hostname app.lab.test \
  lab-server.crt

openssl verify \
  -CAfile lab-ca.pem \
  -purpose sslserver \
  -verify_hostname api.lab.test \
  lab-server.crt
~~~

Both verify commands should succeed if all certificate creation steps were done properly and the OpenSSL version supports those flags.

Test a name **not** in SAN:

~~~bash
openssl verify \
  -CAfile lab-ca.pem \
  -purpose sslserver \
  -verify_hostname other.lab.test \
  lab-server.crt
~~~

Expect failure due to **hostname mismatch** even though the CA is the explicitly trusted lab CA. This proves that **a valid trust chain does not replace hostname matching**.

### 12.5. Place the Certificate and Private Key at Nginx Paths

Example where an Nginx master runs with key read permissions under a typical Linux service model:

~~~bash
sudo install -d -m 755 /etc/nginx/tls

sudo install -o root -g root -m 644 lab-server.crt \
  /etc/nginx/tls/lab-server.crt

sudo install -o root -g root -m 600 lab-server.key \
  /etc/nginx/tls/lab-server.key
~~~

**Never** copy `lab-ca.key` into the Nginx directory: Nginx does not need the CA's private key to serve TLS. Also do not pass `lab-ca.pem` as `ssl_certificate` instead of the leaf.

### 12.6. Two Nginx Listeners: TLS Frontend and Simulated HTTP Backend

In a file included by `http`, configure:

~~~nginx
# Nginx serving HTTPS on loopback.
server {
    listen 127.0.0.1:18443 ssl;
    server_name app.lab.test api.lab.test;

    ssl_certificate     /etc/nginx/tls/lab-server.crt;
    ssl_certificate_key /etc/nginx/tls/lab-server.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/tls-lab-access.log;
    error_log  /var/log/nginx/tls-lab-error.log warn;

    location = /health {
        default_type text/plain;
        return 200 "nginx-https-ok host=$host\n";
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:18081;
    }
}

# Simulated HTTP backend; no certificate required.
server {
    listen 127.0.0.1:18081;
    server_name api-backend.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend-ok host=$host uri=$request_uri\n";
    }
}
~~~

Both listeners bind only to loopback, not serving the Internet. Because `proxy_pass` inside `location /api/` **has no URI component**, the backend receives paths like `/api/orders/42` without rewriting. This is a clean choice so the lab focuses on certificates/TLS without introducing URI-prefix variables.

### 12.7. Test and Load the Nginx Configuration

On Linux with systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Reload only when `nginx -t` succeeds**. If Nginx is not running, use the start workflow; in containers without systemd, use the corresponding reload mechanism. Check ports:

~~~bash
sudo ss -ltnp
~~~

Look for `127.0.0.1:18443` and `127.0.0.1:18081`. If Nginx cannot load the key due to permissions, verify the actual user of the master/service and path; do not grant read access on the key to everyone.

### 12.8. Test Valid Hostnames with `curl --resolve`

From the directory containing `lab-ca.pem`:

~~~bash
curl -i \
  --cacert lab-ca.pem \
  --resolve app.lab.test:18443:127.0.0.1 \
  https://app.lab.test:18443/health
~~~

Expected HTTP 200:

~~~text
nginx-https-ok host=app.lab.test
~~~

The `--resolve` flag instructs curl to connect to loopback while the URL preserves `app.lab.test`, so SNI and certificate hostname verification still rely on `app.lab.test`.

Next, test the second SAN:

~~~bash
curl -i \
  --cacert lab-ca.pem \
  --resolve api.lab.test:18443:127.0.0.1 \
  https://api.lab.test:18443/api/orders/42
~~~

Expected backend body:

~~~text
backend-ok host=api.lab.test uri=/api/orders/42
~~~

Nginx TLS termination succeeded; the simulated HTTP backend on port 18081 **does not need its own TLS certificate** in this lab architecture.

### 12.9. Test an Invalid Hostname

~~~bash
curl -i \
  --cacert lab-ca.pem \
  --resolve other.lab.test:18443:127.0.0.1 \
  https://other.lab.test:18443/health
~~~

Expect **curl to reject the certificate** because `DNS:other.lab.test` is absent from SAN. Nginx may still serve a default HTTPS virtual host on that IP/port, but that does not make the signed certificate valid for the new name.

**Do not add `-k` to force the hostname test to "pass."** Turning off certificate verification erases the very check you need to observe.

### 12.10. Inspect the Actual Certificate Presented by Nginx

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -showcerts \
  -verify_hostname app.lab.test \
  -verify_return_error \
  -CAfile lab-ca.pem \
  </dev/null
~~~

Check verification details, certificate chain, SAN entries, and handshake. One way to extract the leaf via pipeline:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

This pipeline only inspects **the first certificate** presented by Nginx. In production, to check the **entire chain**, review the `-showcerts` output, intermediates, and verify status; extracting a single leaf alone does not prove the chain is complete.

### 12.11. Compare Private Key and Leaf in the Lab

~~~bash
openssl x509 -in lab-server.crt -noout -pubkey \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in lab-server.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Matching hashes prove the certificate and key form a pair. If an administrator accidentally configures a different private key, `nginx -t` can reject the reload before a broken config is loaded.

### 12.12. Read Logs and Clean Up

~~~bash
sudo tail -n 50 /var/log/nginx/tls-lab-access.log
sudo tail -n 50 /var/log/nginx/tls-lab-error.log
~~~

After the lab, remove the test server blocks per configuration management procedures, reload safely, and delete test private keys per policy. **Never import a lab root CA into a production trust store**, and never use lab keys/certs for a real website.

## 13. Pre-Production Certificate/TLS Verification Matrix

| Item | Test | Pass Criteria |
| --- | --- | --- |
| Primary SAN | `openssl x509 -ext subjectAltName` | Contains URL hostname with proper SAN type. |
| Alias SANs | `www`, `api`, advertised names | Every name to be served is covered. |
| Wildcard | Apex, single-label, multi-label | Do not assume wildcards match arbitrary depths. |
| Private key | Compare public key hashes | Corresponding hashes are identical. |
| Chain | `openssl verify` with CA/intermediate | Trust path exists under client policy. |
| Fullchain | `openssl s_client -showcerts` | Server presents leaf and required intermediate(s). |
| Validity | `-dates` / `-checkend` | Unexpired, with buffer for renewal. |
| TLS/SNI | `openssl s_client -servername` | Correct certificate returned per hostname. |
| DNS to endpoint | `curl --resolve` | Hits right IP/port while keeping hostname validation. |
| HTTP Host and route | `curl` with matching hostname | Correct `server_name`/`location`/upstream selected. |
| Upstream TLS | `proxy_ssl_name`/`proxy_ssl_verify` | Backend identity and CA verified. |
| Multiple Nginx nodes | Test each LB/instance IP | Same expected certificate version across nodes. |
| Reload | `nginx -t` and live connection after reload | Served cert is the new valid version. |
| Revocation/expiry | Metrics and alerts | Never discover expiry only after it expires. |

### 13.1. Why Test on the Live Endpoint, Not Just the File?

You might verify `/etc/nginx/tls/shop.fullchain.pem` is new and valid, yet users still see the old certificate if:

- Nginx was not reloaded or reload failed.
- Multiple nodes behind a load balancer were not deployed consistently.
- TLS is terminated at a CDN/edge/LB before requests reach Nginx.
- Clients actually connect to a different IP due to DNS/cache.
- SNI selects a different server block than the administrator expects.

Thus, final verification must be **an HTTPS handshake with the right hostname/SNI against the real endpoint**, not just checking a file on disk.

## 14. Common Errors and Message-Based Diagnosis

| Symptom or Message | Error Layer | Priority Check |
| --- | --- | --- |
| `certificate verify failed: hostname mismatch` | Hostname identity | SAN, URL, SNI, actual received certificate. |
| `unable to get local issuer certificate` | Chain/trust store | Fullchain, intermediate, CA trusted by client. |
| `self-signed certificate` / `unknown CA` | Trust anchor | Test root CA/client policy; never use `-k` in production. |
| `certificate has expired` | Time | `notAfter`, system clock, renewal schedule, live served endpoint. |
| `certificate is not yet valid` | Time | `notBefore`, client/server clock skew. |
| `key values mismatch` in `nginx -t` | Cert/key pair | Key hash, first leaf in bundle, referenced paths. |
| `Permission denied` reading key | File permissions | Owner/mode, service user, container mount, SELinux/AppArmor if used. |
| `no suitable key share` / handshake failure | TLS algorithm/protocol | TLS versions, key type, ciphers/curves, client compatibility. |
| Only second domain gets wrong certificate | Virtual host/SNI | `server_name`, `default_server`, cert paths per block. |
| Public HTTPS works, API returns 502 | Nginx → upstream | DNS, port, HTTP-vs-HTTPS, `proxy_ssl_*`, backend cert. |
| Browser sees old cert after renewal | Deployment/path | Reload, LB/CDN TLS termination, multiple nodes, SNI. |
| Wildcard does not match `a.b.example.com` | Wildcard SAN | Wildcard covers one label per matching rules. |
| Curl by IP fails while hostname works | IP SAN/SNI | Use URL hostname + `--resolve`. |
| Fails only on legacy clients | Chain/trust or algorithms | Trust store, TLS version/ciphers, intermediate, CA policy. |

### 14.1. When Nginx Reports a Key Pair Mismatch

An erroneous case:

~~~nginx
ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
ssl_certificate_key /etc/nginx/tls/shop.privkey.pem;
~~~

If `api.fullchain.pem` and `shop.privkey.pem` do not form a pair, Nginx will report a mismatch error during config checks. Fix by pointing to the managed key for the API certificate; **do not randomly generate a new key expecting the old certificate to become valid**.

### 14.2. When the Browser Reports a Chain Error

Do not rush to ask users to install an unknown root CA. Check whether the server sends the **right intermediate**, whether the chain reaches a CA trusted by the client's trust store, and whether the client enforces custom trust policies.

If the website is public, use a CA trusted by target clients. With an internal CA, maintain proper root/intermediate lifecycle management, enterprise trust anchor distribution, and clear revoke/rotate workflows.

### 14.3. When HTTPS Fails on Only One Upstream Node

The public certificate may be completely valid, while one specific backend has a different certificate or inconsistent TLS config. With `proxy_pass https://...`, failures may appear only when Nginx picks that backend. Log `$upstream_addr`, check the error log for upstream TLS handshake/verify failures, and verify every backend has a SAN/CA matching `proxy_ssl_name`.

### 14.4. Distinguishing Certificate Errors from HTTP Responses

A TLS handshake failure occurring before an HTTP request is served normally produces no application-level HTTP status. Conversely, an HTTP 404/500 after TLS succeeds usually relates to routing/application/authorization rather than the certificate SAN itself.

If Nginx accepted the request and returned **502 Bad Gateway** because TLS to the backend failed, that is a failure on the **second hop**, not the browser–Nginx handshake.

## 15. Security Practices That Must Not Be Skipped

### 15.1. Private Keys Are Secret Assets

- Never write private keys to logs, Git, public docs, or send via unapproved chat tools.
- Grant minimum read permissions to the actual Nginx process; avoid world-readable permissions.
- Use a secrets manager, KMS/HSM, or appropriate key-management mechanism.
- Have a rotation/revocation plan if private key compromise is suspected.
- Do not let backend apps that do not need TLS keys access Nginx's keys.
- Back up, deploy, and monitor keys per organizational security policy.

### 15.2. Expired Certificate Differs from Compromised Private Key

**Expiration** causes clients to reject the certificate based on time. **Private key compromise** is far more severe: whoever holds the key can impersonate the server under certain conditions if they control the network path and the certificate remains trusted. When a key is compromised, evaluate certificate revocation, rotate the key, issue a new cert, and remediate every place the key was copied; do not simply renew with the same private key and consider the incident closed.

### 15.3. Never "Fix" by Disabling Verification

Commands/configs like the following may assist controlled diagnostics, **not secure deployment**:

~~~bash
# Illustrative UNSAFE test command: skips certificate checks.
curl -k https://shop.example.com/
~~~

For Nginx HTTPS proxying, disabling `proxy_ssl_verify` similarly weakens backend identity verification. Fix the trust chain/SNI/hostname/certificate instead of suppressing verification to hide errors.

### 15.4. Certificates Do Not Replace Authentication/Authorization

A TLS server certificate verifies the server's identity to the client; it **does not authenticate user accounts** or determine which APIs a client may call. Nginx still requires application auth, mTLS client authentication where appropriate, CORS/cookie policies, access controls, and rate limiting.

mTLS is an additional concern: clients also present certificates for server verification. It is not activated simply because `ssl_certificate` is set for server TLS.

## 16. Reasoning Exercises

**Scenario A.** `shop.example.com` and `api.example.com` both point to one Nginx IP. The leaf certificate only has SAN `DNS:shop.example.com`. Why does API still warn even though DNS and routing are accurate?

**Scenario B.** A wildcard certificate `*.example.com` is used for `example.com` and `v1.api.example.com`. Which hostnames are not covered?

**Scenario C.** A CA issues a leaf with the right domain name and matching private key, yet the server sends only the leaf without the intermediate. One browser works while a CLI client fails chain checks. Explain.

**Scenario D.** An operator changes `server_name` to `new.example.com` without issuing a new certificate. Is HTTPS automatically valid for the new name?

**Scenario E.** What hostname/SNI does `curl --resolve shop.example.com:443:198.51.100.10 https://shop.example.com` send? Does this option modify public DNS?

**Scenario F.** `openssl x509 -checkend 2592000` passes on the new file, yet users still see an expired certificate. What must be checked?

**Scenario G.** Nginx proxies HTTPS to `orders.internal.example` but lacks `proxy_ssl_server_name on;` and has no CA trust configured. Browser–Nginx TLS works fine. Where might the issue lie?

**Scenario H.** A certificate has `DNS:192.0.2.10`, and a client accesses `https://192.0.2.10`. Is hostname/IP verification guaranteed to pass?

**Scenario I.** Each backend has a different self-signed certificate. Setting `proxy_pass https://...` without enabling verification—is that enough to prove Nginx is connecting to the right backend?

**Scenario J.** A system needs API continuity and wants to revert immediately to the previous certificate if a new rollout fails. Why must the rollback plan account for **both the certificate and private key**?

### Reference Answers

- **A:** The certificate's SAN does not cover `api.example.com`. Correct DNS/SNI/Host routing does not create new SANs.
- **B:** `*.example.com` usually does not cover the apex `example.com` and does not cover multi-label hostnames like `v1.api.example.com`.
- **C:** Clients may cache/fetch intermediates or have different trust stores; the server must supply a complete chain for all target clients to verify.
- **D:** No. `server_name` selects HTTP/TLS configuration, not the identity embedded inside the certificate.
- **E:** The URL hostname/SNI remains `shop.example.com`; curl simply uses the specified IP to connect and does not alter public DNS.
- **F:** Check the certificate actually served over TLS on the right IP/SNI, reloads, CDN/LBs, multiple instances, and file paths.
- **G:** The **Nginx → HTTPS backend** hop may have wrong SNI, certificate validation, or CA trust; external client → Nginx TLS is independent.
- **H:** No. When the URL uses an IP, the client expects a matching `iPAddress`-type SAN; a DNS SAN is not a reliable substitute.
- **I:** No. TLS can encrypt without verifying peer identity if verification is omitted.
- **J:** Because the leaf certificate's public key must match the private key; rolling back a mismatched pair breaks TLS, and you must also check the old version's SAN/chain/validity.

## 17. Operational Checklist Before Enabling HTTPS

1. **Domains:** list all hostnames/SANs to cover, including apex, `www`, API, and dedicated hostnames.
2. **DNS and SNI:** public hostnames point to the right entry point; SNI routes to the right virtual host/certificate.
3. **Certificate:** leaf has proper SAN type, valid dates, and appropriate EKU/usage.
4. **Key:** private key matches the leaf, protected with least privilege and backup/rotation procedures.
5. **Chain:** `fullchain.pem` has leaf before intermediate(s), no missing/wrong issuer, matching client root trust.
6. **Nginx:** `ssl_certificate` and `ssl_certificate_key` paths are accurate; Nginx build supports desired TLS/ciphers.
7. **Upstream HTTPS if any:** enable SNI/verify, CA trust, and `proxy_ssl_name` per backend hostname.
8. **Testing:** `nginx -t` then reload; verify the live endpoint with `openssl s_client` and `curl --resolve`/**`--cacert`**.
9. **Multi-node:** verify all LB/CDN/Nginx instances present the right certificate.
10. **Renewal:** monitor expiry dates, ACME challenges, deploy hooks, reloads, and failure alerts.
11. **Security:** never expose private keys, never disable verify to hide errors, keep trusted CAs and secrets separated.
12. **Availability:** maintain synchronized certificate/key/chain rollback, monitor TLS handshake errors and upstream 502 responses.

**Conclusion:** a valid HTTPS endpoint simultaneously requires **a certificate with a SAN matching the client-accessed name + a matching private key + a chain leading to a client-trusted CA + an unexpired certificate + Nginx selecting the right certificate via SNI/virtual host**. If Nginx proxies HTTPS to a backend, **a second TLS verification** is needed for the upstream. When troubleshooting, cleanly separate **hostname → certificate/chain → key → TLS handshake → HTTP route → upstream TLS** instead of treating every HTTPS warning by editing DNS or disabling certificate checks.
