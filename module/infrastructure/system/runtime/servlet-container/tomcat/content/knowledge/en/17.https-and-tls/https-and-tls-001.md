# TLS Termination at Tomcat or at the Reverse Proxy

Java web applications on Apache Tomcat are commonly exposed over HTTPS. However, **the TLS handshake, digital certificates, and HTTPS decryption** can be performed directly at **Tomcat**, at a **reverse proxy** such as Nginx/HAProxy, or at both the proxy and Tomcat over two separate TLS connections. Choosing where TLS terminates (TLS termination) affects the security of each network hop, where private keys are stored, Connector configuration, the `JSESSIONID` cookie, redirects, client IP handling, and how the product is monitored in production.

There is no single best topology for every system. Direct TLS at Tomcat makes sense in some simple setups; TLS at the proxy helps centralize certificates, orchestrate multiple applications, handle routing, and apply edge protection; and the **re-encryption** model keeps the proxy–Tomcat link encrypted when needed. This lesson covers the principles, limitations, configuration examples, and selection criteria for real-world Tomcat systems.

## 1. What Does TLS Termination Mean?

HTTPS is HTTP running over a TLS connection. TLS protects data confidentiality and integrity **within the scope of that connection**. During the TLS handshake, the two parties negotiate the protocol and keys, and the server presents its certificate; the client verifies the identity against the hostname and a trusted CA chain.

**TLS termination** is the point where a specific TLS connection ends and the HTTP data is decrypted so the receiving component can process it. If the request continues across another hop, that hop is **not automatically protected** by the previous hop's TLS.

For example:

```text
Browser --HTTPS/TLS--> Nginx --HTTP--> Tomcat --Servlet--> App
           (encrypted)       (no TLS)
```

The browser shows the HTTPS padlock icon, yet Nginx → Tomcat is plain HTTP. That can be acceptable within a controlled internal network boundary, but it does not count as end-to-end encryption across every hop.

## 2. Four Main Deployment Models

### 2.1. TLS Terminating Directly at Tomcat

```mermaid
flowchart LR
    B[Browser] -->|HTTPS| T[Tomcat HTTPS Connector]
    T --> A[Servlet / Filter / WAR]
```

Tomcat holds the certificate and private key for the hostname, performs the TLS handshake directly, and dispatches the HTTP request to the Context. Without an L7 proxy, determining `request.isSecure()` is typically simpler. This suits environments with few components or when you want Tomcat to verify client certificates directly.

### 2.2. TLS at the Reverse Proxy, HTTP Backend

```mermaid
flowchart LR
    B[Browser] -->|HTTPS :443| P[Nginx / Edge LB]
    P -->|HTTP :8080| T[Tomcat HTTP Connector]
    T --> A[WAR]
```

The proxy holds the public certificate and decrypts HTTPS; Tomcat only runs HTTP on the backend network. This is the common **TLS offloading** pattern. Tomcat must be supplied with trusted information about the external request's scheme, hostname, port, and client IP.

### 2.3. TLS at the Proxy and Re-encryption to Tomcat

```mermaid
flowchart LR
    B[Browser] -->|TLS #1| P[Reverse proxy]
    P -->|TLS #2| T[Tomcat HTTPS Connector]
    T --> A[WAR]
```

There are **two independent TLS connections**. The proxy still reads HTTP and can apply WAF/routing, while opening an HTTPS connection to Tomcat. The proxy must **verify the backend's CA and hostname**, not merely establish an unauthenticated encrypted connection.

### 2.4. TLS Passthrough

```mermaid
flowchart LR
    B[Browser] -->|TLS bytes| LB[TCP/L4 Load Balancer]
    LB -->|Undecrypted TLS bytes| T[Tomcat TLS Connector]
    T --> A[WAR]
```

A Layer 4 load balancer does not terminate TLS and cannot read URL paths, cookies, or HTTP headers to make routing decisions. Some devices can route using handshake metadata such as SNI if supported. Tomcat holds the private key and performs TLS verification with the client.

## 3. Quick Comparison

