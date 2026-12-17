# How Client IP Restoration Affects Access Decisions

## 1. Why Must the Client IP Be Restored Accurately?

In a reverse proxy architecture, Nginx often does not connect directly to the originating browser or device. Requests may traverse a CDN, load balancer, ingress controller, or edge proxy before reaching Nginx:

~~~text
Client 203.0.113.25
      |
      v
CDN / Load balancer 198.51.100.10
      |
      v
Nginx reverse proxy 10.0.0.10
      |
      v
Application backend 10.0.1.20
~~~

At the TCP layer, the peer connecting directly to Nginx is the load balancer `198.51.100.10`. If Nginx is not configured to restore the client address, the `$remote_addr` variable will hold the load balancer's address.

This directly impacts access decisions:

- `allow`/`deny` ACLs may permit all requests from the load balancer or reject all real clients.
- GeoIP or `geo` may classify every request using the proxy's address.
- `limit_req` and `limit_conn` may lump all users into a single bucket under the proxy's IP.
- Access logs record only the proxy address, losing visibility into source clients.
- Backends receive incorrect `X-Real-IP` or `X-Forwarded-For` headers if Nginx forwards unverified addresses.

Client IP restoration is therefore part of the trust boundary. When done correctly, Nginx makes decisions based on the client address verified by a trusted proxy. When done incorrectly, senders can spoof IPs, bypass ACLs, evade rate limits, or corrupt logs.

This lesson focuses on the relationship between **real client IP**, **trusted proxy**, **access control**, and Nginx modules that consume source addresses.

**Learning objectives:**

- Distinguish the TCP peer address from the original client address.
- Understand the role of `ngx_http_realip_module` and `ngx_stream_realip_module`.
- Configure `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive`.
- Correctly read `$remote_addr`, `$realip_remote_addr`, and forwarded headers.
- Use the restored IP for `allow`/`deny`, `geo`, `map`, `limit_req`, and `limit_conn`.
- Recognize the risks of trusting headers from untrusted sources.
- Verify configuration using logs and controlled spoofing scenarios.

## 2. Peer Address and Client Address Are Two Different Concepts

### 2.1. Peer Address at the Connection Layer

When a client opens a TCP connection directly to Nginx, the peer address usually matches the client address observed by Nginx.

When an intermediate proxy is present, the TCP connection is established from the proxy to Nginx. Consequently:

- `$remote_addr` is initially the source address of the connection Nginx receives.
- `$remote_port` is initially that peer's source port.
- Nginx cannot automatically deduce the upstream user's address from the TCP packets of the proxy connection.

For example, 5,000 users passing through one load balancer can cause Nginx to see the same peer IP. If that address is treated as user identity, every IP-based decision applies to the load balancer instead of the 5,000 individual clients.

### 2.2. Client Address Forwarded by a Proxy

An intermediate proxy can pass source information via one of these mechanisms:

- HTTP header `X-Forwarded-For`.
- HTTP header `X-Real-IP`.
- `Forwarded` header per RFC 7239.
- PROXY protocol at the TCP/UDP layer.
- Platform-specific CDN/load balancer metadata mechanisms.

These mechanisms are not inherently trustworthy. Headers are request data and can be sent by clients. Nginx should use that information to replace the client address only when the current connection comes from a proxy declared as trusted.

### 2.3. Trust Boundary

A sound design must answer:

1. Which addresses or subnets truly belong to managed proxies?
2. Does the proxy strip client-supplied headers and rewrite them with the address it observed?
3. If there are multiple proxies in sequence, which proxies append addresses to the chain and in what order?
4. Does Nginx accept requests directly from the Internet or only from the load balancer?
5. Are there any network paths allowing clients to bypass the proxy and connect straight to the listener?
6. Does the backend trust IP headers forwarded by Nginx or also accept requests from other sources?

Do not declare a broad subnet merely because it contains the current load balancer address. Trust only proxy addresses authorized to write client metadata and under operational control.

## 3. Address Variables in Nginx

### 3.1. `$remote_addr`

`$remote_addr` is the client address Nginx uses after Real IP module processing. Before IP restoration, it is the directly connected peer address. After the Real IP module replaces the address, it represents the client address extracted from headers or PROXY protocol.

Modules such as access, geo, rate limit, and connection limit typically use `$remote_addr` or variables built from it. Hence, processing order and trust configuration directly affect policy enforcement.

### 3.2. `$realip_remote_addr`

`$realip_remote_addr` preserves the original peer address before the Real IP module alters `$remote_addr`. This is an important value for auditing the request path:

- `$remote_addr`: effective client address after restoration.
- `$realip_remote_addr`: proxy address connecting directly to Nginx.

Example:

| Variable | Illustrative Value | Meaning |
|---|---|---|
| `$remote_addr` | `203.0.113.25` | Original client confirmed by trusted proxy |
| `$realip_remote_addr` | `198.51.100.10` | Load balancer connecting to Nginx |
| `$http_x_forwarded_for` | `203.0.113.25` | Header received from request; source trustworthiness must be evaluated |

If the Real IP module is absent or the request does not match a trusted source, `$remote_addr` may remain the original peer; do not assume that merely having an XFF header means Nginx restored the IP.

