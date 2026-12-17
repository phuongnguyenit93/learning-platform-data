# Two-Way TLS Authentication Between Client and Nginx

## 1. The Problem: HTTPS Authenticates the Server, So Who Authenticates the Client?

When a browser visits `https://api.example.test`, HTTPS normally lets **the client verify the server's identity** through Nginx's TLS certificate. However, the server does not automatically know which device, program, or partner is connecting: if an API relies solely on standard HTTPS, any client able to establish a connection can send requests and be handled by other application authentication mechanisms.

**Mutual TLS (mTLS)** adds the reverse direction: **Nginx also requests and verifies the client's certificate**. Within the same TLS handshake, both parties can prove possession of the private key matching a certificate accepted by the peer:

- The client verifies **Nginx's certificate** to be sure it is communicating with a trusted TLS server.
- Nginx requests a **client certificate** and verifies its chain, validity period, and configured validation policy.
- Only after the handshake succeeds does Nginx process HTTP requests over that TLS connection.
- If the application must distinguish read/write permissions, tenants, or devices, the system **still requires authorization** based on the issued and authorized identity.

```mermaid
flowchart LR
    C["Client / device / partner<br/>client.crt + client.key"]
    N["Nginx TLS endpoint<br/>server.crt + server.key<br/>trusts Client CA"]
    B["HTTP backend / application"]
    C -->|"HTTPS with mTLS<br/>two-way authentication"| N
    N -->|"HTTP or separate HTTPS<br/>verified identity"| B
```

This lesson belongs to the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, where learners practice configuring Nginx as a web server, reverse proxy, virtual host, `location`, `upstream`, load balancer, and TLS/HTTPS endpoint. Connections to caching, WebSocket, gRPC, rate limiting, logging, and diagnostics are addressed whenever they directly affect client authentication.

### Learning Outcomes

After this lesson, learners can:

1. Describe the roles of the **server certificate**, **client certificate**, two private keys, and trusted CAs.
2. Distinguish TLS server authentication and mTLS client authentication from HTTP-layer authentication and authorization.
3. Configure Nginx using `ssl_client_certificate`, `ssl_verify_client`, and `ssl_verify_depth`.
4. Understand `ssl_verify_client on`, `off`, `optional`, and `optional_no_ca`.
5. Pass **trustworthy verification results** to the backend without trusting self-asserted client headers.
6. Build a test CA, sign server/client certificates, and test with `openssl` and `curl`.
7. Diagnose missing certificates, untrusted CAs, broken chains, expired certs, mismatched SNI, and related TLS errors.
8. Design certificate issuance, revocation, rotation, and auditing processes suitable for production.

## 2. How Standard TLS and mTLS Differ

| Aspect | Standard HTTPS/TLS | HTTPS with mTLS |
| --- | --- | --- |
| Server (Nginx) presents a certificate | Yes | Yes |
| Client checks server certificate | Yes, unless verification is skipped | Yes |
| Nginx requests a client certificate | Not required | Yes |
| Nginx verifies client certificate chain | Not by default | Yes, when configured to require it |
| Client needs its own private key | Not needed for TLS client authentication | Yes |
| Automatically authorizes per API/tenant | No | **No** |
| Typical use cases | Public web, APIs with Bearer tokens/cookies | Internal APIs, B2B, service-to-service, managed devices |

mTLS is a **connection-level authentication** mechanism. For instance, a partner holding a valid client certificate proves possession of the key corresponding to a certificate accepted by the CA. That **does not yet prove** the partner is allowed to call `POST /payments/refund`, access another tenant's data, or bypass OAuth/business-scope controls.

**A certificate does not automatically equate to a human user:** a certificate bound to a host or workload may be shared across multiple processes. Access rights and audit accountability require mapping the certificate to a registered principal/identity, then checking permissions.

## 3. Two Authentication Directions and Two Trust Stores

Each side holds its own **certificate** and **trust source**:

```mermaid
flowchart TB
    subgraph Client["Client"]
       CK["client.key<br/>private key"]
       CC["client.crt<br/>client certificate"]
       ST["Server CA trust store"]
    end
    subgraph Nginx["Nginx"]
       SK["server.key<br/>private key"]
       SC["server-fullchain.pem<br/>server certificate + chain"]
       CT["Client CA trust store<br/>ssl_client_certificate"]
    end
    ST -.->|"verifies server.crt"| SC
    CT -.->|"verifies client.crt"| CC
```

**Direction A — Client authenticates Nginx:**

- Nginx presents its server certificate and appropriate certificate chain.
- The client builds a chain to a CA it trusts and verifies the hostname/SAN, validity period, signatures, and related policies.
- Nginx proves possession of the server private key during the handshake.

**Direction B — Nginx authenticates the client:**

- Nginx sends a client certificate request during the TLS handshake.
- The client selects an appropriate certificate and proves possession of that certificate's private key.
- Nginx verifies the client certificate, chain to a trusted CA, validity period, and constraints supported by the TLS library/policy.
- The result is exposed via `$ssl_client_verify` once the HTTP request is processed.

The CA issuing server certificates and the CA issuing client certificates **can be different**. In the lab, we use a single self-created CA for convenience, whereas in production **separating the server CA from the client CA** usually provides clearer trust governance.

**Never transmit private keys over the network.** Nginx needs the server private key; the client needs the client private key. Neither private key may be forwarded to backends, embedded in responses, or written to access logs.

## 4. At Which Step of a Request Does mTLS Happen?

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS endpoint
    participant B as HTTP backend
    C->>N: ClientHello (SNI, ALPN)
    N-->>C: Server certificate + CertificateRequest
    C->>C: Verify server hostname/CA
    C-->>N: Client certificate + proof of private key possession
    N->>N: Verify client CA chain, validity, policy
    alt Valid client cert
        C->>N: HTTP request over TLS
        N->>B: New upstream request
        B-->>N: HTTP response
        N-->>C: HTTP response over TLS
    else Missing or invalid
        N-->>C: TLS/HTTP rejection depending on stage and version
    end
