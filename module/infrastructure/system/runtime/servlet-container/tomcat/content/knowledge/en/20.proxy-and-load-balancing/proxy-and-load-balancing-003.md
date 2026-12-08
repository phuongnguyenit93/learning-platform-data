# `RemoteIpValve` and Proxy Trust Boundaries

When a Java application runs on Apache Tomcat behind Nginx, Apache httpd, a CDN, or a load balancer, the TCP connection Tomcat receives usually comes from the **nearest proxy**, not from the original browser or API client. Relying solely on that connection makes `request.getRemoteAddr()` report the proxy's IP, while `request.getScheme()` and `request.isSecure()` may reflect the internal HTTP hop rather than the HTTPS connection the user actually established.

Proxies commonly pass `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Port`. Yet those remain **HTTP headers**, which external clients can spoof if the proxy layer fails to strip and normalize them. Tomcat provides `org.apache.catalina.valves.RemoteIpValve` to interpret information sent by trusted proxies and update the values read by Servlets.

The objective of this lesson is to understand both the **address/scheme translation mechanics** and the **trust boundary**. A proper setup ensures accurate client IP logging, HTTPS redirects, and policy enforcement; an overly permissive configuration can lead to IP spoofing, IP restriction bypass, malicious link generation, or faulty cookie and secure-channel decisions.

The examples align with **Apache Tomcat 11.0.x**, based on the 11.0.29 Configuration Reference. They illustrate hypothetical IP addresses and domains; real deployments must substitute verified proxy addresses, CIDRs, DNS, and network policies.

## 1. Three types of addresses to distinguish

### 1.1. TCP peer address

Tomcat receives connections directly from the closest proxy or load balancer. For example:

```text
Client                  Reverse proxy                Tomcat
203.0.113.42 ---TLS---> 10.24.1.10 ---HTTP:8080---> 10.24.0.15
                          |
                          +--> X-Forwarded-For: 203.0.113.42
                               X-Forwarded-Proto: https
```

Before processing forwarded headers, values read by Tomcat from the socket typically resemble:

```text
request.getRemoteAddr() = "10.24.1.10"
request.getScheme()     = "http"
request.isSecure()      = false
request.getServerPort() = 8080 or Connector/Host value
```

IP `10.24.1.10` is Tomcat's **TCP peer**, usually the reverse proxy itself. This is evidence grounded in the actual network connection in this topology, unlike a value sent by a client inside an HTTP header.

### 1.2. Client address verified by the proxy

After a trusted proxy supplies normalized headers and `RemoteIpValve` processes them:

```text
request.getRemoteAddr() = "203.0.113.42"
request.getScheme()     = "https"
request.isSecure()      = true
request.getServerPort() = 443
```

Address `203.0.113.42` is now **inferred from the proxy chain**. It may represent the browser/client, or an upstream proxy outside the trust boundary if the request traversed additional hops Tomcat cannot verify.

Do not confuse `getRemoteAddr()` after `RemoteIpValve` with "the user's final hardware IP": NAT, corporate networks, VPNs, CDNs, carrier gateways, or untrusted proxies can still sit in front of it.

### 1.3. Public host, scheme, and port

A request involves three distinct property groups:

| Servlet property | When Tomcat receives directly from browser | Behind a TLS-terminating proxy |
|---|---|---|
| `getRemoteAddr()` | Direct peer IP | Proxy IP if unprocessed; client/proxy outside trust boundary after `RemoteIpValve` |
| `getScheme()` | Connection's `http` or `https` | May be internal `http` if unprocessed |
| `isSecure()` | Container-perceived security state | Needs trusted scheme info or direct TLS |
| `getServerName()` | Host resolved from request/Connector | May need proxy-verified public host |
| `getServerPort()` | Target port per container | May need `443` instead of internal port `8080` |
| `getLocalAddr()/getLocalPort()` | Internal listening interface | Does not automatically become the public address |
| `getRemoteHost()` | Remote name/IP per DNS lookup option | Adjusted by `RemoteIpValve` alongside the resolved remote address |

These details affect redirect URLs, absolute link generation, cookie security, logging, IP-based access rules, and HTTPS-detection components.

## 2. What is `RemoteIpValve`'s job?

### 2.1. A Catalina Valve

`RemoteIpValve` sits inside Catalina's request-processing pipeline. It can be placed on `Engine`, `Host`, or `Context`; Tomcat notes it is **typically placed on `Engine`** to run early for all underlying Hosts and Contexts.

Unlike a Servlet calling `request.getHeader("X-Forwarded-For")` directly, the Valve updates the container's request representation so downstream components observe the resolved address, scheme, and port.

`RemoteIpValve` has two main functions:

1. **Remote IP:** parses an address chain from a header such as `X-Forwarded-For`, checking hops against trusted proxy lists.
2. **Scheme/host/port:** extracts public connection info from configured headers such as `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Port`.

### 2.2. What does it NOT do?

`RemoteIpValve` **does not**:

- Establish TLS between the client and proxy.
- Authenticate clients via certificates or JWTs.
- Replace firewalls, security groups, or network ACLs.
- Block the Internet from connecting directly to Tomcat's port.
- Sanitize client-sent headers at the first proxy.
- Guarantee every address inside an XFF chain is truthful.
- Fix session affinity, sticky cookies, or load-balancing algorithms.
- Verify that a public `Host` value belongs to an organization-approved domain.
- Grant access to admin endpoints just because an IP looks internal.
- Synchronize access logs across all proxies in a cluster.

The crucial fact: **`RemoteIpValve` is safe only when the proxy chain and forwarded headers have properly established trust boundaries**.

### 2.3. Difference between `RemoteIpValve` and `RemoteIpFilter`

Tomcat also provides `org.apache.catalina.filters.RemoteIpFilter` for Servlet applications. Both share the goal of handling forwarded requests, but their scopes differ:

| Criterion | `RemoteIpValve` | `RemoteIpFilter` |
|---|---|---|
| Configuration | `server.xml`, Catalina Valve | `web.xml` or filter config |
| Scope | `Engine`/`Host`/`Context` | One or more URLs within a web application |
| Timing | Early in the container pipeline before Servlets/filters | Inside the application's filter chain |
| Sharing across WARs | Convenient when placed on `Engine`/`Host` | Each WAR needs its own configuration |
| Affects IP-based Valves | Yes, if ordered correctly | Does not retroactively update Valves that ran earlier |
| Management ownership | Usually managed by Tomcat operators | Can be managed by the application |

Do not enable both on the same request without a specific reason and testing, as double header interpretation or unexpected results may occur.

## 3. Forwarded headers are untrusted input

### 3.1. Common headers

| Header | Purpose | Tomcat `RemoteIpValve` |
|---|---|---|
| `X-Forwarded-For` | List of client and traversed proxy IPs | `remoteIpHeader`, default `x-forwarded-for` |
| `X-Forwarded-By` | List of processed/trusted proxies | `proxiesHeader`, default `x-forwarded-by` |
| `X-Forwarded-Proto` | Client/proxy-side connection scheme | `protocolHeader`, default `X-Forwarded-Proto` |
| `X-Forwarded-Host` | Public host used by the client | `hostHeader`, **unused by default** |
| `X-Forwarded-Port` | Public port | `portHeader`, **unused by default** |
| `Forwarded` (RFC 7239) | Standard format like `for=...;proto=...;host=...` | Not automatically equivalent to plain XFF parsing |

