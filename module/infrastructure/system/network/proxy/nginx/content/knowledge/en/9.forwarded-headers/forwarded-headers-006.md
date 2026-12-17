# Risks of Client-Spoofed Headers in Nginx

An application running behind Nginx may rely on headers such as `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto`, or `X-Forwarded-Host` to determine the user's IP, HTTPS protocol, and public hostname. The problem is that **HTTP headers are data the request sender can set at will**. If the system trusts these fields simply because their names start with `X-Forwarded-`, an API caller can claim to originate from an admin IP, have used HTTPS, or be visiting a hostname of their choosing.

For example, a client can send:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
X-Forwarded-For: 127.0.0.1
X-Real-IP: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
```

If this request arrives directly at Nginx from the Internet, **there is no proof** that the header values describe the real source. This is not a flaw in the HTTP protocol itself: headers only carry trustworthy origin meaning after a proxy **authenticated by a network/ingress boundary** overwrites or generates them under an explicit policy.

This lesson belongs to the **Headers and Original IP** chapter of the `NETWORK_PROXY_NGINX` module. The module focuses on practicing Nginx as a web server and reverse proxy across virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting. In this lesson, the goal is to understand **how spoofed headers traverse a proxy chain** and design safe handling for client/IP/host/scheme values.

After completing this lesson, you will be able to:

- Distinguish **the IP of the direct TCP connection** from **IPs claimed in HTTP headers**.
- Explain how an `X-Forwarded-For` chain can contain both forged IPs and proxy-observed IPs.
- Configure Nginx to trust only specific proxies using `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`, and header source verification.
- Overwrite critical headers at the edge instead of forwarding client-supplied values verbatim.
- Identify security flaws: **rate-limit bypass**, **ACL bypass**, **open redirect**, **Host header poisoning**, **HTTPS spoofing**, and **identity spoofing**.
- Use test requests and logs to compare peer IP, effective IP, forwarded chains, and what the backend receives.

## 1. Trust Boundary: A Header Is Only Trusted When You Know Who Created It

Consider three hops:

```mermaid
flowchart LR
    C["Untrusted client<br/>203.0.113.24"] -->|"HTTPS + self-crafted headers"| E["Trusted edge proxy<br/>10.0.0.10"]
    E -->|"Internal HTTP<br/>normalized headers"| N["Nginx origin<br/>10.0.0.20"]
    N -->|"Upstream HTTP"| B["Application backend"]
```

A header named `X-Forwarded-For` **does not prove** it was created by the edge. What matters is:

1. **Who can connect to the current listener?** Only the edge, or any Internet client?
2. **Does the upstream proxy strip/overwrite or append data accurately?** Or does it merely forward client-sent headers verbatim?
3. **Where does the application get IP/host/scheme from?** From the socket, from specific headers, or from a framework with `trust proxy` enabled?
4. **Are there multiple intermediate proxies?** Headers can pass through CDNs, load balancers, Nginx, and service meshes before reaching the app.
5. **Does any header drive security decisions?** Such as admin access, password resets, logging, redirects, or rate limiting.

Practical definitions:

- **Direct source (peer):** the IP the OS sees on the connection entering an Nginx instance; initially represented by `$remote_addr`.
- **Claimed information:** strings inside `X-Forwarded-*`, `Forwarded`, or equivalent headers.
- **Trusted proxy:** a hop identified by network path and policy with well-defined header creation/normalization behavior.
- **Effective client IP:** the address the system ultimately decides to use for logging, limiting, or access control; it must be derived via a **trust process** rather than merely picking the first item.

Misplacing trust on **a single hop** allows forged data to travel through all remaining hops as if it were system-verified information.

## 2. Headers and Variables to Understand Properly

| Field / variable | Typical meaning | Who can control the value? | Risk if wrongly trusted |
| --- | --- | --- | --- |
| `$remote_addr` | Peer IP connecting to Nginx, or replaced IP via realip if configured | Initially from connection; can be altered by realip | Wrong IP if trusted proxy config is too broad |
| `$realip_remote_addr` | Original peer IP before realip module replacement, when the module records data | Stored by Nginx realip from the connection | Useful for cross-checking IP after replacement |
| `$http_x_forwarded_for` | `X-Forwarded-For` header string received from request | Can originate from client with proxies appending | Wrong IP, allowlist spoofing, rate-limit evasion |
| `$http_x_real_ip` | Received `X-Real-IP` header value | Can be set entirely by the client | ACL bypass, inaccurate logs |
| `$scheme` | Protocol of the direct hop to Nginx: `http` or `https` | Determined by connection to Nginx | Does not reflect public HTTPS if TLS terminates earlier |
| `$http_x_forwarded_proto` | Protocol declaration header from preceding hop | Client can set it if ingress does not overwrite | Wrong redirects/scheme/cookies |
| `$http_x_forwarded_host` | Public hostname declaration header | Client can set it | Host poisoning, open redirect |
| `$http_x_forwarded_port` | Public port declaration header | Client can set it | Redirect to wrong port, internal exposure |
| `$http_host` | Raw `Host` header as received by Nginx, may include port | Client can set it | Redirect/cache/password-reset poisoning |
| `$host` | Host Nginx resolves from request line, Host, and server-name fallback | Influenced by client request; normalized/fallback | Does not automatically become a validated hostname |
| `$ssl_server_name` | SNI in the TLS handshake directly to Nginx | Client picks SNI name; TLS server handles at this hop | Does not prove an HTTP Host is permitted |
| `$proxy_add_x_forwarded_for` | Incoming XFF string plus `$remote_addr`, or `$remote_addr` if empty | Inherits client-sent prefix if not normalized | Propagates forged IPs into the chain |
| `$request_id` | Request ID generated by Nginx, when supported | Generated by Nginx in request context | Used for log correlation; distinct from client-sent ID headers |

A direct request can carry `X-Forwarded-Proto: https` even when the actual TCP/TLS transport is plain HTTP. That does not switch `$scheme` to `https`. Likewise, `X-Real-IP: 127.0.0.1` does not turn an Internet socket into a loopback socket.

**Warning:** After configuring the realip module, `$remote_addr` may already have become an IP derived from proxy headers. When investigating, always check **whether the realip module is enabled** and inspect `$realip_remote_addr` where available.

## 3. How Can Clients Craft Headers Themselves?

An HTTP client is not restricted to headers normally sent by browsers. Tools like `curl` can declare forwarding fields arbitrarily:

```bash
curl -i 'http://127.0.0.1:8080/api/whoami' \
  -H 'Host: api.example.test' \
  -H 'X-Forwarded-For: 192.0.2.77' \
  -H 'X-Real-IP: 127.0.0.1' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 443'
