# Defining Public Surfaces, Internal Surfaces, and Trust Boundaries

## 1. Start from Access Flows, Not Directives

Before configuring Nginx, you must determine **who can connect to which service, through which listener, over which network path, and with what identity**. This is the step of mapping the public surface, internal surface, and trust boundaries.

A web system typically has multiple types of endpoints:

- Websites and APIs for Internet users.
- Internal APIs strictly for other services.
- Administration pages for operations teams.
- Health check endpoints for load balancers.
- Metrics and status endpoints for monitoring systems.
- Backends, databases, and storage systems not intended for external clients.
- Management plane such as SSH, control panels, and infrastructure control interfaces.

If all endpoints are placed together on a single public listener and rely only on URL paths to distinguish them, a routing or configuration error can expose internal interfaces. If the backend still keeps a public port open, protecting Nginx does not stop clients from bypassing Nginx to call the backend directly.

**Public surface** is every access path that a source outside the scope of control can actually reach. **Internal surface** consists of endpoints exposed only to a defined set of sources, networks, or workloads. **Trust boundary** is where data or identity crosses from one control domain to another and must be verified, normalized, or restricted.

~~~mermaid
flowchart LR
    I["Internet / Client"] --> E["Edge CDN / WAF / Load balancer"]
    E -->|TLS or internal HTTP| N["Nginx ingress"]
    N -->|Public route| A["Public application"]
    N -->|Private route| P["Internal API"]
    P --> D["Database / private services"]
    V["VPN / Bastion / Management network"] --> M["Admin listener"]
    M --> O["Operations service"]
    H["Monitoring / Load balancer"] --> Q["Health / metrics endpoint"]
~~~

Each arrow is an access path that must be reviewed. You need to know which party initiates the connection, which party can spoof metadata, where TLS terminates, and which component is responsible for authentication/authorization.

This lesson belongs to the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

### Learning Objectives

After this lesson, you can:

1. Inventory public, internal, administrative, and monitoring endpoints.
2. Trace request paths from the Internet to Nginx and backends.
3. Identify trust boundaries at the CDN, load balancer, Nginx, application, and data network.
4. Distinguish private addresses from endpoints that are genuinely unreachable from the Internet.
5. Configure public listeners and internal listeners on appropriate interfaces.
6. Use a default virtual server to handle unexpected Host/SNI values.
7. Understand how to protect client IP and forwarded headers across a proxy chain.
8. Distinguish allow/deny, internal, authentication, authorization, and mTLS.
9. Restrict access paths to admin, health, metrics, and backends.
10. Inspect configurations and logs to verify the actual access surface.

## 2. Inventorying Assets and Endpoints

You cannot protect an endpoint if you do not know it exists. Build an inventory before writing server blocks.

### 2.1. Classification by Purpose and Caller

| Group | Example | Who May Call? | Appropriate Exposure Level |
| --- | --- | --- | --- |
| Public website | Homepage, product pages, static assets | Internet users | Public |
| Public API | Lookup API, client-facing application API | Clients per API policy | Public, may require authentication |
| Private API | Service-to-service API, internal webhook | Authorized workloads | Private network or mTLS |
| Admin / operations | Admin dashboard, deploy console, system configuration | Operations staff via VPN/bastion | Management network |
| Health check | Backend liveness/readiness | Load balancer or orchestrator | Authorized check sources only |
| Metrics / status | Nginx status, Prometheus metrics | Monitoring system | Private monitoring network |
| Backend protocol | Database, queue, cache, internal RPC | Designated services only | Private, not directly public |
| Management plane | SSH, infrastructure control API | Admin/bastion | Dedicated management network |

An endpoint may sit at a path like `/admin/` or `/healthz/`, yet the path name does not determine whether it is public or internal. You must inspect the listener, route, network path, ACL, and actual authentication.

### 2.2. Specifying Attributes for Each Endpoint

For each endpoint, record at a minimum:

- Service name and owner.
- Hostname, port, protocol, and bind interface.
- Allowed connection sources.
- Users or workloads permitted to call it.
- Data that can be read/written.
- Whether TLS, client certificate, or token is required.
- Whether traffic passes through a CDN/load balancer/WAF.
- Which backend receives the request.
- Which health checks and monitoring access it.
- Which logs record connections and access decisions.
- How to revoke permissions or shut down the endpoint.

Example inventory:

| Endpoint | Listener | Allowed Sources | Backend | Primary Protection |
| --- | --- | --- | --- | --- |
| app.example.com | Public TCP/443 | Internet via edge | web-app | TLS, application auth |
| api.internal.example | Private TCP/8443 | Nginx/service subnet | internal-api | Firewall, mTLS |
| admin.internal.example | Management TCP/8443 | VPN/bastion subnet | admin-console | Private bind, IP ACL, auth |
| /healthz | Private TCP/8080 | Load balancer | app health handler | Source ACL, minimal response |
| /metrics | Private TCP/9100 | Monitoring subnet | metrics handler | Private bind, monitoring ACL |

The table is an illustrative example. Replace hostnames, CIDRs, interfaces, and backends with your system's actual values.

### 2.3. Classification by Action and Data

Do not classify endpoints solely by caller. Determine the capability of the endpoint:

- Read-only public data.
- Account-scoped data reads.
- Changing system configuration or state.
- Uploading/downloading private files.
- Triggering jobs, deploys, or administrative actions.
- Returning metadata about topology, versions, dependencies, or debug information.

A read-only endpoint can still be sensitive if it returns customer, internal, or configuration details. A health endpoint may expose a simple status, but should not return stack traces, backend hostnames, connection strings, or detailed dependency lists.

## 3. Mapping Trust Boundaries Hop by Hop

A request may traverse multiple proxies. Not every hop has the same level of trust.

~~~mermaid
flowchart LR
    C["Untrusted client"] --> B["CDN / WAF"]
    B -->|Only edge may connect to origin| L["Load balancer"]
    L -->|Normalized header/PROXY metadata| N["Nginx"]
    N -->|Policy-enforced request| A["Application"]
    A -->|Service identity| D["Database"]
    V["VPN / Bastion"] --> G["Admin gateway"]
    G --> N
