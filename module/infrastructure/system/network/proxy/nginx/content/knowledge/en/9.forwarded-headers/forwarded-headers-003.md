# Passing Host, Original Protocol, Original IP, and Original Port to the Application

When a browser connects directly to an application, the application typically observes the domain name in HTTP Host, the HTTP/HTTPS protocol, the peer's IP address, and the port it is listening on. However, when placing **Nginx as a reverse proxy**, the values the backend directly sees are usually **the details of the Nginx → backend connection**, not the original connection details from the user.

For example, a user visits **https://shop.example.test:443/api/orders** from public IP **198.51.100.25**. Nginx receives HTTPS and proxies over HTTP to backend **10.0.1.11:8080**. Without clear forwarding conventions, the backend may mistakenly assume the request used HTTP, came from Nginx's IP, or has an internal hostname. Consequences can include generating wrong redirects, producing HTTP links instead of HTTPS, recording inaccurate IPs in audit logs, rate-limiting the wrong user, or breaking Secure cookies and logins.

This lesson belongs to the **Headers and Original IP** chapter of the **NETWORK_PROXY_NGINX** module. The focus is on passing **Host, original protocol, original IP, and original port** to the application using controlled headers, while defining **trust boundaries** to prevent clients from spoofing IPs or protocols. Examples apply to systems using Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

## 1. Why Does the Backend See Different Information Than the Client?

Consider the flow:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.25<br/>https://shop.example.test:443"] -->|"HTTPS :443"| N["Nginx<br/>public edge"]
    N -->|"HTTP to 10.0.1.11:8080"| A["Backend API"]
    A --> D[("Database")]
~~~

Nginx creates a new connection to the backend. That new connection may use a different protocol, peer address, and port than the initial connection.

| Attribute | Client → Nginx | Nginx → backend |
| --- | --- | --- |
| Scheme | HTTPS | Can be HTTP |
| Public domain | shop.example.test | May be forwarded accurately by Nginx, or default to the upstream name |
| Port | 443 | 8080 |
| Peer IP address | 198.51.100.25, if directly connected | Nginx's IP |
| TLS | Nginx receives and terminates TLS | No automatic TLS if `proxy_pass` uses `http://` |

**Original IP** is the client address reliably observed at the access boundary, not necessarily always the end device's IP: NAT, VPN, or CDNs can mask the user's internal address. Forwarded headers cannot by themselves discover the true identity or device behind NAT.

Nginx must actively pass public metadata into **the HTTP headers of the request sent to the backend**. The backend must be configured to **trust those headers only when requests arrive through a controlled proxy chain**.

## 2. Four Attributes and Commonly Used Headers

| Information to pass | Common header | Meaning | Trust notes |
| --- | --- | --- | --- |
| Public Host | **Host** and optionally **X-Forwarded-Host** | Target domain/name requested by the client | Client sends Host itself; requires a valid-domain policy |
| Original protocol | **X-Forwarded-Proto** | Scheme at the outermost entry point, e.g. `https` | Do not take directly from untrusted clients |
| Client IP at edge | **X-Real-IP**, **X-Forwarded-For** | An identified IP or the chain of traversed hops | Headers can be spoofed by clients if uncontrolled |
| Public port | **X-Forwarded-Port** | Port used by the client, e.g. 443 or 8443 | Practical header by deployment convention, not inherently authenticated |

Another header is the HTTP-standard **Forwarded** (RFC 7239), which can combine attributes such as `for`, `proto`, and `host` into a single field. This does not mean Nginx always generates that header automatically; some frameworks prefer **Forwarded**, while others prefer the **X-Forwarded-*** group. The contract must be agreed upon on **both proxy and backend**, especially avoiding having both header sets present and conflicting.

Example metadata for a public request:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
X-Forwarded-Host: shop.example.test
X-Forwarded-Proto: https
X-Forwarded-Port: 443
X-Real-IP: 198.51.100.25
X-Forwarded-For: 198.51.100.25
~~~

This is **the request a backend might receive** after Nginx, not advice for external clients to set forwarded headers themselves and have the backend trust them. In a secure architecture, **a trusted proxy is the party that generates, replaces, or normalizes** this metadata.

## 3. Host: Public Domain and Upstream Name Are Not the Same

By default, unless configured otherwise, the Nginx proxy module sends a **Host** header upstream based on **$proxy_host**. With **proxy_pass http://api_backend**, the default outgoing Host may be **api_backend**, not the public domain **shop.example.test**.

Example:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9000;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://api_backend;
        proxy_set_header Host $host;
    }
}
~~~

**proxy_set_header Host $host** instructs the backend to receive the Host Nginx determined for the HTTP request, typically **shop.example.test** in this example. This is useful when the backend needs to:

- Generate absolute URLs in emails, redirects, or responses.
- Select a tenant/site in a multi-hostname application.
- Check against a list of allowed hosts.
- Build callback paths using the public domain.

### 3.1. Distinguishing $host, $http_host, and $proxy_host

| Variable | Represents | Notes |
| --- | --- | --- |
| **$host** | Hostname Nginx determines from the request line, Host header, or `server_name` in fallback order | Usually does not carry a port; may use a fallback name if the request lacks Host |
| **$http_host** | Value of the HTTP Host header received by Nginx | May include a port, e.g. `shop.example.test:8443`; can be empty; is client-sent data |
| **$proxy_host** | Hostname/port from the `proxy_pass` target | May be an internal upstream name, not the public name |
| **$server_name** | Name of the server block handling the request | A vhost configuration, not necessarily identical to the client-sent name |

For example, if the client sends **Host: shop.example.test:8443**: typically **$host** provides the hostname **shop.example.test**, whereas **$http_host** retains the value with the port. If the application needs to know the **public port**, explicitly design forwarding **X-Forwarded-Port** or a valid authority rather than assuming Host always includes a port.

**Important:** using **$host** does not automatically make Host safe data. It can originate from the client's request. Configure a default virtual host that handles unknown names explicitly, and ensure the backend accepts only permitted hostnames.

### 3.2. When is X-Forwarded-Host used?

If Nginx needs to set the **Host** header to an internal hostname for backend routing, while the application needs the external hostname to generate URLs, you can use:

~~~nginx
location / {
    proxy_pass http://api_backend;
    proxy_set_header Host api.internal.example.test;
    proxy_set_header X-Forwarded-Host $host;
}
~~~

Then the backend can read **Host: api.internal.example.test** to identify the upstream virtual host and **X-Forwarded-Host: shop.example.test** for public context. **Not every framework automatically prioritizes X-Forwarded-Host**: you must configure the application and protect the backend connection path.

If the backend does not need an internal hostname, the simpler approach is usually sending **Host $host** consistently. Avoid setting both Host and X-Forwarded-Host in conflicting ways without a clear contract.

## 4. Original Protocol: $scheme Differs from X-Forwarded-Proto

The **$scheme** variable reflects the scheme **Nginx receives on the current connection**: `http` or `https`. In a model where Nginx receives TLS directly from the client, you can use:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

When a user calls **https://shop.example.test/api/orders**, Nginx receives HTTPS so **$scheme=https**, even though Nginx forwards to the backend over HTTP. The backend knows the public URL uses HTTPS and can generate callbacks or redirects with the same scheme.

### 4.1. When TLS terminates at a CDN/load balancer

Consider another architecture:

~~~mermaid
flowchart LR
    C["Client<br/>HTTPS :443"] -->|"TLS"| L["Load balancer<br/>TLS termination"]
    L -->|"HTTP :8080"| N["Internal Nginx"]
    N -->|"HTTP :9000"| A["Backend"]
~~~

In this diagram, the internal Nginx may see:

~~~text
$scheme       = http
$server_port  = 8080
$remote_addr  = load balancer IP, if realip has not been applied
~~~

However, the user's **public context** is:

~~~text
external scheme = https
external port   = 443
client IP       = value determined by the trusted load balancer
~~~

If Nginx forwards **X-Forwarded-Proto $scheme**, the backend will receive **http**, which can generate HTTP URLs or cause an HTTP → HTTPS redirect loop. If it forwards **X-Forwarded-Port $server_port**, the backend receives **8080** instead of 443.

Therefore, distinguish **the protocol/port Nginx receives** from **the client's protocol/port at the outer edge**. Across multiple proxy layers, use only metadata **issued by a trusted layer**, or set a known fixed value according to the network contract.

## 5. Original Port: $server_port Is Not Always the Public Port

The port in a URL is part of the authority. For **https://shop.example.test/**, the default HTTPS port is **443**. For **https://shop.example.test:8443/**, the public port is **8443**.

| Scenario | Port client uses | Nginx listens on | How to determine public port |
| --- | --- | --- | --- |
| Client → Nginx directly, standard HTTPS | 443 | 443 | `$server_port` can accurately represent 443 |
| Client → Nginx directly, custom HTTPS | 8443 | 8443 | `$server_port` can accurately represent 8443 |
| Client → LB:443 → Nginx:8080 | 443 | 8080 | `$server_port` is **not** the public port |
| Client → CDN:8443 → LB → Nginx:8080 | 8443 | 8080 | Must come from an edge contract/trusted signal |