HTTP header names are case-insensitive. However, their **values and formats** must match what the Valve expects.

### 3.2. Example `X-Forwarded-For` chain

```http
X-Forwarded-For: 203.0.113.42, 198.51.100.20, 10.24.1.11
```

By common convention, addresses on the left appear earlier in the hop chain and those on the right appear later. Yet an untrusted client or proxy can send arbitrary values; therefore **never blindly pick the leftmost element and treat it as the true IP**.

Never write logic like:

```java
// Wrong: blindly trusts the first element, which a client can inject.
String clientIp = request.getHeader("X-Forwarded-For").split(",")[0];
```

This bypasses all trust boundaries and fails to handle IPv6, missing headers, repeated headers, or forged entries.

### 3.3. Spoofing scenario

An attacker sends a request directly to the public proxy:

```http
GET /admin HTTP/1.1
Host: orders.example.test
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.internal.example.test
X-Forwarded-Port: 443
```

If the proxy passes these headers untouched and the backend blindly trusts them, the application may believe the request came from localhost or an internal domain.

Consequences can include:

- Bypassing improperly applied IP allowlists.
- Skewing IP-based rate limits.
- Writing inaccurate audit logs and attribution.
- Generating redirects or password-reset links to an attacker-chosen hostname.
- Misclassifying an HTTP request as HTTPS.
- Breaking cookie, HSTS, or external URL selection logic.

**Trust headers only when produced by a trusted proxy after it has stripped/overwritten untrusted input.**

## 4. The trust boundary starts at the TCP peer

### 4.1. Checking the peer before reading forwarded headers

According to Tomcat's `RemoteIpValve` documentation, the Valve processes forwarded headers only when the connecting IP to Tomcat matches the **internal proxies** or **trusted proxies** list.

If the connection arrives from an address outside those lists, forwarded metadata is not used to alter request values under `RemoteIpValve` rules.

```mermaid
flowchart TD
    R[Request arrives at Connector] --> P{TCP peer in internalProxies or trustedProxies?}
    P -->|No| N[Do not trust forwarded info to alter request]
    P -->|Yes| X[Read remoteIpHeader]
    X --> V[Inspect XFF right-to-left]
    V --> H[Select client/proxy outside trust boundary]
    H --> S[Apply proxy-controlled protocol/host/port headers]
    S --> A[Servlets and downstream Valves see adjusted request]
    N --> A
```

Thus, a client-sent header alone cannot cross the boundary—**provided** proxy lists are accurately declared, backend ports are locked down, and edge proxies strip untrusted headers.

### 4.2. Backend ports must be closed to the Internet

Secure production architectures typically enforce:

- Tomcat Connectors bind only to an appropriate internal address or loopback when paired with a local proxy.
- Firewalls/security groups allow only reverse proxy IPs/subnets to connect to backend ports.
- No NAT/port-forwarding of backend HTTP ports to the Internet.
- No untrusted workloads sharing the same network can impersonate the proxy.
- On Kubernetes/container networks, combine NetworkPolicies/mesh ACLs with real peer identity.
- Where security mandates, use TLS/mTLS from proxy to Tomcat.

The firewall **protects the right to send trusted headers to Tomcat**; `RemoteIpValve` only interprets metadata after the connection is permitted.

### 4.3. Do not confuse private IPs with trusted proxies

Not every host in `10.0.0.0/8` or `192.168.0.0/16` is your load balancer. In shared infrastructure, containers, VPNs, office networks, or cloud VPCs, an untrusted internal client may connect from a private IP.

Notably, Tomcat 11's default `internalProxies` covers broad private and loopback ranges. Do not keep that broad default when only two specific proxy IPs are authorized to emit headers.

## 5. The `X-Forwarded-For` algorithm: right-to-left traversal

### 5.1. Tomcat's rules

When the TCP peer is trusted, `RemoteIpValve` walks the IP/hostname list in `remoteIpHeader` from **right to left**:

1. If a hop matches `internalProxies`: **skip** it in the resolved list; do not add it to `proxiesHeader`.
2. If a hop matches `trustedProxies`: **treat it as a verified proxy**, adding it to `proxiesHeader`.
3. If a hop matches neither group: **stop** and take that hop as the current remote client address.
4. Remaining elements to the left of an untrusted hop **are not treated as verified addresses** and may remain in the XFF header after Valve processing.

This does not try at all costs to pick the leftmost user at the start of the string. It locates **the last trustworthy boundary** looking backward from Tomcat.

### 5.2. Example with two internal proxies and one trusted proxy

Assume:

```text
Client: 203.0.113.42
   |
External proxy: 198.51.100.20     (trustedProxies)
   |
Internal LB: 10.24.1.11          (internalProxies)
   |
Internal reverse proxy: 10.24.1.10  (TCP peer, internalProxies)
   |
Tomcat
```

Header forwarded to Tomcat after proper hop handling:

```http
X-Forwarded-For: 203.0.113.42, 198.51.100.20, 10.24.1.11
```

Assumed configuration:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.24.1.10/32,10.24.1.11/32"
       trustedProxies="198.51.100.20/32"
       remoteIpHeader="X-Forwarded-For"
       proxiesHeader="X-Forwarded-By"
       protocolHeader="X-Forwarded-Proto" />