~~~

At each boundary, answer four questions:

1. **Who is connecting directly?** Which socket peer does Nginx see?
2. **What metadata is sent?** Host, X-Forwarded-For, X-Forwarded-Proto, PROXY protocol, client certificate, or token?
3. **Which senders are trusted?** Is there a list of IPs/CIDRs, certificate identities, or workload identities?
4. **If metadata is wrong or spoofed, what is the consequence?** Incorrect logs, ACL bypass, wrong tenant selection, data exposure, or admin access?

### 3.1. Internet and Edge Proxy Boundary

If there is a CDN/WAF/load balancer in front of Nginx, decide:

- Does the Nginx origin accept connections only from the edge, or still directly from the Internet?
- Does the edge strip and rewrite forwarded headers from the client?
- Does TLS terminate at the edge or at Nginx?
- Does the edge send PROXY protocol?
- Which sources are allowed to call the origin during an edge outage?
- Are there any DNS paths, direct IPs, or secondary ports that bypass the edge?

A properly configured WAF does not protect the origin if clients can still connect directly to the origin IP through another listener. Use a firewall/security group to restrict origin ingress to the edge's source ranges, checking both IPv4 and IPv6.

### 3.2. Nginx and Backend Boundary

Backends should typically receive traffic only from Nginx or explicitly permitted workloads. Do not leave backend services listening on public ports just because Nginx enforces auth.

- Bind the backend to loopback if on the same host and only Nginx needs to call it.
- Use a private interface or private service network if the backend is on another machine.
- Configure firewalls/security groups to allow only Nginx or valid service callers.
- Use TLS/mTLS between services when the network or threat model requires it.
- Do not trust X-Forwarded-For or identity headers if the backend can be called directly and callers can supply their own headers.
- Verify that the backend has no unintended secondary listeners on 0.0.0.0 or IPv6 wildcards.

### 3.3. Management Plane Boundary

Admin UIs, SSH, management APIs, and control planes have the power to modify the system. Place them on a management network or behind a VPN/bastion/identity-aware gateway.

Do not treat changing a path from `/admin/` to `/hidden-admin-2026/` as protection. Hard-to-guess URLs do not replace network isolation, authentication, and authorization.

## 4. Public IPs, Private IPs, and Actual Reachability

RFC 1918 ranges such as 10.0.0.0/8, 172.16.0.0/12, and 192.168.0.0/16 are private IPv4 ranges. IPv6 has ULA and link-local ranges with their own semantics. However, **a private address does not by itself prove a service is unreachable from the Internet**.

A private service can become exposed via:

- Port forwarding or NAT.
- A public load balancer.
- An ingress controller.
- Overly broad VPN routes.
- Misconfigured open firewall rules.
- A host with both private and public interfaces.
- Container ports published to the host.
- An IPv6 listener open to the public even when IPv4 is restricted.
- Another proxy with a route to the service.

Similarly, a hostname containing `internal` or `admin` does not make an endpoint private. DNS only resolves names; firewalls, routing, listeners, and authentication determine actual reachability.

### 4.1. Checking Where Listeners Are Bound

On Linux:

~~~bash
ss -lntup
ip addr
ip route
~~~

Common bind patterns:

| Listen Address | Typical Meaning |
| --- | --- |
| 127.0.0.1:8080 | Accepts IPv4 loopback connections only within that network namespace |
| 10.20.0.10:8080 | Accepts connections only on the interface with this private address |
| 0.0.0.0:8080 | Accepts connections on all matching IPv4 interfaces |
| [::1]:8080 | IPv6 loopback only |
| [::]:8080 | IPv6 wildcard; dual-stack behavior depends on OS/socket options |

Nginx can only bind to an IP address already assigned by the operating system, except with special options like deferred bind on certain platforms. Check both IPv4 and IPv6; do not assume IPv4 restrictions automatically apply to IPv6.

### 4.2. Loopback in Containers

The address `127.0.0.1` inside a container is the loopback of **that container's network namespace**, not the loopback of the host or another container.

- Nginx and backend in the same container: binding the backend to `127.0.0.1` can be appropriate.
- Nginx and backend in two separate containers: a backend bound to loopback will not accept connections from the Nginx container; bind it to the appropriate container/private network interface.
- Container publishing ports to the host: inspect host bindings and firewalls; a service bound only internally in the container can still be exposed via a proxy or port mapping depending on configuration.

Do not use a sample bind address without verifying it against the real topology.

## 5. Separating Public and Internal Listeners

A clear way to express boundaries is to use dedicated listeners for different access domains.