```

The diagram **simplifies TLS 1.2/1.3**; exact message ordering and count vary by protocol/cipher. Key points to remember:

1. **SNI** helps select the server/certificate configuration during the handshake if sent by the client.
2. Nginx requests a client certificate according to `ssl_verify_client` configured on that TLS server.
3. When verification is mandatory (`on`), a client missing a cert or presenting an invalid cert cannot reach normal HTTP application handling.
4. Only after TLS is authenticated does Nginx decrypt the HTTP request and match a `location`.
5. You cannot expect Nginx to decide **only at that moment to ask for a certificate** simply because the client requests `/admin/`: the certificate request is prepared during the **TLS handshake, before the HTTP URI is known**.

Certificates **do not encrypt bulk application data with the server/client private keys**. TLS uses negotiated session keys. Certificates and private keys handle authentication, while AEAD/record-layer algorithms protect session traffic.

## 5. Three Groups of Certificates and Keys to Manage

| File / resource | Located where | Role |
| --- | --- | --- |
| `server-fullchain.pem` | Nginx | Nginx cert and intermediate chain sent to client |
| `server.key` | Nginx, restricted permissions | TLS server private key |
| `clients-ca.pem` | Nginx | Trusted CA certificates used to verify clients |
| `client.crt` | Client / device | CA-issued client identity certificate |
| `client.key` | Client / device, private access | Private key used by the client to prove ownership |
| Server CA trust store | Client | List of trusted CAs to verify Nginx |
| CRL/OCSP metadata (if used) | Per PKI infrastructure | Supports certificate revocation status |

A client holding a valid `clientAuth` cert against an Nginx server certificate with the wrong hostname still cannot establish a properly two-way verified connection; both directions must be verified independently.

**Client certificates typically carry Extended Key Usage `clientAuth`**, whereas server certificates carry `serverAuth`. Key usage, basic constraints, SAN, and other policies must fit the certificate type, TLS library, and CA rules.

### Certificate Chain

```text
Root CA (trust anchor)
    |
    +-- Intermediate Client CA
           |
           +-- Client certificate
```

The client may need to send intermediate certificates so Nginx can build a chain up to a trusted root. `ssl_verify_depth` limits the accepted chain depth: if set too small, a client with a PKI-valid chain will still be rejected by Nginx.

**Do not fix chain errors by trusting every CA.** Include only CAs genuinely authorized to issue client identities in Nginx's trust store. When rotating issuers or supporting multiple CAs, trust updates must be tightly controlled.

## 6. Minimal Nginx mTLS Configuration

Assumptions:

- The API serves hostname `mtls.example.test`.
- Nginx receives HTTPS on port 443.
- `server-fullchain.pem` holds a valid certificate for this hostname.
- `server.key` is the server's private key.
- `clients-ca.pem` contains the CAs authorized to issue client certificates.

```nginx
server {
    listen 443 ssl;
    server_name mtls.example.test;

    # Client -> Nginx direction: client checks server.
    ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    # Nginx -> client direction: Nginx checks client certificate.
    ssl_client_certificate /etc/nginx/pki/clients-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    ssl_protocols TLSv1.2 TLSv1.3;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
    }
}
```

**Reading the configuration by responsibility:**

- `listen 443 ssl` enables TLS on the HTTP listener.
- `ssl_certificate`/`ssl_certificate_key` are the **server certificate/key** so the client verifies Nginx.
- `ssl_client_certificate` is the **trusted client CA bundle**, **not** an individual user's leaf client certificate file.
- `ssl_verify_client on` requires the client to present a valid certificate in the TLS connection.
- `ssl_verify_depth 2` allows a chain depth appropriate to the example; pick a value matching the real CA tree rather than inflating it indefinitely just to silence errors.
- `proxy_pass http://...` connects to the backend over **unencrypted** HTTP. Client mTLS terminates at Nginx; the backend does not automatically participate in that mTLS session.

**Important regarding directive context:** `ssl_client_certificate`, `ssl_verify_client`, and `ssl_verify_depth` belong to `http`/`server` per module documentation; **do not use `ssl_verify_client on;` as a per-`location` directive**. This reflects that the client certificate is requested during the handshake rather than after the URI is parsed.

To enforce mTLS for an API group, prefer a **dedicated hostname/port** with an mTLS-enforcing `server`. If a single hostname must serve both public and private paths, review the `optional` option in section 9 combined with safe access controls.

## 7. How Do `ssl_client_certificate` and `ssl_trusted_certificate` Differ?

Both directives can point to files containing PEM CA certificates used by Nginx to verify certificates, yet they differ in how they **advertise the CA list to the client**.

| Directive | Used to verify client cert | Sends CA name list to help client pick a cert |
| --- | --- | --- |
| `ssl_client_certificate /path/client-ca.pem;` | Yes | **Yes** |
| `ssl_trusted_certificate /path/trust-bundle.pem;` | Yes | **Does not send that list** in the client certificate request |

Example:

```nginx
# Client CAs advertised in the client cert selection prompt.
ssl_client_certificate /etc/nginx/pki/clients-ca.pem;

# Additional trusted CAs without advertising their names.
ssl_trusted_certificate /etc/nginx/pki/extra-client-ca.pem;

ssl_verify_client on;
```

**Do not confuse `ssl_trusted_certificate` with the server certificate chain.** It does not create a server certificate and does not guarantee clients automatically know which certificate to select. A browser may display a different selection list when the server's CA name list is empty/different. Therefore, replacing `ssl_client_certificate` with `ssl_trusted_certificate` to "hide CAs" must be tested across client libraries, browsers, and issued identities.

Nor should **sending the list of CA names** be mistaken for exposing a CA private key: CA certificates are public data. What must be protected is the CA private key and issuance policy.

## 8. Modes of `ssl_verify_client`

The NGINX HTTP SSL module supports:

```nginx
ssl_verify_client off;
ssl_verify_client on;
ssl_verify_client optional;
ssl_verify_client optional_no_ca;
```

**Set only one effective value in the desired context.** The directive defaults to `off`.

| Value | What happens | When appropriate |
| --- | --- | --- |
| `off` | Does not request a client certificate for mTLS authentication | Public HTTPS or systems using other authentication |
| `on` | Requests a client certificate and verifies against CA/policy | B2B APIs, service-to-service, or mandatory mTLS endpoints |
| `optional` | Requests a certificate if the client has one, and **verifies it if provided** | A single server distinguishing clients with/without certs, paired with per-route authorization |
| `optional_no_ca` | Requests a certificate without **requiring a signature from a trusted CA** | Only when a verification system **external to Nginx** performs full validation |

### `optional` Does Not Mean "Bad Certs Still Get Through"

With `optional`, a client without a cert may proceed to the HTTP request and `$ssl_client_verify` becomes `NONE`. However, if a client **does send an invalid cert**, Nginx may still reject it during verification. Never treat `optional` as "all certificates are accepted".

### `optional_no_ca` Is a Special Case, Not Default Safe mTLS

