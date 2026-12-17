# Chaining Addresses with $proxy_add_x_forwarded_for and Defining Trust Boundaries

## 1. Problem: Which IP Does Nginx See When Sitting Behind a Proxy?

In the **NETWORK_PROXY_NGINX** module, Nginx is configured as a web server and reverse proxy, handling virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends. In a multi-proxy architecture, **identifying the client's original IP** is an important problem because applications and operational systems may use it for logging, rate limiting, incident analysis, or security decisions.

Consider the connection chain:

~~~text
Client 198.51.100.24
   |
   | HTTP/HTTPS
   v
Edge proxy 10.20.0.10
   |
   | HTTP
   v
Internal proxy 10.20.0.11
   |
   | HTTP
   v
Application backend 10.20.0.30
~~~

To the **internal proxy**, the direct TCP connection comes from **10.20.0.10**, not from **198.51.100.24**. To the backend, the direct TCP peer may be **10.20.0.11**. To pass context about preceding hops, reverse proxies typically use the **X-Forwarded-For** (XFF) header.

For example, the backend receives:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
X-Forwarded-For: 198.51.100.24, 10.20.0.10
X-Forwarded-Proto: https
~~~

This header represents a **reported address chain**. It does not prove the addresses are accurate on its own. Clients can send an `X-Forwarded-For` header themselves; only proxies with proper trust policies and data-source controls can safely use hops in the chain.

**Core message:** **$proxy_add_x_forwarded_for** performs **chain concatenation**; **determining a trusted IP** is a separate step based on the connection source, trusted proxies, and RealIP configuration.

### Learning objectives

After this lesson, you will be able to:

- Explain the meaning of **$remote_addr**, **$http_x_forwarded_for**, **$proxy_add_x_forwarded_for**, and **$realip_remote_addr**.
- Predict the XFF chain after one or more Nginx hops.
- Define trust boundaries across the client, edge proxy, internal proxy, and backend.
- Know when to **overwrite** XFF and when to **append** using **$proxy_add_x_forwarded_for**.
- Use **set_real_ip_from**, **real_ip_header**, and **real_ip_recursive** for their intended purposes.
- Understand the impact of spoofed XFF on access logs, ACLs, rate limits, and backend authentication systems.
- Practice testing with Nginx configs and curl, including requests intentionally sending forged XFF headers.

## 2. Distinguishing Connection IP from HTTP Header Information

Every TCP connection has a direct peer address. When Nginx accepts a connection, it learns this peer IP from the network layer. By contrast, HTTP headers are data inside the request, which may be provided by the client or an upstream proxy.

| Concept | Example at internal proxy | Meaning |
| --- | --- | --- |
| TCP peer IP | **10.20.0.10** | Address of the edge proxy connecting to the internal proxy. |
| **$remote_addr** | **10.20.0.10** before RealIP | Client address Nginx is currently using; can be adjusted by the RealIP module per configuration. |
| **$http_x_forwarded_for** | **198.51.100.24** | Value of the X-Forwarded-For header received by the internal proxy. |
| **$proxy_add_x_forwarded_for** | **198.51.100.24, 10.20.0.10** | Received XFF chain with the current **$remote_addr** appended. |
| Real IP per trust policy | Can be **198.51.100.24** | Result derived from topology and verified trusted proxies, not just from the header string. |

The table assumes the edge proxy wrote XFF properly and the internal proxy **has not enabled RealIP to modify `$remote_addr`**.

**X-Forwarded-For is not the TCP peer address.** A client can send:

~~~http
GET / HTTP/1.1
Host: shop.example.test
X-Forwarded-For: 1.2.3.4
~~~

Even though the client's actual connection IP is **198.51.100.24**, the string **1.2.3.4** still appears in the header unless the edge proxy strips or replaces it. Therefore, never take the first XFF address as the original IP unconditionally.

## 3. What Does $proxy_add_x_forwarded_for Actually Append?

Nginx provides the following relevant variables:

| Nginx variable | Meaning | Notes |
| --- | --- | --- |
| **$remote_addr** | Client address from Nginx's current perspective | Initially the connection peer; may be modified by the RealIP module if the source is trusted. |
| **$http_x_forwarded_for** | Value of the XFF header received by Nginx | This is HTTP input, **not trusted by default**. |
| **$proxy_add_x_forwarded_for** | Incoming XFF plus **$remote_addr** | Convenient for layered proxy chaining; **does not filter** spoofed addresses. |
| **$realip_remote_addr** | Original peer address before RealIP altered the client address | Useful when the RealIP module has replaced **$remote_addr**. |
| **$http_x_real_ip** | Value of the received X-Real-IP header, if any | Also header data; untrusted if the connection source is not trusted. |
| **$proxy_protocol_addr** | Address declared in the PROXY protocol, if used | Not XFF; trust only if the endpoint supplying PROXY protocol is trusted. |

The value of **$proxy_add_x_forwarded_for** can be visualized as:

~~~text
If no incoming X-Forwarded-For header is present:
    $proxy_add_x_forwarded_for = $remote_addr

If an incoming X-Forwarded-For header is present:
    $proxy_add_x_forwarded_for = $http_x_forwarded_for + ", " + $remote_addr
~~~

Example when **$remote_addr = 10.20.0.10**:

| Received XFF header | `$proxy_add_x_forwarded_for` |
| --- | --- |
| None | **10.20.0.10** |
| **198.51.100.24** | **198.51.100.24, 10.20.0.10** |
| **198.51.100.24, 10.20.0.9** | **198.51.100.24, 10.20.0.9, 10.20.0.10** |
| **1.2.3.4** spoofed by client | **1.2.3.4, 10.20.0.10** |

The last row is a warning: Nginx still appends the new address after **1.2.3.4**. Appending does not authenticate the address at the start of the list.

Common usage in a reverse proxy:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_pass http://127.0.0.1:3000;
}
~~~

**proxy_set_header** is the action of writing a header into the request sent to the backend. **$proxy_add_x_forwarded_for** merely computes **the value** of that header.

## 4. Flow Across Multiple Proxies: Read Left-to-Right, Evaluate Trust Right-to-Left

~~~mermaid
sequenceDiagram
    participant C as Client 198.51.100.24
    participant E as Edge 10.20.0.10
    participant I as Internal 10.20.0.11
    participant B as Backend 10.20.0.30
    C->>E: GET /api/ (no XFF)
    Note over E: Overwrite XFF = peer IP 198.51.100.24
    E->>I: XFF: 198.51.100.24
    Note over I: Append $remote_addr = 10.20.0.10
    I->>B: XFF: 198.51.100.24, 10.20.0.10
    B-->>I: HTTP response
    I-->>E: HTTP response
    E-->>C: HTTP response
~~~

In a normal chain, trusted proxies **append the peer address they actually observe** to the end of the header. Thus, the order in XFF typically runs from the original client address on the left toward hops closer to the backend on the right.

However, that ordering **is only a presentation convention**. When determining a trusted client address, we need to know:

1. Is the **direct peer** a proxy permitted to send forwarded info?
2. Does that proxy follow a policy of **stripping, overwriting, or appending** XFF?
3. Do the hops on the right side of XFF belong to the trusted proxy list?
4. Which address is the **first untrusted address when walking right-to-left**, after verifying the chain of trusted proxies?

**A trust boundary** is the point where data controlled by clients or external networks becomes input to organization-managed components. Any XFF value crossing this boundary without verification/normalization must be treated as **untrusted**.

## 5. At the Edge Proxy: Overwrite Client-Sent XFF When the Source Is Untrusted

An edge proxy receiving direct connections from the Internet is normally the right place to **strip arbitrary client-claimed XFF**. Illustrative configuration:

~~~nginx
http {
    upstream internal_gateway {
        server 10.20.0.11:8080;
    }

    server {
        listen 443 ssl;
        server_name shop.example.test;

        ssl_certificate     /etc/nginx/tls/shop.crt;
        ssl_certificate_key /etc/nginx/tls/shop.key;

        location /api/ {
            proxy_set_header Host $host;

            # Edge actively OVERWRITES untrusted headers from the client.
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Real-IP       $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://internal_gateway;
        }
    }
}
~~~

