# Verifying Upstream Certificates With `proxy_ssl_verify` and Trusted CAs

When Nginx receives an HTTPS request from a browser, the **client → Nginx** connection is encrypted and authenticated via the website's certificate. Yet when Nginx forwards that request to a backend via **`proxy_pass https://...`**, an entirely new **Nginx → upstream** TLS connection opens. Nginx itself acts as the **TLS client** and must decide whether to trust the certificate presented by the upstream.

A serious configuration mistake is assuming **`https://`** in `proxy_pass` automatically makes Nginx verify backend identity. In the HTTP proxy module, **`proxy_ssl_verify` defaults to `off`**: without enabling verification and configuring a trusted CA set, traffic may be encrypted while Nginx performs no proper upstream certificate validation as a secure TLS client should. That leaves room for misrouted connections or interception under applicable threat models.

This lesson belongs to the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module. Learners configure **`proxy_ssl_verify`**, **`proxy_ssl_trusted_certificate`**, **`proxy_ssl_name`**, **`proxy_ssl_server_name`**, and **`proxy_ssl_verify_depth`**; distinguish frontend certs from upstream certs; inspect CA chains, SANs, and SNI; diagnose 502s on failed TLS handshakes; and practice with an internal CA. These concepts connect to Nginx as web server/reverse proxy, virtual hosts, upstream load balancing, DNS, caching, WebSocket, gRPC, logging, and backend connection controls.

## 1. Two TLS Hops Must Be Evaluated Independently

Suppose a user accesses **`https://shop.example.test/api/orders`** and Nginx calls **`https://orders.service.internal:8443`**.

~~~mermaid
flowchart LR
    C["Browser<br/>TLS client"] -->|"TLS #1: HTTPS :443<br/>verifies shop.example.test"| N["Nginx<br/>TLS server at frontend<br/>TLS client to upstream"]
    N -->|"TLS #2: HTTPS :8443<br/>must verify orders.service.internal"| B["Backend API<br/>TLS server"]
    B --> DB[("Data")]
~~~

Both TLS sessions have **separate certificates, private keys, server names, settings, and trust boundaries**.

| Property | Client → Nginx | Nginx → Upstream |
| --- | --- | --- |
| Nginx role | TLS server | **TLS client** |
| Server cert provider | Nginx | **Backend** |
| Name to verify | `shop.example.test` | **`orders.service.internal`** |
| Serving cert/key | `ssl_certificate`, `ssl_certificate_key` | Backend's own certificate/key |
| Peer verification by Nginx | Normally client/browser verifies Nginx | **`proxy_ssl_verify`**, trusted CA, cert name |
| Trusted CA | Client/browser trust store | Nginx's **`proxy_ssl_trusted_certificate`** |
| SNI to peer | Browser sends SNI to Nginx | Nginx sends SNI via **`proxy_ssl_server_name`** |

**Well-protected client → Nginx links never guarantee Nginx → backend links are protected.** Conversely, if Nginx sends plaintext HTTP to the backend, there is no upstream TLS for `proxy_ssl_verify` to inspect.

### 1.1. TLS Encryption and TLS Authentication Are Distinct Requirements

An HTTPS link can encrypt traffic while the client fails to verify **server identity**. When Nginx proxies to an HTTPS upstream with `proxy_ssl_verify` off, it does not guarantee the cert is signed by a trusted CA or matches the intended server name.

To authenticate an upstream properly, Nginx must:

1. Receive the certificate and intermediate chain presented by the upstream.
2. Build a trust path to a **configured trusted CA**.
3. Enforce applicable cert constraints: signatures, validity dates, CA constraints, and usage purposes.
4. Verify the configured **hostname** matches an identity inside the cert (usually DNS/IP SAN).
5. Send/continue requests only after the handshake and verification policy pass.

**`proxy_pass https://...`** alone handles TLS transport, not the full verification list above.

## 2. CA, Leaf Certificate, Intermediate, and Trust Chain

A backend may present a chain like:

~~~text
Server certificate (leaf)
  Subject/SAN: DNS:orders.service.internal
  Issuer: Company Issuing CA
       |
       v
Intermediate CA
  Subject: Company Issuing CA
  Issuer: Company Root CA
       |
       v
Root CA (trust anchor)
  Subject: Company Root CA
  Explicitly trusted by Nginx
~~~

Typically:

- **Leaf certificate:** the backend's certificate with a matching private key kept secret by the backend, verified via **Subject Alternative Name (SAN)** identifiers.
- **Intermediate certificate:** issued by an intermediate CA. Backends should present required intermediates alongside the leaf so clients can build the chain.
- **Root CA:** or appropriate trust anchors chosen on Nginx's side, anchoring trust.
- **CA bundle:** PEM file holding permitted CA certificates. A filename containing "ca" does not automatically mean the file is right or safe.

With a private PKI, you can trust **solely the internal CA issuing backend certs** instead of a massive public trust store—paired with managed issuance, renewal, and rotation.

### 2.1. Backend Must Send Complete Chain, Nginx Must Trust the Right CA

A proper deployment pairs:

~~~text
On backend:
  server-fullchain.pem = leaf + intermediate(s)
  server.key           = leaf private key

On Nginx proxy:
  upstream-ca.pem      = trusted root CA or CA bundle
~~~

In backend Nginx config (if backend also uses Nginx):

~~~nginx
server {
    listen 8443 ssl;
    server_name orders.service.internal;

    ssl_certificate     /etc/nginx/tls/orders-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/orders.key;

    location /health {
        return 200 "backend ready\n";
    }
}
~~~

On the Nginx proxy, **`proxy_ssl_trusted_certificate`** points to the CA bundle for **verification**, not the frontend certificate used to **serve** the website. Whether the backend sends complete intermediates is critical: even with a trusted root CA, a leaf omitting needed intermediates breaks chain construction.

### 2.2. SAN Is the Identity Matched Against Upstream Name

Suppose the backend cert has:

~~~text
Subject Alternative Name:
    DNS:orders.service.internal
    DNS:orders-api.service.internal
~~~

If Nginx connects to IP **`10.20.0.11`** yet verifies **`orders.service.internal`**, the cert must be valid for **`orders.service.internal`**. A cert with only **`DNS:other.service.internal`** fails even if both resolve to the same IP.

When verifying by **IP address**, the cert needs a matching **IP SAN**; a DNS SAN holding `"10.20.0.11"` is not a proper IP cert. Using a **stable DNS name** as the TLS identity is usually easier to operate while backend IPs rotate.

