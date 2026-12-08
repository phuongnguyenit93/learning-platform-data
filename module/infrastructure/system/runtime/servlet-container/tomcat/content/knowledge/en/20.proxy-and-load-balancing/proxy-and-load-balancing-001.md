# Reverse Proxy Architecture in Front of Tomcat

In a production Java web system, **Apache Tomcat** typically does not receive HTTPS connections directly from the Internet. Instead, clients connect to a **reverse proxy** (Nginx, Apache httpd, HAProxy, a load balancer, or an ingress), which then forwards requests to one or more Tomcat instances running Servlet/WAR applications.

A reverse proxy does more than simply "forward URLs." It can handle **TLS termination, routing by hostname and path, load balancing, connection limits, timeout handling, access control, forwarding client metadata, and protecting the backend**. Conversely, Tomcat is responsible for the Servlet container, request processing, sessions, application authentication/authorization, classloaders, resources, and lifecycle.

This lesson belongs to the **Proxy and Load Balancing** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. The goal is to understand each hop of a connection properly, know how to configure a proxy in front of Tomcat, control the trust boundary of forwarded headers, recognize impacts on URLs/sessions, and troubleshoot issues in production deployments.

## 1. What is a reverse proxy?

A **reverse proxy** is a component that receives requests on behalf of one or more backend application servers. Clients typically see only the public domain name and port of the proxy, without needing to know which machine Tomcat runs on or how many instances exist.

~~~mermaid
flowchart LR
    U["Browser / API client"]
    P["Reverse proxy / LB<br/>HTTPS 443"]
    T1["Tomcat A<br/>HTTP 8080"]
    T2["Tomcat B<br/>HTTP 8080"]
    A1["Orders WAR<br/>/orders"]
    A2["Orders WAR<br/>/orders"]

    U -->|"HTTPS"| P
    P -->|"Internal HTTP"| T1
    P -->|"Internal HTTP"| T2
    T1 --> A1
    T2 --> A2
~~~

Distinctions:

| Component | Role |
|---|---|
| Forward proxy | Acts on behalf of clients going outbound; typically configured by the client or corporate network |
| Reverse proxy | Acts on behalf of backend servers; clients connect to the frontend hostname |
| Load balancer | Distributes traffic across multiple backends; may be integrated into a reverse proxy |
| API gateway | A reverse proxy with additional capabilities such as policy, authentication, quota, and API lifecycle |
| Tomcat | A Servlet container running Java web applications, not intended by default as an Internet-facing edge reverse proxy |

A reverse proxy can forward to just a single Tomcat instance. When multiple backends exist, it also distributes load and can perform failover.

### 1.1. Why place a proxy in front of Tomcat?

Common benefits:

- Use a single public HTTPS port for multiple applications/hostnames.
- Manage certificates and TLS policies in one place.
- Route requests to different Tomcat instances.
- Balance load and stop sending traffic to unhealthy nodes.
- Support rolling deployments and per-node maintenance.
- Enforce request size limits, connection rates, or request rates per policy.
- Keep Tomcat backends on a private network, reducing Internet exposure.
- Write access logs and correlation IDs at the frontend boundary.

However, a proxy **does not automatically** make an application secure or highly available. If there is only a single proxy, that proxy itself can become a single point of failure; if Tomcat instances use local sessions while the LB is not session-aware, users can still lose state.

## 2. Multi-hop request flow

For example, a user calls:

~~~text
https://shop.example.com/orders/api/items?status=open
~~~

Model:

~~~text
Client
  |
  | TLS to shop.example.com:443
  v
Reverse proxy (192.0.2.20:443)
  |
  | HTTP to 10.0.1.21:8080
  v
Tomcat Connector
  |
  | Engine -> Host -> Context /orders
  v
OrderServlet / Filter -> service -> database
~~~

In a TLS termination at proxy model:

1. The client resolves **shop.example.com** via DNS.
2. The client verifies the proxy's TLS certificate for that hostname.
3. The proxy receives the HTTP request after decrypting TLS.
4. The proxy determines the upstream based on hostname, path, or rules.
5. The proxy opens or reuses a connection to the Tomcat backend.
6. Tomcat accepts the HTTP request and routes it to the Context/Servlet.
7. The response travels back through the proxy so the client receives it over the HTTPS connection.

### 2.1. Two separate connections

It is important to distinguish:

- **Client → proxy:** public HTTPS connection, which may use HTTP/2 or HTTP/3 depending on the frontend.
- **Proxy → Tomcat:** a separate connection, typically HTTP/1.1 over an internal network; it can also be HTTPS if end-to-end encryption is required.

TLS terminated at the proxy **does not automatically extend** to the backend. If the backend runs plain HTTP, data on the internal hop is not protected by TLS; you must evaluate the trust level of the internal network, compliance requirements, and lateral access risks.

### 2.2. Return responses and proxy modifications

A proxy can modify headers, buffer responses, compress content, adjust timeouts, or handle upstream errors. This can affect the application:

- Redirect URLs generated by Tomcat have the wrong scheme/host.
- Session cookies lack the Secure flag.
- WebSocket Upgrade fails.
- Server-Sent Events suffer from buffering.
- Large uploads are rejected at the proxy before reaching the Servlet.
- The proxy returns 502/504 while Tomcat writes no access log entry for the request at all.

Therefore, when debugging, you need to observe **both the proxy and Tomcat**.

## 3. Common deployment architectures

### 3.1. Proxy and Tomcat on the same host

~~~text
Internet -> Nginx 443 -> 127.0.0.1:8080 Tomcat
~~~

