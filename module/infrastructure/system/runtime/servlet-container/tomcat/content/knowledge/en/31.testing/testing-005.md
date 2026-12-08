# Testing TLS, mTLS, and Behavior Behind a Reverse Proxy

A Java Servlet application running on **Apache Tomcat** rarely accepts direct Internet connections. In front of it may sit a CDN, API Gateway, ingress controller, Nginx, HAProxy, or load balancer. Users visit `https://app.example.test` while Tomcat serves internally over HTTP or HTTPS on a different port. When **mutual TLS (mTLS)** is required, one of the hops must also verify the **client's** certificate, not just the server's certificate.

This makes testing very different from asking "does `curl -k` return 200?" An HTTP 200 with TLS verification disabled **does not prove the connection is secure**, a valid certificate on the reverse proxy **does not prove the proxy-to-Tomcat hop is encrypted**, and `request.isSecure() == false` in Tomcat **does not necessarily mean the user connected over plain HTTP**. To diagnose issues accurately, you must know where TLS terminates, who authenticates whom, where forwarded headers are generated, whether direct access bypassing the proxy is blocked, and whether application features (redirects, cookies, login, WebSockets, HTTP/2, access logs) remain accurate across multiple hops.

This lesson focuses on building an **evidence-based testing strategy** for standalone Tomcat and embedded Tomcat in Spring Boot: verifying certificates, CA chains, hostname/SNI, TLS protocols, and ALPN; testing mTLS at the edge or between proxy and Tomcat; validating forwarding headers, `RemoteIpValve`, and cookie/redirect behavior; practicing with `curl`, `openssl s_client`, logs, and negative tests; and establishing staging, canary, rotation, and production incident workflows.

> Scope: `*.example.test` domains, internal IP addresses, and certificate filenames in this lesson are **illustrative**. Never embed real production certificates or private keys in documentation, and never run disruptive commands against production. Nginx, Tomcat Connector/`SSLHostConfig`, Spring Boot, and tool syntax vary by version; verify against the exact JDK, Tomcat, and ingress versions deployed. Tomcat 9 Servlets use `javax.servlet.*`; Tomcat 10.1/11 use `jakarta.servlet.*`.

## 1. Distinguishing TLS, HTTPS, mTLS, and Reverse Proxies

### 1.1. What Does TLS Authenticate?

In standard HTTPS, the **client** verifies the **server** by checking the certificate, trust path to a CA, DNS name in the Subject Alternative Name (SAN), validity period, and related verification policies. After the handshake, HTTP traffic is encrypted and integrity-protected **across that TLS hop**.

In **mTLS**, the server simultaneously requests and verifies a **client certificate** during the TLS handshake. Thus, mTLS provides mutual authentication **over the same TLS connection**:

- Client verifies the server certificate/identity.
- Server verifies the client certificate/identity against its trust anchors and policy.

**mTLS does not automatically provide authorization.** A client holding a certificate issued by a trusted CA is not automatically authorized to invoke payment APIs, read another tenant's data, or access admin endpoints. The application must still map certificate identity to a principal/role and enforce business authorization.

### 1.2. Reverse Proxies Split the Path into Separate Hops

~~~mermaid
flowchart LR
    C[Client / browser] -->|Hop 1: HTTPS / optional mTLS| E[CDN / Nginx / Ingress]
    E -->|Hop 2: HTTP or HTTPS / optional mTLS| T[Apache Tomcat]
    T --> S[Servlet / Spring Boot app]
    E --> L[(Edge access logs)]
    T --> A[(Tomcat access logs)]
~~~

**Hop 1 and Hop 2 are two distinct connections.** A proxy may decrypt HTTP at the edge and open a brand-new HTTP connection to the backend. In that setup:

- The browser sees HTTPS if Hop 1 uses valid TLS.
- `HttpServletRequest` in Tomcat may see scheme `http` unless trusted forwarding is configured.
- Tomcat does not receive the Hop 1 browser client certificate via the standard Servlet TLS API unless the edge/app explicitly propagates verified identity over a trusted channel.
- Tomcat's server certificate does not appear in the browser-to-proxy TLS handshake.
- If Hop 2 also uses TLS, Tomcat sees **the Hop 2 peer** as the proxy, not the browser.

Never test one hop and assume the remaining hops are secure.

### 1.3. Topology Matrix to Distinguish

| Model | Client → Edge | Edge → Tomcat | Who Verifies the Client Certificate? | What Must Be Tested |
|---|---|---|---|---|
| Basic TLS termination | HTTPS, server cert at edge | HTTP on trusted network | No mTLS | SAN/CA at edge; forwarded headers; backend isolation |
| TLS re-encryption | HTTPS | HTTPS | No mTLS | Both server certs, upstream hostname verification |
| mTLS at edge | mTLS | HTTP/HTTPS | Edge | Client CA truststore at edge; identity forwarding boundary |
| mTLS between edge and Tomcat | HTTPS | mTLS | Tomcat verifies **proxy** | Tomcat trusts proxy cert; proxy verifies backend cert |
| mTLS on both hops | mTLS | mTLS | Edge verifies client; Tomcat verifies proxy | Two trust boundaries, identity mapping, policies on both hops |
| TLS passthrough | TLS from client to Tomcat (proxy routes only TCP/SNI) | No TLS termination at L7 proxy | Tomcat if client cert required | SNI/routing, Tomcat `SSLHostConfig`, and direct TLS tests |

**mTLS at the edge and mTLS between edge and Tomcat protect different identities.** On the backend hop, Tomcat typically verifies **the proxy's certificate**, not the end user's certificate. If Tomcat must verify the end user's certificate directly, you must design TLS passthrough or an identity propagation mechanism with a clear trust/security model rather than merely enabling `certificateVerification="required"` on the backend.

## 2. TLS Properties to Understand Before Writing Tests

### 2.1. Certificate Chains and Trust Stores

Server certificates are commonly signed by an intermediate CA; clients must build a valid chain to a trust anchor in their CA store. If the server sends only the leaf certificate without the required intermediate, some clients may still succeed using cached intermediates while clean clients fail.

**Proper testing** must run on a clean client or controlled CA bundle rather than relying on a developer browser's cached intermediates. Furthermore:

- Certificates must be within validity dates (`notBefore`/`notAfter`).
- DNS names must appear in **SAN**, not just the legacy Common Name.
- Certificate chain and private key must match; never pair the wrong private key with a server cert.
- Root/intermediate CAs are trusted by policy; never drop an arbitrary CA into a truststore as a "quick fix."
- Certificate revocation/OCSP/CRL is a separate policy; never assume "TLS library checks chain = revocation is always checked in every environment."

### 2.2. Hostname Verification and SNI

**SNI (Server Name Indication)** lets the client indicate the target hostname during the TLS handshake so the server or TLS proxy can select the right certificate. **Hostname verification** is the client step checking that the returned certificate is valid for the intended hostname.

These two mechanisms are related but distinct:

- A TLS server may select the right certificate via SNI, yet that certificate may still not chain to a trusted CA.
- Connecting directly by IP may not send SNI matching a hostname connection.
- `curl --resolve` connects to a specified IP while **preserving the URL hostname** for SNI and certificate verification.
- When testing a backend behind a proxy, distinguish the HTTP `Host` header from TLS SNI: a proxy can send the right HTTP `Host` yet use the wrong SNI when dialing upstream.
- SNI-based routing does not authenticate server identity; clients must still verify SAN/CA.

### 2.3. TLS Versions, Cipher Suites, and ALPN

With properly configured modern JDK/Tomcat and policies, TLS 1.2 and TLS 1.3 are typically the versions to test. Actual support depends on the JDK provider, TLS implementation, Connector configuration, certificate algorithms, and client.

ALPN negotiates application protocols such as `h2` or `http/1.1` inside the TLS handshake. **HTTP/2 at the edge does not automatically mean Tomcat uses HTTP/2 on the backend hop.** Nginx can speak `h2` with browsers while proxying HTTP/1.1 to Tomcat. Test ALPN at the exact hop where HTTP/2 is required.

### 2.4. Valid TLS Does Not Mean Correct Operational Configuration

A TLS handshake can succeed while:

- Wrong HTTP `Host` or context path returns `404`.
- Redirects from Tomcat point to `http://`.
- Session cookies lack `Secure` or have wrong `Domain`/`Path`/`SameSite`.
- Nginx forwards spoofed client headers and Tomcat records wrong client IP/scheme.
- WebSocket Upgrade or SSE buffering breaks.
- mTLS verifies the certificate, yet authorization mapping is missing.
- Edge and Tomcat access logs cannot correlate by request ID.

Therefore, test suites must cover **connectivity/cryptography**, **HTTP semantics**, **security boundaries**, and **user workflows**.

## 3. Preparing a Test Plan and Evidence

Before testing, record a minimal environment table:

| Item | Illustrative Example | Why Needed |
|---|---|---|
| Public URL | `https://app.example.test/orders/healthz` | Verify SAN, Host, scheme, redirects, and path |
| Edge endpoint | Nginx ingress at `edge.example.test:443` | Identify Hop 1 and certificate owner |
| Tomcat endpoint | `tomcat-backend.internal.example:8080` or `:8443` | Identify Hop 2 HTTP vs. HTTPS |
| Client CA bundle | `./test-ca/public-root.pem` | Explicitly verify trust chain |
| Backend CA bundle | `./test-ca/internal-root.pem` | Verify proxy validates Tomcat |
| Client cert/key for mTLS | `./test-ca/client-valid.crt`, `client-valid.key` | Authorized test account, never production private keys |
| Tomcat version/JDK | Tomcat 10.1, JDK 17 (illustrative) | Know Connector, JSSE, Servlet namespace |
| Proxy version | Deployed Nginx version | Check directives, ALPN, HTTP/2 support |
| Correlation ID | ID generated and overwritten by edge | Link logs across two hops |
| Test identity/permissions | Allowed and disallowed test subjects | Separate authentication from authorization |

