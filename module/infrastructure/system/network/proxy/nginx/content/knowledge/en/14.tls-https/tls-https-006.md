# Choosing TLS Versions and Cipher Suites for Compatibility Requirements

## 1. The Problem: HTTPS Works in Modern Browsers Yet Fails on Some Clients

An operations team upgrades an Nginx configuration from accepting broad TLS versions to a policy allowing only TLS 1.2 and TLS 1.3. Modern browsers connect normally, yet some older devices, Java libraries, API scanners, or integration partners report errors:

~~~text
SSL handshake failed
protocol version alert
no shared cipher
handshake failure
~~~

Three questions must be separated:

1. **Do the client and Nginx support a common TLS version?**
2. **Within that TLS version, can both sides agree on a cipher suite and related algorithms?**
3. **Are the certificate and server identity (SNI/hostname) valid and trusted?**

A failed handshake is not necessarily caused by `ssl_ciphers`. It can stem from protocol version, certificate, signature algorithms, key-exchange groups, SNI, CA policy, or network intermediaries.

This lesson sits in the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, focusing on Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. TLS decisions also affect HTTPS backend access, WebSocket, gRPC, caching, access control, rate limiting, logging, and troubleshooting in front of backends.

**Learning Objectives**

- Select an appropriate set of TLS versions for public services and integrations with specific compatibility requirements.
- Understand how TLS 1.2 and TLS 1.3 differ in cipher suite selection, key exchange, and signature algorithms.
- Use `ssl_protocols`, `ssl_ciphers`, and `ssl_prefer_server_ciphers` properly and understand their limits with TLS 1.3.
- Distinguish the impact of RSA/ECDSA certificates, SNI, CA chains, and client TLS libraries.
- Configure independent policies for **client → Nginx** and **Nginx → HTTPS upstream** connections.
- Verify negotiated TLS versions/ciphers with `openssl s_client`, `curl`, and access/error logs prior to rollout.
- Plan compatibility changes without accidentally reintroducing weak protocols into production.

## 2. Where Does TLS Sit in the Request Path?

Consider the system:

~~~text
Browser / Mobile / API client
             │
             │ HTTPS: TLS client <-> Nginx
             ▼
       Nginx public
       ├── SNI selects server/certificate
       ├── Negotiates TLS version/cipher
       ├── Decrypts HTTP request
       ├── Selects location
       └── proxy_pass
             │
             ├── Internal HTTP: no TLS on this hop
             │
             └── HTTPS: TLS client Nginx <-> Backend
                                  │
                                  ▼
                         App / upstream
~~~

Nginx is a **TLS server** on the client → Nginx hop. When using `proxy_pass https://...`, Nginx simultaneously acts as a **TLS client** connecting to the backend.

The two hops can have **different TLS policies**:

- Inbound: `ssl_protocols` and `ssl_*` directives for the public Nginx listener.
- Outbound: `proxy_ssl_protocols`, `proxy_ssl_ciphers`, `proxy_ssl_server_name`, and `proxy_ssl_verify` for HTTPS upstreams.
- If Nginx sits behind a TLS-terminating CDN, Internet clients negotiate TLS with the **CDN**, not directly with the Nginx origin. Nginx settings control only the TLS hops Nginx actually participates in.

For instance, a client using TLS 1.3 to Nginx while Nginx uses TLS 1.2 to the backend is **completely possible**: the two TLS sessions are distinct connections, and Nginx does not pass the raw inbound handshake through to the backend in standard HTTP reverse proxy mode.

## 3. What Does a TLS Handshake Negotiate?

### 3.1. Overview Steps

A modern TLS handshake can be visualized as:

~~~text
Client                                    Nginx HTTPS server
  │ ClientHello: versions, cipher suites, groups, SNI,
  │              signature algorithms, ALPN ...
  ├───────────────────────────────────────────────>│
  │                                                │
  │ ServerHello: selected version, cipher,
  │              key-share / related parameters
  │<───────────────────────────────────────────────┤
  │                                                │
  │ Certificate + proof of key possession
  │<───────────────────────────────────────────────┤
  │                                                │
  │ Verify CA, hostname, certificate validity
  │ Derive session keys and finish handshake
  │<══════════ bidirectional encrypted traffic ═══>│
  │                                                │
  │ GET / HTTP/1.1 or HTTP/2 request
  ├───────────────────────────────────────────────>│
~~~

This is a **conceptual diagram**; exact message ordering and structures differ between TLS 1.2 and TLS 1.3. HTTP is processed only after required TLS steps succeed.

### 3.2. Four Information Groups to Separate

| Component | Question It Answers | Examples |
|---|---|---|
| **Protocol version** | Which TLS version is used? | TLS 1.2, TLS 1.3 |
| **Cipher suite** | Which algorithms protect records and related components? | TLS_AES_128_GCM_SHA256 |
| **Key exchange / supported groups** | Which algorithm/group establishes shared secrets? | X25519, secp256r1 |
| **Certificate / signature** | How does the server prove identity and sign the handshake? | RSA or ECDSA cert, CA chain |

In TLS 1.2, cipher suite names bundle key exchange and authentication info, e.g., `ECDHE-RSA-AES128-GCM-SHA256`. In TLS 1.3, cipher suite names mainly describe AEAD and hash; key exchange and signature algorithms are negotiated **separately**, no longer encoded inside the suite name as in TLS 1.2.

Thus, "just picking a few strong ciphers" is insufficient if the client lacks a matching key-exchange group or rejects the server's certificate signature.

### 3.3. SNI and ALPN Are Not Cipher Suites

- **SNI** (*Server Name Indication*) tells the server which hostname the client wants to access during the TLS handshake, allowing Nginx to pick the matching virtual host/certificate.
- **ALPN** negotiates the application protocol over TLS, such as `http/1.1` or `h2`.
- **HTTP Host**/HTTP/2 `:authority` is HTTP routing metadata appearing at the application layer after the handshake.

TLS version, cipher, SNI, ALPN, and Host are related yet distinct mechanisms. A handshake can succeed while the subsequent HTTP request returns 404 because Host does not match a virtual host/backend.

## 4. Choosing TLS Versions

### 4.1. Baseline Policy for Modern Websites/APIs

For many modern public services, a sound baseline choice is:

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;
~~~