Assume this is **the first point controlled by the organization** along the request path and **$remote_addr** has not been altered by a RealIP configuration mistakenly trusting external data.

If a client at IP **198.51.100.24** sends:

~~~http
X-Forwarded-For: 1.2.3.4
~~~

the edge still sends to the internal gateway:

~~~http
X-Forwarded-For: 198.51.100.24
~~~

Because at the edge, the config uses **$remote_addr** rather than **$proxy_add_x_forwarded_for**. This eliminates **1.2.3.4** from XFF before moving to the next hop.

**This does not mean** one config line makes every system safe. If a trusted CDN or load balancer sits in front of the edge Nginx, **$remote_addr** may be the CDN/LB IP. In that case, define the boundary at the outermost layer, verify the CDN/LB source IP, and configure RealIP or a supported mechanism before generating normalized headers.

### 5.1. Why shouldn't the edge append blindly?

If the edge uses:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

and a client spoofs:

~~~http
X-Forwarded-For: 1.2.3.4
~~~

the edge can forward downstream:

~~~http
X-Forwarded-For: 1.2.3.4, 198.51.100.24
~~~

Any backend application that **takes the first element as the client IP** will mistake **1.2.3.4** for the real address. This can corrupt rate limits, logs, geo-analytics, or anti-abuse policies.

Therefore:

- **Edge receiving untrusted traffic:** usually should **overwrite** with the verified peer IP, or normalize based on a trust contract with an upstream CDN/LB.
- **Internal proxy receiving from a trusted edge:** can **append** to preserve the path across controlled hops.
- **Backend:** must have hop-validation and IP-extraction rules, not just splitting the string and taking the leftmost element.

## 6. At the Internal Proxy: Chaining in the Right Context

An internal proxy receiving requests strictly from a **trusted edge proxy** can append the peer it observes:

~~~nginx
http {
    upstream orders_backend {
        server 10.20.0.30:3000;
    }

    server {
        listen 10.20.0.11:8080;
        server_name internal-gateway;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;

            proxy_pass http://orders_backend;
        }
    }
}
~~~

Suppose the internal proxy receives:

~~~text
TCP peer:              10.20.0.10
Incoming XFF header:   198.51.100.24
$remote_addr:          10.20.0.10
~~~

The backend will receive:

~~~http
X-Forwarded-For: 198.51.100.24, 10.20.0.10
~~~

This example is safe only when **requests to the internal proxy are restricted to the trusted edge proxy**. If external Internet clients can reach port **8080** directly, they can send a forged XFF and the internal proxy will append to it, forming a seemingly legitimate chain.

Alongside Nginx configuration, secure the path with security groups, firewalls, private networks, service-to-service identity, or appropriate ACLs. **Setting `server_name` alone is not a peer authentication mechanism.**

### 6.1. X-Forwarded-Proto also has a trust boundary

In the example, **$http_x_forwarded_proto** is the header value received by the internal proxy. If a client can reach the internal proxy directly, that header can also be spoofed. The same holds for **X-Forwarded-Host**, **X-Real-IP**, or custom identity headers.

If the application uses **X-Forwarded-Proto** to mark Secure cookies or issue HTTPS redirects, ensure it comes strictly from trusted proxies and is normalized at the appropriate boundary. **$scheme** at the internal proxy may be **http** even when the client used HTTPS to the edge; replacing it mechanically can lose the original context.

## 7. With RealIP Enabled: $remote_addr Is Not Necessarily the TCP Peer IP

Nginx provides the **ngx_http_realip_module** to alter the client address using info provided by sources **configured as trusted**. Three core directives:

- **set_real_ip_from**: list of IPs, CIDRs, or sources accepted as proxies supplying the original address.
- **real_ip_header**: specifies the data source, usually **X-Forwarded-For** or **X-Real-IP**.
- **real_ip_recursive**: controls how the right address is found when multiple trusted hops exist.

Example of an internal Nginx receiving connections from two managed proxies:

~~~nginx
http {
    # Trust only two specific proxy addresses; these are example IPs.
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;

        location = /whoami {
            default_type text/plain;
            return 200 "effective=$remote_addr; peer_before_realip=$realip_remote_addr; incoming_xff=$http_x_forwarded_for\n";
        }
    }
}
~~~