`optional_no_ca` is documented by Nginx for cases where **another service outside Nginx verifies the client certificate**. That configuration is **not equivalent** to requiring a certificate issued by a trusted CA. Do not use it to "let self-signed certs pass" and treat the client as authenticated.

If it must be used, ensure a trusted component performs chain validation, issuer, expiry, revocation, and identity mapping before requests reach sensitive APIs. Never grant access merely because a client submitted an arbitrary PEM blob.

## 9. How to Protect Only `/private/` With mTLS?

The TLS handshake occurs **before Nginx knows the HTTP URI**, so the following configuration is **not a valid pattern**:

```nginx
# INVALID context: ssl_verify_client cannot be used inside location.
location /private/ {
    ssl_verify_client on;
}
```

**Preferred approach — separate hostnames:**

```nginx
server {
    listen 443 ssl;
    server_name public.example.test;

    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name private.example.test;

    ssl_certificate     /etc/nginx/tls/private.crt;
    ssl_certificate_key /etc/nginx/tls/private.key;
    ssl_client_certificate /etc/nginx/pki/clients-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://127.0.0.1:3100;
    }
}
```

Clients visiting `private.example.test` require a certificate; clients visiting the public hostname are not asked for mTLS. Both server certificates carry SANs matching their respective hostnames, and the two server blocks are selected accurately via SNI/client behavior.

