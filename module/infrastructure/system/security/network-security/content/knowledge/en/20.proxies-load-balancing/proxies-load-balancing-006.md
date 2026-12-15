# Header Forwarding and X-Forwarded-For Controls: Identifying Clients Behind Reverse Proxies

## 1. Why Is Header Forwarding a Security Issue?

In modern infrastructure, requests rarely travel straight from a browser to an application. They pass through **CDNs, WAFs, reverse proxies, load balancers, ingress controllers, API gateways, or service meshes**. Each hop may terminate TLS, select backends, enforce policies, and pass request metadata onward via **HTTP headers**.

When the TCP connection hitting the application comes from a reverse proxy, the IP address observed at the application's **socket peer** is the proxy's IP—not the client IP that reached the outer boundary. Deployments therefore use `X-Forwarded-For` (XFF) to pass along traversed addresses. However, **HTTP request headers can be fabricated by clients**. If an application trusts any XFF value without verifying the network path, an attacker can spoof a "client IP" in logs, evade rate limits, or attempt to confuse access controls.

For instance, a direct client might send:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
X-Forwarded-For: 10.9.9.9
~~~

`10.9.9.9` is just **text in a header**; it proves nothing about the machine owning that IP. An application can treat forwarded metadata as trustworthy **only when the transport path and intermediate proxies are properly controlled**.

This topic belongs to the **Proxies, Reverse Proxies, and Load Balancing** chapter of **SECURITY_NETWORK_SECURITY**. Header forwarding controls connect directly to firewalls and segmentation, VPNs, IDS/IPS, NAC, DNS, TLS termination, load balancing, and access monitoring: the network layer restricts who can connect to proxies; proxies sanitize and rebuild headers; and applications consume a **normalized client identity** consistently.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between **socket peer IP**, **verified client IP**, **X-Forwarded-For**, and proxy hop chains.
2. Interpret `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto`, `X-Forwarded-Host`, and `Forwarded` headers along with their limits.
3. Describe the **trust boundary**: trusted edge creates headers, intermediate proxies append, and backends trust only authorized hops.
4. Identify flaws such as **XFF spoofing, direct-to-origin bypass, host/proto header poisoning, overly broad trust-proxy configs, and misleading logs**.
5. Understand Nginx directives including `proxy_set_header`, `$proxy_add_x_forwarded_for`, `real_ip_header`, `set_real_ip_from`, and `real_ip_recursive`.
6. Apply equivalent principles to apps/frameworks, CDNs, Kubernetes ingress, and load balancers without conflating vendor behaviors.
7. Build test matrices covering valid vs. spoofed headers and measure impact on rate limiting, WAF, auditing, and application behavior.

> **Practice boundaries:** domains like `example.test` and IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are illustrative only. Custom-header tests must run solely against **authorized labs or owned services**. Never use these examples to bypass rate limits, circumvent IP allowlists, or corrupt logs on third-party services.

## 2. From TCP Peer to Trusted Client Address

### 2.1. Multi-Hop Model

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.24"] --> E["CDN/WAF edge<br/>203.0.113.10"]
    E --> L["Load balancer<br/>10.20.0.10"]
    L --> P["Reverse proxy<br/>10.20.0.20"]
    P --> A["Application<br/>10.30.0.30"]
    F["Firewall / origin ACL"] -. "Allow trusted hops only" .-> P
    P -. "Normalized headers" .-> A
~~~

In this diagram:

- **Actual client:** `198.51.100.24`, an illustrative edge-observed peer address—not necessarily a single end user due to NAT, CGNAT, or corporate proxies.
- **Edge:** receives external connections and starts the **chain of trust**. The edge must determine the true incoming peer and sanitize untrusted incoming headers.
- **Load balancer:** receives requests from the edge and may append the peer it directly observes.
- **Reverse proxy:** forwards requests and validated metadata onward to the application.
- **Application:** sees the reverse proxy as its socket peer; never use arbitrary headers as network identity without hop verification.

### 2.2. Commonly Confused Values

| Value | Source of information | Trustworthy immediately? | Intended use |
|---|---|---|---|
| **TCP peer IP / remote address** | Source address of incoming transport connection | Accurate for the **direct connection peer**, **not necessarily the end user** | Verifying connection source, trust boundaries |
| **`X-Forwarded-For`** | Header sent by clients or proxies | **No**, unless sender and hop chain are verified | Propagating IP chains across proxies |
| **`X-Real-IP`** | Implementation-specific header, typically one IP | **No** if received from untrusted zones | Single client IP asserted by a trusted proxy |
| **`Forwarded`** | RFC 7239 standardized header | **No** without matching trust policy | Standard syntax for `for`, `by`, `proto`, `host` |
| **System-verified IP** | Output of trusted-proxy algorithm and verified connections | Usable for designed purposes within NAT/proxy limits | Logging, abuse detection, certain rate limits |
| **User/service identity** | Login session, token, mTLS, or identity protocol | Governed by dedicated authentication/authorization | Business access control |

**Key point:** an IP address is a **network signal**, not high-assurance user identity like authentication. Many users share a public IP via NAT; mobile devices switch IPs; VPNs and proxies legitimately mask device addresses.

### 2.3. What Happens Without Headers?

If an app sees only socket peer `10.20.0.20` with no original-client mechanism, it knows only **which proxy connected**. In some deployments, L4 LBs pass peer metadata via **PROXY protocol** (a non-HTTP mechanism), or network layers preserve source IP directly.

Never **guess** client IP from arbitrary HTTP fields. Without a verified trust chain, record the actual socket peer, mark client IP as **unknown/unverified**, and fix the architecture to establish a trusted metadata path.

## 3. What Is X-Forwarded-For?

### 3.1. Common Syntax

`X-Forwarded-For` is a **de facto HTTP header**, lacking the formal grammar specification of RFC 7239 `Forwarded`. Its typical form is a comma-separated list of IP addresses:

~~~http
X-Forwarded-For: 198.51.100.24, 203.0.113.10, 10.20.0.10
~~~

In a pipeline **verified to follow append rules**, each proxy appends the **direct peer IP it observed** to the end of the list. Thus:

- Leftmost entries generally reflect earlier hops or the client recorded by the first proxy.
- Rightmost entries reflect intermediate proxies added later.
- However, **clients can inject a fake prefix**, and proxies may **overwrite, append, normalize, or omit** the header depending on configuration.

**Never rely on "the first element is always the real IP."** Instead: the accepted IP depends on the **direct connection source, the trusted proxy list, and how each hop processes the header**.

### 3.2. A Properly Constructed Chain

~~~text
Scenario: client uses no external proxy and all trusted hops behave properly.

1. Client 198.51.100.24 -> Edge 203.0.113.10
   Edge overwrites/normalizes XFF to:
     X-Forwarded-For: 198.51.100.24

2. Edge -> Load balancer 10.20.0.10
   LB observes peer 203.0.113.10 and appends:
     X-Forwarded-For: 198.51.100.24, 203.0.113.10

3. LB -> Reverse proxy 10.20.0.20
   Reverse proxy observes peer 10.20.0.10 and appends:
     X-Forwarded-For: 198.51.100.24, 203.0.113.10, 10.20.0.10

4. Reverse proxy -> Application
   Socket peer at application: 10.20.0.20
   Received XFF: 198.51.100.24, 203.0.113.10, 10.20.0.10
~~~

This is an **idealized example** assuming the edge strips untrusted headers and trusted hops are listed accurately. Real environments include IPv6, NAT, customer proxies, service meshes, and gateways—never deduce identity by counting commas.

### 3.3. A Client Can Prepend a Spoofed Address on the Left

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
X-Forwarded-For: 10.9.9.9
~~~

If the edge **only appends** `198.51.100.24` without stripping incoming values, downstream components see:

~~~text
10.9.9.9, 198.51.100.24, 203.0.113.10, 10.20.0.10
~~~

An application reading **leftmost** mistakes `10.9.9.9` for the client IP, even though the caller typed it. A **trusted-chain** algorithm scanning right-to-left identifies `198.51.100.24` as the first untrusted entry; better still, have the **edge strip client-sent XFF** unless preserving an authenticated upstream chain is required.

### 3.4. Duplicate Headers and Invalid Values

HTTP messages can carry multiple headers with the same name or comma-separated values; merging/handling depends on HTTP version and parser. Inputs such as:

~~~http
X-Forwarded-For: 198.51.100.24
X-Forwarded-For: 10.9.9.9
~~~

or entries with whitespace, IPv6 brackets, weird tokens, empty items, excessive hops, or invalid IPs must be handled by a **tested parser and explicit policy**. Never write ad-hoc `.split(',')` code grabbing index zero without length/hop bounds. Reject malformed values or mark them **untrusted** per security policy—never fall back to arbitrary client-supplied text.

## 4. Trust Boundary: Trust Only Proxies You Control

### 4.1. Principle: "Trust the Hop, Not the String"

Validating an XFF chain is not checking whether "a string looks like a valid IP." The first question is always: **which socket peer sent this request?** If the peer is not inside your trusted boundary/allowlist, neither the proxy nor app should treat XFF from that peer as client identity.

Only when the socket peer is a trusted proxy should you evaluate **the contract that hop upholds**: did it strip untrusted XFF? Does it append exact peer IPs? Are sources network-restricted and TLS/mTLS-authenticated? Does it use `Forwarded` instead of XFF? Is an independent identity mechanism present?

~~~mermaid
flowchart TD
    A["Request reaches backend"] --> B["Read actual socket peer"]
    B --> C{"Is peer in trusted proxy set?"}
    C -- "No" --> D["Ignore request forwarded IPs"]
    C -- "Yes" --> E["Validate header per proxy contract"]
    E --> F{"Valid format and hop chain?"}
    F -- "No" --> G["Reject or mark untrusted per policy"]
    F -- "Yes" --> H["Walk chain right-to-left past trusted hops"]
    H --> I["Select nearest address outside trusted chain if found"]
    I --> J["Log peer + client IP with provenance"]
    D --> J
~~~

### 4.2. Right-to-Left Traversal: Conditional Model

To find the address **immediately outside the trusted proxy chain**:

1. Start from the **actual socket peer IP** hitting the backend.
2. If the peer is untrusted: **ignore XFF when determining client IP**.
3. If the peer is trusted: inspect XFF hops **from right to left**.
4. Skip hops verified as **trusted proxies** in your infrastructure.
5. Stop at the **first untrusted IP** and treat it as the **nearest external boundary address**, assuming the ingress edge maintained the contract.
6. If every entry is trusted or unparseable, apply an explicit **fallback policy** rather than guessing an arbitrary header IP is the end user.

In Section 3.3, if `10.20.0.20`, `10.20.0.10`, and `203.0.113.10` **are genuinely managed infrastructure**, right-to-left traversal yields `198.51.100.24` instead of the spoofed `10.9.9.9`.

> This algorithm **does not prove individual user identity**. If an external user routes through their own HTTP proxy ahead of your edge, the nearest IP outside your trust boundary is that external proxy's IP. Addresses preceding an external proxy remain untrusted without a separate trust agreement.

### 4.3. Trusted CIDRs Must Never Mean "The Whole Internet"

A dangerous misconfiguration sets trusted proxies to `0.0.0.0/0`, `::/0`, or trusts all requests simply because the server "sits behind a load balancer." Any reachable client can then **forge XFF and have the app accept it**.

Trusted ranges must match the **exact egress addresses of controlled proxies**, updated whenever topology changes. Never equate RFC1918 space with "trusted proxy": a VPN client, pod, or internal workstation **is not automatically a trusted proxy**.

### 4.4. Network Enforcement and Application Validation Must Work Together

Two complementary layers:

- **Network:** restrict direct backend access via firewalls, security groups, ACLs, mTLS, or platform controls so only approved edges/CDNs/LBs/proxies can connect; block direct origin exposure.
- **Application:** still verify the **socket peer**, parse strictly, bound hop counts, and honor the header contract.

Validating XFF in code while leaving the origin publicly exposed creates **direct-to-origin bypass**. Blocking origin ports via firewall while trusting client-injected strings from the edge creates **spoofed client identity**.

## 5. Key Edge Decision: Overwrite, Append, or Preserve?

### 5.1. Internet-Facing Edges Must Not Trust Incoming XFF

For the first edge receiving direct Internet connections without an agreed upstream trusted proxy, the cleanest, safest policy is:

1. Strip/overwrite all client-IP headers arriving from **untrusted clients**.
2. Set XFF strictly from the **peer address directly observed by the edge**.
3. Record untrusted incoming values only in a **controlled diagnostic field** if genuinely required, with privacy and log-injection protections.
4. Forward only over authorized channels and hostnames to backends.

~~~text
Client sends:
  Source socket IP  = 198.51.100.24
  X-Forwarded-For   = 10.9.9.9  (untrusted)

Edge rebuilds:
  X-Forwarded-For   = 198.51.100.24
~~~

If a CDN sits in front of your edge and you **need the original client IP**, the edge must **verify the socket peer actually belongs to the approved CDN**, read the CDN's designated client-IP header, validate its format, and **re-emit** verified metadata. Never blindly trust `CF-Connecting-IP`, `True-Client-IP`, `X-Real-IP`, or any vendor header arriving from an arbitrary Internet socket.

### 5.2. Intermediate Proxies May Append

Once traffic crosses a sanitizing edge, downstream proxies may append their observed **socket peer IP**, provided they strictly sit behind the trusted boundary and align with upstream header rules.

Never **blindly append** to a client-supplied string if downstream apps run `xff.split(',')[0]`. Every layer must uphold one **consistent contract** rather than inventing conflicting definitions of client IP.

### 5.3. Overwriting in the Wrong Place Erases Information

If an internal LB mid-pipeline **overwrites XFF with the CDN's IP**, the application loses the original client IP (unless carried in another verified field). That is typically an observability and rate-limiting bug rather than a cryptographic flaw. Document **which hop originates, which appends, and which normalizes**.

## 6. Related Forwarded Headers Beyond XFF

### 6.1. `X-Forwarded-Proto`

`X-Forwarded-Proto` typically conveys the protocol/scheme used by the client at the outer boundary, such as `https`:

~~~http
X-Forwarded-Proto: https
~~~

When a reverse proxy terminates TLS and speaks HTTP to the backend, the app sees an unencrypted local socket yet needs the **external request scheme** to emit HTTPS redirects/URLs and `Secure` cookies properly.

**Risk:** trusting a client-supplied `X-Forwarded-Proto: https` can mislead apps about connection security or break redirects and cookies. Trusted proxies must **derive it from the actual edge connection state**, rejecting arbitrary caller input.

### 6.2. `X-Forwarded-Host` and `X-Forwarded-Port`

~~~http
X-Forwarded-Host: shop.example.test
X-Forwarded-Port: 443
~~~

These help backends construct public URLs behind an ingress, yet affect **absolute links, password-reset emails, OAuth redirect URIs, callback URLs, and cache keys**. Trusting client-supplied host values enables **host header poisoning, open redirects, or cache confusion**.

Accept only **allowlisted hostnames**, normalized at the trusted proxy and checked against designed routes. Never build URLs containing sensitive tokens from an unverified forwarded host.

### 6.3. `X-Real-IP`

`X-Real-IP` normally carries a single proxy-assigned IP address:

~~~http
X-Real-IP: 198.51.100.24
~~~

It omits multi-hop provenance unlike a list in XFF. **The header name creates no inherent trust**; treat it strictly as a value **actively generated by a trusted proxy** after resolving client IP. If both `X-Real-IP` and XFF are present, define a single canonical source and mismatch policy.

### 6.4. Standardized `Forwarded` (RFC 7239)

RFC 7239 standardizes the `Forwarded` header with parameters like `for`, `by`, `proto`, and `host`:

~~~http
Forwarded: for=198.51.100.24;proto=https;host=shop.example.test
~~~

Multi-element example:

~~~http
Forwarded: for=198.51.100.24;proto=https, for=203.0.113.10;by=10.20.0.10
~~~

**Technical note:** RFC 7239 specifies strict quoting rules, IPv6 brackets, ports, tokens, `unknown`, and obfuscated identifiers. Not all proxies implement or parse it identically; use a **standards-compliant parser**, bound lengths, and verify the trust chain—never concatenate `Forwarded` and XFF strings carelessly.

`Forwarded` standardizes **syntax**, not proxy trustworthiness or spoofing resistance. Clients sending `Forwarded` directly can still forge values. Pick one **canonical source** at the boundary and define conflict handling.

## 7. Nginx: Overwriting XFF at an Internet-Facing Edge