```

Traversal steps:

| Traversal step | Hop | Classification | Outcome |
|---|---|---|---|
| 1 | `10.24.1.11` | Internal | Omitted when building `X-Forwarded-By` |
| 2 | `198.51.100.20` | Trusted | Recorded as a trusted proxy |
| 3 | `203.0.113.42` | Not in proxy lists | Selected as `getRemoteAddr()` and stop |

Expected outcome:

```text
request.getRemoteAddr() = 203.0.113.42
X-Forwarded-By          = 198.51.100.20
```

Do not rely on comparing the original raw header after the Valve runs, because the Valve may alter or remove processed entries.

### 5.3. Example encountering an untrusted proxy

Insert a hop `192.0.2.77` not on the allowlist:

```http
X-Forwarded-For: 203.0.113.42, 192.0.2.77, 198.51.100.20
```

The direct peer is still internal proxy `10.24.1.10`. Traversing right-to-left:

1. `198.51.100.20` is in `trustedProxies`: recorded.
2. `192.0.2.77` is in neither internal nor trusted groups: stop.
3. `203.0.113.42` lies to the left of the untrusted boundary: cannot be verified.

Expected outcome:

```text
request.getRemoteAddr() = 192.0.2.77
X-Forwarded-By          = 198.51.100.20
X-Forwarded-For         = 203.0.113.42  (unverified remainder)
```

This enforces **distrust of addresses beyond the boundary**. Even if an earlier layer accepted a forged header, stopping at the unverified proxy is far safer behavior than "taking the first IP."

### 5.4. Decision summary table

| TCP peer | XFF chain | Expected result |
|---|---|---|
| Not in proxy allowlist | Even if containing `127.0.0.1` | `RemoteIpValve` does not treat header as trusted metadata |
| Trusted proxy, valid client in XFF | Walks trusted hops to client | Remote IP equals client/proxy outside trust boundary |
| Trusted proxy, untrusted hop mid-chain | Stops at that hop | Remote IP does not cross past the untrusted point |
| Trusted proxy, all hops internal | No remaining client to pick | Result depends on input chain and Valve handling; verify via tests |
| Header missing or malformed | No trustworthy IP data to infer | Do not assume a client IP is always resolved |

Never interpret `getRemoteAddr()` as an authenticated identity. It is a network address resolved through the trust chain, not proof of user identity.

## 6. How do `internalProxies` and `trustedProxies` differ?

### 6.1. Two accepted address sets

| Attribute | Function | When appearing in XFF |
|---|---|---|
| `internalProxies` | Identifies trusted internal proxies | Hop is "swallowed" from the processed list |
| `trustedProxies` | Identifies trusted proxies whose trace should be kept | Hop is moved into `proxiesHeader` |

Both sets govern whether metadata from the **TCP peer** is accepted. Never put an untrusted device into either group.

`trustedProxies` defaults to **empty**. `internalProxies` defaults to covering broad local/private networks.

### 6.2. Default `internalProxies` in Tomcat 11

Per the 11.0.29 documentation, defaults are the CIDRs:

```text
10.0.0.0/8
172.16.0.0/12
192.168.0.0/16
169.254.0.0/16
100.64.0.0/10
127.0.0.0/8
::1/128
fe80::/10
fc00::/7
```

These cover private IPv4, loopback, link-local, shared address space, and IPv6 local/link-local ranges.

The default is convenient for simple environments, but **does not distinguish real proxies from other clients in the same range**. If an attacker can connect to Tomcat from an address inside these ranges, Tomcat may treat that connection as coming from a proxy.

**Recommendation:** set `internalProxies` explicitly, restricted to exact managed proxy IPs/subnets. For a single IPv4 IP, use `/32`; for a single IPv6 IP, use `/128`.

### 6.3. CIDR syntax vs. regex

Tomcat 11 supports:

- Comma-separated CIDR lists, e.g., `10.24.1.10/32,10.24.1.11/32`.
- A Java regular expression matching IPs/hostnames.

Tomcat 11 documentation marks **regex syntax for internal/trusted proxies as deprecated**, planned for removal in Tomcat 12. Prefer CIDR notation for new configurations.

**Do not do this:**

```xml
<!-- Dangerous: overly broad, can accept untrusted sources. -->
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies=".*" />
```

Never substitute `0.0.0.0/0` or `::/0` to "fix" wrong client IP errors. That destroys the required trust boundary.

### 6.4. IPv6 and dynamic networks

When proxies use IPv6, specify actual IPv6 subnets/hosts rather than assuming all hops are IPv4. Example addresses in documentation use documentation ranges; production must pull real IP/CIDR data from network operations.

If proxies autoscale and IPs change, manage the CIDR list through infrastructure/config management. An overly wide range does not become safe merely because proxy IPs are dynamic; combine port protection with network identity/routing controls.

### 6.5. When to use `trustedProxies`?

Suppose an organization uses a CDN or edge proxy with known addresses in a managed chain. That proxy can be added to `trustedProxies` so Tomcat walks past it while still recording the hop in `X-Forwarded-By`.

Add CDN IPs only when:

- You have verified the IPs genuinely belong to your CDN/edge provider.
- Upstream and downstream proxies share a forwarded-header normalization contract.
- A mechanism exists to keep CIDR/allowlists updated.
- Origin bypass to the backend is blocked.
- CDN caching/routing rules do not unexpectedly alter the identity chain.

Never rely on DNS names or the `Host` header to decide if a proxy is trusted; configuration must rest on appropriate peer/network identity.

## 7. The most critical boundary: the first proxy must sanitize headers

### 7.1. Why handling at Tomcat alone is insufficient

Tomcat sees only its closest TCP peer and the incoming headers. It **cannot know on its own** whether an IP in a header was genuinely observed and recorded by a proxy or injected earlier by the browser.

Tomcat 11's Valve Component docs state clearly: **the first proxy considered trusted/internal must strip untrusted forwarded headers before regenerating metadata**.

Under default names, headers to manage include:

```text
X-Forwarded-For
X-Forwarded-By
X-Forwarded-Proto
X-Forwarded-Host
X-Forwarded-Port
```

If the Valve uses custom header names, sanitize those configured names. HTTP headers are case-insensitive.

### 7.2. `append` vs. `overwrite`

Nginx configs often include:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

This expression **appends** `$remote_addr` to any existing `X-Forwarded-For` value in the request.

That is helpful at an **inner** proxy after prior sanitization, but **not a safe default at the first public ingress** if clients can send `X-Forwarded-For` themselves.

At the first ingress, where `$remote_addr` is truly the observed peer address:

```nginx
proxy_set_header X-Forwarded-For $remote_addr;
```

Nginx then overwrites any client-supplied value. If a CDN already sits in front, `$remote_addr` may be the CDN's IP; you must configure the CDN trust chain and real client identity separately rather than assuming `$remote_addr` is always the browser IP.

### 7.3. Scheme and host must come from trusted state

Example:

```nginx
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Host orders.example.test;
proxy_set_header X-Forwarded-Port 443;
```

These literal values are appropriate if Nginx **is indeed the TLS endpoint for `orders.example.test` on 443** inside a constrained server block.

If Nginx accepts both HTTP and HTTPS, map the scheme based on real frontend listener state rather than hardcoding `https` for requests that actually arrived over plain HTTP.

Never use `$http_x_forwarded_proto`, `$http_x_forwarded_host`, or `$http_x_forwarded_for` from the Internet as truth at the first boundary.

### 7.4. CDN/LB in front of Nginx

```text
Browser --HTTPS--> CDN --HTTPS/HTTP--> Nginx --HTTP--> Tomcat
```

Nginx directly observes only the connection from the CDN, so obtaining the true browser scheme/IP requires a trust contract with the CDN:

- Trust metadata only when arriving from verified CDN IPs.
- Block direct access bypassing the CDN if required.
- The CDN must strip/overwrite client headers before forwarding.
- Nginx reads CDN client IP/scheme headers only when the peer is genuinely the CDN.
- When forwarding to Tomcat, Nginx emits a normalized set of forwarded headers rather than letting the client choose them.

Specific mechanisms may include Nginx's `realip` module, vendor-specific CDN headers, PROXY protocol, or standard LB forwarding; read vendor documentation and configure allowed IP ranges.

## 8. Example: deploying an HTTPS reverse proxy in front of Tomcat

### 8.1. Lab topology

```text
Public browser
     |
     | HTTPS :443
     v
Nginx :443
Internal IP: 10.24.1.10
     |
     | Internal HTTP :8080
     v