Advantages: simple; the backend can listen only on loopback and avoid opening port 8080 to the network.

Limitations: the proxy and Tomcat share CPU, RAM, filesystem, and the host failure domain. You do not achieve high availability simply by adding Nginx on the same machine.

### 3.2. Proxy and multiple Tomcat instances on different hosts

~~~text
Internet
   |
   v
Load Balancer / Nginx 443
   |                  |
   v                  v
10.0.1.21:8080     10.0.1.22:8080
Tomcat A           Tomcat B
~~~

Additional requirements:

- Firewall or security groups allowing only the proxy to reach the backend.
- Health/readiness checks.
- Session strategy when clients switch nodes.
- Consistent artifact and configuration deployment across nodes.
- Mechanisms for draining, rollback, and log collection.

### 3.3. Proxy TLS → Tomcat TLS

~~~text
Client --HTTPS--> Edge proxy --HTTPS--> Tomcat
~~~

This model fits when the backend hop requires TLS. The proxy must **verify** the backend certificate rather than merely encrypting without checking server identity.

mTLS between the proxy and Tomcat can be used when the infrastructure requires mutual authentication, though it requires separate certificate lifecycle management, truststores, and identity mapping.

### 3.4. Multi-proxy/CDN chains

~~~text
Browser -> CDN/WAF -> Ingress -> Internal LB -> Tomcat
~~~

When multiple hops exist, client IP and HTTPS scheme metadata require a clear **trust chain** policy. You cannot blindly trust an `X-Forwarded-For` header that any client can forge.

## 4. Separating responsibilities between the proxy and Tomcat

| Function | Typically at the proxy | Typically at Tomcat/application |
|---|---|---|
| Public HTTPS certificates | Yes | Only needed if TLS goes to backend or Tomcat receives HTTPS directly |
| Upstream selection by hostname/path | Yes | Tomcat still selects its own Host/Context |
| Load balancing | Yes | Tomcat manages sessions and application lifecycle |
| Edge body/rate limiting | Yes | Additional application-level validation and limits are still needed |
| Client IP and forwarded scheme | Sends controlled metadata | Accepts metadata only from trusted proxies |
| Authentication | Possible at gateway | Application must still enforce business authorization |
| Servlet mapping / Context | No | Yes |
| JNDI / datasource | No | Yes |
| Graceful shutdown | Drain traffic | Stop accepting requests, finish tasks, and release resources |
| Access logs | Records edge perspective | Records processing time, errors, and internal routes |

Do not offload data authorization completely to the proxy. A proxy usually does not know whether a user is permitted to read another tenant's orders.

## 5. Configuring the Tomcat backend for a proxy

With a proxy on the same host, the Connector can bind to loopback:

~~~xml
<Service name="Catalina">
    <Connector
        address="127.0.0.1"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000" />
    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps"
              unpackWARs="true" autoDeploy="false" />
    </Engine>
</Service>
~~~

This is an illustrative structural snippet, not a complete `server.xml` for every Tomcat version.

When the proxy resides on another machine, Tomcat must listen on an internal address reachable by the proxy, such as **10.0.1.21:8080**. Restrict access paths using firewalls/security groups and network segmentation.

**Do not expose port 8080 to the Internet** just because the proxy is configured to use that port. If the backend is directly exposed, attackers can bypass rate limits, HTTP method restrictions, or authentication enforced at the proxy.

### 5.1. HTTP Connector vs. AJP Connector

Between the proxy and Tomcat, you can use HTTP or AJP:

- **HTTP/1.1:** broadly compatible, easy to test with curl, and easy to observe.
- **AJP:** a specialized integration protocol, commonly seen with Apache httpd/`mod_jk` or `mod_proxy_ajp`.

With AJP, configure it appropriately for your Tomcat version (including requiring a `secret` where applicable), never expose the AJP port to untrusted networks, and restrict the list of upstream proxies allowed to connect.

**You do not need AJP just to put Nginx in front of Tomcat.** In many modern systems, an HTTP upstream is the simpler choice.

### 5.2. The backend does not automatically know the public URL

The Connector receiving the HTTP request may see:

~~~text
scheme=http
serverPort=8080
remoteAddr=10.0.1.10   (proxy)
~~~

Whereas the client is using:

~~~text
scheme=https
serverPort=443
remoteAddr=client address
~~~

If Tomcat generates a redirect or the application calls `request.getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()`, or `getRemoteAddr()`, those backend values may not match the public URL unless proxy metadata is properly configured.

## 6. Minimal Nginx reverse proxy configuration

Assume:

- Public URL: **https://shop.example.com/orders/**.
- Nginx and Tomcat are on the same machine.
- Tomcat runs at **127.0.0.1:8080**.
- The **orders.war** deploys Context **/orders**.

Nginx example:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop-private.key;

    location /orders/ {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;
        proxy_set_header Host $host;

        # Public edge: overwrite forwarded headers sent by the client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }
}
~~~

This is a learning configuration and does not include the full TLS policy, port 80 redirect, HSTS, rate limits, client body size, access log format, or default policy for unknown hostnames. Those elements must be designed for the real system.

### 6.1. Why does `proxy_pass` have no trailing slash?

In the example:

~~~nginx
location /orders/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

No URI is provided after the upstream, so Nginx forwards the request URI according to the `proxy_pass` rule without URI replacement. For example, the path **/orders/api/items** is preserved so Tomcat routes it to Context **/orders**.

If you write:

~~~nginx
location /orders/ {
    proxy_pass http://127.0.0.1:8080/;
}
~~~