### 7.1. Illustrative Config Pattern

When Nginx acts as the **edge directly accepting TCP connections from untrusted clients** with no upstream CDN/trusted proxy, configure it to **overwrite** XFF with `$remote_addr` instead of using `$proxy_add_x_forwarded_for` on the first hop.

~~~nginx
# LAB ONLY — illustrates an edge receiving direct client connections.
# Place inside an http{} block with valid TLS certs/secrets.
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/tls-lab/shop-chain.pem;
    ssl_certificate_key /etc/tls-lab/shop-key.pem;

    location / {
        # For a fixed public hostname, never forward arbitrary Host values.
        proxy_set_header Host shop.example.test;

        # CRITICAL: discard any XFF sent by the Internet client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP       $remote_addr;

        # Scheme observed on this edge connection.
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  shop.example.test;
        proxy_set_header X-Forwarded-Port  443;

        # Strip untrusted Forwarded headers from clients.
        proxy_set_header Forwarded "";

        proxy_pass http://10.20.0.10:8080;
    }
}
~~~

**Explanation:**

- `$remote_addr` is the peer Nginx sees, **unless previously rewritten by the `realip` module or similar config**. This example assumes `realip` is not enabled for untrusted sources.
- `$proxy_add_x_forwarded_for` takes any **existing XFF** and appends `$remote_addr`; using it directly at an Internet edge without prior stripping preserves forged prefixes.
- `$scheme` reflects the scheme Nginx received on **this** hop. If Nginx sits behind another TLS terminator speaking HTTP to Nginx, `$scheme` becomes `http`, not the public scheme; preserve public scheme only via a **trusted header contract**.
- `proxy_set_header Forwarded ""` clears incoming `Forwarded` values; inventory and sanitize vendor-specific proxy headers as well.
- The snippet proxies over HTTP purely to spotlight header directives. Where trust boundaries demand **internal encryption**, enable upstream TLS with **certificate verification**.

**Never copy directly into production.** Add TLS hardening, Host allowlists / default-server rejection, origin network locks, timeouts/body limits, WAF, logging, rate limiting, and version-specific testing.

### 7.2. When Nginx Is Not the First Edge

If Nginx sits behind a CDN/LB, `$remote_addr` is the **CDN/LB's IP**, not the client's. Blindly overwriting with `$remote_addr` hides client IPs from backends. Instead, **read the CDN/LB's client-IP header only after verifying the socket peer belongs to the provider's trusted ranges**, then re-emit clean XFF.

Providers use distinct headers and special behaviors for IPv6, edge workers, or chained proxies. Before configuring, verify:

1. The **socket peer IP** reaching Nginx belongs to trusted CDN/LB egress ranges with bypass paths blocked.
2. Which vendor header holds the client IP and under what conditions it is populated.
3. Whether the CDN strips client-sent XFF/Forwarded at its edge.
4. Fallback policy when the vendor header is missing or malformed so forged data is never trusted.
5. Processes for updating, rotating, and testing provider CIDR lists when egress ranges change.

## 8. Nginx at Intermediate Hops: Append and `realip`

### 8.1. When to Use `$proxy_add_x_forwarded_for`

A downstream Nginx may use:

~~~nginx
# LAB: downstream Nginx accepting connections solely from LB 10.20.0.10.
# Pair with firewall / network policy blocking direct-to-origin access.
server {
    listen 8080;
    server_name internal-proxy.example.test;

    location / {
        allow 10.20.0.10;
        deny all;

        # Append ONLY when upstream LB guarantees sanitized incoming XFF.
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header Host shop.example.test;
        proxy_pass http://10.30.0.30:8080;
    }
}
~~~

In the example pipeline, the LB sends `198.51.100.24, 203.0.113.10`; Nginx sees peer `10.20.0.10` and appends `10.20.0.10`. Yet if the LB allowed a forged XFF in, appending **never turns a forged prefix into a valid one**.

This illustrates HTTP-layer checks. Nginx `allow/deny` checks Nginx's observed IP and **neither replaces a firewall nor provides strong authentication**; check actual peer addresses across NAT, service meshes, and proxies. If `realip` runs on the same instance, `$remote_addr` may change before `allow/deny` and appending execute—**do not apply this snippet verbatim alongside `realip`**.

### 8.2. `ngx_http_realip_module`: Replacing Remote Address from Trusted Sources

Common Nginx directives:

- `set_real_ip_from`: declares IPs/CIDRs **authorized to supply** client-IP headers.
- `real_ip_header`: header carrying the replacement IP (e.g., `X-Forwarded-For`).
- `real_ip_recursive on`: when given an XFF list from a trusted peer, picks the **last address not matching trusted ranges** per module semantics.
- `$realip_remote_addr`: preserves the original peer address prior to `realip` substitution, useful for comparing socket peer vs. normalized client IP.

Lab example receiving from LB `10.20.0.10` behind organization-controlled CDN `203.0.113.10`:

~~~nginx
# LAB ONLY — trust scope reflects illustrative topology.
# Never set 0.0.0.0/0 or ::/0 here.
set_real_ip_from 10.20.0.10;
set_real_ip_from 203.0.113.10;

real_ip_header X-Forwarded-For;
real_ip_recursive on;

# Optionally log together:
# $remote_addr          = client IP derived by realip config
# $realip_remote_addr   = peer address prior to replacement (if set)
# $http_x_forwarded_for = raw received XFF header (still verify provenance)
~~~

**Mandatory preconditions:**

- **Verified peer:** requests must arrive strictly from trusted peers; any public bypass invalidates the trust boundary.
- **Clean chain:** the edge/CDN stripped untrusted inputs; LBs appended per contract; trusted ranges exclude clients and arbitrary IPs.
- **Complete hop awareness:** omitting an internal proxy hop yields that proxy's IP instead of the client's.
- **Clear logging:** after `realip`, `$remote_addr` no longer equals the transport peer; log the raw peer and derivation state separately for forensics.

Never put an entire private network in `set_real_ip_from` just because "proxies run in the data center": another workload inside that CIDR could connect and spoof headers. Keep CIDRs minimal and back them with network ACLs.

### 8.3. Watch Out When Using `realip` and Append on the Same Hop

If Nginx replaces `$remote_addr` with the client IP via `realip`, `$proxy_add_x_forwarded_for` may append the **replaced client IP** rather than the pre-rewrite proxy peer IP, causing downstream XFF to contain **duplicate addresses or unexpected hop sequences**.

Choose one clean design:

- Proxy A normalizes XFF; Proxy B appends only the real peer IP without `realip` rewriting.
- An edge ingress resolves client IP and **emits a dedicated canonical field** downstream while locking down direct downstream access.
- Use platform features preserving **raw peer + normalized client IP** separately rather than rewriting chains repeatedly.

**Never conclude configs work merely because the final log shows a public IP.** Run tests with forged XFF, multi-proxy hops, and bypass paths to verify which IP is actually enforced.

## 9. Trusting Proxies at the Application Layer

### 9.1. Common Anti-Pattern: Reading the First Element Directly

The pseudocode below is **unsafe** if requests can arrive from untrusted clients:

~~~javascript
// ANTI-PATTERN — never deploy for security decisions.
const clientIp = request.headers["x-forwarded-for"]?.split(",")[0]
  ?? request.socket.remoteAddress;
~~~

It never checks the socket peer, ignores which proxy appended entries, cannot spot forged prefixes, and skips IP syntax validation.

Apps should obtain **normalized client IPs solely from framework/middleware configured with explicit trusted proxies**, or an ingress authenticated by network/mTLS controls.

### 9.2. Trust-Boundary Pseudocode

~~~text
function resolveClientIp(socketPeer, rawXff, trustedProxySet):
    if socketPeer not in trustedProxySet:
        return { ip: socketPeer, source: "socket-peer", headerTrusted: false }

    chain = strictlyParseAndLimit(rawXff)
    if chain invalid:
        return { ip: null, source: "unverified", error: "invalid-chain" }

    for hop from rightmost(chain) to leftmost(chain):
        if hop in trustedProxySet:
            continue
        return { ip: hop, source: "trusted-chain", headerTrusted: true }

    return { ip: null, source: "unverified", error: "no-boundary-client" }
~~~