Tomcat 11
Internal IP: 10.24.0.15
     |
     v
Servlet /orders
```

Assumptions:

- Nginx is the **first proxy** receiving connections directly from browsers.
- Nginx has valid TLS server certificates and hostnames configured.
- Only Nginx at `10.24.1.10` is allowed to reach Tomcat port `8080`.
- No CDN, service mesh, or other forwarder sits in between.
- The backend network is protected; internal HTTP is not sent across untrusted links.

### 8.2. Header-overwriting Nginx example

```nginx
server {
    listen 443 ssl;
    server_name orders.example.test;

    ssl_certificate     /etc/nginx/tls/orders-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/orders.key;

    location / {
        proxy_pass http://10.24.0.15:8080;

        # Pin Host to the value recognized by this server block.
        proxy_set_header Host orders.example.test;

        # Overwrite; do not append to XFF supplied by public clients.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host orders.example.test;
        proxy_set_header X-Forwarded-Port 443;

        # Do not forward proxy-chain headers supplied by clients.
        proxy_set_header X-Forwarded-By "";
    }
}
```

This is a **sample configuration snippet**, excluding `default_server` handling for unknown `Host`, HTTP→HTTPS redirects, timeouts, body size, WebSocket upgrades, security headers, and production logging.

Nginx should also reject unapproved hostnames and block unencrypted HTTP per policy. If a proxy terminates TLS for multiple domains/ports, do not hardcode one hostname/scheme across all server blocks.

### 8.3. Tomcat Connector listening only internally

Example:

```xml
<Connector
    address="10.24.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

`address` and `port` must match an actual interface on the host. Binding only an internal interface **does not replace a firewall**: untrusted internal users may still have routes to that interface.

### 8.4. `RemoteIpValve` at `Engine`

Inside `Engine` of `$CATALINA_BASE/conf/server.xml`:

```xml
<Engine name="Catalina" defaultHost="localhost">

    <Valve
        className="org.apache.catalina.valves.RemoteIpValve"
        internalProxies="10.24.1.10/32"
        remoteIpHeader="X-Forwarded-For"
        protocolHeader="X-Forwarded-Proto"
        hostHeader="X-Forwarded-Host"
        portHeader="X-Forwarded-Port"
        httpsServerPort="443"
        httpServerPort="80"
        requestAttributesEnabled="true" />

    <Host name="localhost" appBase="webapps">
        <!-- Other Host and application configuration -->
    </Host>
</Engine>
```

Only `10.24.1.10` is considered an internal proxy in this example. `trustedProxies` is omitted since there are no other intermediate proxies. When moving to a multi-hop topology, update the CIDR list accurately.

**Do not copy an entire `<Engine>` block to replace a running file**; insert the Valve in the proper place while keeping existing Realms, Hosts, logging, and lifecycle settings intact.

### 8.5. Expected result

With the request:

```http
GET /orders HTTP/1.1
Host: orders.example.test
X-Forwarded-For: 203.0.113.42
X-Forwarded-Proto: https
X-Forwarded-Host: orders.example.test
X-Forwarded-Port: 443
```

Tomcat receives it from TCP peer `10.24.1.10`, so `RemoteIpValve` applies:

| Servlet getter | Expected |
|---|---|
| `getRemoteAddr()` | `203.0.113.42` |
| `getScheme()` | `https` |
| `isSecure()` | `true` |
| `getServerName()` | `orders.example.test` |
| `getServerPort()` | `443` |

This is the expected outcome of a **correct topology**. If users sit behind NAT/VPNs, the address may be the NAT/VPN IP. If the first hop mishandled headers, the Valve cannot reconstruct historical truth on its own.

## 9. `X-Forwarded-Proto` and HTTPS termination

### 9.1. Why Scheme matters

If TLS ends at the proxy, Tomcat sees only internal HTTP. Without trusted forwarded metadata:

```text
getScheme() = http
isSecure()  = false
getServerPort() = 8080
```

This can cause:

- Application redirects to `http://...` instead of `https://...`.
- Login/SSO callback URLs with the wrong scheme.
- Redirect loops between proxy and Tomcat.
- Wrong application decisions regarding `Secure` cookies or HTTPS policies.
- Logs/metrics misclassifying access channels.
- Frameworks omitting HSTS because requests look insecure.

A properly configured `RemoteIpValve` restores these Servlet properties from a trusted source. However, seeing `isSecure=true` proves only **metadata trusted under the proxy contract**, not that Tomcat encrypted all network hops itself.

### 9.2. Multi-value entries in `X-Forwarded-Proto`

In Tomcat 11, if `protocolHeader` appears multiple times or contains multiple comma-separated values per HTTP rules, **all** values must match `protocolHeaderHttpsValue` (default `https`) for the request to be treated as HTTPS. If any value differs, the Valve treats it as HTTP.

Examples:

| Header at Tomcat | Result per rule |
|---|---|
| `X-Forwarded-Proto: https` | HTTPS |
| `X-Forwarded-Proto: https, https` | HTTPS |
| `X-Forwarded-Proto: http` | HTTP |
| `X-Forwarded-Proto: https, http` | HTTP |
| Missing header | Do not assume automatic upgrade to HTTPS |

In practice, have **trusted proxies emit a single normalized value** rather than sending multi-value chains that complicate scheme inference.

### 9.3. `protocolHeaderHttpsValue` for other environments

Some legacy proxies use `X-Forwarded-Ssl: on` or `Front-End-Https: on`. You can configure:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.24.1.10/32"
       protocolHeader="X-Forwarded-Ssl"
       protocolHeaderHttpsValue="on" />
```

Do this only if the proxy genuinely **strips/overwrites** this header and the value reflects client TLS. Never hardcode `on` for unencrypted HTTP requests.

### 9.4. Default ports when `X-Forwarded-Port` is absent

Tomcat's `RemoteIpValve` defaults to:

- `httpsServerPort=443` when protocol indicates HTTPS and no port header is present.
- `httpServerPort=80` when protocol indicates HTTP and no port header is present.

If the frontend serves HTTPS on a port other than 443—such as `8443`—use `portHeader="X-Forwarded-Port"` with a proxy-verified value, or configure `httpsServerPort` to match your topology.

### 9.5. Do not treat `X-Forwarded-Proto` as authentication evidence

If any client can send `X-Forwarded-Proto: https` directly to a Connector Tomcat trusts as a proxy, the application can falsely believe the connection used HTTPS. Therefore:

1. Block unauthorized direct connections.
2. Restrict internal/trusted proxy CIDRs.
3. Have the first proxy overwrite the scheme header.
4. Test endpoints generating absolute redirects and secure cookies.
5. If connection confidentiality is required inside the backend, use HTTPS/mTLS between hops.

## 10. Host and port: preventing Host header injection

### 10.1. `hostHeader` and `portHeader` are disabled by default

Tomcat 11 leaves `hostHeader` and `portHeader` as `null` by default. That means it does not automatically trust any `X-Forwarded-Host` or `X-Forwarded-Port` unless you specify the corresponding header names.

Example enabling them only after proxy normalization:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.24.1.10/32"
       protocolHeader="X-Forwarded-Proto"
       hostHeader="X-Forwarded-Host"
       portHeader="X-Forwarded-Port" />
```