**X-Forwarded-Port** is a common convention but not a verification mechanism. When Nginx directly receives public connections, you can typically use:

~~~nginx
proxy_set_header X-Forwarded-Port $server_port;
~~~

When sitting behind an LB that serves only external HTTPS on port 443, you can explicitly send:

~~~nginx
# Valid only if the network contract guarantees external clients always use HTTPS:443.
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Port 443;
~~~

If the LB supports multiple external schemes or multiple public ports, do not hardcode **https/443**. Instead, the LB must **overwrite** incoming metadata with information it observes, and Nginx must **trust only the identified LB**. No Nginx variable can automatically read the client's actual port if the preceding layer does not pass that information along.

## 6. Original IP: $remote_addr, X-Real-IP, and X-Forwarded-For

When Nginx receives requests directly from clients, **$remote_addr** is normally the IP of the TCP connecting peer; this could be the user's public IP, a NAT gateway, or an intermediate proxy. When Nginx sits behind an LB, **$remote_addr** is normally the LB's IP, unless trusted realip configuration or another transport-layer address mechanism is used.

### 6.1. X-Real-IP holds a single address

~~~nginx
proxy_set_header X-Real-IP $remote_addr;
~~~

The **X-Real-IP** header is a common convention containing a single IP address determined by the proxy. It does not create a new authentication protocol. If Nginx is at the public edge, this value can be the peer address Nginx observes. If behind a trusted proxy with realip configured accurately, it can be the client address determined from the proxy chain.

### 6.2. X-Forwarded-For is a list

The **X-Forwarded-For (XFF)** header typically stores a list of IPs across hops, usually comma-separated:

~~~http
X-Forwarded-For: 198.51.100.25, 10.20.0.11, 10.30.0.7
~~~

The order is normally understood from left to right as the proxy-reported client followed by subsequently appended hops. However, **the left part can be populated by the client itself**. You cannot take the first IP of every XFF header and assume it is a verified client IP.

Nginx provides the variable:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

**$proxy_add_x_forwarded_for** equals the incoming **X-Forwarded-For** value plus **$remote_addr**, separated by a comma; if there is no existing header, the value is **$remote_addr**. This is a common chaining pattern **after** preceding components have properly enforced trust boundaries.

For example, if a public client sends a forged header:

~~~http
X-Forwarded-For: 203.0.113.99
~~~

and Nginx actually observes peer **198.51.100.25**, simply appending can produce:

~~~http
X-Forwarded-For: 203.0.113.99, 198.51.100.25
~~~

If the backend naively trusts **the first address**, an attacker can spoof an IP. Therefore, at **the first edge proxy controlled by the organization**, if there is no need to retain client-claimed entries, an easy-to-understand safe policy is to **overwrite XFF with the observed peer IP**:

~~~nginx
# Nginx directly receives client connections.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Real-IP $remote_addr;
~~~

That way, client-sent XFF headers are not forwarded verbatim to the backend. At trusted intermediate proxies, the XFF chain can be extended, but the backend must still use a trusted-proxy recognition algorithm rather than arbitrarily taking the first element.

## 7. Trust Boundaries: Preventing IP, Protocol, and Host Spoofing

**Forwarded headers are ordinary HTTP data.** Any client can send them in an initial request unless a trusted proxy strips, overwrites, or validates the source before forwarding to the backend.

Three common attack categories:

1. **IP spoofing:** a client sends a fake `X-Forwarded-For` to bypass rate limits or IP allowlists if the application mistakenly trusts it.
2. **Protocol spoofing:** a client sends `X-Forwarded-Proto: https` even when actually using HTTP, causing the application to misread transport security or generate incorrect URLs.
3. **Host header injection:** a client sends an abnormal `Host` or `X-Forwarded-Host`, causing the application to generate redirects or password-reset links pointing to an invalid domain.

The system must satisfy **both conditions**:

- **At the proxy:** allow only known proxies to connect to the backend; reset/normalize headers the application trusts; determine accurate public scheme/port/host.
- **At the backend:** enable trusting forwarded headers only for trusted hops, verify the hostname allowlist, and perform business authentication/authorization independently of IP or Host.

**Do not configure trusting all IPs**, such as trusting XFF from the entire Internet by default. IP allowlisting is a supplementary defense layer, not an identity system; notably, clients can use NAT, VPNs, or dynamic addresses.

## 8. The realip Module: Extracting Client IP Through a Trusted Proxy

Nginx includes the **ngx_http_realip_module**, used to replace the address Nginx presents as the client IP when requests come from a trusted proxy. Key directives:

~~~nginx
# Place in http or server where Nginx authorizes these directives.
# 10.20.0.0/16 is solely an illustrative LB subnet.
set_real_ip_from 10.20.0.0/16;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
~~~