**Never paste private keys or secrets into tickets, chats, or logs.** Public certificates can be inspected, but private keys belong in secret stores or properly restricted test directories. For production mTLS validation, prefer an authorized test principal and staging CA chain rather than copying real user keystores.

### 3.1. Defining Positive and Negative Tests

**Positive:** Trusted CA, matching hostname, unexpired certificate, valid client certificate (if mTLS), valid endpoint and permissions → TLS succeeds, expected HTTP status/response returned.

**Negative:** Untrusted CA, wrong SAN, expired certificate, missing client cert, client cert signed by another CA, unauthorized role, spoofed forwarded headers → **blocked at the appropriate layer**. On mTLS handshake failure, **there may be no HTTP status code at all** because HTTP never starts; tests should assert TLS failure rather than forcing every case to return `401` or `403`.

### 3.2. Tests to Separate

1. Public HTTPS to edge.
2. Client certificate authentication at edge, if applicable.
3. Proxy HTTPS to Tomcat and backend cert verification, if applicable.
4. Proxy client certificate to Tomcat, if applicable.
5. Header forwarding/trusted peers and direct backend bypass checks.
6. Servlet/Tomcat observed request attributes, redirects, and cookies.
7. HTTP/2, WebSocket, SSE, load, and shutdown/reconnect when required.
8. Renewal, rollback, revocation policy, and observability.

A single HTTP 200 on the public URL **does not** replace these eight test categories.

## 4. Model A: TLS Terminated at Nginx, Tomcat Receives Internal HTTP

A minimal Nginx configuration to illustrate the trust boundary:

~~~nginx
# Illustrative only; certificates/keys must be mounted via managed secrets.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        # Edge overwrites headers; never pass client-supplied values verbatim.
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $remote_addr;
        proxy_set_header X-Request-ID      $request_id;
    }
}
~~~

This assumes Nginx and Tomcat share a host. If on different hosts or Pods, use managed upstream DNS/IPs, firewall/NetworkPolicy, and corresponding transport security. These directives are **not a complete production Nginx config**: add host allowlists, timeouts, body limits, access logging, upstream health checks, TLS/ciphers, rate limits, routing, and security headers per policy.

**Why `X-Forwarded-For $remote_addr`?** In this example with **one trusted edge directly in front of Tomcat**, we use the peer IP seen by Nginx and discard client-supplied values to illustrate sanitization. If Nginx sits behind another trusted LB/CDN, configure `real_ip` and trusted proxy chains properly to extract the real client IP from the trusted hop before forwarding. Never copy this snippet and assume it preserves real client IPs across multi-proxy chains.

### 4.1. Tomcat Backend Must Be Protected Against Bypass

If Tomcat HTTP `:8080` is publicly reachable, a malicious client can:

- Connect directly to the backend, bypassing Nginx TLS.
- Forge `X-Forwarded-Proto: https` or `X-Forwarded-For`.
- Bypass edge body limits, rate limits, or authentication.
- Reach endpoints not normally routed by the proxy.

**Use firewalls, bind interfaces, security groups, or NetworkPolicy** to ensure only authorized proxies can connect to Tomcat. If internal traffic also requires encryption, use HTTPS/mTLS on the backend hop rather than plain HTTP. Never rely on header trust in place of network isolation.

### 4.2. Spring Boot Forwarding Headers

With embedded Tomcat in the Spring Boot Servlet stack, forwarding can be configured via:

~~~properties
# Enable only after identifying trusted proxies explicitly.
server.forward-headers-strategy=native

# Example mounting the app under context /orders.
server.servlet.context-path=/orders
~~~

`native` lets the web server handle forwarded headers using its container mechanism (such as `RemoteIpValve` in Tomcat). Alternatively, `framework` handles them at the Spring layer. **Never enable two mechanisms processing the same headers simultaneously** without testing; double transformation can cause redirect loops and wrong client IPs.

### 4.3. Standalone Tomcat with `RemoteIpValve`

Tomcat provides `org.apache.catalina.valves.RemoteIpValve` to restore original client IP/scheme when requests arrive through a proxy. Illustrative snippet:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https"
           hostHeader="x-forwarded-host"
           portHeader="x-forwarded-port"
           internalProxies="127\.0\.0\.1|::1" />
    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="false" />
</Engine>
~~~

**Engine/Valve snippet only, not a full `server.xml`.** `internalProxies` is a Java regex matched against the visible proxy IP; in real topologies, trusted/internal peers must match exact subnets, IPv4/IPv6 addresses, hops, and security policy. Never set `.*` to trust any source. If Nginx runs with changing Pod IPs, use managed network/trust controls rather than opening trust to the Internet.

`RemoteIpValve` implements specific logic for trusted proxies and `X-Forwarded-For` lists, unlike naively calling `String.split(",")`. Track your Tomcat/Boot versions and how the proxy normalizes headers, and avoid duplicating Valves across standalone Tomcat and Spring Boot embedded contexts.

### 4.4. Do Not Confuse `scheme="https" secure="true"` with Real TLS

An internal Connector may be configured with `scheme="https" secure="true"` when Tomcat sits behind a TLS-terminating proxy. These two attributes only set Servlet-visible metadata; **they do not enable TLS encryption between proxy and Tomcat**.

Actual TLS on a Connector requires `SSLEnabled`, `SSLHostConfig`, certificate/key material, and TLS settings. Tests must distinguish **HTTP metadata** from **wire bytes**; `request.isSecure() == true` does not prove Hop 2 is encrypted.

## 5. Model B: HTTPS/mTLS Directly on Tomcat

When Tomcat acts as a TLS endpoint (either public on an appropriate network or backend receiving HTTPS from a proxy), the Connector requires `SSLHostConfig` and a certificate.

Illustrative example with the NIO HTTP Connector and a PKCS#12 keystore:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/backend-server.p12"
                     certificateKeystorePassword="REPLACE_FROM_SECRET"
                     certificateKeystoreType="PKCS12"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

**Never copy placeholder passwords into production.** Manage keystore/truststore passwords via runtime secret mechanisms with restricted file permissions and rotation. `type="RSA"` matches an RSA certificate in this example; for EC/ECDSA, adjust according to the key type and Tomcat TLS implementation. Exact syntax/attributes can differ between JSSE/OpenSSL implementations or Tomcat major versions; verify `SSLHostConfig` startup logs.

### 5.1. Enabling mTLS Client Certificate Verification on the Connector

When **Tomcat directly verifies peer TLS certificates**, `SSLHostConfig` configures client certificate verification and a truststore, for example:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3"
                   certificateVerification="required"
                   truststoreFile="conf/trusted-client-cas.p12"
                   truststorePassword="REPLACE_FROM_SECRET"
                   truststoreType="PKCS12">
        <Certificate certificateKeystoreFile="conf/backend-server.p12"
                     certificateKeystorePassword="REPLACE_FROM_SECRET"
                     certificateKeystoreType="PKCS12"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Meaning:

- Tomcat presents its server certificate so the TLS peer verifies Tomcat.
- `certificateVerification="required"` demands a client certificate and verifies it against the configured trust anchors and TLS policy.
- `truststoreFile` holds CAs trusted to verify **peer certificates**. The truststore is distinct from the server keystore.
- A client missing a certificate or presenting an untrusted chain typically fails during the TLS handshake; do not expect an HTTP `401` from the Servlet in all cases.
- On a proxy→Tomcat hop, **the proxy is the TLS client** and Tomcat verifies **the proxy's certificate**.

**Accepting a client certificate at the TLS layer does not grant application authorization.** To use Servlet `CLIENT-CERT` authentication, configure a container Realm, `login-config`, and identity mapping. If the application maps certificates itself, enforce a policy over principal, issuer/SAN, and authorization; never treat raw subject DN presence as admin access.

### 5.2. Does Tomcat Always Check Certificate Revocation?

No. Validating a certificate chain **does not mean every default deployment checks CRL or OCSP**. Revocation checking depends on the TLS provider, `SSLHostConfig` settings, trust policies, and reachable OCSP/CRL responders. If mTLS is security-critical, test plans must cover revoked certificates, CA rotation, and caching/retry behavior instead of assuming `certificateVerification="required"` enforces every identity rule.

### 5.3. Which Client Certificate Does the Servlet See?

When Tomcat directly terminates mTLS and requests a client certificate, Jakarta Servlet applications can inspect the standard request attribute, for example:

~~~java
var chain = (java.security.cert.X509Certificate[])
        request.getAttribute("jakarta.servlet.request.X509Certificate");
~~~

On Tomcat 9 / Javax Servlet, the attribute name is `javax.servlet.request.X509Certificate`. However:

- The attribute represents **the certificate of the TLS peer Tomcat directly verified**.
- If TLS terminates at Nginx and proxies HTTP to Tomcat, this attribute **does not automatically contain** the browser's certificate.
- If Nginx terminates client mTLS and opens a new mTLS connection to Tomcat, the certificate seen by Tomcat is **the proxy's certificate**, not the browser's certificate.
- Never trust a client-supplied header like `X-Client-Cert` as equivalent to a verified TLS peer certificate.
- Log only permitted metadata; never dump full certificates/keys or personal details into general access logs.