### 10.2. What can Host header injection affect?

If a proxy forwards an arbitrary client-sent hostname verbatim:

```http
Host: attacker.example.test
X-Forwarded-Host: attacker.example.test
```

the application may generate:

- Password reset links pointing to the attacker's host.
- Redirects to external domains.
- Invalid OAuth/OIDC callbacks.
- Wrong hostnames in emails or PDFs.
- `Location` headers exposing internal or disallowed hostnames.
- Cache poisoning if cache keys fail to distinguish hostnames properly.

Proxy network trust alone **is not enough**: the proxy must validate that the requested hostname is organization-approved.

### 10.3. Canonical host allowlist

In Nginx or your LB, each virtual host should accept only valid domain names. Requests to unknown Hosts should be caught by a default server/vhost that does not serve sensitive applications.

When only one domain exists, a simple approach is pinning the public host inside the appropriate server block:

```nginx
proxy_set_header Host orders.example.test;
proxy_set_header X-Forwarded-Host orders.example.test;
proxy_set_header X-Forwarded-Port 443;
```

In multi-tenant or multi-hostname systems, use a verified mapping/allowlist rather than passing raw client `Host` values to the backend without policy.

### 10.4. Connector `proxyName`/`proxyPort` vs. `RemoteIpValve`

A Tomcat Connector can declare:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           proxyName="orders.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

This is a **static** configuration when a Connector always sits behind one fixed frontend. It does not parse an XFF trust chain like `RemoteIpValve`.

| Approach | When appropriate | Risk if misused |
|---|---|---|
| `proxyName/proxyPort`, `scheme/secure` | Connector exclusively serves one trusted public host/scheme | If backend accepts direct HTTP, every request may appear as HTTPS/public host |
| `RemoteIpValve` | Multiple proxies/hostnames/protocols with controlled forwarded headers | Trusting wrong IP/headers causes spoofing |
| Intentional combination | Certain tested complex topologies | Static and dynamic values conflict, hard to debug |

Do not try to "fix a redirect loop" by enabling all static and dynamic options at once without establishing a single source of truth for scheme/host/port.

## 11. Which requests can affect an IP allowlist?

### 11.1. Client address and peer address are two separate criteria

An application may require two policies:

- Only **the organization's proxies** may connect to the backend Connector.
- Only **users from an approved subnet** may access the admin page.

These two rules inspect two different addresses:

| Question | Address to inspect |
|---|---|
| Who is allowed to send forwarded headers to Tomcat? | TCP peer/proxy identity + network ACL |
| Is the end client in the client IP allowlist? | `RemoteIpValve`-derived client address, after trust chain validation |
| Is the client logged in with the right role? | Application identity/authorization, not IP alone |

Do not treat `RemoteIpValve` as proof that a client is authenticated.

### 11.2. Valve ordering matters greatly

Tomcat docs advise placing `RemoteIpValve` **before** Remote Address/Host Valves so client-IP policies see the adjusted address.

Conceptual example:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10.24.1.10/32"
           remoteIpHeader="X-Forwarded-For"
           protocolHeader="X-Forwarded-Proto" />

    <!-- When this policy intends to check the resolved client IP. -->
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="203.0.113.0/24" />

    <Host name="localhost" appBase="webapps"/>
</Engine>
```

This example only illustrates ordering; do not apply sample CIDRs to real traffic. `RemoteCIDRValve` checks IPv4/IPv6 CIDRs and is preferred over `RemoteAddrValve`, which is deprecated in Tomcat 11.

### 11.3. Checking the real peer with `usePeerAddress`

Tomcat 11's `RemoteCIDRValve` has `usePeerAddress="true"` to evaluate the **connection peer** IP instead of the IP transformed by `RemoteIpValve`.

Example policy restricting backend access to the proxy:

```xml
<Valve className="org.apache.catalina.valves.RemoteCIDRValve"
       usePeerAddress="true"
       allow="10.24.1.10/32" />
```

However, this policy cannot replace a firewall: rejected requests still reach the HTTP layer and consume resources. Apply network ACLs first and use the Valve only as defense in depth.

If the same `Engine` serves internal health checks, public users, and admin endpoints, scope rules carefully so valid paths are not blocked inadvertently.

### 11.4. An IP allowlist is insufficient to protect admin endpoints

A client behind a VPN or proxy may share an IP with many users. Conversely, mobile clients change IPs frequently.

For sensitive endpoints, enforce authentication, authorization, MFA, auditing, and rate limiting. An IP allowlist is only an auxiliary signal or network barrier, not an identity replacement.

## 12. `AccessLogValve` and IP addresses after `RemoteIpValve`

### 12.1. Why does the access log still show the proxy IP?

This behavior often causes confusion:

- `RemoteIpValve` modifies the request **while the request is being processed**.
- On completion, the Valve may restore the original request values.
- Access logging typically runs after the Valve has restored them.
- Therefore, enabling `RemoteIpValve` alone does not guarantee the access log prints the resolved client IP.

Tomcat provides **request attributes** to pass the resolved address, host, protocol, and port to the `AccessLog` implementation.

### 12.2. Two `requestAttributesEnabled` flags in two places

| Setting | Tomcat 11 default | Meaning |
|---|---|---|
| `RemoteIpValve.requestAttributesEnabled` | `true` | Populates attributes so access loggers can read the resolved remote values |
| `AccessLogValve.requestAttributesEnabled` | `false` | Controls whether `AccessLogValve` reads those attributes instead of the original request |

Because **the two defaults differ**, it is easy to assume everything is enabled while logs still show the proxy IP.

### 12.3. Example `AccessLogValve` logging the resolved client IP

```xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="access_log"
           suffix=".txt"
           requestAttributesEnabled="true"
           pattern="%a %l %u %t &quot;%r&quot; %s %b" />
</Host>
```

In XML, `&quot;` represents quotation marks in the pattern. When `RemoteIpValve` and the proxy trust chain are correct, `%a` in the access log reflects the resolved client IP instead of the TCP peer.

Access log values should not be treated as proof of user identity; they are operational data normalized under a trust policy.

### 12.4. Related request attributes

Tomcat documents these request attributes:

```text
org.apache.catalina.AccessLog.RemoteAddr
org.apache.catalina.AccessLog.RemoteHost
org.apache.catalina.AccessLog.Protocol
org.apache.catalina.AccessLog.ServerPort
org.apache.tomcat.remoteAddr
```

These attributes integrate with access logging and the Manager. Do not set or modify them from application Servlets to alter security logs.

### 12.5. Risks of logging raw XFF

If you log:

```text
client=203.0.113.42
xff=127.0.0.1, 203.0.113.42
```

the raw XFF string can contain attacker-supplied segments that are sometimes very long or nonsensical. If you need raw headers for diagnostics:

- Limit length and format.
- Distinguish raw/untrusted from normalized/trusted fields.
- Avoid putting raw headers into metric labels.
- Never use raw XFF as truth for security analytics.
- Store logs in systems with proper access controls and retention limits.

## 13. Testing with a Servlet in staging

### 13.1. Endpoint that only reads post-processing values

Servlet example on Tomcat 10/11 (Jakarta Servlet API):

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/_lab/request-origin")
public final class RequestOriginServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");

        response.getWriter().println(
                "remoteAddr=" + request.getRemoteAddr());
        response.getWriter().println(
                "scheme=" + request.getScheme());
        response.getWriter().println(
                "secure=" + request.isSecure());
        response.getWriter().println(
                "serverName=" + request.getServerName());
        response.getWriter().println(
                "serverPort=" + request.getServerPort());
        response.getWriter().println(
                "localPort=" + request.getLocalPort());
    }
}
```