## 3. Nginx Directives Controlling Upstream Verification

In the HTTP proxy module, these key directives sit in **`http`**, **`server`**, or **`location`** contexts:

| Directive | Meaning | Key Notes |
| --- | --- | --- |
| **`proxy_pass https://...`** | Connects to HTTP upstream over TLS | Does not enable cert checks automatically |
| **`proxy_ssl_verify on;`** | Enables upstream HTTPS cert verification | Default is usually **`off`** |
| **`proxy_ssl_trusted_certificate /path/ca.pem;`** | PEM file of trusted CAs for upstream checks | Must be managed and readable by Nginx |
| **`proxy_ssl_verify_depth 2;`** | Max chain depth during verification | Must match actual CA tier depth |
| **`proxy_ssl_server_name on;`** | Sends TLS SNI to upstream | Default is usually **`off`** |
| **`proxy_ssl_name orders.service.internal;`** | Name used to check cert and send as SNI | Defaults to **`$proxy_host`** |
| **`proxy_ssl_protocols TLSv1.2 TLSv1.3;`** | Limits TLS versions upstream | Depends on Nginx/OpenSSL and OS policy |
| **`proxy_ssl_certificate /path/client.crt;`** | Client cert Nginx presents for mTLS | Does not replace `proxy_ssl_trusted_certificate` |
| **`proxy_ssl_certificate_key /path/client.key;`** | Private key for upstream client cert | Protect permissions and rotate |

Enable and configure both parts of verification together:

~~~nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-roots.pem;
~~~

Still, to verify **the exact server**, configure **`proxy_ssl_name`** and SNI too. When using an **`upstream` group** named **`orders_pool`**, that name rarely appears in backend SANs—explicitly set the real identity name.

### 3.1. Defaults That Commonly Cause Misconfiguration

Watch out for typical HTTP proxy defaults:

~~~text
proxy_ssl_verify           off
proxy_ssl_server_name      off
proxy_ssl_verify_depth     1
proxy_ssl_name             $proxy_host
~~~

Depending on Nginx and OpenSSL versions, protocol defaults or features can vary. For production reliability, **declare desired policies explicitly** and verify against the live binary rather than assuming every HTTPS client verifies certs automatically.

## 4. Minimum Safe Config When `proxy_pass` Targets a Hostname Directly

Assume:

- Backend serves HTTPS at **`orders.service.internal:8443`**.
- Backend cert has SAN **`DNS:orders.service.internal`**.
- Backend sends full leaf and intermediate chain.
- Nginx has **`/etc/nginx/ca/upstream-roots.pem`** holding the right root CA.
- Backend is reachable only from authorized proxies.

Example inside **`http`**:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        proxy_pass https://orders.service.internal:8443;

        # Verify backend-presented TLS certificate.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-roots.pem;
        proxy_ssl_verify_depth 2;

        # Send SNI and match backend DNS identity.
        proxy_ssl_server_name on;
        proxy_ssl_name orders.service.internal;

        # HTTP headers are separate from TLS checks.
        proxy_set_header Host orders.service.internal;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Here the server block's **`ssl_certificate`** serves **client → Nginx**, while **`proxy_ssl_trusted_certificate`** verifies **Nginx → backend**. Neither replaces the other. If the frontend cert is valid yet the upstream cert fails CA checks, Nginx rejects the upstream link and returns a gateway error.

With direct **`proxy_pass https://orders.service.internal:8443`**, Nginx's default verification name derives from the `proxy_pass` hostname; still configure **`proxy_ssl_name`** explicitly for clear auditing, especially when evolving into an upstream group or variable target.

### 4.1. Upstream HTTPS Is a Fresh Connection, Not the Frontend Cert

Nginx does not pass the browser's TLS connection straight through in **HTTP reverse proxy** mode with TLS termination. It decrypts frontend HTTP, forms a new upstream HTTP request, and encrypts it over a new TLS session. Therefore:

- **Two different CAs** can serve the two hops.
- **Two different hostnames**, `shop.example.test` and `orders.service.internal`, can exist.
- Browsers cannot directly inspect the backend certificate in this termination model.
- Nginx itself must enforce upstream protection per organizational policy.

If browsers must terminate TLS directly with the backend, that requires **TLS passthrough** via stream/TCP or another architecture—not simply toggling `proxy_ssl_verify`.

## 5. Host Header, SNI, and Verification Name Are Three Concepts

This is the most common source of 502 errors behind **`upstream` groups**, IP targets, or multi-vhost servers.

| Attribute | Protocol Layer | Nginx Setting/Var | Who Uses It? |
| --- | --- | --- | --- |
| **Host** | HTTP header | `proxy_set_header Host ...` | Application or HTTP virtual host |
| **SNI** | TLS ClientHello | `proxy_ssl_server_name on;` and `proxy_ssl_name` | TLS server picking cert/config |
| **Verified name** | Nginx TLS policy | `proxy_ssl_name` | Nginx comparing against upstream cert |
| **Connect target** | TCP/IP | Upstream server IP | OS opening TCP to peer |

They may match in simple apps, though not necessarily:

~~~text
TCP destination:       10.20.0.11:8443
TLS SNI:               orders.service.internal
TLS verified name:     orders.service.internal
HTTP Host:             orders.service.internal
~~~

### 5.1. Why `proxy_set_header Host` Does Not Fix TLS Errors

~~~nginx
proxy_set_header Host orders.service.internal;
~~~

That is an **HTTP header**, sent only after the upstream TLS handshake completes. If Nginx checks the cert against **`orders_pool`** and mismatches SAN, TLS verification aborts **before the backend ever sees `Host`**. Changing `Host` never replaces setting **`proxy_ssl_name`**.

Conversely, if TLS succeeds yet the backend app expects a different HTTP Host for routing, setting `proxy_ssl_name` alone **does not alter the `Host` header**. Keep **TLS identity validation** and **HTTP routing** separate.

### 5.2. SNI Helps the Backend Pick the Right Certificate

A backend may serve two hostnames on one IP:

~~~text
10.20.0.11:8443
    SNI orders.service.internal  -> orders certificate
    SNI users.service.internal   -> users certificate
    no SNI                       -> default certificate
~~~

If Nginx omits SNI and the default cert lacks **`orders.service.internal`**, verification fails even with the right root CA. Adding:

~~~nginx
proxy_ssl_server_name on;
proxy_ssl_name orders.service.internal;
~~~