### 3.3. `$remote_port` and `$realip_remote_port`

When the client address is replaced, the corresponding port may also be updated from metadata. `$realip_remote_port` stores the original peer port before modification.

Source ports should not be treated as stable user identifiers. NAT, mobile networks, and proxies can alter ports; using ports in keys/rate policies can create fragmented identities or unstable behavior.

### 3.4. Forwarded Headers Remain Request Data

- `$http_x_forwarded_for` reads the `X-Forwarded-For` header.
- `$http_x_real_ip` reads the `X-Real-IP` header.
- `$http_forwarded` reads the `Forwarded` header.

These variables reflect received headers; they do not prove the headers were created by a trusted proxy. Once the Real IP module has run, prefer `$remote_addr` for access decisions. Use `$realip_remote_addr` to identify the proxy peer and use raw headers mainly for controlled investigation.

The Nginx Real IP module supports a single header specified via `real_ip_header`; it does not natively parse full RFC 7239 `Forwarded` syntax with all `for=`, `by=`, `proto=` parameters into a client address. For `Forwarded`, use a suitable parser layer or configure an upstream proxy to translate it into a header supported by Nginx's Real IP module.

## 4. HTTP Real IP Module

### 4.1. Module and Core Directives

`ngx_http_realip_module` is not built by default in every Nginx distribution. For custom builds, the module is typically enabled with:

~~~bash
./configure --with-http_realip_module
~~~

Check the running build:

~~~bash
nginx -V 2>&1
~~~

Three core directives:

| Directive | Role |
|---|---|
| `set_real_ip_from` | Declares addresses/subnets or UNIX-domain sockets trusted to supply client IPs |
| `real_ip_header` | Selects the header or PROXY protocol as the address source |
| `real_ip_recursive` | Controls how addresses are chosen when the header contains a multi-proxy chain |

`set_real_ip_from` accepts IPv4, IPv6, CIDR, or `unix:` depending on version support. Declare it in `http`, `server`, or `location` context according to the required scope.

If unconfigured, `real_ip_header` defaults to `X-Real-IP` and `real_ip_recursive` defaults to `off`. Do not rely on defaults in production configurations; declare them explicitly so operators know which header Nginx trusts and how proxy chains are handled.

### 4.2. Example with X-Real-IP from a Load Balancer

Suppose only load balancer `198.51.100.10` is allowed to connect to Nginx and it overwrites `X-Real-IP` with the observed client address:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Real-IP;
    real_ip_recursive off;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
~~~

Here `198.51.100.10` is an illustrative documentation address. Replace it with the verified IP/CIDR of your actual load balancer.

Because there is a single IP header overwritten by the load balancer, `real_ip_recursive off` is sufficient. After Real IP module processing, `$remote_addr` is the client confirmed by the load balancer. Nginx forwards that address to the backend.

This configuration assumes the load balancer **overwrites** `X-Real-IP` with the value it observes rather than passing through client-supplied headers untouched. If the load balancer forwards incoming headers verbatim, clients can inject forged values.

### 4.3. Example with X-Forwarded-For

A proxy may send `X-Forwarded-For` containing the client address:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive off;
}
~~~

If the proxy always overwrites XFF with a single client address, `off` fits that model. If proxies append addresses into a multi-hop chain, you must determine the exact order and use recursive appropriately for the trust chain.

Do not copy `off` blindly for every XFF chain. That setting does not mean "skip untrusted proxies"; it picks the last address in the header when the connecting peer is in the trusted list.

## 5. X-Forwarded-For Chains and real_ip_recursive

### 5.1. How XFF Chains Are Formed

When a request passes through multiple proxies, each proxy may append the peer address it observed to the end of `X-Forwarded-For`.

Illustrative chain example: Nginx receives a direct TCP connection from the nearest proxy `198.51.100.10`; that proxy appended the preceding peer's address to XFF:

~~~text
TCP peer: 198.51.100.10
X-Forwarded-For: 203.0.113.25, 198.51.100.20
~~~

XFF can be read sequentially as the client and the intermediate proxy; peer `198.51.100.10` is seen by Nginx on the socket and does not necessarily appear in the header. Each proxy can append the peer address observed at the previous hop. Actual chains depend on the product and configuration policy. Do not infer order solely from the header name; verify documentation and logs at each hop.

### 5.2. `real_ip_recursive off`

When the directly connected peer belongs to `set_real_ip_from` and `real_ip_recursive off`, Nginx replaces the client address with the last address sent in the chosen header.

This is appropriate when a trusted proxy adjacent to Nginx guarantees the header contains only the verified/overwritten client IP. If the header is a multi-proxy chain, the last address could be an intermediate proxy rather than the original client.

### 5.3. `real_ip_recursive on`

When recursive is enabled, Nginx walks the address list and selects the nearest untrusted address looking backward from the connecting proxy. In practice:

1. The directly connected peer must be in the trusted list.
2. Nginx walks from the end of the XFF chain toward the left, skipping addresses in trusted ranges.
3. Declare proxies authorized to participate in the chain via `set_real_ip_from`.
4. Nginx selects the first untrusted address encountered while walking backward from the proxy; this is the closest verifiable client address per the trust chain.