| Criterion | TLS at Tomcat | Proxy → HTTP | Proxy → HTTPS | TLS Passthrough |
|---|---|---|---|---|
| Private key of public certificate | Tomcat | Proxy | Proxy | Tomcat |
| Proxy reads HTTP request | No L7 proxy | Yes | Yes | No |
| Client → entry point encrypted | Yes | Yes | Yes | Yes |
| Proxy → Tomcat encrypted | No proxy hop | No | Yes | TLS is not decrypted |
| Proxy URL routing/WAF | Not applicable | Yes | Yes | Not at L4 |
| Multi-domain TLS management | Per Tomcat/Connector | Centralized at edge | Edge + backend certificate | Per backend |
| Client mTLS | Tomcat can verify | Proxy verifies | Proxy verifies client; Tomcat verifies separate backend peer | Tomcat verifies |
| Operational complexity | Low for few apps | Moderate | Higher | Depends on LB/SNI and backend |

Choose an option based on the actual topology, security policy, monitoring requirements, certificate rotation capability, performance, and failure recovery.

## 4. Tomcat Terminating TLS Directly with an HTTPS Connector

Enable TLS directly on Tomcat using an HTTPS Connector with `SSLEnabled="true"` and certificate configuration. Merely declaring `scheme="https"` or `redirectPort="8443"` **does not automatically enable TLS** on an HTTP Connector.

Example `server.xml` using a PEM certificate and private key:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate type="RSA"
                     certificateFile="/etc/tomcat/tls/server.crt"
                     certificateKeyFile="/etc/tomcat/tls/server.key"
                     certificateChainFile="/etc/tomcat/tls/intermediates.pem" />
    </SSLHostConfig>
</Connector>
```

Explanation:

- `port=8443` is the port where Tomcat receives TLS; public port 443 can be mapped to 8443 through an LB/firewall.
- `SSLEnabled=true` enables actual SSL/TLS handling on the Connector.
- `SSLHostConfig` defines TLS/host settings; TLS 1.3 availability depends on the Tomcat version and JDK/TLS provider.
- `certificateFile` is the server certificate; `certificateKeyFile` is the private key; `certificateChainFile` carries intermediate CAs in the format supported by the Tomcat version.
- `scheme`/`secure` reflect the HTTPS nature of the incoming connection.

Certificate configuration can use PEM or a PKCS#12/JKS keystore depending on the methods supported by Tomcat. If a full chain is already provided in the certificate file in an appropriate format, avoid declaring duplicate or misordered chains. Always check the schema of the **exact Tomcat version** before applying `SSLHostConfig` and `Certificate` attributes.

## 5. Managing Certificates, Private Keys, and PKCS#12

Read permissions on the private key should be restricted to the account running Tomcat or an authorized group. Never commit private keys, keystore passwords, or secrets directly to a repository. With unencrypted PEM keys, restricting file permissions and protecting the host/container is especially critical.

If using PKCS#12:

```bash
openssl pkcs12 -export \
  -in server.crt \
  -inkey server.key \
  -certfile intermediates.pem \
  -out tomcat-https.p12
```

The interactive command prompts for an export password. Do not put passwords in shell history or arguments that can be exposed through process listings. Password configuration in Tomcat must use a secret/property source mechanism **actually enabled** in the deployment environment; do not assume any arbitrary environment variable syntax will be resolved by Tomcat automatically.

Before deploying, verify that the certificate SAN matches the hostname, the trust chain, expiration, key format, file owner/mode, and how the Connector reloads new certificates after renewal.

## 6. TLS Termination at Nginx, Tomcat Using Internal HTTP

The example below is for **Nginx and Tomcat on the same host**. Nginx handles HTTPS on port 443; Tomcat opens HTTP only on loopback:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host              app.example.com;
        proxy_set_header X-Forwarded-Host  app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

Connector on Tomcat:

```xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

Key points:

1. `address="127.0.0.1"` restricts the HTTP port to loopback for this single-host example.
2. The proxy sets the intended public hostname rather than letting clients arbitrarily dictate the backend `Host` header outside policy.
3. The proxy overwrites `X-Forwarded-Proto` rather than preserving forged values from the client.
4. `X-Forwarded-For: $remote_addr` fits when this is the edge receiving clients directly. If there is a CDN/LB in front, you must re-establish the trusted proxy chain and true client IP.
5. Tomcat must be configured to read proxy metadata **correctly**; having the proxy send headers is not enough.