Nginx can replace the prefix matching the location with **/** according to the `proxy_pass`-with-URI rule, causing the backend to receive **/api/items** instead of **/orders/api/items**. The usual result is HTTP 404 if Tomcat only has Context `/orders`.

The trailing slash on `proxy_pass` **is not a cosmetic detail**; you must understand the path rewrite rules.

### 6.2. Testing `/orders` and `/orders/` separately

Location **/orders/** does not necessarily handle **/orders** the same way. Some proxy configurations automatically issue a redirect adding a trailing slash, and HTTP clients may handle redirects differently for non-GET requests.

You should test all of:

~~~text
GET /orders
GET /orders/
GET /orders/api/items
POST /orders/api/items
~~~

Design rewrites/redirects to fit your API contract, avoiding unintended POST-to-GET conversions during redirects.

### 6.3. What is the Host header used for?

~~~nginx
proxy_set_header Host $host;
~~~

`Host` helps Tomcat select the virtual Host and helps the application generate URLs with the correct public domain. If the application uses a non-default public port, define how the port and hostname are passed via appropriate forwarded headers.

Do not allow an arbitrary `Host` header to cause the application to generate password-reset links, redirects, or absolute URLs using an attacker-supplied domain. The proxy should validate and restrict the public hostnames it serves.

## 7. Forwarded headers: correctness and trust boundaries

Common headers:

| Header | Information |
|---|---|
| X-Forwarded-For | Chain of client/proxy addresses by convention |
| X-Forwarded-Proto | External scheme, e.g., https |
| X-Forwarded-Host | External hostname |
| X-Forwarded-Port | Public port |
| X-Real-IP | Client address recorded by a proxy |
| Forwarded | Standard RFC 7239 header with its own syntax, e.g., for/proto/host |

Not every client or Tomcat version automatically uses all of the headers above. The trusted components must be configured correctly.

### 7.1. Why not trust `X-Forwarded-For` directly?

A client can send on its own:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
~~~

If the application trusts those values without verifying their source, an attacker can spoof an internal IP, deceive rate-limit/allowlist logic, or trick the application into treating the request as HTTPS.

The **right approach** is to trust only headers set by a trusted proxy and ensure clients cannot reach the backend directly.

### 7.2. Public edge policy

For an Nginx instance truly standing at the Internet edge with no proxy in front of it, you can **overwrite** `X-Forwarded-For` with the address Nginx sees:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Port $server_port;
~~~

This is a conservative example: it does not append to an `X-Forwarded-For` chain supplied by the client.

In multi-hop architectures such as CDN → Nginx → Tomcat, `$remote_addr` may be the CDN's IP. To preserve the real client IP, Nginx must be configured with a list of trusted proxies/CDNs, process headers according to explicit rules, and strip data clients could spoof.

**Do not blindly copy `proxy_add_x_forwarded_for`** before deciding trust boundaries and header provenance at each hop. Appending to a chain from an Internet client can preserve forged values sent by an attacker.

## 8. `RemoteIpValve` in Tomcat

Tomcat provides **RemoteIpValve** to adjust request attributes based on proxy headers **when the request originates from a trusted proxy**.

Example Context/Host/Engine Valve (place in the right location according to your architecture):

~~~xml
<Valve
    className="org.apache.catalina.valves.RemoteIpValve"
    remoteIpHeader="x-forwarded-for"
    protocolHeader="x-forwarded-proto"
    protocolHeaderHttpsValue="https"
    hostHeader="x-forwarded-host"
    portHeader="x-forwarded-port"
    internalProxies="10\.0\.1\.10" />
~~~

Assume the proxy has internal IP **10.0.1.10** and is the direct hop to Tomcat. The **internalProxies** pattern represents source addresses trusted by Tomcat according to the Valve's rules.

Properties that can be adjusted on the request:

- **request.getRemoteAddr()**: reflects the client IP consistent with the forwarded chain policy.
- **request.getScheme()**: `https` when the proxy indicates the frontend connection is HTTPS and the request is trusted.
- **request.isSecure()**: marked accordingly when validly configured.
- **request.getServerName() / getServerPort()**: can reflect the public host/port from accepted headers.

### 8.1. Rules for `internalProxies`/`trustedProxies`

- List only the exact trusted proxy addresses.
- Do not use an overly broad regex that accidentally trusts networks users control.
- Check regex formatting and escaping against Tomcat documentation.
- If Nginx and Tomcat are on the same machine, the trust configuration should reflect loopback rather than copying an example IP.
- If additional proxy hops exist, design the trust chain and `X-Forwarded-For` handling at each layer.
- Ensure backend firewalls/listeners stay on a private network so forged headers cannot arrive directly from the Internet.

Exact attributes and defaults of `RemoteIpValve` depend on the Tomcat version. Consult the documentation matching your instance version and test with real requests.

### 8.2. `RemoteIpValve` does not encrypt the backend

`RemoteIpValve` only helps Tomcat interpret request metadata. It does not create TLS between the proxy and Tomcat and does not turn an HTTP connection into real HTTPS.

In a TLS termination topology, **isSecure=true** reflects HTTPS on the frontend hop *according to the trusted proxy*; the backend channel may still use plain HTTP.

### 8.3. Avoid two layers misinterpreting headers differently

If the application/framework reads `X-Forwarded-*` on its own while Tomcat already runs `RemoteIpValve`, there is a risk of double interpretation or inconsistency.

Define **one primary strategy** to normalize request metadata. Then test `request.getRemoteAddr`/`getScheme`/`getServerName`/`getServerPort` and actual redirect URLs.