Example:

~~~nginx
http {
    # Proxy closest to Nginx
    set_real_ip_from 198.51.100.10;

    # Another intermediate proxy in the chain
    set_real_ip_from 198.51.100.20;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

If trusted proxies span different address ranges, declare each required range accurately. Do not add an entire private network or entire cloud range unless every host within it is a proxy authorized to attest client IPs.

In the XFF example above, if `198.51.100.20` is also a trusted proxy, Nginx skips it and selects `203.0.113.25`. If `198.51.100.20` is not in the trust list, Nginx stops at that address and treats it as the effective client.

### 5.4. Why an Incorrect Trust Chain Produces the Wrong IP

Suppose the chain contains an intermediate proxy not declared as trusted. Nginx may stop at that address and treat it as the client. This is generally safer than blindly trusting every address to the left, though the restored IP will be a proxy rather than the end user.

Conversely, trusting a broad subnet where untrusted hosts can send requests directly to Nginx allows those hosts to spoof headers and choose arbitrary addresses. The trusted list must match the actual network path and header-writing authority.

### 5.5. Client-Supplied XFF

A client may send a forged header such as:

~~~http
X-Forwarded-For: 10.0.0.5
~~~

If the client connects directly from the Internet and the peer IP is not in `set_real_ip_from`, Nginx should not use that value to replace `$remote_addr`. However, the raw header still exists in `$http_x_forwarded_for` and can appear in logs if configured to log it.

If the client passes through a trusted proxy that fails to strip or safely append observed addresses, the forged header can leak into the chain. Fix the edge proxy to overwrite/append according to an explicit contract; do not try to fix an undefined trust chain simply by enabling `real_ip_recursive on`.

## 6. PROXY Protocol: Passing Metadata at the Connection Layer

### 6.1. PROXY Protocol Differs from HTTP Headers

PROXY protocol transmits source/destination address metadata at the beginning of a connection before application data. It is commonly used when a TCP load balancer or L4 proxy must preserve original client info while opening the TCP connection to Nginx from the proxy's address.

Comparison:

| Mechanism | Layer | Transmitted Data |
|---|---|---|
| `X-Forwarded-For` | HTTP | List of addresses in request header |
| `X-Real-IP` | HTTP | Single address chosen by proxy |
| PROXY protocol | Before application protocol on connection | Source and destination address/port metadata |

PROXY protocol does not authenticate the sender and is not encrypted. Nginx must accept it only on listeners to which only trusted proxies are permitted to connect.

### 6.2. Example HTTP Listener Receiving PROXY Protocol

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header proxy_protocol;

    server {
        listen 8443 proxy_protocol;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Real-IP $remote_addr;
        }
    }
}
~~~

The load balancer must be configured to send the matching PROXY protocol version to this listener. `listen ... proxy_protocol` tells Nginx to expect a PROXY protocol preamble before the HTTP request; regular HTTP clients connecting directly will not send a preamble and cannot use the listener as a standard HTTP port.

Protect port 8443 with a firewall/security group so only the load balancer can access it. If Internet clients can connect directly and send a forged PROXY preamble, they can spoof source addresses.

### 6.3. PROXY Protocol v1 and v2

- v1 is human-readable text.
- v2 is binary, supporting extended metadata.
- Sender and receiver must agree on the version and supported capabilities.
- Do not confuse PROXY protocol with HTTP `Forwarded` or `X-Forwarded-For` headers.

When using PROXY protocol for HTTPS, the load balancer sends the preamble before the TLS handshake; the Nginx listener must be configured with both `proxy_protocol` and TLS if Nginx terminates TLS. Test handshakes through a real load balancer, because sending bytes in the wrong order causes TLS handshakes to fail.

### 6.4. PROXY Protocol in Stream

For TCP/UDP proxies in the Stream module, distinguish the HTTP Real IP module from the Stream Real IP module. The build must include Stream and the Stream Real IP module as required. A Stream configuration can accept PROXY protocol on a listener and use `real_ip_header proxy_protocol` along with `set_real_ip_from` inside the Stream context.

Do not assume `ngx_http_realip_module` automatically applies to Stream. Verify build options/packages and version-specific documentation before deploying.

## 7. Using the Restored IP in allow/deny

### 7.1. The Access Module Decides Using the Effective Client Address

Nginx's HTTP access module provides `allow` and `deny`. Rules are checked sequentially until a match is found:

~~~nginx
location /internal/ {
    allow 203.0.113.0/24;
    allow 2001:db8:1234::/48;
    deny all;

    proxy_pass http://internal_backend;
}
~~~

Once the Real IP module restores the valid client address prior to the access phase, `allow`/`deny` rules evaluate the effective client address instead of the load balancer IP. Without restoration, every request arriving through the same load balancer may be seen as a single address.

### 7.2. Example Protecting an Admin Page Behind a Load Balancer

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Real-IP;

    server {
        listen 8080;
        server_name admin.example.test;

        location /admin/ {
            allow 203.0.113.0/24;
            allow 2001:db8:1234::/48;
            deny all;

            proxy_pass http://admin_backend;
        }
    }
}
~~~