When Tomcat runs on a different host/pod, `127.0.0.1` no longer points to the backend. Use an appropriate private address and restrict it via firewall/Kubernetes NetworkPolicy; if the internal network falls outside the trust boundary, consider TLS re-encryption.

This Nginx example only illustrates TLS and forwarded headers. Production systems also require request body/header limits, timeouts, upstream keep-alive, WebSocket upgrades, logging, and other protective policies.

## 7. Why Might Tomcat Think the Request Is HTTP?

With proxy TLS → HTTP, Tomcat receives an unencrypted TCP connection from the proxy, so without additional configuration, the Servlet may see:

```text
request.getScheme()      -> "http"
request.isSecure()       -> false
request.getServerPort()  -> 8080
request.getRemoteAddr()  -> Proxy IP
```

Meanwhile, the browser actually accessed `https://app.example.com/orders` on port 443.

Consequences:

- `sendRedirect()` or absolute links may generate `http://` or port 8080.
- OAuth/OIDC/SAML callback URLs may have the wrong scheme, hostname, or port.
- `JSESSIONID` may lack the `Secure` attribute if cookie logic relies on `request.isSecure()`.
- Access logs, audits, or rate limiting mistake every client for a single proxy IP.
- Transport guarantee checks can cause redirect loops.

You must separate **the internal connection Tomcat sees** from **the public HTTPS protocol on the browser side**, and decide which metadata sources are trusted.

## 8. `RemoteIpValve`: Mapping Trusted Proxy Metadata

Tomcat provides `org.apache.catalina.valves.RemoteIpValve` to process the client IP and protocol information from HTTP headers sent by a trusted proxy.