**Alternative approach — `optional` at server level and check per route:**

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    ssl_client_certificate /etc/nginx/pki/clients-ca.pem;
    ssl_verify_client optional;

    location /public/ {
        proxy_pass http://127.0.0.1:3000;
    }

    location /private/ {
        # "if + return" is a safe, straightforward usage pattern.
        if ($ssl_client_verify != SUCCESS) {
            return 403;
        }

        proxy_pass http://127.0.0.1:3100;
    }
}
```

Notes:

1. Nginx still **requests a certificate during the TLS handshake for the entire hostname**, even if the client only intends to hit `/public/`; this can cause browsers to show an unwanted certificate selection dialog.
2. Clients without a cert can reach `/public/`, but cannot reach `/private/`.
3. Clients presenting an invalid cert **are not guaranteed access to `/public/`**, because `optional` still validates any cert sent.
4. Checking `$ssl_client_verify == SUCCESS` is only the first step: policy must still verify **which certificate is authorized to call a given endpoint**.
5. With HTTP/2 multiplexing requests on one TLS connection, you cannot newly prompt for mTLS on a single stream as though "visiting a new URL triggers a cert prompt".

For high-security systems, **separating hostnames or mTLS listeners** is usually cleaner than relying on multi-branch `optional` route checks.

## 10. `$ssl_client_verify` Values and Certificate Variables

Nginx exposes variables derived from the TLS connection:

| Variable | Meaning | Recommendation |
| --- | --- | --- |
| `$ssl_client_verify` | `SUCCESS`, `NONE`, or `FAILED:...` | Client certificate verification status |
| `$ssl_client_s_dn` | Client cert Subject Distinguished Name | Do not assume subject alone identifies a unique account |
| `$ssl_client_i_dn` | Client cert Issuer DN | Read together with serial/CA identity; issuer string alone is not an identity |
| `$ssl_client_serial` | Client cert serial number | Useful for cert identification, typically paired with issuer |
| `$ssl_client_fingerprint` | Built-in SHA-1 fingerprint | Useful for log correlation; do not treat as standalone anti-forgery proof |
| `$ssl_client_v_start` | Cert validity start time | Aids lifecycle checking |
| `$ssl_client_v_end` | Cert expiration time | Aids checking/monitoring |
| `$ssl_client_escaped_cert` | URL-encoded PEM certificate | Forward to an external verification service only when truly needed |
| `$ssl_protocol` | Negotiated TLS 1.2/1.3 | Independent of upstream HTTP version |
| `$ssl_server_name` | Client-supplied SNI | Not a verified client identity |

When `ssl_verify_client on` and the request proceeds normally, `$ssl_client_verify` is normally `SUCCESS`. With `optional` and no cert, the value is `NONE`. Failures may **not produce a standard access log entry** if the handshake/request terminates before entering the content handler.

**Do not use Subject CN as a unique identity without strict CA/enrollment controls.** One CA can issue two certs with the same CN; DNs can change, and serials are not globally unique without the issuer. In production, map certificates to a principal/tenant in an organizational registry with independent lifecycle, permissions, and revocation status.

## 11. Passing Verified Client Identity to the Backend

After mTLS, the backend receives **a new request from Nginx**, rather than participating directly in the external client's TLS handshake. If the backend needs identity, Nginx can forward **Nginx-generated metadata derived from the verified cert**.

```nginx
server {
    listen 443 ssl;
    server_name partner-api.example.test;

    ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;
    ssl_client_certificate /etc/nginx/pki/partners-ca.pem;
    ssl_verify_client on;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;

        # Overwrite same-named headers if supplied by the client.
        proxy_set_header X-MTLS-Verify $ssl_client_verify;
        proxy_set_header X-MTLS-Serial $ssl_client_serial;
        proxy_set_header X-MTLS-Issuer $ssl_client_i_dn;

        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The backend can map **issuer + serial** to a principal/tenant in a registry. Yet **`X-MTLS-Verify: SUCCESS` does not confer default authorization**: two different certificates signed by the same trusted CA may represent two partners with distinct permission sets.

Trust boundaries that must hold:

1. Nginx genuinely verifies certs with `ssl_verify_client on`.
2. Metadata from Nginx **overwrites self-asserted client headers**; never trust `X-MTLS-Verify` sent by a browser.
3. The backend **exposes no public port for direct requests** that could spoof headers; enforce firewall/network policy or proxy-to-proxy TLS.
4. The backend still enforces authorization, scopes, tenant checks, and active account status.
5. If traffic crosses another proxy, define clearly which proxy is allowed to set/modify identity headers.
6. Avoid forwarding the full certificate unless the backend truly needs it; PEMs can expose sensitive details and bloat headers.

Nginx's built-in `$ssl_client_fingerprint` is a **SHA-1 fingerprint** per module docs. It helps correlate logs in certain workflows, but should not be treated as a replacement authentication mechanism for TLS verification and a registry. If an organization uses fingerprints as certificate identifiers, establish clear hash strategy and lifecycle governance.

## 12. External mTLS vs. Nginx → Upstream mTLS

There can be **two independent mTLS sessions**:

```mermaid
flowchart LR
    C["Client A<br/>client-cert-A"]
    N["Nginx<br/>outer server-cert<br/>inner client-cert-B"]
    U["Upstream<br/>server-cert-B"]
    C -->|"mTLS A"| N
    N -->|"mTLS B"| U
```

- On the **outer hop**, Nginx acts as TLS server and verifies client A's certificate.
- On the **inner hop**, Nginx acts as TLS client and presents **Nginx's own distinct certificate** for the backend to verify.
- The two sessions have independent trust chains, private keys, TLS sessions, and renewal cycles.
- Client A's certificate is not automatically "passed through" the TLS connection between Nginx and the backend.

Example in a `location` on a server with outer mTLS enabled:

```nginx
location /api/ {
    proxy_pass https://backend.internal.example:8443;

    # Nginx verifies the backend's TLS server certificate.
    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/backend-ca.pem;

    # Backend verifies Nginx as its own TLS client.
    proxy_ssl_certificate     /etc/nginx/pki/nginx-client.crt;
    proxy_ssl_certificate_key /etc/nginx/pki/nginx-client.key;

    # External client identity, already verified by Nginx.
    proxy_set_header X-MTLS-Verify $ssl_client_verify;
    proxy_set_header X-MTLS-Serial $ssl_client_serial;
    proxy_set_header X-MTLS-Issuer $ssl_client_i_dn;
}
```

`proxy_ssl_verify on` makes **Nginx verify the backend**. It does not cause the backend to automatically demand a client certificate; the backend must configure its own TLS client authentication policy and trust the CA issuing Nginx's cert. Without inner TLS, Nginx → backend traffic is plaintext HTTP even when the outer hop uses mTLS.

**TLS passthrough is different again:** if Nginx `stream` simply forwards encrypted TLS records from client to backend, the TLS endpoint is the backend itself. Nginx cannot use the HTTP SSL module's client certificate verification variables on a session it does not terminate.

## 13. Issuance, Renewal, and Revocation: PKI Governance

mTLS is not just configuring `ssl_verify_client`; security depends directly on **client certificate issuance and lifecycle processes**.

```mermaid
flowchart LR
    P["Verify subject<br/>device / workload"]
    K["Generate key safely<br/>CSR"]
    I["CA signs clientAuth cert"]
    D["Install cert / register identity"]
    V["Nginx verifies<br/>backend authorizes"]
    R["Renew / revoke / rotate"]
    P --> K --> I --> D --> V --> R
```

Core principles:

- The CA signs a CSR only after verifying the eligible subject.
- Private keys should be generated and stored on the device / secret manager / HSM / TPM as appropriate; never commit them to Git, logs, or container images.
- Separate dev/staging/production CAs and consider intermediate CAs for partners or devices.
- Certificates should have lifetimes as short as your threat model allows and be **rotated before expiration**.
- Map each cert to a concrete identity/scope in a registry; never assume CN is a unique identifier.
- When a key is compromised or a device decommissioned, revoke the certificate and update access systems.
- Multiple Nginx instances must share a consistent trust/revocation policy.

### CRL

`ssl_crl` points to a PEM-formatted **Certificate Revocation List (CRL)** issued and signed by the corresponding CA:

```nginx
# Use only when the file is a valid CRL with an active update mechanism.
ssl_crl /etc/nginx/pki/client-revoked.crl;
```

You cannot create a CRL by listing serial numbers in a plain text file. If the chain has multiple issuers, corresponding CRLs must be handled. If a CRL is updated slowly or goes stale, a revoked certificate may continue to pass until updates are deployed everywhere; establish synchronization, expiry checks, and reload/refresh procedures matching your infrastructure.

### OCSP

Nginx versions supporting `ssl_ocsp` can verify client certificate status via the **Online Certificate Status Protocol** when `ssl_verify_client on` or `optional` is configured:

```nginx
# Illustrative concept; requires a valid PKI/OCSP responder.
ssl_verify_client on;
ssl_ocsp on;
resolver 10.0.0.53;
```

Correct operation also depends on OCSP responder replies, trust chain, DNS, timeouts, caching, and error-handling policy. Do not enable it merely because the directive exists: test failover and PKI reliability thoroughly. For **immediate** invalidation of an identity, combine with an account denylist/status check at the backend, since certificate revocation propagation and TLS session resumption introduce administrative delay.

## 14. mTLS Logging: Enough for Investigation Without Leaking Keys/Certificates

Nginx provides certificate verification variables for HTTP-level logging:

```nginx
# http context.
log_format mtls_audit
    '$remote_addr "$request" status=$status '
    'tls="$ssl_protocol" sni="$ssl_server_name" '
    'verified="$ssl_client_verify" '
    'issuer="$ssl_client_i_dn" serial="$ssl_client_serial" '
    'upstream="$upstream_addr" request_time=$request_time';
```

Inside `server`:

```nginx
access_log /var/log/nginx/mtls-access.log mtls_audit;
error_log  /var/log/nginx/mtls-error.log warn;
```

`$ssl_client_verify` records the client certificate verification outcome; `$ssl_client_serial` and `$ssl_client_i_dn` help trace the certificate source. `$ssl_server_name` is the **client-declared SNI**, not a verified identity. `$remote_addr` may be the LB unless Real IP is properly configured.

**Do not log `$ssl_client_raw_cert`, `$ssl_client_escaped_cert`, private keys, Bearer tokens, or session secrets** on every request. Even DN/serial may be considered sensitive in certain environments; enforce proper log permissions and retention, and prevent log injection from headers or user input.

### Special Error Codes 495/496

The NGINX HTTP SSL module supports **internal non-standard error codes**:

| Code | Meaning |
| --- | --- |
| `495` | Client certificate verification error occurred |
| `496` | Client did not present the required certificate |
| `497` | Plaintext HTTP sent to HTTPS port |

These codes can be paired with `error_page`, yet **clients will not always see 495/496 by default**: some failures terminate as a TLS alert, while others map to HTTP `400` or an error page configured by Nginx.

Illustrative customization inside a TLS `server`:

```nginx
error_page 495 496 =403 /mtls-failed;

location = /mtls-failed {
    internal;
    default_type text/plain;
    return 403 "Client certificate missing or invalid";
}
```

A client that does not trust the **server** certificate may abort the handshake before receiving any HTTP response; HTTP error mappings in Nginx cannot force such a client to display the explanatory page.

If the handshake never reaches an HTTP request, **the access log may contain no matching line at all**. Inspect the error log and TLS diagnostic tools rather than concluding Nginx was never contacted just because the access log is empty.

## 15. With a CDN/LB in Front: The TLS Termination Point Decides Who Verifies

```mermaid
flowchart LR
    C["Client certificate"]
    LB["CDN/LB<br/>TLS termination"]
    N["Nginx HTTP"]
    B["Backend"]
    C -->|"mTLS at LB"| LB
    LB -->|"New HTTP"| N
    N --> B
```

If an LB terminates TLS and verifies the client certificate, Nginx behind it **does not possess the client certificate from the original TLS session** over the LB → Nginx connection. Adding `ssl_verify_client on` to a listener receiving only HTTP from an LB will not "read back" the client certificate.

Three common architectures:

1. **Nginx directly as the mTLS endpoint**: client TLS reaches Nginx, and Nginx checks the client cert itself.
2. **LB/CDN as the mTLS endpoint**: the LB verifies the cert and forwards identity assertions to Nginx over a trusted, controlled channel.
3. **TLS passthrough through the LB**: Nginx remains the true TLS/mTLS termination endpoint.

**Never trust `X-Client-Cert: ...` or `X-MTLS-Verify: SUCCESS` from the Internet.** Clients can craft such HTTP headers themselves. When TLS terminates at the LB, enforce network ACLs, proxy-to-proxy mTLS, header stripping/overwriting at the LB, and block bypass paths. PROXY protocol can carry connection metadata in some setups, yet **does not mean Nginx verified the original client certificate**.

## 16. mTLS Does Not Replace Business Authentication and Protection

| Problem | Why mTLS alone is insufficient | Complementary measures |
| --- | --- | --- |
| API authorization | A valid cert does not specify permissions/tenant | Identity mapping, RBAC/ABAC, scopes |
| Duplicate transaction prevention | TLS does not stop a valid client from retrying requests | Idempotency keys, transaction validation |
| Rate limiting | A certified client can still generate heavy load | `limit_req`, `limit_conn`, quotas, WAF |
| Backend protection | Outer mTLS may terminate at Nginx | Upstream TLS/mTLS per threat model |
| Compromised key revocation | Unexpired cert does not mean still authorized | CRL/OCSP, denylist, rotation |
| Personalized API caching | Proxy could cache across users incorrectly | Cache key/bypass aligned with authorization |
| WebSocket | TLS handshake does not enable HTTP Upgrade | `Upgrade`/`Connection`, timeouts, and authz |
| gRPC | TLS client auth does not convert HTTP/1.1 to gRPC | `grpc_pass`, HTTP/2, metadata/permissions |
| Audit | Cert alone does not produce business audit trails | User/device registry and audit policy |

With `proxy_cache`, never treat the client **passing mTLS** as a signal to share cached responses across users. Responses carrying tokens, account details, or tenant data must obey private cache/no-store/bypass rules and properly scoped cache keys.

## 17. mTLS Lab: Environment Preparation and Test Topology

The lab uses Nginx, OpenSSL, and `curl` on Linux or a similar Unix-like environment. Practice only in an **authorized environment**; never deploy self-signed lab certificates to production APIs.

Design:

```text
Client curl
  ├─ trusts lab CA to verify Nginx cert
  ├─ client/client.crt + client/client.key
  │
  └── mTLS HTTPS (127.0.0.1:8443)
          |
          v
       Nginx
          ├─ server/server.crt + server/server.key
          ├─ trusts ca/ca.crt to verify client
          └─ /whoami: returns minimal metadata only
```

**Minimum requirements:**

- Nginx built with `ngx_http_ssl_module`.
- OpenSSL version supporting `-addext` and the commands below (for example OpenSSL 1.1.1+).
- `curl` supporting `--cacert`, `--cert`, `--key`, and `--resolve`.
- Permission to configure Nginx on the lab machine; HTTPS listener `127.0.0.1:8443` is unused.
- Understanding that server certificates and client certificates must carry appropriate key usages.

To avoid overwriting files outside the lab, create a **private directory under home**:

```bash
mkdir -p "$HOME/mtls-nginx-lab/ca" \
         "$HOME/mtls-nginx-lab/server" \
         "$HOME/mtls-nginx-lab/client"

cd "$HOME/mtls-nginx-lab"
umask 077
```

`umask 077` ensures newly created files start with private permissions. Commands in this lesson are **examples for the learner to run manually**, not operations executed against the data project.

## 18. Create the Lab CA: Trust Anchor for Test Certificates

Generate a root CA **for lab use only**:

```bash
openssl req -x509 -newkey rsa:3072 -nodes -sha256 \
  -days 30 \
  -keyout ca/ca.key \
  -out ca/ca.crt \
  -subj "/CN=mTLS-Lab-CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Outputs:

- `ca/ca.crt`: **public** CA certificate used as the trust anchor in the lab.
- `ca/ca.key`: **highly sensitive** CA private key; never ship to clients for authentication.
- `-days 30`: short-lived lab CA; not a recommendation for production CA lifetime.
- `-nodes`: unencrypted key without passphrase for lab convenience; **never apply to production CA keys** without alternative protection such as an HSM/secret manager.

Inspect CA details:

```bash
openssl x509 -in ca/ca.crt -noout \
  -subject -issuer -dates -text
```

Look for `Basic Constraints: CA:TRUE` and `Key Usage` allowing certificate signing. If a CA is compromised, any certificate under that CA can be forged; that is why the lab stays completely isolated from production trust.

**Model limitation:** production typically uses an offline Root CA, intermediate CAs, issuance policy, and auditing; the lab intentionally uses a single simple CA for reproducibility.

## 19. Create a Server Certificate With Matching Hostname and `serverAuth`

The client will call hostname `mtls.example.test`. The server certificate must include a **DNS SAN** for that hostname.

### Step 1 — Generate Private Key and CSR

```bash
openssl req -new -newkey rsa:3072 -nodes -sha256 \
  -keyout server/server.key \
  -out server/server.csr \
  -subj "/CN=mtls.example.test"
```

### Step 2 — Declare Extensions

Create `server/server.ext` inside the lab directory:

```bash
cat > server/server.ext <<'EOF'
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:mtls.example.test
EOF
```

### Step 3 — CA Signs the CSR

```bash
openssl x509 -req \
  -in server/server.csr \
  -CA ca/ca.crt \
  -CAkey ca/ca.key \
  -CAcreateserial \
  -out server/server.crt \
  -days 7 -sha256 \
  -extfile server/server.ext
```

OpenSSL creates a serial-state file for the CA, typically `ca/ca.srl`, so subsequent certificates do not reuse serial numbers. Production requires a **CA database** and strict serial/issuance controls instead of simple lab commands.

### Step 4 — Verify the Server Cert

```bash
openssl x509 -in server/server.crt -noout \
  -subject -issuer -dates -ext subjectAltName \
  -ext extendedKeyUsage

openssl verify -CAfile ca/ca.crt \
  -purpose sslserver server/server.crt
```

Successful verification normally prints `server/server.crt: OK`. If the certificate lacks `SAN: DNS:mtls.example.test`, modern clients may reject it for hostname mismatch even when `CN` looks right.

## 20. Create a Client Certificate With `clientAuth` Purpose

### Step 1 — Generate Client Key/CSR

```bash
openssl req -new -newkey rsa:3072 -nodes -sha256 \
  -keyout client/device-001.key \
  -out client/device-001.csr \
  -subj "/CN=lab-device-001"
```

Client certificates can represent devices, workloads, or users depending on CA policy. The lab uses CN `lab-device-001` for easy observation; production should not rely solely on CN to decide account identity.

### Step 2 — Declare Extensions

```bash
cat > client/client.ext <<'EOF'
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = clientAuth
EOF
```

### Step 3 — Sign the Client Certificate

```bash
openssl x509 -req \
  -in client/device-001.csr \
  -CA ca/ca.crt \
  -CAkey ca/ca.key \
  -CAserial ca/ca.srl \
  -out client/device-001.crt \
  -days 7 -sha256 \
  -extfile client/client.ext
```

### Step 4 — Verify Chain and Certificate Purpose

```bash
openssl x509 -in client/device-001.crt -noout \
  -subject -issuer -serial -dates \
  -ext extendedKeyUsage

openssl verify -CAfile ca/ca.crt \
  -purpose sslclient client/device-001.crt
```

Seeing `client/device-001.crt: OK` confirms OpenSSL can build and verify the chain and purpose under the active policy. However, **this does not prove Nginx already demands and verifies the cert when a client connects**; the next step tests against a live listener.

Keep `client/device-001.key` on the client side in real deployments. The lab shares one host for simplicity, yet you must never place client private keys onto production Nginx just because Nginx validates certs: **Nginx only needs to trust the client CA**.

## 21. Install Lab Certificates and Run Nginx Requiring mTLS

### Step 1 — Install Only the Files Nginx Needs

```bash
sudo install -d -m 700 /etc/nginx/mtls-lab

sudo install -m 644 ca/ca.crt \
  /etc/nginx/mtls-lab/client-ca.crt

sudo install -m 644 server/server.crt \
  /etc/nginx/mtls-lab/server.crt

sudo install -m 600 server/server.key \
  /etc/nginx/mtls-lab/server.key
```

**Do not install `ca/ca.key` or `client/device-001.key` into Nginx's config directory**: CA and client private keys are not needed for Nginx to verify inbound mTLS. The server key must be readable by the master process; in many setups master runs with elevated privileges to read keys on startup/reload.

### Step 2 — Configure Dedicated mTLS HTTPS on Loopback

Place the following `server` block in a site file **already included inside Nginx's `http` block** (do not nest another `http { ... }`):

```nginx
server {
    listen 127.0.0.1:8443 ssl;
    server_name mtls.example.test;

    ssl_certificate     /etc/nginx/mtls-lab/server.crt;
    ssl_certificate_key /etc/nginx/mtls-lab/server.key;

    ssl_client_certificate /etc/nginx/mtls-lab/client-ca.crt;
    ssl_verify_client on;
    ssl_verify_depth 2;

    ssl_protocols TLSv1.2 TLSv1.3;

    # Lab only: endpoint to observe TLS metadata.
    location = /whoami {
        default_type text/plain;
        return 200 "verify=$ssl_client_verify subject=$ssl_client_s_dn serial=$ssl_client_serial";
    }
}
```

**Note:** `127.0.0.1:8443` restricts the lab to the local host. Inside an isolated container, adjust listener/network settings carefully. If another config already listens on that port, Nginx reports a port conflict on start/reload. In production, an endpoint exposing subject/serial directly to clients is usually unnecessary; remove the debug endpoint after the exercise.

### Step 3 — Validate Before Reloading

```bash
sudo nginx -t
sudo nginx -T
```

Only when `nginx -t` passes:

```bash
sudo systemctl reload nginx
```

If the environment does not use systemd, reload via your service manager/container runtime. `nginx -T` may print sensitive configuration details, so never paste full output into public systems.

### Step 4 — Inspect the Certificate Actually Served by Nginx

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername mtls.example.test \
  -CAfile ca/ca.crt \
  -verify_hostname mtls.example.test \
  -verify_return_error
```

This command displays the server certificate chain and handshake. Because Nginx requires a client cert, the connection may be rejected after server checks if no client cert is supplied. **Failure due to a missing client cert does not by itself prove the server certificate is wrong**; distinguish server verification lines from client-related alerts.

## 22. Positive and Negative Testing With `curl`

From a terminal inside `$HOME/mtls-nginx-lab`, use `--resolve` to map the hostname to loopback. Crucially: call using the hostname matching the SAN—**do not call `https://127.0.0.1:8443` and skip hostname verification**.

### Case 1 — Valid Client Cert Provided

```bash
curl -v --noproxy '*' \
  --cacert ca/ca.crt \
  --cert client/device-001.crt \
  --key client/device-001.key \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

A successful HTTP result typically returns content like:

```text
verify=SUCCESS subject=CN=lab-device-001 serial=...
```

`serial` is the CA-assigned serial number, which varies across runs. `SUCCESS` means Nginx verified the client certificate per configuration; it does not prove the client holds every business permission.

### Case 2 — No Client Certificate Sent

```bash
curl -v --noproxy '*' \
  --cacert ca/ca.crt \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

With `ssl_verify_client on`, the request is not allowed into `/whoami` like a certified client. The failure may surface as a **TLS alert or an HTTP error response** depending on TLS version, TLS library, and Nginx handling; do not insist on seeing HTTP status `496` externally.

### Case 3 — Client Cert Not Signed by a Trusted CA

Create a separate test certificate not signed by the lab's `ca/ca.key`:

```bash
openssl req -x509 -newkey rsa:3072 -nodes -sha256 \
  -keyout client/untrusted.key \
  -out client/untrusted.crt \
  -days 2 \
  -subj "/CN=untrusted-lab-device" \
  -addext "extendedKeyUsage=clientAuth"
```

Try calling:

```bash
curl -v --noproxy '*' \
  --cacert ca/ca.crt \
  --cert client/untrusted.crt \
  --key client/untrusted.key \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

This certificate cannot chain to Nginx's trusted client CA; the request must be rejected under `ssl_verify_client on`. Exact messages depend on how OpenSSL reports chain/issuer errors.

### Case 4 — Client Does Not Trust Server Certificate

Omit `--cacert ca/ca.crt` and run in an environment where the lab CA is not installed:

```bash
curl -v --noproxy '*' \
  --cert client/device-001.crt \
  --key client/device-001.key \
  --resolve mtls.example.test:8443:127.0.0.1 \
  https://mtls.example.test:8443/whoami
```

The client fails because it cannot build a chain to a trusted **server** CA. Even with a valid client certificate, mTLS still fails when **the client-verifies-Nginx direction** fails. If the environment already trusts the lab CA globally, results will differ; inspect the actual trust store.

### Expectations and How to Interpret Results

| Case | Client checks server? | Nginx checks client? | Expectation |
| --- | --- | --- | --- |
| Valid client cert + right `--cacert` | Passes | Passes | HTTP response from `/whoami`, verify SUCCESS |
| No client cert | May pass | Fails (missing cert) | Blocked from endpoint |
| Client cert from another CA | May pass | Fails (untrusted chain) | Blocked from endpoint |
| Client does not trust server CA | Fails | Insufficient data to conclude | Client rejects server |
| Adding `--insecure`/`-k` | Skips server verification | May still check client | **Not a valid two-way mTLS security test** |

**Never use `curl -k` to "fix" an error.** If `-k` makes a test pass, that indicates you disabled a critical half of authentication rather than achieving a sound production setup.

## 23. Using `openssl s_client` and Logs to Isolate Faults

`curl` is great for HTTP-over-TLS tests; `openssl s_client` exposes lower-level handshake and chain details. A test with **both the right server CA and client certificate**:

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername mtls.example.test \
  -CAfile ca/ca.crt \
  -verify_hostname mtls.example.test \
  -verify_return_error \
  -cert client/device-001.crt \
  -key client/device-001.key \
  -state
```

Observe:

- Which server certificate is presented for the hostname? Does the SAN match?
- What is the server chain verification outcome (`Verify return code`)?
- Was the client cert selected and sent when requested by Nginx?
- Which TLS version/cipher suite was chosen, and any alerts if the handshake failed?
- After TLS succeeds, did Nginx receive a properly formatted HTTP request?

`s_client` waits for input after the handshake. To send a manual HTTP request once connected, enter:

```http
GET /whoami HTTP/1.1
Host: mtls.example.test
Connection: close

```

A trailing blank line is required to finish the HTTP request. For automated scripts, `curl` is easier to use.

### Common Error Patterns and Root Causes

| Symptom | Hypothesis | How to check |
| --- | --- | --- |
| `nginx -t`: cannot read `server.key` | Wrong path, permissions, or owner | Check `ssl_certificate_key`, filesystem permissions, service user |
| `curl` reports `certificate verify failed` before HTTP | Client does not trust server CA, wrong hostname, expired cert, or incomplete chain | `--cacert`, SAN, `openssl verify`, and expiry |
| Request without cert is rejected | `ssl_verify_client on` is working | Test with/without cert against same server trust |
| Valid cert signed by another CA is rejected | Client CA not trusted by Nginx | Inspect `ssl_client_certificate`/`ssl_trusted_certificate` and chain |
| `client certificate verify error` | Chain, depth, expiry, key purpose, revocation | Error log, `ssl_verify_depth`, `clientAuth`, CA/CRL |
| Browser shows no cert picker | CertificateRequest/CA names mismatch, cert not in OS/browser store | `ssl_client_certificate`, browser store, EKU, SNI |
| Adding `ssl_verify_client` inside `location` fails | Invalid directive context | Move to `http`/`server`; use separate host or optional policy |
| `$ssl_client_verify=NONE` on public route | `optional` and client sent no cert | May be intentional; private route must block explicitly |
| Backend receives `X-MTLS-Verify: SUCCESS` when called directly | Backend trusts spoofed client header | Block direct backend access, let only proxy set/overwrite identity |
| Backend returns `502` despite outer mTLS succeeding | Upstream error, network, inner TLS, or dead backend | `$upstream_addr`, proxy error log, `proxy_pass` |
| Browser HTTPS via CDN yet Nginx sees no client cert | TLS terminated at CDN/LB | Identify TLS termination point and trusted metadata path |
| Some certs rejected after CA upgrade | Incomplete intermediates, uneven trust rotation | Inspect all replicas, CA chain, verify depth |
| Revoked cert still gets in | Stale CRL/OCSP/registry or session reuse policy | Check revocation pipeline, cache, clock, and access log |
| `ssl_verify_client optional` yet invalid cert rejected | `optional` still **verifies any cert if sent** | Do not mistake optional for accept-all |
| `curl -k` succeeds | Skipped client verification of server | Fix CA/hostname, never accept `-k` as a solution |

**Recommended diagnostic order:** verify DNS/IP/port → SNI/server certificate/CA from client side → inspect client certificate/CA/chain/expiry at Nginx → confirm `$ssl_client_verify` → HTTP authorization → backend connection. This avoids tweaking timeouts or toggling features unrelated to the failing layer.

### Two Perspectives Never to Mix Up

- **`$ssl_client_verify`** is the result of Nginx checking the **inbound connection's client certificate**.
- **`proxy_ssl_verify`** configures Nginx to check the **upstream's server certificate** on internal HTTPS connections.

They belong to two separate verification boundaries. Setting `proxy_ssl_verify off` does not fix client mTLS; it only disables backend certificate verification and can introduce a MITM vulnerability on the internal hop.

## 24. Reasoning Exercises and Suggested Answers

**Exercise 1 — One-way TLS.** An API serves HTTPS with a valid server certificate without `ssl_verify_client`. Does the API have mTLS?

*Hint:* No. The client verifies the server, yet Nginx does not enforce client certificate verification.

**Exercise 2 — Two trust stores.** The client trusts the CA issuing the server certificate, while Nginx does not trust the CA issuing the client certificate. Can the handshake succeed fully?

*Hint:* Not when `ssl_verify_client on`. Both directions must pass; client trust store differs from Nginx's trust store.

**Exercise 3 — Valid cert vs. authorization.** A client holds a valid certificate and `$ssl_client_verify=SUCCESS`. May the client access every tenant?

*Hint:* No. Each cert must map to a principal/scope/tenant and the backend must still enforce authorization.

**Exercise 4 — Misusing `ssl_client_certificate`.** Should you point `ssl_client_certificate` to `client/device-001.crt` so Nginx validates clients?

*Hint:* Usually no. This directive expects trusted CA certificates to verify client chains, not an arbitrary list of leaf client certs.

**Exercise 5 — `on` vs. `optional`.** With `optional`, can a client without a cert reach a public route? What about a client sending an invalid cert?

*Hint:* Without a cert it can reach the public route; if a cert is presented it is still verified and can be rejected if invalid.

**Exercise 6 — `optional_no_ca`.** Does sending any self-signed cert prove Nginx certified the client as trusted?

*Hint:* No. This mode is for setups where an external component outside Nginx performs complete certificate verification.

**Exercise 7 — Location-based mTLS.** Can `ssl_verify_client on;` be placed inside `location /admin/` so browsers only prompt for a cert on `/admin/`?

*Hint:* No. The directive lives in `http`/`server`; the TLS handshake runs before Nginx sees the URI. Consider a separate hostname or `optional` with route checks.

**Exercise 8 — Backend identity.** A backend is publicly exposed and trusts `X-MTLS-Verify: SUCCESS`. Is there a risk?

*Hint:* Yes. Direct clients can spoof the header; lock down direct access to the backend, overwrite headers in Nginx, and let the backend trust only authenticated proxies.

**Exercise 9 — Inner and outer TLS.** Nginx sets `ssl_verify_client on` and then `proxy_pass http://backend;`. Is the backend hop encrypted?

*Hint:* No. Outer mTLS does not automatically encrypt the internal HTTP hop; add upstream HTTPS/mTLS if required by the threat model.

**Exercise 10 — Compromised CA key.** When the client CA private key leaks, does changing `ssl_verify_depth` stop forged certificates?

*Hint:* No. Immediately execute CA compromise response: replace trust, revoke/denylist, reissue certificates, and secure systems.

**Exercise 11 — Expiration.** A client certificate has expired while its backend account remains active. Should mTLS let it pass?

*Hint:* Not under standard certificate verification policy. Active account status does not substitute for a valid TLS cert; renew properly.

**Exercise 12 — LB termination.** A client uses mTLS to a load balancer; the LB terminates TLS and proxies HTTP to Nginx. Does `ssl_client_verify` on Nginx directly describe the original client?

*Hint:* No. Nginx was not in the original handshake; metadata must be verified by the LB and passed over a trusted channel.

**Exercise 13 — Codes 495/496.** When a client lacks a certificate and `curl` prints a TLS alert instead of HTTP 496, is the config definitely broken?

*Hint:* No. 495/496 are internal Nginx codes; external behavior depends on handshake phase and TLS/HTTP error mapping configuration.

**Exercise 14 — Cookies and certificates.** A user authenticates with a device certificate while the app also uses a session cookie. Should session/CSRF/authorization checks be removed?

*Hint:* No. mTLS protects transport and client identity; session, business logic, and abuse protections still require dedicated design.

**Exercise 15 — Two-way testing.** Does calling `curl --cert client.crt --key client.key -k` and getting HTTP 200 prove secure two-way mTLS?

*Hint:* No. `-k` skips server certificate verification. Use `--cacert`/a valid trust store and confirm Nginx actually verifies the client certificate.

## 25. Production Checklist and Conclusion

Verify before putting an mTLS endpoint into operation:

- [ ] Identify the **true TLS termination point**: Nginx or CDN/LB.
- [ ] Ensure the server certificate matches SAN/hostname, includes a complete chain, and protects its private key.
- [ ] Maintain a **trusted client CA** and issuance flow with appropriate EKU/key usage.
- [ ] Use `ssl_verify_client on` for mTLS-enforcing hostnames/ports; never place it wrongly inside `location`.
- [ ] With `optional`, enforce `$ssl_client_verify` on sensitive routes and accept the hostname-wide handshake impact.
- [ ] Avoid `optional_no_ca` unless a reliable independent certificate validator exists.
- [ ] Set `ssl_verify_depth` to match real chain depth and manage intermediate CAs properly.
- [ ] Protect CA private keys, client private keys, secrets, and paths readable by Nginx.
- [ ] Map issuer+serial or equivalent certificate identity to a registered principal/tenant.
- [ ] Enforce separate **authorization**; never grant access on `SUCCESS` alone.
- [ ] Block bypass paths to backends; Nginx overwrites all trusted identity headers per contract.
- [ ] If the internal hop requires protection, use upstream TLS/mTLS and verify the backend certificate.
- [ ] Maintain plans to rotate/renew certs before expiry, CRL/OCSP/denylists as needed, and key-compromise response runbooks.
- [ ] Ensure all Nginx replicas enforce identical trust/revocation policies.
- [ ] Test both directions with `curl`/`openssl`, never accepting `-k` for sign-off.
- [ ] Test at least: **valid cert**, **no cert**, **untrusted CA cert**, **client distrusting server**, and **expired/revoked cert**.
- [ ] Monitor expiry, handshake failures, authorization failures, latency, and connection counts; keep sensitive data out of logs.
- [ ] For gRPC/WebSocket, check protocol/upgrade handling and post-mTLS access policies explicitly.
- [ ] Run `nginx -t` before reloading; keep a rollback ready whenever CA/trust changes.

**Conclusion:** mTLS between client and Nginx is **two-way authentication at the TLS layer**. The client verifies Nginx's certificate; Nginx requests and verifies the client's certificate via CA trust and `ssl_verify_client` policy. Nginx can then pass verified TLS identity metadata to anchor backend authorization. Yet mTLS **does not automate authorization**, **does not encrypt the Nginx → backend hop by itself**, and **does not replace PKI governance**.

Always answer three questions when deploying: **who terminates TLS, who verifies whose certificate, and what privileges follow verification?** Keeping those three questions distinct makes configuring, testing, and diagnosing mTLS far clearer.

### Official References

- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_client_certificate`, `ssl_trusted_certificate`, `ssl_verify_client`, `ssl_verify_depth`, `ssl_crl`, `ssl_ocsp`, client certificate variables, and codes 495/496.
- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS endpoint, certificate/private key, SNI, and chain.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header`, HTTPS upstreams, and `proxy_ssl_verify`.
- [NGINX — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html): TLS verification in stream context for L4.
- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): inspecting TLS handshakes and certificates.
- [OpenSSL — verify manual](https://docs.openssl.org/master/man1/openssl-verify/): verifying certificate chains and purposes.
- [RFC 5280 — Internet X.509 Public Key Infrastructure](https://www.rfc-editor.org/rfc/rfc5280): certificates, certificate paths, and revocation.