In this example, only clients within the allowed subnets pass the ACL, even though all requests arrive from the load balancer. The IP ranges are documentation examples; replace them with verified administrative ranges.

IP ACLs are only one control layer. Admin pages still require authentication, application authorization, TLS, and session controls. IP allowlists do not replace user identity.

### 7.3. Do Not Use `$http_x_forwarded_for` as an ACL Identity

Do not write access policies based on raw, unverified XFF. The header can be sent arbitrarily by clients, contain multiple addresses, whitespace, or invalid formatting. For access decisions, use `$remote_addr` after the Real IP module and restrict trusted sources.

### 7.4. `satisfy` and Multiple Access Mechanisms

Nginx can combine the access module with authentication modules via `satisfy`. With `satisfy any`, one passing mechanism can allow the request to proceed; with `satisfy all`, all mechanisms must pass. Read the policy carefully to avoid turning an IP allowlist into an unintended authentication bypass.

### 7.5. ACLs for TCP/UDP in Stream

Stream has its own access module for TCP/UDP connections. When using the Stream Real IP module to restore addresses from PROXY protocol, Stream ACLs can evaluate the effective client address:

~~~nginx
stream {
    set_real_ip_from 198.51.100.10;
    real_ip_header proxy_protocol;

    upstream tcp_backend {
        server 10.0.1.20:9000;
    }

    server {
        listen 9000 proxy_protocol;
        allow 203.0.113.0/24;
        deny all;
        proxy_pass tcp_backend;
    }
}
~~~

This is a separate Stream configuration; custom builds must enable Stream and the Stream Real IP module, typically with `--with-stream --with-stream_realip_module`; the Stream access module must also be present in the package/build. The listener accepts PROXY protocol only from trusted proxies. Do not mistakenly apply HTTP `allow`/`deny` configurations to Stream or assume the HTTP Real IP module processes Stream sockets.

## 8. Using Client Address for geo and map

### 8.1. The geo Module Defaults to `$remote_addr`

`geo` maps IPs into variables for policy evaluation:

~~~nginx
http {
    geo $remote_addr $is_internal_client {
        default 0;
        10.0.0.0/8 1;
        192.168.0.0/16 1;
        2001:db8:1234::/48 1;
    }

    server {
        location /internal-api/ {
            if ($is_internal_client = 0) {
                return 403;
            }

            proxy_pass http://api_backend;
        }
    }
}
~~~

The example merely illustrates IP mapping. Do not use `if` arbitrarily for complex logic; for simple policies consider `map`/ACLs or separate server/location blocks. Private subnets should be treated as internal only if the network architecture truly guarantees those addresses cannot be spoofed from untrusted zones.

Once the Real IP module has run, `$remote_addr` reflects the verified client, so `geo $remote_addr` classifies the client. If you need to classify the proxy peer instead of the client, explicitly use the original peer address variable.

### 8.2. Distinguishing Client IP from Proxy Peer in geo

You can define two variables:

~~~nginx
http {
    geo $remote_addr $client_region_class {
        default public;
        10.20.0.0/16 corporate;
        203.0.113.0/24 partner;
    }

    geo $realip_remote_addr $proxy_peer_class {
        default unknown_peer;
        198.51.100.10/32 edge_lb;
        198.51.100.20/32 internal_proxy;
    }
}
~~~

`$client_region_class` classifies the restored client; `$proxy_peer_class` classifies the directly connected proxy. Use the two variables for two distinct purposes: client policy and network/trust diagnostics.

### 8.3. Mapping Headers into Allowlisted Policies

`map` can normalize a header value into permitted groups. However, `map` does not replace verifying the header's origin. Use tenant/device/region headers only when written by a trusted proxy, or verify them inside the application.

For example, if an edge proxy supplies a defined set of networks, you can map the restored client address into a policy variable rather than comparing XFF strings inside individual locations.

## 9. Rate Limiting and Connection Limiting by Client IP

### 9.1. Why IP Restoration Affects limit_req

`limit_req_zone` often uses `$binary_remote_addr` as its key to rate-limit by client address:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_client burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Without IP restoration, all users behind a load balancer share the same key—the load balancer's IP. As a result:
- One user can exhaust the quota for everyone.
- Legitimate traffic receives 503/429 depending on `limit_req_status`.
- Load is distributed unfairly.
- An attacker can cause denial of service for many other users sharing the same proxy.

After trusted IP restoration, `$binary_remote_addr` distinguishes clients. This remains IP-based limiting, not account-based; NAT/CGNAT can still cause multiple legitimate users to share one public IP.

### 9.2. Status Code Configuration and Observability

You can set the rejection status:

~~~nginx
limit_req_status 429;
limit_conn_status 429;
~~~

Default codes and observability may vary across modules/versions; explicitly configure status codes and monitor logs/metrics. On supported versions, `limit_req_dry_run on` lets you observe which requests would be limited without actually rejecting them. Enable it only after verifying version support and use it during policy measurement phases.

### 9.3. Connection Limits Also Need the Correct IP

Example:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_client_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_client_conn 5;
            proxy_pass http://download_backend;
        }
    }
}
~~~