Meaning:

- **set_real_ip_from:** specifies IPs/CIDRs of trusted peers permitted to supply addresses via the realip header. This must be the actual LB/CDN/proxy list, not an arbitrarily broad network.
- **real_ip_header:** the header containing IP information used by the realip module. Here, `X-Forwarded-For`.
- **real_ip_recursive on:** when multiple addresses appear in XFF, Nginx searches the chain appropriately to identify **the last address not belonging to trusted proxy networks**. If off, when the current peer is trusted, Nginx typically uses the last address in the header.

Suppose:

~~~text
Real client:              198.51.100.25
Trusted load balancer:    10.20.0.11
Nginx receives conn from: 10.20.0.11
LB-controlled XFF:        198.51.100.25
~~~

After realip succeeds:

~~~text
$remote_addr        -> 198.51.100.25 (client IP after realip)
$realip_remote_addr -> 10.20.0.11 (initial peer IP before realip)
~~~

**$realip_remote_addr** is useful when investigating which proxy directly sent the request to Nginx. If the realip module did not perform address replacement, this variable may not hold the same value as in the scenario above.

### 8.1. Prerequisites before trusting XFF

Simply having **set_real_ip_from** is not enough to be safe. You must know precisely what the LB does with client-sent headers:

- If the LB **overwrites** XFF with the actual peer IP, the chain at Nginx starts from LB-controlled data.
- If the LB **appends** the actual peer IP to an untrusted chain, Nginx and the backend must pick the address at the trusted proxy boundary rather than blindly reading the first value.
- If the LB merely **passes through** client-sent XFF verbatim, the data can be forged even if the request arrives from a trusted LB IP.

If the LB uses an **X-Real-IP** header that the LB overwrites under a clear contract, Nginx can configure **real_ip_header X-Real-IP** instead of XFF. Choose only an IP source that matches how the LB truly operates; never assume accuracy from the header's name.

### 8.2. Realip affects both logs and rate limiting

After realip modifies **$remote_addr**, directives or variables based on the client address (such as **$binary_remote_addr** in `limit_req_zone`, or access logs using `$remote_addr`) may use the realip-determined IP. Therefore, a trust-chain bug can break **rate limits, audit logs, and allow/deny**, not just a header forwarded to the backend.

**Do not set `set_real_ip_from 0.0.0.0/0`** just to “get the real IP.” That setting trusts every IPv4 source supplying the header and can let clients spoof addresses when reaching Nginx directly. When trusting multiple proxies, declare their exact IP ranges and keep them updated as infrastructure changes.

## 9. Sample Configuration A: Nginx Directly Receiving Public HTTPS

Assumptions:

- Clients connect **directly** to Nginx over HTTPS port 443.
- Nginx is the first public proxy controlled by the organization, with no CDN/LB in front.
- Backend API runs at **10.0.1.11:8080** and **10.0.1.12:8080**; the backend cannot be called directly from the Internet.
- Permitted domain is **shop.example.test** with corresponding TLS certificates.

Example configuration placed inside Nginx's **http { ... }**:

~~~nginx
upstream shop_api {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        proxy_pass http://shop_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;

        # Nginx is the edge; do not keep client-sent XFF.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # If the backend prioritizes RFC Forwarded, prevent unverified
        # client headers under the name Forwarded from passing through.
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

For a request to **https://shop.example.test/api/orders**, the backend might receive:

~~~text
Host:               shop.example.test
X-Forwarded-Host:   shop.example.test
X-Forwarded-Proto:  https
X-Forwarded-Port:   443
X-Real-IP:          198.51.100.25
X-Forwarded-For:    198.51.100.25
X-Request-ID:       (ID provided by Nginx)
~~~

These values are illustrative; the actual client address is determined by the connection to Nginx. In the example, **proxy_pass http://shop_api** specifies no URI part so it typically preserves the path **/api/orders**, while **proxy_set_header** directives only manage HTTP metadata and do not change the path.

Certificates and private key permissions must be protected. If placing Nginx behind another proxy, **do not copy sample A verbatim**, because `$scheme`, `$server_port`, and `$remote_addr` may no longer describe the public connection.

## 10. Sample Configuration B: HTTPS Terminated at the Load Balancer

Assumptions:

- Clients are **only allowed** to reach the system via the external LB on **HTTPS:443**.
- The LB in network **10.20.0.0/16** forwards requests over HTTP to Nginx port **8080**; Nginx **does not expose this port to the Internet**.
- The LB overwrites Host per allowed domains, overwrites or builds XFF in a controlled manner, and client IP info can be extracted by Nginx via realip.
- External scheme and port are always **https/443** per the network contract. If not, this pattern must be adapted.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Trusted LB
    participant N as Internal Nginx
    participant A as Backend
    C->>L: HTTPS :443, Host=shop.example.test
    Note over L: Determine real client IP and filter Host
    L->>N: HTTP :8080, LB-controlled XFF
    Note over N: realip trusts only LB source IP
    N->>A: HTTP :9000, XFP=https, XPort=443
    Note over A: Trust headers only from protected Nginx
    A-->>N: 200 OK
    N-->>L: 200 OK
    L-->>C: HTTPS response
~~~

Example:

~~~nginx
# Inside http { ... } of the internal Nginx.
set_real_ip_from 10.20.0.0/16;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

upstream shop_api {
    server 10.30.0.21:9000;
    server 10.30.0.22:9000;
}

server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://shop_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;

        # External scheme and port guaranteed by the LB contract.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # $remote_addr is resolved by realip if the request arrives from the trusted LB.
        # Send one controlled value rather than passing raw XFF verbatim.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

Here, **$scheme=http** and **$server_port=8080** belong to the LB → Nginx hop, so they must not be used in place of the external protocol/port. Setting **https** and **443** is **intentional**, valid only because the example assumes the LB enforces external clients on HTTPS:443.

If the LB accepts HTTP:80, HTTPS:443, and custom ports, Nginx must use metadata **overwritten and guaranteed by the LB**—such as LB-reported scheme/port—alongside connection-source verification and validation of allowed values; never blindly trust **$http_x_forwarded_proto** or **$http_x_forwarded_port** from Internet requests.

Sample B also requires network controls: firewalls, security groups, or network policies permitting only the LB to connect to `Nginx:8080` and only Nginx to connect to the backend. Proper header configuration cannot protect a backend if an attacker can call the backend directly and forge the headers it trusts.

## 11. With Multiple Proxies: Building and Reading the XFF Chain

Example:

~~~text
Client 198.51.100.25
    |
    v
CDN
    |
    v
LB 10.20.0.11
    |
    v
Nginx 10.30.0.10
    |
    v
Backend
~~~

If the CDN/LB is properly configured **not to trust arbitrary client-injected XFF data**, a controlled chain can represent the traversed addresses. Each trusted hop can append the peer address it directly observes.

~~~http
X-Forwarded-For: 198.51.100.25, 203.0.113.10, 10.20.0.11
~~~

**Do not assume every address in the chain is trustworthy** merely because the header looks valid. You must know each proxy's IP range, who has permission to overwrite, who has permission to append, whether bypass paths to the backend exist, and which IP the backend framework selects from the chain.

When using **real_ip_recursive on** with an accurate trusted-proxy list, Nginx determines the IP to use per the trust boundary rather than merely reading the first address. For systems requiring full-chain auditing, you can log the XFF value as a **source-tagged** investigative signal, while keeping unverified data out of authorization decisions.

When forwarding from Nginx to the backend, two strategies are valid if designed consistently:

| Strategy | Nginx sends | Appropriate when |
| --- | --- | --- |
| **Send resolved IP** | `X-Forwarded-For: $remote_addr`, after trusted realip | The backend only needs the client IP, reducing the risk of trusting a forged element |
| **Maintain proxy chain** | `X-Forwarded-For: $proxy_add_x_forwarded_for`, with a controlled input chain | Backend/observability needs hops and understands trusted proxy boundaries |

Do not use the second strategy merely because an online sample config contains a **$proxy_add_x_forwarded_for** line. You must confirm whether the LB/CDN sanitizes initial headers, whether Nginx accepts direct client connections, and which proxy-trust algorithm the backend uses.

## 12. Standardized Forwarded Header vs. X-Forwarded-* Headers

Some systems use the standardized field:

~~~http
Forwarded: for=198.51.100.25;proto=https;host=shop.example.test
~~~

The **Forwarded** field follows HTTP syntax, supports multiple hops, and requires proper handling of quotes, IPv6 addresses, hostnames containing ports, or special characters. Do not simply concatenate strings arbitrarily to construct `Forwarded` without understanding escaping rules.

| Attribute | X-Forwarded-* group | Forwarded |
| --- | --- | --- |
| Client IP | `X-Forwarded-For` | `for=...` |
| Scheme | `X-Forwarded-Proto` | `proto=...` |
| Hostname | `X-Forwarded-Host` | `host=...` |
| Public port | Usually `X-Forwarded-Port` | Can be represented in `host=...` when appropriate |
| Standardization level | Widely used conventions | Standard HTTP syntax |

**Nginx does not automatically generate RFC-standard `Forwarded` simply because you use `proxy_pass`.** If the backend trusts `Forwarded`, a trusted component must construct this field accurately and strip unverified client data. If the backend prioritizes `Forwarded` while Nginx only overwrites `X-Forwarded-Proto`, an unchecked client-sent `Forwarded` header passing through can cause conflicts. Earlier examples set **proxy_set_header Forwarded ""** to avoid forwarding `Forwarded` unintentionally.

No single header guarantees the application accurately recovers all details unless proxy layers agree on how to use them.

## 13. Lab: Observing Actual Headers at an Echo Nginx Backend

The following lab uses two Nginx server blocks on the same test machine:

- Proxy listens on **127.0.0.1:18080**.
- Mock backend listens on **127.0.0.1:18081**.
- The proxy **overwrites** forwarded headers received from the client.
- The backend returns the values it receives.

Run this lab only in a test environment; never expose a header-echo endpoint containing potentially sensitive information publicly. Place the following configuration in a file included **inside `http { ... }`**.

~~~nginx
server {
    listen 127.0.0.1:18081;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "host=$http_host\nforwarded_host=$http_x_forwarded_host\nforwarded_proto=$http_x_forwarded_proto\nforwarded_port=$http_x_forwarded_port\nreal_ip=$http_x_real_ip\nforwarded_for=$http_x_forwarded_for\npeer=$remote_addr\n";
    }
}