Here, **10.20.0.10** and **10.20.0.11** should only be in the trust list if they are actually proxies you control. In real deployments, declare only the exact IPs/CIDRs of proxies that need to be trusted; do not broaden it by default to all private networks.

### 7.1. How do real_ip_recursive on and off differ?

Suppose Nginx receives:

~~~text
Incoming TCP connection from: 10.20.0.11
XFF header:                   198.51.100.24, 10.20.0.10

Trusted proxy list:
  10.20.0.10
  10.20.0.11
~~~

Given that direct source **10.20.0.11** is trusted:

| Configuration | Replacement address used for **$remote_addr** | Interpretation |
| --- | --- | --- |
| **real_ip_recursive off** | Typically **10.20.0.10** | Uses the last address in the accepted XFF header. |
| **real_ip_recursive on** | **198.51.100.24** | Walks the chain to pick the **last address not belonging to trusted proxies**. |

With **on**, **$realip_remote_addr** still reports the initial connecting peer as **10.20.0.11**, while **$remote_addr** is the replaced address.

Understand “original IP” through **trust models and controlled paths**, not as an absolute conclusion from a header. An outer proxy that fails to overwrite XFF can pass forged addresses on the left; proper traversal stops at the nearest untrusted address rather than trusting everything remaining.

### 7.2. Warning: enabling RealIP can change $proxy_add_x_forwarded_for output

This is a subtle yet very important point.

The **$proxy_add_x_forwarded_for** variable appends the **current `$remote_addr`** to the incoming header. If RealIP already changed **$remote_addr** from the TCP peer to the original client address, appending can add the **restored client IP**, not the IP of the immediately preceding TCP hop.

With the example above:

~~~text
Initial TCP peer:         10.20.0.11
Incoming XFF:             198.51.100.24, 10.20.0.10
$remote_addr after RealIP: 198.51.100.24
~~~

Then **$proxy_add_x_forwarded_for** can produce:

~~~text
198.51.100.24, 10.20.0.10, 198.51.100.24
~~~

The final line contains **a repeated client IP**. That does not necessarily mean the request looped back through the client; it is a consequence of using a variable already replaced by RealIP for concatenation.

**Do not assume that using `$proxy_add_x_forwarded_for` guarantees each new element maps to an actual TCP hop.** Design explicitly for your goal:

- Want the backend to know **the trusted client IP**: pass a normalized header at the trust boundary and verify the receiving peer.
- Want to track **every network hop**: enforce explicit append/overwrite rules at each layer, plus per-proxy logs.
- Want to use **$remote_addr** for rate limits/ACLs: know whether RealIP modifies it and whether the replacement source is trustworthy.

## 8. Misconfigured Trust and IP Spoofing Attacks

### 8.1. Trusting all source addresses

Example **never to use on an edge receiving direct Internet requests**:

~~~nginx
# DANGEROUS if external clients can connect directly.
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
~~~

Any client can then send a fake XFF, and Nginx will treat that value as the real client IP. This corrupts **$remote_addr**, affecting everything that uses this variable.

Even trusting an entire large private network range—such as a broad container zone or VPC—can be wrong if untrusted workloads reside there. **Trust only proxy peers genuinely authorized to assert addresses.**

### 8.2. Taking only the first XFF address

Suppose the real client is **198.51.100.24** but sends forged header **1.2.3.4**, and the edge appends the client IP without overwriting:

~~~text
X-Forwarded-For: 1.2.3.4, 198.51.100.24
~~~

An application reading the first element selects **1.2.3.4** and may wrongly grant access or allow rate-limit bypass. When parsing XFF, the application must configure a trusted-proxy list and a peer-aware client-resolution algorithm, not a fixed string position.

If the backend application parses XFF itself, configure its trust settings to align with Nginx. A correct RealIP setup at Nginx **does not guarantee** the downstream framework stopped trusting arbitrary XFF.

### 8.3. Allowing edge bypass