If the key is the proxy IP, all clients behind the proxy are pooled together and hit the limit collectively. Restoring the client IP enables per-client-address limits. Still, if users sit behind large NAT gateways, IP-based limits can group many users; consider authenticated identities or quotas at the application layer.

With HTTP/2 and HTTP/3, each concurrent request is counted individually for `limit_conn` purposes; thus, the number of physical TCP connections does not necessarily equal the number of concurrent requests counted by the module.

### 9.4. Rate Limiting Is Not Authentication

IPs can change, be shared, or be spoofed if the trust boundary is wrong. IP-based rate limiting helps protect resources against bursts and abuse, but does not verify users. Sensitive APIs should combine rate limits by API key/account/tenant at the gateway or application.

### 9.5. IPv4 and IPv6 Addresses

`$binary_remote_addr` is a binary representation suited for keys, with different lengths for IPv4 and IPv6. When a user switches between IPv4 and IPv6, they may be treated as two separate keys. If policy requires grouping by IPv6 subnet, design prefixes/quotas at an appropriate layer rather than assuming every IPv6 address belongs to a distinct individual.


## 10. Logging Both Client and Proxy Peer

### 10.1. Log Format for HTTP

To audit restored IPs, log both the effective address and the original peer:

~~~nginx
http {
    log_format client_identity
        'time=$time_iso8601 '
        'client=$remote_addr:$remote_port '
        'peer=$realip_remote_addr:$realip_remote_port '
        'xff="$http_x_forwarded_for" '
        'xreal="$http_x_real_ip" '
        'host=$host status=$status '
        'request="$request"';

    access_log /var/log/nginx/client-identity.log client_identity;
}
~~~

Explanation:
- `client`: client address Nginx uses after Real IP processing.
- `peer`: address/port directly connecting to Nginx.
- `xff` and `xreal`: received headers for auditing the proxy chain.

Raw headers can contain client-controlled data. Restrict log read permissions, retention, and access to the logging system. Do not log tokens or sensitive queries merely to ease IP investigations.

### 10.2. Log Formats Must Match the realip Scope

`set_real_ip_from` can be placed in `http`, `server`, or `location`. If a shared log format is used while only certain virtual hosts enable Real IP, `$remote_addr` can carry different meanings across servers. Preferably standardize trust policies at the appropriate scope and clearly document which servers/routes receive proxied traffic.

### 10.3. Correlating Logs Across Hops

With CDN → LB → Nginx → backend:
- The CDN logs client IP and the peer/source it received.
- The LB logs incoming/outgoing headers and observed client IP.
- Nginx logs `$remote_addr`, `$realip_remote_addr`, and raw XFF.
- The backend logs the IP forwarded by Nginx alongside the request ID.

Values must align with the designed topology and append/overwrite rules. When they do not match, locate the first hop producing wrong metadata; do not fix it by arbitrarily trusting additional subnets.

## 11. Common Mistakes and Security Risks

### 11.1. Trusting Every Possible Connecting Source

Configuring:

~~~nginx
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
~~~

causes every IPv4 peer to be trusted to provide a replacement address. If clients can connect directly, they can pick any IP in XFF to bypass allowlists or evade rate limits. Never use this configuration on a public listener.

Declare only managed proxy address ranges and protect listeners so no proxy bypass path exists.

### 11.2. Trusting an Entire Private Network

`10.0.0.0/8` or `172.16.0.0/12` may contain many unrelated workloads. If any workload in that subnet can connect to Nginx and send headers, it can spoof client IPs.

Proxy trust must follow the list of components authorized to write metadata, not the notion that "private addresses are safe".

### 11.3. Misusing `$proxy_add_x_forwarded_for`

In `proxy_set_header`, `$proxy_add_x_forwarded_for` constructs a header by appending `$remote_addr` to the existing XFF value. If incoming XFF was not sanitized, the chain can retain client-supplied spoofed entries.

Once the Real IP module has restored the client address from a trusted peer, you can choose:
- Overwrite XFF with `$remote_addr` if you want the backend to receive only a single confirmed client address.
- Or preserve the verified chain per policy if the backend needs the full proxy path.

Do not keep arbitrary incoming XFF values by default just because `$proxy_add_x_forwarded_for` is convenient.

### 11.4. Mismatched Contracts Between Header and Listener

A load balancer sending PROXY protocol to an Nginx listener expecting plain HTTP, or vice versa, breaks requests immediately. Similarly, if a proxy writes `X-Real-IP` while Nginx reads `X-Forwarded-For`, `$remote_addr` is not updated as intended.

Document the contract between sender and receiver: protocol, listener port, header name, chain order, overwrite/append behavior, IPv4/IPv6, and trusted source ranges.

### 11.5. ACLs Using Wrong Addresses Can Cause Widespread Outages

If Nginx sees only the LB IP and `allow` lists only client subnets, all requests may be denied. If the LB IP is allowed, all clients behind the LB may be permitted even if outside the allowlist. Both are policy failures caused by confusing peer with client.

### 11.6. An IP Is Not a Stable User Identifier