server {
    listen 127.0.0.1:18080;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:18081;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
~~~

Test the configuration and reload the right Nginx instance:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

On machines using systemd with reload support, you can use **sudo systemctl reload nginx** instead of sending the signal directly. There is no need to run both when they control the same master process.

### 13.1. Normal request

~~~bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:18080/demo
~~~

The mock backend will typically report:

~~~text
host=shop.example.test
forwarded_host=shop.example.test
forwarded_proto=http
forwarded_port=18080
real_ip=127.0.0.1
forwarded_for=127.0.0.1
peer=127.0.0.1
~~~

Here, **http**, **18080**, and **127.0.0.1** are the right values for a localhost lab, **not** the expected values if the real architecture terminates TLS externally on port 443.

### 13.2. Testing client spoofing of forwarded headers

~~~bash
curl -i \
  -H 'Host: shop.example.test' \
  -H 'X-Forwarded-For: 203.0.113.99' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Port: 443' \
  -H 'X-Real-IP: 203.0.113.99' \
  http://127.0.0.1:18080/demo
~~~

In this lab, the proxy overwrites those headers. The backend still receives values from the actual connection to Nginx (**127.0.0.1**, **http**, **18080**) rather than trusting client-claimed metadata. This is the difference between **proxy observation** and **trusting client HTTP claims**.

### 13.3. Comparing append vs. overwrite for XFF

On the lab machine, you can test **on a copy of the configuration** replacing:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

with:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

After `nginx -t` and reload, resend the forged XFF request. The backend may see:

~~~text
forwarded_for=203.0.113.99, 127.0.0.1
~~~

This proves that **appending does not authenticate older elements**. When finished practicing, restore the lab's overwrite configuration to maintain safer edge behavior. Do not turn spoofing tests into production configurations.

### 13.4. Testing a spoofed Host

~~~bash
curl -i -H 'Host: unexpected.example.test' \
  http://127.0.0.1:18080/demo
~~~

In a single-server-block lab, Nginx may still choose it as the default and send the unwanted Host to echo. This illustrates why **proxy_set_header Host $host** does not mean domain validation has been performed. Production environments require a default virtual host and an appropriate hostname policy.

## 14. Logging: Seeing Each Layer of Addresses and Headers

Access logs in Nginx help distinguish the network peer, post-realip IP, and forwarded headers Nginx received. You can declare this in the **http** context:

~~~nginx
log_format proxy_context
    'request_id="$request_id" '
    'remote="$remote_addr" original_peer="$realip_remote_addr" '
    'host="$host" raw_host="$http_host" '
    'scheme="$scheme" local_port="$server_port" '
    'received_xff="$http_x_forwarded_for" '
    'received_proto="$http_x_forwarded_proto" '
    'status=$status upstream="$upstream_addr" '
    'request="$request"';

access_log /var/log/nginx/proxy-context.log proxy_context;
~~~

These fields have distinct meanings:

- **remote:** IP used by Nginx after the realip step (if applicable).
- **original_peer:** original peer IP retained when realip performs address replacement.
- **received_xff/received_proto:** header data **Nginx received**, which may be untrusted; not necessarily the values Nginx sent to the backend.
- **host/raw_host:** the name Nginx resolved and the incoming Host header.
- **scheme/local_port:** info for **the hop Nginx received**, not necessarily the public protocol/port.
- **upstream:** where the request was forwarded; if Nginx responded directly, it may be empty.

No standard Nginx variable automatically provides the complete **final Host/Proto/Port/IP used by the backend** in every architecture. Link Nginx access logs with application logs via **X-Request-ID** or a trace ID, and inspect the actual format the backend receives and trusts.

When enabling logs, avoid recording cookies, Authorization, or bodies containing sensitive data. Client-sent headers should be treated as **untrusted** even in logs to prevent spoofing and tampering with investigations.

## 15. Common Errors and Diagnostics

| Symptom | Possible cause | Where to check first |
| --- | --- | --- |
| Backend generates `http://` redirects despite client using HTTPS | Nginx behind LB uses `X-Forwarded-Proto $scheme = http`; backend does not trust proxy or scheme was lost | TLS termination diagram, proto header at backend, trusted proxy settings |
| HTTP ↔ HTTPS redirect loop | LB and Nginx/backend disagree on public scheme | `Location` chain, LB policy, `X-Forwarded-Proto`, `$scheme` |
| Backend URLs contain `:8080` instead of `:443` | Using `$server_port` of an internal listener | `X-Forwarded-Port`, Host, and LB contract |
| Backend redirects to internal upstream name | Public Host not forwarded or app prioritizes wrong Host | Upstream Host, `$proxy_host`, `X-Forwarded-Host` |
| All request IPs in logs equal the load balancer IP | Missing realip, wrong trusted network, or logging peer IP only | `$remote_addr`, `$realip_remote_addr`, XFF from LB |
| Attacker can change IP in rate limits | Trusting client XFF or overly broad `set_real_ip_from` | Trusted proxy boundary, `real_ip_recursive`, rate policy |
| Password-reset URL points to unknown domain | Host/`X-Forwarded-Host` injection, missing allowlist | Default virtual host, backend allowed hosts, redirect generation |
| Backend receives forged IP at start of XFF list | Edge appends untrusted client header and backend picks first element | Raw XFF, overwrite/append config, backend algorithm |
| Secure cookie or OAuth callback fails | Backend misunderstands public scheme/host/port | `X-Forwarded-Proto`, Host, forwarded port, framework config |
| `Forwarded` reports `https` while `X-Forwarded-Proto` is `http` | Two conflicting header sets, backend prioritizes a different header than the one proxy modifies | Inspect both `Forwarded` and `X-Forwarded-*`, unify source |
| IP in backend does not match Nginx log | Backend picks a different address from XFF or uses socket peer | Logs before/after realip and backend's trusted proxies configuration |

**Investigation order should go from outside in:** which URL did the client use → does the CDN/LB terminate TLS → what peer and scheme does Nginx see → which headers does Nginx send → which headers does the backend trust → how does the application build URLs, logs, or access policies.

Do not blindly change `proxy_set_header` across multiple layers simultaneously without knowing **which layer owns the truth** for scheme, hostname, client IP, and port.

## 16. Implementation and Verification Workflow

1. **Draw the topology clearly:** identify every hop from client to backend, where TLS terminates, external ports, and internal ports.
2. **Define trusted sources:** which CDN/LB may set which headers, whether to overwrite or append, and whether Nginx can be called directly.
3. **Create a header contract:** define where Host, X-Forwarded-Host, X-Forwarded-Proto, X-Forwarded-Port, X-Real-IP, XFF, or Forwarded are generated.
4. **Secure the network:** the backend only accepts requests from Nginx; internal Nginx only accepts connections from the appropriate LB.
5. **Configure scoped realip:** `set_real_ip_from` with real CIDRs, `real_ip_header` from the right source, `real_ip_recursive` when needed.
6. **Configure the backend:** trusted proxies, allowed hosts, URL/cookie/redirect handling, and the real-IP resolution algorithm.
7. **Check configuration:** run `nginx -t` then reload the right instance.
8. **Test normal and spoofed requests:** compare HTTP/HTTPS, valid/invalid hostnames, forged XFF, forged X-Forwarded-Proto, and custom ports.
9. **Correlate Nginx/backend logs:** use request IDs; ensure auth, rate limits, and audits use trusted IPs.
10. **Verify on topology changes:** adding a CDN, changing LBs, or changing ports requires re-evaluating the contract rather than copying old configs.

Example verification commands:

~~~bash
sudo nginx -t
sudo nginx -s reload

# Test HTTP/HTTPS against the real system, replacing the illustrative domain.
curl -i https://shop.example.test/api/health

# Test spoofing in an authorized environment to prove client headers
# cannot override proxy-controlled metadata.
curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  -H 'X-Forwarded-Proto: http' \
  https://shop.example.test/api/health
~~~

On a real system, the `/api/health` endpoint must exist to test. Never use flags that skip TLS verification merely to mask certificate errors; to test an IP before DNS changes, use curl **--resolve** with a valid hostname and certificate.

## 17. Applied Exercises

### Scenario A — Nginx is the sole TLS edge

A client visits **https://shop.example.test:443** from **198.51.100.25**, and the backend runs at **http://10.0.1.11:8080**. Write the `location` `proxy_pass` and `proxy_set_header` directives so the backend receives accurate **Host, scheme, IP, and port**. Why in this case should you consider **overwriting XFF** instead of appending client-sent XFF from the Internet?

**Hint:** `Host $host`; `X-Forwarded-Proto $scheme`; `X-Forwarded-Port $server_port`; `X-Real-IP` and XFF taken from `$remote_addr`. The backend must still enforce allowed hosts and trust headers only from Nginx.

### Scenario B — Load balancer terminates TLS

Clients enter the LB via **HTTPS:443**; the LB calls Nginx via **HTTP:8080**; Nginx calls the API via **HTTP:9000**. The backend is generating a redirect to **http://shop.example.test:8080/login**.

**Requirement:** identify why **$scheme** and **$server_port** produce the wrong values, then propose how to pass `https`/`443` correctly based on the LB contract. Explain the role of firewalls and trusted proxies. Do not forward `X-Forwarded-Proto` verbatim as sent by Internet clients.

### Scenario C — XFF address spoofing

A real client with IP **198.51.100.25** sends **X-Forwarded-For: 203.0.113.99** to a public Nginx. The backend picks the first IP in XFF to rate-limit OTP requests.

**Requirement:** write the header the backend would receive if Nginx uses `$proxy_add_x_forwarded_for`, analyze the vulnerability, and write the Nginx config fix per edge policy. Also explain why OTP quotas should still be enforced by account/phone number at the backend rather than solely by IP.

### Scenario D — Custom Host and port

The public website uses **https://shop.example.test:8443** and Nginx listens directly on **8443 ssl**. The backend builds absolute URLs but drops **:8443**.

**Requirement:** distinguish **$host**, **$http_host**, and **X-Forwarded-Port**; choose how to pass the appropriate domain/port and verify whether the backend reads those headers. If Nginx sits behind an LB that translates ports, which value must come from the LB rather than the internal listener?

### Scenario E — Multiple proxy layers

The chain is Client → CDN → LB → Nginx → Backend. A client intentionally sends XFF containing two fake IPs.

**Requirement:** show how the first organization-controlled layer should process client headers; specify which proxies realip should trust; explain the differences among **remote_addr**, **realip_remote_addr**, and **proxy_add_x_forwarded_for**.

### Scenario F — Spoofing and logging lab

Using the lab in Section 13, test a normal request and a request injecting `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Port`. Predict the backend echo result in both **overwrite** and **append** modes. Explain why a localhost test cannot be used as proof that a multi-tier production proxy setup is secure.

### Self-check questions

1. Which IP does the backend see at the connection layer when requests pass through Nginx?
2. What is the difference among **Host**, **X-Forwarded-Host**, and **$proxy_host**?
3. Why is **$scheme** no longer the public scheme when TLS terminates at an LB?
4. When does **$server_port** accurately represent the public port, and when does it not?
5. How does **X-Real-IP** differ structurally from **X-Forwarded-For**?
6. Does **$proxy_add_x_forwarded_for** validate IPs already present in the incoming header?
7. Why should you not trust the first XFF element without a trust boundary?
8. What problem do **set_real_ip_from**, **real_ip_header**, and **real_ip_recursive on** solve?
9. After realip replaces `$remote_addr`, which variable reveals the initial peer IP?
10. Why can passing an un-allowlisted Host cause redirect or password-reset URL vulnerabilities?
11. If the backend prioritizes `Forwarded` while Nginx only controls `X-Forwarded-Proto`, what can happen?
12. Why must the backend still enforce business authorization checks even when Nginx provides a trusted IP?

**Concluding principle:** Nginx forwards **original Host, protocol, IP, and port** not by blindly copying client-sent headers, but by **determining what Nginx itself observes, what only an upstream trusted proxy knows, and which sources the backend is allowed to trust**. When Nginx receives HTTPS directly, **$host**, **$scheme**, **$server_port**, and **$remote_addr** are typically useful. When TLS or client IP is handled at a CDN/LB, you need a clear forwarded-header contract, tightly scoped realip, a backend trusted-proxy list, and verifiable logging across every hop.