makes Nginx send the proper TLS name and verify the expected identity. **SNI is TLS routing metadata, not proof of backend identity**; CA and hostname checks remain essential.

## 6. Upstream Group Case: Pool Name Is Not in the SAN

Example upstream with two orders backend instances:

~~~nginx
# Placed inside http { ... }.
upstream orders_pool {
    server 10.20.0.11:8443 weight=2;
    server 10.20.0.12:8443 weight=1;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        proxy_pass https://orders_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Both instances must present certs valid for
        # a shared service identity.
        proxy_ssl_name orders.service.internal;
        proxy_ssl_server_name on;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host orders.service.internal;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

Without **`proxy_ssl_name`**, Nginx pulls from **`$proxy_host`**. With **`proxy_pass https://orders_pool`**, that evaluates to **`orders_pool`**, absent from backend cert SANs. The result is **`certificate verify failed`** even though IP, port, TLS protocol, and CA are all right.

### 6.1. Every Server Must Hold a Cert Matching the Shared Identity

In the setup above:

~~~text
10.20.0.11:8443 -> cert SAN: orders.service.internal
10.20.0.12:8443 -> cert SAN: orders.service.internal
~~~

Both backends can use **distinct certificates** issued at different times, provided each has a valid trust chain, matching name, and valid TLS policy. Sharing **a single private key** across nodes is unnecessary; separate certs/keys limit compromise blast radius.

If one backend holds only **`orders-b.internal`** without SAN **`orders.service.internal`**, requests hitting that node return 502 intermittently. That is a pool certificate consistency bug—never "fix" it by turning off `proxy_ssl_verify`.

### 6.2. SNI and Load-Balancing Algorithms Are Independent

Round-robin, weights, or `least_conn` decide **which backend receives the request**; **`proxy_ssl_name`/verify** decides **whether the chosen backend holds the permitted identity**. Even a high-weight backend with a wrong cert must be rejected. Raising weights on remaining nodes to mask a broken node is not a real fix.

## 7. When Nginx Connects by IP or Dynamic DNS

### 7.1. Connecting to an IP While Verifying a Hostname

Without an upstream group, targeting a static IP:

~~~nginx
location /api/ {
    proxy_pass https://10.20.0.11:8443;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
    proxy_ssl_verify_depth 2;
    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;
    proxy_set_header Host orders.service.internal;
}
~~~

**The IP is the connection destination**, while **`orders.service.internal`** is the required TLS identity. This works cleanly when certs hold DNS SANs while traffic routes by IP or non-DNS service discovery. To verify an IP directly instead, issue a true IP SAN and configure matching verification rather than relying on an IP string in CN.

### 7.2. Variable `proxy_pass` and Runtime DNS

Another case is hostnames changing IPs on backend redeploy:

~~~nginx
# Inside http { ... }.
resolver 10.0.0.53 valid=20s ipv6=off;
resolver_timeout 3s;

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        set $backend_name orders.service.internal;
        proxy_pass https://$backend_name:8443$request_uri;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
        proxy_ssl_verify_depth 2;
        proxy_ssl_name orders.service.internal;
        proxy_ssl_server_name on;
        proxy_set_header Host orders.service.internal;
    }
}
~~~

Here **`resolver`** resolves the variable hostname at runtime; **`proxy_ssl_verify`** validates the server cert after connecting. Both are **independent**: DNS returning an IP never replaces TLS checks, and a trusted cert never fixes **`no resolver defined`**.

**`$request_uri`** retains the raw client URI (including query). Variable `proxy_pass` URI rules differ from static `proxy_pass` with/without trailing slash; if rewriting, construct the upstream URI deliberately. Never populate destination hostnames straight from client-controlled queries/headers, which risks SSRF/open proxy bugs.

## 8. Why `proxy_ssl_verify_depth` Matters

**`proxy_ssl_verify_depth`** caps certificate chain length when Nginx verifies upstream TLS. Default is usually **`1`**; in PKIs with intermediates, adjust to match the real chain.

~~~nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/ca/internal-root.pem;
proxy_ssl_verify_depth 2;
~~~

For **leaf → intermediate → root**, the depth must accommodate the chain Nginx/OpenSSL builds. Avoid blindly picking huge depths; match your actual CA hierarchy.

Distinctions to keep clear:

- **Depth is not the number of backends** in an upstream group.
- **Depth is not certificate TTL**.
- **Depth never replaces trusted CAs** or hostname verification.
- **Depth cannot fix a missing intermediate** if the backend omits the chain and Nginx cannot build the trust path.
- Adjust depth alongside inspecting the real chain with OpenSSL, not just bumping numbers until errors vanish.

### 8.1. Invalid Certificate Key Usage

A backend cert should match **TLS server** usage, such as Extended Key Usage **`serverAuth`** when EKU enforcement applies. CA certs need **`CA:TRUE`** and signing constraints. Never repurpose a client auth (`clientAuth`) cert as a server cert merely because both are valid PEM files.

### 8.2. Validity Dates and System Clocks

Nginx rejects certificates when **`Not Before`** is in the future or **`Not After`** is past. Inspect with:

~~~bash
openssl x509 -in backend.crt -noout -dates
~~~

If dates look valid yet Nginx logs expired/not-yet-valid errors, check **host/container clocks and NTP sync**. Never bypass by disabling TLS verification. Renew ahead of expiry accounting for issuance and fullchain rollout across every backend.

## 9. Internal CAs, Public CAs, and Trust Store Limits

### 9.1. Public CAs Are Not Automatically Nginx's Upstream Trust Store

Browsers ship OS/app CA bundles. **Nginx does not automatically apply that bundle to upstream checks just because `proxy_pass` uses `https://`**. Operators must configure **`proxy_ssl_trusted_certificate`** explicitly for HTTP proxy verification.

If an upstream uses a public-CA cert, point to the managed OS CA bundle or appropriate CA file **after verifying the exact path**:

~~~nginx
proxy_ssl_trusted_certificate /etc/nginx/ca/upstream-roots.pem;
proxy_ssl_verify on;
~~~

The filename above is an intentional placeholder; do not assume one specific OS bundle path exists across all Linux distros, containers, or Windows.

### 9.2. Dedicated Internal CA for Backends

With a private PKI:

~~~text
Organization Root CA / Issuing CA
         |
         +--> backend A: SAN orders.service.internal
         |
         +--> backend B: SAN orders.service.internal
         |
         +--> backend C: SAN users.service.internal