## 6. Model C: mTLS at the Reverse Proxy for User/Client Devices

When Nginx is the public TLS endpoint, it can require client certificates at the edge:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;

    # Trusted CA used to verify client certificates.
    ssl_client_certificate /etc/nginx/tls/trusted-client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $remote_addr;

        # Only the edge may generate these identity headers.
        proxy_set_header X-MTLS-Verified   $ssl_client_verify;
        proxy_set_header X-MTLS-Subject    $ssl_client_s_dn;
    }
}
~~~

This snippet is illustrative and requires network isolation and an identity policy. With `ssl_verify_client on`, Nginx demands a certificate during the TLS handshake. `$ssl_client_verify` records the proxy's verification outcome; if the proxy rejects the handshake or invalid client, the backend should never receive the request.

**Never upload client private keys to the server.** The client keeps its own private key; the proxy receives only the client certificate and cryptographic proof of key possession via the TLS handshake. `ssl_client_certificate` is the CA bundle verifying clients, not a client key.

### 6.1. Identity Forwarding Must Be an Explicit Security Contract

Headers such as `X-MTLS-Subject` or `X-MTLS-Verified` are safe only when:

1. The proxy **strips/overwrites** any copy sent by the client.
2. Tomcat accepts requests only from the trusted proxy via network isolation or authenticated backend mTLS.
3. The application accepts identity headers only via the authorized ingress path, never from direct connections.
4. Subject DN, serial, or SAN is canonicalized and mapped to an identity/role via an allowlist/policy.
5. Certificate validity and revocation policies are enforced at the TLS termination point.
6. CA/truststore versions, client identities, authorization decisions, and key rotations are audited.

**Never pick a generic Subject DN and treat every certificate with the same CN as equal.** CNs can collide, DN formatting varies, and encodings differ; map using controlled identifiers (such as SAN or an issuer/subject/serial registry) plus RBAC/ABAC. A subject header is an **assertion from the proxy** about verified TLS; it is not cryptographic proof inside Tomcat itself.

### 6.2. Testing Bypass via Direct Requests

A negative test in an **authorized test environment**:

~~~bash
# Test direct backend bypass only where permitted by network and ownership rules.
curl -i http://127.0.0.1:8080/secure-resource \
  -H 'X-MTLS-Verified: SUCCESS' \
  -H 'X-MTLS-Subject: CN=admin'
~~~

If the backend accepts these headers and grants admin access, the system has an **authentication bypass**. Correct behavior is that the backend **is unreachable directly** from untrusted clients, or the middleware rejects identity headers when the hop is unauthenticated; requests must be blocked at the network or auth layer.

Never run this test against third-party backends. In production, verify via network/security policy reviews and staging simulations rather than opening backend ports publicly.

## 7. Model D: Proxy→Tomcat HTTPS and Backend mTLS

When policy requires encrypting and authenticating the backend hop, Nginx can establish HTTPS to Tomcat and verify the backend certificate. If backend mTLS is enabled, Nginx also presents a **proxy** client certificate to Tomcat.

Example Nginx upstream (one proxy, one backend):