**This is an educational algorithm**, not a production-grade HTTP/IP parser. Real implementations must enforce upstream contracts, handle duplicate headers, IPv6, ports, strict formatting, hop limits, canonicalization, PROXY protocol, and missing headers. Prefer **battle-tested framework middleware** over custom string splitting.

### 9.3. Express / Node.js: `trust proxy`

Express configures forwarded-header handling for `req.ip`, `req.ips`, `req.protocol`, and `req.hostname` via `trust proxy` (varies by version):

~~~javascript
// Illustrative lab config; CIDRs must match actual trusted peers.
app.set("trust proxy", [
  "loopback",
  "10.20.0.10/32",
  "10.20.0.20/32",
  "203.0.113.10/32"
]);

app.get("/health", (req, res) => {
  // Never expose sensitive IP/header details on public APIs.
  res.status(200).send("ok");
});
~~~

**Limits and preconditions:** align `trust proxy` with real topology and your exact Express version's semantics. **Never blindly set `app.set('trust proxy', true)`** when callers can reach alternate paths or connect directly, as Express will trust client-injected headers. Test behavior across **every ingress path**, not just one LB path.

`req.protocol` and `req.hostname` also depend on `X-Forwarded-Proto` and `X-Forwarded-Host`; ensure the ingress **overwrites and allowlists** those fields too, not just XFF.

### 9.4. Java / Spring Boot and Reverse Proxies

In Java ecosystems, servlet containers and frameworks provide forwarded-header handling with options varying by **Spring Boot version, embedded Tomcat/Jetty/Undertow, Spring MVC/WebFlux, and cloud platform**:

- Servlet containers may use **`RemoteIpValve`** or equivalent container configs.
- Frameworks may use **`ForwardedHeaderFilter`** or built-in forwarded-header strategies.
- Reverse proxies must **strip/overwrite untrusted headers** before the framework evaluates them.
- Standardize on one canonical IP/scheme/host source so filters, interceptors, and security components never disagree.

**Critical:** enabling forwarded-header support in Spring **does not create a trusted proxy network boundary**. Direct requests carrying forged headers remain dangerous if unblocked or unverified by middleware. Verify behavior against your exact framework version's docs and integration tests.

### 9.5. Applications Behind Multiple Ingress Paths

An application might receive traffic via:

1. Internet → CDN → LB → ingress.
2. VPN → internal LB → ingress.
3. Service mesh → sidecar → ingress.
4. Admin/batch jobs → private API.

These paths have **different hop counts**, so configuring trust by a **fixed hop count** breaks if a shorter attacker-reachable path exists. Prefer **explicit trusted proxy IP/CIDR allowlists paired with bypass blocking**, then test every path against live logs.

## 10. Header Forwarding, TLS, Host, and URL Generation

### 10.1. TLS Termination Changes the App-Observed Scheme

Scenario:

~~~text
Browser --> HTTPS --> Edge/LB --> HTTP --> Application

Browser URL: https://shop.example.test/checkout
Edge observes scheme: https
Application observes upstream hop: http
~~~

To construct absolute redirects or `Secure` cookies, the app needs the **external scheme** from ingress. That field must come from a **trusted edge**; accepting `X-Forwarded-Proto` from direct requests lets attackers manipulate redirects and secure-context logic.

Framework solutions: configure a **fixed public base URL**, trusted-proxy middleware, HSTS, and enforce HTTPS handling—never let unauthenticated headers decide whether a request is secure.

### 10.2. `Host` and `X-Forwarded-Host` Security Risks

Apps commonly use these headers to generate:

- Password-reset email links;
- OAuth/OIDC or SSO redirects;
- Signed download links;
- Absolute asset URLs and canonical links;
- Cache keys or multi-tenant routing.

If the ingress passes attacker-controlled `Host` or `X-Forwarded-Host` through untouched and the backend builds URLs from it, generated links can point to attacker domains. **This is an untrusted-input trust issue, not a minor header formatting bug.**

**Rule:** derive public hostnames from a **configured allowlist**; restrict routed hosts at the edge, overwrite forwarded hosts, and validate hostnames in apps before generating sensitive links. In multi-tenant setups, bind **tenant ↔ hostname** using trusted server-side state.

### 10.3. Distinguishing `X-Forwarded-Proto` from TLS Proof

`X-Forwarded-Proto: https` is an **assertion from a proxy**, not cryptographic proof that the app ran TLS directly. On an internal HTTP hop, the app can trust that assertion only if:

1. Only trusted proxies can reach the app;
2. The proxy actually measures the public connection's scheme;
3. Client-supplied headers were stripped;
4. Proxy and backend links are secured per the threat model;
5. The app verified the hop is trusted before reading the header.

Where internal encryption is required, deploy **upstream re-encryption or mTLS** rather than treating `X-Forwarded-Proto: https` as encryption on every hop.

## 11. Using Verified Client IPs in WAF, Rate Limiting, and Access Control

### 11.1. Rate Limiting Needs Clean Inputs

If a backend rate limits by the **first element of client-supplied XFF**, attackers can rotate forged header IPs to evade limits. Conversely, keying by the proxy's socket peer IP collapses all users behind one LB into a single bucket and triggers false lockouts.

Choose limiting keys by purpose:

| Purpose | Suitable policy input | Limitation |
|---|---|---|
| Edge DDoS/abuse | Edge socket peer IP plus WAF/bot signals | Peer may be NAT, VPN, or corporate proxy |
| Unauthenticated API rate limits | Verified client IP from trusted chain, path, request type | Not unique per individual |
| Authenticated user rate limits | Verified account/user ID/API credential, paired with verified IP if needed | Avoid locking out an entire NAT over one user |
| Resource abuse prevention | Identity + endpoint + behavioral and risk signals | Watch false positives and availability impact |
| Forensics and auditing | Verified IP alongside socket peer, user identity, request ID | Never attribute individuals solely from raw XFF |

**An IP is not a person.** Many users share IPs behind NAT/CGNAT, while mobile/IPv6 clients change IPs frequently. Treat IP allowlists as supplementary layers only; critical APIs still require authentication, authorization, and segmentation.

### 11.2. CDN WAF vs. Backend WAF

An Internet-facing edge WAF observes public socket peers. A backend WAF behind a CDN observes CDN egress IPs and must use the **CDN-verified client IP source**. If two WAFs derive different client IPs, rate limits, geo-policies, and logs conflict.

Standardize on one **canonical client IP field** with explicit provenance: which edge or trusted-chain parser produced it, which hops are trusted, and fallback behavior when missing. Never let the WAF read `X-Real-IP`, the app read leftmost XFF, and logs read `Forwarded` unchecked.

### 11.3. IP Allowlists for Admin APIs

A critical flaw is granting access to admin endpoints whenever XFF lists an internal IP like `10.9.9.9` without verifying the header arrived from a trusted proxy. If code trusts client-sent values, IP allowlists fail completely.

Secure designs require **private endpoints/VPNs, firewalls, mTLS, or source authentication**, using verified IP solely as an auxiliary signal alongside user/service role authorization. Test both valid paths and **direct-to-origin paths**, not just normal browser flows.

## 12. Direct-to-Origin Bypass and Misconfigured Trust

### 12.1. Bypassing CDN/WAF

~~~mermaid
flowchart LR
    C["External Internet client"] --> E["CDN/WAF"]
    E --> LB["Origin Load Balancer"]
    LB --> APP["Application"]
    C -. "Bypass path if origin is public" .-> LB
~~~

If backends remain reachable directly from the Internet, callers can **skip the CDN, WAF, edge header sanitization, and rate limits**. Apps with overly broad `trust proxy` configs may even accept spoofed XFF on direct hits.

Mitigation: accept origin traffic only from authenticated edges using security groups/ACLs/firewalls/mTLS or origin authentication per platform capabilities, and ensure apps ignore forwarded headers from **untrusted socket peers**. Update provider IP ranges via controlled processes rather than opening origins to the Internet.

### 12.2. RFC1918 Addresses Do Not Imply Trusted Proxies

`10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16` frequently contain **VPN users, pods, developer machines, or untrusted workloads**. Marking all RFC1918 space as trusted proxies lets untrusted internal hosts impersonate valid ingress proxies.

Restrict trust to **exact egress IPs/CIDRs of dedicated proxies**, reinforced with network ingress controls and mTLS where appropriate.

### 12.3. Multiple Ingress Paths and Hop Counts

~~~text
Path A: Client -> CDN -> LB -> App
Path B: Client -> Internal LB -> App
Path C: Client -> App (unintended bypass path)
~~~