## 9. `proxyName`, `proxyPort`, `scheme`, and `secure` on Connector

Besides `RemoteIpValve`, a Tomcat HTTP Connector can be configured with fixed public values:

~~~xml
<Connector
    address="10.0.1.21"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    proxyName="shop.example.com"
    proxyPort="443"
    scheme="https"
    secure="true" />
~~~

This approach fits better when there is a single fixed public URL and a simple topology. It **does not verify frontend TLS** and does not authenticate forwarded headers.

| Approach | When it fits | Limitations |
|---|---|---|
| Connector `proxyName`/`proxyPort` | A single fixed public hostname/port | Hard to represent multiple hosts, ports, and schemes |
| `RemoteIpValve` | Proxy supplies dynamic metadata per request | Must design trusted proxies and sanitize headers |
| Framework-level handling | Framework has its own forwarded headers mechanism | Easy to duplicate or conflict if Tomcat also processes them |
| Proxy passes `Host` + Tomcat `Host` | HTTP virtual hosting | Does not fix `scheme`, `secure`, or client IP |

Do not enable every mechanism simultaneously without understanding precedence. Documentation and testing must confirm the final request values are accurate.

## 10. Why do wrong scheme and hostname cause production bugs?

Common symptoms:

- Redirecting from HTTPS back to HTTP.
- `Location` header containing **localhost:8080** or a backend IP.
- Browsers reporting mixed content when an HTTPS page loads HTTP assets.
- Session cookie missing `Secure` or sent with an inappropriate path/domain.
- SSO/OAuth redirect URI mismatch.
- Servlets checking `request.isSecure()` and making wrong decisions.
- Links in emails or password resets pointing to the wrong public domain.

Application code example:

~~~java
String url = request.getScheme()
        + "://" + request.getServerName()
        + ":" + request.getServerPort()
        + request.getContextPath()
        + "/account";
~~~

If Tomcat thinks the request is HTTP/8080, the generated URL can be wrong. Rather than manually concatenating URLs everywhere, use a proper URL builder/framework and a configured canonical public base URL where the product requires it.

### 10.1. Request attributes to test

Diagnostic example in a test-environment Servlet:

~~~java
response.setContentType("text/plain;charset=UTF-8");
response.getWriter().println("remote=" + request.getRemoteAddr());
response.getWriter().println("scheme=" + request.getScheme());
response.getWriter().println("secure=" + request.isSecure());
response.getWriter().println("host=" + request.getServerName());
response.getWriter().println("port=" + request.getServerPort());
response.getWriter().println("context=" + request.getContextPath());
~~~

**Do not expose a diagnostic endpoint publicly** in production. It can leak IPs, internal routing, or proxy behavior; use it only in controlled environments and remove it after testing.

## 11. Hostname routing and Context paths

Multiple layers can use the word "host":

- **TLS SNI:** for the proxy to pick a TLS certificate/configuration.
- **HTTP Host / HTTP/2 :authority:** for the proxy and Tomcat to select a virtual host.
- **Tomcat Engine/Host:** routes an HTTP hostname to a group of Contexts.
- **Context path:** the application inside Tomcat, such as `/orders` or `/billing`.
- **Servlet mapping:** maps the remaining path to a Servlet.

Example:

~~~text
https://shop.example.com/orders/api/items
        hostname         context   servlet path
~~~

If the proxy forwards the wrong `Host` or accidentally strips `/orders` during a rewrite, Tomcat may:

- Pick the wrong `Host`/`defaultHost`.
- Fail to find the `Context`.
- Generate a redirect to a different URL.
- Return 404 even though the backend is running normally.

### 11.1. Distinguishing virtual hosts and backend pools

A proxy can use two public hostnames to point to two different Contexts:

~~~text
shop.example.com    -> pool/orders -> /orders
admin.example.com   -> pool/admin  -> /admin
~~~

Or both hostnames may share the same backend pool while Tomcat `Engine`/`Host` is responsible for selecting the application.

Choose one clear model; avoid having both the proxy and Tomcat rewrite paths/hostnames using overlapping rules that are hard to audit.

### 11.2. Do not assume prefixes are preserved automatically if unarchitected

If the public URL uses **/** while Tomcat actually deploys the WAR at **/orders**, the proxy needs a consistent rewrite mechanism; the application also needs to handle generated URLs, redirects, session cookie paths, and form actions.

Do not just strip a prefix on the inbound request and ignore responses/redirects. For traditional Java web applications, keeping equivalent Context paths between frontend and backend is usually easier to operate.

## 12. Load balancing across multiple Tomcat instances

Instead of a single upstream, Nginx can define a pool:

~~~nginx
upstream tomcat_orders {
    server 10.0.1.21:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.22:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop-private.key;

    location /orders/ {
        proxy_pass http://tomcat_orders;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
~~~

This is an example of **request distribution**. It does not automatically solve session stickiness, active health checks, or graceful draining.

### 12.1. Round-robin and other algorithms

A load balancer can support:

- **Round-robin:** alternating distribution.
- **Least connections:** picks the backend with fewer connections according to the LB's algorithm.
- **Weighted distribution:** splits traffic by weight.
- **Hash-based routing:** tries to send requests with the same key to the same node.
- **Health-aware selection:** avoids selecting nodes marked unhealthy.

No algorithm automatically turns a stateful application into a stateless one. In particular, request count does not equal CPU load, Servlet processing time, or session volume.

### 12.2. Same WAR does not guarantee identical behavior

Two nodes must stay consistent across key areas:

- WAR/version and Context path.
- Required environment configuration.
- Secrets or keys used to sign/verify tokens if sharing an authentication contract.
- DB/cache connections and compatible schemas.
- Session strategy.
- Timezone, locale, and feature flags as designed.
- HTTP Connector and `RemoteIpValve` configuration.
- Health/readiness endpoints.

If node A runs a new version while node B runs an old version, you must verify backward compatibility during rolling deployments.

## 13. Health checks, readiness, and failover

A node may have port 8080 open yet have a failed database connection or an uninitialized Context. Therefore, **an open TCP port does not mean the application is ready**.

Common distinctions:

| Check | Purpose |
|---|---|
| Liveness | Is the process alive and able to recover? |
| Readiness | Is the node ready to receive application traffic? |
| Startup check | Has the node completed initial startup? |
| Dependency health | Are DB/cache/message brokers usable to the required degree? |

Endpoint examples:

~~~text
GET /orders/health/live    -> process/application is still running
GET /orders/health/ready   -> ready to serve new requests
~~~

Design these endpoints according to system policy: return enough status for the LB without leaking secrets, connection strings, or sensitive internal state.

### 13.1. Passive health checks vs. active probes

Some basic open-source Nginx configurations provide **passive failure detection** based on errors while proxying requests and parameters like `max_fails`/`fail_timeout`.

Do not infer that the upstream example above performs periodic `HTTP GET /health/ready`. **Active health checks** depend on the specific version, product, or load balancing component.

If you require removing nodes based on a readiness endpoint, you must deploy an LB/ingress that supports active HTTP probes or an equivalent orchestration mechanism.

### 13.2. What happens when a node fails?

It depends on timing:

- The LB can send new requests to healthy nodes.
- In-flight requests on the failed node may fail.
- Local sessions on the old node may be lost without a sharing/recovery mechanism.
- POST requests with side effects may not be safe to retry automatically.
- Backends are marked down according to the LB's health policy; not every error type indicates a node failure.

Do not assume load balancing guarantees zero errors when a node stops unexpectedly.

## 14. Session stickiness and state in web applications

By default, an `HttpSession` usually lives in the memory of a single Tomcat instance. If the next request goes to another node without session sharing, the user may lose state.

~~~text
Request 1 -> Tomcat A -> session A is created
Request 2 -> Tomcat B -> session A not found
~~~

Three common strategies:

1. **Sticky session:** the LB tries to route requests belonging to the same session back to the same node.
2. **Session replication/distributed session:** session state is replicated or stored via an appropriate mechanism.
3. **Reduce server-side state:** design authentication/sessions appropriately, using a shared store or stateless tokens when business requirements allow.

### 14.1. Tomcat's `jvmRoute`

Tomcat has the **jvmRoute** attribute on `Engine`, for example:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="node-a">
    <Host name="localhost" appBase="webapps" />
</Engine>
~~~

When configured appropriately, the session identifier can carry a route suffix so a **load balancer that understands `jvmRoute`** can route requests back to the appropriate node.

Conceptual example:

~~~text
JSESSIONID=ABCDEF.node-a
~~~

**Important distinction:** merely configuring `jvmRoute` in Tomcat **does not make an Nginx round-robin upstream read the suffix and stick by route**. The LB must have a session affinity mechanism supporting that strategy or use another approach.

### 14.2. Sticky sessions are not complete high availability

If the node owning a session dies, affinity cannot send requests to a dead node. If the session lived only in that node's RAM, the state can be lost.

Therefore, high availability requirements must consider replication or a shared session store, along with whether session objects are serializable and version-compatible.

### 14.3. Using IP hash

Some LBs offer client-IP hashing for simple affinity, but:

- Many users behind NAT may share one IP.
- Mobile clients change IPs when switching networks.
- Proxies/CDNs may cause the LB to see an IP that is not the end user's.
- Changing the number of nodes can alter hash distribution.

Do not treat IP hash as equivalent to session ID affinity or as the right solution for every system.

## 15. TLS termination and HTTPS to the backend

### 15.1. TLS termination at the proxy

~~~text
Client ---HTTPS---> Nginx ---HTTP---> Tomcat
~~~

Advantages: centralized public certificate management at the proxy, simpler backend, easy to aggregate multiple services on one frontend.

Conditions: the backend network is protected, the proxy is trusted, and external scheme/host headers are configured properly.

### 15.2. Re-encryption to Tomcat

~~~text
Client ---HTTPS---> Nginx ---HTTPS---> Tomcat
~~~

Here the proxy acts as a TLS client to the backend. It needs to verify Tomcat's certificate, not merely enable TLS encryption.

Nginx example for a backend named **tomcat.internal.example**:

~~~nginx
location /orders/ {
    proxy_pass https://tomcat.internal.example:8443;
    proxy_http_version 1.1;

    proxy_ssl_server_name on;
    proxy_ssl_name tomcat.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Ensure the backend certificate's SAN includes **tomcat.internal.example** and the CA is trusted by Nginx. If multiple backends have certificates with different names, configure SNI/reference hostnames and upstream strategies consistently.

**Do not use `proxy_ssl_verify off` to "solve" PKIX or SAN mismatch errors** without fixing the chain/hostname and trust.

### 15.3. Frontend HTTPS does not mean the backend is encrypted

A Servlet seeing `request.isSecure()` equal to `true` via `RemoteIpValve` may reflect the client's frontend HTTPS status. It does not prove the backend connection itself uses TLS.

For security policy compliance, inspect and document which hops use HTTPS/mTLS.

## 16. WebSocket, SSE, and long-running requests

### 16.1. WebSocket Upgrade

WebSocket over HTTP/1.1 typically requires **Upgrade** and **Connection** headers to be forwarded properly by the proxy.

Illustrative Nginx example; the **map** block belongs in the `http` context:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name ws.example.com;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-private.key;

    location /orders/ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 300s;
    }
}
~~~

This is an HTTP/1.1 WebSocket upgrade example. Forwarding WebSocket over HTTP/2 or HTTP/3 has different requirements; do not assume the configuration above suffices for every protocol version.

### 16.2. Timeouts for long-lived connections

Applications using WebSocket, Server-Sent Events (SSE), long polling, or large file downloads can be affected by:

- `proxy_read_timeout`.
- `proxy_send_timeout`.
- Connector `connectionTimeout`/`asyncTimeout` and application settings.
- LB idle timeout.
- TCP keepalive or application-level heartbeats.
- Response buffering and flush behavior.

Inspect timeouts on **every hop**. If the proxy closes the connection after 60 seconds while an async Servlet takes 120 seconds, the client may receive 504 or a connection close even though Tomcat is still working.

### 16.3. SSE and buffering

SSE streams responses incrementally. A proxy buffering the entire response can prevent clients from receiving events promptly.

If your application uses streaming, design response buffering policies per route and test with real clients; do not disable buffering globally on every endpoint unnecessarily.

## 17. Large uploads, request bodies, and differing limits

A reverse proxy can reject bodies exceeding a configured size before the request reaches Tomcat.

Nginx example:

~~~nginx
location /orders/upload {
    client_max_body_size 25m;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Tomcat and the application also have their own limits:

- `maxPostSize` in Tomcat relates to the amount of POST data the container processes when parsing parameters in applicable cases; **it is not a universal hard limit for every upload body**.
- Servlet `MultipartConfigElement` / `multipart-config` can set `maxFileSize`/`maxRequestSize`.
- `maxSwallowSize` affects how the Connector handles remaining request data in certain situations.
- Applications must still validate file types/content, upload permissions, and storage quotas.

Do not equate Nginx's **client_max_body_size** with Tomcat's **maxPostSize**. They have different purposes and scopes.

### 17.1. Timeouts and buffers that are easy to confuse

| Layer | Example configuration | Symptom when mismatched |
|---|---|---|
| Nginx edge | `client_max_body_size` | 413 Payload Too Large |
| Nginx → upstream | `proxy_connect_timeout` | Upstream connection error or 502/504 |
| Nginx reading response | `proxy_read_timeout` | 504 when upstream does not return data in time |
| Tomcat Connector | `connectionTimeout` | Request/connection read timeout depending on state |
| Servlet async | `AsyncContext` timeout | Async request times out |
| Tomcat multipart | `maxRequestSize`/`maxFileSize` | Upload rejected inside the application |

When a timeout occurs, identify which component returned the response first instead of raising all timeouts at once.

## 18. Observability, logging, and correlation IDs

With a proxy, a single request can produce logs across multiple hops:

~~~text
Edge access log:
  requestId=abc
  client=198.51.100.40
  path=/orders/api/items
  upstream=10.0.1.21:8080
  status=502

Tomcat access/application log:
  requestId=abc
  context=/orders
  status=...
~~~

You can use a request ID header generated or validated by the proxy, then forward it to Tomcat. If clients are allowed to supply a request ID, validate its format/length and never use it as a security trust key.

Track:

- Client IP from trusted sources.
- Public hostname and Context path.
- Selected upstream node.
- Proxy HTTP status and upstream status if available.
- Connection wait time, upstream processing time, and total request time.
- 502/503/504 rates.
- Open requests and connection utilization.
- Tomcat thread pool, application latency, and session counts.

### 18.1. Access log IPs before/after `RemoteIpValve`

Tomcat's `AccessLogValve` has options tied to request attributes provided by `RemoteIpValve`. Check your actual configuration so the access log reflects client IPs per policy; logging only the socket address may log every request as coming from the proxy IP.

Do not use addresses from `X-Forwarded-For` as trusted audit evidence if the proxy chain has not been sanitized.

### 18.2. Do not log secrets

Never log:

- `Authorization` headers, bearer tokens.
- Session cookies/`JSESSIONID`.
- Passwords or login form contents.
- Client certificates/private keys.
- Personal data in queries/bodies without a clear justification and policy.

Debugging a proxy does not justify indiscriminately expanding logging and retaining sensitive data long-term.

## 19. Common errors when placing a proxy in front of Tomcat

| Symptom | Possible cause | What to check |
|---|---|---|
| 502 Bad Gateway | Backend down, wrong port, reset, or upstream handshake failure | Proxy error log, Tomcat startup, network, backend TLS |
| 504 Gateway Timeout | Upstream did not respond in time or timeout on some hop | Per-hop timings, thread pool, DB/GC, proxy timeouts |
| 503 Service Unavailable | Pool out of ready nodes or maintenance policy | Health/readiness, node states, LB config |
| 404 through proxy, backend works directly | Path rewrite stripped `/orders`, wrong `Host`/Context | `proxy_pass` URI, Tomcat Context path, `Host` header |
| Redirect to `localhost:8080` | Tomcat did not receive public scheme/host/port | `RemoteIpValve`, Connector `proxyName`/`proxyPort` |
| HTTP/HTTPS redirect loop | Wrong `X-Forwarded-Proto` or `scheme`/`secure` | Proxy trust, TLS termination, redirect rules |
| Intermittent login sessions | Round-robin switches nodes, local sessions | LB affinity, `JSESSIONID`, session sharing |
| Cookie not sent | Inappropriate `Secure`/`Domain`/`Path`/`SameSite` | Browser DevTools, cookie config, public origin |
| WebSocket fails to connect | Missing `Upgrade`/`Connection` or timeout | Proxy HTTP version/headers, Tomcat endpoint |
| SSE delayed | Response buffering | Buffering policy and flush behavior |
| Client IP is always the proxy | `RemoteIpValve` or access log not configured | Trusted proxy, `RemoteIpValve`, `AccessLogValve` |
| Client can spoof IP | Backend is public or proxy trusts client headers | Firewall, sanitize forwarded chain, trust regex |
| Upload returns 413 | Proxy body limit | `client_max_body_size` and upload policy |
| POST executed twice | Unsafe retry or client retry | Retry policy, idempotency key, access logs |
| Browser SSL OK, backend TLS fails | CA/SAN/trust mismatch | `proxy_ssl_verify`, backend SNI/certificate |
| Only one node fails | Different WAR/config or stale node | Test each IP, version, and health/readiness |

### 19.1. 502, 503, and 504 are not the same

- **502:** the proxy encountered a communication error or invalid response from the upstream.
- **503:** the service is unavailable, either because the proxy has no healthy upstream or the application itself returned it.
- **504:** an upstream or hop did not respond within the allowed time limit.

These statuses can be returned by the proxy, another LB, Tomcat, or the application depending on architecture. Check **response headers and logs at each layer** to determine the origin.

### 19.2. Test one hop at a time

A diagnostic sequence:

1. Identify the public URL, hostname, and path being called.
2. Check DNS and frontend TLS.
3. Call the proxy using the exact hostname and inspect responses/logs.
4. Verify the Tomcat backend is listening on the expected IP/port.
5. From the proxy host, call the backend over the internal network when permitted.
6. Compare the `Host`, path, scheme, and client IP received by Tomcat.
7. Check that the Context started and Servlet mappings match.
8. Check DB/cache and metrics if the request actually enters the application.
9. If multiple nodes exist, test each node and verify session behavior.
10. Fix the layer causing the fault, then rerun regression tests.

## 20. Testing before switching production traffic

### 20.1. Verify frontend HTTPS and routing

~~~bash
curl --verbose https://shop.example.com/orders/health/ready
~~~

Confirm:

- The TLS server certificate is valid for the hostname.
- No redirect back to backend HTTP/8080 occurs.
- Requests route to Context `/orders`.
- Readiness status and body reflect real conditions.

### 20.2. Test the proxy at a new IP before changing DNS

~~~bash
curl --verbose \
  --resolve shop.example.com:443:192.0.2.20 \
  https://shop.example.com/orders/health/ready
~~~

This command still uses the hostname for SNI, HTTP `Host`, and certificate verification while connecting to the specified IP.

Never use `--insecure`/`-k` to "solve" certificate errors.

### 20.3. Test forwarded-header spoofing resilience

In an environment you own and are authorized to test:

~~~bash
curl --include \
  -H "X-Forwarded-For: 127.0.0.1" \
  -H "X-Forwarded-Proto: http" \
  https://shop.example.com/orders/health/ready
~~~

Expectation: the public proxy **does not** let clients define the address or secure scheme trusted by Tomcat. Do not expose a diagnostic endpoint to prove this in production; use controlled test logs.

### 20.4. Test failover and draining

Use a staging environment with two Tomcat nodes:

1. Ensure both are ready.
2. Send test traffic and record which node handles it.
3. Mark node A not ready or remove it from the pool.
4. Check whether the LB stops sending new requests to A.
5. Verify within what bounds in-flight requests complete.
6. Check user sessions when traffic moves to B.
7. Restore A and verify there are no abnormal effects.

Do not intentionally shut down a production node serving critical traffic without a maintenance plan and authorization.

### 20.5. Test WebSocket/streaming/uploads

If the application uses these features, write dedicated tests for:

- WebSocket handshake and long-lived ping/pong.
- SSE receiving each event immediately upon emit.
- Uploads near the size limit.
- Slow requests and client disconnects.
- Large responses or multi-chunk downloads.
- Timeout and retry behavior when upstreams switch nodes.

A passing `GET` health check does not prove all protocols or request types work through the proxy.

## 21. Rolling deployments and graceful draining

With multiple Tomcat instances, you can upgrade one node at a time instead of stopping the entire pool:

~~~text
A + B serving traffic
  -> remove A from pool
  -> wait for in-flight requests or as allowed by session strategy
  -> deploy/start/health-check new version of A
  -> return A to pool
  -> repeat with B
~~~

Requirements:

- The LB supports removing a node from routing or readiness checks.
- Tomcat stops accepting new requests orderly, allowing time for in-flight requests to finish.
- Session state and DB schemas support running multiple versions concurrently.
- The new WAR is compatible with active APIs and shared dependencies.
- Previous artifacts and configurations are available for rollback.

**Draining connections does not mean session affinity is solved.** WebSockets and long-running requests can hold connections open for a long time; separate timeouts and maintenance policies are needed.

### 21.1. Retries must consider idempotency

If the proxy already sent a `POST` to Tomcat A, Tomcat may have written to the database before the response was lost on its way back to the proxy. Automatically retrying that `POST` against B can create a duplicate transaction.

Therefore:

- Do not blindly retry non-idempotent requests.
- Use idempotency keys or transaction deduplication for critical APIs.
- Track when a connection failure happened relative to business commit.
- Distinguish retries at the client, proxy, and application worker layers.

## 22. Hands-on exercise: deploying Nginx in front of two Tomcat instances

Context:

- Public URL: **https://shop.example.com/orders/**.
- Proxy: **10.0.1.10**, receiving TLS on port 443.
- Tomcat A: **10.0.1.21:8080**.
- Tomcat B: **10.0.1.22:8080**.
- `orders.war` with Context `/orders` on both nodes.

### 22.1. Tasks

1. Run two Tomcat instances with the same application version.
2. Restrict port 8080 so only the proxy can connect.
3. Create an Nginx upstream pool with both nodes.
4. Forward `Host`, `X-Forwarded-Proto`, and `X-Forwarded-For` under a trusted policy.
5. Configure `RemoteIpValve` on Tomcat for the proxy's address.
6. Verify with a test Servlet reading `scheme`, `secure`, `host`, and remote IP.
7. Verify redirects and session cookies over HTTPS.
8. Decide the session strategy explicitly before enabling round-robin.
9. Use health/readiness to test traffic shifting.
10. Observe access logs on the proxy and each Tomcat instance.

### 22.2. Scenarios to test

| Scenario | Expected result |
|---|---|
| Client accesses `/orders` over HTTPS | Response from the right Context |
| Client sends a forged `X-Forwarded-For` | Tomcat does not trust the client-forged address |
| Proxy misroutes `/orders` prefix | Test detects a 404 route |
| Tomcat A stops | New requests go to B per LB policy |
| Local session on A, then routed to B | Test clearly confirms state loss/retention per session strategy |
| Request exceeds proxy timeout | Test records clear timeout origin |
| WebSocket Upgrade | Connection persists properly if supported |
| Upload exceeds proxy limit | Rejected in a controlled manner |
| Backend HTTPS certificate has wrong SAN | Proxy rejects upstream TLS if verification is enabled |

### 22.3. Completion criteria

- Public endpoints open only necessary ports.
- Tomcat backends are unreachable directly from the Internet.
- Scheme/host/port and client IP seen by the application follow policy.
- Proxy rejects forged forwarded headers.
- Context paths and redirects work.
- Session strategy is verified, not merely assumed.
- Logs show upstream node, errors, and processing durations.
- Failover, WebSocket/long polling/uploads are tested if used by the application.
- Safe release and rollback procedures are in place.

## 23. Production operations checklist

- [ ] Clearly documented client → proxy → Tomcat topology, including which hops use HTTP vs. TLS.
- [ ] Backend HTTP/AJP Connectors are not exposed to untrusted networks.
- [ ] Public TLS certificates and hostname verification meet requirements.
- [ ] If proxy → Tomcat uses HTTPS, the proxy verifies the backend certificate.
- [ ] `Host` header, Context path, and URI rewrites are verified.
- [ ] No missing or extra trailing slashes in `proxy_pass`.
- [ ] One clear forwarded-header normalization strategy exists.
- [ ] Proxy sanitizes client headers and the trusted proxies list is restricted.
- [ ] Tomcat `RemoteIpValve` or Connector `proxyName`/`proxyPort` is configured properly.
- [ ] `request.getScheme`/`getServerName`/`getServerPort`/`isSecure`/`getRemoteAddr` are accurate.
- [ ] No redirect loops or `Location` headers containing backend hostnames.
- [ ] Session cookies have appropriate `Secure`/`HttpOnly`/`SameSite`/`Path`.
- [ ] With multiple nodes, a session stickiness/shared state strategy is designed.
- [ ] LB health/readiness removes unready nodes.
- [ ] Passive health checks are not mistaken for active HTTP readiness probes.
- [ ] Proxy timeouts and Tomcat async/application timeouts are compatible.
- [ ] WebSocket/SSE/streaming are tested when used.
- [ ] Body upload limits have consistent policies at proxy and application.
- [ ] Retries are controlled; `POST` endpoints have idempotency where needed.
- [ ] Logs/metrics include request ID and upstream node without secrets.
- [ ] Each node, network path, and backend route has been tested.
- [ ] Drain, rolling deployment, and rollback plans exist.
- [ ] The proxy is not a single point of failure beyond the system's availability requirements.

## 24. Summary

**A reverse proxy architecture in front of Tomcat** separates a system into a **client-facing frontend layer** and a **Servlet application backend layer**. The proxy can handle TLS, routing, load balancing, and traffic limits; Tomcat continues to manage Contexts, Servlets, sessions, and application resources.

Key principles:

1. **Each hop is a separate connection.** Client → proxy HTTPS does not automatically mean proxy → Tomcat uses TLS.
2. **Preserve hostname, path, and scheme accurately.** Wrong `proxy_pass`, `Host`, or `X-Forwarded-Proto` can cause 404s, redirect loops, broken cookies, and leaked backend URLs.
3. **Trust forwarded headers only from controlled proxies.** Sanitize at the edge, restrict backend networks, and configure `RemoteIpValve` for the trusted proxy chain.
4. **Load balancing does not automatically provide session high availability.** Sticky routing, distributed sessions, or reduced-state design must be chosen deliberately.
5. **Health checks, timeouts, WebSockets, and retries must be understood per layer.** An open port does not mean readiness; uncontrolled `POST` retries can duplicate data.
6. **Observe the entire request journey.** Use proxy logs, Tomcat logs, request IDs, and hop-by-hop testing to pinpoint root causes.

A sound topology does more than forward traffic to Tomcat—it **preserves client identity, URLs, and sessions per policy, isolates backends, ejects faulty nodes, and is verified through production-like testing**.