~~~nginx
http {
    upstream public_app {
        server 127.0.0.1:8080;
    }

    upstream admin_app {
        server 10.20.1.20:9000;
    }

    # Public listener: serves the website.
    server {
        listen 0.0.0.0:80;
        server_name app.example.com;

        return 301 https://app.example.com$request_uri;
    }

    server {
        listen 0.0.0.0:443 ssl;
        server_name app.example.com;

        ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app.key;

        location / {
            proxy_pass http://public_app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }

    # Bind only to an existing private interface on the host.
    server {
        listen 10.20.0.10:8443 ssl;
        server_name admin.internal.example;

        ssl_certificate     /etc/nginx/tls/admin.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/admin.key;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Operations";
        auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

        location / {
            proxy_pass http://admin_app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

In this example:

- The public website listens on ports 80/443.
- Admin listens on private address `10.20.0.10` and port 8443.
- Admin adds an IP ACL and HTTP Basic Authentication.
- The admin backend is not directly public; the firewall should allow only Nginx to connect.
- CIDRs and IPs are examples only; replace them with actual network values.

If the private interface does not exist, Nginx may report a bind error on startup/reload. Verify addresses with **ip addr** before using a specific listener bind.

### 5.1. Can Public and Internal Share the Same Hostname?

Split-horizon DNS or separate listeners can be used, but every access path must be verified:

- Public DNS returns the edge/public address.
- Internal DNS may return a private address.
- Internal clients might still access the public endpoint if policy allows it.
- A single hostname does not guarantee the same network path for all clients.

Do not rely on internal DNS as an authentication mechanism. The service must still verify source, identity, and permissions.

## 6. Default Virtual Server: Handling Unexpected Hosts

Nginx selects a virtual server based on the listener address/port and server name. If no server name matches, the request is handled by the **default server** for that address/port.

Key point: **default_server is a parameter of the listen directive, not of server_name**. The value **server_name _;** has no special meaning; the underscore is simply an invalid name commonly used in examples.

### 6.1. Default Server for HTTP

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 80;
    server_name app.example.com www.app.example.com;

    location / {
        proxy_pass http://public_app;
    }
}
~~~

When the Host does not match a valid virtual host, Nginx uses the default server. Code **444** is an Nginx-specific behavior that closes the connection without sending a standard HTTP response.

If you need to return a standard error to clients or testing tools, you can use **return 400** or **return 421** depending on requirements. The key is not allowing requests with unknown Hosts to fall through into an unintended internal application.

### 6.2. The Host Header Is Not a User Identity

Host only selects the virtual server. Clients can send arbitrary Host headers. Do not use Host as proof that a user is authenticated or authorized to access admin interfaces.

Check:

- Is the Host in the list of served domains?
- Does the backend use Host to generate absolute URLs, redirects, or select tenants?
- Does any default virtual host return sensitive content?
- Can the backend be accessed by direct IP with a spoofed Host?
- Does the application perform its own allowed-hosts validation?

### 6.3. Default Server for TLS/SNI

With TLS, Nginx can select a virtual server by SNI during the handshake. You can reject handshakes when SNI does not match:

~~~nginx
server {
    listen 443 ssl default_server;
    ssl_reject_handshake on;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location / {
        proxy_pass http://public_app;
    }
}
~~~

**ssl_reject_handshake** was introduced in Nginx 1.19.4. It rejects TLS handshakes on the default server. If you must support clients that do not send SNI or need a fallback certificate, design an appropriate default TLS server instead of enabling rejection blindly.

SNI and HTTP Host are two different fields. SNI is sent in the TLS ClientHello; Host is in the HTTP request after the handshake. Both must be checked, especially when a single listener serves multiple hostnames.

## 7. Forwarded Headers: Upstream Proxy Metadata Is Not Inherently Trusted

When Nginx sits behind a CDN or load balancer, the socket peer Nginx sees is usually the upstream proxy's address. The proxy may pass client metadata via:

- X-Forwarded-For.
- X-Real-IP.
- Forwarded per RFC 7239.
- PROXY protocol at the beginning of the TCP connection.

These headers are **assertions from a proxy**. If a client can send forged headers directly to Nginx and Nginx trusts them, the client can spoof its source address in logs, ACLs, rate limits, or application decisions.

### 7.1. Do Not Trust X-Forwarded-For from Arbitrary Clients

Suppose a client sends:

~~~http
GET /account HTTP/1.1
Host: app.example.com
X-Forwarded-For: 10.20.0.15
~~~

If Nginx trusts every X-Forwarded-For, a client can claim to originate from an internal network. A header is not authenticated simply because its name starts with `X-Forwarded`.

If Nginx receives requests directly from the Internet with no trusted upstream proxy, do not configure RealIP to trust client-supplied headers. Record the actual socket address from **$remote_addr** and overwrite headers sent to the backend:

~~~nginx
location / {
    proxy_pass http://public_app;

    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Here Nginx discards any client-supplied X-Forwarded-For value by resetting it to a normalized value. The backend only needs to use the single client address determined by Nginx.

### 7.2. Nginx Behind a Trusted Load Balancer

If only the load balancer is allowed to connect to Nginx and the load balancer consistently rewrites X-Forwarded-For according to an agreed policy, you can use the HTTP RealIP module:

~~~nginx
http {
    # Declare only the addresses of genuinely trusted load balancers/proxies.
    set_real_ip_from 10.20.0.5;
    set_real_ip_from 10.20.1.0/24;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 10.20.2.10:8080;
        server_name app.internal.example;

        location / {
            proxy_pass http://public_app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
~~~

Key points:

- **set_real_ip_from** specifies which peers are allowed to supply replacement addresses.
- **real_ip_header** selects the header containing the address to use.
- **real_ip_recursive on** traverses the address chain and selects the last untrusted address after stripping declared trusted proxies.
- **$remote_addr** is replaced with the client address determined according to the trust chain.
- **$realip_remote_addr** retains the original peer address before replacement.

The HTTP RealIP module is not built by default in every Nginx Open Source binary; source builds require **--with-http_realip_module**. Check **nginx -V** if the directives are unrecognized.

Add only the CIDRs of actual proxies. Never use **set_real_ip_from 0.0.0.0/0** or an overly broad range just to "make it work".

### 7.3. Which Address Does real_ip_recursive Select?

Example header:

~~~text
X-Forwarded-For: 198.51.100.25, 10.20.1.10, 10.20.0.5
~~~

Suppose the direct socket peer is `10.20.0.5`, and proxies `10.20.0.5` and `10.20.1.10` are both in the trust list. With **real_ip_recursive on**, Nginx scans the chain from right to left through trusted addresses and selects the last untrusted address per module rules.

The address `198.51.100.25` can only be trusted as the client source if the proxy chain truly wrote the header correctly, Nginx receives traffic only from declared proxies, and those proxies prevent clients from injecting a spoofed prefix without normalization.

Do not look at an X-Forwarded-For value and assume the first address is always the real client. You must know whether each proxy appends or overwrites the header, the hop order, and the policy for stripping client-supplied values.

### 7.4. Be Careful with proxy_add_x_forwarded_for

The **$proxy_add_x_forwarded_for** variable appends **$remote_addr** to the existing X-Forwarded-For header from the request. If a public client sends a forged chain, the forged value may remain at the beginning of the chain when Nginx appends the address.

Example:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

This configuration is useful when every hop has a clear trust policy and the backend knows how to read the right part of the list. It does not sanitize incoming data on its own.

If the application only needs a normalized client IP, overwrite it with:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

If preserving the full proxy chain is required, explicitly define which proxies are trusted, which proxies overwrite or append, and which address the backend must pick. Never use an unverified header chain as the basis for authorization.

### 7.5. X-Forwarded-Proto and TLS Termination

If TLS terminates directly at Nginx, **$scheme** reflects the request scheme at Nginx and can be used to send X-Forwarded-Proto.

If TLS terminates at a CDN/load balancer and then hops to Nginx over HTTP, **$scheme** at Nginx will be `http` even though the client used HTTPS. In that case, only use X-Forwarded-Proto from the edge if:

- Nginx accepts connections only from trusted proxies.
- The proxy always overwrites client-supplied headers.
- Firewalls block direct access paths that could spoof headers.
- Nginx/application has a policy defining valid values.

Never trust X-Forwarded-Proto sent directly by Internet clients.

## 8. PROXY Protocol Also Requires a Trust Boundary

PROXY protocol transmits connection metadata at the start of a TCP stream. It can contain source/destination addresses and ports, but the header itself does not authenticate the sender.

If a listener is configured with **listen ... proxy_protocol**, every peer connecting to that listener must speak that protocol. An untrusted client could craft its own header if allowed to reach the port.

For an Nginx HTTP listener:

~~~nginx
server {
    listen 10.20.2.10:8443 proxy_protocol;

    set_real_ip_from 10.20.0.0/16;
    real_ip_header proxy_protocol;

    location / {
        proxy_pass http://public_app;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

All of the following are required simultaneously:

- The load balancer is configured to send PROXY protocol.
- Firewalls allow only legitimate load balancers to reach the listener.
- **set_real_ip_from** trusts only the addresses of direct proxies.
- The backend receives only the address normalized by Nginx.
- Do not expose a PROXY protocol listener to plain TCP/HTTP clients.

If Nginx Stream receives PROXY protocol, the Stream RealIP module and **set_real_ip_from** have their own semantics in the Stream context. Do not confuse the HTTP RealIP module with the Stream RealIP module.

## 9. Layered Access Controls

No single directive replaces all layers of defense. Each layer answers a different question.

| Layer | Mechanism | Question Answered |
| --- | --- | --- |
| Network | Firewall, security group, route, private subnet | Who can open a connection to this IP/port? |
| Listener | Bind interface, port, default server | At which address does Nginx receive traffic? |
| Virtual host | server_name, SNI, default_server | Which hostname does the request belong to? |
| Location | URI matching, internal | Which paths are handled and which are internal-only? |
| Network ACL | allow/deny | Which source addresses are permitted? |
| Authentication | Basic Auth, JWT, auth_request, mTLS | Who is the caller or do they have valid credentials? |
| Authorization | Policy in application/gateway | Which actions on which resources is the caller allowed to perform? |
| Backend network | Firewall, service identity, private bind | Who can bypass Nginx and call the backend directly? |
| Observability | Access log, error log, audit, metrics | Can we prove who accessed what and which decisions occurred? |

### 9.1. allow and deny by IP

The HTTP access module supports:

~~~nginx
location /_ops/ {
    allow 10.20.0.0/16;
    allow 192.0.2.10;
    deny all;
}
~~~

Rules are evaluated in order; the first matching rule decides whether to allow or deny. In this example, only the `10.20.0.0/16` network and host `192.0.2.10` are allowed.

Important notes:

- IPv4, IPv6, CIDR, and Unix-domain sockets can be specified.
- Rules are inherited from the enclosing configuration level if the current level defines no allow/deny directives.
- When adding a rule in a location, check rule inheritance from server/http.
- IP-based ACLs do not identify users or roles.
- IPs can change across NAT, VPNs, mobile networks, or proxies.
- If RealIP is used, ACLs evaluate the address after RealIP module processing; the trust chain must be accurate.

HTTP access module: [ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html).

### 9.2. internal location

The **internal** directive restricts a location so it can only be used for internal requests generated or internally redirected by Nginx:

~~~nginx
location /_private/ {
    internal;
    alias /srv/app/private/;
}
~~~

A client directly requesting `/_private/report.pdf` receives 404. However, Nginx can access this location via legitimate internal flows such as:

- Internal redirects from `error_page`, `index`, `try_files`, or `rewrite`.
- `X-Accel-Redirect` header from an upstream.
- Subrequests created by `auth_request`, `mirror`, or certain modules.

**internal is not a firewall and does not replace authentication.** It protects a location from direct client requests under Nginx semantics. If the backend file or directory is still served by another listener, clients can bypass this location.

### 9.3. Authentication and Authorization

HTTP Basic Authentication can protect administrative endpoints:

~~~nginx
location /_ops/ {
    auth_basic "Operations";
    auth_basic_user_file /etc/nginx/auth/ops.htpasswd;

    allow 10.20.0.0/16;
    deny all;

    proxy_pass http://admin_backend;
}
~~~

Basic Auth requires credentials but does not encrypt the request itself. Use it only over TLS. The password file must have restricted read permissions and a process for creating/revoking accounts.

You can use **auth_request** so Nginx calls an authentication service via subrequest before letting a request proceed. However, successful authentication does not mean the user is allowed to access every resource; authorization by tenant, role, and resource usually needs to be handled by the application or a policy service.

The **satisfy** directive controls combining methods like IP ACL and Basic Auth. The default is **all**: all applicable conditions must allow access. **satisfy any** permits the request if any one of the methods allows it; this setting can create bypass paths if used carelessly.

### 9.4. Mutual TLS for Internal Services

mTLS requires the client to prove possession of a certificate issued by a trusted CA:

~~~nginx
server {
    listen 10.20.0.10:8443 ssl;
    server_name api.internal.example;

    ssl_certificate     /etc/nginx/tls/internal-server.crt;
    ssl_certificate_key /etc/nginx/tls/internal-server.key;

    ssl_client_certificate /etc/nginx/ca/service-clients-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://internal_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

Here Nginx requires a client certificate and verifies the certificate chain against the configured CA. mTLS is useful for service-to-service traffic, but requires managing:

- Trusted CAs and certificate issuance purpose.
- SAN/subject or identity mapping.
- Expiration, revocation, and rotation.
- Authorization by service identity.
- TLS on the Nginx → backend hop if the next hop needs protection.

A valid client certificate proves the client holds a credential issued by a trusted CA; it does not by itself prove the client is authorized to call every API or manipulate all data.

## 10. Protecting Admin, Health, and Metrics Endpoints

### 10.1. Admin Endpoints

Admin endpoints should have independent layers of defense:

1. Bind only on a private/management interface or route through an admin gateway.
2. Firewall allowing only VPN/bastion/management subnets.
3. Strong authentication; prefer an identity provider or mTLS where appropriate.
4. Authorization by role and operation.
5. Audit logging for state-changing actions.
6. Never expose debug consoles, file browsers, profilers, or config dumps publicly.
7. Maintain break-glass and credential revocation procedures.

Do not leave admin pages protected solely by an obscure URL or an unmaintained IP allowlist.

### 10.2. Health Checks

Health endpoints may be polled frequently by load balancers/orchestrators. Clearly separate:

- **Liveness:** Is the process alive and able to continue running?
- **Readiness:** Can the instance accept business traffic?
- **Dependency health:** Are dependent databases/queues/services functioning?

A readiness endpoint may need to check dependencies, yet should not return sensitive data. Return only minimal status such as healthy/unhealthy or the required status code.

Example:

~~~nginx
location = /healthz {
    allow 10.20.0.0/16;
    deny all;

    proxy_pass http://app_backend/healthz;
    proxy_set_header Host $host;
}
~~~

If the load balancer connects through an intermediate proxy, the ACL must use the peer address or a client address normalized via the trust chain. Do not infer source IPs from client-supplied headers.

### 10.3. Metrics and Nginx Status

Status/metrics endpoints can reveal connection counts, requests, upstreams, or worker states. Bind them on a private interface or restrict monitoring sources.

Example with stub_status:

~~~nginx
server {
    listen 10.20.0.10:8082;

    location = /nginx_status {
        stub_status;
        allow 10.20.5.0/24;
        deny all;
    }
}
~~~

The `stub_status` directive requires the corresponding module to be built or loaded; verify with `nginx -V` and the module configuration of the package in use before deploying.

Do not expose status endpoints publicly without an explicit requirement. Metrics can disclose upstream names, load, traffic patterns, and system health.

## 11. Backends Must Be Protected Against Direct Calls

Nginx can enforce TLS, auth, ACLs, and rate limits, but these layers become ineffective if clients can call the backend directly.

A target topology to aim for:

~~~text
Internet
   |
   v
Public firewall / Load balancer
   |
   v
Nginx ingress
   |
   +----> Public application network
   |
   +----> Internal service network
                 |
                 +----> Database
                 +----> Queue
                 +----> Internal API

VPN / Bastion
   |
   v
Management listener
   |
   +----> Admin service
~~~

### 11.1. Backend Ingress Rules

- Backends open ports only to Nginx or specific service callers.
- Databases accept connections only from the application tier that needs them.
- Never publish databases, Redis, admin ports, or debug ports to the public.
- Use service networks/NetworkPolicies or workload-scoped firewalls.
- If a backend needs to authenticate Nginx, use mTLS or service credentials; do not rely solely on source IP.
- If there are multiple Nginx nodes, update allowlists from a managed inventory.
- Check IPv6, node ports, host ports, and secondary ingresses.

### 11.2. Containers and Kubernetes

In Docker or container platforms:

- Do not publish ports if the service does not need host/public access.
- Separate the public ingress network from private application networks.
- Use network policies or firewalls to restrict pod/service callers.
- Do not treat every container on the same bridge network as trusted.
- Protect the Docker socket, orchestrator API, and control plane.
- Review Service types, NodePort, LoadBalancer, and ingress routes that might expose endpoints.
- Binding `127.0.0.1` inside a container restricts only to that container's network namespace.

## 12. Threat Scenarios: Common Trust Boundary Mistakes

| Scenario | Risk | Expected Control |
| --- | --- | --- |
| Nginx origin still accepts direct Internet outside CDN | Bypasses WAF/rate limit/edge policy | Origin firewall accepts edge only; verify IPv4 and IPv6 |
| Client sends forged X-Forwarded-For | Logs, ACLs, rate limits, or app trust wrong IP | Trust only declared direct proxies; normalize headers |
| Nginx uses overly broad set_real_ip_from | Clients in that range can spoof client IP | Trust narrow CIDRs, managed via inventory |
| Default vhost serves internal app | Unknown Host/direct IP reaches wrong app | Dedicated default_server, reject unmatched Host |
| Admin path on same public listener | Admin endpoint probed and attacked from Internet | Separate listener/private gateway, ACL, and auth |
| Public health/metrics endpoints | Exposes topology, versions, dependency state | Private bind, source ACL, minimal response |
| Backend has separate public listener | Clients bypass Nginx and auth/ACLs | Firewall, private bind, mTLS/service identity |
| Private IP used but route/NAT exposes publicly | Confusing private addressing with privacy | Audit routes, NAT, LB, firewall, and port mappings |
| PROXY protocol accepted from arbitrary sources | Source address spoofing in metadata | Network ACL and set_real_ip_from |
| Basic Auth over unencrypted HTTP | Credentials can be eavesdropped | Enforce TLS, manage credentials |
| CORS treated as access control | Non-browser clients still call endpoints | Authentication, authorization, and network policy |
| IP allow/deny alone used for user data | NAT/VPN/proxies mean IP does not represent user | User/service authentication and authorization |
| Admin hostname only hidden in DNS | Anyone knowing IP/Host can still access | Real listener/firewall/auth controls |

### 12.1. CORS Is Not a Network Boundary

CORS is a browser mechanism controlling whether JavaScript from one origin may read responses from another origin. It does not stop curl, native apps, other servers, or attackers crafting HTTP requests. Never use CORS instead of authentication, authorization, firewalls, or ACLs.

### 12.2. Hiding Information Is Not Access Control

Changing ports, renaming paths, hiding hostnames, or disabling `server_tokens` may reduce some signals, yet does not prove an endpoint is protected. Access controls must be verified by testing from both permitted and unauthorized sources.

## 13. Logging and Evidence of Access Decisions

To investigate access boundaries, logs must distinguish:

- Direct socket peer.
- Client address after RealIP if trusted proxies are used.
- Host and URI.
- Resulting HTTP status.
- Virtual host/location or request ID.
- Selected upstream and upstream timing.
- TLS protocol/SNI/client certificate status if needed.
- ACL/auth decisions at observable layers.

Example HTTP log:

~~~nginx
http {
    log_format access_boundary
        '$time_iso8601 '
        'peer=$realip_remote_addr '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'request_id=$request_id '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time';

    access_log /var/log/nginx/access-boundary.log access_boundary;
}
~~~

When RealIP is not used, **$remote_addr** is the peer socket address and **$realip_remote_addr** may not carry useful value. When RealIP is used, logging both distinguishes the normalized client address from the original proxy peer.

Never log Authorization tokens, session cookies, passwords, private keys, or sensitive request body data. Logs also require appropriate retention, access controls, integrity, and time synchronization.

### 13.1. Observing Across Multiple Layers

A single Nginx access log line is not enough to prove the entire path is secure. Cross-check:

- Firewall/security group flow logs.
- Load balancer access logs.
- Nginx access/error logs.
- Application authentication/audit logs.
- Backend network logs.
- DNS and certificate inventory.
- Metrics on listeners, connections, and error rates.

When investigating unauthorized access, determine which listener the request entered, which Host/SNI was selected, whether RealIP rewrote the address, which location processed it, and which backend received the request.

## 14. Lab: Distinguishing Default Vhost, Public Listener, and Internal Location

This lab runs on loopback so learners can verify routing and semantics without exposing services to the network. It does not fully simulate firewalls between multiple machines. In real deployments, replace loopback with an assigned private interface and test from a host outside the trusted zone.

### 14.1. Create Directories

~~~bash
mkdir -p /tmp/nginx-access-lab/conf
mkdir -p /tmp/nginx-access-lab/private
mkdir -p /tmp/nginx-access-lab/logs
printf 'private report for internal redirect\n' > /tmp/nginx-access-lab/private/report.txt
~~~

### 14.2. Create an Upstream Emitting X-Accel-Redirect

Create **server.js**:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url === "/download/report") {
    res.writeHead(200, {
      "X-Accel-Redirect": "/_private/report.txt"
    });
    res.end();
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not found\n");
});

server.listen(18082, "127.0.0.1", () => {
  console.log("private-file app on 127.0.0.1:18082");
});
~~~

Run:

~~~bash
node server.js
~~~

The upstream merely instructs Nginx to internally redirect to the private file. Nginx will serve the file through the internal location.

### 14.3. Lab Nginx Configuration

Create **/tmp/nginx-access-lab/conf/nginx.conf** with the following complete content:

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log notice;

events {
    worker_connections 512;
}

http {
    upstream access_lab_app {
        server 127.0.0.1:18082;
    }

    # Default server: unmatched Host connections are closed.
    server {
        listen 127.0.0.1:18080 default_server;
        server_name _;
        return 444;
    }

    # Public virtual host.
    server {
        listen 127.0.0.1:18080;
        server_name public.lab.test;

        access_log /tmp/nginx-access-lab/logs/public.log;

        location = / {
            default_type text/plain;
            return 200 "public endpoint\n";
        }

        location /download/ {
            proxy_pass http://access_lab_app;
        }

        # Private files are accessible only via internal redirect.
        location /_private/ {
            internal;
            alias /tmp/nginx-access-lab/private/;
        }
    }

    # Admin listener bound only to loopback in the lab environment.
    server {
        listen 127.0.0.1:18081;
        server_name admin.lab.test;

        allow 127.0.0.1;
        deny all;

        location = / {
            default_type text/plain;
            return 200 "admin endpoint on loopback\n";
        }
    }
}
~~~

This is a complete configuration file for the lab instance. If placing server/upstream blocks into a file included by another configuration, place them inside the existing `http` context and do not nest another `http` block. Do not use this lab configuration in production; it does not set up TLS, authentication, or real firewalls.

### 14.4. Validate Configuration and Start

~~~bash
nginx -p /tmp/nginx-access-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-access-lab/ -c conf/nginx.conf
ss -lntp
~~~

Verify that lab Nginx listens only on `127.0.0.1:18080` and `127.0.0.1:18081`; the Node app listens on `127.0.0.1:18082`.

### 14.5. Valid Host vs. Invalid Host

Call the valid virtual host:

~~~bash
curl -i -H 'Host: public.lab.test' http://127.0.0.1:18080/
~~~

Expect HTTP 200 and body **public endpoint**.

Call an unknown Host:

~~~bash
curl -i -H 'Host: unknown.lab.test' http://127.0.0.1:18080/
~~~

Expect Nginx to close the connection per the default server's 444 behavior. The client may report an empty reply because 444 is not a normal HTTP status response.

This proves the default server acts as the fallback for the listener when no server name matches.

### 14.6. Direct Access to Internal Location

Call directly:

~~~bash
curl -i -H 'Host: public.lab.test' http://127.0.0.1:18080/_private/report.txt
~~~

Expect 404 because the location has the **internal** directive.

Call through the upstream-authorized endpoint:

~~~bash
curl -i -H 'Host: public.lab.test' http://127.0.0.1:18080/download/report
~~~

Expect Nginx to process the `X-Accel-Redirect` header, internally redirect to `/_private/report.txt`, and return the file content. This is an internal redirect flow; clients do not have permission to call the private location directly.

### 14.7. Test the Admin Listener

Call from the same lab machine:

~~~bash
curl -i -H 'Host: admin.lab.test' http://127.0.0.1:18081/
~~~

Expect HTTP 200. Because the listener binds only to loopback, other hosts cannot connect directly to this port over normal network interfaces.

To verify a real boundary, test from another machine on the network and confirm a connection cannot be opened. In production, replace loopback with a management/private interface address, restrict via firewall/VPN/bastion, and enable strong authentication. The `127.0.0.1` ACL in the lab does not represent a production policy.

### 14.8. Inspect Logs and Verify Listeners

~~~bash
cat /tmp/nginx-access-lab/logs/public.log
ss -lntp
~~~

Cross-check:

- Valid Host routed to the public server.
- Unknown Host hit the default server.
- Direct request to the internal location returned 404.
- Upstream request via `X-Accel-Redirect` was served internally.
- Admin listener bound only to loopback.

### 14.9. Cleanup

~~~bash
nginx -p /tmp/nginx-access-lab/ -c conf/nginx.conf -s quit
~~~

After confirming lab Nginx has stopped:

- Stop the Node.js server.
- Delete `/tmp/nginx-access-lab` per environment policy.
- Verify no listeners remain on 18080, 18081, or 18082.
- Do not send stop commands to production Nginx.

## 15. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Unknown Host reaches wrong app | Default server serves an app or lacks explicit `default_server` | Check `listen default_server`, `server_name`, and curl with fake Host |
| Direct IP access still shows website | Default virtual host returns website or IP route remains public | Test IP Host/fake Host and check default server |
| Admin path reachable from Internet | Admin shares public listener or incorrect ACL | Check listeners, firewall, server/location, and logs |
| Admin hostname is private yet still public | DNS is not access control; listener still routes publicly | Test from external network, check public IP/LB/NAT |
| Nginx logs load balancer IP as client IP | RealIP not configured or peer not in trust list | Check `$remote_addr`, `$realip_remote_addr`, and `set_real_ip_from` |
| Client spoofs X-Forwarded-For and is trusted | Overly broad trust list or origin allows direct access | Check socket peer, firewall, and header overwrite at edge |
| Backend receives multiple untrusted XFF addresses | `proxy_add_x_forwarded_for` preserves client-sent chain | Normalize header at trust boundary and standardize parser |
| RealIP directive reported unknown | Missing `http_realip` module or different binary | Check `nginx -V` and packages/modules |
| All clients blocked by ACL | Nginx sees proxy/NAT IP instead of expected IP, or wrong CIDR | Check actual peer, RealIP, and `allow`/`deny` order |
| Internal users blocked behind VPN | VPN egress IP missing from allowlist or NAT changes source | Check source IP at Nginx and VPN routing |
| Internal URL returns 404 when called from app | Request does not go through valid internal redirect flow or wrong URI | Check `X-Accel-Redirect`, `alias`, and internal location |
| Internal files still exposed | Another listener/path serves files directly or public backend | Check other `root`/`alias`, static servers, backend, and filesystem permissions |
| Health check fails while website works | ACL denies LB, wrong path/Host, or failing health dependency | Check LB source, health route, and application logs |
| Nginx fails to bind private IP | IP does not exist in namespace or wrong interface | Check `ip addr`, container network, and error logs |
| IPv4 restricted but IPv6 still public | IPv6 listener/firewall has different policy | Check `ss`, `ip6tables`/`nftables`, and IPv6 security groups |
| Backend still directly callable | Public backend port or overly broad network policy | Scan listeners, firewalls, and service exposure |
| mTLS from valid service fails | Wrong CA, chain, expiry, SAN, or trust store | Check client certificate and TLS error logs |
| Valid certificate grants overly broad access | TLS authentication lacks per-resource authorization | Check user/service policy and routes |

### 15.1. Endpoint Verification Workflow

1. Determine which addresses DNS returns from public and private networks.
2. Check which interface/port listeners bind to.
3. Check firewalls, security groups, NAT, load balancers, and container port mappings.
4. Send requests with valid Host/SNI, unknown Host/SNI, and direct IP.
5. Verify default virtual server and location matching.
6. Identify socket peer and client address after RealIP.
7. Test `allow`/`deny`, authentication, mTLS, and authorization.
8. Attempt to call the backend directly from an unauthorized source.
9. Correlate edge, Nginx, application, and firewall logs.
10. Repeat from IPv4, IPv6, VPN, internal networks, and an external network.

## 16. Access Surface Design Checklist

### Inventory and Classification

1. List all hostnames, ports, listeners, paths, and protocols.
2. Classify public, internal, admin, health, metrics, and management endpoints.
3. Record owner, caller, data, actions, and authentication requirements.
4. Diagram the flow from client through edge, Nginx, to backend.
5. Identify where TLS terminates and where identity is authenticated.

### Network and Listeners

6. Bind public listeners to the required interfaces/ports.
7. Bind internal/admin listeners to private/management interfaces.
8. Audit IPv4, IPv6, NAT, port forwarding, and container published ports.
9. Block direct access to backends that do not need public exposure.
10. Allow only edge/load balancer access to the origin if the architecture requires it.
11. Separate the management plane from the public data plane.

### Trust and Identity

12. Identify direct peers at every hop.
13. Trust X-Forwarded-For/Forwarded only from managed proxies.
14. Use `set_real_ip_from` with accurate CIDRs.
15. Normalize forwarded headers before sending to backends.
16. Accept PROXY protocol only from trusted senders.
17. Use TLS/mTLS when service authentication or hop protection is required.
18. Never treat Host, private IP, CORS, or obscure URLs as identity.

### Nginx Policy

19. Configure a dedicated `default_server` for each listener/address/port.
20. Test unexpected Host and SNI values.
21. Use `allow`/`deny` for appropriate network ACLs.
22. Use `internal` for locations intended solely for internal redirects.
23. Protect admin interfaces with network restrictions and strong authentication.
24. Restrict health/metrics by source and return minimal data.
25. Enforce authorization in the application/gateway by user, role, and resource.

### Verification and Operations

26. Run `nginx -t` before reloading.
27. Inspect listeners with `ss` and routes/interfaces with OS tools.
28. Test from permitted and denied sources.
29. Test valid Host/SNI, invalid Host/SNI, and direct IP access.
30. Test the backend directly to uncover bypass paths.
31. Log the original peer and normalized client address.
32. Never log credentials/tokens/cookies.
33. Track changes to CIDRs, certificates, DNS, LBs, and network policies.
34. Maintain procedures to revoke access and roll back listeners.

~~~mermaid
flowchart TD
    A["A new endpoint"] --> B["Classify: public / internal / admin / health"]
    B --> C["Identify callers and data"]
    C --> D["Map network path and trust boundaries"]
    D --> E["Select listener/interface/firewall"]
    E --> F["Select Host/SNI and default server"]
    F --> G["Select ACL + authentication + authorization"]
    G --> H["Normalize forwarded identity"]
    H --> I["Restrict path to backend"]
    I --> J["Test from allowed and disallowed sources"]
    J --> K{"Bypass or spoofing possible?"}
    K -->|"Yes"| D
    K -->|"No"| L["Log, monitor, and operate"]
~~~

## 17. Self-Check Questions

**Question 1.** What factors determine the public surface of a service?

**Question 2.** Why does a hostname containing `internal` not prove an endpoint is private?

**Question 3.** Distinguish between a public website, internal API, admin endpoint, and health endpoint.

**Question 4.** Where do trust boundaries appear in the CDN → load balancer → Nginx → backend chain?

**Question 5.** Why does a private IP not by itself guarantee a service is unreachable from the Internet?

**Question 6.** How does `listen 127.0.0.1` differ from `listen 0.0.0.0`?

**Question 7.** Why does binding `127.0.0.1` inside a container limit access only to that container's network namespace?

**Question 8.** Is `default_server` a property of `listen` or `server_name`?

**Question 9.** Does `server_name _` have a special meaning to catch every hostname?

**Question 10.** How do SNI and HTTP Host differ?

**Question 11.** Why should X-Forwarded-For not be trusted from Internet clients?

**Question 12.** What does `set_real_ip_from` do?

**Question 13.** Which address does `real_ip_recursive on` pick in a proxy chain?

**Question 14.** Why does `proxy_add_x_forwarded_for` not automatically sanitize client-supplied headers?

**Question 15.** When TLS terminates at a load balancer, why can `$scheme` at Nginx be `http`?

**Question 16.** Does PROXY protocol authenticate the sender?

**Question 17.** How do IP-based `allow`/`deny` differ from authentication and authorization?

**Question 18.** How does an `internal` location protect content and what are its limitations?

**Question 19.** What risk can `satisfy any` introduce when combining IP ACLs and Basic Auth?

**Question 20.** What does mTLS verify and what does it not decide by itself?

**Question 21.** Why should health/metrics endpoints be restricted by source?

**Question 22.** Why does CORS not replace authentication?

**Question 23.** How can you check whether a backend can be called directly to bypass Nginx?

**Question 24.** When Nginx logs the load balancer's address instead of the client's, what should be checked?

### Reference Answers

1. Reachable addresses/ports, routes, listeners, NAT/LB, firewalls, and endpoints actually accessible from outside.
2. A DNS name is just a name; listeners, routing, and firewalls determine actual reachability.
3. Public is for external users; internal is for authorized workloads; admin is for management identities; health is for LB/orchestrators.
4. At every proxy hop, TLS termination, network boundary, metadata forwarding, and service-to-service connection.
5. Because a private service can still be NATed, published through an LB/ingress, or routed from a public interface.
6. `127.0.0.1` accepts loopback only within the namespace; `0.0.0.0` accepts on all matching IPv4 interfaces.
7. Each container has its own network namespace, so its loopback is not the loopback of the host or other containers.
8. `default_server` is an attribute of the `listen` directive for an address/port.
9. No. The underscore is merely a server name; `default_server` designates the default server.
10. SNI is in the TLS ClientHello; Host is in the HTTP request after the TLS handshake.
11. Clients can craft headers to spoof addresses, corrupting logs, ACLs, rate limits, or application policies.
12. Declares peers trusted to supply replacement addresses to the RealIP module.
13. With `recursive on`, Nginx strips trusted proxies from right to left and selects the last untrusted address in the chain.
14. It appends `remote_addr` to the existing header, so client-supplied spoofed values can remain at the start of the chain.
15. Because Nginx receives an HTTP hop after the LB has decrypted TLS; the scheme of the direct connection to Nginx is `http`.
16. No. Metadata headers have no built-in sender authentication; network trust and sender allowlists are required.
17. ACLs allow/block by network address; authentication verifies identity; authorization decides what that identity may do.
18. Direct client calls to the location return 404; valid internal redirects can access it. It does not replace firewalls or protect other access paths.
19. If either condition suffices, a client can pass via ACL or credentials even when the other condition is not met.
20. mTLS verifies the client possesses a certificate issued by a trusted CA; authorization by role/resource still requires separate policy.
21. Because they can reveal topology, versions, dependencies, and operational state.
22. CORS primarily restricts browsers from reading cross-origin responses; non-browser clients can still send requests.
23. Inspect listeners, firewalls, NAT, container port publishing, and attempt connecting to the backend from an unauthorized network.
24. Check the RealIP module, trusted proxy CIDRs, `real_ip_header`, `real_ip_recursive`, socket peer, and firewalls.

## 18. References

- [Nginx HTTP RealIP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`, and original peer address.
- [Nginx HTTP access module](https://nginx.org/en/docs/http/ngx_http_access_module.html) — `allow`/`deny`, rule ordering, and inheritance.
- [Nginx server names](https://nginx.org/en/docs/http/server_names.html) — virtual server selection, `default_server`, Host, and SNI.
- [Nginx HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `internal` locations and internal redirect flows.
- [Nginx HTTP SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) — TLS listeners, client certificates, and `ssl_reject_handshake`.
- [Nginx HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_set_header` and `X-Forwarded-For`.
- [Nginx Stream RealIP module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html) — trust boundaries for PROXY protocol in Stream.
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) — private IPv4 addresses.
- [RFC 7239](https://www.rfc-editor.org/rfc/rfc7239) — Forwarded HTTP extension.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — reference for application authentication, authorization, and access control requirements.

**Conclusion:** Define access surfaces by actual network paths, listeners, hostnames, callers, and the data an endpoint handles. Separate public, internal, and management surfaces via network paths and listeners; use a default server to handle unexpected Host/SNI values; trust forwarded headers or PROXY protocol only from authenticated proxies at network boundaries; protect backends from direct access paths. ACLs, authentication, authorization, mTLS, and internal locations address different layers, so combine them in their proper roles and verify from both permitted and disallowed sources.