Even when the edge overwrites XFF properly, an attacker can bypass the edge if an internal proxy or backend address/port remains publicly reachable. The attacker can send forged XFF directly to a layer that assumes all requests arrive from the edge.

**Path protection** is required—such as ingress ACLs, firewalls, private networks, network policies, service authentication, or mTLS depending on architecture. HTTP headers **are not cryptographic proof** of peer identity.

### 8.4. XFF values are not always valid IP lists

XFF can contain:

- Whitespace or malformed formatting.
- Both IPv4 and IPv6 addresses.
- Non-IP strings or client-controlled payloads.
- Multiple values joined differently by intermediate systems.

Therefore, do not write a naive parser like “split by comma and take index 0” for security decisions. When using a framework's forwarded-header middleware, verify trusted-proxy settings, source IP/port handling, IPv6 normalization, and behavior on invalid input.

## 9. XFF, X-Real-IP, Forwarded, and PROXY Protocol

| Mechanism | Data carried | Points to note |
| --- | --- | --- |
| **X-Forwarded-For** | List of addresses reported by proxies | Widespread, yet **not self-authenticating** and may contain client-injected entries. |
| **X-Real-IP** | Usually a single client address reported to the backend by a proxy | Does not standardize multi-hop chains; still requires trusting the sending peer. |
| **Forwarded** | RFC 7239 standard header with parameters like **for**, **by**, **proto**, **host** | Different syntax from XFF; Nginx does not natively use it to replace **$remote_addr** via the RealIP module. |
| **PROXY protocol** | Source/destination address metadata at connection start between supporting proxies | Not an HTTP header. Must be configured on both sender and receiver; accept only from trusted peers. |

Example `Forwarded` header:

~~~http
Forwarded: for=198.51.100.24;proto=https;host=shop.example.test
~~~

This serves a similar purpose, **which does not mean it can drop-in replace XFF syntax** in **real_ip_header X-Forwarded-For**.

If a load balancer uses the **PROXY protocol**, Nginx must configure an appropriate listening socket, for example:

~~~nginx
server {
    listen 8443 ssl proxy_protocol;

    # Trust PROXY protocol metadata only from controlled peers.
    set_real_ip_from 10.20.0.10;
    real_ip_header proxy_protocol;

    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location = /health {
        return 200 "ok";
    }
}
~~~

This example assumes the PROXY sender is at **10.20.0.10** with valid TLS certificate/key. **Standard HTTP/TLS clients cannot connect cleanly** to this listener without an upstream component sending the PROXY protocol header. Do not enable **proxy_protocol** just trying to fix an XFF bug.

Accepting PROXY protocol from untrusted sources can also lead to IP spoofing. Protect connections to the listener with appropriate network controls and trust configuration.

## 10. Impact on Rate Limiting, Access Control, and Logging

### 10.1. Rate limiting by $binary_remote_addr

Nginx often uses **$binary_remote_addr** as the rate-limit key:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

**$binary_remote_addr** is the binary representation of the client address Nginx currently uses. Without RealIP when Nginx sits behind a load balancer, all clients share the LB's address, causing **rate limits to lump multiple users together**. If RealIP mistakenly trusts forged XFF, an attacker can change the key value to **bypass rate limits**.

Hence, the design sequence should be:

1. Identify the topology and which peers are permitted to send client IP info.
2. Configure RealIP or normalized headers at the trust boundary.
3. Test **$remote_addr** with both real requests and forged-XFF requests.
4. Only then rely on the verified address for **limit_req_zone**, **allow/deny**, security analytics, and related policies.

### 10.2. ACLs and application authentication

~~~nginx
location /admin/ {
    allow 10.20.0.0/24;
    deny all;
    proxy_pass http://127.0.0.1:3000;
}
~~~

This example illustrates ACL mechanics based on the client address Nginx uses. **If RealIP modifies `$remote_addr`**, ACL decisions are also affected. Determine whether the intended “client” address is the proxy peer or the end user, and ensure the IP source is controlled.

Never use an unverified XFF header as the sole basis for granting administrative access. User authentication and application-level authorization must still be enforced independently of IP identification.

### 10.3. Logging for investigation

A useful log format in test environments:

~~~nginx
http {
    log_format forwarded_debug
        'peer_or_effective=$remote_addr '
        'peer_before_realip=$realip_remote_addr '
        'incoming_xff="$http_x_forwarded_for" '
        'request="$request" status=$status '
        'upstream=$upstream_addr upstream_status=$upstream_status';

    access_log /var/log/nginx/forwarded-debug.log forwarded_debug;
}
~~~

When RealIP is not enabled, **$realip_remote_addr** may have no value. When RealIP is active, logging both pre- and post-replacement addresses helps explain the origin of decisions.

**Data notice:** IPs and XFF may be classified as personal data under many policies. Log only necessary fields, apply appropriate retention and access controls, and avoid logging tokens/cookies/Authorization alongside diagnostic logs unless legitimately required.

## 11. Lab: Simulating Three Hops and Testing Spoofed XFF

The following lab simulates **edge Nginx → internal Nginx → echo backend** using three HTTP listeners on **one Nginx instance**. It targets observing chain concatenation and does not fully simulate network boundaries or cross-host proxy authentication.

Assume Nginx can listen on ports **8080**, **9080**, and **9180** on the lab machine with no other processes occupying those ports.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format chain_debug
        'listen=$server_port peer=$remote_addr '
        'xff="$http_x_forwarded_for" '
        'request="$request" status=$status';

    # Hop 1: edge. In the lab, the client uses 127.0.0.1 to connect.
    server {
        listen 127.0.0.1:8080;
        server_name edge.lab;
        access_log /var/log/nginx/edge-chain.log chain_debug;

        location = /whoami {
            proxy_set_header Host $host;

            # Strip client-sent XFF.
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_pass http://127.0.0.1:9080;
        }
    }

    # Hop 2: internal proxy. RealIP is not enabled in this lab.
    server {
        listen 127.0.0.1:9080;
        server_name internal.lab;
        access_log /var/log/nginx/internal-chain.log chain_debug;

        location = /whoami {
            proxy_set_header Host $host;

            # Append current peer after the chain from the edge.
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://127.0.0.1:9180;
        }
    }

    # Hop 3: echo backend simulated with Nginx.
    server {
        listen 127.0.0.1:9180;
        server_name echo.lab;
        access_log /var/log/nginx/echo-chain.log chain_debug;

        location = /whoami {
            default_type text/plain;
            return 200 "received_xff=$http_x_forwarded_for; peer=$remote_addr\n";
        }
    }
}
~~~

When curl connects to **127.0.0.1:8080**, the edge sees **$remote_addr = 127.0.0.1**. Edge, internal, and backend all run over loopback, so the XFF chain at the backend typically lists **127.0.0.1** twice. **This is not a bug:** the two addresses reflect concatenation across hops in a lab sharing the same source IP.

### 11.1. Running the tests

~~~bash
# Check configuration before reloading.
sudo nginx -t

# Reload only in an authorized lab environment when validation passes.
sudo nginx -s reload

# Normal request without self-declared XFF.
curl -i -H 'Host: edge.lab' \
  http://127.0.0.1:8080/whoami

# Request sending forged XFF to verify whether the edge strips it.
curl -i -H 'Host: edge.lab' \
  -H 'X-Forwarded-For: 1.2.3.4' \
  http://127.0.0.1:8080/whoami
~~~

Expected response body for both requests under these lab conditions:

~~~text
received_xff=127.0.0.1, 127.0.0.1; peer=127.0.0.1
~~~

The forged value **1.2.3.4** does not reach the backend because the edge **overwrote** the incoming header. Even though the client sent a single request, Nginx processed it through two proxy hops before the echo backend replied.

### 11.2. Reading per-hop logs

~~~bash
sudo tail -f /var/log/nginx/edge-chain.log
sudo tail -f /var/log/nginx/internal-chain.log
sudo tail -f /var/log/nginx/echo-chain.log
~~~

If logs or requests differ from expected, confirm via **nginx -T** that listeners and locations loaded properly. **nginx -T** can expose sensitive config data; review before sharing output.

To contrast the **insecure** scenario in an isolated lab, you can switch the edge from **$remote_addr** to **$proxy_add_x_forwarded_for**, then resend the forged-XFF request. The backend may receive:

~~~text
1.2.3.4, 127.0.0.1, 127.0.0.1
~~~

This illustrates why **appending does not authenticate data provenance**. Test only on controlled systems; never deploy blind edge appending on a public service.

### 11.3. Why doesn't the lab enable RealIP on internal?

If internal enabled RealIP and replaced **$remote_addr** with an address from XFF before evaluating **$proxy_add_x_forwarded_for**, appending could produce duplicate addresses as analyzed in Section 7.2. The lab deliberately separates **chaining across hops** from **resolving client IP against a trusted list** so each step is clear.

## 12. Symptom-Based Troubleshooting

| Symptom | Possible cause | Verification method |
| --- | --- | --- |
| Backend always sees the load balancer IP | RealIP not enabled/misconfigured, or backend reads TCP peer only | Check chain and trusted peers; compare **$remote_addr** against XFF. |
| Client can change its displayed IP in logs | Edge trusts client-sent XFF or **set_real_ip_from** is too broad | Send a forged-XFF test at public ingress; review trusted proxy list. |
| XFF contains repeated client IP | RealIP replaced **$remote_addr** before **$proxy_add_x_forwarded_for** appended | Log **$remote_addr**, **$realip_remote_addr**, **$http_x_forwarded_for** to compare. |
| Rate limit groups all users together | Rate-limit key uses intermediate proxy IP | Verify effective client address before applying limits. |
| Rate limit easily bypassed with forged XFF | RealIP or backend trusts unverified values | Narrow trusted proxies; overwrite at edge and protect internal hops. |
| App treats spoofed IP as real IP | Framework takes the first XFF element | Configure trust proxy properly and block direct backend access. |
| XFF has unexpected extra hops | Another proxy is in the path or incoming headers are unsanitized | Redraw topology, log each hop, confirm connection source. |
| **X-Forwarded-Proto** reports `http` despite client HTTPS | TLS terminates at edge, internal uses HTTP hop's **$scheme** | Normalize proto at edge and trust forwarded proto only from controlled proxies. |
| No address shown in **$realip_remote_addr** | No RealIP rewrite occurred or module/config did not match | Check RealIP module, trusted proxy config, and actual peer. |
| Nginx fails to start with RealIP directive | Module not compiled/loaded or directive in wrong context | Check Nginx modules and specific error from **nginx -t**. |
| XFF overly long or malformed | Many hops, unsanitized headers, or abnormal client input | Check header limits, selective logs, and input normalization policy. |

Do not assume **X-Forwarded-For is the cause of every HTTP 502/504**. Those are usually connection/timeout or upstream errors. Nonetheless, misconfigured forwarded headers can cause the backend to reject requests, issue bad redirects, enforce wrong ACLs, or throw application-tier errors.

## 13. Secure Design Process for Multi-Proxy Systems

For systems where Nginx serves as a shared gateway for HTTP, HTTPS, WebSocket, or gRPC backends, apply this workflow:

1. **Draw the real topology**: client, CDN, load balancer, edge Nginx, internal Nginx, backend. Document IP/CIDR of managed peers.
2. **Identify the first trusted boundary**: where you begin controlling data that clients can supply.
3. **Normalize XFF at the right edge**: overwrite untrusted headers or verify them from an identified CDN/LB.
4. **Protect downstream hops**: firewalls, ACLs, network policies, mTLS, or appropriate source authentication.
5. **Scope RealIP narrowly** when effective client addresses are needed for logs, rate limits, ACLs, or backends. Never grant trust to a broad CIDR containing unmanaged workloads.
6. **Define the header contract**: does each hop overwrite or append? Which header carries the trusted client address? Where may the backend accept direct requests from?
7. **Test spoofed requests**: send arbitrary XFF at public ingress and confirm it does not alter the IP used for access control or rate limits.
8. **Log selectively**: separate real peer, effective client address, and XFF chain during troubleshooting; protect IP data per policy.
9. **Re-test topology changes**: adding a CDN, swapping load balancers, adding upstreams, or moving containers can change the actual peer Nginx observes.