If frameworks trust "exactly N hops" across paths of differing lengths, callers can control XFF elements on shorter paths. Use fixed hop counts only when **all paths strictly match in length**, or configure explicit trusted proxy IPs/CIDRs and block shorter bypass paths.

### 12.4. Parser Discrepancies and Edge-Case Inputs

Test duplicate XFF headers, whitespace, empty items, IPv6, oversized strings, invalid IPs, excessive hop counts, XFF conflicting with vendor headers, and `Forwarded` containing `for="..."`, `unknown`, or obfuscated tokens. Proxies translating between HTTP/1.1, HTTP/2, and HTTP/3 may also normalize headers differently.

Use tested parsers, bound length and hop counts, and never truncate garbage strings into "plausible-looking IPs." On inconsistent inputs, reject or mark **unverified** rather than acting on caller-supplied data.

## 13. PROXY Protocol, CDNs, and Kubernetes Ingress

### 13.1. PROXY Protocol vs. XFF

**PROXY protocol** lets a load balancer/proxy pass connection metadata to backends in a dedicated preamble at the start of TCP/transport connections. It **is not an HTTP header**, and has distinct versions and extensions depending on LB, proxy, and server support.

~~~text
Client -> L4 Load balancer -> Backend
                             ^
                             |
                  PROXY protocol metadata
                  preceding application bytes
~~~

**Never blindly trust PROXY protocol.** A listener accepting PROXY metadata from untrusted senders accepts spoofed addresses just like unvalidated XFF. Backends must restrict accepted socket peers to authorized LBs with matching protocol modes on both ends; if one side sends PROXY bytes without the other parsing them, TLS/HTTP breaks.

When both PROXY protocol and XFF are present, designate one **canonical source** and handle mismatches explicitly—never pick whichever IP "looks more real."

### 13.2. CDN-Specific Headers

Some CDNs emit dedicated client-IP headers. Treat their values as having verified provenance only when:

1. Socket peers belong to **verified, controlled CDN egress ranges**.
2. Origins block direct bypass or enforce equivalent source authentication.
3. The CDN explicitly guarantees how it **sets, overwrites, and sanitizes client-sent headers**.
4. IPs and formats pass strict parser validation.
5. Egress CIDRs, IPv6, CDN Workers, and multi-CDN paths are tested regularly.

Never trust a familiar-looking header name merely because a vendor uses it; direct clients can send identical header names when bypassing the CDN.

### 13.3. Kubernetes, Ingress Controllers, and Service Meshes

~~~mermaid
flowchart LR
    U["Client"] --> LB["Cloud LB"]
    LB --> IG["Ingress controller"]
    IG --> S["Kubernetes Service"]
    S --> P["Application Pod"]
    M["NetworkPolicy / Firewall"] -. "Blocks bypass paths" .-> P
~~~

Questions to answer for every cluster:

- Does the LB preserve source IP, or do apps see LB/node IPs?
- Does the LB pass client IP via XFF, vendor headers, or PROXY protocol?
- Does the Ingress support trusted CIDRs / `real-ip` and **overwrite** at the boundary?
- Do NetworkPolicies, security groups, or service meshes block direct connections from other workloads to backends?
- Do sidecars **add hops**, rewrite `Forwarded`, or originate internal requests?
- Do app frameworks share the ingress's exact definition of `verified_client_ip`?

Settings like `externalTrafficPolicy`, cloud LB annotations, forwarded-header flags, and source-IP preservation vary by cloud, CNI, Service type, and ingress version. **Never apply a generic YAML snippet across providers** without verifying real network behavior.

### 13.4. IPv6, NAT, and User Proxies

Header addresses may be IPv4, IPv6, or mixed formats. RFC 7239 mandates specific quoting/bracketing for IPv6 and ports, whereas XFF has no equally strict formal grammar.

When normalizing for logging and rate limits:

- Use a dual-stack IPv4/IPv6 parser with canonicalization.
- Never reject addresses containing colons or split naively with fragile regexes.
- Account for IPv4-mapped IPv6, NAT64, CGNAT, and privacy addresses per platform.
- Assess whether prefix-level IPv6 rate limiting aligns with your threat model and user impact.
- Recognize that **the IP outside your trusted chain may still be a legitimate VPN or HTTP proxy**, not necessarily the user's device.

## 14. Audit Logging: Store Both Transport Peer and Derived Source

### 14.1. A Single `client_ip` Field Is Insufficient

Security investigations need to separate **network-observed peer addresses** from **header-derived addresses**:

| Field | Meaning | Source |
|---|---|---|
| `socket_peer_ip` | Peer IP connecting to the logging component | Transport socket before `realip` substitution if applicable |
| `verified_client_ip` | IP derived per trusted-chain contract | Ingress / verified middleware |
| `client_ip_source` | Trust provenance: `socket`, `trusted-chain`, `unverified` | System policy |
| `raw_xff` | Raw XFF if retained for investigation | **Sender-supplied, potentially forged** |
| `ingress_id` | Edge/LB/proxy path identifier | Approved network config |
| `request_id` | Multi-hop log correlation key | Normalized at edge or per trace policy |
| `authenticated_identity` | Verified user/service principal | IAM, token, mTLS, application |
| `policy_action` | Allow/deny/challenge/rate-limit | Policy enforcement point |

~~~json
{
  "timestamp_utc": "2026-11-28T09:00:00Z",
  "request_id": "req-lab-001",
  "ingress_id": "edge-a",
  "socket_peer_ip": "10.20.0.20",
  "verified_client_ip": "198.51.100.24",
  "client_ip_source": "trusted-chain",
  "trusted_hop_count": 3,
  "external_scheme": "https",
  "external_host": "shop.example.test",
  "request_path": "/api/orders",
  "policy_action": "allow",
  "status_code": 200
}
~~~

This is **synthetic sample data**, not real user logs. Production pipelines must standardize timestamps, request IDs, enforcement outcomes, and PII redaction.

### 14.2. Log Injection and Privacy

Because XFF is caller input, never concatenate raw values unescaped into log lines:

- Bound header length and IP count; escape control characters, newlines, and special bytes.
- Emit structured logs separating **raw untrusted** from **verified normalized** fields.
- Never log credentials, cookies/session tokens, passwords, or private keys.
- Never trust client-sent `X-Request-ID` as authoritative; generate canonical IDs at ingress and store client IDs separately if retained.
- Enforce RBAC, retention limits, and privacy policies on logged IPs, timestamps, and user identities.

### 14.3. What SOC Needs When Investigating Header Spoofing

1. Pinpoint UTC timestamp, request ID, user identity if present, and affected endpoint.
2. Compare **socket peers** across edge, LB, reverse proxy, and app.
3. Compare raw XFF, normalized XFF, and canonical IP at each hop.
4. Check for direct-to-origin access, trusted CIDRs, network ACLs, and recent config changes.
5. Identify which components relied on **raw headers** for WAF, rate limits, auditing, or authorization.
6. Scope actual impact and restore trust boundaries before attributing an IP to an actor.

Never accuse a user or host solely from a leftmost XFF entry.

## 15. End-to-End Design of a Trusted Forwarding Chain

### 15.1. Define Clear "Sources of Truth" at Each Layer

A consistent architecture establishes:

~~~text
Edge:
  - Peers are external clients/VPNs/proxies; never trust raw incoming XFF.
  - Derive client IP from verified connection peer.
  - Emit clean XFF and forwarded proto/host per public ingress.
  - Record edge request ID and provenance.

Middle proxies:
  - Accept connections only from approved upstream hops.
  - Append or preserve under one unified contract.
  - Never guess identity when inputs fail validation.

Backend:
  - Accept only trusted immediate peers via network/mTLS controls.
  - Use verified-client-IP middleware; never parse raw XFF in controllers.
  - Use configured public base URL/host allowlists for redirects and sensitive links.
  - Log peer IP, verified IP, request ID, and authenticated identity.
~~~

### 15.2. Seven Implementation Steps