A single public address can represent:
- Many users behind NAT/CGNAT.
- An office or campus network.
- A VPN egress.
- An enterprise security proxy.
- A mobile device with frequently changing IPs.

Use IPs for network ACLs and abuse controls appropriately, but do not treat IPs as user identity. Business access rights require application-layer authentication and authorization.

## 12. IPv4, IPv6, NAT, and Proxy Chains

### 12.1. IPv4 and IPv6 Support

Trusted proxy ranges may need both IPv4 and IPv6 declared. If a load balancer connects to Nginx over IPv6 while only IPv4 is listed, the Real IP module does not trust that IPv6 peer and does not replace the address.

Check:
- Listener IPv4/IPv6 bindings.
- Actual peer addresses in logs.
- IPv6 proxy CIDR ranges.
- Header formatting for IPv4 vs. IPv6 with brackets/ports.
- Whether firewalls apply the same policy to both address families.

Do not copy an IPv4 CIDR model into an IPv6 environment without verifying topology.

### 12.2. NAT Can Collapse Multiple Clients into One IP

If clients traverse NAT, Nginx can only restore the address observed by the proxy ahead of it. If NAT translated the IP before the proxy, the original pre-NAT address is no longer present in standard source metadata.

This affects rate limiting: multiple users behind the same NAT share one bucket. If fairer enforcement is required, apply account/API-key quotas at the application layer while retaining IP limits for network protection.

### 12.3. Proxy Chains and Changing Trusted Ranges

CDNs and cloud load balancers may change IP ranges by region or over time. When using provider-published CIDR lists:
- Synchronize from official sources via a controlled update workflow.
- Monitor changes and alert when new peers appear.
- Avoid opening trust to an entire ASN/cloud network unnecessarily.
- Verify both IPv4 and IPv6.
- Keep firewall policies synchronized with Real IP trust policies.

Stale CIDRs can prevent IP restoration for valid requests; overly broad CIDRs can create dangerous trust boundaries.

## 13. Safe Step-by-Step Deployment

### Step 1 — Define the Topology

Diagram the actual path: client, CDN, LB, ingress, Nginx, and backend. Record IPs/CIDRs, protocols, and the role of each hop.

### Step 2 — Verify Headers/Protocols

Inspect the proxy adjacent to Nginx:
- Does it overwrite or append XFF?
- Does it send X-Real-IP?
- Does it send PROXY protocol?
- Can clients supply their own headers?
- Are there multiple proxy hops?

### Step 3 — Restrict Peers Allowed to Connect

Configure firewalls/security groups so only required proxies can reach the listener. Do not rely solely on `set_real_ip_from`; the Real IP module handles metadata, whereas firewalls protect the connection path.

### Step 4 — Configure the Module and Trusted Ranges

Check the build/package. Declare accurate proxy CIDRs, headers, and recursive behavior. Avoid applying a policy more broadly than the virtual hosts receiving proxied traffic.

### Step 5 — Log Both Addresses

During rollout, log `$remote_addr`, `$realip_remote_addr`, raw forwarded headers, and request IDs. Compare against load balancer logs.

### Step 6 — Test Negative Cases

Test a direct client sending forged XFF, a peer outside trusted ranges, a chain with an undeclared proxy, IPv6, and requests through the legitimate LB. Ensure untrusted sources cannot dictate the ACL address.

### Step 7 — Apply ACL/Rate Policies

Only after verifying IPs should you enable `allow`/`deny`, `geo`, and `limit_req`/`limit_conn` based on `$remote_addr`. Confirm policies do not inadvertently lock out NAT/shared users.

### Step 8 — Validate and Roll Out

Run `nginx -t`, deploy to staging/canary, monitor 403/429/5xx and peer/client logs. Roll out gradually and keep rollback ready to the previous policy if metadata is wrong.

## 14. Lab: Restoring IP and Testing Allowlists

### 14.1. Lab Topology

Use three components:
- Test client with illustrative address `203.0.113.25`.
- Test proxy with illustrative address `198.51.100.10`.
- Nginx receiving connections from the test proxy on port 8080.

These IP ranges belong to TEST-NET documentation blocks; replace them with actual lab addresses. Do not configure them as live public addresses.

### 14.2. Nginx Configuration

Assume the test proxy overwrites `X-Real-IP`:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Real-IP;

    upstream admin_backend {
        server 127.0.0.1:9000;
    }

    log_format realip_lab
        'client=$remote_addr peer=$realip_remote_addr '
        'xreal="$http_x_real_ip" status=$status request="$request"';

    server {
        listen 8080;
        server_name lab.example.test;

        access_log /var/log/nginx/realip-lab.log realip_lab;

        location /admin/ {
            allow 203.0.113.0/24;
            deny all;

            proxy_pass http://admin_backend;
        }

        location /whoami {
            default_type text/plain;
            return 200 "client=$remote_addr peer=$realip_remote_addr\n";
        }
    }
}
~~~

In production environments, do not expose `/whoami` publicly because it leaks network metadata. It is a lab endpoint for observing the two addresses.