Meaning:

- **TLS 1.3** is preferred whenever both client and Nginx/TLS library support it. It removes many legacy options, trims handshake round-trips in several scenarios, and uses modern protection algorithms.
- **TLS 1.2** maintains compatibility with many clients lacking TLS 1.3, provided they still support safe cipher suites/algorithms allowed by the server.
- Legacy versions such as TLS 1.0, TLS 1.1, and older SSL protocols are excluded.

This is a **starting baseline to test**, not a guarantee that all of your clients are compatible or that every industry standard mandates the exact same policy.

### 4.2. Why Not Re-Enable TLS 1.0/1.1 to "Save" Legacy Clients?

TLS 1.0 and TLS 1.1 are deprecated by modern security standards; enabling them just for an old device expands attack surface and creates compliance issues.

When a client reportedly fails without TLS 1.0/1.1:

1. Verify whether the client truly lacks TLS 1.2, or merely lacks a matching cipher/CA/SNI.
2. Prioritize upgrading the client's OS, browser, SDK, Java runtime, or TLS library.
3. If temporary support is unavoidable because a system cannot be replaced right away, evaluate **an isolated endpoint or separate gateway, source-restricted and time-bound**, under your organization's security exception process.
4. Plan to retire the compatibility exception and track traffic using it.

Never downgrade the TLS policy of your entire public website for an unverified legacy integration.

### 4.3. Trade-Offs of Enabling TLS 1.3 Only

~~~nginx
ssl_protocols TLSv1.3;
~~~

This mode works well when **all clients are verified to support TLS 1.3** and product/policy allows it. However, many older devices, Java runtimes, and embedded HTTPS libraries support only TLS 1.2.

Enforcing TLS 1.3-only without checking your client matrix can break legacy mobile apps, B2B partners, and embedded hardware even while developer browsers work fine.

### 4.4. Policy Table by Audience

| System Group | Initial Policy to Evaluate | What Must Be Verified |
|---|---|---|
| Public websites & general APIs | TLS 1.2 + 1.3 | Real browsers/mobile devices, API clients, scanners |
| Internal microservices with controlled runtimes | TLS 1.2 + 1.3 or 1.3 only | Org policy, libraries, mTLS, certificates |
| B2B with multi-generation clients | TLS 1.2 + 1.3, vetted TLS 1.2 set | Partner SDK/Java/OpenSSL versions |
| Un-upgradeable legacy systems | Scoped, time-limited exception if approved | Security risk, network isolation, migration plan |
| Specialized compliance regimes | Per specific standard/approval | Ciphers, signature algorithms, CAs, crypto/FIPS modules |

There is no universal "compatible with everything yet strongest possible" cipher list for all contexts. Compatibility must be **measured on real clients** and cross-checked against security policy.

## 5. Cipher Suites in TLS 1.2

### 5.1. Reading an OpenSSL-Style Cipher Name

Example:

~~~text
ECDHE-RSA-AES128-GCM-SHA256
│     │   │       │   │
│     │   │       │   └─ Hash tied to TLS 1.2 PRF
│     │   │       └───── AEAD GCM mode
│     │   └───────────── 128-bit AES key
│     └───────────────── Authentication using RSA certificate/key
└─────────────────────── Ephemeral ECDHE key exchange
~~~

For TLS 1.2:

- **ECDHE** derives ephemeral session keys, providing *forward secrecy* when properly implemented.
- **RSA/ECDSA** in the suite name refers to server signature/authentication type, not encrypting all application messages with RSA.
- **AES-GCM** and **ChaCha20-Poly1305** are AEAD algorithms combining integrity authentication and record confidentiality.
- **CBC** is an older option with historical risks requiring careful operation; never re-enable it purely for maximum compatibility without a security review.

**Crucial distinction:** TLS 1.2 suites starting with `RSA-...` in OpenSSL naming use **static RSA key exchange**, which lacks forward secrecy unlike ECDHE. Do not confuse them with `ECDHE-RSA-...`, which uses ECDHE for key exchange and RSA for authentication.

### 5.2. Illustrative TLS 1.2 Suites

| OpenSSL Name of TLS 1.2 Suite | Key Traits | When Used |
|---|---|---|
| `ECDHE-RSA-AES128-GCM-SHA256` | ECDHE, RSA, AES-128-GCM | Server has RSA certificate, client supports AEAD |
| `ECDHE-ECDSA-AES128-GCM-SHA256` | ECDHE, ECDSA, AES-128-GCM | Server has appropriate ECDSA certificate |
| `ECDHE-RSA-AES256-GCM-SHA384` | ECDHE, RSA, AES-256-GCM | When clients and policy support it |
| `ECDHE-ECDSA-AES256-GCM-SHA384` | ECDHE, ECDSA, AES-256-GCM | Same, with ECDSA certificate |
| `ECDHE-RSA-CHACHA20-POLY1305` | ECDHE, RSA, ChaCha20-Poly1305 | Helpful on clients without AES hardware acceleration, if library supports it |
| `ECDHE-ECDSA-CHACHA20-POLY1305` | ECDHE, ECDSA, ChaCha20-Poly1305 | Same, with ECDSA certificate |

Not every Nginx/OpenSSL binary recognizes all of these names. Older OpenSSL builds may lack ChaCha20-Poly1305; configuring unsupported cipher names can fail `nginx -t` or fail to provide expected suites.

### 5.3. Pick an Explicit Policy Instead of Accepting Everything in `HIGH`

A common legacy directive:

~~~nginx
ssl_ciphers HIGH:!aNULL:!MD5;
~~~

This expression is group-based, letting the TLS library select suites matching its definition of `HIGH`. The resulting set shifts across OpenSSL versions, security levels, and OS policies. It **does not explicitly state** which ECDHE + AEAD suites the operator intends.

For TLS 1.2 with reasonably modern clients, a more auditable allowlist is:

~~~nginx
ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';
~~~

**Syntax note:** Nginx expects `ssl_ciphers` as **a single string argument** with cipher names separated by `:`. Do not split the list into multiple adjacent string arguments expecting string concatenation; write a single continuous string as above and in Section 7.

A proper allowlist both excludes weak ciphers and includes at least one cipher compatible with the server's installed RSA/ECDSA certificate type.