Example for a proxy and Tomcat on the same host, trusting only loopback:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       internalProxies="127\.0\.0\.1" />
```

The Valve is placed on the appropriate Engine or Host according to the topology. When a request arrives from a trusted peer and forwarded headers are set properly, Tomcat can expose `getScheme()=https`, `isSecure()=true`, the public port, and the resolved client IP.

**Important security point:** do not set `internalProxies` to an overly broad expression or trust all private addresses without verifying the actual network path. If a client can connect directly to the Connector or Nginx does not sanitize forwarded headers, an attacker can spoof the scheme/IP. With multiple proxy hops, consider `trustedProxies`, `internalProxies`, and how proxies append/overwrite IP lists.

Regex/IPv6 address syntax and header-handling behavior can vary by version. Check the exact `RemoteIpValve` documentation for the Tomcat version you are running rather than copying a simple regex across environments.

## 9. `proxyName`, `proxyPort`, `scheme`, and `secure`

Tomcat also allows setting **fixed** metadata on the Connector:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           proxyName="app.example.com"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

This model only makes sense when the Connector **exclusively** receives requests routed through a fixed HTTPS proxy. If the same Connector also accepts direct HTTP traffic or multiple hostnames/schemes, fixed values can be wrong and break redirects/cookies.

Do not confuse `secure="true"` with real encryption: an HTTP Connector still transmits plaintext HTTP bytes on the backend segment. The attribute only affects the metadata the container provides to the application.

When handling multiple hostnames or multiple proxies, `RemoteIpValve` and explicit proxy policies are usually more appropriate. Avoid configuring multiple proxy or framework rewrite mechanisms without knowing which one takes precedence.

## 10. Why Client-Supplied Headers Cannot Be Trusted

A client can attach its own headers:

```http
GET /login HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
X-Forwarded-For: 203.0.113.10
```

These headers **do not prove** that the client connection used TLS or that the source IP is the declared value. If an application blindly trusts `X-Forwarded-Proto` or `X-Forwarded-For` from the Internet, attackers can bypass redirects, rate limits, or audit logic.

Proper procedure:

1. Only allow trusted proxies to reach the Tomcat backend.
2. At the proxy edge, **strip or overwrite** client-supplied forwarded headers; only forward verified information.
3. Configure the matching trusted proxy list in Tomcat.
4. For multi-hop chains, distinguish trusted proxies from untrusted addresses.
5. Have Servlets use request metadata processed by the container, avoiding ad-hoc direct header parsing.

Test spoofing forwarded headers in staging to confirm clients cannot control the values the application relies on as security evidence.

## 11. TLS Re-encryption: Encrypting Proxy → Tomcat

If Nginx and Tomcat are on separate nodes or policy mandates encryption on every hop, use an HTTPS backend and **verify the backend certificate**.

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;

    location / {
        proxy_pass https://tomcat.internal.example:8443;

        proxy_ssl_server_name on;
        proxy_ssl_name tomcat.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

        proxy_set_header Host              app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

Tomcat needs a matching HTTPS Connector on `8443`, a certificate valid for the hostname `tomcat.internal.example`, and the proxy must trust the CA that issued it. For backend certificates issued by a private CA, add that CA to the proxy's trust store rather than disabling verification.

**Do not use `proxy_ssl_verify off` in production just to bypass trust errors.** The connection remains encrypted, but the proxy fails to authenticate the right backend, weakening protection against man-in-the-middle attacks.

TLS #1 (browser → Nginx) and TLS #2 (Nginx → Tomcat) are two separate sessions: each hop can have different certificates, ciphers, and authentication policies.

## 12. Passthrough Is Not Re-encryption

In **TLS passthrough**, a Layer 4 proxy forwards TLS bytes without decrypting HTTP. Tomcat performs the TLS handshake with the client, can verify client certificates directly, and holds the public private key.

In **re-encryption**, the proxy terminates client TLS and opens a new TLS connection to Tomcat. The proxy sees the HTTP request to route by path, apply a WAF, or rate-limit requests.

Practical differences:

- Passthrough cannot read the `JSESSIONID` cookie or route based on HTTP paths at an L4 proxy.
- Re-encryption lets the proxy inspect HTTP, but requires managing two trust boundaries.
- Passthrough does not preserve the original TCP IP by default: Tomcat may only see the proxy address. Some LBs support PROXY protocol, which requires Connector support and synchronized configuration.
- With multiple domains/ports, passthrough can rely on SNI when the LB supports it; do not treat this as proof that the proxy decrypted HTTP.

## 13. The `JSESSIONID` Cookie When TLS Terminates at the Proxy

`JSESSIONID` is the identifier Tomcat uses to look up an `HttpSession`. The browser does not send the entire session data in the cookie. A `Secure` cookie is only sent by the browser over an HTTPS channel in accordance with user-agent policy.

When Nginx terminates TLS and forwards HTTP to Tomcat:

- The browser can send the `Secure` cookie over the HTTPS connection to Nginx.
- Nginx forwards the `Cookie` header to Tomcat according to policy.
- Tomcat must properly recognize the external HTTPS scheme to generate redirects and cookies.
- `HttpOnly` and `SameSite` still need to be configured and verified in the browser.
- `Path`/`Domain` must match the public URL, especially if the proxy alters the prefix.
- Logout must invalidate the session on the server, not merely delete the browser cookie.

Example `WEB-INF/web.xml` for an application exposed only over HTTPS:

```xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

Cookie configuration protects how the browser transmits the token; **it does not encrypt the backend HTTP segment**. The `SameSite` attribute can be configured via Tomcat's `CookieProcessor` or corresponding API/framework depending on the version—do not assume the same property exists across all Tomcat versions.

## 14. HTTP → HTTPS Redirects and HSTS

When a reverse proxy acts as the public HTTPS endpoint, HTTP redirects can be handled at the proxy:

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 301 https://app.example.com$request_uri;
}
```

Do not let the proxy and Tomcat bounce redirects back and forth due to mismatched scheme perception; if the original request was HTTPS but Tomcat sees an HTTP backend, the app might emit `Location: http://...` and the proxy redirects it back to HTTPS.

**HSTS** instructs browsers to remember to access the site only over HTTPS after receiving the header on a valid HTTPS response. Example:

```nginx
add_header Strict-Transport-Security "max-age=31536000" always;
```

Be cautious before enabling `includeSubDomains` or `preload`, as it affects multiple hostnames and a cached browser policy cannot be cleared immediately. HSTS does not replace a valid certificate and does not protect the proxy–Tomcat HTTP link.