Run a test HTTP backend on `127.0.0.1:9000` to return responses for `/admin/`. The access module checks ACLs in the access phase before Nginx passes requests to the content handler/proxy; using `proxy_pass` in the location ensures tests truly pass through `allow`/`deny`. A `return` in the rewrite phase can terminate the request before the access module runs.

### 14.3. Testing Through a Trusted Proxy

The test proxy receives a request from the client and sets `X-Real-IP` to the peer address it observed. When the request arrives at Nginx:
- `$remote_addr` must be the client IP written by the proxy.
- `$realip_remote_addr` must be the test proxy IP.
- `/admin/` passes only if the client IP is within the allowlist.

### 14.4. Direct Spoofing Test

Send a request directly to Nginx from a peer not in the trusted list while manually setting:

~~~bash
curl -i http://nginx-lab:8080/whoami \
  -H 'X-Real-IP: 203.0.113.25'
~~~

Expected result: `$remote_addr` remains the direct peer address; the forged header is not used to replace the address. If direct connections can reach Nginx from untrusted networks, firewalls should block that path in production architectures.

Note: if you run curl directly on the Nginx host and have declared `127.0.0.1` as trusted, this test is no longer a negative test because localhost is trusted. Use a machine/container with an untrusted peer address to test the boundary accurately.

### 14.5. Testing an XFF Chain

In a separate lab, configure a proxy chain creating multi-hop XFF and declare each proxy CIDR. Compare `real_ip_recursive off` and `on` with the same known chain.

Record:
- Directly connecting peer.
- Original XFF.
- `$remote_addr` after processing.
- `$realip_remote_addr`.
- ACL outcome.
- Logs from each proxy.

Do not use a hand-crafted chain on an untrusted peer to conclude recursive mode works; the Real IP module only replaces addresses when the peer matches the trust policy.

## 15. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `$remote_addr` is always the LB IP | Module not loaded, wrong header, or LB CIDR untrusted | `nginx -V`, error logs, peer logs, and actual headers |
| Client sends forged XFF and IP changes | Spoofing peer lies inside trusted range | Check CIDRs, firewalls, and direct connection paths |
| All users denied | ACL uses client subnet while Nginx still sees proxy IP | Log `$remote_addr` and `$realip_remote_addr` |
| All users grouped into one rate bucket | Limit key uses proxy IP because restoration failed | Verify realip before `limit_req_zone`/`limit_conn_zone` |
| Wrong only with multiple proxies | `real_ip_recursive` or trust chain misconfigured | Verify XFF order and each trusted hop |
| IPv4 works, IPv6 fails | Missing trusted IPv6 CIDR or different listener path | Check IPv6 peer and firewall |
| PROXY protocol parse error | Listener and sender disagree on protocol/version | Check `listen ... proxy_protocol` and LB config |
| `Forwarded` header does not update IP | Real IP module does not natively parse full RFC 7239 | Use compatible header or dedicated parser |
| Logs contain only proxy IP | Log format does not log `$remote_addr` after realip or module not active | Log client/peer/raw headers together |
| Backend receives wrong IP | Nginx forwards raw header instead of `$remote_addr` | Check `proxy_set_header` and trusted chain |
| Rate limit locks out NAT users | IP policy does not reflect account identity | Adjust quotas by account/tenant while keeping network protection |
| Requests suddenly break after CIDR change | Trust list no longer matches proxy provider | Cross-check official CIDRs, peer logs, and change history |

### 15.1. Investigation Workflow

1. Identify the directly connecting peer IP from `$realip_remote_addr` or pre-change socket logs.
2. Verify whether that peer belongs to `set_real_ip_from`.
3. Inspect the actual header/protocol sent by the proxy to Nginx.
4. Verify Nginx selects the expected address after Real IP processing.
5. Check which variables ACL, `geo`, rate limit, and connection limit use.
6. Correlate firewalls and proxy logs to find the first hop generating bad metadata.

Never fix errors by expanding trust ranges before knowing which peer is connecting and which headers are being sent.

## 16. Practice Exercises with Suggested Answers

### Exercise 1 — Many Users, One Peer

Nginx receives 2,000 requests from the same load balancer IP. `$remote_addr` is identical across all requests.

**Question:** Can that IP be used as a per-client rate-limit key?

**Hint:** Not without restoring the client IP first. Trust the correct LB, read the header/protocol generated by the LB, and then use `$binary_remote_addr` after Real IP processing.

### Exercise 2 — Forged XFF from the Internet

A client sends `X-Forwarded-For: 10.0.0.5` directly to Nginx; the peer is not in the trusted range.

**Hint:** `$remote_addr` must not be replaced by the XFF value. If it is replaced, check for overly broad trust ranges or a trusted intermediate proxy forwarding forged headers.

### Exercise 3 — Two Sequential Proxies

Both a CDN and an LB append addresses to XFF. Nginx trusts only the LB yet has recursive enabled.

**Hint:** If the CDN is a hop in the chain that must be skipped, determine the CDN's CIDRs and policy. Missing a trusted hop can cause Nginx to select the proxy address as the client. Never add CIDRs without verifying the source.

### Exercise 4 — `real_ip_recursive off`

The LB overwrites XFF with exactly one verified client IP.