Nginx orders proxy trusts only the authorized CA and
accepts only servers holding identity orders.service.internal.
~~~

**Trusting the CA alone does not isolate a single backend.** If the same CA signs certs for multiple services, Nginx must also enforce **`proxy_ssl_name`** so a cert-holding backend for `users` cannot impersonate `orders`.

### 9.3. Never Use a CA Private Key as a Trust Bundle

**`proxy_ssl_trusted_certificate`** expects **public CA certificates in PEM format**, never the CA's private key. Never copy **`root-ca.key`** or **`issuing-ca.key`** onto Nginx proxies to "help verify TLS."

Keep CA private keys locked down per PKI policy, ideally in an isolated issuing environment/HSM. Proxies need only distributed, change-controlled trust certificates.

### 9.4. Check Fingerprints When Distributing CAs

When copying CA bundles from certificate tooling to proxies, verify source and fingerprint over a trusted channel:

~~~bash
openssl x509 -in upstream-root-ca.pem -noout -subject -issuer -fingerprint -sha256
~~~

Fingerprints verify exact file integrity—not trust if the comparison channel itself is compromised. During CA rotation, verify new CA certs before adding them to trust stores.

## 10. Do Not Confuse With mTLS: Verifying the Server vs. Presenting a Client Cert

There are two verification directions in **mutual TLS (mTLS)**:

~~~mermaid
sequenceDiagram
    participant N as Nginx TLS client
    participant B as Backend TLS server
    N->>B: TLS ClientHello + SNI
    B-->>N: Server certificate + chain
    Note over N: proxy_ssl_verify<br/>checks CA and hostname
    B-->>N: CertificateRequest (if mTLS)
    N->>B: Client certificate + proof of possession
    Note over B: Backend checks CA/client identity
    N->>B: HTTP request over established TLS
~~~

In Nginx HTTP proxy:

~~~nginx
location /api/ {
    proxy_pass https://orders.service.internal:8443;

    # Nginx verifies the backend's SERVER certificate.
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-root.pem;
    proxy_ssl_verify_depth 2;
    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;

    # Backend may require Nginx to present a CLIENT certificate.
    proxy_ssl_certificate /etc/nginx/mtls/proxy-client.crt;
    proxy_ssl_certificate_key /etc/nginx/mtls/proxy-client.key;
}
~~~

**`proxy_ssl_certificate`** and **`proxy_ssl_certificate_key`** present Nginx's **client** identity when backends require it—they **do not** replace **`proxy_ssl_verify`**. Conversely, `proxy_ssl_verify` verifies only the **server** cert; it doesn't make the backend authenticate Nginx via mTLS.

Backends must configure trusted CAs for **client certificates** plus identity/authorization rules. A valid client cert must never automatically unlock all APIs.

Frontend directives **`ssl_client_certificate`** and **`ssl_verify_client`** govern Nginx **verifying incoming clients**, not upstream `proxy_ssl_trusted_certificate` checks.

## 11. Error Logs: Distinguishing DNS, TCP, TLS, Certificates, and HTTP

Many upstream HTTPS bugs surface to clients as **502 Bad Gateway**, so determine **which step** failed.

~~~mermaid
flowchart TD
    A["Nginx proxies to HTTPS backend"] --> B{"Backend IP resolved?"}
    B -->|"No"| D["DNS/resolver error<br/>host not found / no resolver"]
    B -->|"Yes"| C{"TCP connects?"}
    C -->|"No"| E["connect() failed / timeout<br/>IP, port, firewall"]
    C -->|"Yes"| F{"TLS handshake succeeds?"}
    F -->|"No"| G["Protocol/cipher/SNI/mTLS/cert<br/>check error log"]
    F -->|"Yes"| H{"Cert valid for CA + hostname?"}
    H -->|"No"| I["upstream SSL certificate verify error"]
    H -->|"Yes"| J["Send HTTP request<br/>check route/status/latency"]
~~~

This diagram **separates causes for diagnosis**, not two sequential TLS handshakes: Nginx verifies the cert **during TLS setup** before accepting the link and sending HTTP. A certificate verification error aborts the entire upstream handshake.

| Illustrative Log / Symptom | Cause Group | Focus Check |
| --- | --- | --- |
| **`host not found in upstream`** on `nginx -t` | Static name unresolvable on load | DNS on Nginx host/container, upstream name |
| **`no resolver defined to resolve ...`** | Variable hostname lacks runtime resolver | `resolver` in matching `http`/`server`/`location` |
| **`connect() failed (111: Connection refused)`** | TCP resolved IP yet backend refused port | Backend listener, IP, port, firewall |
| **`SSL_do_handshake() failed ...`** | Multi-cause TLS handshake error | Protocol/cipher, SNI, cert, mTLS, server alert |
| **`upstream SSL certificate verify error: ...`** | Broken chain, wrong CA, expired, wrong name... | `proxy_ssl_trusted_certificate`, SAN, issuer, clock, depth |
| **`certificate has expired`** or verify code | Expired certificate | `Not After`, system clock, rotation |
| **`hostname mismatch`** or verify code | Verify name missing from SAN | `proxy_ssl_name`, SNI, actual cert |
| **`unable to get local issuer certificate`** | Missing CA/intermediate or bad trust bundle | Backend-sent chain and Nginx CA bundle |
| **`upstream timed out while reading response header`** | TLS finished yet backend stalled on headers | Backend latency, `proxy_read_timeout`, saturation |
| **`HTTP 404/503` from backend** | HTTP works; route/app issue | `Host` header, URI, upstream app logs |

Exact log phrasing and codes vary across Nginx/OpenSSL versions; never match solely on one rigid string. `SSL_do_handshake failed` alone does not prove a CA fault—it can be protocol, client cert, or backend close.

### 11.1. Distinguishing Unreachable From Unverified

~~~text
DNS OK -> TCP refused              => never reached certificate validation
DNS OK -> TCP OK -> TLS alert      => inspect handshake, SNI, protocol, mTLS
DNS OK -> TCP OK -> TLS cert chain => Nginx checking CA/hostname
TLS verified -> backend HTTP 404   => check request Host/path, not CA
~~~

Turning off `proxy_ssl_verify` just to stop 502s **masks upstream identity failures** and weakens security. Fix the underlying cert/CA cleanly.

### 11.2. One Backend With a Bad Cert in a Pool

Suppose three backends:

~~~text
A -> valid cert for orders.service.internal
B -> valid cert for orders.service.internal
C -> wrong hostname or expired cert
~~~

When weighted round-robin hits C, clients experience **intermittent 502s**. Cross-reference **`$upstream_addr`** with Nginx error logs, probe each IP directly, and pinpoint the faulty node. **Never bump retries endlessly** to hide bad nodes and overload healthy peers.

## 12. Using `openssl` and `curl` to Verify Backend Certificates

Run these **diagnostics in environments you administer**. Replace hostnames/IPs/ports/CA files with real values; never turn off TLS verification for fake passes.

### 12.1. Inspect the Certificate Actually Presented by Backend

~~~bash
openssl s_client \
  -connect 10.20.0.11:8443 \
  -servername orders.service.internal \
  -showcerts \
  </dev/null
~~~

Flags:

- **`-connect`**: target IP:port directly, bypassing DNS if needed.
- **`-servername`**: sends expected backend SNI.
- **`-showcerts`**: prints actual certificates sent, exposing missing intermediates or wrong vhosts.

**Seeing `s_client` finish a handshake alone doesn't prove the cert is valid**: enable explicit checks and read verify output. On supporting OpenSSL:

~~~bash
openssl s_client \
  -connect 10.20.0.11:8443 \
  -servername orders.service.internal \
  -verify_hostname orders.service.internal \
  -CAfile /etc/nginx/ca/orders-root-ca.pem \
  -verify_return_error \
  </dev/null
~~~

When valid, expect **`Verify return code: 0 (ok)`**. Otherwise read the exact error rather than grepping one line and ignoring earlier errors. Check **`openssl version`** as options vary by release.

### 12.2. Check SAN Hostname, Issuer, and Dates

~~~bash
openssl x509 -in backend.crt -noout -subject -issuer -dates
openssl x509 -in backend.crt -noout -ext subjectAltName
openssl x509 -in backend.crt -noout -text
~~~

**`-ext subjectAltName`** works on modern OpenSSL; on older builds inspect X509v3 Subject Alternative Name inside **`-text`**. Matching names that are expired or have broken chains are still invalid.

### 12.3. Verify Chain Against CA Bundle

~~~bash
# When backend uses an intermediate.
openssl verify \
  -CAfile upstream-root-ca.pem \
  -untrusted upstream-intermediates.pem \
  -verify_hostname orders.service.internal \
  backend-leaf.pem
~~~

**`-untrusted`** supplies intermediates solely for chain building; it does not promote them to trust anchors. If the backend omits intermediates Nginx needs, connections fail even with the right root CA.

### 12.4. `curl --resolve` to Probe Exact IP While Preserving TLS Name

~~~bash
curl -v \
  --cacert /etc/nginx/ca/orders-root-ca.pem \
  --resolve orders.service.internal:8443:10.20.0.11 \
  https://orders.service.internal:8443/health
~~~

Curl connects to **`10.20.0.11`** while keeping **`orders.service.internal`** for Host/SNI and cert verification. This tests **the backend directly**, not whether Nginx has `proxy_ssl_verify on`; verify Nginx configs and requests **through Nginx** separately.

Never use **`curl -k/--insecure`** or **`openssl -verify_quiet`** as safety proof: they suppress errors or skip verification. If comparing failures in an isolated lab, mark clearly that the check was unverified; production requires genuine verification.

## 13. Lab: Setting Up a Private CA and Verifying Upstream HTTPS on Localhost

This lab lets you verify the difference between:

1. A TLS backend with a **test-CA-signed cert** and matching SAN.
2. Nginx proxying to that backend with **`proxy_ssl_verify on`** and trusted CA.
3. Bad **`proxy_ssl_name`** or CA causing Nginx to **reject the upstream**.

Ports bind solely to **`127.0.0.1`** to avoid public exposure. Run only on a **test machine/VM/container** with proper permissions and OpenSSL. **Never move lab CA private keys to production**; they exist strictly for isolated test certs.

### 13.1. Create Test CA and Server Cert With SAN

On a lab host with OpenSSL, create a working directory:

~~~bash
mkdir -p "$HOME/nginx-tls-lab"
cd "$HOME/nginx-tls-lab"
umask 077

# Private, short-lived CA strictly for lab use.
openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -keyout root-ca.key -out root-ca.crt -days 2 \
  -subj "/CN=Nginx TLS Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Generate lab backend private key and CSR.
openssl req -new -newkey rsa:2048 -sha256 -nodes \
  -keyout backend.key -out backend.csr \
  -subj "/CN=backend.lab.test"

# Declare SAN and serverAuth purpose for leaf certificate.
printf '%s\n' \
  'subjectAltName=DNS:backend.lab.test' \
  'basicConstraints=critical,CA:FALSE' \
  'keyUsage=critical,digitalSignature,keyEncipherment' \
  'extendedKeyUsage=serverAuth' \
  > backend.ext

# Sign leaf with lab CA.
openssl x509 -req -in backend.csr \
  -CA root-ca.crt -CAkey root-ca.key -CAcreateserial \
  -out backend.crt -days 2 -sha256 -extfile backend.ext
~~~

**`-addext`** requires supporting OpenSSL; if unknown, use an OpenSSL config file rather than omitting SAN or CA constraints. **`-nodes`** leaves private keys unencrypted for easy lab startup, so protect via file permissions and delete cleanly afterward; never treat this as production PKI practice.

Checks to run:

~~~bash
openssl x509 -in root-ca.crt -noout -subject -fingerprint -sha256
openssl x509 -in backend.crt -noout -subject -issuer -dates
openssl x509 -in backend.crt -noout -ext subjectAltName
openssl verify -CAfile root-ca.crt \
  -verify_hostname backend.lab.test backend.crt
~~~

Expect leaf SAN **`DNS:backend.lab.test`** and `openssl verify` passing with `root-ca.crt` as the trust anchor. Do not install the lab CA into OS-wide trust stores.

### 13.2. Install Only Required Files for Lab Nginx

On Linux Nginx running with privileges to open certs/keys:

~~~bash
# Lab cert/config directory, never for real websites.
sudo install -d -m 0700 /etc/nginx/tls-lab
sudo install -m 0644 root-ca.crt /etc/nginx/tls-lab/root-ca.crt
sudo install -m 0644 backend.crt /etc/nginx/tls-lab/backend.crt
sudo install -m 0600 backend.key /etc/nginx/tls-lab/backend.key
~~~