~~~nginx
upstream tomcat_backend {
    server 10.10.0.20:8443;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;

    location / {
        proxy_pass https://tomcat_backend;
        proxy_http_version 1.1;

        # Verify Tomcat's server certificate.
        proxy_ssl_server_name on;
        proxy_ssl_name tomcat-backend.internal.example;
        proxy_ssl_trusted_certificate /etc/nginx/tls/internal-server-ca.pem;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 2;

        # Certificate presented by Nginx to authenticate with Tomcat (Hop 2 mTLS).
        proxy_ssl_certificate /etc/nginx/tls/proxy-client.crt;
        proxy_ssl_certificate_key /etc/nginx/tls/proxy-client.key;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
~~~

Corresponding requirements:

- Tomcat `:8443` serves a server certificate whose SAN includes `tomcat-backend.internal.example`, signed by a CA in `internal-server-ca.pem`.
- If Tomcat mTLS uses `certificateVerification="required"`, Tomcat's truststore must trust the CA that issued **`proxy-client.crt`**, not arbitrary Internet client certs.
- `proxy-client.key` must be protected as a secret, mounted only into the proxy with least privilege.
- Nginx `proxy_ssl_verify on` is essential: if disabled, Hop 2 is encrypted yet the proxy fails to verify the backend server's identity.
- `proxy_ssl_name` specifies the TLS hostname for verification/SNI; do not confuse the public HTTP `Host` header with Tomcat's server certificate name.
- When backend IPs or DNS change, certificate SANs and DNS/service routing must remain aligned under change control.

**Never set `proxy_ssl_verify off` as a production fix for SAN/CA errors.** That disables backend identity verification and increases man-in-the-middle risk. Fix the chain, SAN, SNI, truststore, or clock/renewal instead of disabling verification.

### 7.1. Two Certificate Sets on Two Hops Serve Different Roles

~~~mermaid
flowchart TD
    B[Browser/Client] -->|Verify edge server cert| E[Nginx edge]
    E -->|Present proxy-client cert| T[Tomcat TLS Connector]
    E -->|Verify Tomcat backend server cert| T
    C1[(Public/server CA trust)] -.-> B
    C2[(Internal backend CA)] -.-> E
    C3[(Trusted proxy-client CA)] -.-> T
~~~

If mTLS also runs on Hop 1, Nginx needs a **separate client-CA truststore** to verify browsers/devices. Do not assume one CA serves browser clients, reverse proxy clients, and backend servers alike. Separating trust roots limits blast radius if a CA or private key is compromised.

### 7.2. TLS Passthrough Differs from TLS Termination

If a network proxy operates at the TCP layer and forwards TLS straight to Tomcat without decrypting, Tomcat can receive the browser's real client certificate. However, a TCP passthrough proxy cannot apply L7 HTTP operations like an Nginx `http { location ... }` block: path routing, injecting `X-Forwarded-*` HTTP headers, or inspecting HTTP bodies are impossible without decryption.

A TLS passthrough design requires testing SNI routing, L4 load balancing, certificate SANs, and direct Tomcat mTLS. Never copy an HTTP proxy config directly into a TCP passthrough topology.

## 8. Testing Toolkit: Use Each Tool for Its Purpose

Four evidence sources complement each other:

| Tool | Verification Scope | Do Not Conclude |
|---|---|---|
| `curl` | Default TLS verification, HTTP status, headers, redirects, client cert, timing | HTTP 200 proves mTLS/authorization across all hops |
| `openssl s_client` | TLS handshake, peer cert chain, SAN/hostname when verify flags used, SNI, ALPN, protocols | Successful handshake means the business endpoint works |
| Tomcat/Nginx logs | Certificate/handshake errors, upstream failures, HTTP status, request IDs | One edge log line observes the entire backend |
| App diagnostics/metrics | `isSecure()`, scheme/port/remote IP, cookies, authorization, latencies | App metadata proves TLS encryption on every hop |
| Network policy/connectivity | Whether clients can bypass the edge | Blocking backend ports automatically proves CA/identity correctness |

Before running tests, check system clocks across client/proxy/backend, DNS, certificate files, and trust bundles. Clock skew or a proxy using an unexpected hostname can look like an application bug if you only check HTTP status codes.

### 8.1. Testing Public HTTPS with `curl`

Assuming the public endpoint uses a test CA:

~~~bash
# Keep normal CA and hostname verification enabled; never use -k.
curl --fail-with-body --show-error -i \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/healthz
~~~

Expectations:

- TLS handshake succeeds against the trusted chain and SAN matches `app.example.test`.
- HTTP status matches the contract (e.g., `200` for an existing health endpoint).
- Response leaks no stack traces or secrets.
- Any `Location` and `Set-Cookie` values reflect the expected HTTPS scheme, host, and path.
- Request ID can be found across edge and Tomcat logs per system design.

**Note on `--fail-with-body`:** Older `curl` versions may not support it; use `-i`/`--write-out '%{http_code}'` and check status compatibly. Never rely solely on `curl`'s exit code: a server can return HTTP `404` after valid TLS, or return HTTP `200` while lacking proper authorization.

### 8.2. Testing SNI/Hostname While Pinning an IP Address

While testing DNS or LB routing, use:

~~~bash
# 203.0.113.10 is a documentation example IP, not a real server.
curl -v --cacert ./test-ca/public-root.pem \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/orders/healthz
~~~

`--resolve` binds the target IP for that hostname/port while keeping the URL `https://app.example.test`, so SNI and hostname verification use the real hostname. This differs from calling `https://203.0.113.10` with a `Host: app.example.test` header: HTTP `Host` does not override the TLS verification hostname.

Never mistake example commands for permission to scan third-party IPs. Use only IPs provided by your operations team within authorized scope.

### 8.3. Using OpenSSL to Inspect Handshakes and Certificates

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./test-ca/public-root.pem \
  -showcerts \
  -alpn h2,http/1.1 \
  </dev/null
~~~

Inspect fields:

- Certificate subject/issuer, chain sent by peer, and verification trace.
- `Verify return code: 0 (ok)` when validation passes for that case.
- Negotiated TLS version, cipher suite, and ALPN protocol.
- Hostname, CA, or expiration failures reported during handshake/verification.
- SNI `-servername`, which selects the edge certificate across virtual hosts.

OpenSSL versions vary in output and flags; use `-verify_hostname` and `-verify_return_error` where supported. Never just grep for `CONNECTED` and declare security verified: TCP can connect while certificate verification fails, or the tool may proceed if fail-on-verify-error is omitted.

### 8.4. Inspecting Certificate Expiration and SANs

~~~bash
# Inspect only public test-environment certificates.
openssl x509 -in ./test-ca/edge-fullchain-leaf.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Verify that the SAN contains the required hostnames and `notAfter` has not expired. A fullchain file contains leaf + intermediates; a single `openssl x509` command inspects only the first certificate, so verify the **entire chain** with appropriate tooling rather than assuming all intermediates are valid. Rotation plans must cover certificates on **both hops** as well as mTLS client certificates.

### 8.5. Testing TLS 1.2 and TLS 1.3 Separately

Where policy allows TLS 1.2/1.3 and the client supports them:

~~~bash
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./test-ca/public-root.pem </dev/null

openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./test-ca/public-root.pem </dev/null
~~~

Allowed TLS versions must succeed, while prohibited protocol versions **must not negotiate**. Do not require TLS 1.3 exclusively if clients still require TLS 1.2 under policy. A single handshake failure may stem from client OpenSSL/JDK limitations or cipher/cert constraints rather than proving the server properly blocks weak protocols globally.

### 8.6. Checking HTTP/2 Negotiation at the Edge

~~~bash
curl --http2 -v \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/healthz
~~~

Confirm your `curl`/libcurl build supports HTTP/2 and verify the actual negotiated protocol in output. `--http2` behaves differently if `curl` was compiled without HTTP/2 support. You can also test ALPN with OpenSSL `-alpn h2,http/1.1` as in Section 8.3.

**HTTP/2 at the browser/edge does not require HTTP/2 on the Tomcat backend** when the proxy terminates L7 and opens new HTTP/1.1 connections. Do not alter Tomcat Connectors for an edge HTTP/2 issue without checking ingress config first.

## 9. Testing mTLS: Valid Certificates and Rejection Cases

### 9.1. Positive: Valid Client Certificate at the Edge

With Nginx requiring `client→proxy` mTLS:

~~~bash
curl -v --fail-with-body \
  --cacert ./test-ca/public-root.pem \
  --cert ./test-ca/client-valid.crt \
  --key ./test-ca/client-valid.key \
  https://api.example.test/orders/secure-resource
~~~

This test verifies two layers:

1. **TLS:** Edge verifies the client certificate against the right CA, and the client verifies the server certificate.
2. **HTTP/application:** This principal/test identity is authorized for `/orders/secure-resource` and gets the expected response.

`--cert`/`--key` supplies the client certificate/private key for the TLS handshake (here, `curl`/browser). Do not confuse `--cacert` with `--cert`: `--cacert` is the CA **the client trusts to verify the server**, while `--cert` is the certificate **the client presents to the server**.

### 9.2. Negative: Missing Client Certificate

~~~bash
curl -v --cacert ./test-ca/public-root.pem \
  https://api.example.test/orders/secure-resource
~~~

With `ssl_verify_client on` in Nginx, the request must be blocked at the edge. Depending on TLS version, client, Nginx, and error page settings, the result may be a **TLS alert/handshake failure** or an edge HTTP error response. Do not hardcode assertions that missing certs always return HTTP `401`—sometimes HTTP never begins.

### 9.3. Negative: Certificate Signed by an Untrusted CA

~~~bash
curl -v --cacert ./test-ca/public-root.pem \
  --cert ./test-ca/client-untrusted.crt \
  --key ./test-ca/client-untrusted.key \
  https://api.example.test/orders/secure-resource
~~~

Expect the proxy/Tomcat to reject this client identity unless that CA is **intentionally** in the trust bundle. Use deliberately constructed test CA fixtures, never random unauthorized production certificates.

### 9.4. Negative: Valid CA, Insufficient Business Authorization

Having a valid certificate does not imply authorization:

~~~bash
curl -i --cacert ./test-ca/public-root.pem \
  --cert ./test-ca/client-low-privilege.crt \
  --key ./test-ca/client-low-privilege.key \
  https://api.example.test/orders/admin
~~~

Expect the mTLS handshake to succeed while **authorization** denies access appropriately (typically HTTP `403` when authenticated but lacking permission). If a valid cert is not mapped to any principal, the framework may return another authentication error. Separate **TLS identity** tests from **RBAC/ABAC policy** tests.

### 9.5. Negative: Expired, Not-Yet-Valid, Revoked, and Wrong Key Usage

A security test suite may use staging certificates with:

- Past `notAfter` or future `notBefore`.
- Chain signed by an untrusted CA.
- `KeyUsage`/`ExtendedKeyUsage` lacking `clientAuth` when required.
- Revoked certificates where CRL/OCSP checking is enabled.
- Certificates belonging to a deactivated identity even if unexpired.

Know **which layer enforces each policy**. Do not assume a revoked cert automatically fails if revocation checking is not configured; that may be a policy gap to fix. Define expected revocation outcomes per implementation and organizational policy.

### 9.6. Positive/Negative mTLS on the Proxy→Tomcat Hop

This is a **separate test suite**, not replaced by calling the public URL with `curl`.

From an internal network vantage point authorized to reach the Tomcat test endpoint directly:

~~~bash
# Verify Tomcat's server cert and present a proxy-like test client cert.
curl -v --fail-with-body \
  --cacert ./test-ca/internal-server-ca.pem \
  --resolve tomcat-backend.internal.example:8443:10.10.0.20 \
  --cert ./test-ca/proxy-client-valid.crt \
  --key ./test-ca/proxy-client-valid.key \
  https://tomcat-backend.internal.example:8443/healthz
~~~

Expect Tomcat's certificate to pass client SAN/CA verification and Tomcat to accept the authorized client cert. Then retry **without `--cert`** and with `proxy-client-untrusted.crt` to verify Tomcat rejects them per TLS policy.

To verify the **end-to-end proxy setup**, also test through Nginx and confirm Nginx actually enables `proxy_ssl_verify on`, uses the right CA bundle, presents the right client cert, and never falls back to unprotected HTTP. Direct `curl` to the backend alone does not prove Nginx is configured properly.

## 10. Testing Wrong Hostname, CA, SNI, and Security Boundaries

### 10.1. Wrong Hostname: Never Use `--insecure` to Pass

If a certificate is issued for `app.example.test`, a client requesting `https://other.example.test` must fail hostname verification unless the cert SAN includes that name too.

A realistic test routes to the same edge IP using a **different URL hostname** (authorized in staging). Verify hostname verification fails on mismatch. Errors like `SSL: no alternative certificate subject name matches target host name` in `curl` point to SAN/hostname issues, not Controller bugs.

Never fix this by:
- Enabling `curl -k` in applications.
- Disabling hostname verification in Java HTTP clients.
- Setting `proxy_ssl_verify off` in Nginx.
- Issuing overly broad wildcard certificates without reviewing key exposure.

Fix certificate SANs/hostnames, SNI, DNS/routing, or trust bundles instead.

### 10.2. Wrong CA: Testing Fail-Closed Behavior

Use a CA bundle deliberately **missing the required CA**:

~~~bash
curl -v --cacert ./test-ca/unrelated-root.pem \
  https://app.example.test/orders/healthz
~~~

Expect the client to reject the server certificate. Error text may be `unable to get local issuer certificate`, `self-signed certificate in certificate chain`, or similar depending on implementation. Do not couple tests to exact OpenSSL/curl error wording; assert **verification failure** and confirm no business HTTP request succeeded.

### 10.3. Wrong SNI: Isolating Certificate Selection Errors

With multiple virtual hosts on one IP, compare:

~~~bash
# Matching SNI:
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts </dev/null

# Different SNI: run only against authorized staging endpoints.
openssl s_client -connect app.example.test:443 \
  -servername other.example.test \
  -showcerts </dev/null
~~~

If the server selects a different certificate by SNI, that may be expected behavior. When Nginx connects upstream by IP while Tomcat's cert SAN uses a hostname, configure `proxy_ssl_name`/SNI properly; do not confuse the HTTP `Host` header with SNI. For real verification tests, add `-verify_hostname`, `-CAfile`, and `-verify_return_error` as shown earlier.

### 10.4. Client Spoofing Forwarding Headers

Test through the public edge in an authorized environment:

~~~bash
curl -i --cacert ./test-ca/public-root.pem \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-For: 192.0.2.123' \
  -H 'X-MTLS-Verified: SUCCESS' \
  -H 'X-MTLS-Subject: CN=admin' \
  https://app.example.test/orders/_diag/request
~~~

First requirement: `/_diag/request` must **exist only in restricted staging**, never exposing request metadata/identity publicly. Expected outcome: the edge must **overwrite or strip forged values**, and the app trusts only verified chain assertions. Even though the client sent `X-Forwarded-Proto: http`, the server must observe `https` (since the edge received HTTPS) and must not grant privileges from forged mTLS headers.

Across multi-hop proxy chains, `X-Forwarded-For` may contain a list of real proxies; tests must verify the trusted-hop algorithm rather than demanding a single IP. **Never read raw header values instead of `getRemoteAddr()` behind a trusted `RemoteIpValve` and claim it is secure.**

### 10.5. Backend Bypass Test

Test from an authorized network vantage point outside the trusted proxy subnet. Expect network policy or backend mTLS to reject direct connections; never allow bypass merely because an internal IP is known.

If policy permits a special operational bypass path, enforce separate authentication/mTLS and auditing—never let the public backend authorize solely via proxy-generated headers.

## 11. Observing What Information Tomcat/Servlets Actually Receive

Once Nginx terminates TLS, `HttpServletRequest` sees an internal HTTP connection; Servlet methods behind `RemoteIpValve` or framework forwarding can be adjusted to reflect the public request.

For diagnostics, you can build an endpoint **used only in staging, gated by a test profile and network/auth restrictions**:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/_diag/request")
public final class RequestMetadataServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        response.setContentType("text/plain;charset=UTF-8");

        // Log/emit this metadata only inside controlled staging.
        var writer = response.getWriter();
        writer.println("scheme=" + request.getScheme());
        writer.println("secure=" + request.isSecure());
        writer.println("serverName=" + request.getServerName());
        writer.println("serverPort=" + request.getServerPort());
        writer.println("remoteAddr=" + request.getRemoteAddr());
        writer.println("contextPath=" + request.getContextPath());
    }
}
~~~