1. **Map every hop:** client, ISP/VPN, CDN, WAF, L4/L7 LB, ingress, proxy, app, service mesh; note HTTP/TLS/PROXY protocol usage.
2. **Mark trust boundaries:** Internet-facing hops and points that create, overwrite, append, or strip headers.
3. **Lock down backend paths:** private networking, network policies, ACLs/SGs, origin auth, or mTLS.
4. **Select canonical client identity:** one trusted-chain algorithm, exact proxy CIDRs, duplicate/invalid handling, IPv6 support.
5. **Normalize proto/host:** allowlisted hostnames and trusted external schemes; never construct sensitive links from raw headers.
6. **Align WAF/app/logs:** share one verified IP and provenance alongside real authentication/authorization.
7. **Regression test and monitor:** forged headers, direct-to-origin, missing headers, IPv6, multiple ingress paths, CDN failover, and provider IP updates.

### 15.3. Resilience Across Topology Changes

Adding a CDN, swapping LBs, enabling a service mesh, or switching ingress controllers changes trusted proxies and hop counts. Treat **forwarding policy under strict change control** like firewalls and TLS:

- Store configs under version control with peer review.
- Assign ownership for CDN/LB CIDR lists; verify automated updates before rollout.
- Test in canary or production-like environments beyond unit parser tests.
- Maintain rollbacks that preserve security boundaries—never open public origins during outages.
- Alert if derived client IPs suddenly collapse to proxy IPs or invalid/forged IP rates spike.

## 16. Safe Practice: Observing Header Forwarding

### 16.1. Lab Environment Setup

Assume an **authorized lab** containing:

| Component | Illustrative address | Role |
|---|---|---|
| Test client | `198.51.100.24` | Sends controlled requests |
| Test edge | `192.0.2.10` | Terminates HTTPS, overwrites XFF |
| Test load balancer | `10.20.0.10` | Appends edge peer address |
| Test reverse proxy | `10.20.0.20` | Appends per contract |
| Test application | `10.30.0.30` | Records/observes verified IP in internal logs only |
| Public lab hostname | `shop.example.test` | URL name and certificate identity |

These IPs/names are documentation data; a working lab requires live infrastructure. **Never probe guessed IPs outside your administrative scope.**

### 16.2. Normal HEAD Request

~~~bash
# HTTPS request; succeeds only when lab routing, DNS/TLS, and endpoint exist.
curl --head --verbose \
  --connect-timeout 3 --max-time 10 \
  https://shop.example.test/health

# To target a specific IP while preserving hostname/TLS SNI,
# use --resolve instead of putting an IP literal in the URL.
curl --head --verbose \
  --resolve shop.example.test:443:192.0.2.10 \
  --connect-timeout 3 --max-time 10 \
  https://shop.example.test/health
~~~

An HTTP `200` or `204` proves only that the **health endpoint answered**, not that client IP logging works. Inspect **authorized edge/app logs** to verify socket peer, normalized XFF, and verified client IP.

### 16.3. Testing Spoofed XFF Against an Owned Endpoint

~~~bash
# AUTHORIZED LAB ONLY: send a single request with a forged header.
# Observe logs/server state only; NEVER use to evade rate limits.
curl --head --verbose \
  --resolve shop.example.test:443:192.0.2.10 \
  --header "X-Forwarded-For: 10.9.9.9" \
  --connect-timeout 3 --max-time 10 \
  https://shop.example.test/health
~~~

**PASS when:** the edge rejects/overwrites `10.9.9.9`, the app never keys policy on the forged string, and `verified_client_ip` matches the edge-observed peer (or marks unverified per lab contract).

**Status codes alone never prove PASS.** Check ingress logs/configs directly, remembering clients behind NAT present the NAT's IP to the edge rather than a workstation's local IP.

### 16.4. Positive/Negative Tests for `X-Forwarded-Proto` and `Host`

~~~bash
# Approved lab endpoint only: verify ingress ignores or overwrites
# client-declared forwarded proto and host headers.
curl --head --verbose \
  --resolve shop.example.test:443:192.0.2.10 \
  --header "X-Forwarded-Proto: http" \
  --header "X-Forwarded-Host: unexpected.example.test" \
  --connect-timeout 3 --max-time 10 \
  https://shop.example.test/health
~~~

**Expected:** the app preserves trusted public scheme/hostname, emits no redirects or links to `unexpected.example.test`, and keeps `Secure` cookie policies intact. Verify both HTTP responses and scoped app/proxy logs without triggering real tokens or password resets outside the lab.

### 16.5. Checking Nginx State and Raw Peers

~~~bash
# Run on a lab Nginx host with admin permission.
# Validates syntax only; does not overwrite or reload.
nginx -t

# View effective config only if authorized; output may expose
# sensitive upstream names, paths, and CIDRs.
nginx -T
~~~

When configuring `real_ip_header`, inspect logs emitting `$remote_addr`, `$realip_remote_addr`, and `$http_x_forwarded_for` where permitted. If fields are missing, schedule **structured logging additions via change control** rather than editing production configs ad hoc.

### 16.6. Do Not Substitute `tcpdump` for HTTP/TLS Analysis

Lab packet captures confirm **socket peers**, yet when proxies communicate over TLS, HTTP headers remain **hidden** outside TLS endpoints. To verify XFF across hops, rely on logs at policy-enforcing proxies and tracing systems rather than capturing bulk payloads or credentials.

## 17. IP Derivation Walkthrough Across Edge Cases

### 17.1. Trust List and Rules

Assume:

~~~text
Trusted proxies:
  10.20.0.20   (Reverse proxy to application)
  10.20.0.10   (Load balancer)
  203.0.113.10 (Organization-controlled CDN edge)

External client:
  198.51.100.24
~~~

When the socket peer is trusted, our illustrative right-to-left algorithm picks the **first address outside the trusted set**. When the socket peer is untrusted, ignore XFF completely.

| Case | App socket peer | Received XFF | Expected outcome |
|---|---|---|---|
| A: normal pipeline | `10.20.0.20` | `198.51.100.24, 203.0.113.10, 10.20.0.10` | `198.51.100.24` when upstream contract holds |
| B: client injects fake prefix; edge appends only | `10.20.0.20` | `10.9.9.9, 198.51.100.24, 203.0.113.10, 10.20.0.10` | `198.51.100.24`; **never** leftmost |
| C: client connects directly to app | `198.51.100.24` | `10.9.9.9` | Trust **socket peer** only; ignore XFF |
| D: malformed XFF | `10.20.0.20` | `not-an-ip, ???` | Reject or mark **unverified** per policy |
| E: all entries in trusted list | `10.20.0.20` | `203.0.113.10, 10.20.0.10` | Never invent an external client IP |
| F: forgot to trust CDN | `10.20.0.20` | `198.51.100.24, 203.0.113.10, 10.20.0.10` | Yields **CDN IP**; fix trust config |
| G: edge strips/overwrites cleanly | `10.20.0.20` | `198.51.100.24, 203.0.113.10, 10.20.0.10` | `198.51.100.24` by design |

**Warning:** these outputs do not guarantee every library/proxy matches identically. Frameworks vary in algorithm and trust flags. **Test your actual deployed implementation** and verify upstream normalization.

### 17.2. Distinguishing "Unverifiable" from an Arbitrary IP

When provenance is uncertain, safe defaults are:

- Log the actual socket peer;
- Set `verified_client_ip = null` or an explicit unverified marker;
- Never grant header-based allowlist privileges;
- Apply safe edge rate limits or designed fallbacks;
- Emit telemetry to investigate the discrepancy.

Never **coerce an invalid string into a fake valid IP** just to populate a dashboard column.

## 18. Case Study: API Rate Limiting Broken by Trusting Leftmost XFF

### 18.1. Hypothetical Context

A login-session API sits behind a CDN and LB:

~~~text
Client -> CDN/WAF -> LB -> Application
~~~

At the frontend, the WAF rate limits by edge-observed source IP. However, the app runs custom middleware:

~~~javascript
// ANTI-PATTERN: trusts a value controllable by the sender.
const ip = req.headers["x-forwarded-for"]?.split(",")[0];
// ip is then used as the rate-limit bucket.
~~~

The CDN and middle proxies lacked a unified policy to **strip Internet client-sent XFF headers**. In lab simulations, the app recorded varied client IPs diverging from edge telemetry, breaking per-IP rate-limit bucketing and forensic log consistency.

### 18.2. Layered Investigation