```

Addresses `192.0.2.77`, `198.51.100.0/24`, and `203.0.113.0/24` used here are documentation ranges, **not real user IP data**.

`-H` only sets headers; it does not alter the TCP connection's IP. If a client connects over loopback in a lab, Nginx initially sees peer `127.0.0.1`, even though the XFF header says `192.0.2.77`.

The security takeaway: **do not try to prevent spoofing by assuming “ordinary users won't know these headers.”** Any party calling an API can use a custom HTTP client.

### 3.1. Not every header starting with X- comes from a proxy

For instance, `X-Authenticated-User`, `X-User-Id`, `X-Role`, `X-Original-URL`, or `X-Rewrite-URL` may be used by a gateway or framework, yet **the name carries no authentication mechanism**. If a backend treats `X-Role: admin` as authorization proof while ingress fails to strip it, that identity flaw can be far more severe than IP spoofing.

Principle: any header an application treats as **identity credentials** must be generated by the component that authenticated the user, never accepted directly from external requests. Many systems should pass identity via signed, verifiable tokens or authenticated internal channels rather than unprotected custom headers.

## 4. X-Forwarded-For: A Chain That Can Contain Both Forged and Real Data

`X-Forwarded-For` is typically a comma-separated list of addresses:

```http
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

No rule guarantees that **the leftmost element** is always the real client IP. To see why, trace how it is constructed.

### 4.1. Example of a caller declaring a forged XFF

Suppose:

- The real client connects to the edge from IP `203.0.113.24`.
- The client sends `X-Forwarded-For: 192.0.2.77`.
- The edge Nginx uses `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`.

Because `$proxy_add_x_forwarded_for` appends the edge's `$remote_addr` to the incoming XFF value, the request forwarded to the origin may contain:

```http
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

| Part of XFF | Source in example | Trust level |
| --- | --- | --- |
| `192.0.2.77` | Self-declared by client | **Do not trust** |
| `203.0.113.24` | Actually observed by edge on client connection, then appended | Can be trusted as edge-observed peer IP, if edge is trusted and no other proxy precedes it |

If the backend reads **the first element** without validating the trust chain, it treats `192.0.2.77` as the original IP—resulting in spoofing. This is especially dangerous if the app uses that value for rate limiting, geo-blocking, or admin allowlists.

### 4.2. Simple approach at the first edge: replace the entire XFF with the observed IP

When the edge is **truly the first managed HTTP proxy**, receiving direct client connections, it can discard the incoming list and create a clean header:

```nginx
# Inside the first edge's proxy location.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Real-IP $remote_addr;
```

If a client spoofs XFF, the backend still sees only the IP the edge determined from the connection.

**Limitation:** if the edge actually receives requests from another CDN, `$remote_addr` at the edge will be the CDN's IP, not the end user. You must design a **CDN/edge trust chain** instead of wiping the chain blindly without accounting for preceding hops.

### 4.3. When keeping the XFF chain: parse from the trusted proxy side

A multi-hop chain might look like:

```text
Real client: 203.0.113.24
Client sends: XFF: 192.0.2.77
Trusted edge (10.0.0.10) appends real client IP:
    XFF: 192.0.2.77, 203.0.113.24

Origin Nginx receives TCP from edge:
    peer: 10.0.0.10
```

If the origin trusts only `10.0.0.10` and uses an appropriate realip algorithm, it can select **the untrusted IP closest to the edge** (`203.0.113.24`). The client-set `192.0.2.77` is ignored despite sitting at the front.

Even so, **an XFF string does not encode trust levels**. If the edge forwards raw XFF without **appending the real peer IP**, or the origin accepts connections from untrusted sources, the algorithm can still pick a forged IP. Relying on XFF requires knowing **the behavioral contract of each hop**.

## 5. Nginx realip: Trusting Only Identified Proxies

The `ngx_http_realip_module` allows Nginx to replace the effective client address with data passed by a trusted proxy via a header or PROXY protocol.

Basic directives:

```nginx
# In http {} (can also be configured in other appropriate contexts).
# Example where edge IP is 10.0.0.10; trust only this edge.
set_real_ip_from 10.0.0.10/32;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