This sample targets **Tomcat 10+**; for Tomcat 9, switch imports to `javax.servlet.*`. If security policy prohibits diagnostic endpoints, use a test Filter or application instrumentation writing controlled metadata to staging logs. Never expose such an endpoint to the public Internet because metadata can leak infrastructure topology.

### 11.1. Expected Output Table Behind a Proxy

Assuming a client calls `https://app.example.test/orders/_diag/request` and Nginx terminates TLS then proxies HTTP to Tomcat:

| Servlet Metadata | Without Forwarding Handling | With Trusted Forwarding Properly Configured |
|---|---|---|
| `getScheme()` | Typically `http` | `https` |
| `isSecure()` | Typically `false` | `true` |
| `getServerName()` | May receive proxy Host or backend hostname | Controlled public host |
| `getServerPort()` | Typically backend port | Public port `443` when configured |
| `getRemoteAddr()` | Reverse proxy IP | Client IP per **trusted proxy chain**, if present |
| `getContextPath()` | Actual Tomcat context | Actual context; proxy rewrites must align |
| `jakarta.servlet.request.X509Certificate` | No browser cert if Hop 2 is HTTP | Does not appear automatically from forwarded headers |

Words like "typically" reflect common behavior, not guarantees for every proxy/Valve setup. Record actual settings and observed test values in your environment. Notably, `getServerName()` can still be influenced by client-controlled `Host` headers if the proxy lacks a host allowlist; never use it to build sensitive redirects without validation.

### 11.2. Checks for Spring Boot

With Spring Boot embedded Tomcat, `server.forward-headers-strategy=native` or `framework` affects Servlet methods and URL generation. In Spring MVC, also test:

- `HttpServletRequest.isSecure()` and scheme.
- `ServletUriComponentsBuilder` and redirect URLs if used.
- Security filter chain recognizing the secure channel properly.
- `Secure`, `HttpOnly`, and `SameSite` cookie flags in browser context.
- Exact OAuth/OIDC `redirect_uri` or SAML ACS URL matching public scheme/host/path.
- Actuator/management endpoints not unintentionally exposed when ports/proxies change.

Never disable security HTTPS redirects to mask broken forwarded headers; fix the trust boundary and request metadata source.

## 12. Testing Redirects, Session Cookies, and OAuth Callbacks

Even with valid TLS, an application generating wrong URLs can break login or downgrade to HTTP.

### 12.1. Redirect `Location`

For a login/redirecting route:

~~~bash
curl -sS -D - -o /dev/null \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/login
~~~

Inspect `Location`:

- Uses `https://` if it is an absolute URL to the public service.
- Hostname matches allowlist; never leaks `tomcat-01.internal.example` or port `8080`.
- Context path `/orders` and proxy prefix match.
- Produces no HTTP↔HTTPS redirect loops.
- Prevents open redirects via forged `Host` or `X-Forwarded-Host`.

For multi-redirect flows, cap redirect count and **never send credentials automatically to arbitrary hosts**. With `curl -L`, constrain target domains, cookies, and test accounts. A single 302 from login does not prove an OAuth/OIDC callback chain completes cleanly.

### 12.2. Cookie Flags

Expected HTTP response header in an application using HTTPS and browser sessions:

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/orders; Secure; HttpOnly; SameSite=Lax
~~~

Meaning:

- `Secure`: Cookie is sent only over secure contexts per browser rules.
- `HttpOnly`: Prevents browser JavaScript from reading the cookie.
- `SameSite`: Controls cross-site cookie sending; choose `Lax`/`Strict`/`None` per login/CSRF flow.
- `SameSite=None` in modern browsers typically requires `Secure`.
- `Path`/`Domain`: Must match the public host/Context, not an internal backend domain.

**No single `SameSite` value fits every application.** OAuth/OIDC, SAML, iframes, and cross-site POST logins have distinct requirements; test in real browsers alongside CSRF/security framework policies. Never log real `JSESSIONID` values or share authenticated cookies in test reports.

### 12.3. Retest After Changing Proxy or Certificate Configuration

Re-verify:

1. Login/logout, cookie rotation, and session fixation protection.
2. OAuth/OIDC/SAML callbacks with public scheme/host/path.
3. CSRF protection after changing `SameSite`/`Secure` flags.
4. Absolute URLs in emails, webhooks, and redirects.
5. Cookies across multiple subdomains and proxy layers.
6. Expired session / re-auth flows during rolling deployments.
7. Backend ignoring forged `Host`, `X-Forwarded-Host`, or `X-Forwarded-Proto`.

TLS checks in `curl` cannot replace real browser enforcement of `SameSite` and cross-site cookies.

## 13. Testing HTTP/2, WebSocket, and SSE Behind a Reverse Proxy

### 13.1. Measure HTTP/2 at the Exact Hop

A reverse proxy can:

- Negotiate HTTP/2 via ALPN with the browser.
- Forward requests to Tomcat over HTTP/1.1.
- Coalesce/compress headers and manage streams/keep-alive differently than clients expect.
- Time out or reset streams per proxy policy even while Tomcat is healthy.

Measure `curl --http2 -v` against the edge, and if backend HTTP/2 is required, inspect upstream and Tomcat settings separately. Do not toggle Tomcat's HTTP/2 connector merely because a browser reports HTTP/2 without checking topology.

### 13.2. WebSockets Require Proper `Upgrade`/`Connection` Handling

For HTTP/1.1 WebSockets through Nginx, explicit hop-by-hop header config may be needed:

~~~nginx
# Place inside nginx http context per actual config layout.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;

    location /ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s; # Illustrative; balance against resources/heartbeats.
    }
}
~~~

Illustrative for one WebSocket route. Verify:

- Browser opens `wss://ws.example.test/ws/...`, not `ws://` on an HTTPS page.
- Public WebSocket TLS certificate and SNI are valid.
- HTTP/1.1 Upgrade returns `101 Switching Protocols` when applicable.
- After handshake, **exchange actual messages** using a WebSocket client rather than stopping at status 101.
- Cookie/token authentication and Origin validation comply with policy.
- Ping/pong, idle timeout, disconnect, and reconnect work during node drains.
- Proxy timeouts are not raised to hours without sizing concurrent sockets and memory.

`curl` helps diagnose HTTP Upgrade in some setups but cannot replace a WebSocket client for protocol frame testing. For HTTP/2 WebSockets, extended CONNECT differs from HTTP/1.1 Upgrade; do not assume this snippet covers HTTP/2 WebSocket paths.

### 13.3. SSE and Response Buffering

Server-Sent Events (SSE) stream `text/event-stream` data in real time. If proxy response buffering is enabled, clients may receive events in delayed batches even when the Servlet flushes promptly.

Test:

~~~bash
curl -N -v --max-time 20 \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/events
~~~

`-N` disables `curl` output buffering. Inspect event/heartbeat timestamps **at the client**, not only in server logs. In Nginx, `proxy_buffering off` may be needed specifically on the SSE route. Never disable buffering site-wide just to fix an uninvestigated SSE endpoint.

### 13.4. Large Uploads and Streaming Behind a Proxy

A proxy may buffer the entire request body before forwarding to Tomcat or stream it incrementally. This changes timeouts and backend connection hold times. Upload tests over HTTPS/mTLS should include:

- Files just below and just above body-size limits.
- Chunked and `Content-Length` requests where supported.
- Slow uploads and mid-transfer client aborts.
- Proxy request buffering on vs. off per route.
- `413` responses or TLS/network resets when rejected.
- Proxy and Tomcat temp disk quotas.
- Tomcat `maxPostSize` for form parsing **as distinct from** raw body limits.
- Proper status/header propagation back to the client when Tomcat rejects.

**A blocked upload is a valid security/policy outcome** when enforcing size limits—never disable TLS verification or remove request/body limits just to get a 200.

## 14. End-to-End Test Matrix with PASS/FAIL Criteria

A good matrix specifies **the check point** and **expected result**. Otherwise, a `502` could be misdiagnosed as an mTLS client certificate error when the proxy simply failed to reach Tomcat.