If Tomcat terminates TLS directly, HSTS can be set by the application or an appropriate Filter/Valve. Avoid having two layers emit conflicting HSTS headers.

## 15. Client IP and Logs Through a Proxy

On the backend connection, `request.getRemoteAddr()` may be the proxy IP. If the application uses it for rate limiting, auditing, or network-based authorization, check whether the container has `RemoteIpValve` applied.

```text
Client 198.51.100.50
  -> CDN 192.0.2.20
  -> Nginx 10.0.0.10
  -> Tomcat 10.0.0.15

Tomcat's TCP peer: 10.0.0.10
Desired Client IP: 198.51.100.50
```

Do not naively grab the first element of `X-Forwarded-For` if clients can inject headers. Design a trusted proxy chain and test for IP spoofing.

Proxy access logs and Tomcat's `AccessLogValve` observe different stages. Use a correlation/request ID across hops, log the verified client IP, and never log full `Cookie` values, tokens, passwords, or private keys.

## 16. mTLS: Where Is the Client Certificate Verified?

**Mutual TLS** requires the client to hold a valid certificate verified by the server. Determine **which server** inspects the certificate:

- **TLS/mTLS at Tomcat:** Tomcat can directly authenticate the TLS peer client's certificate and expose certificate details via the appropriate Servlet/container mechanism.
- **TLS/mTLS at the proxy:** Nginx/LB authenticates the browser's certificate. Over an HTTP backend connection, Tomcat does not natively see the browser's certificate at the TLS layer.
- **TLS re-encryption with backend mTLS:** Tomcat can verify the **proxy's** client certificate on TLS #2. That certificate is not automatically the browser's certificate from TLS #1.

If mTLS client identity must be passed from the proxy to the application, there must be a secure identity-forwarding contract, with the proxy stripping forged headers, restricted backend networking, and a clear validation policy. **Never treat an `X-Client-Cert` header sent by an arbitrary client as proof of mTLS.**

## 17. SNI, HTTP/2, and WebSocket

**SNI (Server Name Indication)** allows a TLS endpoint to select a certificate based on the hostname the client announces during the handshake. Both Tomcat and reverse proxies support per-host certificate configuration depending on version; verify the actual certificate returned for each hostname.

**HTTP/2** over HTTPS typically uses ALPN to negotiate the protocol. When TLS terminates at Nginx, the browser can speak HTTP/2 to Nginx while the proxy speaks HTTP/1.1 to Tomcat. Each hop can use a different protocol without the Servlet necessarily knowing the prior hop's details.

If TLS terminates at Tomcat and you want HTTP/2, you need an appropriate Connector/`UpgradeProtocol` and TLS/JDK support—not just changing `scheme`.

**WebSocket** usually requires the proxy to forward `Upgrade`/`Connection` headers and set appropriate timeouts in HTTP/1.1 mode. TLS termination does not automatically configure WebSocket or all streaming types. Test `wss://`, SSE, and long-lived requests on the real topology.

## 18. Securing the Internal HTTP Segment When the Proxy Offloads TLS

If you choose an HTTP backend, maintain clear trust boundaries:

1. Use loopback if the proxy is on the same host; if on separate hosts, use private addresses with firewalls/NetworkPolicies.
2. Do not expose Tomcat's HTTP port to the Internet where clients could bypass the proxy.
3. Only allow approved proxies to connect to the backend Connector.
4. Have the proxy strip/overwrite client-supplied forwarded headers.
5. Evaluate the sensitivity of cookies, credentials, and request bodies since they appear as plaintext HTTP on the backend segment.
6. Never assume an "internal network" is always safe, especially in multi-tenant environments or across network zones.
7. If data confidentiality is required across every hop, implement re-encryption or passthrough according to your threat model.

An HTTPS URL in the browser **does not prove** the entire internal path is encrypted.

## 19. Performance and Operational Cost