**Use only in staging or on access-restricted diagnostic paths.** IP addresses may constitute personal data. Never expose endpoints publicly that reveal topology, internal config, cookies, tokens, or raw forwarded headers.

On Tomcat 9, change `jakarta.servlet.*` imports to `javax.servlet.*`; Java SE APIs like `java.io.IOException` keep the same package.

### 13.2. Normal request test

Send an HTTPS request through Nginx to `https://orders.example.test/_lab/request-origin` from a browser/curl client with a known observed IP.

Expected:

```text
remoteAddr=203.0.113.42
scheme=https
secure=true
serverName=orders.example.test
serverPort=443
localPort=8080
```

`getLocalPort()` remains the listening connection port in some topologies; by default `RemoteIpValve` does not alter local port unless configured to do so. Verify that `getScheme/isSecure/getServerPort` reflect the public protocol accurately.

### 13.3. Spoofing test at public ingress

Run from an organization-controlled staging environment:

```bash
curl --silent --show-error \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example.test' \
  -H 'X-Forwarded-Port: 1234' \
  https://orders.example.test/_lab/request-origin
```

If Nginx is configured as in section 8, client-supplied headers are overwritten before reaching Tomcat. The output must reflect the true client IP observed by Nginx, HTTPS scheme, valid hostname, and port 443—**not** localhost, HTTP, or the test client's injected domain.

This is a defensive test on an authorized system; never run against real endpoints holding sensitive data or other people's IPs.

### 13.4. Direct backend connection test

In staging, try connecting from **an un-allowlisted source** to the backend:

```bash
# Internal test path, if permitted by network policy.
curl --silent --show-error \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: https' \
  http://10.24.0.15:8080/_lab/request-origin
```

The **preferred** result is that the firewall/NetworkPolicy blocks the connection. If a lab intentionally allows the connection to test the Valve, `RemoteIpValve` must not trust headers sent by a peer outside the allowlist.

Never disable production firewalls just to run this test.

### 13.5. Multi-hop chain test

Use a staging setup with a simulated CDN/LB or real proxy chain:

```http
X-Forwarded-For: 203.0.113.42, 198.51.100.20, 10.24.1.11
X-Forwarded-Proto: https
```

Verify:

- Each hop was produced by the expected proxy.
- The peer closest to Tomcat is in an allowed CIDR.
- `internalProxies` and `trustedProxies` pick the right client/proxy boundary.
- When an untrusted hop is inserted, the Valve stops at that hop.
- Scheme resolves accurately both when `X-Forwarded-Proto` is `https` and when values mismatch.

Do not inspect only `getRemoteAddr()` while ignoring how hops constructed the headers.

## 14. Common operational errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Servlet always sees proxy IP | `RemoteIpValve` misplaced; peer doesn't match; proxy omits XFF | Check `Engine`/`Host`/`Context`, peer CIDR, and headers |
| Servlet sees `127.0.0.1` for external Internet clients | Client-sent XFF entered trust chain or allowlist too broad | Check ingress sanitization and private network access |
| Access log shows proxy IP while Servlet is right | `AccessLogValve.requestAttributesEnabled` is still `false` | Enable on `AccessLogValve` and check logs |
| `isSecure()=false` despite browser HTTPS | Proxy doesn't set XFP properly; multi-value; peer mismatch | Check `X-Forwarded-Proto`, proxy TLS hop |
| Redirect to `http://...:8080` | Scheme/host/port not restored properly | Check `protocolHeader`, `hostHeader`/`portHeader`, or Connector proxy settings |
| HTTPS redirect loop | Proxy and Tomcat disagree on scheme | Check external/backend connections and sanitized headers |
| Password reset link has foreign host | Blindly trusting `X-Forwarded-Host` or client `Host` | Enforce `Host` allowlist at ingress and app |
| IP allowlist bypassed | Policy reads raw XFF or trusted peers too broad | Check CIDRs, `RemoteCIDRValve`, firewall |
| CDN IP appears instead of client IP | Nginx sees CDN as peer without CDN trust config | Check upstream headers and CDN real-client logic |
| One node shows right IP, another wrong | Backend configs or proxy chains differ | Diff effective config/ACLs per node |
| IPv6 client IP wrong | Incompatible IPv6 format/parser/ranges | Check IPv6 CIDRs, access logs, and test IPv6 clients |
| `Forwarded: for=...` header has no effect | Using RFC 7239 with default XFF parser | Have proxy convert to Tomcat-supported header format |
| Tomcat Manager logs wrong IP | Attributes or logging not enabled properly | Check `RemoteIpValve`/`AccessLog` request attrs |
| Proxy works, direct backend also reachable | Backend port exposed on network | Block via firewall/NetworkPolicy, bind internally |
| Rate limit behaves wrongly | TCP peer vs. client IP confusion | Verify where limits apply and the trust chain |

## 15. Attacks and risks you cannot ignore

### 15.1. IP spoofing via forwarded headers

An attacker sends `X-Forwarded-For: 10.0.0.1` to bypass an IP allowlist. Risk rises if the first proxy appends headers rather than overwriting, or Tomcat treats an entire untrusted private subnet as `internalProxies`.

Mitigation: sanitize at ingress, pin proxy CIDRs, block origin bypass, and enforce real authorization on sensitive endpoints.

### 15.2. Host header injection

An attacker sends a chosen `X-Forwarded-Host`. If the app generates links from it, emailed URLs or redirects can point to the attacker's domain.

Mitigation: enforce allowed Hosts at the edge, use only proxy-verified forwarded hosts, and never construct password-reset URLs from untrusted input.

### 15.3. Scheme spoofing

An attacker tricks the app into thinking HTTP is HTTPS. This can undermine cookie and redirect logic if real TLS is missing at the public edge.

Mitigation: proper TLS termination, block raw XFP passthrough, forbid direct backend access, and evaluate mTLS for internal hops.

### 15.4. Skewed IP reputation and attribution

If logs record client-asserted addresses as true IPs, operators may block innocent users, corrupt rate limits, or reach unreliable incident conclusions.

Mitigation: log proxy hops, normalized client IPs, correlation IDs, and data provenance; protect audit logs with integrity controls.

### 15.5. Malformed header chains

Headers may be excessively long, contain non-IP strings, appear in multiple duplicate lines, or hold invalid address ranges. Never parse with `split(",")[0]` in application code.