| ID | Hop / Feature | Positive or Negative Test | Expected PASS | Notable FAIL |
|---|---|---|---|---|
| T01 | Public HTTPS | Valid CA, SAN, DNS/SNI | Handshake and HTTP response succeed | Requires `-k` to work |
| T02 | Public HTTPS | Untrusted CA | Client rejects certificate | Client succeeds with verify enabled |
| T03 | Public HTTPS | Hostname missing from SAN | Hostname verification rejects | Client skips hostname check |
| T04 | Public HTTPS | Expired / not-yet-valid cert | Validation rejects | Clock drift or fail-open |
| T05 | Public HTTPS | TLS 1.2/1.3 per policy | Only allowed protocols succeed | Disallowed protocol negotiates |
| T06 | Edge mTLS | Valid client cert from trusted CA | Handshake succeeds | Edge checks wrong CA |
| T07 | Edge mTLS | Missing client cert | Rejected at edge | Proxy forwards as authenticated |
| T08 | Edge mTLS | Foreign CA / wrong key usage | Rejected by TLS/policy | Overly broad truststore |
| T09 | Authorization | Valid cert, unauthorized role | App returns authz deny | `ssl_client_verify=SUCCESS` alone grants access |
| T10 | Backend HTTPS | Nginx verifies Tomcat SAN/CA | Backend TLS succeeds | Needs `proxy_ssl_verify off` |
| T11 | Backend HTTPS | Wrong Tomcat CA/hostname | Nginx rejects upstream | Nginx sends data to unverified peer |
| T12 | Backend mTLS | Valid proxy client cert | Tomcat authenticates proxy | Tomcat uses wrong truststore |
| T13 | Backend mTLS | Missing or untrusted proxy cert | Tomcat rejects TLS | Unauthenticated client reaches backend |
| T14 | Forwarding | Proxy overwrites `X-Forwarded-*` | App sees real scheme/IP via trusted path | Client alters `getRemoteAddr()`/scheme |
| T15 | Bypass | Direct backend from untrusted net | Blocked by network/mTLS policy | Direct access succeeds and spoofs identity |
| T16 | Redirect | Login and redirect via public HTTPS | `Location` uses right https/host/context | HTTP downgrade or redirect loop |
| T17 | Session | Login and session cookie | `Secure`/`HttpOnly`/`SameSite`/`Path` match policy | Insecure cookie or wrong domain |
| T18 | Host header | Forged `Host`/`X-Forwarded-Host` | No open redirect or host injection | URL built from untrusted host |
| T19 | HTTP/2 | Client and edge support ALPN `h2` | Negotiates `h2` if required | Client lacks HTTP/2 yet test marks PASS |
| T20 | WebSocket | `wss://`, auth, Upgrade/messages | Connect, send/receive, reconnect work | Only checks HTTP 101 while frames fail |
| T21 | SSE | Event stream through edge | Client receives timely events | Proxy buffers or times out prematurely |
| T22 | Upload | Under/over limit, slow, aborted | Limits and cleanup work | `413` at wrong layer or temp disk grows |
| T23 | Certificate rotation | New cert has valid CA/SAN | No outage exceeding SLO | One node keeps serving expired cert |
| T24 | Monitoring | Request ID, TLS/5xx logs, metrics | Isolates client/proxy/backend errors | Logs lack hop, identity, or routing context |

Not every application needs T19–T22; mark **N/A with justification** rather than PASS when unimplemented. If the topology omits backend mTLS, T12/T13 do not apply, though T10/T11 still apply whenever Hop 2 uses HTTPS.

### 14.1. Why "TLS Failure" Is Not a Single HTTP Status Code

- **Handshake fails before HTTP:** Client sees a TLS alert, SSL error, or connection reset; no HTTP status exists.
- **Nginx received HTTP, upstream TLS fails:** Edge may return `502 Bad Gateway` or an upstream error.
- **TLS succeeds, app unauthenticated:** App may return `401` per framework.
- **TLS succeeds, principal unauthorized:** App may return `403`.
- **Certificate valid, wrong route:** App may return `404`.
- **Proxy body limit exceeded:** Edge may return `413` before Tomcat sees the request.

Tests asserting status `403` for every mTLS failure can miss bugs at the TLS boundary. Assert **the failure type and layer** and verify whether the request reached the backend.

## 15. Testing Trust Boundaries for Forwarded Headers

Header forwarding is one of the largest security risks when Tomcat sits behind a proxy. Applications use scheme and client IP to:

- Build absolute redirect URLs.
- Mark `Secure` cookies.
- Write audit/access logs.
- Enforce IP-based rate limits or allowlists.
- Compute OAuth callback URLs.
- Build links in emails and webhooks.

If a client can supply values that the server trusts, attackers can bypass allowlists, inject redirects, or falsify audit identities.

### 15.1. Single Edge Proxy

With one public Nginx immediately in front of Tomcat:

1. Nginx terminates TLS and presents its server certificate to clients.
2. Nginx optionally mTLS-verifies clients per policy.
3. Nginx **overwrites** the `X-Forwarded-*` and identity headers it owns.
4. Tomcat accepts connections only from Nginx via network isolation or mTLS.
5. Tomcat `RemoteIpValve` or Boot forwarding trusts headers **because the peer is trusted**, not because of header text.
6. Application business logic never reads raw unnormalized headers for security decisions.

Tests must hit both paths: through Nginx with spoofed headers, and directly to the backend from an **authorized test source** to confirm bypasses are blocked.

### 15.2. Multiple Proxies: Client Address Chains

Suppose traffic flows Cloud LB → Nginx → Tomcat. If the LB forwards `X-Forwarded-For`, Nginx must not naively trust client-supplied values. Nginx must trust **only the exact LB source IP/CIDR** and apply its real-IP module across the defined chain. When Nginx forwards to Tomcat, Tomcat's HTTP peer is Nginx; `RemoteIpValve` must likewise trust only the authorized proxy peers.

Never set `internalProxies=".*"` as a workaround on a reachable backend. Never configure `remoteIpHeader` while forgetting network isolation. Never assume "the first IP in XFF is always the real client"; proxies append or overwrite according to distinct rules.

### 15.3. Host Header Injection and Absolute Redirects

Send a public request with an unlisted `Host` and forged `X-Forwarded-Host`. Expectations:

- Edge rejects or routes to a default/safe virtual host; never forwards invalid hosts to sensitive apps.
- Application never generates absolute URLs pointing to malicious hosts.
- OAuth/OIDC redirect URIs always match an explicit allowlist.
- Password reset and email links never echo untrusted headers verbatim.
- Logs record edge-validated values without user-controlled newline/log injection.

This negative test is crucial whenever changing `RemoteIpValve`, ingress controllers, or `server.forward-headers-strategy`.

## 16. Certificates and Configuration During Rotation

Certificate rotation is a critical test scenario because **a configuration passing today can break next week when a cert, key, or CA rotates**. In two-hop topologies, track **which certificate lives where**.

### 16.1. Certificate Inventory by Hop

| Certificate / CA | Owner | Endpoint | Who Verifies? | What to Control |
|---|---|---|---|---|
| Public server cert | Edge/proxy | `app.example.test:443` | Browsers, `curl`, API clients | SAN, chain, expiry, key, SNI |
| Client cert for edge mTLS | Device/service client | Hop 1 | Edge trusts client CA | Identity mapping, validity, `clientAuth`, revocation |
| Backend server cert | Tomcat | `tomcat-backend:8443` | Nginx upstream TLS client | Internal SAN, CA, expiry, SNI |
| Proxy client cert | Nginx/ingress | Hop 2 | Tomcat mTLS truststore | Proxy identity, permissions, key rotation |
| Root/intermediate CA | PKI/security team | Trust stores | Per verification direction | Rotation, overlap, revocation, CA scope |

An expired backend certificate can trigger edge `502` errors while the browser's public certificate **remains completely valid**. Never check only public `notAfter` and assume every certificate in the pipeline is healthy.

### 16.2. Safe Rotation Phases

~~~mermaid
flowchart TD
    I[Inventory certificates, CAs, SANs, expiry] --> P[Prepare new cert/key/chain and trust policy]
    P --> T[Staging: verify hostname, CA, clientAuth/roles]
    T --> O[Trust overlap if CA rotation is needed]
    O --> C[Canary one proxy / one Tomcat instance]
    C --> V{TLS errors, 5xx, user SLOs met?}
    V -->|Yes| R[Rolling update across fleet]
    V -->|No| B[Rollback / fix chain, SNI, truststore]
    R --> A[Verify from client and backend hops]
    A --> X[Retire old CA/cert after overlap policy]
~~~

**Never assume overwriting a certificate file on disk makes Tomcat/JVM load it immediately.** Hot certificate reload depends on Tomcat, Connector config, management APIs, and runtime support. The safe default plan is **canary + verified controlled reload/restart**, followed by checking the live socket certificate post-rollout. After reloading Nginx, confirm new workers loaded the new key/cert rather than merely checking file timestamps.

### 16.3. Testing Zero-Downtime CA Rotation

When rotating a CA signing client or backend certs:

1. Prepare a truststore with an overlap window if policy permits.
2. Deploy new trust roots before issuing new certificates, in compatible order.
3. Test both old and new client certificates during the overlap window.
4. Test the new server certificate with Nginx verify enabled and matching hostname/SNI.
5. Check every node and proxy instance, not just one node behind an LB.
6. Once clients have migrated, remove old trust roots on schedule per security policy.
7. Test that old certificates **are rejected** once trust is retired.
8. Record CA bundle version, sanitized cert serial/fingerprint, and rollout timestamps in the change record.

Never leave old root CAs trusted indefinitely just to avoid rotation risk. Every extra trust anchor expands the set of certificates the system accepts.

### 16.4. HSTS and Browser Caching

If the public edge sends `Strict-Transport-Security`, browsers remember the HTTPS requirement for `max-age`; this protects valid configurations yet makes misconfigurations hard to roll back for real users. Verify:

- Header appears only on appropriate HTTPS endpoints.
- Domain/subdomain scope and `includeSubDomains` match policy.
- `max-age` and preload choices are carefully reviewed; never enable `preload` casually on domains hosting diverse subservices.
- HTTP→HTTPS redirects are accurate without loops.
- HSTS does not replace certificate validity or CA trust: browsers still verify certificates.

## 17. TLS/mTLS Observability: Pinpoint the Failing Layer

During incidents, separate four failure origins:

~~~mermaid
flowchart TD
    U[Users report connection failure / 5xx] --> H{TLS handshake at edge succeeds?}
    H -->|No| E[Check edge cert/SNI/CA/client mTLS]
    H -->|Yes| B{Edge connects to backend?}
    B -->|No| T[Upstream DNS, TCP/TLS verify, proxy cert, Tomcat listener]
    B -->|Yes| F{HTTP metadata/identity accurate?}
    F -->|No| X[RemoteIpValve, X-Forwarded trust, Host, redirects]
    F -->|Yes| A[Servlet authn/authz, session, route, app/downstream]
~~~

### 17.1. Logs and Metrics to Correlate

| Layer | Useful Telemetry | Alerts to Classify |
|---|---|---|
| Client / synthetic API | TLS verification outcome, HTTP status, total time, hostname/SNI | CA/SAN/expiry failure, public outage |
| Nginx edge | TLS handshake errors, client-cert verify failures, `$ssl_protocol`, upstream status/time | Client cert reject vs. upstream TLS mismatch |
| Backend proxy upstream | `proxy_ssl_verify` errors, connect failures, request ID, target | Internal CA/SNI/trust/port errors |
| Tomcat Connector | TLS handshake failures, `SSLHostConfig` startup errors, 4xx/5xx/access logs | Certificate/keystore/truststore vs. request parsing |
| Servlet / Spring | `isSecure`, mapped principal, redirect/cookie behavior, auth decisions | Identity mismatch, insecure redirect, app 401/403 |
| JVM / OS | Clock skew, file permissions, keystore load, JDK TLS errors | Certificate load failure, resource/network issues |
| Deployment | Image/build ID, config hash, CA bundle revision, cert expiration | One node serving stale cert/config after rollout |

**Never log raw client certificates, full subject DNs containing PII, private keys, `Authorization` headers, or session cookies indiscriminately.** Log minimal audit-compliant metadata instead, such as controlled short fingerprints/serials, trust-policy version, and correlation ID.

### 17.2. Request IDs Across Two Hops

A request ID should be **generated or sanitized at the trusted edge**, forwarded to Tomcat, and attached to application logs via MDC/Filter. Enforce length and character bounds to prevent header/log injection. Never use a request ID as authentication. If an upstream proxy ahead of Nginx sets an ID, define explicitly which source is trusted.

If a request fails during the edge mTLS handshake, **no Servlet request exists** to log at the application layer. Edge logs/metrics are the primary evidence there. If upstream TLS fails, Tomcat may record only a failed handshake from Nginx and no HTTP access log, so inspect proxy error logs.

### 17.3. Dashboards Must Look Beyond HTTP 5xx

An expired certificate causes **all HTTPS handshakes to fail before HTTP**, leaving backend application 5xx counts at zero. Monitoring should include synthetic TLS probes with verification enabled, certificate expiry horizons, and edge/backend TLS failure counters—never rely solely on CPU/heap or Spring Actuator `/health` returning 200 on loopback.

## 18. Testing TLS Performance Behind a Reverse Proxy

TLS adds CPU, memory, and handshake overhead, yet latency increases should never be blamed on encryption without measurement. Meaningful benchmarks hold workload and config steady across comparisons:

- Negotiated TLS version, cipher, and ALPN.
- Full handshakes vs. resumed sessions/tickets.
- Keep-alive connection reuse, HTTP/1.1 vs. HTTP/2 multiplexing.
- mTLS client cert verification cost and CA chain length.
- Proxy buffering, connection pools, network RTT, and downstream latency.
- Session caching/ticket rotation and TLS termination placement.
- Tomcat busy threads, GC, CPU, NIC bandwidth, and OS socket metrics.

### 18.1. Separating Handshake Latency from HTTP Processing Latency

When comparing, distinguish at minimum:

1. DNS lookup.
2. TCP connection time.
3. TLS handshake time.
4. TTFB when the app starts responding.
5. Total request time.
6. HTTP status/authz outcome.

`curl` supports `--write-out` timings such as `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total`, depending on build. Example:

~~~bash
curl --silent --output /dev/null \
  --cacert ./test-ca/public-root.pem \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  https://app.example.test/orders/healthz
~~~

`time_appconnect` marks completion of the TLS/SSH/QUIC handshake depending on protocol; in HTTPS, use it to gauge TCP-to-TLS-ready time rather than subtracting fields and calling the delta pure "TLS CPU." `time_total` also includes network, proxy, and application work. Measure multiple samples and percentiles under controlled load rather than relying on the first request.

### 18.2. Never Disable TLS Security to Boost Benchmarks

Never use `-k`/`--insecure`, disable client cert verification, or switch the backend to plaintext to diagnose TLS bottlenecks without an explicit staging threat model. If measuring TLS cost in staging, use approved test controls and network protection, then **restore security policy** and re-verify. Performance never justifies dropping TLS identity verification.

## 19. TLS/mTLS/Proxy Troubleshooting Runbook

### 19.1. Step 1 — Isolate the Failing Layer

Check in order:

1. Does the client resolve the hostname properly and reach edge TCP port 443?
2. Does Hop 1 TLS verify cleanly (SAN, CA, SNI, expiry, protocol)?
3. For edge mTLS: is the client cert requested, trusted, and valid?
4. Did the edge accept the HTTP request and select the right upstream?
5. If proxy→Tomcat uses HTTPS: does upstream TLS verify SAN/CA and does the proxy present a client cert?
6. Did Tomcat's Connector open its port, load keystore/truststore, and receive the request?
7. Do `RemoteIpValve` and forwarded headers respect the trust boundary?
8. Are application authn/authz, context path, cookies, and redirects accurate?
9. Which nodes received recent cert/config changes and are any stale?

### 19.2. Step 2 — Pick the Matching Diagnostic Check

- **Client sees certificate warning:** Run `openssl s_client` / `curl --cacert` with SNI and SAN checks.
- **Nginx 502 after enabling upstream TLS:** Inspect `proxy_ssl_verify`, internal CA, `proxy_ssl_name`, Tomcat cert, port, and firewall.
- **mTLS client rejected:** Check `clientAuth`/EKU/CA chain, validity, revocation policy, and truststore on **the right hop**.
- **App returns 401/403 after clean handshake:** Inspect principal mapping, authz, and roles/tenants—do not rush to replace certificates.
- **HTTP redirect or redirect loop:** Check trusted forwarded headers, scheme, Host allowlist, and duplicate `RemoteIpValve`.
- **Broken cookies/login:** Check TLS scheme, `Secure`/`SameSite`/`Path`, proxy rewrites, and framework session policy.
- **Broken WebSocket/SSE:** Check HTTP Upgrade, buffering, idle timeouts, and HTTP versions per hop.
- **Random single-node failures:** Check cert/key/CA/config versions and release drift per instance.

### 19.3. Step 3 — Record Evidence Instead of Masking Errors

An incident report should record:

~~~text
Public hostname and intended path:
Observed client TLS error / HTTP status:
Edge selected certificate SAN, issuer and notAfter:
Client mTLS test identity (redacted):
Upstream target/port:
Upstream TLS verify enabled and configured SNI:
Tomcat connector/SSLHostConfig version:
Forwarded headers and trusted proxy rules:
Edge and Tomcat request IDs / timestamps:
Affected nodes and release/config versions:
Immediate mitigation and security impact:
Validation tests repeated after fix:
~~~

Never attach private keys, full headers containing `Authorization`/cookies, user dumps, or sensitive request payloads to shared tickets.

## 20. Production Scenario: Nginx Returns 502 After Enabling Upstream HTTPS

A service switches from `proxy_pass http://tomcat:8080` to `proxy_pass https://tomcat_backend`. Browsers still see a valid `app.example.test` certificate, yet requests begin returning `502 Bad Gateway`.

Illustrative symptoms:

~~~text
Browser -> Nginx: TLS 1.3 verified, HTTP 502
Nginx error log: upstream SSL certificate verify error
Tomcat backend: listener :8443, SAN=tomcat-backend.internal.example
Nginx proxy_ssl_name=tomcat_backend (upstream alias, not in SAN)
~~~

Analysis:

1. Hop 1 TLS is completely healthy; this is not a browser certificate issue.
2. Nginx is the TLS client on Hop 2 and verifies Tomcat's certificate.
3. Nginx verified SNI/hostname against the upstream group name, which is absent from the cert SAN.
4. With `proxy_ssl_verify on`, the upstream is rejected; HTTP 502 is the edge response when no valid upstream response arrives.

Resolution:

- Set `proxy_ssl_name tomcat-backend.internal.example` and `proxy_ssl_server_name on` to match the real backend certificate.
- Verify `proxy_ssl_trusted_certificate` contains the right CA and Tomcat sends the needed chain.
- Confirm network/port 8443, system clocks, and compatible TLS versions.
- Test directly with `curl --resolve`/`openssl s_client` inside authorized networks.
- Canary one instance while watching upstream TLS failures, 502 rate, and latency.
- Reject `proxy_ssl_verify off` or unnecessary wildcard CAs as workarounds.

After fixing, require PASS on both: **public HTTPS** and **proxy→Tomcat HTTPS** with real hostname/CA verification.

## 21. Production Scenario: Edge mTLS Bypassed via Forged Backend Headers

An organization requires devices to present valid client certificates to call APIs. Nginx enables `ssl_verify_client on`, and backend Tomcat reads `X-MTLS-Subject` added by Nginx, using the CN for authorization.

However, Tomcat `:8080` is also exposed in an overly broad security group. A client on the network connects directly and sends:

~~~http
GET /orders/admin HTTP/1.1
Host: app.example.test
X-MTLS-Verified: SUCCESS
X-MTLS-Subject: CN=administrator
~~~

If the application **trusts these headers when requests bypass the proxy**, edge mTLS is bypassed. This is a **trust boundary** flaw, not a TLS cryptography bug.

Remediation:

1. Close direct backend access from untrusted sources using binds, network policies, or security groups.
2. If an extra backend security hop is needed, use proxy→Tomcat mTLS authenticating the proxy identity.
3. Allow only trusted ingress to set identity headers; strip/overwrite client-supplied copies.
4. Map certificate identity to principals/permissions via an explicit registry/policy; never use CN directly as authorization.
5. Run negative direct-backend and spoofed-header tests in controlled staging.
6. Audit access logs, authorization decisions, and prior bypass traffic before the fix.
7. Revoke or rotate affected identities if the security team deems necessary.

Lesson: **mTLS protects one TLS hop; the application may trust proxy identity assertions only when direct paths bypassing the proxy are blocked and verified.**

## 22. Production Scenario: Login Redirect Loop After Ingress Migration

A Spring Boot service on Tomcat previously ran at `https://app.example.test/orders`. After replacing the ingress, the proxy terminates browser HTTPS and forwards HTTP to the backend. The Servlet observes `http`, so the framework redirects to HTTPS even though the browser is already on HTTPS. Users hit redirect loops or lose sessions/cookies.

Possible causes:

- Ingress fails to set `X-Forwarded-Proto` correctly.
- Tomcat/Boot lacks trusted forwarding configuration.
- Two handlers (`RemoteIpValve` and `ForwardedHeaderFilter`) both transform or overwrite headers.
- Missing forwarded host/port leaks backend ports into absolute redirects.
- Proxy lets clients pass `X-Forwarded-Proto` and the app trusts spoofed headers.
- Context path or `X-Forwarded-Prefix` mismatches routing.

Diagnostic steps:

1. Call the public URL with `curl -D - -o /dev/null` and inspect `Location` and `Set-Cookie`.
2. Compare Servlet `getScheme()`, `isSecure()`, `getServerName()`, and `getServerPort()` in staging.
3. Inspect effective proxy config and trust chain, confirming headers are overwritten.
4. Remove duplicate forwarding processors; select one strategy matching your Boot/Tomcat version.
5. Verify `Secure`/`SameSite`/`Path` cookies and OAuth callbacks in a browser.
6. Test spoofed `Host`/`X-Forwarded-*` and confirm direct backend access is blocked.
7. Canary the fix and monitor login success, redirect counts, and error rates.

Never "fix" this by disabling HTTPS enforcement in the security framework or removing `Secure` from cookies; both weaken public endpoint security.

## 23. Complete Lab/Staging Exercise

A full exercise divided into four rounds, using test-only certificates and identities:

### Round A — Public TLS, HTTP Backend

1. Issue a test certificate with SAN `app.example.test`.
2. Enable HTTPS on Nginx and HTTP on Tomcat on a private network.
3. Run `curl --cacert` and `openssl s_client -verify_hostname` → handshake PASS.
4. Wrong CA or hostname → must be rejected.
5. Read Servlet scheme/IP via trusted forwarding and check redirects/cookies.
6. Spoof `X-Forwarded-*` and `Host` → must not alter trust-based behavior.
7. Direct backend access from untrusted network → blocked.

### Round B — Client mTLS at Edge

1. Enable `ssl_verify_client on` with a test client CA.
2. Test a valid client cert, missing cert, and cert from an untrusted CA.
3. Test a valid cert whose role lacks authorization.
4. Verify the proxy overwrites identity headers.
5. Run a backend bypass simulation in an authorized network.
6. Verify audit/logs contain no private keys or excessive sensitive data.

### Round C — HTTPS/mTLS Between Nginx and Tomcat

1. Enable Tomcat `SSLHostConfig` with a server certificate having the internal backend SAN.
2. Enable Nginx `proxy_ssl_verify on`, trusted CA, and matching `proxy_ssl_name`.
3. Enable Tomcat client certificate verification if policy requires mTLS.
4. Configure Nginx to present `proxy_ssl_certificate` and `proxy_ssl_certificate_key`.
5. Run controlled wrong-CA/SNI negative tests; must fail closed.
6. Verify the Servlet cert attribute reflects the **proxy peer**, not the browser cert.
7. Confirm no fallback to HTTP or unverified upstream occurs.

### Round D — Operations, Compatibility, and Recovery

1. Exercise login, redirect, cookie, `SameSite`, and CSRF flows over public HTTPS.
2. Exercise HTTP/2, WebSocket, SSE, or uploads if used.
3. Rolling-restart the backend under active traffic and measure 5xx/latency.
4. Perform a certificate/CA rotation with an overlap window and verify new nodes serve the new cert.
5. Test a canary certificate with a wrong SAN: the release gate must fail and roll back.
6. Assemble edge/Tomcat logs, certificate inventory, trust boundaries, and runbooks.

### 23.1. Final PASS Criteria

A system passes only when:

- Server and client (when mTLS is required) verify certificates/identities **at the right hop**.
- Wrong CA, wrong SAN, missing certificate, unauthorized principal, and header spoofing tests fail at the expected layer.
- The proxy verifies the backend certificate rather than disabling verification.
- Tomcat cannot be reached directly bypassing ingress policy.
- Scheme, host, port, and remote IP after forwarding are accurate and cannot be spoofed.
- Redirects, cookies, sessions, OAuth callbacks, and required application protocols work properly.
- Monitoring separates TLS handshake failures from HTTP/backend errors and alerts ahead of certificate expiry.
- Rollouts, rotations, and rollbacks complete without breaching user-facing SLO thresholds.

## 24. Pre-Production Checklist

### A. Trust and Certificates

- [ ] Hop 1/Hop 2, all TLS termination points, and client/server identities are diagrammed clearly.
- [ ] Public certificates have valid CA chains, SANs, expiry, SNI, and protected keys.
- [ ] Backend TLS verifies real CA/SAN/SNI without `proxy_ssl_verify off`.
- [ ] Tomcat `SSLHostConfig` is verified against the exact Connector, Tomcat, and JDK versions.
- [ ] Client mTLS trusts only required CAs; `clientAuth` and revocation policies are explicit.
- [ ] Missing certs, wrong CA/hostname, expired/not-yet-valid certs, wrong roles, and revoked certs (where supported) are tested.
- [ ] Certificate inventory, expiry alerts, trust rotation plan, and canary verification of live served certs are in place.

### B. Reverse Proxy / Trust Boundary

- [ ] Tomcat backend is not public, or enforces mTLS/auth on direct connections.
- [ ] Edge strips/overwrites client-supplied `X-Forwarded-*` and mTLS identity headers.
- [ ] `RemoteIpValve`/Boot forwarding defines an exact trusted proxy policy with no duplicate handlers.
- [ ] `Host`/`X-Forwarded-Host` are constrained to prevent open redirects.
- [ ] Servlet-observed HTTP/HTTPS scheme and port are tested via the public URL.
- [ ] `scheme="https"` alone is never treated as proof Hop 2 is encrypted.
- [ ] Raw certificate headers are never used for authorization across unauthenticated hops to Tomcat.

### C. Application and Protocols

- [ ] Login, session, CSRF, OAuth callbacks, redirects, cookie flags, and context paths are accurate.
- [ ] TLS client certificate authentication is separated from role/tenant authorization.
- [ ] HTTP/2 ALPN, WebSocket Upgrade, and SSE buffering are tested if used.
- [ ] Upload body limits, timeouts, temp disk, and streaming behavior are tested at both proxy and Tomcat.
- [ ] Certificate/request metadata diagnostic endpoints exist only in restricted staging.
- [ ] Client private keys, `Authorization` headers, session cookies, and PII are never leaked in logs.

### D. Observability, Rollout, and Rollback

- [ ] Synthetic TLS checks run with verification enabled, not just HTTP health checks on loopback.
- [ ] Separate SLIs exist for edge/backend handshake errors, upstream 502s, app 401/403s, and HTTP responses.
- [ ] Correlation IDs, build versions, and certificate/truststore revisions are logged per instance.
- [ ] Negative tests run in staging with authorized identities, CAs, and scope.
- [ ] Rolling certificate rotations and backend rollouts have canary gates and SLO checks.
- [ ] Tests cover both public client and trusted backend vantage points without assuming symmetry.
- [ ] Runbooks distinguish SAN/SNI/CA errors, client mTLS failures, proxy upstream failures, and forwarding/cookie bugs.

## Conclusion

**TLS, mTLS, and reverse proxy testing for Apache Tomcat must be designed per TLS hop and per trust boundary.** HTTPS between browser and ingress does not prove proxy→Tomcat is encrypted. mTLS at Nginx authenticates **the user/client certificate at the edge**, whereas mTLS between Nginx and Tomcat typically authenticates **the proxy identity at the backend**. Only when you know who verifies whom, where each certificate resides, and how header assertions are protected can you evaluate the system accurately.

A strong test suite always pairs **positive and negative cases**: CA/SAN/SNI/expiration/TLS protocols, client certificates, authorization, backend verification, spoofed forwarding headers, and direct bypass attempts. After the handshake, continue testing **Servlet request metadata, redirects, cookies/sessions, OAuth callbacks, HTTP/2/WebSockets/SSE**, and observability across both edge and Tomcat. For production readiness, maintain certificate rotation drills, canary/rollback gates, and expiry alerts; **never use `curl -k`, disabled hostname verification, or unauthenticated headers as PASS criteria.**