| Directive | Role | Points of caution |
| --- | --- | --- |
| `set_real_ip_from 10.0.0.10/32;` | Specifies peer/proxy addresses trusted to supply original address data | Do not declare a network broader than actual proxies |
| `real_ip_header X-Forwarded-For;` | Selects the header realip parses to obtain the effective IP | Must be properly created/appended by trusted ingress |
| `real_ip_recursive off;` | When the peer is trusted, uses the last address in the selected realip field (for XFF) | May not properly interpret multi-proxy chains |
| `real_ip_recursive on;` | When the peer is trusted, finds the **last untrusted** address in the chain, walking right-to-left | Accurate only if the trusted proxy list and chain construction are right |
| `$realip_remote_addr` | Original peer address before realip replacement | Useful when auditing the direct source |

In the previous example, if the origin receives the connection from `10.0.0.10`, uses `real_ip_recursive on`, and trusts only `10.0.0.10`, it selects `203.0.113.24` from `X-Forwarded-For: 192.0.2.77, 203.0.113.24`.

### 5.1. Critical mistake: trusting the whole Internet as a proxy

```nginx
# DO NOT DO THIS on listeners accepting Internet requests:
# set_real_ip_from 0.0.0.0/0;
# real_ip_header X-Forwarded-For;
```

If every peer is trusted, any client can inject XFF to make Nginx replace `$remote_addr` with a forged address. Since many policies depend on `$remote_addr`, this flaw spreads to:

- IP-based `allow`/`deny`;
- `limit_req_zone $binary_remote_addr` or `limit_conn_zone`;
- access logs and anomaly detection systems;
- backends receiving `X-Real-IP $remote_addr` and treating it as the real address;
- IP-dependent application features, such as internal-network checks or admin endpoint protection.

Never fix “every request shows the edge IP” by trusting `0.0.0.0/0`. The right fix is identifying the IPs/CIDRs of proxies permitted to **connect directly to the instance** and applying a minimally scoped trust configuration.

### 5.2. Realip does not replace blocking edge-bypass connections

An origin in a private network with a public port can still receive direct client connections. Realip **should only trust listed peers**; however, application security must also account for requests that bypass the edge altogether.

For example, if rate limiting, authentication, or header filtering runs solely at the edge, a client connecting directly to the origin will **skip all of those steps**, even if origin realip refuses to replace the address. Therefore, combine firewalls/network ACLs, internal listeners, security groups, proxy-to-origin authentication, or equivalent ingress controls.

When combining `realip` with `allow`/`deny`, remember `$remote_addr` has changed, so the access module may now check the **effective client**, no longer the edge IP. If the goal is permitting only the edge to reach the origin, enforce it at the **network path/real peer** level rather than relying solely on `allow`/`deny` after realip.

### 5.3. Trust must not be blindly inferred from private network names

`10.0.0.0/8` or `172.16.0.0/12` are private networks, yet not every IP within them is owned by a managed proxy. Another application, pod, or internal host might reach the origin and send forged headers. Setting `set_real_ip_from 10.0.0.0/8` in a multi-tenant/pod environment can open the trust zone far too wide.

Prefer specific CIDRs of verified load balancers/edges paired with network policies; never let an entire broad subnet act as a “certifier” of source IPs for every request.

## 6. X-Forwarded-Proto: Public HTTPS Can Be Spoofed

When TLS terminates at the edge, requests traveling from the edge to the Nginx origin may be plain HTTP. At the origin, `$scheme` is `http` even though the user sees `https://api.example.test`. The `X-Forwarded-Proto` header is commonly used to convey the public scheme.

If the origin or backend trusts `X-Forwarded-Proto: https` from a direct client, that caller can trick the application into:

- assuming the request was protected by HTTPS even though the direct link is HTTP;
- building redirect URLs or absolute links with the wrong scheme;
- mishandling rules tied to secure transport, cookies, or middleware policies;
- entering HTTP↔HTTPS redirect loops when two proxy layers enforce conflicting rules.

Never treat a client-populated header as proof that a request passed over TLS. Only **the edge that actually terminates TLS** or a trusted upstream proxy can supply this under deployment contracts.

At an edge Nginx accepting public HTTPS:

```nginx
# In a proxy location of an edge serving only public HTTPS.
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Port 443;
```

If the edge serves both HTTP and HTTPS, set values according to the **actual listener/virtual host** rather than hardcoding HTTPS for all requests. If an intermediate proxy behind the edge sets:

```nginx
# May be wrong if the intermediate Nginx sees only internal HTTP:
proxy_set_header X-Forwarded-Proto $scheme;
```

the backend again sees `http`, losing the public HTTPS state established by the edge. In that situation, forward only the header value **verified across the trusted proxy chain**, or use a fixed public origin setting when all public traffic is strictly HTTPS.

## 7. Host and X-Forwarded-Host: Open Redirects and URL Poisoning

### 7.1. $host does not equate to an allowed domain

Suppose a server builds a redirect URL from Host:

```nginx
# RISKY example if Host is not verified.
location = /old {
    return 302 https://$host/login;
}
```

A request hitting the default listener with `Host: attacker.example` can cause Nginx to redirect to `https://attacker.example/login`. This can be an **open redirect** or a link in a Host header poisoning attack.

Similarly, a backend building password-reset links from a sender-supplied Host/`X-Forwarded-Host` can send emails pointing to an attacker's domain, leaking tokens or phishing users.

A URL pointing to a fake domain does not become safe merely because the app uses HTTPS; **the target must belong to an allowlist of valid hostnames**.

### 7.2. Risks of X-Forwarded-Host

```nginx
# Do not use with an untrusted header:
# return 302 https://$http_x_forwarded_host/login;
```

A client can send:

```http
X-Forwarded-Host: attacker.example
```

If the edge fails to overwrite the header, a backend trusting this field can generate redirects, OAuth/OIDC callbacks, or password-reset links to external domains.

Strategies:

- For a single public hostname: hardcode `https://api.example.test/...`.
- For multiple valid hostnames: validate `Host`/authority against an **allowlist** before building URLs.
- At the edge: overwrite `Host`, `X-Forwarded-Host`, and similar headers used by the backend.
- At the backend: enable framework trusted-hosts/public-base-URL/trusted-proxies settings properly; do not treat all forwarded hosts as trustworthy.
- For the default virtual host: reject unallowed hostnames cleanly rather than implicitly serving sensitive content.

Example rejecting unknown Hosts in a single-hostname lab:

```nginx
server {
    listen 8080 default_server;
    server_name _;
    return 421;
}

server {
    listen 8080;
    server_name api.example.test;
    return 200 "valid host\n";
}
```

`server_name _;` is not a special wildcard. `listen ... default_server` determines where unmatched hostnames in this listen group are routed. For HTTPS, also consider SNI/certificates before HTTP Host is evaluated.

### 7.3. HTTP/2 :authority and absolute URLs

In HTTP/2, the target hostname is normally conveyed via the `:authority` pseudo-header. A client can still intentionally send an unallowed authority value if permitted to connect to the listener. Nginx must resolve the virtual host, and the application must still enforce trusted-host policies. Mismatches between TLS SNI and HTTP authority can trigger special handling or request rejection; do not implicitly assume they always match.

## 8. Application Identity and “Privileged” Headers

Beyond IP and host, some gateways use custom headers to pass post-authentication details:

```http
X-Authenticated-User: alice
X-Authenticated-Email: alice@example.test
X-User-Role: admin
X-Original-URL: /admin/panel
```

If the application trusts these headers directly, callers can **impersonate other users** or manipulate routing, even without IP spoofing.

For identity headers:

1. Only the component that authenticated the user may **generate/write** them.
2. At ingress, **strip** all client-sent copies before adding the trusted version.
3. The backend must be shielded from direct connections bypassing the authenticating component.
4. Prefer signed, expiring, explicitly scoped authentication mechanisms for sensitive data.
5. Check whether the framework interprets headers like `X-Original-URL`, `X-Rewrite-URL`, or `X-Forwarded-Prefix` differently than Nginx; never let clients alter access-control paths via a header understood by the app/adapter.

Many custom headers lack uniform semantics across systems. The safe rule is treating them as **untrusted input** until proven to have been replaced by a trusted proxy.

## 9. Designing the Nginx Edge: Generate Trusted Headers Instead of Forwarding Verbatim

Assumptions for this example:

- Edge Nginx receives **public HTTPS directly from clients**.
- Edge has internal IP `10.0.0.10` and forwards to origin `10.0.0.20:8080`.
- Only one public hostname `api.example.test` is allowed.
- No CDN or other proxy sits in front of the edge; otherwise, IP-resolution logic must be adjusted.