| Factor | TLS at Tomcat | TLS at Reverse Proxy |
|---|---|---|
| TLS CPU | Handled by Tomcat's JVM/TLS implementation | Centralized at proxy/LB |
| Certificate management | Per Connector/instance | Centralized at edge; backend TLS if re-encrypting |
| Connection reuse | Clients connect directly to Tomcat | Proxy can maintain a backend connection pool |
| Routing/WAF | Requires an extra layer for edge L7 policies | Can be deployed at the proxy |
| Public HTTP/2 | Supported by Tomcat when configured properly | Proxy handles public HTTP/2 |
| Latency | Fewer hops if no proxy | May add hops, buffering, or queuing |
| Backend encryption | No proxy hop | Depends on HTTP backend vs HTTPS re-encryption |

There is no rule that "proxy TLS is always faster." Results depend on TLS handshake rate, session resumption, keep-alive, cryptographic algorithms, HTTP/2, request size, proxy buffering, and CPU/JVM tuning.

Benchmark on the real topology measuring p50/p95/p99 latency, throughput, CPU, handshake failures, TLS handshake rate, connection count, wait time, upstream errors, and GC. When the proxy becomes the new bottleneck, reducing Tomcat CPU does not mean the overall system is faster.

## 20. Certificate Management and Zero-Downtime Rotation

**TLS at Tomcat:** every HTTPS-serving instance needs certificates/private keys and a controlled replacement process. Know whether your Tomcat version/Connector supports reloading certificates via the active mechanism or requires restarting the Connector/instance.

**TLS at the reverse proxy:** public certificates reside on the proxy; HTTP Tomcat backends do not need public certificates. With re-encryption, backend certificates and CAs must be managed separately.

Checklist:

- Certificate is unexpired, SAN matches hostname, and chain is complete.
- Private key resides in a secret store or least-privilege file.
- Keys/passwords are never committed to Git or logged.
- Expiration alerts are configured and auto-renewal is tested.
- Distribution to all nodes is automated and the served certificate is verified on the **live port**.
- Rollback procedure is ready and bad configuration updates are not pushed to the entire fleet at once.

Replacing certificate files on disk does not guarantee the Connector is actively serving the new version; verify the TLS handshake on every endpoint.

## 21. Verifying with `curl` and `openssl`

```bash
# Check TLS and HTTP headers via the public endpoint.
curl -Iv https://app.example.com/

# Inspect the certificate chain and SNI at the public endpoint.
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -showcerts </dev/null

# If Tomcat listens directly for TLS on 8443.
openssl s_client \
  -connect tomcat.internal.example:8443 \
  -servername tomcat.internal.example \
  -showcerts </dev/null
```

Check certificate SANs, issuer/chain, expiration, protocol, cipher, and verification status. Basic `openssl s_client` **does not replace full hostname verification**; depending on the OpenSSL version, pass hostname and CA verification flags. `curl` without disabling verification is a useful client-side check.

Never use `curl -k` as TLS acceptance criteria or set `proxy_ssl_verify off` to work around trust errors. Those approaches strip away server identity verification.

## 22. Checking Request Metadata in a Servlet

