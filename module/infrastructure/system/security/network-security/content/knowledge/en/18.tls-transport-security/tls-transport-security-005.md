# SNI and Virtual Host Selection in TLS

## Learning Objectives

After this lesson, you can:

1. Explain where **Server Name Indication (SNI)** sits in the TLS handshake, what information it conveys, and what it **does not** authenticate or guarantee.
2. Distinguish **URL domain name, DNS resolution, SNI, certificate SAN, HTTP `Host`/HTTP/2 `:authority`, and virtual host**, without conflating one field with another.
3. Describe how **one IP:port serves multiple HTTPS websites** via virtual hosting, TLS/certificate selection by SNI, and application selection by HTTP authority.
4. Design behavior for **default virtual hosts, clients missing SNI, mismatched names, HTTP/2 connection coalescing, HTTP/3/QUIC**, and wildcard/multi-SAN certificates across services.
5. Distinguish **TLS termination**, **TLS passthrough**, **TLS re-encryption**, and limits of SNI-based routing, especially with **Encrypted ClientHello (ECH)**.
6. Recognize risks such as **domain fronting, Host-header confusion, faulty backend certificate verification, missing IPv6 listeners, context-poor logs**, and flawed identity-based authorization.
7. Execute controlled tests using **OpenSSL and curl in a lab**, interpret certificate and SNI/authority mismatch results, and build a safe acceptance matrix.

## 1. Problem Statement: Multiple Websites, One IP Address

Suppose a reverse proxy serves:

- `app-a.lab.example.test` — application A portal.
- `app-b.lab.example.test` — application B portal.
- `admin.lab.example.test` — high-protection administrative app.

All three names resolve to **a single IP address** and the same **TCP/443** port. Before receiving any HTTP request, the server must run the **TLS handshake**. How does the gateway know **which name's TLS certificate** to send to the client?

**SNI** lets the client declare the **DNS name of the server it wishes to reach** inside TLS `ClientHello`. The server can use this value to select the **TLS virtual host**, certificate, TLS policy, or appropriate backend **before** receiving the encrypted HTTP request.

Once the TLS handshake completes, the HTTP request may contain:

- HTTP/1.1: the `Host: app-a.lab.example.test` field.
- HTTP/2 and HTTP/3: the `:authority` pseudo-header (representing the request's authority).

These two steps serve **two layers**: SNI helps pick the TLS context; HTTP authority helps pick the application resource/virtual host. They usually **match in normal browser requests**, yet are not guaranteed to match by protocol mechanics.

### 1.1. Overview Diagram

```mermaid
flowchart LR
    U["Browser\\nURL app-a.lab.example.test"] --> D["DNS resolution"]
    D --> C["Connect to IP:443"]
    C --> H["TLS ClientHello\\nSNI = app-a.lab.example.test"]
    H --> T["TLS terminator\\nselects TLS context + certificate"]
    T --> V["Verify certificate\\nSAN matches URL name"]
    V --> Q["Encrypted HTTP request\\nHost / :authority"]
    Q --> R["HTTP virtual host / route"]
    R --> A["Application A"]
    R --> B["Application B"]
```

Simplified diagram: **certificate verification is performed by the client during the TLS handshake**, rather than the server proving its identity merely because SNI is present. Application routing can occur on the same terminator or a separate proxy/backend.

### 1.2. Why Does This Topic Belong in Network Security?

In the `SECURITY_NETWORK_SECURITY` module, SNI and virtual hosting intersect with:

- **Firewalls/segmentation:** separating HTTPS entry points from target application access controls.
- **IDS/IPS/NDR:** SNI can serve as partial metadata for detection, yet must not be treated as a trusted authentication source.
- **DNS security:** resolved domains may map to different service IP pools; SNI does not replace DNS integrity.
- **VPN/ZTNA:** gateways may route by application name, yet still require user/device authorization.
- **Cloud security:** load balancers, ingress controllers, CDNs, and edge gateways often manage certificates across multiple tenants.
- **Threat modeling:** name/certificate/virtual host mapping bugs can cause cross-tenant routing or expose administrative applications.

> **Principle:** SNI is a **client-supplied domain hint in TLS ClientHello**, not proof that the client is authorized for the virtual host, not a user identity, and insufficient to determine the HTTP URL/path.

## 2. Terminology and Layers to Keep Separate

| Concept | Layer/Step? | What Is It For? | What Does It Not Prove? |
|---|---|---|---|
| **FQDN** | DNS/application name | Identifies target server name | Unique IP or safe service |
| **DNS A/AAAA** | DNS | Resolves name to IPv4/IPv6 | That the server at that IP is authorized for the name |
| **Socket IP:port** | L3/L4 | Identifies transport destination | Final virtual host name |
| **TLS SNI** | TLS ClientHello | Hints server name to pick TLS context/route | Authenticated user or matching HTTP Host |
| **Certificate SAN** | X.509 certificate | Lists names/addresses the certificate is issued to authenticate | That the website's content is safe |
| **Trust chain** | PKI verification | Verifies certificate chain, trusting CA per policy | That the server or app isn't compromised |
| **ALPN** | TLS handshake | Negotiates application protocol like `h2` or `http/1.1` | Domain identity or access rights |
| **HTTP Host** | HTTP/1.1 | Specifies request authority | That server sent a Host-matching certificate |
| **HTTP :authority** | HTTP/2, HTTP/3 | HTTP-layer authority | That SNI necessarily equals authority |
| **Virtual host** | Web server/proxy | Selects site/backend/config by name, address, or rule | That segmentation or authorization is sound |
| **Default server** | TLS/server config | Behavior when name is missing/unmatched | Inherently safe unless config is inspected |
| **mTLS client certificate** | Mutual TLS auth | Authenticates client via PKI | That full application permissions are determined |

**Name identity is not user or device identity.** SNI and HTTP authority are typically **client-supplied**; never use them in place of MFA, OAuth/OIDC, mTLS identity, firewalls, or application-side authorization.

## 3. TLS Handshake and Where SNI Fits

### 3.1. Simplified TLS 1.3 Sequence

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server / Edge
    C->>S: ClientHello (SNI, supported versions, key share, ALPN...)
    Note over S: Select TLS context and certificate based on config/SNI
    S-->>C: ServerHello
    S-->>C: EncryptedExtensions (selected ALPN if any)
    S-->>C: Certificate + CertificateVerify
    S-->>C: Finished
    Note over C: Verify chain, server name, and handshake
    C->>S: Finished
    C->>S: Application Data (HTTPS request)
    S-->>C: Application Data (HTTPS response)
```

The diagram omits options, conditional ordering, and client authentication details. In **TLS 1.3**, most messages after ServerHello are encrypted; normally **ClientHello/SNI still appears in passive packet captures without ECH**. TLS 1.3 **does not automatically encrypt SNI by default**.

The server typically must pick TLS parameters/certificates based on information inside or inferred from ClientHello. The SNI name can influence certificate selection and certain TLS policies, yet **grants no application permissions**.

### 3.2. How Do TLS 1.2 and TLS 1.3 Differ Regarding SNI?

| Point | TLS 1.2 | TLS 1.3 |
|---|---|---|
| SNI extension | In ClientHello when sent by client | In ClientHello when sent by client; ECH can protect inner target name |
| Selecting cert via SNI | Yes | Yes |
| Handshake cert protection | Certificate sent unencrypted in typical TLS 1.2 handshake | Handshake certificate encrypted after handshake keys are derived |
| Forward secrecy | Depends on key exchange/config | Standard handshake uses forward-secret key derivation; resumption has specific traits |
| ALPN | Can be used | Can be used |
| HTTP Host | Only present after HTTP begins | Only present after HTTP begins |

**Do not encourage legacy/weak TLS 1.2 configs just to observe SNI clearly in a lab.** In deployments, prioritize protocol versions and ciphers meeting current organizational security standards; TLS 1.3 is preferred where compatible.

### 3.3. SNI `host_name` Is a DNS Name, Not an IP Literal

In RFC 6066, the `host_name` field of SNI is a DNS server name; **IPv4/IPv6 literal addresses are not represented as an SNI HostName**. Thus when a client visits `https://192.0.2.10/`, it may **omit SNI** even though a TLS connection still establishes.

If HTTPS uses a URL with an IP literal, the certificate still requires a **valid IP address SAN** for the client to verify the target IP. A certificate with only a DNS SAN `app.example.test` is not automatically valid for an IP URL.

**Do not use HTTP Host to “fix” certificate verification lacking SNI.** Certificates are verified during the handshake before the client sends the HTTP request.

## 4. From SNI to TLS Virtual Host

### 4.1. One Socket, Multiple Names

A server can receive connections on one address and select among configurations:

```text
Inbound: 192.0.2.10:443

TLS ClientHello SNI = app-a.lab.example.test
  -> TLS context A
  -> certificate SAN: app-a.lab.example.test

TLS ClientHello SNI = app-b.lab.example.test
  -> TLS context B
  -> certificate SAN: app-b.lab.example.test

TLS ClientHello missing SNI or unmatched
  -> default TLS context / reject handshake
```

How a server determines defaults and matching precedence depends on implementation, listener config, IP family, exact/wildcard/regex names, and product version.

### 4.2. A TLS Virtual Host Is Not Necessarily an HTTP Virtual Host

A web server can separate:

- **TLS selection:** choosing certificate and TLS parameters before HTTP appears.
- **HTTP routing:** choosing website/application via `Host`, `:authority`, path, method, and rules.
- **Application authorization:** checking user, session, role, scope, and resource access.
- **Backend identity:** when a proxy connects upstream over TLS, verifying the upstream name/certificate separately.

If these layers fall out of sync, requests can reach the **wrong backend**, clients can receive the **wrong certificate**, or one tenant can impact another.

### 4.3. Default Virtual Host and Unknown SNI

When a client omits SNI or sends an unlisted SNI, the server can:

1. Serve the listener's **default certificate/site**.
2. **Reject the TLS handshake** via ingress policy.
3. Serve a shared certificate covering valid managed names.
4. Depending on the product, pick a default backend and continue HTTP processing.

By default, **never route unknown SNI to an administrative portal or an arbitrary tenant**. Prefer default deny/reject for sensitive environments, log enough detail for investigation, and maintain a controlled migration path for legitimate legacy clients lacking SNI if truly required.

## 5. SNI and HTTP `Host`/`:authority`: Two Names, Different Roles

### 5.1. Typical Client

When a browser opens:

```text
https://app-a.lab.example.test/dashboard
```

In a common direct HTTPS flow:

- Client resolves `app-a.lab.example.test` to an IP address.
- TLS ClientHello sends `SNI = app-a.lab.example.test`.
- Server picks matching certificate; client validates SAN against URL hostname.
- HTTP/1.1 sends `Host: app-a.lab.example.test`, or HTTP/2/3 sends `:authority=app-a.lab.example.test`.
- HTTP router picks the application path and checks authorization.

**The URL path `/dashboard` is not inside SNI.** A device seeing only SNI does not know which path the user requested, does not know cookies/sessions, and cannot infer encrypted HTTP payloads.

### 5.2. When SNI Differs from HTTP Authority

A client or proxy can produce a situation like:

```text
TLS SNI:     app-a.lab.example.test
HTTP Host:   admin.lab.example.test
Socket:      192.0.2.10:443
```

These are **two distinct fields**. If `app-a`'s certificate is trusted by the client, the TLS layer can finish cleanly, yet the HTTP router may read authority `admin` and forward the request to an unintended backend if bindings are missing.

Multi-tenant systems needing isolation should enforce **clear authority/origin policies** at the HTTP termination point—for example, rejecting authorities not served under the active connection/context. Never assume SNI presence prevents the HTTP layer from routing elsewhere.

### 5.3. Domain Fronting and Host Confusion

**Domain fronting** is a pattern using different names on the TLS surface and HTTP authority to mask or steer destinations behind intermediate infrastructure. Some CDN/proxy architectures used to permit this behavior; many services now enforce policies rejecting or restricting it.

Defensively:

- Enforce **authority allowlists** per ingress/app/tenant.
- Bind SNI and HTTP authority to permitted origin sets per context rather than naive string matching.
- Ensure backends do not trust **Host/X-Forwarded-Host/Forwarded** headers not validated/overwritten by the reverse proxy.
- Inspect paths across proxies, CDNs, HTTP/2/3, and systems supporting **connection coalescing**.
- Log errors/mismatches per policy while avoiding sensitive data leaks or log flooding.

**Note:** SNI differing from authority **is not always an attack**; in HTTP/2, a single TLS connection can conditionally be reused for multiple origins deemed eligible by the client. Thus a rule “SNI must always equal :authority” is only safe when **those legitimate cases have been ruled out or intentionally disabled**.

## 6. HTTP/2 Connection Coalescing and 421 Misdirected Request

### 6.1. Why Can One TLS Connection Serve Multiple Origins?

HTTP/2 includes **connection reuse/coalescing** when authority, certificate, endpoint, and protocol criteria are satisfied. For example, if one certificate holds SANs for both `app-a` and `app-b`, a client can reuse the established connection instead of opening a fresh TLS connection per origin when conditions hold.

In that case:

```text
TLS connection established with:
  SNI = app-a.lab.example.test
  certificate SAN = [app-a.lab.example.test, app-b.lab.example.test]

HTTP/2 stream #1:
  :authority = app-a.lab.example.test

HTTP/2 stream #3:
  :authority = app-b.lab.example.test
```

This model **does not automatically permit every server/backend** to accept the second stream. The server must actually be authorized/configured to serve the corresponding origin. Never rely solely on “the certificate has the SAN” to decide every app request is allowed.

### 6.2. When to Return HTTP 421?

**421 Misdirected Request** lets a server signal that a request arrived on a connection unsuitable for answering that origin. For multi-tenant infrastructure, 421 can be an appropriate response when the connection/context is not permitted to serve the requested authority.

Not every mismatch must return 421; policy can reject requests in ways appropriate to the product and architecture. What matters is:

- Never silently route a misdirected request to another tenant.
- Never introduce authorization bypasses.
- Avoid proxy retry loops or repeated client coalescing attempts.
- Maintain clear logs/mappings so analysts distinguish misconfiguration from suspicious behavior.

### 6.3. Do Not Overlook HTTP/3

HTTP/3 runs over **QUIC**, integrating TLS 1.3 into QUIC's transport mechanisms. SNI/certificate/authority concepts still apply, **but it is not conventional TLS records over TCP/443**.

Hence a middlebox inspecting only **TCP ClientHello** cannot be assumed to possess equivalent visibility or routing over **UDP/443 QUIC** traffic. Gateways/edges must support QUIC/HTTP/3 and enforce authority policies where HTTP is legitimately decrypted.

## 7. SNI and ALPN Are Not the Same Thing

**ALPN (Application-Layer Protocol Negotiation)** lets client/server negotiate which application protocol runs atop the TLS connection, e.g., `http/1.1` or `h2`; with QUIC/HTTP/3, an ALPN identifier such as `h3` applies.

| Property | SNI | ALPN |
|---|---|---|
| Answers | “Which server name is targeted?” | “Which application protocol runs on this connection?” |
| In ClientHello | May carry `server_name` | May carry list of supported protocols |
| Effect | Selects TLS context/certificate/virtual server | Selects how application bytes are parsed |
| Proof of identity | No | No |
| Replaces HTTP Host? | No | No |
| Under ECH | Inner SNI can be protected | Inner ClientHello info can be protected depending on ECH |

One domain can serve HTTP/1.1 and HTTP/2 on the same TLS listener. **ALPN picks the protocol**, after which the HTTP layer must still validate authority, path, and authorization.

**Never infer “ALPN = h2” means requests definitely hit application A**; a single HTTP/2 connection can carry streams with different authorities under protocol rules.

## 8. How Are TLS Certificates Selected and Verified?

### 8.1. Server Selects the Certificate; Client Verifies Identity

Typical process:

1. Client sends ClientHello with SNI when supported.
2. Server picks the certificate chain/key of the matching TLS context.
3. Server proves private key possession during the handshake.
4. Client validates **certificate chain to trust anchor**, validity period, algorithms, usage purpose, and expected endpoint name.
5. Client sends HTTP traffic only after verification passes per its policy.

**SNI is not a certificate.** A server can return a certificate with the wrong name; standard clients must raise a name-mismatch error rather than treating the sent SNI as proof of trust.

### 8.2. Subject Alternative Name (SAN)

Modern HTTPS clients verify names against **SAN**, rather than relying on Common Name (CN) as the primary method.

Examples:

```text
Certificate A:
  DNS SAN: app-a.lab.example.test

Certificate B:
  DNS SAN: app-b.lab.example.test
           admin.lab.example.test

Wildcard certificate:
  DNS SAN: *.lab.example.test
```

A `*.lab.example.test` certificate typically covers **a single subdomain label** like `app-a.lab.example.test`, **not automatically covering** `deep.api.lab.example.test` or the zone apex `lab.example.test`. Check client matching standards rather than manually expanding wildcards.

**A certificate can hold multiple SANs**, yet bundling sensitive apps and public apps under one private key warrants weighing blast radius, rotation, key protection, and ownership.

### 8.3. Issuance and Rotation

In multi-vhost environments:

- Maintain an inventory of **FQDN → owner → TLS listener → certificate ID → backend**.
- Govern ACME/CA enrollment so certificates aren't issued outside managed scope.
- Store private keys within proper zones/permissions; limit cross-tenant sharing.
- Monitor expiry, chain validity, EKU, and trust.
- During rotation, test **all SNI names** across IPv4/IPv6 and every edge node.
- For CDNs/cloud gateways, verify certificates deployed **consistently across required PoPs/regions**.
- Check session resumption/connection reuse when names, certificates, or policies change.

**An expired cert** does not make DNS fail; the TLS handshake or client verification will fail. Never fix it by disabling hostname verification or marking `insecure` on clients.

### 8.4. Wildcards Do Not Fix Missing Authorization

A wildcard certificate for `*.lab.example.test` lets multiple origins pass TLS verification, **but does not mean a user is allowed into `admin.lab.example.test`**. Application auth, network policy, access gateways, and proper host/authority routing are still required.

## 9. TLS Termination, Passthrough, and Re-Encryption

### 9.1. TLS Termination at the Edge

```text
Client -- TLS --> [Reverse proxy / WAF / Load balancer] -- HTTP/TLS --> Backend
                    |
               SNI cert selection
               HTTP Host/:authority routing
               WAF/auth/rate policy when configured
```

When TLS terminates at the edge, the proxy sees HTTP metadata and enforces routing, WAF rules, rate limits, or authentication. If the proxy connects to the backend over **cleartext HTTP**, internal hop traffic is unencrypted by TLS; decide based on risk and trust zones.

If using TLS to the backend, **protect and verify TLS on the upstream connection** rather than assuming the client-facing connection secures the entire path.

### 9.2. TLS Passthrough

```text
Client -- TLS intact --> [TCP/TLS-aware load balancer] --> Backend TLS Server
                         |
                   Can classify via ClientHello SNI
                   when visible and parser supports it
```

In passthrough, the entry point does not decrypt HTTP. It usually can rely only on transport/ClientHello signals it can read, such as destination address/port or SNI **if visible**.

Consequences:

- Cannot inspect HTTP `Host`, `:authority`, or path while traffic stays encrypted.
- Cannot enforce genuine WAF/path-based rules at the passthrough layer via SNI alone.
- Must handle clients **omitting SNI** and unknown names.
- Must account for **ECH**: inner SNI can be concealed, so routing on cleartext SNI is no longer straightforward.
- TCP/443 inspection does not cover QUIC/HTTP/3 by default.
- If distinct hostnames share the same outer ECH public name, the frontend may lack info to route individual origins prior to ECH decryption at the proper backend.

### 9.3. TLS Re-Encryption (Bridge)

```text
Client -- TLS #1 --> Edge/WAF -- TLS #2 --> Backend
                        |                       |
                 Verify client side?       Verify backend cert
                 Select HTTP route         Appropriate upstream SNI
```

The two TLS sessions are **independent**. The edge should:

- Pick backends via trusted policy, not treating client-supplied Host as the sole decision.
- **Enable backend certificate verification** with the right trust store and expected name.
- Send an **upstream SNI** suited to the backend when needed, though **SNI alone is insufficient**.
- If using mTLS to the backend, issue/authenticate service certificates per policy.
- Trust identity headers (e.g., `X-Forwarded-For`, `Forwarded`, `X-Forwarded-Client-Cert`) only when authenticated proxies overwrite them and control header-generating hops.

A setup with `proxy_pass https` but upstream verification disabled remains vulnerable on the backend hop even though the client sees an HTTPS padlock.

## 10. ECH: When SNI Is No Longer Visible as Before

### 10.1. Traditional SNI Privacy Limitations

With standard TLS **without ECH**, an on-path observer can typically see the **SNI name in ClientHello** even though the HTTPS payload is encrypted. This can reveal which website/service the client aims to visit, though not always the full URL or content.

**Encrypted ClientHello (ECH)** protects parts of ClientHello info, including the **real target server name in the inner ClientHello** when ECH is successfully negotiated under supported configurations.

### 10.2. Inner and Outer ClientHello

```text
ClientHelloOuter:
  May carry public name for the ECH gateway/provider
  Carries info needed to route/decrypt ECH by design

ClientHelloInner (ECH-protected):
  Actual target name intended to visit
  Other extensions protected per protocol

Server/backend:
  Needs ECH keys/config and appropriate handling
```

**Never treat outer SNI as the origin's real hostname.** When ECH succeeds, a middlebox seeing only ClientHelloOuter normally cannot recover the inner SNI from packet inspection alone. Whether ECH succeeds depends on client/server/edge, DNS HTTPS/SVCB/ECH records, and active policy.

### 10.3. Impact on Network Security Design

| Legacy Practice | Risk Under ECH | Architectural Approach |
|---|---|---|
| Firewall allow/deny solely by cleartext SNI | Real target name may be hidden | Identity-aware proxies, endpoint/managed resolvers, app controls |
| TCP load balancer splits backends by exposed SNI | Cannot distinguish inner origins | ECH-aware terminator/gateway or routing by valid public name |
| NDR concludes “no domain X because no SNI seen” | Blind spots, false negatives | Correlate DNS/endpoint/flows; document telemetry coverage |
| Using outer SNI to attribute specific origin visit | Outer name isn't necessarily the origin | Authorized app logs / endpoint / gateway telemetry |
| Trying to strip TLS protections to harvest metadata | Creates privacy/security risks | Enforce policies at authorized decryption or trusted sources |

**ECH does not erase all metadata.** Observers still see IPs/ports, volume, timing, packet sizes, and some public signals, yet must not infer inner hostnames from those signals without evidence.

## 11. Reverse Proxy Design with Nginx: Lab Example

This section illustrates **TLS termination** with multiple HTTPS virtual hosts. The config is an **example for an isolated lab**, not a production file to copy verbatim.

### 11.1. Prerequisites

- Lab host runs an Nginx version supporting `ssl_reject_handshake` (available in modern Nginx versions; verify your installed version).
- Two test FQDNs `app-a.lab.example.test` and `app-b.lab.example.test` map to loopback or lab IP via an appropriate test resolver/hosts file.
- Two **lab-dedicated certificate and private key pairs**, with matching SANs for each name and signed by a **lab CA** trusted by test clients.
- Private key files readable only by the appropriate account/service; never commit private keys to docs, Git, or logs.

### 11.2. Minimal Nginx HTTPS Virtual Hosts

```nginx
# LAB CONFIG: adjust certificate paths, listeners, and policies.
# Default listener: reject handshake when TLS vhost is not properly identified.
server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name _;
    ssl_reject_handshake on;
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name app-a.lab.example.test;

    ssl_certificate     /etc/nginx/lab-certs/app-a-chain.pem;
    ssl_certificate_key /etc/nginx/lab-certs/app-a-key.pem;

    # Lab intentionally DISALLOWS HTTP authority differing from SNI.
    # If deploying multi-origin HTTP/2 coalescing, redesign policy accordingly.
    if ($ssl_server_name != "app-a.lab.example.test") {
        return 421;
    }

    default_type text/plain;
    return 200 "lab-app-a\n";
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name app-b.lab.example.test;

    ssl_certificate     /etc/nginx/lab-certs/app-b-chain.pem;
    ssl_certificate_key /etc/nginx/lab-certs/app-b-key.pem;

    if ($ssl_server_name != "app-b.lab.example.test") {
        return 421;
    }

    default_type text/plain;
    return 200 "lab-app-b\n";
}
```

In this example:

1. **SNI is used during the TLS handshake** to pick the TLS vhost/certificate for `app-a` or `app-b`.
2. **Default listener** rejects handshakes missing/mismatching SNI instead of exposing an arbitrary site.
3. **HTTP routing** selects the server block from authority when Nginx processes the request.
4. The `$ssl_server_name` check in each virtual host **intentionally requires the TLS connection hostname to match the served hostname in the lab**; this is useful to forbid cross-origin routing, yet **is not a universal multi-tenant policy**. Account for HTTP/2/3 coalescing, ECH, proxy chaining, and product behavior before applying.
5. When a request violates policy, the server can return **421**. That reflects an HTTP-layer decision, distinct from a TLS handshake failure.

**Specifically:** `server_name _;` is not magic firewall syntax; the default server is selected by `default_server` on each listener. If your Nginx version lacks `ssl_reject_handshake`, use a valid default TLS context to reject cleanly post-handshake or use an appropriate edge rejection feature; never assume syntax works untested.

### 11.3. Differences When Reverse-Proxying to a Backend

A real site often uses:

```nginx
# PARTIAL CONFIG example for a location inside a verified virtual host.
location / {
    proxy_pass http://127.0.0.1:8081;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

These lines **do not by themselves protect header trust or the backend**. Production requires clear design for:

- Host/authority allowlists at the edge.
- Network policies ensuring only authorized clients reach the backend.
- Identity/forwarded headers **overwritten by the proxy with a protected trust chain**.
- When backends handle sensitive data, consider **TLS/mTLS upstream** instead of HTTP.
- Backends must enforce independent **authorization**, not just trust `Host` or proxy IP.
- Request size limits, timeouts, rate limits, logging, and WAF rules where applicable.

## 12. Upstream TLS: Backend SNI Differs from Client SNI

A real-world mistake is terminating edge TLS properly yet using the **wrong SNI or hostname verification** when opening TLS to the backend.

### 12.1. Logic Example

```text
Client:
  URL = https://app-a.lab.example.test
  SNI client -> edge = app-a.lab.example.test

Edge:
  Backend chosen by policy = backend-a.service.lab.example.test
  TLS upstream SNI = backend-a.service.lab.example.test
  Verify backend cert DNS SAN = backend-a.service.lab.example.test

Backend:
  Accepts requests only from trusted proxies
  App authorization remains active
```

**Both hops do not have to use the same name.** Public and backend names can differ. What must stay consistent is **upstream SNI, hostname verification, service identity, and HTTP Host/authority** with the intended design.

### 12.2. Lab Nginx Upstream HTTPS Example

```nginx
# Example location to place inside a valid TLS server block.
location / {
    proxy_pass https://backend-a.service.lab.example.test:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend-a.service.lab.example.test;

    # Enable upstream verification; trust anchor is the lab backend CA.
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/lab-certs/backend-ca.pem;
    proxy_ssl_verify_depth 2;

    # HTTP Host controlled per application routing.
    proxy_set_header Host app-a.lab.example.test;
    proxy_set_header X-Forwarded-Proto https;
}
```

Ensure the proxy resolver/DNS resolves the backend, certificate chain matches the CA, TLS policy aligns, and no bypass paths exist. `proxy_ssl_verify_depth 2` is merely an example for the lab chain; adjust per your PKI depth.

**Never set `proxy_ssl_verify off` to silence production certificate errors.** Errors may indicate wrong upstream certificate SAN, missing CA, wrong SNI, clock skew, broken chain, or misrouting.

## 13. TLS Passthrough, SNI-Based Routing, and Visibility Risks

### 13.1. Decision Diagram on TLS ClientHello

```text
L4 gateway receives TCP connection :443
      |
Read ClientHello if practically possible
      |
SNI = app-a.lab.example.test -> TCP backend A
SNI = app-b.lab.example.test -> TCP backend B
SNI = unknown/absent         -> reject/default action
      |
Backend runs TLS handshake and HTTP policy
```

SNI-based passthrough routing **does not make the backend secure on its own**. Each backend must still possess the right certificate, authenticate requests, and avoid routing unknown authorities to other tenants.

### 13.2. When Should You Not Rely Solely on SNI?

- **ECH is active:** outer SNI may represent only the public name.
- **HTTP/2 coalescing:** request authority can legitimately differ from connection SNI.
- **Legacy clients without SNI:** cannot distinguish target name from ClientHello.
- **IP literals:** standard SNI `host_name` does not carry IP literals.
- **HTTP/3/QUIC:** requires a QUIC-aware gateway instead of a standard TLS/TCP parser.
- **Fragmented ClientHello across packets:** implementation must reassemble properly rather than reading one packet and falsely declaring SNI absent.
- **Spoofed/arbitrary SNI:** clients can send any hostname without proving control over it or user identity.
- **Multiple apps on one origin:** requires routing by URL path, cookies, tokens, or HTTP logic unreadable in passthrough.

**If security policy must inspect Host/path/headers/tokens**, enforce it at an **HTTP-aware terminator** or downstream application, never expecting TCP SNI inspection to do it.

## 14. SNI in Cloud/CDN/Kubernetes Architectures

### 14.1. Cloud Load Balancers

An HTTPS load balancer may:

- Hold a list of certificates bound to a listener.
- Select certificates by matching SNI.
- Terminate TLS and route by `Host`/path to backends.
- Enforce WAF, authentication, or identity-aware policies if supported.
- Re-encrypt traffic to backends and verify upstream certificates when configured.

**Do not assume CDNs/cloud LBs all enable or disable upstream verification alike.** Check actual settings for both client → edge and edge → origin paths.

### 14.2. Kubernetes Ingress/Gateway

An Ingress/Gateway might look like:

```yaml
# ILLUSTRATIVE declaration structure; names/namespace/tlsSecret must exist in lab.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app-a
  namespace: lab
spec:
  tls:
    - hosts:
        - app-a.lab.example.test
      secretName: app-a-tls
  rules:
    - host: app-a.lab.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: app-a
                port:
                  number: 8080
```

Points to distinguish:

- `spec.tls.hosts` and `secretName` describe **TLS certificate configuration** as supported by the controller.
- `rules.host` describes **HTTP host matching** for routing.
- DNS must point to the appropriate gateway IP/load balancer, yet **DNS does not enforce Ingress rules**.
- The certificate Secret must contain a matching SAN; writing a name in YAML grants no trust on its own.
- Unmatched host behavior, default backends, multiple controllers, regex/wildcards, and TLS passthrough **depend on the specific Ingress/Gateway implementation**.

**Kubernetes NetworkPolicy** is not an SNI or certificate verification tool. Combine ingress policies, workload isolation, network policies, and identity-aware auth.

### 14.3. SaaS and Multi-Tenant Domains

With multiple tenants, configurations should track:

- Tenant ID, FQDN/custom domain, and domain ownership verification status.
- Properly issued certificates and renewal lifecycles.
- Explicit, audited `SNI/authority → tenant → backend` mappings.
- **Unknown domain/default host → deny**, never falling back to the first tenant.
- Blocking requests carrying arbitrary `Host` headers from reaching privileged backends.
- Tests for **cross-tenant authority**, misdirected requests, HTTP/2 coalescing, and cache keys.
- Consistent routing/certificate state across all edge regions and IPv4/IPv6.

**Never rely solely on an unverified `Host` header to generate password-reset links, OAuth redirects, or privileged tenant selection**; require an approved host list and trusted origin resolution.

## 15. DNS and SNI: Related, Not Substitutes

### 15.1. DNS A/AAAA and TLS Name

```text
DNS: app-a.lab.example.test -> 192.0.2.10
TCP: connect 192.0.2.10:443
TLS: SNI = app-a.lab.example.test
Certificate: DNS SAN = app-a.lab.example.test
HTTP: Host / :authority = app-a.lab.example.test
```

**A DNS answer does not authenticate a TLS endpoint.** Even if DNS redirects to another IP, a TLS client properly verifying name and trust chain can catch an invalid certificate; however, if the endpoint holds a valid certificate or the client disables verification, risk remains.

DNSSEC strengthens authenticity/integrity of DNS data within deployment scope, **without replacing** TLS identity verification. Conversely, TLS does not tell you whether a DNS record was DNSSEC-signed.

### 15.2. Proxy and CDN Models

A client may resolve `app-a` to a CDN PoP; the CDN edge serves `app-a`'s certificate, then forwards requests to the origin under **a different hostname**. Do not force identical SNI/Host across every hop when the architecture intentionally assigns distinct identities.

However, maintain **clear bindings at every hop**:

- Client verifies the public hostname.
- Edge identifies the right tenant/origin and permits only valid authorities.
- Edge verifies the origin certificate against **the actual upstream name**.
- Origin trusts proxy headers solely from authenticated sources.
- Firewalls/segmentation block direct origin bypass when traffic must traverse the WAF/CDN.

### 15.3. HTTPS/SVCB and ECH

DNS `HTTPS`/`SVCB` records can advertise endpoint/service parameters, including ECH support details when deployed. However:

- Resolvers/endpoints and TLS clients must support and agree to use them.
- The path from DNS to TLS requires protection against tampering/downgrade.
- Never infer from an HTTPS RR alone that a client definitely used ECH.
- Never assume an outer SNI reveals a protected origin's name.

## 16. Threat Modeling: What Risks Do Virtual Host Selection Errors Create?

| Threat or Bug | Symptom | Impact | Defense |
|---|---|---|---|
| **Default vhost serves sensitive app** | Unknown/missing SNI lands on admin tenant | Exposed endpoints or widened attack surface | Default reject/deny and test missing SNI |
| **Wrong certificate selected** | Browser throws name mismatch | Lost legitimate access, risk users click past warnings | Accurate SNI → cert mapping; monitoring |
| **Host header confusion** | TLS SNI A yet HTTP Host B misroutes | Cross-tenant requests or data bleed | HTTP authority allowlists, origin/tenant binding |
| **Unintended domain fronting** | Front domain differs from real backend | Bypasses certain egress/WAF policies | SNI/authority policies where fitting, app-level auth |
| **Overly broad wildcard cert** | Same private key spans multiple services | Larger blast radius on key compromise | Scope certs/keys, HSM/KMS, rotation |
| **Reverse proxy skips backend verify** | Encrypted upstream TLS lacking auth | Prone to misrouting or upstream MITM | Verify backend CA, SAN/hostname, and SNI |
| **Untrusted mTLS header** | Client injects `X-Forwarded-Client-Cert` | Client impersonation at backend | Strip/overwrite, protected proxy hops, token signing |
| **SNI treated as user identity** | Rules check hostname only | Authorization bypass | MFA/OIDC/mTLS and resource policies |
| **IPv6 listener lacks policy** | IPv4 default deny, IPv6 default allow | Bypass of virtual host/admin controls | Test both IPv4 and IPv6 |
| **ECH removes inner SNI visibility** | Middlebox cannot spot blocked names | False negatives/broken SNI routing | ECH-aware gateways, managed DNS/endpoint/app policy |
| **HTTP/3 unmonitored** | UDP/443 takes a separate path from HTTP/1.1/2 | Poor policy parity | QUIC-aware gateways, H3 testing |
| **HTTP/2 coalescing mishandled** | Authority differs from connection SNI | Improper 421s or misrouting | Proper per-origin authority design |
| **Inconsistent SNI/HTTP cache keys** | Tenant A response served to Tenant B | Data leak/cache poisoning | Bind cache keys to origin and auth context |
| **Expired key/cert at one PoP** | Regional handshake failures | Hard-to-reproduce outages | Per-edge cert inventory, canary checks |
| **Controller-down fallback opens routes** | Overly broad default listener/route | Application exposure | Fail-safe policy and HA/rollback |
| **Over-logging names/identities** | SNI/Host logged broadly | Privacy risks | Retention, RBAC, purpose limitation |

**Warning:** SNI is simply a client-sent handshake field. Do not flag a “malicious server” just because a client sends an odd SNI; it might be a legitimate scanner, client bug, unconfigured URL, coalescing, or an anomaly needing verification.

## 17. mTLS and Virtual Host Selection

### 17.1. What Does mTLS Do?

**Mutual TLS (mTLS)** requires the client to prove an identity via certificate in addition to the client verifying the server. mTLS fits **service-to-service, admin APIs, or sensitive internal connections**, yet does not determine what the application user may do.

Example policy:

```text
TLS SNI = admin.lab.example.test
  -> Select admin server certificate
  -> Request client certificate from trusted admin CA
  -> Extract authenticated device/service identity
  -> Check role, endpoint, operation, and session policy
  -> Allow only granted actions
```

A client might send the right SNI yet **lack a valid certificate**; the server must reject or restrict per policy. Conversely, a valid client certificate without the required role still cannot perform admin actions.

### 17.2. Separating Policies by Virtual Host

When virtual hosts have differing mTLS requirements:

- Verify whether your server/terminator supports TLS/mTLS policies **per SNI context**.
- Prevent `Host: admin` requests from riding a connection established under a public TLS context that did not require a client certificate.
- If strict isolation is needed and middleware cannot guarantee it, consider **dedicated listeners/ports/IPs or separate gateways** for admin paths.
- Account for HTTP/2 coalescing and TLS session reuse so “origin A's certificate” is never equated with origin B privileges.
- When a proxy forwards client identity to a backend, use **signed assertions or headers protected over a trusted network path**, never trusting headers supplied by Internet clients.

**Architecture lesson:** Host-based HTTP routing and TLS handshake authentication can operate in **different orders and scopes**; security policy must stay consistent across both.

## 18. Safe Lab: Verifying TLS SNI with OpenSSL and curl

This lab uses only **services managed by you or authorized for your group**. Never test domains out of scope, run unauthorized scans, or disrupt production.

### 18.1. Topology and Prerequisites

```text
Lab reverse proxy:
  127.0.0.1:443 (or dedicated lab network IP)

Virtual hosts:
  app-a.lab.example.test -> cert A -> response "lab-app-a"
  app-b.lab.example.test -> cert B -> response "lab-app-b"

Local CA:
  ./lab-ca.pem  (public lab CA certificate)
Private keys:
  Stored on lab server only; never copy into docs/reports
```

Without a live TLS lab environment, you can still analyze on paper and run the **logic table** in Section 19. Do not target out-of-scope endpoints.

### 18.2. Observing Certificates by SNI

In a POSIX shell on the lab machine (adjust syntax if using PowerShell):

```bash
# SNI app-a, enforce hostname and lab CA verification.
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app-a.lab.example.test \
  -verify_hostname app-a.lab.example.test \
  -CAfile ./lab-ca.pem \
  -verify_return_error \
  -showcerts < /dev/null

# SNI app-b: expect valid certificate for app-b.
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app-b.lab.example.test \
  -verify_hostname app-b.lab.example.test \
  -CAfile ./lab-ca.pem \
  -verify_return_error < /dev/null
```

Reading results:

- **Verification OK** when chain and hostname match the lab CA, clock is accurate, and verification criteria pass.
- **Certificate name mismatch** if server returns a certificate lacking the verified name.
- **Handshake failure/alert** if server rejects unknown SNI, incompatible cipher/protocol, or TLS policy.
- **Unknown CA** if client does not trust the lab CA, or the chain is incomplete.
- **Connection refused/timeout** reflects listener/route/firewall issues, not automatically an SNI bug.

Do not rely solely on `-verify_return_error` as full server verification; examine verification status, chain, protocol, SAN, and proxy placement.

### 18.3. Using curl Without Disabling Certificate Verification

```bash
# --resolve only pins the URL name to the lab IP; the URL hostname still
# drives curl's SNI and certificate verification.
curl --verbose \
  --cacert ./lab-ca.pem \
  --resolve app-a.lab.example.test:443:127.0.0.1 \
  https://app-a.lab.example.test/

curl --verbose \
  --cacert ./lab-ca.pem \
  --resolve app-b.lab.example.test:443:127.0.0.1 \
  https://app-b.lab.example.test/
```

Expectations:

- First request reaches `app-a` and returns `lab-app-a`.
- Second request reaches `app-b` and returns `lab-app-b`.
- Both undergo **certificate verification** against the lab CA, without `-k`/`--insecure`.
- With environment proxies set, `curl` might not hit loopback directly as intended; configure proxy bypass for lab tests if needed.

### 18.4. Controlled SNI and Host Mismatch Test

```bash
# Lab only. URL/SNI is app-a, while HTTP Host is app-b.
curl --http1.1 --verbose \
  --cacert ./lab-ca.pem \
  --resolve app-a.lab.example.test:443:127.0.0.1 \
  -H 'Host: app-b.lab.example.test' \
  https://app-a.lab.example.test/
```

With Section 11's lab config **intentionally blocking cross-origin requests**, the request is expected to be rejected at the HTTP layer (e.g., `421`). If the server returns `app-b` content, that signals **SNI/authority binding needs review** against desired policy—not that TLS encryption failed.

**Do not blindly enforce mismatch failures across all HTTP/2/3 connections** without inspecting coalescing conditions and origin setup. The lab uses `--http1.1` to isolate variables when testing the distinction between the two fields.

### 18.5. Testing Clients Without SNI

If your OpenSSL build supports `-noservername`:

```bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -noservername \
  -CAfile ./lab-ca.pem < /dev/null
```

With a default listener running `ssl_reject_handshake on`, the handshake should be rejected. Check capabilities of other OpenSSL versions first; **never assume omitting `-servername` suppresses SNI if the tool auto-infers it from the host**.

### 18.6. What to Record in Test Reports

```text
Test ID / UTC timestamp:
Client tool + version:
Target IP:port and IPv4/IPv6:
URL authority:
Sent SNI / absent SNI:
Negotiated TLS version + ALPN:
Received certificate SAN / trust chain result:
HTTP Host or :authority:
Expected virtual host:
Observed backend/response:
Policy rule ID + status:
Result: PASS / FAIL / INCONCLUSIVE
```

**Never save private keys, access tokens, cookies, or secrets** in test logs. If you only observe a timeout without knowing listener health, record **INCONCLUSIVE** instead of PASS based on “unreachable.”

## 19. Offline Lab: Modeling TLS Selection and HTTP Routing

This is a self-contained Python exercise operating purely on fixed in-memory data; **no sockets are opened and no TLS connections are made**.

### 19.1. Simulation Rules

- Only two names are served: `app-a.lab.example.test` and `app-b.lab.example.test`.
- Missing or unknown SNI → reject.
- Lab policy assumes **HTTP authority cannot differ from SNI**.
- TLS certificate name must match expected name, and HTTP request must be authorized.
- Model excludes HTTP/2 coalescing, ECH, and wildcard certificate matching.

```python
CERT_SAN = {
    "app-a.lab.example.test": {"app-a.lab.example.test"},
    "app-b.lab.example.test": {"app-b.lab.example.test"},
}
BACKEND = {
    "app-a.lab.example.test": "app-a",
    "app-b.lab.example.test": "app-b",
}

def simulate(sni, http_authority, client_trusts_cert=True):
    if not sni or sni not in CERT_SAN:
        return "TLS_REJECT_UNKNOWN_SNI"

    cert_names = CERT_SAN[sni]
    if not client_trusts_cert or sni not in cert_names:
        return "TLS_CERT_VERIFY_FAIL"

    # Lab illustrates a strict policy for two separate origins.
    if http_authority != sni:
        return "HTTP_421_MISDIRECTED"

    if http_authority not in BACKEND:
        return "HTTP_404_UNKNOWN_ORIGIN"

    return "ROUTE_TO_" + BACKEND[http_authority]

tests = [
    ("app-a.lab.example.test", "app-a.lab.example.test",
     True, "ROUTE_TO_app-a"),
    ("app-b.lab.example.test", "app-b.lab.example.test",
     True, "ROUTE_TO_app-b"),
    ("app-a.lab.example.test", "app-b.lab.example.test",
     True, "HTTP_421_MISDIRECTED"),
    (None, "app-a.lab.example.test",
     True, "TLS_REJECT_UNKNOWN_SNI"),
    ("unlisted.lab.example.test", "unlisted.lab.example.test",
     True, "TLS_REJECT_UNKNOWN_SNI"),
    ("app-a.lab.example.test", "app-a.lab.example.test",
     False, "TLS_CERT_VERIFY_FAIL"),
]

for sni, authority, trusted, expected in tests:
    observed = simulate(sni, authority, trusted)
    assert observed == expected, (sni, authority, observed, expected)
    print(f"SNI={sni!r} authority={authority!r} -> {observed}")
```

Expected output: all six assertions pass; the mismatch case rejects at HTTP, while unknown SNI rejects at TLS.

**Model limitations:** `client_trusts_cert` is assumed pre-validated from a trusted source, SAN matching is simple set membership, and wildcards/IDNA/ports/CAs/expiration/revocation, real TLS mechanics, and HTTP/2/3 are not simulated. Never cite this Python output as proof a production reverse proxy resists domain fronting.

### 19.2. Extension Exercises

1. Add `admin.lab.example.test` with a separate mTLS policy. What happens if a client enters through the public TLS context?
2. Make a certificate SAN include both `app-a` and `app-b`. How must the model change to support valid HTTP/2 coalescing?
3. Add `ECH accepted`. Outer SNI is a public name while inner SNI is protected; which component holds authority to pick the real app?
4. Add backend TLS identity `backend-a.service.lab.example.test`. Verify upstream SNI and hostname verification separately.
5. Add an IPv6 listener missing default deny. Which test catches the IPv4/IPv6 discrepancy?
6. Add a new FQDN not yet issued a certificate by the CA. At which step must the system fail?
7. Simulate an edge policy cache failing to refresh during certificate rotation; how do you prevent single-PoP failures?

## 20. Comprehensive Acceptance Matrix

| Test Case | Input / Verification Path | Expectation |
|---|---|---|
| SNI A | ClientHello SNI `app-a` on IPv4 | Valid Certificate A, route A |
| SNI B | ClientHello SNI `app-b` on IPv4 | Valid Certificate B, route B |
| IPv6 SNI A | Client connects to edge IPv6 listener | Same matching policy/certificate as IPv4 |
| No SNI | Client uses IP literal/omits SNI | Default reject or defined fallback policy |
| Unknown SNI | Unregistered SNI | Never routed to admin/other tenants |
| Cert SAN mismatch | SNI A yet cert only holds SAN B | Client verification FAILS |
| Untrusted CA | Certificate outside client trust store | Client verification FAILS |
| Expired cert | Cert expired at one edge | Alerts and fails per client validation |
| HTTP Host ≠ SNI (HTTP/1.1) | SNI A, Host B | Per lab policy: reject/misdirected, no cross-tenant leak |
| Valid HTTP/2 coalescing | Cert and origins allow shared connection | Not falsely blocked; routes authorized authority cleanly |
| Invalid HTTP/2 coalescing | Request for unauthorized origin | 421/reject, no cross-tenant leak |
| HTTP/3/QUIC | UDP/443 to HTTP/3-capable edge | Equivalent certificate/authority/security policy |
| ECH-capable path | Client uses ECH cleanly in supported setup | Middlebox without decryption does not rely on inner SNI |
| ECH rejected/unsupported | Client/server unsupported or fails | Standard/configured fallback; don't assume all names hidden |
| TLS passthrough | Frontend SNI routes; backend terminates | Valid backend cert, unknown SNI leaks no tenant |
| HTTP termination | Edge routes by authority | Right app, auth/WAF rules enforced |
| Upstream re-encryption | Edge → backend HTTPS | Upstream cert verify + right SNI |
| Wrong backend cert name | Backend serves wrong SAN | Proxy never disables verify to bypass |
| Redirect URL | Rogue request Host | No open redirect or spoofed-Host link generation |
| mTLS admin | Invalid client certificate | Blocked from admin despite right SNI |
| mTLS bypass via Host | Public TLS SNI, admin HTTP Host | Does not bypass client identity requirement |
| HSTS/HTTP redirect | HTTP/80 → HTTPS | Redirects only to approved authorities, no internal host leak |
| Default listener 443 | Unmatched host | Fail-safe, never serves admin app |
| IPv4/IPv6 parity | Same name in A and AAAA | Both paths enforce identical rules |
| HA/failover | One edge node fails | Certificate/host mappings stay uniform |
| Secret rotation | Cert A rotated | All PoPs update full chain, zero partial outages |
| Log correlation | TLS handshake and HTTP request | Trace ID/edge ID, authority context, and privacy preserved |
| Unexpected traffic | Scanner probes odd names | Rate-limited/logged appropriately, never treated as authorized user |
| Rollback | New config misroutes | Clean rollback to approved config/cert, re-verified |

**Testing must cover both positive and negative cases.** A timed-out request does not prove default-deny works; the listener might just be down. Verify via **healthy allow paths, PEP logs, certificates, HTTP status codes, and actual routing**.

## 21. Monitoring, Logging, and Incident Investigation

### 21.1. Useful Telemetry Fields

| Source | Fields to Log | Notes |
|---|---|---|
| TLS terminator | Timestamp, listener, policy-permitted client IP, observed SNI, TLS version, ALPN, certificate ID, handshake result | Under ECH, outer SNI is not inner origin; avoid false inferences |
| HTTP reverse proxy | HTTP authority, route/tenant ID, backend ID, response code, request ID | Avoid logging cookies/tokens or secret-bearing query strings |
| WAF/identity gateway | Policy ID, authorized user/session ID, action, detection reason | Never substitute SNI for user auth |
| Certificate management | SAN list, expiry, deployment revision, CA chain, private-key storage ID | Never log/export private keys |
| DNS resolver | FQDN, response, timestamp, resolver/view | DNS queries do not map 1:1 to TLS connections |
| Load balancer/Ingress | Route match, default backend, HTTP 421, upstream errors | Separate TLS errors from HTTP errors |
| Backend service | Authenticated tenant/user, origin, API path class, request ID | Never trust Host or proxy identity headers unverified |
| NDR/IDS | Flows, ports, visible TLS metadata, coverage | ECH/QUIC reduce what middleboxes can read |
| Audit/change system | Who added host/certificate/route, version, timestamp | Helps diagnose deployment or rotation incidents |

**SNI can constitute sensitive privacy data about destinations visited.** Collect only for valid purposes, limit retention and read permissions, and never use hostname logs for unauthorized individual tracking.

### 21.2. Monitoring Metrics

- **TLS handshake success/failure** by hostname/listener/region, grouped by failure category.
- **Certificate mismatch/expiry** and days remaining per FQDN.
- **Unknown/no SNI** per entry point, without merging all scanners into one incident.
- **HTTP 421 rate** by origin, ALPN/h2/h3, and client type.
- **Host/SNI mismatch** per policy, avoiding false positives from coalescing.
- **Default virtual host hits** — set thresholds to catch routing anomalies.
- **Backend verification failures** when re-encryption is active.
- **IPv4/IPv6 parity** and error-rate deltas across network paths.
- **Configuration drift** across edge nodes, cloud regions, or ingress controllers.
- **ECH visibility/coverage** when deployed; never equate absent inner SNI with zero traffic.
- **User-facing success** via authorized synthetic probes.

### 21.3. Reading Errors by Layer

```text
Connection refused / timeout
  -> TCP/UDP listener, routing, ACL, firewall, service down.

TLS handshake alert
  -> TLS protocol/cipher/policy, no-SNI reject, mTLS, cert chain depending on case.

Certificate verify failure
  -> CA/SAN/expiry/chain/hostname/clock/client policy.

HTTP 421/400/404 after TLS OK
  -> Authority/origin routing or application policy.

HTTP 401/403 after TLS OK
  -> Application authentication/authorization.

HTTP 502/503/504
  -> Backend/upstream health, upstream TLS, routing, or availability.
```

**Do not equate every `502` with an SNI failure**: upstream downtime, timeouts, or backend DNS can also produce gateway errors.

## 22. Runbook: Wrong Certificate or Misrouted Virtual Host

### Phase 1 — Confirm the Incident

1. Record **FQDN, URL/authority, destination IP:port, IPv4/IPv6, UTC timestamp, edge/PoP**.
2. Isolate whether the client fails at **TCP, TLS handshake, certificate validation, or HTTP layer**.
3. Reproduce in an **authorized lab/synthetic probe** with proper SNI and CA verification; never disable cert checks.
4. Inspect certificate SAN/expiry/chain, listener/default server, and edge routing tables.
5. Check whether the issue affects one hostname/region/client version or all of them.

### Phase 2 — Check Security Boundaries

6. If Host/SNI mismatch is suspected, verify **HTTP authority routing, allowed-origin policies, HTTP/2 coalescing**, and CDN/proxy chains.
7. If admin/mTLS paths are affected, verify no bypass exists through a **default/public TLS context**.
8. If upstream fails, check **proxy upstream SNI, CA verification, backend SAN, and session state**.
9. Audit recent config pushes, certificate rotations, cloud ingress controllers, IPv6 listeners, and QUIC paths.
10. Gather logs/correlation IDs, avoiding tokens or private keys.

### Phase 3 — Mitigate and Recover

11. Restore unknown/default hosts to **controlled deny/reject** if currently routing to the wrong tenant.
12. Restore approved `SNI→cert→virtual host` and `HTTP authority→backend` mappings.
13. If private key compromise is suspected, follow PKI incident response: rotate/reissue, revoke as needed, and scope exposure.
14. Test **allow + deny**, no-SNI, mismatches, IPv4/IPv6, HTTP/1.1/2/3, and mTLS if present.
15. Confirm backend health and user outcomes, not merely TLS success.
16. Document timeline, rule versions, root cause, impact, and recurrence prevention.

**Avoid “fixing” errors by dumping all unknown hosts into one backend or turning off upstream certificate verification.** That may get traffic flowing while erasing security boundaries.

## 23. Common Misconceptions

| Misconception | Reality | Remedy |
|---|---|---|
| **“SNI is a verified name”** | SNI is client-supplied, not user identity | Verify server certificate and user/device auth separately |
| **“SNI equals HTTP Host”** | Different layers, different timing | Enforce SNI/authority bindings per design |
| **“DNS A/AAAA picks the certificate”** | Certs are typically chosen at the TLS server via SNI/config | Test real hostnames and listeners |
| **“TLS 1.3 always hides SNI”** | No; ECH is needed to protect inner SNI where supported | Assess ECH capability and visibility |
| **“ECH outer SNI is the real origin”** | Outer name may be a shared public name | Use gateway/endpoint/app context |
| **“One IP = one certificate”** | Multiple SNI names can share one IP | Map multiple virtual hosts securely |
| **“Wildcard cert validates every subdomain”** | Wildcard matching is bounded and grants no app auth | Verify SAN, roles, and ownership |
| **“HTTP/2 Host always equals SNI”** | Coalescing allows multiple authorities | Support or reject explicitly per policy |
| **“SNI and ALPN are the same”** | SNI picks name, ALPN picks protocol | Log/route using the right fields |
| **“TLS passthrough can read URL paths”** | Does not decrypt HTTP | Terminate at an authorized point for L7 policy |
| **“External HTTPS means end-to-end encrypted”** | Edge may use HTTP to backend | Use TLS/mTLS and verify backend when needed |
| **“`proxy_pass https` always verifies origin cert”** | Depends on proxy settings; may be off | Explicitly enable hostname/CA verification |
| **“Unknown SNI can go to any default site”** | Default site might expose admin/tenants | Reject or restrict fallback with auditing |
| **“SNI filtering replaces authorization”** | Hostname proves neither user nor resource permission | Enforce app RBAC/ABAC and identity-aware PEPs |
| **“Blocking all mismatches is always right”** | HTTP/2 coalescing, ECH, and proxy chains have valid exceptions | Enforce authority/origin policy; 421 where right |
| **“TCP SNI inspection covers QUIC too”** | QUIC/TLS has different framing | Use HTTP/3-capable edges and QUIC-aware policy |
| **“Disable verify to debug”** | Hides CA/SAN bugs and creates bypasses | Use lab CA and proper verification flags |
| **“Testing IPv4 alone is enough”** | IPv6 listeners can differ in defaults/policies | Test IPv4, IPv6, and all PoPs |
| **“HTTP 403 means TLS handshake failed”** | 403 comes from HTTP/app layer | Classify failures by layer |
| **“SNI logs reveal the full URL”** | Path/content invisible, and ECH can hide name | Attribute only with solid evidence |

## 24. Exercises and Answers

**Q1 — Selecting a certificate.** Two websites share IP:443 with SNI `a.example.test` and `b.example.test`. Can the server return two different certificates?

**Answer:** Yes, when the TLS server supports SNI and maps each SNI to its corresponding TLS context/certificate. The client must still validate the certificate against the URL hostname.

**Q2 — Omitting SNI.** A client connects using an IP literal without SNI. What will the TLS server choose?

**Answer:** Depends on listener/config: default TLS context/certificate or handshake rejection. Never assume the client lands on the right site; configure explicit default behavior.

**Q3 — SNI differs from Host.** TLS SNI = `app-a`, HTTP/1.1 Host = `admin`. Is this definitely a TLS certificate error?

**Answer:** Not necessarily. The TLS handshake for `app-a` may succeed cleanly. The risk lies in **HTTP authority routing**; the gateway must decide whether `admin` is permitted on that connection.

**Q4 — TLS 1.3.** Under TLS 1.3, can an observer read SNI?

**Answer:** Usually yes if ECH is not used and SNI was sent in ClientHello. TLS 1.3 does not automatically hide SNI; ECH protects inner ClientHello when deployed and negotiated cleanly.

**Q5 — Wildcard certificate.** Does `*.example.test` automatically validate `api.internal.example.test`?

**Answer:** No under standard single-label wildcard rules. A SAN matching the specific hostname or appropriate subdomain tier is needed.

**Q6 — ALPN.** The server receives ALPN `h2`. Does it know the user is visiting `app-a`?

**Answer:** No. ALPN specifies the HTTP/2 application protocol, not the name/tenant. SNI, HTTP authority, and policies are required.

**Q7 — HTTP/2 coalescing.** Can a connection with SNI A carry a stream for B?

**Answer:** Yes, if HTTP/2 criteria hold and the server is genuinely authorized to serve origin B. Neither assume it is always an attack nor always allowed; the server may return 421 if inappropriate.

**Q8 — Passthrough.** Can a TCP load balancer that does not terminate TLS route by URL path?

**Answer:** No, if it does not decrypt HTTP. It can only inspect visible metadata/ClientHello fields it is capable of parsing. Path-based routing needs an HTTP-aware terminator or backend.

**Q9 — HTTPS to backend.** The edge terminates TLS and opens new TLS to the origin, yet turns off certificate verification. Is security end-to-end adequate?

**Answer:** No. The edge→backend hop lacks identity verification; enable CA/hostname verification or proper mTLS.

**Q10 — ECH.** When ECH succeeds, a middlebox sees only outer SNI. Can it treat that as the real origin name?

**Answer:** No. The outer public name is not necessarily the inner ClientHello destination. An ECH-aware design or authorized telemetry at a trusted point is needed.

**Q11 — DNS.** `app.example.test` resolves to the right IP yet the browser reports certificate mismatch. Does accurate DNS rule out server misconfiguration?

**Answer:** No. The IP can be right while SNI mapping, default certificate, certificate SAN, edge node, or listener is misconfigured. Inspect the live TLS handshake.

**Q12 — Virtual hosts and security.** SNI selects the admin vhost—does that give the user admin privileges?

**Answer:** No. User/device authentication, authorization, mTLS if mandated, network segmentation, and application checks remain essential.

**Q13 — HTTP/3.** Why might traditional TCP/443 SNI parsers fail to enforce policies on HTTP/3?

**Answer:** HTTP/3 runs over QUIC/UDP; framing and TLS integration differ from TLS-over-TCP. Devices need QUIC-aware support and policy enforcement at an HTTP/3 terminator.

**Q14 — Missing SNI in logs.** The SOC sees no hostname in a client flow. Can it conclude the client did not use HTTPS to that name?

**Answer:** No. Telemetry could be missing/dropped, or the client used ECH, QUIC, a proxy, or omitted SNI. Correlate DNS, endpoints, gateways, and applications.

**Q15 — Default vhost.** Unknown SNI is routed to an admin app “to prevent errors.” Is this right?

**Answer:** No. It risks exposing sensitive entry points and cross-tenant routing. Enforce default reject/deny with logging and no-SNI tests.

**Q16 — TLS client verification.** `curl --insecure` returns HTTP 200. Does that count as passing certificate verification?

**Answer:** No. `--insecure` skips certificate verification; use `--cacert` with the lab CA and proper hostname verification.

**Q17 — mTLS admin.** Client sends the admin SNI without a client certificate when the gateway requires mTLS. Is access permitted?

**Answer:** No. SNI never replaces client authentication; policy must deny/restrict properly alongside separate user authorization.

**Q18 — Certificate rotation.** New cert works on IPv4 while IPv6 still returns the old cert. Likely cause?

**Answer:** Stale IPv6 listener/default vhost, edge region drift, or incomplete deployment rollout. Test both A/AAAA records and every listener/PoP.

## 25. Design and Deployment Checklist

- [ ] Maintain inventory of **FQDN → owner → DNS/IP:port → TLS virtual host → certificate → HTTP route/backend**.
- [ ] Clearly separate DNS resolution, SNI, cert SAN, HTTP `Host`/`:authority`, and app authorization.
- [ ] Proper TLS versions/ciphers; clients verify CA chain, SAN, validity, and URL name.
- [ ] Certificates and private keys issued/distributed/rotated under least privilege with expiry monitoring.
- [ ] Unknown/no-SNI configured with default deny/reject or risk-reviewed fallback.
- [ ] Unknown hosts never routed into admin or unintended default tenants.
- [ ] HTTP authorities allowlisted/bound to tenants and TLS contexts per policy.
- [ ] Valid handling of **HTTP/2 connection coalescing**, or explicit rejection of cross-origin reuse.
- [ ] Equivalent policy coverage for **HTTP/3/QUIC**; never test TCP alone.
- [ ] Account for ECH in visibility and architectural routing.
- [ ] Document TLS termination/passthrough/re-encryption per hop and failure domain.
- [ ] For backend TLS, **verify upstream certificate + hostname** and set proper upstream SNI.
- [ ] If using mTLS, enforce client identity and authorization at the right PEP/hop.
- [ ] Never trust forwarded identity headers supplied by Internet clients.
- [ ] HTTP caches/redirects/OAuth/tenant mappings never rely on unchecked `Host` headers.
- [ ] Maintain firewalls/segmentation; never use SNI in place of user/device authorization.
- [ ] IPv4/IPv6 listeners, multi-region/CDN/PoP, and HA configs maintain policy/cert parity.
- [ ] Positive/negative tests cover SNI A/B, no-SNI, unknown SNI, SAN mismatch, and untrusted CAs.
- [ ] Tests cover Host mismatch, HTTP 421, HTTP/2 coalescing, and cross-tenant misrouting.
- [ ] Tests cover mTLS admin access and authority bypass attempts via public TLS contexts.
- [ ] Validate with `openssl`/`curl` using a lab CA; **never disable verification** for sign-off.
- [ ] Measure TLS handshake errors, cert expiry, unknown hosts, 421 rates, and backend verification failures.
- [ ] TLS/HTTP logs record trace IDs, edge nodes, UTC timestamps, and policy versions with proper RBAC/retention.
- [ ] Runbooks exist to restore route/cert mappings, handle key leaks, and execute safe rollbacks.
- [ ] Periodically review asset ownership, unused vhosts, stale certificates, and default servers.

## 26. References

- [RFC 6066 — Transport Layer Security (TLS) Extensions: Extension Definitions](https://www.rfc-editor.org/rfc/rfc6066): defines the SNI/`server_name` extension and carrying server names in TLS ClientHello.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 handshake, certificate authentication, and record protection.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): secure TLS/DTLS configuration guidelines.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): verifying server/service identity via certificates, SANs, and wildcards.
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): ALPN and selecting application protocols over TLS.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): authority/target URI, HTTP status codes, and 421 Misdirected Request.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2, streams, connection reuse, and `:authority`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 over QUIC and request semantics.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001): integrating TLS with QUIC.
- [RFC 9460 — Service Binding and Parameter Specification via the DNS (SVCB and HTTPS Resource Records)](https://www.rfc-editor.org/rfc/rfc9460): SVCB/HTTPS records and endpoint parameters.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 certificate structure and validation.
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://www.rfc-editor.org/rfc/rfc8555): automated certificate issuance and renewal workflows.
- [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): TLS configuration guidance for enterprise environments.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): authorizing by resource, identity, and trust boundaries rather than trusting IPs or network location alone.
- **Product documentation for your deployed Nginx, HAProxy, Kubernetes Ingress/Gateway, and cloud load balancers:** cross-check against exact installed product versions before applying configuration examples.

**Remember:** **SNI tells the TLS server which name the client targets during the handshake; certificate SAN lets the client verify that name's identity; HTTP `Host`/`:authority` selects the application origin; authorization decides what the user may do.** These four functions **do not substitute for one another**. A secure virtual hosting architecture requires **explicit default-deny, consistent name/certificate/route mapping, upstream TLS verification, proper handling of ECH and HTTP/2/3, IPv4/IPv6 testing, cross-tenant routing controls, and context-aware logging**.