### 5.4. Security Is Not Just Larger Bit Counts

It is false that "AES-256 is always faster and better than AES-128 in every situation" or "ChaCha20 always beats AES-GCM." Relevant factors include:

- Security policy and compliance mandates;
- Hardware AES acceleration on client and server;
- CPU performance, latency, and throughput;
- Certificate type and signature algorithms;
- OpenSSL/TLS library, OS, and browser support;
- FIPS requirements or industry algorithm constraints.

For many workloads, AES-128-GCM and ChaCha20-Poly1305 are both solid choices. Never weaken security to save a couple of milliseconds without measuring first.

## 6. TLS 1.3: Key Differences in Ciphers and Algorithms

### 6.1. TLS 1.3 Cipher Suite Names

Common TLS 1.3 suites:

~~~text
TLS_AES_128_GCM_SHA256
TLS_AES_256_GCM_SHA384
TLS_CHACHA20_POLY1305_SHA256
~~~

TLS 1.3 does not use `ECDHE-RSA-AES128-GCM-SHA256`-style naming as in TLS 1.2. Key exchange/groups and signatures are negotiated in separate handshake fields.

Key design traits:

- TLS 1.3 strips out legacy mechanisms, standardizing on AEAD algorithms.
- Static RSA key exchange no longer exists as a cipher suite option.
- PSK/session resumption and key exchange follow distinct rules; do not treat resumed sessions identically to fresh full handshakes.
- Certificate/signature algorithms must still be mutually supported, even though they are no longer encoded in the TLS 1.3 suite name.

### 6.2. `ssl_ciphers` Does Not Control TLS 1.3 the Same Way

This is a very common configuration mistake:

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers 'ECDHE-RSA-AES128-GCM-SHA256';
~~~

`ssl_ciphers` configures cipher suites for TLS 1.2 and older per the TLS library mechanism. **Do not assume TLS 1.3 is restricted solely to the single TLS 1.2 suite listed above**.

TLS 1.3 uses its own ciphersuite group and TLS-library configuration path. Where supported by Nginx/OpenSSL, `ssl_conf_command` can pass TLS configuration directives directly to OpenSSL, though support depends on Nginx version, OpenSSL version/build, and OS policy.

Example **only when support has been verified**, not mandatory on every server:

~~~nginx
# Requires Nginx/OpenSSL support for ssl_conf_command and Ciphersuites.
ssl_conf_command Ciphersuites
    TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256;
~~~

If your environment lacks support or has different compliance requirements, do not copy verbatim. In many deployments, keeping **the vetted TLS 1.3 defaults of a modern controlled library** is simpler and easier to maintain than micro-managing suites. Verify with a live handshake to confirm what the server permits.

### 6.3. Supported Groups and Signatures Can Still Break Handshakes

TLS 1.3 supports groups like `X25519` or `secp256r1`, depending on TLS library and policy. Not every client supports every group.

Nginx offers `ssl_ecdh_curve` to control curves/groups where appropriate. However, misconfiguring that list can eliminate overlap with clients. **Do not arbitrarily restrict supported groups** without a specific requirement and a test matrix.

Example:

~~~nginx
# Optional if library defaults satisfy policy.
ssl_ecdh_curve auto;
~~~

Also inspect RSA/ECDSA certificates, signature algorithms, chains, validity dates, and CA lists. Supporting TLS 1.3 on both client and server **does not automatically guarantee** the handshake succeeds.

## 7. Complete Nginx HTTPS Config for a Lab Environment

This is a **standalone configuration** illustrating public HTTPS with TLS 1.2 and TLS 1.3, TLS 1.2 AEAD/ECDHE selection, and reverse proxying to an internal HTTP backend. Do not paste the whole file directly inside an existing Nginx `http` block.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    # Canonical HTTP redirect: use a fixed target hostname.
    server {
        listen 80;
        server_name app.example.test;
        return 301 https://app.example.test$request_uri;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        # Matching certificate and private key; update paths.
        ssl_certificate     /etc/nginx/tls/app.example.test/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app.example.test/privkey.pem;

        # Client -> Nginx TLS versions.
        ssl_protocols TLSv1.2 TLSv1.3;

        # TLS 1.2: single string containing ECDHE + AEAD suites.
        ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305';

        # Affects TLS 1.2 cipher preference, not TLS 1.3 selection.
        ssl_prefer_server_ciphers off;

        ssl_session_cache shared:SSL:10m;
        ssl_session_timeout 10m;
        ssl_session_tickets off;

        # Leave 0-RTT off until replay risk is evaluated.
        ssl_early_data off;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
~~~

### 7.1. Prerequisites for This Config to Work

1. Replace `app.example.test` with a real hostname, matching DNS records, and a certificate whose SAN covers that hostname.
2. Update `fullchain.pem` and `privkey.pem` paths to real files and secure the private key. Never use self-signed certs in public production if clients do not trust that CA.
3. A backend service must actually listen on `127.0.0.1:9000` and serve the Host Nginx sends; otherwise TLS may succeed while requests return `502` or `404`.
4. Ensure privileges for ports 80/443 and avoid listener/vhost conflicts in existing configs.
5. Running OpenSSL/Nginx must support TLS 1.3 and all listed TLS 1.2 suites. If ChaCha20-Poly1305 or TLS 1.3 is unsupported, never ignore `nginx -t` errors.
6. This config uses a single certificate. With only an RSA certificate, `ECDHE-ECDSA-*` suites will not be selected for those sessions; with only ECDSA, the reverse holds. Both groups are listed to illustrate multi-cert capability.
7. `ssl_session_tickets off` reduces ticket-key management dependencies; it also impacts session resumption behavior depending on protocol and version. Weigh performance vs. key-sync across multi-replica setups.

**Scope:** This illustrates TLS policy, excluding operational features such as OCSP, mTLS, HTTP/2, HTTP/3, HSTS, access controls, and automated certificate reloads. Do not treat it as a complete hardening template for every system.

### 7.2. Why Does the Redirect Use a Fixed Hostname?

~~~nginx
return 301 https://app.example.test$request_uri;
~~~

A fixed target avoids pulling arbitrary client-supplied Host headers into canonical redirects. Using `https://$http_host$request_uri` without validation lets attackers manipulate the Host header to craft unintended redirect URLs. For multiple valid hostnames, define explicit mappings per hostname or separate virtual hosts.

### 7.3. Is `ssl_prefer_server_ciphers on` Always Needed?

~~~nginx
ssl_prefer_server_ciphers on;
~~~

For TLS 1.2, this prefers the server's ordered cipher list under applicable conditions. Setting `off` respects the client's preference instead.

There is no one-size-fits-all answer. Forcing server order favoring AES-GCM over ChaCha20 can degrade performance on clients lacking AES hardware acceleration compared to letting them pick. Base the decision on policy, benchmarks, and client mix rather than assuming `on` is automatically safer.

## 8. RSA, ECDSA, and Certificate Compatibility

### 8.1. Why Can Two TLS 1.2 Clients Pick Different Ciphers?

Suppose Nginx has only an ECDSA certificate. A legacy client accepts only RSA certificates with `ECDHE-RSA-*` TLS 1.2 suites. Even though both support TLS 1.2, they have **no shared authentication/signature mechanism**, causing the handshake to fail.

Conversely, an RSA certificate works with many legacy TLS 1.2 clients still supported, whereas an ECDSA certificate can offer smaller signatures/better performance in some cases while constrained by client support.

### 8.2. Providing Both RSA and ECDSA When Needed

Nginx supports declaring multiple certificate/key pairs of different key types in compatible versions/libraries:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/rsa-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/rsa-privkey.pem;

    ssl_certificate     /etc/nginx/tls/ecdsa-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ecdsa-privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;

    # Application cipher/routing config per shared policy.
}
~~~