A sound forwarded-headers policy must be consistent across **the entire path**. Fixing a single `proxy_set_header` line on one server may be insufficient if other layers still trust arbitrary input.

## 14. Practice Exercises and Reasoning Questions

### Exercise 1. Predicting the chain

Given a request entering an Nginx without RealIP enabled:

~~~text
TCP peer:                 10.1.0.5
Incoming X-Forwarded-For: 198.51.100.24, 10.1.0.3
~~~

Compute **$http_x_forwarded_for**, **$remote_addr**, and **$proxy_add_x_forwarded_for**. If you change **proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;** to **proxy_set_header X-Forwarded-For $remote_addr;**, what header does the backend receive and what information is lost?

### Exercise 2. Forged XFF at the edge

A real client at **203.0.113.77** sends **X-Forwarded-For: 8.8.8.8**. The edge has no trusted proxies in front.

1. If the edge appends with **$proxy_add_x_forwarded_for**, what string does the backend receive?
2. If the edge overwrites with **$remote_addr**, what string does the backend receive?
3. Why should the backend not take the leftmost element without verifying who sent it?

### Exercise 3. RealIP across two hops

Nginx receives:

~~~text
TCP peer: 10.20.0.11
XFF: 198.51.100.24, 10.20.0.10
Trusted: 10.20.0.10 and 10.20.0.11
~~~

Determine **$remote_addr** with **real_ip_recursive off** and **on**. Then predict **$proxy_add_x_forwarded_for** if recursive is on. Why might the output contain a repeated client IP?

### Exercise 4. Boundary with a CDN

An external CDN is added in front of the edge Nginx. The edge sees the TCP peer as the CDN's IP rather than the client.

Explain why **proxy_set_header X-Forwarded-For $remote_addr;** now forwards only the CDN IP, what conditions must hold before trusting headers sent by the CDN, and why **set_real_ip_from 0.0.0.0/0;** must **not** be used as a “quick fix”.

### Exercise 5. Rate limits and ACLs

An API needs to limit **10 requests/second per client** and protect **/admin/** by IP address. Describe the topology-validation steps required **before** using **$binary_remote_addr** as the key and applying ACLs. State the risks when all users pass through the same LB and when a client can spoof XFF.

### Knowledge check questions

1. Does **$proxy_add_x_forwarded_for** validate addresses already inside XFF?
2. When no incoming XFF header is present, what does this variable typically equal?
3. Why can **$remote_addr** differ from the TCP peer IP after enabling RealIP?
4. What does **$realip_remote_addr** clarify?
5. How does **real_ip_recursive on** differ from **off** across multiple trusted proxies?
6. Why must an internal proxy block direct requests from untrusted sources?
7. When should you overwrite XFF, when should you append, and what factors guide the choice?
8. Do X-Real-IP, X-Forwarded-For, and PROXY protocol use the same transport mechanism?
9. Why should you not use raw Internet XFF to grant administrative permissions?
10. If a log shows **198.51.100.24, 10.20.0.10, 198.51.100.24**, which configurations should you inspect before concluding there is a request loop?

## 15. Key Points to Remember

- **$proxy_add_x_forwarded_for** produces **incoming XFF + $remote_addr**; if no incoming XFF exists, the result is typically **$remote_addr**.
- **Concatenation does not authenticate addresses**. Client-sent headers can be forged, so never automatically trust the first element or the entire list.
- **Edges at untrusted boundaries** generally need to **overwrite** XFF or normalize based on a verified CDN/LB; **trusted internal proxies** can append per an agreed contract.
- **RealIP** determines the effective client address using **set_real_ip_from**, **real_ip_header**, and **real_ip_recursive**, but is safe only when limited strictly to peers authorized to supply the header.
- Once RealIP updates **$remote_addr**, **$proxy_add_x_forwarded_for** can append the restored client address instead of the TCP peer, resulting in duplicate IPs in the chain.
- Decisions involving **rate limits, ACLs, logging, and backend security** must rest on trust boundaries and actual connection paths, not merely the name of an HTTP header.
- When troubleshooting, trace **topology → peer IP → received XFF → RealIP → forwarded XFF → IP used by backend** before altering configs.