**Hint:** `off` fits because the header contains a single address managed by the LB. Document the overwrite contract to avoid behavioral regressions if LB settings change.

### Exercise 5 — Admin Page ACL

Nginx allows `203.0.113.0/24`, yet client logs show every request as `198.51.100.10`.

**Hint:** Nginx is seeing the LB peer. Check the Real IP module and header; once restored, the ACL will apply to the client IP.

### Exercise 6 — Unfair Rate Limiting

One user floods requests, causing all users behind the same LB to receive 429.

**Hint:** Requests share the proxy IP key. Restore the client IP; afterward evaluate NAT/CGNAT and add per-account quotas if needed.

### Exercise 7 — PROXY Protocol on a Public Listener

A `listen 443 proxy_protocol` listener is open to the Internet.

**Hint:** Direct clients can send forged PROXY preambles if able to connect. Restrict the listener/firewall to trusted proxies only and separate ports/endpoints appropriately.

### Exercise 8 — Backend Receives Wrong XFF

Nginx already has the right `$remote_addr`, yet the backend still logs a client-sent XFF chain.

**Hint:** Check `proxy_set_header X-Forwarded-For`. Overwrite with `$remote_addr` if you only want to forward the confirmed client IP; keep the chain only when normalized and needed.

### Exercise 9 — IPv6 Excluded by ACL

Legitimate IPv6 clients are denied while IPv4 clients on the same network are allowed.

**Hint:** Check IPv6 CIDRs in ACLs and trusted proxy lists, and verify listeners and address formats. Do not add only IPv4 rules.

### Exercise 10 — Choosing the Right Quota Identity

Many mobile users share NAT; IP-based rate limits cause false positives.

**Hint:** IPs remain useful for network abuse controls, yet business quotas should additionally rely on authenticated API keys/accounts/tenants. Never substitute raw forwarded headers.

## 17. Checklist Before Using IP for Access Decisions

- **Topology:** Have client, CDN, LB, ingress, Nginx, and backend all been diagrammed?
- **Peer:** From which IPs/CIDRs does Nginx actually receive connections?
- **Trust:** Does `set_real_ip_from` contain only proxies authorized to write metadata?
- **Header:** Does the proxy overwrite or append XFF? Is Nginx reading the right header?
- **Recursive:** Does `real_ip_recursive` match the chain and proxy order?
- **PROXY protocol:** Do listener and sender share the same protocol/version? Is the port restricted to trusted proxies?
- **Module:** Is the HTTP Real IP or Stream Real IP module present in the build/package?
- **Client identity:** Does `$remote_addr` after processing match proxy logs?
- **Peer identity:** Is `$realip_remote_addr` logged to audit connection sources?
- **ACL:** Do `allow`/`deny` use the effective client address and have an appropriate default deny?
- **Geo/map:** Do IP-based policies handle IPv4/IPv6 and host/network boundaries properly?
- **Rate limit:** Do `limit_req_zone` and `limit_conn_zone` use suitable keys? Is NAT/CGNAT accounted for?
- **Backend:** Does Nginx forward `$remote_addr` or raw headers? Does the backend trust only the right proxies?
- **Negative tests:** Have forged XFF from untrusted peers and proxy-bypass paths been tested?
- **Operations:** Are procedures in place for updating proxy CIDRs, validating configs, canarying, and rolling back?

## 18. Summary

1. **Peer IP and client IP are not the same behind a reverse proxy.** `$remote_addr` is initially the directly connected peer.
2. **The Real IP module should trust only verified proxies.** `set_real_ip_from` defines which sources are permitted to provide replacement addresses.
3. **`real_ip_header` selects the metadata source.** XFF, X-Real-IP, and PROXY protocol have distinct transmission mechanisms and requirements.
4. **`real_ip_recursive` depends on the proxy chain.** Enable recursive only when you understand header ordering and declare the right trusted hops.
5. **`$remote_addr` is the effective client IP; `$realip_remote_addr` preserves the original peer.** Log both for auditing.
6. **ACLs must use verified IPs.** Otherwise, `allow`/`deny` may evaluate the load balancer or permit all users behind it.
7. **Geo and rate/connection limits are equally affected.** Accurate IP restoration enables per-client classification and quotas; NAT can still aggregate multiple users.
8. **PROXY protocol does not authenticate the sender.** Listeners must accept connections only from trusted proxies.
9. **An IP is not a user identity.** Combine application-level authentication/authorization and account-based quotas for business decisions.
10. **Test both positive and negative cases.** Paths through trusted proxies must yield the right IP; direct paths with forged headers must be unable to alter identity.

IP-based access decisions are only trustworthy when Nginx knows who supplied the address and which peers are permitted to attest to it. Protect the trust boundary first, restore verifiable client addresses, and only then use those addresses for ACLs, geo, rate limits, connection limits, and logs.

**Official references:**

- [Nginx Real IP module — HTTP](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx Real IP module — Stream](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html)
- [Nginx Access module — allow and deny](https://nginx.org/en/docs/http/ngx_http_access_module.html)
- [Nginx Geo module](https://nginx.org/en/docs/http/ngx_http_geo_module.html)
- [Nginx Limit Req module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx Limit Conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [HAProxy PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