Mitigation: limit header sizes at the proxy, overwrite inbound headers, use `RemoteIpValve` in Tomcat, and monitor anomalies via sanitized logs.

### 15.6. Internal networks are not trusted by default

Zero-trust networking emphasizes per-workload authorization, even inside the same VPC. Other containers in the same cluster should not implicitly hold permission to impersonate the edge proxy. Never grant all of `10.0.0.0/8` authority to dictate remote IP, scheme, and host unnecessarily.

## 16. `RemoteIpValve` in load-balanced clusters

### 16.1. What changes with multiple Tomcat nodes?

```text
            Public clients
                  |
             CDN / Edge LB
                  |
        +---------+---------+
        |                   |
     Nginx A             Nginx B
        |                   |
   +----+----+         +----+----+
   |         |         |         |
 Tomcat 1  Tomcat 2  Tomcat 3  Tomcat 4
```

In a cluster:

- Each Tomcat node must have an allowlist of **the proxies allowed to connect to it**.
- Never treat Tomcat nodes' own IPs as proxy IPs, since nodes are not the TCP peer of incoming requests.
- When topology changes, update CIDRs/NetworkPolicies alongside configuration releases.
- All reverse proxies must enforce the identical header contract.
- LB session affinity or routing cookies are separate from `RemoteIpValve`.

### 16.2. Sticky sessions are not client IP trust

Sticky sessions attempt to route a client to the same backend to retain local `HttpSession`. They usually rely on cookies or session routes. `RemoteIpValve` serves only to resolve request address/scheme/host/port.

Do not use the resolved client IP as the sole sticky key across large mobile/CDN NAT networks when session stability is required. If using route cookies, protect sessions and avoid sending cookies over unencrypted HTTP.

### 16.3. PROXY protocol differs from `X-Forwarded-For`

Some L4 LBs use the **PROXY protocol** to pass source IP information at the transport layer, not as an HTTP header.

- `RemoteIpValve` processes HTTP forwarded headers, not raw PROXY protocol frames.
- Using PROXY protocol requires compatible Connector/proxy support and configuration.
- Do not send raw PROXY protocol bytes to a plain HTTP Connector expecting `RemoteIpValve` to parse them.

Verify which L4/L7 component owns client IP determination rather than mixing mechanisms haphazardly.

### 16.4. RFC 7239 `Forwarded` is not automatically identical to XFF

Standard form:

```http
Forwarded: for=203.0.113.42;proto=https;host=orders.example.test
```

`RemoteIpValve`'s `remoteIpHeader` expects an XFF-style address list and does not parse full RFC 7239 parameter syntax merely by changing the header name to `Forwarded`.

If your proxy emits `Forwarded`, translate/normalize it into headers Tomcat supports or use a well-tested integration.

## 17. Observability and auditing the trust boundary

### 17.1. Metrics to collect

- Rate of requests where client IP cannot be resolved due to peer/header mismatch.
- Rate of requests with `isSecure=false` arriving over public HTTPS.
- HTTP redirect loops, auth callback errors, or wrong public hosts.
- Direct backend traffic arriving outside the proxy allowlist (should be blocked).
- Anomalous forwarded headers at ingress.
- Discrepancies between edge access log IPs and Tomcat normalized IPs.
- 403 counts from IP restrictions, rate limits, and login failures.
- Configuration drift across Tomcat nodes.

Metric labels should not contain per-request client IPs or raw XFF due to extreme cardinality and personal data concerns.

### 17.2. Audit trails should distinguish data provenance

A helpful internal log record might include:

```text
timestamp=2026-11-28T12:00:00Z
requestId=<opaque-id>
service=orders
edgePeer=<observed-edge-peer>
tomcatPeer=<observed-tomcat-peer>
normalizedClientIp=<validated-client-ip>
publicScheme=https
publicHost=orders.example.test
status=200
trustPolicyRevision=proxy-chain-v3
```

This is an illustrative schema, not a default Tomcat format. IP fields must be stored according to your organization's privacy, access control, and retention policies.

### 17.3. Never use forwarded headers as the sole security evidence

During incident response, cross-reference:

1. Reverse proxy/CDN access logs.
2. Tomcat access logs with request attributes enabled.
3. Network connection logs and firewall/security group events.
4. Trace/correlation IDs.
5. Identity authentication/authorization records.

If an untrusted header conflicts with network connection logs, never prioritize the header by default.

## 18. Hands-on troubleshooting of a real-world bug

### 18.1. Symptoms

The `orders` system runs over HTTPS, yet:

- Redirect URLs return `http://orders.example.test:8080/login`.
- Servlets report `isSecure=false`.
- Tomcat access logs show only `10.24.1.10`.
- Some test requests with forged XFF change the client IP.

### 18.2. Narrowing down

**Step 1 — Draw the topology.** Identify whether CDN/LB/Nginx sit before Tomcat, where TLS terminates, and Tomcat's real TCP peer.

**Step 2 — Check ingress proxy.** Are XFF/XFP/XFH/XF-Port overwritten or appended; can clients bypass the CDN?

**Step 3 — Check Tomcat `RemoteIpValve`.** Is it placed on the right `Engine`/`Host`/`Context`? Is peer `10.24.1.10` properly in `internalProxies`? Is the list too broad?

**Step 4 — Check protocol.** Does the proxy header say `https` or `http`? If multi-valued, are all values `https`?

**Step 5 — Check host/port.** Are `hostHeader`/`portHeader` enabled? Is the `Host` allowlisted at the proxy?

**Step 6 — Check access log.** Is `RemoteIpValve.requestAttributesEnabled=true` active; is `AccessLogValve.requestAttributesEnabled=true` set? If not, logs may still record the raw peer.

**Step 7 — Spoofing test.** Send forged headers to public ingress in staging; do Servlet values change based on client input?

**Step 8 — Direct backend test.** Test from outside the allowed proxy list; connections must be blocked or the Valve must reject metadata if lab routing permits connection.

**Step 9 — Change one layer at a time.** Update configuration, restart the affected Tomcat instance if required, and retest endpoints and access logs.

### 18.3. Expected outcome after remediation

- `getRemoteAddr()` reflects the client/proxy outside the proper trust boundary.
- `getScheme()=https`, `isSecure()=true`, and `getServerPort()=443` over public HTTPS.
- Client-forged headers do not alter these values.
- Redirects and login callbacks use the right domain and scheme.
- Access logs contain verified client IPs and correlation IDs.
- Backend Connectors are unreachable from the Internet.
- All Tomcat nodes share the same accurate infrastructure trust policy.