| Evidence needed | What to verify |
|---|---|
| Socket peer observed by CDN | Actual Internet connection source hitting edge |
| Raw XFF sent by lab client | Untrusted caller input |
| XFF after CDN and after LB | Which hops append vs. overwrite |
| `req.ip` / normalized IP in app | Which IP the app selects and under what rule |
| Rate-limit key / WAF action | Which field triggers throttling |
| Origin network policy | Whether a direct-to-origin path exists |
| Auth/session logs | Whether IP was conflated with user identity |

**Never jump to conclusions solely because app logs differ from browser IP.** NAT and VPNs legitimately alter IPs; trace **provenance and trust rules** to see which component trusted an unverified source.

### 18.3. Remediation

1. Configure the edge to **overwrite** XFF from its observed socket peer or verified CDN client IP—never trust raw Internet headers.
2. Restrict LB/backends to trusted edges only; close direct origin paths.
3. Have downstream hops append per contract with minimal trusted CIDRs.
4. Replace `split(',')[0]` with tested trusted-proxy framework middleware.
5. Choose proper rate-limit keys: verified IP for unauthenticated endpoints, authenticated identity/API key for logged-in routes, plus behavioral signals.
6. Log socket peer, normalized client IP, source/provenance, user ID if present, and request ID.
7. Test positive/negative cases, malformed/missing headers, bypass paths, and NAT/IPv6.

### 18.4. Before/After Summary (Test Targets Only)

~~~text
BEFORE (hypothetical lab):
  Incoming client-supplied XFF: 10.9.9.9
  Application rate-limit key: 10.9.9.9
  Actual observed edge peer: 198.51.100.24
  Result: FAIL - rate-limit key derives from untrusted header

AFTER (configuration target):
  Edge normalized XFF: 198.51.100.24
  Application verified client IP: 198.51.100.24
  Application rate-limit key: derived from verified source / identity policy
  Direct-to-origin: denied by network enforcement
  Result: PENDING authorized validation
~~~

**Lesson:** every layer reading an `XFF` header **does not mean they share one definition of truth**. Client IPs become reliable abuse/audit signals only when **trust boundaries, edge normalization, downstream network enforcement, and app policies** align.

## 19. Forwarding and Trust Boundary Test Matrix

Systems must prove both **accurate IP derivation** and **immunity of security policies to spoofed headers**. Run these tests strictly in labs or authorized test windows.

| Test ID | Objective | Method | PASS when |
|---|---|---|---|
| **BASE-01** | Normal request through pipeline | Inspect request ID, peer, and XFF across hops | Verified IP matches external boundary peer; app succeeds |
| **XFF-01** | Edge rejects client-supplied XFF | Send lab request with spoofed XFF | Edge overwrites or strips forged prefix per policy |
| **XFF-02** | Intermediate proxy appends properly | Compare XFF before/after LB | Appends observed peer IP only |
| **XFF-03** | Never blindly pick leftmost | Multi-hop lab request with forged prefix | Trusted-chain logic stops at valid external peer |
| **XFF-04** | Missing XFF handled safely | Send request without XFF where supported | Logs socket/unverified; grants no privilege |
| **XFF-05** | Malformed headers handled explicitly | Send prepared malformed lab XFF | Rejected or marked unverified; no fake IP derived |
| **XFF-06** | Duplicate headers avoid parser confusion | Repeat headers across supported HTTP versions | Consistent policy outcome; WAF and app agree |
| **TRUST-01** | Trust immediate peers only | Connect in lab from non-allowlisted peer | Forwarded headers ignored or request denied |
| **TRUST-02** | Do not trust all private networks | Test non-proxy RFC1918 host in lab | Host cannot inject trusted client IP |
| **BYPASS-01** | No direct-to-origin bypass | Test network ACLs/flows in lab | Origin accepts approved sources only; direct blocked |
| **PROTO-01** | Scheme matches external TLS | Send forged `X-Forwarded-Proto` in lab | App keeps trusted scheme; cookies/redirects stay valid |
| **HOST-01** | No host poisoning | Send unexpected `X-Forwarded-Host` in lab | Unapproved host cannot alter links/redirects |
| **FWD-01** | `Forwarded` and XFF stay consistent | Test mixed supported header styles | Clear canonical source; conflicts handled safely |
| **IPV6-01** | IPv6 handled consistently | IPv6 lab client, IPv4/IPv6 proxies | No truncated/corrupted IPv6 syntax |
| **CDN-01** | Provider headers trusted only from CDN | Test via CDN vs. direct if authorized | Non-CDN callers cannot spoof CDN provenance |
| **MULTI-01** | Multiple ingress paths avoid short-path bugs | Compare CDN, VPN, and private ingress paths | Each path enforces proper trust policy |
| **RATE-01** | Rate-limit keys resist forged headers | Inspect rate-limit bucket logs on lab request | Keys use verified IP or auth identity |
| **LOG-01** | Logs record accurate provenance | Compare peer, verified IP, request ID, source | Raw XFF never mistaken for trusted identity |
| **REG-01** | No regressions after CDN/LB changes | Re-run suite before/after config updates | No over-broad trust or lost client metadata |

### 19.1. PASS / FAIL / INCONCLUSIVE Criteria

- **PASS:** ingress and application evidence both confirm canonical IPs follow the contract and untrusted headers never sway access policies.
- **FAIL:** forged headers influence allowlists/rate limits, direct-to-origin bypasses the WAF, or unapproved forwarded hosts alter redirects/token links.
- **INCONCLUSIVE:** missing hop logs, DNS/TLS/route errors, unresponsive origins, unknown parser versions, or undocumented CDN behavior. **A lone HTTP 200 or 403 never proves XFF correctness.**

### 19.2. Sample Test Evidence Record

~~~yaml
test_id: XFF-SPOOF-LAB-01
environment: authorized-isolated-lab
url: https://shop.example.test/health
client_supplied_xff: 10.9.9.9
observed_edge_peer: 198.51.100.24
expected:
  edge_overwrites_untrusted_header: true
  verified_client_ip: 198.51.100.24
  backend_direct_access: denied
  rate_limit_uses_verified_source: true
evidence_required:
  - timestamp-utc
  - edge-normalized-request-log
  - lb-and-proxy-hop-log
  - app-client-ip-source
  - network-allowlist-result
  - rate-limit-policy-key
result: pending-execution
~~~

This template **does not imply execution**. Never inject spoofed headers into production without explicit authorization, and govern logged IPs under privacy policies.

## 20. Troubleshooting: Why Do Logged Client IPs Mismatch?

| Symptom | Hypothesis | Checks |
|---|---|---|
| Every request logs the reverse proxy IP | App reads socket peer; LB omits headers; `realip` misconfigured | Connection path, per-hop headers, app middleware |
| App logs client-forged internal IP | App trusts leftmost XFF or `trust all` | Raw input vs. derived IP, trust configs |
| CDN sees public IP; app logs CDN IP | CDN missing from trusted hops or edge overwrote wrongly | CDN egress list, XFF chain, `real_ip_recursive` |
| Duplicate IPs inside XFF | `realip` rewrote `$remote_addr` before append; redundant appends | `$remote_addr`, `$realip_remote_addr`, per-Nginx config |
| Multiple users rate-limited together | Shared NAT/CGNAT or app buckets on LB IP | Rate-limit key, auth identity, provider topology |
| Some users evade rate limits | Unverified XFF or API key; policy key shifted | WAF/app logs, IP derivation logic |
| Valid HTTPS URL generates `http://` links | External scheme lost at TLS terminator | `X-Forwarded-Proto`, proxy trust, public base URL |
| Password-reset email links to strange host | Unvalidated `X-Forwarded-Host` / `Host` | Public hostname policy, absolute URL generator |
| Wrong IP only over IPv6 | IPv6 parsing, PROXY protocol mapping, missing v6 trust ranges | IPv6 chain, parser, v4-mapped handling |
| CDN traffic works, VPN path fails | Different hop counts; missing VPN ingress CIDRs | Trusted paths, socket peers, middleware |
| After ingress upgrade, logs show node IP | LB/source-IP preservation behavior changed | Cloud LB settings, Service/ingress topology |
| Sudden flood of weird client IPs | Raw XFF trusted, ingestion bug, or CDN change | Raw vs. normalized logs, edge policy, change tickets |
| HTTP health passes while app security fails | Health bypasses ingress/middleware | Path testing, policy placement, hop tracing |
| Backend handles requests missing from WAF | Open origin or overly broad private trust | Firewalls/SGs and direct-path checks |
| `Forwarded` and XFF disagree | Proxies emit both under differing rules | Canonical source, vendor behavior, parsers |