The following snippet belongs in the `http` context at the **edge** (certificate paths are illustrative):

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location / {
        proxy_pass http://10.0.0.20:8080;
        proxy_http_version 1.1;

        # Host/origin asserted by edge; do not forward arbitrary Host.
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Edge is the first proxy; discard client-claimed IP chains.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Remove other headers the backend might mistake as trusted sources.
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URL "";
        proxy_set_header X-Rewrite-URL "";
        proxy_set_header X-Authenticated-User "";
    }
}
```

When `proxy_set_header` is set to an empty string, the corresponding header is omitted from the upstream `proxy_pass` request. The removed headers here are **illustrative examples of names a backend might consume**; audit the exact headers your real system honors.

This configuration enforces a trust boundary provided **the edge is the mandatory entry point**. If clients can connect directly to `10.0.0.20:8080` or the backend, callers bypass all edge stripping/overwriting. Firewalls/security groups/network policies or service-to-service authentication are required to protect the origin.

### 9.1. Why not default to $proxy_add_x_forwarded_for at the first edge?

The common directive:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

**does not strip forged inputs automatically**: it preserves the client-sent string and appends `$remote_addr`. This can work if the entire downstream pipeline is built to evaluate trusted proxy chains, yet it is risky for applications that simply grab the first XFF element.

When the edge is the first proxy, `proxy_set_header X-Forwarded-For $remote_addr;` is usually simpler and spares the backend from choosing among unverified elements. In multi-proxy topologies, maintain a consistent strategy from first ingress all the way to the backend.

### 9.2. proxy_set_header directives inherit as a group

Consider:

```nginx
http {
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header Host api.example.test;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Because `location /api/` defines **one** `proxy_set_header` of its own, it does not inherit the `proxy_set_header` set from `http` under standard Nginx rules. The backend may receive an unexpected Host and `X-Forwarded-Proto`, or see raw client values if not overwritten.

**Specify the complete required header set inside the location**, or include an appropriate snippet right there. Do not test only the newly added header; verify all critical existing headers as well.

## 10. Nginx Origin: Using realip with a Specific Edge and Forwarding a Clean IP

Next is the **Nginx origin**, not the edge. Assume the origin accepts connections only from edge `10.0.0.10` over a protected network.

```nginx
# Snippet placed in http {} of the Nginx origin.
set_real_ip_from 10.0.0.10/32;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

log_format trusted_ip_trace
    'effective=$remote_addr peer=$realip_remote_addr '
    'xff="$http_x_forwarded_for" '
    'xfp="$http_x_forwarded_proto" '
    'host="$host" status=$status upstream="$upstream_addr"';

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/trusted-ip-trace.log trusted_ip_trace;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host api.example.test;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Hardcode https only if the edge normalized it
        # and this origin serves solely public HTTPS.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Port 443;

        proxy_set_header Forwarded "";
    }
}
```

With the edge setting XFF to the observed client IP, the origin trusts only the edge IP, and realip sets `$remote_addr` to the effective client. When forwarding to the backend, the origin **constructs headers from the resolved effective IP** rather than blindly passing raw XFF.

Limitations and assumptions:

- `10.0.0.10` must be the **actual edge peer address** on the origin socket, not merely a value written in a header.
- Trusting the edge alone is insufficient if another machine can spoof network origins or connect to the origin directly.
- If the origin has multiple valid ingress sources, define each source's list and policy clearly; do not hardcode HTTPS for public HTTP traffic.
- `$realip_remote_addr` is meaningful when realip replaces an address; if no replacement occurs, it may be empty or not show what you expect.
- A backend reading `X-Forwarded-For` as an IP source must be configured to **trust only the Nginx origin**, not all clients.
- When using `limit_req` at the origin per client IP, `$binary_remote_addr` ties to the **post-realip effective IP** when configured properly; verify with real traffic and the trust chain.

Configuring a trusted peer in realip **does not authenticate HTTP requests**. Endpoint authorization and user identity must still be checked by the application.

## 11. Multi-Hop Case: CDN → Edge → Origin

A more complex topology:

```mermaid
flowchart LR
    C["Client"] --> CDN["Verified CDN"]
    CDN --> E["Edge Nginx"]
    E --> O["Origin Nginx"]
    O --> B["Backend"]
```

Now `$remote_addr` at the edge is initially the **CDN IP**, not the client. If the edge wipes XFF and sets `$remote_addr` without accounting for this, the final app sees the CDN IP.

Proper design workflow:

1. Verify that requests reaching the edge genuinely have a **peer in the trusted CDN network**. Use network isolation/private links or CDN-to-edge authentication.
2. The CDN must generate/overwrite the client IP header per provider contract; never pass client-sent values unmodified.
3. The edge configures realip **trusting only valid CDN addresses**, reading the provider-confirmed header and verifying the effective `$remote_addr`.
4. The edge forwards one verified IP to the origin, or a chain governed by strict rules.
5. The origin trusts only the direct edge and has matching realip settings.
6. The backend trusts only the origin; no other hop may self-assert trusted-proxy status.

Never assume headers like `CF-Connecting-IP`, `True-Client-IP`, or `X-Client-IP` are accurate just from their special names. A CDN-style header can also be **forged by clients** if CDN bypass is possible or the edge fails to check the peer.

### 11.1. real_ip_recursive in a multi-proxy chain

Suppose an origin receives:

```text
Direct peer: 10.0.0.10 (edge)
X-Forwarded-For: 192.0.2.77, 203.0.113.24, 10.0.0.30
                                   │            └─ trusted intermediate proxy
                                   └────────────── untrusted client
```

If `set_real_ip_from` includes **exactly** the proxies traversed and `real_ip_recursive on` is set, Nginx finds the **last untrusted address** walking right to left. Still, the outcome depends on each hop actually appending the observed peer IP rather than re-forwarding old values.

No rule like “just pick the first, second, or third element” holds across all networks. Hop counts and trusted-peer lists can change when adding CDNs, proxies, or service meshes. Own and test the trust-chain configuration as part of system design.

## 12. RFC Standard Forwarded, PROXY Protocol, and Provider Headers

### 12.1. Forwarded is not a trust label

The RFC 7239 `Forwarded` header looks roughly like:

```http
Forwarded: for=203.0.113.24;proto=https;host=api.example.test
```

It can contain multiple elements, `by` parameters, IPv6 addresses, quoted strings, and various escaping rules. It remains an **HTTP header settable by the sender**. Do not use a simple regex to pull IP/hostname and treat the result as verified.

If the application supports `Forwarded`, define **precedence between `Forwarded` and `X-Forwarded-*`**, strip client-sent inputs at ingress, and verify whether the framework reads both in ways that create conflicts.

### 12.2. PROXY protocol is completely different from XFF

Some load balancers pass peer info via the **PROXY protocol** at the start of the TCP connection rather than in HTTP headers. On supporting Nginx builds, the pattern can look like:

```nginx
# Illustrates a listener accepting connections ONLY
# from a load balancer configured to send PROXY protocol.
server {
    listen 8080 proxy_protocol;

    # In the appropriate context when using ngx_http_realip_module:
    # real_ip_header proxy_protocol;
    # set_real_ip_from 10.0.0.10/32;
}
```

PROXY protocol is not automatic proof of identity. If the listener accepts arbitrary Internet clients and trusts client-sent PROXY protocol data, source info can still be spoofed. Use only on protected channels/hops and ensure both sender and receiver agree on PROXY protocol, otherwise connection/protocol errors occur.

### 12.3. WebSocket and gRPC require distinguishing modules

For HTTP/1.1 WebSockets, Nginx normally needs `Upgrade`/`Connection` configured when reverse proxying; these fields play a **hop-by-hop** role, distinct from IP-identifying headers. Do not blindly strip or overwrite all headers in a new location in ways that break WebSockets.

With `grpc_pass`, Nginx uses mechanisms such as `grpc_set_header` for gRPC request headers; do not mechanically copy a `proxy_set_header` snippet assuming it applies to gRPC. Regardless of protocol, the same trust-source principles apply to identity, scheme, and IP metadata.

## 13. Direct Impact on Security and Performance

### 13.1. Rate-limit bypass and corrupt IP reporting

Suppose a limiter uses the effective client IP:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=client_rate:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=client_rate burst=10 nodelay;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

If realip is **not enabled** at an origin behind an edge, multiple clients may share **the single edge IP**, causing shared rate limits that falsely throttle legitimate users. If realip **trusts the entire Internet** or the backend grabs client-set XFF prefixes, attackers can rotate header values across requests to evade IP-based quotas.

IP-based limiters are also incomplete attack defenses: users may sit behind shared NAT, switch mobile IPs, or use botnets with many IPs. Combine with authentication, user/API keys, quotas, traffic analysis, and appropriate edge defenses.

### 13.2. ACL bypass or wrong authorization decisions

```nginx
# Example access control in a location.
location /internal-reports/ {
    allow 192.0.2.0/24;
    deny all;
    proxy_pass http://127.0.0.1:9000;
}
```

`allow`/`deny` rules evaluate against the client IP Nginx recognizes at the check phase. If `$remote_addr` was overwritten by a forged XFF via a misconfigured realip rule, an outsider can be evaluated as belonging to an allowed range.

Never use `192.0.2.0/24` as a real allowlist—this is a documentation example. In real systems, allowlist only necessary ranges and never treat IP allowlisting as a replacement for authentication/authorization, especially for sensitive data.

### 13.3. Cache poisoning, redirects, and cookies

A backend may embed unverified Host/Proto into `Location`, `Set-Cookie`, absolute links, or cache keys. With shared caches, responses generated from a forged hostname can be cached beyond their intended scope; cache rules must account for Host, authorization, cookies, and tenant isolation.

`proxy_redirect` can rewrite **certain `Location`/`Refresh` headers from upstream**, yet it does not make client headers trustworthy, does not rewrite URLs inside HTML/JSON, and does not fix application password-reset email generation. The primary solution is **normalizing hostname/public origin at ingress** and restricting which hosts the app accepts.

### 13.4. Logging can also be deceived

If logs print `$http_x_forwarded_for` and treat it as the “real IP”, an attacker can make reports show false IP ranges. Logs should distinguish:

- **direct peer** connecting to Nginx;
- **effective IP** after realip;
- **raw forwarded chain** for investigations (marked as untrusted data);
- system-generated request ID and upstream/backend IDs.

Avoid logging arbitrary headers containing sensitive data directly. Logging pipelines require retention limits, access controls, and protection against format ambiguity; use structured fields and proper escaping.

## 14. Self-Contained Lab: Proving the Edge Overwrites Spoofed Headers

This lab runs **two Nginx servers on the same host**: the first simulates an HTTP edge on `:8080`, and the second simulates an echo backend on `127.0.0.1:9000`. Because this is a local HTTP lab, the edge sets `X-Forwarded-Proto` to `http`. No TLS or separate app backend is required.

**Prerequisites:** both ports are free, the snippet sits inside the `http` context of a test Nginx, and no other virtual host conflicts on those ports. Avoid applying lab configs directly to production.

### 14.1. Echo backend to inspect actually received request headers

```nginx
server {
    listen 127.0.0.1:9000;
    server_name echo.internal;

    location = /debug {
        default_type text/plain;

        return 200 "backend_peer=$remote_addr\nhost=$host\nxff=$http_x_forwarded_for\nxri=$http_x_real_ip\nxfp=$http_x_forwarded_proto\nxfh=$http_x_forwarded_host\nxfport=$http_x_forwarded_port\nforwarded=$http_forwarded\n";
    }
}
```

This endpoint is **strictly for lab use**. Never expose a header-echo endpoint to the production Internet: it can leak network topology and sensitive request values. `$http_*` variables reflect headers received by the backend; `backend_peer` is the direct connection from the Nginx edge to the backend, not the client IP.

### 14.2. Simulated edge: accept only one Host, sanitize headers

```nginx
server {
    listen 8080 default_server;
    server_name _;
    return 421;
}

server {
    listen 8080;
    server_name api.example.test;

    location = /debug {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host api.example.test;

        # Lab edge receives HTTP on :8080.
        proxy_set_header X-Forwarded-Proto http;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Port 8080;

        # Discard client-sent XFF/XRI; use connection IP.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Do not pass Forwarded or route-override headers to backend.
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URL "";
        proxy_set_header X-Rewrite-URL "";
    }
}
```

Both `server` blocks share `listen 8080` with distinct `server_name` values. The default server returns 421 for unmatched hostnames, while `api.example.test` routes to the lab echo. Adjust curl commands if using different ports or IPs.

### 14.3. Testing spoofed headers

Validate configuration then reload using your lab instance's workflow:

```bash
sudo nginx -t
sudo nginx -s reload
```

Send a request containing intentionally bogus headers:

```bash
curl -i 'http://127.0.0.1:8080/debug' \
  -H 'Host: api.example.test' \
  -H 'X-Forwarded-For: 192.0.2.77' \
  -H 'X-Real-IP: 192.0.2.88' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 443' \
  -H 'Forwarded: for=192.0.2.77;proto=https;host=attacker.example'
```

When called from the Nginx machine itself over loopback, the backend body typically looks like:

```text
backend_peer=127.0.0.1
host=api.example.test
xff=127.0.0.1
xri=127.0.0.1
xfp=http
xfh=api.example.test
xfport=8080
forwarded=
```

When connecting from another host, `xff`/`xri` will be the IP the edge actually saw on that connection, not necessarily `127.0.0.1`. What to confirm is that **client-sent forged values `192.0.2.77`, `attacker.example`, and `https` were not passed through to the backend**.

Also test an invalid hostname:

```bash
curl -i 'http://127.0.0.1:8080/debug' \
  -H 'Host: attacker.example'
```

With the lab configuration loaded properly, this request hits the default server and is expected to return `421` without calling the backend.

### 14.4. Testing error-prone variants

| Test | When edge is properly configured | When misconfigured |
| --- | --- | --- |
| Send forged XFF `192.0.2.77` | Backend sees edge-observed peer IP | Backend sees forged XFF or unsanitized chain |
| Send `X-Real-IP: 127.0.0.1` | Backend receives edge-set IP | Backend trusts client claiming localhost |
| Send XFP `https` to HTTP lab | Backend sees `http` | Backend sees client-forged `https` |
| Send XFH `attacker.example` | Backend sees `api.example.test` | Redirects/links may carry attacker's domain |
| Send `Forwarded: host=attacker.example` | Backend does not receive field | Framework reads Forwarded, conflicting with XFH |
| Send Host `attacker.example` | Default server rejects | Request reaches backend or generates bad redirect |
| Call backend directly at `:9000` | Backend binds only loopback, unreachable from Internet | Public backend accepts forged headers, bypassing edge |
| Switch edge XFF from `$remote_addr` to `$proxy_add_x_forwarded_for` | Must parse chain properly before trusting | App grabs first element and gets spoofed |

If any result differs from the table, verify the request actually hit this lab, the config file was included, no other intermediate proxy interfered, and curl did not use an environment HTTP proxy.

## 15. Practical Observation: Distinguishing Raw Data from Interpreted Data

In the `http` context you can define a dedicated investigation log format:

```nginx
log_format forwarded_trace
    'effective_ip=$remote_addr original_peer=$realip_remote_addr '
    'xff="$http_x_forwarded_for" xri="$http_x_real_ip" '
    'xfp="$http_x_forwarded_proto" xfh="$http_x_forwarded_host" '
    'host="$host" raw_host="$http_host" '
    'status=$status upstream="$upstream_addr" request_id="$request_id"';

access_log /var/log/nginx/forwarded-trace.log forwarded_trace;
```

When using realip, compare `effective_ip` with `original_peer`. When realip is disabled or performs no replacement, do not assume `original_peer` always holds a useful value.

Investigation workflow:

1. **Identify the receiving layer:** did the client hit the edge or the origin? What is the connection's actual peer IP?
2. **Read trust config:** which CIDR does `set_real_ip_from` point to? Does it trust an overly broad subnet? Is `real_ip_recursive` on or off?
3. **Audit XFF:** which proxy added each element, and could client-claimed values sit on the left?
4. **Check edge overwrites:** are Host, XFH, XFP, X-Real-IP, XFF, and identity headers generated by the edge?
5. **Inspect the backend:** which headers does the backend use for IP/scheme/host, and does the framework have overly permissive trust-proxy settings?
6. **Test toggling each header from the client:** if the app changes IP/user/hostname when only untrusted headers are modified, that signals a configuration issue.
7. **Check bypass paths:** can the origin/backend be reached directly or from other pods/services?

`nginx -T` shows the configuration Nginx actually loaded; `nginx -t` checks syntax and certain loading conditions. Neither **replaces end-to-end security testing**.

## 16. Common Incidents and Remediation

| Symptom | Possible cause | Verification / remediation |
| --- | --- | --- |
| Backend logs all users as the edge IP | Origin fails to restore client IP or edge does not pass IP | Check XFF from edge, realip, and trusted hops |
| Backend receives `127.0.0.1` when external client sends forged XRI | Backend trusts client-sent `X-Real-IP`, edge does not overwrite | Strip/overwrite XRI at edge, block bypass |
| Rate limiting bypassed by rotating XFF | App or realip trusts forged XFF data | Check IP-reading algorithm, trust proxy, and limiter key |
| IP-based `allow`/`deny` permits unauthorized callers | `$remote_addr` modified via overly broad realip trust | Narrow `set_real_ip_from`, secure network, enforce auth |
| Nginx origin always sees proxy IP despite realip enabled | Wrong `real_ip_header`, peer missing from trusted list, header not sent | Check real peer and actual received XFF data |
| Backend treats HTTP request as HTTPS | Client spoofed XFP or upstream trusts wrong header | Normalize XFP at edge, protect origin |
| Backend always issues HTTP redirects despite public HTTPS | Intermediate proxy overwrites XFP with `$scheme=http` | Preserve trusted public scheme across hops |
| Password reset links point to external domain | Client Host/XFH injected into URL | Canonical origin, trusted hosts, edge overwrite |
| App trusts `X-Authenticated-User: admin` | Identity header passed from client without verification | Block/strip at ingress, emit identity header from authenticating gateway |
| Backend sees conflicting Forwarded and XFH | No single source of truth or unfiltered headers | Define precedence and normalize at edge |
| Edge WAF/rate limit works, yet direct origin calls succeed | Origin has public/bypass path | Network policies/firewalls/mTLS and origin authentication |
| Changing `proxy_set_header` in location drops Host/XFP | Parent header group not inherited | Declare all needed headers in location or include snippet |
| Real IP sits at end of XFF yet app picks first element | App ignores trusted proxy chain | Pass clean IP or configure trust proxy matching topology |
| After adding CDN, app logs CDN IP instead of client | Edge uses `$remote_addr` (CDN IP) without properly trusting CDN | Verify CDN source, adjust realip and forwarding chain |
| WebSocket/gRPC APIs break after “header cleanup” | Stripped protocol headers or wrong module directives | Separate identity headers from Upgrade/metadata, verify protocol settings |
| Logs show IP without distinguishing spoofed entries | Only raw XFF logged | Log peer and effective IP alongside, review trust config |

## 17. Applied Exercises and Answers

**Question 1.** Real client at IP `203.0.113.24` sends `X-Forwarded-For: 192.0.2.77`. The edge receives the client directly and sets `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`. What header is sent to the origin?

**Answer:** Typically `X-Forwarded-For: 192.0.2.77, 203.0.113.24`. The leading element can be client-injected; do not take it as the real IP by default.

**Question 2.** If the edge is the first proxy and switches to `proxy_set_header X-Forwarded-For $remote_addr;`, does the client's forged XFF reach the origin?

**Answer:** No, provided requests truly pass through the edge and the edge overwrites properly. The origin receives the IP observed by the edge from the connection; still protect the origin against bypass.

**Question 3.** Why is `set_real_ip_from 0.0.0.0/0;` dangerous on a public listener?

**Answer:** It treats every peer as a trusted proxy. Client-sent XFF headers can alter `$remote_addr` and IP-based decisions.

**Question 4.** An origin receives HTTP from a TLS edge and reads `$scheme=http`. Can you rely on `X-Forwarded-Proto: https` sent directly by any client to detect public HTTPS?

**Answer:** No. Trust XFP only when created/overwritten by a verified edge without origin bypass; or hardcode public HTTPS if the system contract strictly allows only HTTPS.

**Question 5.** The backend constructs `https://$http_x_forwarded_host/reset?token=...`. If a client can set XFH, what is the risk?

**Answer:** Attackers can generate password-reset links pointing to an attacker-controlled domain. Use a canonical origin/hostname allowlist and validate the forwarded-host source.

**Question 6.** After Nginx runs realip, is `$remote_addr` always the socket peer IP?

**Answer:** No. It may be the **effective post-replacement** client IP. Use `$realip_remote_addr` and trust configs to inspect the initial peer when realip performs a replacement.

**Question 7.** Why can `proxy_set_header Host api.example.test;` at the `http` level lose effect after adding `proxy_set_header X-Request-ID $request_id;` in a `location`?

**Answer:** The `proxy_set_header` group follows special inheritance rules: a location defining its own directives does not inherit the parent's set. Declare/include all needed fields inside the location.

**Question 8.** A CDN sits in front of the edge. The edge sets XFF to `$remote_addr` without a realip config for the CDN. Whose IP does the backend see?

**Answer:** Typically the CDN's IP, not the client's. Verify the CDN source and restore the client IP from the trusted proxy chain before forwarding.

**Question 9.** Is `Forwarded: for=127.0.0.1;proto=https` safer than `X-Forwarded-For: 127.0.0.1` if sent by the client?

**Answer:** No. It uses a different representation standard, yet remains a client-controlled header unless normalized at ingress.

**Question 10.** An application grants admin access if `X-User-Role: admin`. The edge fails to strip client-sent headers. What is the consequence?

**Answer:** Clients can self-assert admin privileges. Implement real authentication/authorization, emit identity assertions only from an authenticated gateway, and block bypasses.

**Question 11.** An Nginx origin uses `limit_req_zone $binary_remote_addr` without enabling realip behind an edge. How can users affect one another?

**Answer:** Everyone can be throttled together under the single edge IP. To rate-limit by client IP, restore the IP reliably; avoid blindly trusting XFF.

**Question 12.** Why is reading headers in `curl -i` from the client insufficient to prove the backend receives clean XFF?

**Answer:** Forwarded headers are **request headers on the proxy → backend hop**, not necessarily echoed in responses. Use backend echo/request logging or upstream tracing to verify.

## 18. Deployment Checklist for Protecting IP/Host/Scheme Information

1. **Diagram all hops** from client to CDN, edge, Nginx origin, and backend; note clearly where TLS terminates.
2. **Define sources of truth** for client IP, scheme, and public hostname; never allow conflicting headers to decide together.
3. **Restrict origin access paths** so clients cannot bypass the header-normalizing proxy.
4. **Enumerate trusted proxies** using exact required IPs/CIDRs; avoid `0.0.0.0/0` and overly broad private ranges.
5. **Normalize at ingress**: strip or overwrite XFF, X-Real-IP, XFP, XFH, Forwarded, and identity headers used by the backend.
6. **Pick an XFF policy matching topology**: a single verified IP at the first edge or a chain with clear trust logic; never assume the first element is accurate.
7. **Align application framework settings**: trusted proxy/host, canonical URLs, IP parsers, authentication, and redirect/cookie logic.
8. **Verify `proxy_set_header` inheritance** in every `location` so critical fields are not dropped.
9. **Preserve protocol requirements**: handle WebSocket Upgrade, gRPC metadata, and hop-by-hop headers with proper modules rather than blind filtering.
10. **Test with spoofed values** in XFF/XRI/XFP/XFH/Host/Forwarded; check what the backend actually receives, not just HTTP status codes.
11. **Monitor multi-layer logs** covering actual peer, effective IP, raw XFF, scheme, Host, upstream, and request ID; protect log data.
12. **Test bypass paths** and multiple proxy hops, then re-verify rate limiting, IP ACLs, login/reset URLs, caching, and redirects.

**Conclusion:** `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto`, and `X-Forwarded-Host` are **transports for passing info between proxies**, not authentication signatures. Security arises only when you control **who is allowed to send**, **whether proxies overwrite data properly**, and **which trust list the backend uses for interpretation**. Maintaining this boundary ensures an Nginx reverse proxy works accurately across TLS edges, upstreams, load balancing, and security layers without turning client-claimed headers into proof of identity.

## References

- [Nginx — ngx_http_realip_module: set_real_ip_from, real_ip_header, real_ip_recursive](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