## 19. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Taking first XFF element in a Servlet | Easily trusts spoofed client IP | Use `RemoteIpValve` and a trust chain |
| Setting `internalProxies=".*"` | Trusts every peer | Pin real proxy CIDRs |
| Keeping default private ranges on multi-tenant networks | May trust non-proxy workloads | Restrict internal/trusted proxies |
| Allowing anyone to reach port 8080 | Bypasses ingress security | Firewall/NetworkPolicy and internal bind |
| First Nginx unconditionally uses `$proxy_add_x_forwarded_for` | May keep forged XFF from public clients | Overwrite XFF at the trust boundary |
| Trusting client-sent `$http_x_forwarded_proto` | HTTPS spoofing | Emit from actual TLS endpoint |
| Trusting `$http_x_forwarded_host` | Host header injection | Host allowlist and proxy normalization |
| Treating CDN IP as browser IP | Wrong attribution/rate limiting | Normalize at edge/CDN trust boundary |
| Omitting `hostHeader` while expecting forwarded host | Wrong redirect hostname | Enable under control or use Connector `proxyName` |
| Omitting `portHeader` with non-standard public port | Links contain wrong port | Trusted port header or configured port |
| Multi-value scheme mixes `http` and `https` | Tomcat treats as HTTP | Proxy emits one clean value |
| `RemoteIpValve` right but `AccessLogValve` wrong | Access log records proxy IP | Enable `requestAttributesEnabled=true` on `AccessLogValve` |
| Placing `RemoteCIDRValve` before `RemoteIpValve` for client IP filtering | Matches proxy instead of client | Fix order and clarify target |
| Confusing `usePeerAddress` and client IP | Blocks wrong IP or bypasses policy | Separate peer/proxy from client |
| Running `RemoteIpFilter` alongside Valve untested | Double header processing | Choose one primary mechanism |
| Simply changing `remoteIpHeader="Forwarded"` | Parser doesn't read RFC 7239 params as hoped | Normalize headers at proxy |
| Treating `RemoteIpValve` as SSO or mTLS | No real identity authentication | Separate authentication/authorization |
| Putting raw XFF into metric labels | PII exposure and high cardinality | Log boundedly; use normalized fields |
| Using documentation CIDR examples in production | Wrong proxy identity | Obtain real CIDRs from infrastructure |

## 20. Production deployment checklist

### Infrastructure and trust boundary

- [ ] Accurate diagram of browser → CDN → LB → proxy → Tomcat hops exists.
- [ ] Real TCP peer of every Tomcat Connector is known.
- [ ] Backend ports are open only to authorized proxies.
- [ ] No unintended origin bypass exists.
- [ ] Plan exists to update CIDRs when proxies scale or change subnets.
- [ ] TLS termination and backend encryption meet policy.
- [ ] The first proxy sanitizes all relevant forwarded headers.

### `RemoteIpValve`

- [ ] Valve is placed at the right `Engine`/`Host`/`Context` level.
- [ ] `internalProxies` contains only real internal proxies.
- [ ] `trustedProxies` contains only genuinely trusted proxies needing trace logging.
- [ ] CIDRs preferred over legacy regexes.
- [ ] `remoteIpHeader` matches the header emitted by the proxy.
- [ ] `protocolHeader` and `protocolHeaderHttpsValue` match the frontend.
- [ ] `hostHeader`/`portHeader` enabled only when the proxy validates hostname/port.
- [ ] No allow-all CIDRs/regexes used.
- [ ] Filter and Valve not both enabled for the same function without explicit design.
- [ ] Scheme/host/port seen by Servlets match public HTTPS.

### Access logging and IP policies

- [ ] `RemoteIpValve.requestAttributesEnabled` has its intended value.
- [ ] `AccessLogValve.requestAttributesEnabled=true` when resolved client IP is required.
- [ ] Both proxy and backend logs exist for incident correlation.
- [ ] Network peer allowlist distinguished from client IP allowlist.
- [ ] Client-IP filtering Valves placed after `RemoteIpValve`.
- [ ] Real peer checks use network ACLs and `usePeerAddress` appropriately.
- [ ] Rate limiters never rely on raw client-sent XFF.
- [ ] Logs/metrics do not leak tokens, cookies, or PII.

### Testing and operations

- [ ] HTTPS requests via proxy report `secure=true`, `scheme=https`.
- [ ] HTTP requests, if permitted, report the proper scheme.
- [ ] Forged XFF/Proto/Host/Port from clients cannot alter results.
- [ ] Direct backend connections from untrusted peers are blocked or distrusted.
- [ ] Two-hop/multi-hop chains stop at the hop outside the trust boundary.
- [ ] Redirects/login callbacks use valid domains/ports.
- [ ] Tomcat and proxy access logs are consistent with topology.
- [ ] Tested IPv4, IPv6, CDN, multi-node, and failover scenarios.
- [ ] Every config change has review, rollback, and documented trust policy revision.
- [ ] Cross-checked docs for the exact Tomcat version.

## 21. Key takeaways

- `RemoteIpValve` lets Tomcat understand a proxied client's **remote IP, scheme, secure flag, and server host/port** when supplied with trusted forwarded headers.
- All `X-Forwarded-*` headers start as HTTP inputs that clients can spoof.
- **The TCP peer must belong to internal/trusted proxies** before the Valve uses forwarded metadata per its rules.
- The XFF algorithm traverses **right-to-left**, stepping past trusted proxies and stopping at the first untrusted hop.
- `internalProxies` skips internal hops; `trustedProxies` records trusted hops into `proxiesHeader`.
- Tomcat 11's default `internalProxies` covers broad private/loopback ranges; production should pin exact proxy CIDRs.
- **The first proxy** must strip/overwrite client-sent forwarded headers, including IP, proto, host, and port read by the Valve.
- `X-Forwarded-Proto` counts as HTTPS only when all values satisfy `protocolHeaderHttpsValue`.
- `hostHeader` and `portHeader` are off by default; never trust client hosts without an allowlist.
- `proxyName`/`proxyPort` represent static Connector config, unlike `RemoteIpValve`, which relies on trusted headers.
- `RemoteIpValve.requestAttributesEnabled` defaults to `true`; **`AccessLogValve`** defaults to `false` and must be enabled to log resolved IPs.
- Distinguish **proxy peer IP**, **resolved client IP**, and **authenticated user identity**.
- `RemoteIpValve` does not replace network ACLs, authn/authz, mTLS, or session-aware load balancing.
- Test public paths, backend paths, multi-hop chains, spoofed requests, and failover before considering a setup secure.

## Official references

This lesson uses defaults and rules from **Apache Tomcat 11.0.29** (2026-11-09), verified **2026-11-28**. For Tomcat 9, 10.1, or other patch versions, consult the corresponding Configuration Reference because attributes, defaults, and allowlist syntax can change.

- [Apache Tomcat 11 — Valve Component: Remote IP Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html#Remote_IP_Valve)
- [Apache Tomcat 11 — RemoteIpValve API Documentation](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/valves/RemoteIpValve.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Apache Tomcat 11 — HTTP Connector Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Remote CIDR Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html#Remote_CIDR_Valve)
- [Apache Tomcat 11 — Access Log Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html#Access_Log_Valve)
- [Apache Tomcat 11 — RemoteIpFilter](https://tomcat.apache.org/tomcat-11.0-doc/config/filter.html#Remote_IP_Filter)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Load Balancer How-To](https://tomcat.apache.org/tomcat-11.0-doc/balancer-howto.html)
- [NGINX — proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [NGINX — realip module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