Nginx and the TLS library can pick the certificate type matching client capabilities, SNI, and negotiated algorithms. However, validate **both certificate chains**, key permissions, expiry dates, and SANs—do not test only with a modern browser.

Multi-certificate support in Nginx has OpenSSL version prerequisites. On very old builds, verify support and upgrade rather than assuming all binaries share identical features.

### 8.3. Do Not Confuse Certificate Signatures With TLS Ciphers

- An RSA certificate does not mean TLS 1.3 uses "static RSA key exchange."
- TLS 1.3 can use an RSA certificate for authentication while key exchange uses TLS 1.3 mechanisms.
- In TLS 1.2, `ECDHE-RSA-*` means ECDHE key exchange with RSA authentication; it is not static `RSA-*` key exchange.
- CA policies, RSA key lengths, ECDSA curves, and signature algorithms must be evaluated separately against organizational security standards.

## 9. Virtual Hosts, SNI, and `ssl_protocols`: Directive Placement Matters

### 9.1. One IP Can Serve Multiple Hostnames

Example:

~~~text
198.51.100.10:443
       ├── SNI app.example.test   → certificate/app config A
       ├── SNI api.example.test   → certificate/app config B
       └── Missing/other SNI      → default TLS server
~~~

The TLS handshake starts **before** Nginx reads HTTP Host. Consequently, properties of the listener or default TLS server can influence the handshake before SNI processing completes.

For `ssl_protocols`, Nginx documentation stresses placing the protocol list on the listener's **default server**, because the TLS library evaluates protocol versions very early in the handshake before SNI-specific config applies. Never assume virtual hosts on the same IP:port are completely independent on byte one.

### 9.2. Distinguishing `default_server` and `server_name`

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default-privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
}

server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app-privkey.pem;
}
~~~

This is a structural snippet, incomplete for a standalone website; it still requires locations/responses and aligned TLS policies.

- `default_server` selects the default server on a specific listener.
- `server_name _;` is a convention placeholder, **not a catch-all wildcard**.
- Clients omitting SNI receive the default certificate or custom policy handling.
- Old clients without SNI support cannot pick the right certificate on a shared IP even if they support TLS 1.2.

To reject handshakes for invalid hosts, consider `ssl_reject_handshake` in supporting Nginx versions and design the default server accordingly. Never paste it onto older systems without running `nginx -t` first.

### 9.3. Correct SNI Alone Is Not Enough for HTTP Routing

Suppose SNI and the certificate match `app.example.test`, yet the HTTP request inside TLS carries `Host: other.example.test`. The backend/virtual host may return 400/404/421 depending on configuration and authority policy. Never try fixing this by lowering the TLS version.

When debugging, separate:
1. Where did the TCP connection land?
2. Which SNI was sent?
3. Which certificate did Nginx present?
4. Which protocol/cipher was selected?
5. Which HTTP Host/authority and location were processed?

## 10. HTTPS Between Nginx and Upstream Is an Independent Policy

### 10.1. `proxy_ssl_*` Directives Instead of Inbound `ssl_*`

Suppose the frontend accepts TLS 1.2/1.3 on port 443 and must proxy to an HTTPS backend on port 8443.

Declared in the `http` context:

~~~nginx
upstream secure_backend {
    server 10.20.0.11:8443;
    server 10.20.0.12:8443;
}
~~~

Inside the frontend virtual host:

~~~nginx
location /api/ {
    proxy_pass https://secure_backend;

    # HTTP Host so backend selects the right virtual host.
    proxy_set_header Host app.internal.test;
    proxy_set_header X-Forwarded-Proto $scheme;

    # TLS for the Nginx -> backend connection.
    proxy_ssl_protocols TLSv1.2 TLSv1.3;
    proxy_ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';

    proxy_ssl_server_name on;
    proxy_ssl_name app.internal.test;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Each directive serves a dedicated role:

| Directive | Purpose |
|---|---|
| `ssl_protocols` | TLS versions on the client → Nginx connection |
| `proxy_ssl_protocols` | TLS versions on the Nginx → upstream connection |
| `ssl_ciphers` | Inbound TLS 1.2-and-older cipher policy per SSL module |
| `proxy_ssl_ciphers` | Upstream cipher policy per HTTP proxy SSL |
| `proxy_ssl_server_name on` | Sends SNI when Nginx connects to HTTPS upstream |
| `proxy_ssl_name` | Name used for upstream SNI and hostname verification |
| `proxy_ssl_verify on` | Enables backend certificate verification |
| `proxy_ssl_trusted_certificate` | Supplies trusted CA for upstream verification |
| `proxy_set_header Host` | HTTP Host used to select backend virtual host |

**Note:** `proxy_ssl_ciphers` does not reset TLS 1.3 cipher suites the same way `proxy_ssl_protocols` sets versions. TLS 1.3 still follows TLS-library ciphersuite settings. If fine-grained control is needed, check build capabilities and verify with a live upstream handshake.

### 10.2. Why Can Upstream HTTPS Fail Even When Clients Reach the Frontend?

Possible causes:

- Outbound Nginx allows only TLS 1.3 while the backend supports only TLS 1.2.
- The backend holds a cert for `app.internal.test` while SNI/verify name was left as `secure_backend`.
- Internal CA is missing or the certificate chain is broken.
- One backend replica presents a different RSA/ECDSA certificate incompatible with TLS policy.
- The backend accepts only TLS 1.2 ciphers excluded by `proxy_ssl_ciphers`.
- Both TLS connections succeed, yet wrong HTTP Host makes the backend return 404.

Never try fixing any of these by downgrading `ssl_protocols` on the public listener: that is a **different TLS hop**.

### 10.3. Client Certificates (mTLS) Are an Additional Dimension

If the backend requires mTLS, Nginx may need `proxy_ssl_certificate` and `proxy_ssl_certificate_key` to present Nginx's own client certificate. This policy **authenticates Nginx to the backend**, distinct from `ssl_client_certificate` and `ssl_verify_client` where Nginx requires public clients to present certificates.

Enabling TLS 1.2/1.3 does not enable mTLS automatically. Coordinate CAs, client identities, rotation, and access controls per design.

## 11. Inspecting the Environment Before Changing TLS

### 11.1. Check Nginx Version and TLS Library

~~~bash
nginx -V
openssl version -a
~~~

`nginx -V` shows Nginx version, build flags, and linked TLS library details. `openssl version -a` shows the CLI OpenSSL version invoked in your shell.

**These two versions can differ:** an Nginx binary may be compiled/linked against a different TLS library than the system CLI `openssl`. Never infer Nginx TLS 1.3 capability merely because CLI `openssl` accepts `-tls1_3`.

Check documentation for **the actual running Nginx and TLS library**, including OS cryptographic/FIPS policies. Older Nginx/OpenSSL builds may lack TLS 1.3 or newer directives.

### 11.2. Inspect TLS 1.2 Ciphers Known to OpenSSL CLI

~~~bash
openssl ciphers -v 'ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES128-GCM-SHA256'
~~~

This verifies how **OpenSSL CLI** parses cipher names and attributes. It does not replace a handshake with Nginx and does not prove which cert/cipher is negotiated at runtime.

Do not confuse TLS 1.2 `openssl ciphers` output with actually enabled TLS 1.3 suites; depending on OpenSSL version, the tool takes separate flags and displays multiple protocols.

### 11.3. Verify Syntax and Effective Config Read from Disk

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` validates syntax, accepted cipher strings per build, and readability of referenced files.
- `nginx -T` prints included files and the effective textual configuration.

**A passing `nginx -t` does not prove every client can connect.** It does not test client TLS matrices, SNI, CA chains, ALPN, or live backend TLS handshakes.

`nginx -T` can print secret paths and sensitive settings; never post the raw dump in public channels.

## 12. Testing TLS Versions, Cipher Suites, and Certificates With OpenSSL

### 12.1. Test With Proper SNI and Hostname

If Nginx listens on port 443 on the test machine:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Flags:

- `-connect`: TCP target.
- `-servername`: sends SNI matching the hostname.
- `-verify_hostname`: verifies the certificate hostname (where CLI supports it).
- `-verify_return_error`: ensures certificate errors are not ignored.
- `-brief`: prints concise handshake info in supporting OpenSSL versions.

For internal-CA certificates, add `-CAfile /path/to/trusted-ca.pem`. For public certificates, the host needs an up-to-date trust store.

### 12.2. Force TLS 1.2

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_2 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Confirm the negotiated protocol is TLS 1.2 and the cipher belongs to the allowlist. If it fails, inspect OpenSSL CLI, certificate, SNI, suites, and error logs before assuming "TLS 1.2 is off."

### 12.3. Force TLS 1.3

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

`-tls1_3` requires an OpenSSL CLI supporting TLS 1.3. If the CLI rejects the flag, test with a newer client; `unknown option` does not prove Nginx lacks TLS 1.3.

To test a specific TLS 1.3 suite on supporting OpenSSL versions, use `-ciphersuites`:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_3 \
  -ciphersuites TLS_AES_128_GCM_SHA256 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Failure to negotiate a suite may stem from Nginx, OpenSSL policy, key-exchange/signature groups, or certificate setup; read full error details before concluding.

### 12.4. Test TLS 1.2 With a Specific Cipher

Against a server with a matching RSA certificate:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_2 \
  -cipher ECDHE-RSA-AES128-GCM-SHA256 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

If the server uses an ECDSA cert or client policy blocks that suite, the handshake fails even though TLS 1.2 is active. Never test an RSA-only cipher and conclude TLS 1.2 is completely broken.

### 12.5. Negative Test: Legacy Protocols Must Be Rejected

If your OpenSSL CLI can still attempt TLS 1.1:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_1
~~~

Under a `TLSv1.2 TLSv1.3` policy, a TLS 1.1 handshake is **expected to fail**. However, if the OpenSSL CLI blocks TLS 1.1 locally before sending a packet, that result does not prove the server rejected it; use an authorized compatibility scanner on staging capable of sending legacy handshakes safely.

Never re-enable TLS 1.1 in production just so the command "works."

### 12.6. Never Treat `-k` as Proof of Secure HTTPS

A command like:

~~~bash
curl -k https://app.example.test/
~~~

can help separate certificate verification failures from other bugs in a **controlled lab**, yet `-k` skips certificate validation and proves nothing about server identity. Passing checks must have valid certificates, hostnames, and trust chains without bypassing checks.

## 13. Client-Side Verification With `curl`

Before public DNS points to a test host, `curl --resolve` pins the target IP while keeping the URL hostname/SNI:

~~~bash
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

For private CAs, add `--cacert /path/to/trusted-ca.pem`.

### 13.1. Pin Strictly to TLS 1.2

~~~bash
curl -v \
  --resolve app.example.test:443:127.0.0.1 \
  --tlsv1.2 --tls-max 1.2 \
  https://app.example.test/
~~~

### 13.2. Pin Strictly to TLS 1.3

~~~bash
curl -v \
  --resolve app.example.test:443:127.0.0.1 \
  --tlsv1.3 --tls-max 1.3 \
  https://app.example.test/
~~~

Older curl/libcurl builds may lack `--tls-max` or TLS 1.3 support. **`--tlsv1.2` alone may only set a minimum version**, not pin strictly to 1.2; add `--tls-max` when supported to test a single version accurately.

Read verbose output to confirm negotiated protocol/cipher, certificate verification, and HTTP response. Receiving 502 after inbound TLS succeeds points to upstream HTTP/HTTPS or backend bugs, not inbound ciphers.

### 13.3. Checking ALPN When HTTP/2 Is Needed

Browsers using HTTP/2 over HTTPS require ALPN and matching HTTP/2 configuration. TLS 1.3 **does not automatically enable HTTP/2**; TLS 1.2 can equally transport HTTP/2 under valid protocol/cipher rules.

Nginx HTTP/2 syntax varies by version: newer builds support `http2 on;` inside `server`, whereas older configs used `http2` on `listen`. Always check your Nginx version before editing, and avoid confusing ALPN issues with cipher issues.

## 14. Logging Negotiated TLS Parameters

A diagnostic log format for `http`:

~~~nginx
log_format tls_audit
    'time=$time_iso8601 client=$remote_addr '
    'server=$server_name sni="$ssl_server_name" '
    'protocol=$ssl_protocol cipher="$ssl_cipher" '
    'session_reused=$ssl_session_reused '
    'status=$status upstream="$upstream_addr" '
    'request="$request" rt=$request_time';
~~~

And inside `server` or `location`:

~~~nginx
access_log /var/log/nginx/tls-audit.log tls_audit;
~~~

Key variables:

| Variable | Meaning |
|---|---|
| `$ssl_protocol` | TLS version of the **client → Nginx** connection |
| `$ssl_cipher` | Negotiated cipher suite on inbound TLS |
| `$ssl_server_name` | SNI sent by the client, if any |
| `$ssl_session_reused` | Session reuse status per implementation |
| `$upstream_addr` | Backend address the HTTP request was proxied to |
| `$status` | Final HTTP status logged for the request |

**Important:** If the TLS handshake fails **before Nginx receives an HTTP request**, no access log line may be written for that connection. Inspect `error_log`, TLS/load-balancer metrics, and client logs. Never mistake "no access log" for "nobody tried to connect."

Avoid logging full queries/cookies/sensitive tokens just to audit TLS. When logging `$request`, protect logs and redact secrets if URLs carry them.

### 14.1. Sample Log Reading

~~~text
sni="app.example.test" protocol=TLSv1.3 cipher="TLS_AES_128_GCM_SHA256" status=200
sni="app.example.test" protocol=TLSv1.2 cipher="ECDHE-RSA-AES128-GCM-SHA256" status=200
~~~

These lines show **inbound handshakes completed** and HTTP requests were handled. You cannot deduce backend TLS version from frontend `$ssl_protocol`. To inspect outbound TLS, run dedicated probes against the backend or check telemetry on that layer.

## 15. Failure Matrix and Root-Cause Isolation

| Symptom | Possibilities | How to Verify |
|---|---|---|
| Client reports `protocol version` | No shared TLS version | Test TLS 1.2/1.3 explicitly with appropriate client; check `ssl_protocols` |
| `no shared cipher` | No common TLS 1.2 cipher or cert/algorithm mismatch | Check `ssl_ciphers`, RSA/ECDSA, OpenSSL capabilities |
| TLS 1.2 works, TLS 1.3 fails | Nginx/client library lacks TLS 1.3, config, or policy | `nginx -V`, `openssl s_client -tls1_3` |
| TLS 1.3 works, legacy client fails | Client supports only TLS 1.2/1.1 or older suites | Check client runtime, supported versions, and ciphers |
| Wrong hostname in certificate | Wrong SNI, certificate SAN mismatch | `-servername`, `-verify_hostname`, vhost cert/chain |
| `unknown CA` / certificate verify failed | Missing CA chain, client untrusted CA, expired cert | Verify against proper CA and hostname |
| `nginx -t` fails on cipher string | OpenSSL build rejects cipher/name or bad syntax | Check single-string `ssl_ciphers` and TLS library version |
| Browser HTTPS works, old Java fails | Java trust store, protocol/cipher, SNI, or signature algorithm | Test exact Java runtime and client TLS debug logs |
| Right SNI yet HTTP 404/421 | Mismatched HTTP Host/authority/location/backend | Inspect HTTP request after handshake |
| Inbound TLS fine, returns 502 | Upstream TCP/TLS/Host/timeout failure | `error_log`, `proxy_ssl_*`, and backend checks |
| Only one Nginx replica fails | Config/cert/OpenSSL differs across nodes | Compare binaries, cert chains, configs, and handshakes |
| TLS 1.2 cipher breaks policy despite `ssl_ciphers` | Another vhost/default server, library policy, or front proxy | Compare SNI, negotiated cipher, and actual TLS tier |
| Missing access log for TLS-failing client | Handshake aborted prior to HTTP request | Check error log, CDN/LB, and `s_client` tests |
| Some HTTP/2 clients fail | ALPN/HTTP2 policy, cipher restrictions, library | Check negotiated ALPN, protocol, and server config |
| Clients slow after cipher change | Client/CPU algorithm perf, session resumption, network | Benchmark client group alongside CPU/handshake metrics |

### 15.1. Sequential Investigation Workflow

1. Identify whether TLS terminates at **CDN, load balancer, or Nginx**.
2. Record client type/version, IP, hostname, timestamp, and non-secret error messages.
3. Check Nginx version/TLS library and `nginx -T` on the exact replica.
4. Test SNI and hostname/certificate using `openssl s_client` with verification.
5. Test TLS 1.2 and TLS 1.3 individually, then specific ciphers if needed.
6. Read error logs and access logs with `$ssl_protocol` and `$ssl_cipher`.
7. If the inbound handshake succeeds yet HTTP fails, inspect Host, location, upstream TCP/TLS, or the application.
8. Apply small changes on staging/canary and repeat the exact test matrix.

Never change TLS versions, ciphers, certificates, HTTP/2, and backend settings simultaneously without cause; otherwise you will not know which change resolved the issue.

## 16. Designing Compatibility Policies and Safe Rollouts

### 16.1. Build a Client Matrix Before Changing Anything

Collect at minimum:

| Client Group | Required Information | How to Verify |
|---|---|---|
| Desktop/mobile browsers | OS, browser version, TLS support | Test on real devices/clients |
| Mobile apps | SDK/HTTP stack, minimum supported OS | Test against active user releases |
| Java/.NET/Python/Go API clients | TLS library/runtime, trust store | Test using exact production runtime/image |
| IoT/embedded devices | Fixed protocols/ciphers, cert trust | Test real hardware or firmware |
| B2B partners | Endpoints, TLS policy, certificate requirements | Joint integration test plan with partner |
| CDN/LB | Edge TLS policy and origin TLS policy | Test both connections |
| Internal backends | TLS server/client, mTLS, SNI/certs | Probe directly from the Nginx environment |

For legacy clients, determine whether failures stem from **TLS version**, **cipher**, **certificate**, **SNI**, or **CA**. Often the proper fix is updating the client trust store rather than weakening protocols.

### 16.2. Rollout Steps

1. **Inventory:** list active clients and TLS 1.2/1.3 ratios from telemetry, segmented by hostname/partner.
2. **Policy:** choose TLS versions and ciphers meeting security requirements; obtain formal approvals for any exceptions.
3. **Staging:** verify full handshakes/resumption, RSA/ECDSA, SNI, CA, TLS 1.2/1.3, HTTP/1.1, and HTTP/2.
4. **Canary:** roll out to a subset of replicas or test domain before global cutover.
5. **Observe:** TLS handshake error logs, connection success, HTTP 4xx/5xx, client issues, and CPU/latency.
6. **Expand:** widen rollout when metrics hold steady; keep clear abort criteria and rollback to prior config/cert.
7. **Finalize:** update client minimum-requirement docs, notify legacy integrations, and track exception retirement.

**Remember:** rolling back security policy does not mean "re-enable all legacy ciphers as fast as possible." Recovery plans must remain scoped and approved; prioritize updating clients/CAs or isolating legacy gateways.

### 16.3. HSTS Prevents Browsers from Falling Back to HTTP for Broken HTTPS

Header:

~~~nginx
add_header Strict-Transport-Security "max-age=300" always;
~~~

should be enabled on HTTPS only after verifying domains, certificates, and redirects. HSTS makes browsers enforce HTTPS for its duration; it **does not fix TLS handshake errors**. If HTTPS breaks, browsers will refuse HTTP fallbacks while HSTS remains active.

Never enable `includeSubDomains`, long durations, or preload merely from a template before auditing all subdomains and operations. `300` here illustrates cautious rollout, not a long-term security policy.

### 16.4. TLS 1.3 0-RTT and Replay

TLS 1.3 allows sending early application data during configured session resumptions. **Early data/0-RTT carries replay risk**, especially for non-idempotent requests like payment POSTs.

Do not enable `ssl_early_data on;` solely for latency gains without anti-replay controls, `$ssl_early_data` awareness, and method/action restrictions. For most applications, leaving 0-RTT off is simpler and safer.

TLS 1.3 **does not make** every HTTP POST safely retryable or immune to application-layer replay.

### 16.5. HTTP/3 and QUIC

HTTP/3 runs over QUIC, which embeds TLS 1.3 security. However, **enabling TLS 1.3 for HTTPS/TCP does not turn on HTTP/3/QUIC**. HTTP/3 requires explicit build support, separate listener/protocol configuration, UDP/network readiness, and client testing.

When running gRPC or WebSocket, verify ALPN, HTTP versions, backend routes, and timeouts too; stronger ciphers alone do not guarantee application streams function.

## 17. Practice Exercises and Suggested Answers

### Exercise 1 — Choosing TLS for a Public Website

A website serves modern browsers plus some mobile apps limited to TLS 1.2. The team wants to prefer TLS 1.3 without breaking those apps.

**Hint:** Start with `ssl_protocols TLSv1.2 TLSv1.3;`, choose TLS 1.2 AEAD/ECDHE suites matching the certificate, measure real clients, and verify CA/SNI. Never re-enable TLS 1.0/1.1 merely to boost connection counts.

### Exercise 2 — TLS 1.2 and TLS 1.3 Cipher List

Config:

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers 'ECDHE-RSA-AES128-GCM-SHA256';
~~~

**Question:** Can you conclude TLS 1.3 permits only the suite listed above?

**Hint:** No. `ssl_ciphers` does not control TLS 1.3 equivalently; TLS 1.3 uses its own ciphersuites and TLS library settings. Test a live TLS 1.3 handshake.

### Exercise 3 — RSA and ECDSA

A server has only an ECDSA certificate installed; a legacy client accepts only RSA certificates/TLS 1.2 `ECDHE-RSA-...` suites.

**Question:** Since both support TLS 1.2, are they guaranteed to connect?

**Hint:** No. There must be overlap in authentication/signature algorithms and cipher suites. Consider adding an RSA certificate where Nginx/TLS library supports dual certs after reviewing chains and security policy.

### Exercise 4 — Picking Cipher Suites With Forward Secrecy

Compare `ECDHE-RSA-AES128-GCM-SHA256` with a TLS 1.2 suite using static RSA key exchange.

**Hint:** ECDHE provides forward secrecy by design; static RSA key exchange does not. Pick ECDHE + AEAD rather than merely seeing "RSA" in the name.

### Exercise 5 — Reading Outbound Config

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;

location / {
    proxy_pass https://backend_pool;
}
~~~

**Question:** Does this guarantee Nginx → backend connections use only TLS 1.2/1.3, send SNI, and verify certificates?

**Hint:** No. `ssl_protocols` governs inbound TLS. Outbound requires checking `proxy_ssl_protocols`, `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and the proper CA.

### Exercise 6 — Handshake Missing SNI

Nginx serves `api.example.test` and `shop.example.test` on the same IP:443; an old client omits SNI and gets a certificate mismatch.

**Hint:** The client likely received the default TLS server's certificate. Inspect SNI, `default_server`, SANs, and separate hostnames/IPs if supporting non-SNI clients is mandatory; never downgrade ciphers to fix a certificate name mismatch.

### Exercise 7 — Pinning an Exact Version With `curl`

A team runs:

~~~bash
curl --tlsv1.2 https://app.example.test/
~~~

and concludes TLS 1.2 works because the request returned 200.

**Hint:** In many curl versions, `--tlsv1.2` sets a minimum, so it likely negotiated TLS 1.3. Add `--tls-max 1.2` where supported and check verbose output to test strictly 1.2.

### Exercise 8 — TLS 1.1 Test Fails Locally

A modern OpenSSL tool refuses `-tls1_1` due to its own client policy.

**Hint:** Does that prove Nginx rejects TLS 1.1? Not yet. The failure may occur before any ClientHello leaves the client. Inspect live server configuration and run an authorized negative test from a tool able to send TLS 1.1 against staging.

### Exercise 9 — `no shared cipher` Only on Old Java

Nginx supports TLS 1.2/1.3, limiting TLS 1.2 to ECDHE + AES-GCM/ChaCha20. An older Java runtime fails with handshake failure.

**Hint:** Inspect that runtime's cipher suites, CA trust store, signature algorithms, and JSSE/security policy. Prefer upgrading Java/libraries; never inject CBC/static RSA across your entire public website without review.

### Exercise 10 — Enabling HSTS Before HTTPS Stabilizes

A team sets one-year HSTS with `includeSubDomains` and preload while one subdomain lacks a valid certificate.

**Hint:** High operational risk. Audit every subdomain, cert/redirect, roll out HSTS in phases, and expand only after complete validation.

### Exercise 11 — 502 Error After Raising Inbound TLS

Clients complete TLS 1.3 handshakes with Nginx, yet the app returns 502. Nginx proxies to an HTTPS backend supporting only TLS 1.2.

**Hint:** Check `proxy_ssl_protocols`, SNI, certificate verification, and upstream error logs. Do not lower client-facing `ssl_protocols` to fix the Nginx → backend hop.

### Exercise 12 — Building a Pre-Rollout Compatibility Test Matrix

An API serves browsers, old Android apps, Java 8 partners, internal HTTPS backends, and multi-replica Nginx.

**Task:** list at least eight pre-deployment checks.

**Hint:** TLS 1.2 succeeds; TLS 1.3 succeeds; TLS 1.1 rejected; RSA client TLS 1.2; ECDSA client; SAN/CA chain; valid/invalid SNI; session resumption; ALPN HTTP/2; negotiated cipher match; real Java build; backend HTTPS version/SNI/cert; cert expiry; cross-replica consistency; client via CDN; HSTS; 0-RTT remains off. Record pass/fail and explain failures per layer.

## 18. Deployment Checklist

- **Real clients:** know which browsers, mobile apps, Java/SDKs, and devices need TLS 1.2. Are any still on TLS 1.0/1.1?
- **Protocols:** is `ssl_protocols TLSv1.2 TLSv1.3;` supported by Nginx and its TLS library?
- **TLS 1.2 suites:** does `ssl_ciphers` pick ECDHE + AEAD matching RSA/ECDSA certs and policy?
- **TLS 1.3 suites:** understand they are not restricted by `ssl_ciphers` like TLS 1.2, and test negotiated suites?
- **Other algorithms:** do key-exchange groups, signature algorithms, and RSA/ECDSA certs intersect with clients?
- **Identity:** are SNI, hostname SANs, CA chain, cert validity, and private key accurate?
- **Virtual hosts:** reviewed default TLS server and `ssl_protocols` scope on shared listeners?
- **Upstream:** explicitly configured `proxy_ssl_protocols`, SNI, name verification, CA, and backend Host?
- **Other protocols:** tested HTTP/1.1, HTTP/2, gRPC, WebSocket, and CDN origin where used?
- **Additional security:** clear policies for HSTS, session tickets, resumption, 0-RTT, and mTLS?
- **Observability:** handshake error logs, negotiated `$ssl_protocol`/`$ssl_cipher`, and client failure metrics ready?
- **Rollout:** ran `nginx -t`/`nginx -T`, verified via `openssl s_client`/`curl`, and prepared canary/rollback?

## 19. Summary

1. **TLS 1.2 + TLS 1.3** is a sound starting policy for most modern websites/APIs; choose TLS 1.3-only only once all target clients are verified. Never re-enable TLS 1.0/1.1 as a default compatibility fix.
2. **`ssl_protocols` sets inbound TLS versions**; `ssl_ciphers` mainly governs TLS 1.2 and older. TLS 1.3 has separate ciphersuite controls in the TLS library.
3. **TLS 1.2 should favor ECDHE + AEAD** per policy, factoring in RSA/ECDSA certs and client traits; never equate `ECDHE-RSA` with static RSA key exchange.
4. **Protocol, cipher, supported groups, signatures, CA, and SNI must all align.** A generic handshake failure alone does not prove a cipher bug.
5. **Frontend HTTPS and upstream HTTPS are separate TLS hops.** Use `proxy_ssl_*` directives to govern outbound protocol, SNI, and certificate verification.
6. **Test against negotiated live results, not just config text.** `nginx -t` checks syntax; `openssl s_client`, `curl`, and logs show actual handshakes and impact.
7. **Manage compatibility like a product change.** Client inventories, test matrices, canaries, monitoring, and controlled rollbacks beat dumping legacy ciphers into one config string.

Selecting TLS versions and cipher suites balances **security, compatibility, and operability**. A sound policy states supported client groups, permitted algorithms, and how to prove behavior via live handshakes—applied consistently across Nginx, CDN, and backend TLS hops.

**Official references to cross-check against your running Nginx/OpenSSL version:**

- [Nginx HTTP SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [Nginx HTTP proxy SSL directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_protocols)
- [TLS 1.3 — RFC 8446](https://www.rfc-editor.org/rfc/rfc8446)
- [Deprecating TLS 1.0 and TLS 1.1 — RFC 8996](https://www.rfc-editor.org/rfc/rfc8996)
- [Recommendations for Secure Use of TLS and DTLS — RFC 9325](https://www.rfc-editor.org/rfc/rfc9325)