**Never copy `root-ca.key`** to Nginx. The backend private key belongs only to the TLS server, not `proxy_ssl_trusted_certificate`. For non-root or sandboxed Nginx, adjust permissions/paths so the process reads needed files while keeping private keys restricted.

### 13.3. Declare TLS Backend and Proxy Inside the Same Lab Nginx

Place these blocks **inside `http { ... }`** of an existing lab config. If included inside `http`, do not wrap another `http` block around them.

~~~nginx
# Multiple peers unnecessary for minimal TLS checks.
# Single IP peer ensures TLS identity verifies via proxy_ssl_name.
upstream lab_tls_backend {
    server 127.0.0.1:19443;
}

server {
    listen 127.0.0.1:19443 ssl;
    server_name backend.lab.test;
    ssl_certificate     /etc/nginx/tls-lab/backend.crt;
    ssl_certificate_key /etc/nginx/tls-lab/backend.key;

    location / {
        default_type text/plain;
        return 200 "backend TLS: request accepted\n";
    }
}

server {
    listen 127.0.0.1:18094;
    server_name _;

    location / {
        proxy_pass https://lab_tls_backend;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls-lab/root-ca.crt;
        proxy_ssl_verify_depth 2;
        proxy_ssl_server_name on;
        proxy_ssl_name backend.lab.test;

        proxy_set_header Host backend.lab.test;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
~~~

Key point: **`proxy_pass https://lab_tls_backend`** picks an upstream **whose pool name differs from SAN**, making **`proxy_ssl_name backend.lab.test`** mandatory for proper identity checks. `root-ca.crt` is the proxy's trusted CA; `backend.crt` is the leaf presented by the TLS server.

### 13.4. Validate Config and Test Both Connection Paths

~~~bash
sudo nginx -t
sudo nginx -s reload

# Test backend directly, pinning backend.lab.test to localhost.
curl -v \
  --cacert "$HOME/nginx-tls-lab/root-ca.crt" \
  --resolve backend.lab.test:19443:127.0.0.1 \
  https://backend.lab.test:19443/health

# Test through Nginx reverse proxy verifying upstream.
curl -i http://127.0.0.1:18094/health
~~~

The first command verifies **curl → backend**; the second tests **Nginx → HTTPS backend**. When config, cert, and CA align, the proxied call returns status **200** and **`backend TLS: request accepted`**.

The lab uses plaintext HTTP on port **18094** solely to isolate **Nginx → upstream** TLS checks. Plaintext frontends do not fit production Internet deployments; real systems need frontend HTTPS per policy.

### 13.5. Test Wrong Name: Valid CA Yet Hostname Mismatch

In lab proxy Nginx, change only:

~~~nginx
proxy_ssl_name wrong.lab.test;
~~~

Keep **`proxy_ssl_verify on`**, trusted CA, and backend cert. After `nginx -t`/reload, call the proxy again. Because the leaf only has SAN **`backend.lab.test`**, **`wrong.lab.test`** mismatches; Nginx **rejects verification**, typically returning 502 with verification errors logged.

After testing, restore:

~~~nginx
proxy_ssl_name backend.lab.test;
~~~

**Note:** changing `proxy_ssl_name` also alters SNI when `proxy_ssl_server_name` is on. In a single-server lab, the default cert still returns; on multi-vhost backends, wrong SNI can trigger selection of a different cert too. Both paths are real bugs to recognize.

### 13.6. Test Wrong CA: Right Hostname Yet Untrusted Chain

Create an unrelated CA inside the **lab**:

~~~bash
cd "$HOME/nginx-tls-lab"
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout unrelated-ca.key -out unrelated-ca.crt -days 2 \
  -subj "/CN=Unrelated Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE"
sudo install -m 0644 unrelated-ca.crt /etc/nginx/tls-lab/unrelated-ca.crt
~~~

Then swap only the trust path in proxy Nginx:

~~~nginx
proxy_ssl_trusted_certificate /etc/nginx/tls-lab/unrelated-ca.crt;
~~~

Keep **`backend.lab.test`** and SNI accurate. Because the backend cert is signed by `root-ca.crt`, the unrelated CA cannot build a trust chain; Nginx **rejects** it with issuer/chain errors logged. Restore `root-ca.crt` afterward.

Never "fix" this by setting **`proxy_ssl_verify off`**: disabling checks defeats the entire purpose of the lesson.

### 13.7. Lab Cleanup and Limitations

After the lab, stop listeners, remove test configs, and clean up cert/key files per environment policy. This uses a self-signed CA with **2-day** validity and localhost co-location—**not a production model**. It demonstrates CA trust + hostname/SNI and TLS directionality, not full security reviews, revocation checks, rotation, enterprise PKI, or live incident monitoring.

## 14. Operations: CA Rotation, Certificate Renewal, and Multi-Backend Pools

### 14.1. Leaf Renewal Need Not Change CA Trust

If a backend renews its leaf with **the same identity, signed by the same trusted CA** with full chain, Nginx continues verifying without changing `proxy_ssl_trusted_certificate`. Still account for persistent connections, backend cert reload behavior, SNI, and per-node rollout timing.

If the backend switches to a **different CA**, Nginx must trust the new CA before the new leaf ships. A safe rotation workflow:

1. Verify source, fingerprint, and allowed scope of the new CA.
2. Add the new CA to the proxy's bundle **for the transition window**, if policy permits.
3. Run `nginx -t` and reload the updated trust config cleanly.
4. Issue the new leaf to one canary backend; verify both hostname and chain via proxy.
5. Roll out across all upstream peers, watching for 502s/SSL verify errors.
6. Once zero leaves depend on the old CA, remove the old CA from the bundle and reload cleanly.

Keep dual-CA overlap time-bound under change control; leaving stale CAs indefinitely expands trust surface needlessly.

### 14.2. Probe Certificates on Every Pool IP

Before shifting load-balancer weights or adding a new node to rotation, probe TLS on each peer directly:

~~~bash
openssl s_client -connect 10.20.0.11:8443 \
  -servername orders.service.internal \
  -verify_hostname orders.service.internal \
  -CAfile /etc/nginx/ca/orders-root-ca.pem \
  -verify_return_error </dev/null

openssl s_client -connect 10.20.0.12:8443 \
  -servername orders.service.internal \
  -verify_hostname orders.service.internal \
  -CAfile /etc/nginx/ca/orders-root-ca.pem \
  -verify_return_error </dev/null
~~~

With DNS service discovery, one name can return multiple IPs; verify every address to prevent "random 502s" when Nginx picks a node whose cert wasn't renewed.

### 14.3. Revocation Checking Is an Additional Concern

**`proxy_ssl_verify on`** mainly enforces chain, signature, validity, hostname, and TLS policy checks. **Do not assume** it automatically queries live OCSP/CRL servers for every upstream certificate.

Nginx/OpenSSL offer CRL capabilities such as **`proxy_ssl_crl`** in HTTP proxy where supported, yet CRL/OCSP distribution, freshness, and availability are **separate PKI operational designs**, not solved automatically by enabling verify. Frontend **`ssl_stapling`** also does not validate backend certs.

## 15. Additional Security for Upstream HTTPS

### 15.1. Never Let Clients Choose the Upstream Target

Configs like:

~~~nginx
# UNSAFE if $arg_target is client-controlled URL/name.
set $target $arg_target;
proxy_pass https://$target;
~~~

let attackers steer Nginx toward unintended internal hosts (**SSRF/open proxy**) or arbitrary domains. Enabling `proxy_ssl_verify` does not stop SSRF: an attacker can point to an endpoint holding a valid cert for an attacker-owned domain. Enforce **static upstream allowlists**, network egress controls, and never read TLS hostnames directly from user input.

### 15.2. Broader Trust Stores Demand Tighter Identity Policies

If Nginx trusts hundreds of public CAs while an app only calls one internal backend, hostname verification still guards the target name under normal PKI assumptions, yet a huge trust store increases the number of CAs able to sign for that name. Organizations often prefer a private CA or tightly scoped CA bundle with formal rotation, auditing, and key management.

### 15.3. Never Expose Secrets in Logs or Docs

When troubleshooting:

- Logging **cert subject, issuer, SAN, expiry, fingerprint, and `upstream_addr`** is fine where appropriate.
- Never post **private keys**, password files, Authorization headers, cookies, or customer data.
- Restrict read access to backend keys and mTLS client keys strictly to required processes/staff.
- Never install test CAs onto production OS stores just to silence a curl command.

### 15.4. Valid TLS Does Not Replace Application Security

An upstream with a valid cert can still return HTTP 500, misbehave in business logic, accept unauthenticated calls, or handle malicious payloads. **`proxy_ssl_verify`** protects **identity and transport**, not authorization, input validation, rate limiting, or monitoring.

## 16. Logging and Monitoring to Catch Certificate Bugs Early

Sample HTTP proxy logging:

~~~nginx
# Inside http context.
log_format tls_upstream_trace
    'rid="$request_id" request="$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'total_time=$request_time';

access_log /var/log/nginx/tls-upstream.log tls_upstream_trace;
error_log /var/log/nginx/tls-upstream-error.log warn;
~~~

**Access logs** link requests to selected peers and statuses, while **error logs** capture cert verify failures, SSL handshakes, DNS, and TCP connects. Requests retrying multiple peers list multiple addresses in **`$upstream_addr`**.

**`$upstream_connect_time`** includes upstream setup time including TLS handshakes per proxy mode, yet it **is no substitute** for confirming cert verification works—inspect verify directives and error logs. No built-in HTTP access log variable dumps the full upstream certificate chain per request.

Metrics worth tracking:

| Metric / Alert | Meaning |
| --- | --- |
| Count of **502**s from SSL handshake/verify errors | Bad node, CA, or SNI |
| Error rate per **`$upstream_addr`** | Pinpoints one pool backend with a broken cert |
| Leaf and intermediate expiry | Renew before requests fail |
| Unexpected fingerprint/issuer shifts | Detects unplanned rotations or wrong endpoints |
| TLS handshake and upstream connect latency | Tracks performance/connect issues; doesn't prove verify |
| Failed CA config reloads | Prevents assuming new trust config went live when `nginx -t` failed |
| Upstream DNS IP changes | Flags new nodes that may lack matching certs |
| Backend-side mTLS errors | Separates backend rejecting client cert from Nginx rejecting server cert |

Across multiple Nginx replicas, confirm every replica runs the identical CA bundle, TLS policy, and `proxy_ssl_name`; one stale pod causes sporadic errors while other pods look fine.

## 17. Upstream TLS Verification Deployment Checklist

1. **Map topology:** pinpoint where frontend TLS terminates and which hops genuinely use backend HTTPS.
2. **Pick service identity:** DNS/SAN every backend must present, independent of IPs or pool names.
3. **Prepare trusted CA:** PEM CA bundle from PKI admins; never include private keys.
4. **Enable verification:** explicitly set **`proxy_ssl_verify on`** and **`proxy_ssl_trusted_certificate`**.
5. **Tune chain depth:** check intermediate count and set matching **`proxy_ssl_verify_depth`**.
6. **Configure SNI:** set **`proxy_ssl_server_name on`** and **`proxy_ssl_name`** matching the server cert identity.
7. **Separate HTTP Host:** configure **`proxy_set_header Host`** per app contract without expecting Host to alter SNI.
8. **Probe every backend IP:** run `openssl s_client -servername -verify_hostname -CAfile -verify_return_error`.
9. **Check DNS and ports:** confirm Nginx targets the right IPs; working DNS doesn't mean working TLS.
10. **Validate Nginx config:** run `nginx -t`, reload cleanly, and test a proxied request.
11. **Run negative tests in staging:** wrong hostname, wrong CA, expired cert, missing intermediate, SNI off when backend needs SNI.
12. **Verify mTLS separately:** if backend requires client certs, configure `proxy_ssl_certificate`/key and backend client checks.
13. **Watch logs and expiry:** monitor 502s, SSL handshake errors, issuer/fingerprint, and per-`$upstream_addr` errors.
14. **Plan CA rotation:** support controlled transition overlaps and retire old CAs on schedule.
15. **Keep network and app defenses:** firewall/NetworkPolicy, auth, rate limits; never accept user-supplied upstream URLs.
16. **Re-check on protocol changes:** HTTP proxy uses **`proxy_ssl_*`**; gRPC and stream use their own matching directives.

### 17.1. Note on gRPC and TCP Stream

This lesson covers **HTTP reverse proxying via `proxy_pass https://...`**. With **`grpc_pass grpcs://...`**, upstream verification uses **`grpc_ssl_*`** directives such as **`grpc_ssl_verify`**, **`grpc_ssl_trusted_certificate`**, **`grpc_ssl_name`**, and **`grpc_ssl_server_name`**. When Nginx runs as a **stream/TCP proxy** initiating upstream TLS itself, check stream module contexts and directives separately.

Never copy HTTP `location`/`proxy_ssl_*` blocks straight into gRPC or stream without checking module, protocol, context, and version. With **TLS passthrough**, Nginx doesn't terminate upstream TLS like an HTTP proxy; server verification stays with the end TLS client or upstream client layer.

## 18. Practice Scenarios

### Scenario A — HTTPS Without Verifying the Backend

Configuration:

~~~nginx
location /api/ {
    proxy_pass https://orders.service.internal:8443;
}
~~~

**Task:** state which hop Nginx encrypts, whether `proxy_ssl_verify` defaults on, and write the minimal config making Nginx verify the backend cert against an internal CA. Why isn't `https://` alone enough?

### Scenario B — Upstream Group Name Causes Hostname Mismatch

~~~nginx
upstream orders_pool {
    server 10.20.0.11:8443;
    server 10.20.0.12:8443;
}

location /api/ {
    proxy_pass https://orders_pool;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root-ca.pem;
}
~~~

Both backends hold SAN **`DNS:orders.service.internal`**. **Task:** explain why default name verification fails and add exact **`proxy_ssl_name`** and **`proxy_ssl_server_name`** lines. **Hint:** pool name is not the certificate hostname.

### Scenario C — Right CA, Missing Intermediate

Leaf cert is signed by **Issuing CA**; Nginx trusts **Root CA**, yet backend sends only the leaf without Issuing CA. `openssl s_client` reports **`unable to get local issuer certificate`**.

**Task:** identify where **`fullchain`** must be fixed and explain why raising `proxy_ssl_verify_depth` or disabling `proxy_ssl_verify` is the wrong fix for missing intermediates.

### Scenario D — Missing SNI Against a Multi-Vhost Backend

One IP hosts two TLS virtual hosts, **`users.service.internal`** and **`orders.service.internal`**. Nginx proxies to orders yet the backend consistently returns the users cert.

**Task:** distinguish SNI and Host, configure `proxy_ssl_server_name`/`proxy_ssl_name`, and explain why setting Host after the TLS handshake cannot alter the selected cert.

### Scenario E — One Expired Backend in a Pool

An upstream pool has three backends; only backend C has an expired certificate. Clients intermittently see 502.

**Task:** use **`$upstream_addr`**, error logs, and `openssl s_client` with `-connect` per IP, `-servername`, `-verify_hostname`, and `-CAfile` to isolate the bug. Why shouldn't raising retries or disabling verify be a permanent fix?

### Scenario F — Connecting by IP With Only a DNS SAN

Nginx runs `proxy_pass` **`https://10.20.0.11:8443`** while the leaf has SAN **`DNS:orders.service.internal`**.

**Task:** write the config verifying the DNS identity with SNI while distinguishing target IP from cert name. What attribute must the cert carry to verify by IP instead of DNS?

### Scenario G — Backend Requires mTLS

Backend requires a client certificate from Nginx while Nginx must verify the backend's server certificate.

**Task:** identify both verification directions, stating which uses **`proxy_ssl_certificate/key`** and which uses **`proxy_ssl_verify/trusted_certificate`**. May server verification be skipped just because a client cert is presented?

### Scenario H — CA Rotation

During a CA swap, backend A uses the old CA while backend B uses the new CA. Only some Nginx pods received the updated trust bundle.

**Task:** design a controlled dual-CA transition rollout, per-peer checks, retirement criteria for the old CA, and metrics catching pods stuck on stale bundles.

### Scenario I — Negative Verification Lab

Run the Section 13 lab with **`backend.lab.test`**. Record outcomes when:

1. Right CA and right `proxy_ssl_name`.
2. Right CA yet `proxy_ssl_name =` **`wrong.lab.test`**.
3. Right `proxy_ssl_name` yet CA file belongs to an unrelated root.

**Task:** compare client statuses, error log messages, and failing verification steps, then restore safe config.

### Self-Check Questions

1. Does client → Nginx TLS prove the upstream backend is authenticated?
2. What is HTTP proxy's usual default for **`proxy_ssl_verify`**?
3. Which certs belong in **`proxy_ssl_trusted_certificate`**—does it ever need the CA private key?
4. How does frontend **`ssl_certificate`** differ from **`proxy_ssl_trusted_certificate`**?
5. Why can't **`proxy_set_header Host`** replace **`proxy_ssl_name`**?
6. Which TLS component does **`proxy_ssl_server_name on`** affect?
7. With `proxy_pass https://orders_pool`, why can the default name fail to match backend SANs?
8. When Nginx connects by IP yet verifies a DNS SAN, what must be configured?
9. Does **`proxy_ssl_verify_depth`** govern chain depth or upstream server count?
10. How does a missing intermediate normally manifest even when the root CA is trusted?
11. Is a cert with a matching SAN accepted if expired?
12. Which side of mTLS do **`proxy_ssl_certificate/key`** solve?
13. Which **`openssl s_client`** flags verify hostname, SNI, and CA?
14. What can **`curl --resolve`** verify, and what can't it verify about Nginx config?
15. Why doesn't presenting an mTLS client certificate replace server certificate verification?
16. Does **`proxy_ssl_verify on`** guarantee online OCSP/CRL revocation checks for every upstream cert?
17. Why must **`connect() refused`** and **`certificate verify`** errors be diagnosed differently?
18. Why must CA rotation inspect every Nginx replica and every backend peer?
19. If a backend speaks gRPC over `grpcs://`, should you blindly copy HTTP `proxy_ssl_*` settings?
20. Why is letting clients choose upstream hostnames still dangerous even with `proxy_ssl_verify` enabled?

**Conclusion:** with Nginx as an HTTPS reverse proxy, **`proxy_pass https://...` merely initiates a TLS hop to the backend**. Authenticating the backend requires **`proxy_ssl_verify on`**, a trusted **`proxy_ssl_trusted_certificate`** bundle, right chain depth, and **`proxy_ssl_name`** matching SAN; add **`proxy_ssl_server_name on`** whenever the backend needs SNI to pick its cert. Keep CA trust, TLS identity, Host headers, and target IPs distinct, verify both pass and failure cases with OpenSSL and curl, and monitor expiry/CA rotation across every upstream peer. **Never disable TLS checks to hide 502s**: the goal is reaching the right authenticated backend, not merely making HTTP return 200.