### 20.1. Request Diagnostic Sequence

1. **Identify the request:** UTC timestamp, URL/host, source network, request ID, authenticated client if present.
2. **Trace real transport hops:** client → CDN/WAF → LB → ingress → backend; identify socket peer at each leg.
3. **Inspect raw headers safely:** raw XFF/Forwarded/vendor headers without trusting them prematurely.
4. **Verify hop contracts:** confirm which component overwrites, appends, passes through, or strips each header.
5. **Audit trusted CIDRs:** overly broad, missing new provider IPs, or including untrusted hosts?
6. **Check application layer:** framework `trust proxy` settings, middleware order, IPv6 parser, rate-limit key, Host/Proto logic.
7. **Check network bypasses:** direct origin paths, service mesh/ingress changes, VPN, or internal endpoints.
8. **Run regression tests:** positive/negative, missing headers, malformed headers, app behavior, log provenance.
9. **Assess impact:** determine which WAF rules, audit logs, rate limits, authz, or redirects acted on bad data.
10. **Remediate and document:** fix/roll back per approval; update runbooks, alerts, and config inventory.

### 20.2. Separating Header Issues from TLS and Routing Issues

When HTTPS requests fail to reach an app, the root cause may be **DNS, TLS certificates, SNI, firewalls, routing, upstream health, or connection timeouts**. `X-Forwarded-For` is HTTP data evaluated **only after an HTTP connection succeeds**.

Never blame "XFF blocked" for a `curl` timeout. Verify network reachability and TLS first, then inspect headers and policy logs. Forwarded headers cannot fix a blackholed route or a mismatched certificate.

## 21. Self-Check Exercises

### Exercise 1 — Incoming XFF

A client at socket IP `198.51.100.24` sends `X-Forwarded-For: 10.9.9.9` directly to the edge. How should the edge respond if no upstream trusted proxy exists?

**Hint:** strip or overwrite the client-sent value and emit client IP solely from the observed socket peer.

### Exercise 2 — Picking the IP Across Multiple Hops

The app sees socket peer `10.20.0.20` and XFF `10.9.9.9, 198.51.100.24, 203.0.113.10, 10.20.0.10`; trusted hops are `10.20.0.20`, `10.20.0.10`, and `203.0.113.10`. Which IP lies just outside the trusted chain?

**Suggested answer:** `198.51.100.24` via right-to-left traversal assuming compliant upstream handling. `10.9.9.9` is potentially spoofed client text.

### Exercise 3 — Trust All

An engineer sets `trust proxy = true` because "the backend only runs behind a load balancer." What must be proven before calling that safe?

**Hint:** every ingress path must traverse header-sanitizing proxies with zero direct-to-origin/short paths, and peers must be authenticated; explicit trusted CIDRs are far safer.

### Exercise 4 — NAT

Hundreds of employees sharing one corporate public IP get rate-limited out. How can the system improve?

**Hint:** key by verified user accounts/API keys, behavioral signals, endpoint sensitivity, and layered NAT-aware quotas rather than treating IP as unique identity.

### Exercise 5 — `X-Forwarded-Proto`

An app behind a TLS terminator receives internal HTTP and needs to emit public HTTPS URLs. Should it trust `X-Forwarded-Proto` from any client?

**Answer:** no. Trust it only when emitted/normalized by a verified ingress observing the external connection, or use a fixed public base URL.

### Exercise 6 — `X-Forwarded-Host`

A password-reset email contains an unexpected hostname even though the service domain never changed. Which headers and controls need review?

**Hint:** `Host`, `X-Forwarded-Host`, `Forwarded;host=...`, routing/default virtual hosts, trusted-proxy configs, public hostname allowlists, and URL generation code.

### Exercise 7 — CDN and Origin

An app trusts the CDN's client-IP header while the origin remains public. What is the risk?

**Hint:** direct callers can bypass CDN normalization/WAF and forge the CDN header. Lock down the origin and verify immediate peers.

### Exercise 8 — PROXY Protocol

Does PROXY protocol guarantee accurate client IPs when the listener is open to the Internet?

**Answer:** no. Restrict metadata senders exclusively to trusted peers and keep LB/backend configs synchronized.

### Exercise 9 — Nginx `realip`

Why does enabling `real_ip_recursive on` without listing CDN IPs as trusted cause apps to log the CDN's IP instead of the client's?

**Hint:** right-to-left traversal stops at the first hop not marked trusted; align trusted CIDRs with topology and validate sources.

### Exercise 10 — Java Applications

Spring Boot includes forwarded-header filters. Why is enabling them insufficient against spoofing?

**Hint:** the framework parses headers without proving socket peer or edge sanitization; you still need network boundaries, trusted-proxy policies, and integration tests.

### Exercise 11 — Reading Logs

A log shows only `client_ip=10.20.0.20`. Can you conclude the real user sits at `10.20.0.20`?

**Answer:** no; that may be a reverse proxy. You need multi-hop socket peers, verified client IP with provenance, and user identity if available.

### Exercise 12 — Synthesis Lab

Design a test proving spoofed XFF **does not alter API rate-limit policy** in a lab.

**Hint:** send a baseline valid request and an identical request carrying forged `X-Forwarded-For` along the same ingress path; compare edge normalization, app canonical IP, policy bucket key, logs, and enforcement without flooding traffic.

## 22. Header Forwarding and XFF Implementation Checklist

- [ ] Maintain a complete diagram of **all proxy hops**, socket peers, TLS terminations, internal hops, and ingress paths.
- [ ] Identify **which edges face untrusted input**, where XFF is overwritten/stripped, and where it is appended.
- [ ] Client-supplied `X-Forwarded-For` is **never treated as trusted identity**.
- [ ] Trusted proxy ranges use **minimal, owned IPs/CIDRs**, never `trust all` or blanket RFC1918 space.
- [ ] Origins/backends block direct connections via **firewalls/security groups/network policies/mTLS** per threat model.
- [ ] Downstream hops follow **one consistent header contract**, handling duplicates and malformed inputs explicitly.
- [ ] `Forwarded`, `X-Real-IP`, vendor headers, and PROXY protocol designate one **canonical source** with clear conflict handling.
- [ ] Verified across **IPv4/IPv6, NAT/CGNAT, CDN updates, VPNs, and multiple ingress paths**.
- [ ] Applications use tested **trusted proxy middleware**, never manual `xff.split(',')[0]`.
- [ ] WAF, rate limiting, logging, and abuse detection consume **verified client IP**, paired with identity where suitable.
- [ ] IP allowlists never replace **authentication, authorization, firewalls, and segmentation**.
- [ ] `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host`, and ports are normalized/allowlisted at trusted ingress.
- [ ] HSTS, backend TLS, and absolute URL/cookie policies align with the **TLS termination topology**.
- [ ] Logs capture **socket peer + verified IP + provenance + request ID**, never credentials or unescaped raw headers.
- [ ] Automated **negative tests** cover forged XFF, forged Host, direct origin access, malformed/missing headers, and CDN/VPN short paths.
- [ ] Positive controls prove valid requests work, avoiding mistaking timeouts for security PASS results.
- [ ] CDN/LB/ingress/mesh updates require **change review, regression tests, rollback plans, and post-deploy alerts**.

**Conclusion:** `X-Forwarded-For` preserves address context across proxy hops, yet **header values carry zero inherent trustworthiness**. Secure systems trust **verified socket peers**, control **who writes headers**, normalize at the **edge**, validate the **entire trust chain**, block bypasses, and apply verified client IPs carefully. That foundation keeps rate limiting, WAF, auditing, and application policies consistent across reverse proxies and load balancers.

### References

- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): `Forwarded` syntax, `for`/`by`/`proto`/`host` parameters, and trust warnings.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP field semantics and request/response interpretation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 field parsing and connection rules.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header` and `$proxy_add_x_forwarded_for`.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive`.
- [Express — Express behind proxies](https://expressjs.com/en/guide/behind-proxies.html): `trust proxy` configuration and sanitization considerations.
- [MDN — X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Forwarded-For): usage and security risks of trusting client-supplied values.
- [HAProxy — PROXY protocol specification](https://www.haproxy.org/download/2.8/doc/proxy-protocol.txt): passing connection metadata outside HTTP headers.
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): security practices for managing HTTP headers.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): structured logging and handling untrusted inputs.