In staging, you can create a Servlet solely to inspect the scheme and address behind a proxy:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/request-info")
public class RequestInfoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("host=" + request.getServerName());
        response.getWriter().println("port=" + request.getServerPort());
        response.getWriter().println("remoteAddr=" + request.getRemoteAddr());
    }
}
```

When a browser goes through a properly configured HTTPS proxy, expected values are typically `scheme=https`, `secure=true`, the public hostname, and port 443. The client address must be the IP supplied by the trusted proxy chain, **not an arbitrary IP self-reported by the client**.

Do not expose this endpoint in production or remove it after testing; connection details and infrastructure addresses can be sensitive. On Tomcat 9/older Servlet APIs, the corresponding namespace is `javax.servlet.*` instead of `jakarta.servlet.*`.

## 23. Troubleshooting: Common Issues

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Browser reports invalid certificate | Expired cert, SAN mismatch, missing intermediate CA | Certificate at the **public TLS endpoint** and SNI |
| HTTPS handshake fails | Wrong port/Connector/TLS version/cipher or JDK | TLS logs, listener, and `openssl s_client` |
| Tomcat sees `http` behind an HTTPS proxy | Missing proxy headers or misconfigured `RemoteIpValve` | `X-Forwarded-Proto`, trusted proxies |
| HTTP ↔ HTTPS redirect loop | Proxy and app disagree on scheme | `Location` header per hop, `isSecure()` |
| Redirect leaks `:8080`/internal hostname | Incorrect host/port metadata | `proxyName`, forwarded headers, absolute URLs |
| `JSESSIONID` lacks `Secure` | Session cookie settings or wrong TLS awareness | `web.xml`, Servlet config, actual response |
| Browser does not send cookie back | Wrong cookie Path/Domain/SameSite/Secure | Browser DevTools and public URL |
| Every client has the same IP in Tomcat logs | `getRemoteAddr()` returns proxy IP | `RemoteIpValve`/`AccessLogValve` and proxy trust |
| Rate limit bypassed via headers | Trusting forged `X-Forwarded-For` | Strip headers and restrict source IPs |
| Proxy returns 502 with HTTPS upstream | Wrong backend cert/CA/SAN/handshake | Proxy error log, `proxy_ssl_name`, and upstream cert |
| OAuth/OIDC callback mismatch | Scheme/host/port differs from public URL | Forwarded metadata, redirect URI |
| WebSocket fails to connect | Proxy missing Upgrade/timeout or upstream policy | WebSocket config, logs, and timeouts |
| Cert file updated but clients see old cert | Not reloaded or multiple endpoints/nodes | Connect to each node, inspect live served cert |
| Security audit flags plaintext backend | TLS only at proxy, HTTP backend | Network topology and re-encryption |

Diagram the chain **client → edge → proxy/LB → Connector → Context**, marking exactly where TLS terminates, where certificates live, and where headers/ports/IPs are transformed. Do not blame Tomcat for every HTTPS error if the public certificate sits on the proxy.

## 24. Process for Selecting a Production Topology

### Step 1: Gather Constraints

- How many domains, applications, and Tomcat instances exist?
- Is there a need for path/host routing, WAF, caching, or rate limiting?
- Is the backend path inside a trusted internal network or crossing network zones?
- Are there mTLS, end-to-end encryption, or compliance requirements?
- Who manages certificates, private keys, and expiration alerts?
- Are WebSocket, HTTP/2, large uploads, SSE, or OAuth callbacks used?

### Step 2: Choose the Model

- **Tomcat direct TLS:** few components, certificates managed on Tomcat, client TLS must reach the container.
- **Proxy TLS → HTTP:** want routing/centralized certificates, backend sits within an acceptable trust boundary.
- **Proxy TLS → HTTPS:** want L7 features at the edge while also encrypting and authenticating the backend.
- **Passthrough:** want direct TLS/mTLS at Tomcat without needing the proxy to read HTTP.

### Step 3: Set Protective Boundaries

Restrict Connectors, configure certificates/CAs, sanitize forwarded headers, define trusted proxy lists, and lock down private key permissions. Prevent clients from bypassing the edge when all requests must traverse edge policies.

### Step 4: Test End-to-End

Verify the TLS handshake, chain, scheme, host, port, IP, `JSESSIONID`, redirects, OIDC callbacks, WebSocket, and HTTP/2 if used. Test requests with spoofed `X-Forwarded-Proto`/`X-Forwarded-For`.

### Step 5: Monitor and Prepare Rollback

Set up logs/metrics at both the proxy and Tomcat, alert on certificate expiry, handshake errors, 502/503/504 responses, latency, connection pools, TLS renewal failures, and session loss. Maintain a rollback procedure for both proxy configs and Tomcat Connectors.

## 25. Lab: Comparing Tomcat Direct TLS and Nginx Offloading

1. Prepare a staging Tomcat instance with an `/internal/request-info` Servlet as shown, protected by a test network.
2. Configure a Tomcat HTTPS Connector on `8443` with a valid test certificate for the lab hostname.
3. Run `curl -Iv` against Tomcat; confirm the certificate, `scheme=https`, and `secure=true`.
4. Enable Nginx HTTPS on `443`, proxying to Tomcat HTTP `8080` over loopback.
5. Before handling forwarded metadata in Tomcat, observe `scheme`/`remoteAddr` and note the difference from the public URL.
6. Add Nginx forwarded headers and `RemoteIpValve` restricted to loopback; verify scheme/host/port/IP are normalized.
7. Attempt to spoof forwarded headers from the client; verify the proxy prevents client headers from dictating what Tomcat trusts.
8. Configure a test endpoint that actually creates a session and verify `Set-Cookie` has appropriate `Secure`/`HttpOnly`/SameSite attributes.
9. If testing an HTTPS backend lab, enable Nginx `proxy_ssl_verify on` with the backend CA/hostname; confirm it fails when the backend certificate is invalid.
10. Test redirects, long requests, and WebSocket if used by the app; then remove diagnostic endpoints and test certificates that are no longer needed.

Do not run this lab on production with real user data, do not use production certificates/keys as test material, and do not leave diagnostic endpoints publicly exposed.

## 26. Production Checklist

- Architecture diagram accurately shows whether TLS terminates at Tomcat, the proxy, both hops, or uses passthrough.
- `scheme="https"`/`secure="true"` is not confused with encryption on an HTTP Connector.
- Certificates and chains match hostnames/SANs; private keys are protected.
- TLS versions/ciphers meet policy and are compatible with the JDK/SSL implementation.
- Certificate rotation checks every endpoint/node to verify it is actively serving the new cert.
- Backend HTTP Connectors are reachable only from approved networks/proxies.
- Internal HTTP segments are evaluated against the threat model; enable backend TLS if further protection is needed.
- HTTPS backend proxies **verify CA/hostname**, without disabling verification.
- Forwarded headers are stripped/overwritten; `RemoteIpValve` trusts only the intended proxies.
- `getScheme()`, `isSecure()`, `serverName`/`serverPort`, and remote IP reflect the public request.
- `JSESSIONID` cookies have `Secure`/`HttpOnly` and appropriate `SameSite`/Path/Domain settings.
- Redirects and HSTS do not cause loops or leak internal ports/hostnames.
- mTLS is authenticated at the proper TLS endpoint without trusting spoofed client headers.
- Logs/traces distinguish hops and never record raw cookies/tokens/secrets.
- WebSocket, HTTP/2, large requests, timeouts, and error scenarios are tested if applicable.
- Performance/handshake failure monitoring and rollback plans are in place.

## 27. Self-Check Questions

1. What is TLS termination, and why does HTTPS to a proxy not automatically encrypt the proxy–Tomcat hop?
2. Distinguish between TLS offloading, re-encryption, and passthrough.
3. What does Tomcat need configured to terminate TLS directly?
4. Why does changing only `scheme="https"` on an HTTP Connector not create HTTPS?
5. Why can a Servlet see `getScheme()=http` when the browser is using HTTPS?
6. What does `RemoteIpValve` do, and why must `internalProxies` be restricted?
7. Why must `X-Forwarded-Proto` from clients never be trusted blindly?
8. In re-encryption, how does turning `proxy_ssl_verify` off weaken security?
9. How does verifying a client certificate at the proxy differ from backend mTLS?
10. Under what conditions will a browser send a `JSESSIONID` cookie marked `Secure`?
11. Why do redirect loops occur when the scheme is misinterpreted between proxy and Tomcat?
12. What does HSTS do, and why does `includeSubDomains` require caution?
13. When a new certificate file is copied to disk but clients still see the old cert, what should you check?
14. When would you choose Tomcat direct TLS over TLS at a reverse proxy?

## 28. Conclusion

TLS can terminate at the **Tomcat HTTPS Connector**, at a **reverse proxy** forwarding HTTP to Tomcat, at a proxy that establishes **new TLS to Tomcat**, or pass through a Layer 4 proxy to the backend. Each option carries its own security boundaries, certificate placement, and operational responsibilities. With TLS offloading, the hard part is not just configuring certificates on the proxy, but also protecting the backend, handling trusted forwarded headers, supplying accurate scheme/IP metadata to Servlets, and ensuring cookies, redirects, and logins behave properly. When encryption is required across proxy–Tomcat, use backend TLS **with certificate verification**. Only by verifying the entire request path, managing certificates rigorously, and monitoring every hop will HTTPS operate safely and reliably in production.
