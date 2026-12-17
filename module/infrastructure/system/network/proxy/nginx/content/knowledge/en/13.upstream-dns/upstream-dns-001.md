# Distinguishing Client-Side DNS from the DNS Nginx Uses to Find Upstreams

## 1. One Public URL, Two Very Different Address Lookups

Suppose a user opens:

~~~text
https://shop.example.com/api/orders/42
~~~

The browser needs to find the **public HTTPS server address** for `shop.example.com`. After connecting to Nginx, Nginx in turn needs to find the **backend application address** for `orders.service.internal` to execute `proxy_pass`. The two names can belong to completely different DNS zones, administrative systems, and networks.

~~~mermaid
flowchart LR
    C["User's Browser"] -->|"Client-side DNS:\nshop.example.com → 203.0.113.10"| PUB["Public Nginx\n203.0.113.10:443"]
    PUB -->|"Nginx-side DNS:\norders.service.internal → 10.0.2.21"| APP["Backend API\n10.0.2.21:3000"]
    D1["Client's DNS resolver"] -. "Returns public IP" .-> C
    D2["Nginx's internal DNS"] -. "Returns backend IP" .-> PUB
~~~

**The core point: client-side DNS helps locate Nginx; Nginx-side DNS helps locate the upstream.** DNS is not a mechanism that forwards HTTP requests by itself. Once both address lookups complete, the parties still have to open TCP/TLS connections and exchange HTTP traffic with each other.

In the example:

- The client queries `shop.example.com` to connect to `203.0.113.10:443`.
- Nginx processes the HTTP request carrying `Host: shop.example.com` or the corresponding HTTP/2 `:authority` and selects the matching `server`/`location`.
- Nginx uses the `proxy_pass`/`upstream` configuration to select the backend `orders.service.internal:3000`.
- A DNS resolution mechanism **on the Nginx side** finds the internal IP `10.0.2.21`, when needed.
- The backend receives the HTTP request from Nginx. The browser **does not need to know** what `orders.service.internal` is.

The IPs in the diagram are for illustration only: `203.0.113.0/24` is a range reserved for documentation, while `10.0.0.0/8` consists of private addresses. Do not apply them verbatim to a real network.

This lesson belongs to the **Upstream DNS** chapter in the **NETWORK_PROXY_NGINX** module. The content helps learners practice using Nginx as a web server and reverse proxy, connecting virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

### Learning Objectives

After this lesson, you will be able to:

1. Identify **who resolves which hostname** along the client → Nginx → backend path.
2. Explain why changing public DNS does not necessarily change the backend, and why changing backend DNS does not necessarily change the address the client connects to.
3. Distinguish the name resolution mechanisms in **static configuration**, `proxy_pass` **with variables**, and `upstream server ... resolve` on supported Nginx versions.
4. Configure `resolver`/`resolver_timeout` on the right side, and understand DNS TTL, caching, and the effect of reloads.
5. Avoid confusing the DNS target with HTTP `Host`, TLS SNI, certificates, and virtual host selection policies.
6. Verify client DNS and upstream DNS independently using `curl --resolve`, `dig`, Nginx logs, and a local lab DNS.
7. Diagnose 502/504 errors, `host not found`, `no resolver defined`, stale DNS, IPv6, container DNS, and issues that are not actually caused by DNS.

## 2. Client-Side DNS: Finding the Entry Point to Nginx

Suppose public DNS has:

~~~dns
shop.example.com.  300  IN  A     203.0.113.10
~~~

The browser can obtain the IP through a DNS resolver used by the operating system, the browser itself, a corporate network, or a DNS-over-HTTPS service. The client then connects to the returned IP and the port from the URL: for HTTPS, the default is 443.

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant D as Client-side DNS
    participant N as Public Nginx
    participant B as Backend
    C->>D: A/AAAA shop.example.com?
    D-->>C: 203.0.113.10
    C->>N: TCP/TLS to 203.0.113.10:443
    Note over C,N: SNI/Host: shop.example.com
    N->>B: HTTP request via proxy_pass
    B-->>N: HTTP response
    N-->>C: HTTPS response
~~~

**Domain name resolution is not synonymous with virtual host selection.** DNS returns an address for the client to connect to, but when multiple domains share the same Nginx IP, Nginx still uses `listen`, `server_name`, and HTTP information to select the configuration for the request.

With HTTPS, **SNI** during the TLS handshake can help Nginx select the certificate before processing the HTTP `Host`. If a client only changes the target IP address while sending an unsuitable SNI/Host, the request can still receive an unintended certificate or virtual host.

### The Client Can Receive Multiple DNS Results

| Situation | Possible Behavior |
| --- | --- |
| Public DNS has multiple A records | The client or resolver may choose one of several IPv4 addresses according to its policy. |
| An AAAA record exists | The client may try IPv6; the outcome depends on the OS, connectivity, and address selection algorithm. |
| Host is a CNAME | The client resolver may follow the CNAME chain to find the final A/AAAA record. |
| TTL is still valid in cache | The client may continue using the cached result until the cache refreshes. |
| Browser uses DoH or its own DNS cache | Results in the browser may differ from shell DNS lookup tools. |
| Client edits `/etc/hosts` or the Windows hosts file | Some system name resolution mechanisms may prioritize the hosts file over DNS. |

When client DNS points to the wrong IP, the error can occur **before the request ever reaches the right Nginx**: inability to connect, connecting to a different server, wrong certificate, or routing into a different reverse proxy. This failure is distinct from Nginx receiving the request and failing to connect to the backend.

### Client-Side DNS Does Not Know About Nginx `upstream`s

Public DNS does not need to publish records for `orders.service.internal`. A backend that only has private addresses typically **should not** be exposed to the Internet. Security must be enforced with firewalls, authentication, network policies, and ingress controls; do not treat internal DNS names themselves as a security measure.

## 3. Nginx-Side DNS: Finding the Backend for `proxy_pass`

A server block might use:

~~~nginx
upstream orders_api {
    server orders.service.internal:3000;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate /etc/nginx/tls/shop.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/shop.example.com.key;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://orders_api;
    }
}
~~~

In this example:

- `shop.example.com` is the **domain name the client uses to locate Nginx and request the virtual host**.
- `orders_api` is the **name of an upstream group defined by Nginx**, **not a DNS name** to query a resolver for.
- `orders.service.internal` is the **backend hostname** inside the upstream group; Nginx needs to map it to an IP according to the resolution mechanism in use.
- `:3000` is the upstream application port, not the client's HTTPS port 443.
- `proxy_set_header Host $host;` forwards the hostname Nginx determined from the HTTP request to the application; it does not change the address Nginx uses to connect to the backend.

~~~text
Client URL:
  https://shop.example.com/api/orders/42
         └───────────────┘
            public hostname; the client must resolve Nginx

Nginx:
  server_name shop.example.com;
  proxy_pass http://orders_api;
                    └──────┘
                       upstream group name, not a DNS hostname

  upstream orders_api {
      server orders.service.internal:3000;
             └─────────────────────┘
              backend hostname; Nginx must find a matching IP
  }
~~~

An application may use many different upstream hostnames: `users.service.internal`, `orders.service.internal`, `billing.service.internal`. The browser still only sees `shop.example.com` if Nginx is the single entry point.

### DNS Does Not Replace `location` Routing Logic

If Nginx has:

~~~nginx
location /api/orders/ {
    proxy_pass http://orders_api;
}

location /api/users/ {
    proxy_pass http://users_api;
}
~~~

Whether a request goes to `orders_api` or `users_api` is a **`location`/handler** decision, not public DNS routing by path. Standard DNS answers queries about names and does not inspect HTTP paths like `/api/orders/42`.

## 4. Comparison Table of the Two DNS Sides

| Question | Client-Side DNS | DNS That Nginx Uses to Find Upstreams |
| --- | --- | --- |
| Who needs the result? | Browser, mobile app, or HTTP client. | The Nginx process on the host/container/pod. |
| Typical queried name | `shop.example.com`. | `orders.service.internal`. |
| Typical returned IP | Public IP of Nginx/LB/CDN. | Private IP or service IP of the backend. |
| Network and resolver | ISP, corporate DNS, DoH, OS/browser. | System mechanism at config load time or Nginx runtime `resolver`. |
| Connection port | Port from the URL, e.g., 443. | Port from `proxy_pass` or `upstream server`, e.g., 3000. |
| Does it decide HTTP routing? | No. | No; Nginx `location`/`upstream` decides routing. |
| Does it select the certificate? | No; SNI/certificates belong to TLS. | No; `proxy_ssl_*` controls TLS to the backend. |
| When DNS changes, what needs updating? | Client DNS caches and related layers. | Backend name resolution state in Nginx, depending on configuration. |
| Verification tools | `dig shop.example.com`, `curl --resolve`, browser DevTools. | `getent`, `dig` from the Nginx environment, `resolver`, Nginx error/access logs. |

**A client DNS error** can prevent the user from ever reaching the right Nginx IP. **An upstream DNS error** typically surfaces **only after Nginx has received the request**, for example when Nginx returns 502 and the error log records a backend resolution failure.

## 5. Three Ways Nginx Resolves Upstream Addresses: Timing Matters

This is the part most prone to misunderstanding when a configuration runs fine for a while and then the backend changes IP. The three patterns below **do not share the same resolution timing**.

### 5.1. Static Hostname in `proxy_pass` or `upstream server`

For example, a hardcoded backend:

~~~nginx
location /api/ {
    proxy_pass http://orders.service.internal:3000;
}
~~~

Or:

~~~nginx
upstream orders_api {
    server orders.service.internal:3000;
}

location /api/ {
    proxy_pass http://orders_api;
}
~~~

In **standard static configurations**, Nginx resolves the backend hostname when **reading and loading the configuration** (at startup or reload), using the name resolution mechanism of the environment running Nginx. The resulting IP is typically retained for use under the loaded configuration and **does not automatically change immediately just because the DNS TTL expires**.

Consequences:

- If the hostname cannot be resolved at startup/reload, `nginx -t` or config loading can fail with an error like `host not found in upstream`.
- If the backend IP changes after Nginx has started, workers running the old configuration may continue connecting to the old IP.
- Reloading the configuration can make Nginx re-lookup the hostname in the static model, but frequent reloads should not be treated as a long-term DNS discovery solution.
- Behavior when a hostname has multiple A/AAAA records, how many IPs are added to the group, and peer selection also depend on upstream semantics and version, so they must be verified in the actual environment.

**Very important:** simply adding `resolver 10.0.0.53;` in `http` does not necessarily turn a **static** hostname in `proxy_pass` into a backend whose IP updates continuously. Dynamic updates require using a mechanism that Nginx supports for that specific target form.

### 5.2. Hostname in `proxy_pass` Using a Variable

Example:

~~~nginx
server {
    listen 8080;
    server_name shop.example.com;

    # The DNS resolver must be reachable from Nginx.
    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    location /api/ {
        set $backend_host orders.service.internal;
        proxy_set_header Host $host;

        proxy_pass http://$backend_host:3000;
    }
}
~~~

When a `proxy_pass` expression contains a variable and produces a hostname, Nginx typically has to determine that name **when processing the request**. If the name produced by the variable does not match a defined upstream group name and is not an IP literal, Nginx needs **Nginx's `resolver`** to resolve it.

If `resolver` is missing:

- `nginx -t` may still report valid syntax because the hostname only appears when the variable is evaluated.
- Actual requests can fail; Nginx generates a **502** and the error log records `no resolver defined to resolve ...`.
- The host's DNS may still work with `getent hosts` while Nginx fails in its runtime resolution mechanism, because these are two different resolution paths.

`resolver 10.0.0.53 valid=30s;` uses an **illustrative DNS IP** and must be replaced with a real resolver on Nginx's network. `valid` adjusts how long Nginx caches the result according to Nginx's policy. `resolver_timeout` limits how long the resolution process waits.

One way to preserve the original request URI when needed:

~~~nginx
location /api/ {
    set $backend_host orders.service.internal;
    proxy_pass http://$backend_host:3000$request_uri;
}
~~~

If the URI was previously modified by `rewrite` and the backend needs the **current URI**, consider `$uri$is_args$args` instead of `$request_uri`. Adding a URI to `proxy_pass` **with variables** also changes prefix replacement rules compared to a static `proxy_pass` with a URI part; URI and query handling must be tested separately, not just DNS.

### 5.3. Dynamic Resolution Inside an `upstream` Group

On Nginx versions/products that support `server ... resolve` in an HTTP upstream, you can use the pattern:

~~~nginx
upstream orders_api {
    zone orders_api 64k;
    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    server orders.service.internal:3000 resolve;
}

server {
    listen 8080;
    server_name shop.example.com;

    location /api/ {
        proxy_pass http://orders_api;
    }
}
~~~

This is a **version/build-conditional pattern**. NGINX Plus and Nginx Open Source releases at different milestones vary in their support for `resolve`, `resolver` in the `upstream` context, and dynamic update mechanisms. Before using it, check the **exact documentation for the deployed version** and run `nginx -t`; do not assume every older Nginx package accepts these directives.

On supported versions, the goal of `resolve` is to **track DNS changes for an upstream hostname** without needing to put variables into `proxy_pass` for every request. `zone` provides the shared memory zone required for the corresponding upstream configuration management/update mechanism. Do not treat it as an active health check or a complete service discovery system.

### Decision Table

| Configuration Pattern | When IP Is Looked Up | Runtime `resolver` Needed? | Key Points to Remember |
| --- | --- | --- | --- |
| `proxy_pass http://api.internal:3000;` | Typically when loading static configuration. | Not automatically just because a name is present. | IP may remain stale until reload. |
| `upstream pool { server api.internal:3000; }` | Typically when loading static configuration. | Not automatically. | Pool name is not DNS; members are resolved statically. |
| `proxy_pass http://$backend_host:3000;` | When a request needs to evaluate the variable, with DNS caching. | Typically **yes** if it is a hostname outside upstream groups. | Missing resolver can cause runtime 502s. |
| `upstream ... server api.internal:3000 resolve;` | According to the runtime DNS update mechanism of supported builds. | **Requires appropriate resolver configuration**. | Depends on version/build and shared zone. |
| `proxy_pass http://127.0.0.1:3000;` | No DNS lookup needed for IP literal. | No. | Loopback belongs to Nginx's network namespace. |
| `proxy_pass http://pool;` with `upstream pool` | Accesses the defined group. | No DNS needed to look up the **pool name**. | Members of the pool still have their own resolution behavior. |

## 6. Choosing the Right DNS Resolver Where Nginx Runs

`resolver` is not a keyword telling Nginx to "use public DNS." It requires the **address of a DNS server reachable from the Nginx process**.

~~~nginx
resolver 10.0.0.53 valid=30s;
resolver_timeout 2s;
~~~

Nginx HTTP supports `resolver` in contexts such as `http`, `server`, and `location` depending on features/modules. Some dynamic upstream configurations have their own `resolver` in the `upstream` context; verify your version before copying examples.

### Linux Host or VM

- The OS typically has DNS configured via `/etc/resolv.conf`, `systemd-resolved`, NetworkManager, or a similar resolver.
- `getent hosts orders.service.internal` observes how the **system's name resolution mechanism** handles it, which can include `/etc/hosts` and NSS.
- `dig orders.service.internal` usually queries DNS according to the tool's settings; it is **not equivalent** to checking `/etc/hosts`.
- `dig @10.0.0.53 orders.service.internal A` tests a specific DNS server.
- Nginx's runtime `resolver` must be explicitly declared and should not be expected to read every alias in `/etc/hosts`.

### Docker Container

In a Docker network with embedded DNS, you commonly see:

~~~nginx
resolver 127.0.0.11 valid=10s;
~~~

`127.0.0.11` is the embedded DNS of many Docker networking setups, **not the default DNS for every host or container runtime**. Do not copy this literal value onto a Linux host outside a container or into a Kubernetes pod expecting it to exist.

When Nginx runs in a container:

- `127.0.0.1` in `proxy_pass` is the **Nginx container's own loopback**, not the host or a backend container.
- Compose service names can resolve **only if** the containers share a network and DNS supports it.
- A backend name might not exist when Nginx loads static config, preventing Nginx from starting; with dynamic service discovery, choose an appropriate resolution mechanism.
- A new container may receive a different IP. A service name remaining the same **does not guarantee** the static IP initially loaded by Nginx is still valid.

### Kubernetes

An Nginx pod might need to resolve a name like:

~~~text
orders-api.default.svc.cluster.local
~~~

The address above is just **an example in-cluster service FQDN**, not a service existing on your local machine. A pod's resolver may be configured via `/etc/resolv.conf`, cluster DNS, and namespace/search domains. Do not take a DNS IP from your laptop and put it into Nginx inside a pod.

When a Kubernetes Service has a stable ClusterIP, Nginx may connect to the **Service IP** via static name resolution in some architectures; Kubernetes forwards traffic to backend pods through its own mechanism. When using a **headless Service**, DNS may return multiple pod IPs that change across deployments, making Nginx's DNS update mechanism much more important.

**Distinction:** Kubernetes Services and Nginx HTTP upstreams can both perform load balancing, but they operate at two different layers. Do not assume Nginx automatically knows each pod's readiness simply because it sees a Service name.

## 7. TTL, Caching, and Backend IP Changes

DNS may return:

~~~dns
orders.service.internal.  30  IN  A  10.0.2.21
~~~

After a deployment, the record changes to:

~~~dns
orders.service.internal.  30  IN  A  10.0.2.22
~~~

**What happens next depends on how Nginx looks up the IP**:

1. If Nginx uses **static resolution at config load time**, the running configuration may still hold `10.0.2.21` after DNS changes; DNS TTL does not force Nginx to reload static config on its own.
2. If Nginx uses variables and the runtime `resolver`, it can re-query once the applicable DNS cache entry expires, then connect to the new IP for subsequent requests.
3. If using `upstream server ... resolve` on a supported version, Nginx can update the member addresses according to DNS results and the shared zone.
4. Existing open TCP connections or upstream keepalive connections **do not automatically turn into connections to the new IP** just because the record changed. Connection lifecycle, keepalive, and draining must be considered.

### `valid` Does Not Mean "Query DNS on Every Request"

~~~nginx
resolver 10.0.0.53 valid=15s;
~~~

`valid=15s` lets you adjust how long Nginx considers a resolution result valid. The result can be cached for this duration rather than querying DNS on every request; conversely, a DNS change is not guaranteed to appear instantaneously across all connections.

### DNS Failover Differs from HTTP Failover

| Mechanism | Based On | Limitations |
| --- | --- | --- |
| Changing A/AAAA records of the backend hostname | Name → IP updates in DNS. | TTL/cache, existing connections, DNS propagation, and an IP might be unhealthy. |
| Nginx `upstream` with multiple servers | Backend selection algorithm, passive failure state, retries. | Does not automatically fix DNS or the app if all peers fail. |
| Nginx `backup` | Selects standby only when primary is unavailable per algorithm/state. | Does not create active health checks or data synchronization. |
| Nginx `proxy_next_upstream` | Tries another peer under allowed conditions. | Cannot arbitrarily retry after response bytes reach the client; risky for POST. |
| Kubernetes Service / infrastructure LB | Routes via endpoints/pods or its own LB mechanism. | Has its own behavior, readiness, and failure semantics independent of Nginx. |

Do not treat DNS round robin as a complete equivalent to upstream balancing with health and failure policies. Multiple IPs in DNS do not mean every IP is healthy, and a DNS resolver may return or cache different results over time.

## 8. The DNS Target Is Neither the HTTP `Host` Nor TLS SNI

An HTTPS request can involve **three names**:

~~~text
Client URL & SNI:
    shop.example.com

Backend DNS hostname:
    orders.service.internal

HTTP Host sent to upstream:
    shop.example.com  (if proxy_set_header Host $host;)
~~~

These names may be identical in some designs, but **they do not have to be**.

### 8.1. HTTP `Host` of the Request to the Backend

Example:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_pass http://orders.service.internal:3000;
}
~~~

`$host` represents the hostname Nginx determined from the request. The backend might receive `Host: shop.example.com`, while the socket is opened to the IP resolved from `orders.service.internal`.

If the backend uses a virtual host that only accepts the internal hostname, you may need:

~~~nginx
proxy_set_header Host orders.service.internal;
~~~

Conversely, if the backend generates absolute URLs, performs tenant routing, or handles CORS based on the public hostname, sending the internal hostname can lead to wrong redirects and wrong cookie domains. Choose `Host` based on the **application contract**, not by guessing from DNS.

### 8.2. TLS Between Nginx and the Backend

Suppose the upstream also uses HTTPS:

~~~nginx
location /api/ {
    proxy_pass https://orders.service.internal:443;

    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_set_header Host $host;
}
~~~

The CA/certificate files must exist and the backend must have valid TLS. `proxy_ssl_server_name on` enables sending SNI to the upstream, and `proxy_ssl_name` specifies the name used for SNI and hostname verification when configured accordingly. `proxy_ssl_verify on` requires verifying the certificate against a trusted CA.

**Do not confuse the two TLS hops**:

- `ssl_certificate`/`ssl_certificate_key` in Nginx's HTTPS server serve **client → Nginx**.
- `proxy_ssl_*` serve **Nginx → HTTPS backend**.

If backend DNS is correct but SNI does not match the certificate, you can still get a 502. **Do not disable certificate verification** to "fix DNS" when the real error is a TLS trust or name mismatch.

## 9. Diagnostic Questions Along the Actual Request Path

When users report "the site is unreachable" or "Nginx returns 502," ask in order:

~~~mermaid
flowchart TD
    A["Client accesses public hostname"] --> B{"Can client find the IP\nand reach the right Nginx?"}
    B -->|"No"| C["Client DNS / CDN / public LB / TLS ingress"]
    B -->|"Yes"| D{"Does Nginx pick the right server/location?"}
    D -->|"No"| E["listen, Host, SNI, server_name, location"]
    D -->|"Yes"| F{"Is the backend an IP, upstream group,\nor hostname needing DNS?"}
    F --> G["Check how Nginx resolves:\nstatic, variable resolver, or resolve"]
    G --> H{"Found backend IP?"}
    H -->|"No"| I["Runtime DNS, resolver,\nTTL, service discovery"]
    H -->|"Yes"| J{"Backend connect/TLS/HTTP healthy?"}
    J -->|"No"| K["Firewall, port, container network,\nSNI, app health, and timeouts"]
    J -->|"Yes"| L["Check status, headers,\nURI, and caching"]
~~~

### 9.1. Client Cannot Reach the Right Nginx

Symptoms:

- Browser reports the public name cannot be resolved.
- Client DNS points to an old IP and connects to a different proxy.
- Public certificate mismatch because the client landed on the wrong host/IP.

Checks on the client side:

~~~bash
dig shop.example.com A
dig shop.example.com AAAA
curl -vk https://shop.example.com/
~~~

`curl -k` skips certificate verification and **should only be used as a TLS diagnostic step in a controlled environment**. Do not use `-k` to claim an HTTPS channel is secure; re-run without `-k` and fix the certificate.

If Nginx has no corresponding request in its access log, investigate public DNS, CDN, load balancer, or firewalls before modifying `proxy_pass`.

### 9.2. Client Reaches Nginx, but Nginx Cannot Find the Backend

Signs:

- Static pages or `/health-nginx` return 200, while the proxied route returns 502.
- The error log contains `host not found in upstream` at config load time, or `no resolver defined to resolve` at request time.
- Nginx resolves a stale old IP due to static resolution or runtime caching.

Check **on the host/container/pod running Nginx**:

~~~bash
getent hosts orders.service.internal
dig orders.service.internal A
dig @10.0.0.53 orders.service.internal A
~~~

Not every machine has `getent` or `dig`; inside minimal containers you may have to use whatever allowed DNS tooling is available. `dig` queries DNS records, whereas `getent` may also read the hosts file per the OS's NSS policy; therefore they **do not necessarily return the same result**.

### 9.3. Nginx Resolves the IP, but Cannot Connect

This is **no longer purely a name resolution error**. It could be:

- The backend is not listening on the port.
- A host firewall/network policy is blocking the port.
- The IP belongs to another container/pod/network with no route.
- The backend speaks HTTPS while Nginx tries HTTP, or vice versa.
- Upstream TLS has the wrong SNI/certificate.
- The backend ran out of connection slots or processes requests too slowly.

Check the socket and backend directly from where Nginx runs:

~~~bash
curl -i --connect-timeout 2 http://10.0.2.21:3000/health
sudo ss -ltnp
~~~

The address above is illustrative. For an HTTPS backend, use the proper hostname/SNI and certificate when testing; connecting directly to an IP without Host/SNI can produce false errors.

### 9.4. Nginx Connects, but the Backend Returns 404/503

A valid HTTP 404 from the application is usually a URI/routing issue or missing resource, **not proof that DNS is wrong**. A valid HTTP 503 can occur when the app is intentionally in maintenance or a dependency is failing.

To see where the status came from:

- `$status`: status returned to the client.
- `$upstream_addr`: peer address(es) Nginx attempted.
- `$upstream_status`: status(es) of the upstream attempts, if any.
- `$upstream_connect_time`: time taken to establish the upstream connection.
- `$upstream_header_time`: time taken to receive response headers.
- Error log: describes connect, DNS, TLS, or header-reading errors.

An Nginx-generated 502/504 must be distinguished from a downstream HTTP gateway backend **returning its own** 502/504. Looking at the status code alone is insufficient to pinpoint the source of the fault.

## 10. Testing with `curl --resolve`: Proving Client DNS Independently

Suppose there is no public DNS yet for `front.lab.test`, while Nginx is listening on `127.0.0.1:18080`.

Command:

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/
~~~

This tells **client-side curl**: "for hostname `front.lab.test` and port 18080, connect to IP `127.0.0.1`." Both the URL and `Host` remain `front.lab.test`. The name `front.lab.test` was **not** created in public DNS simply because curl succeeded.

`--resolve` is useful for:

- Testing a virtual host before updating public DNS records.
- Comparing a site before and after changing a public IP.
- Bypassing client-side DNS caches while investigating the path to Nginx.
- Testing HTTPS **while keeping the hostname in the URL** so curl can use proper SNI and certificate verification against that hostname, assuming a valid certificate.

**`curl --resolve` only affects the address curl uses to reach Nginx. It does not interfere with Nginx's resolver, backend IPs, or upstream DNS.**

For HTTPS, a meaningful example is:

~~~bash
curl -i --resolve shop.example.com:443:203.0.113.10 \
  https://shop.example.com/api/health
~~~

The address `203.0.113.10` here is illustrative and will not be reachable in a real lab unless a machine exists at that IP. Replace it with an IP you are authorized to test. The hostname is still used for SNI and certificate checks, unlike connecting to `https://203.0.113.10/` and merely setting the `Host` header.

## 11. Self-Contained Lab: Client DNS and Upstream DNS in Two Separate Contexts

This lab uses:

- One **Nginx** listening on `127.0.0.1:18080` for clients.
- The same Nginx listening on `127.0.0.1:18181` to simulate a backend.
- A DNS UDP server **running only in the lab on `127.0.0.1:15353`**, returning an A record for `api.backend.lab.test`.
- `curl --resolve` to map the **public name `front.lab.test`** to `127.0.0.1` on the client side.

Thanks to two separate hostnames and two distinct resolution mechanisms, you can observe real upstream DNS **without modifying public DNS or editing `/etc/hosts`**.

**Prerequisites:** Nginx and Node.js are installed, ports 15353/18080/18181 are free, you have permission to edit Nginx config on the **lab machine**, and local UDP DNS is not blocked by a firewall. This is a hands-on example for learners to create files outside the courseware project; this lesson **does not require the worker to create any extra files**.

### 11.1. Minimal Lab DNS UDP Server

Create `dns-lab.js` in your practice directory with the following content:

~~~javascript
const dgram = require("node:dgram");

const dns = dgram.createSocket("udp4");
const allowedName = "api.backend.lab.test";

dns.on("message", (packet, peer) => {
  // Handle only a simple single A question; do not use as production DNS.
  if (packet.length < 17) return;

  let offset = 12;
  const labels = [];

  while (offset < packet.length && packet[offset] !== 0) {
    const len = packet[offset];
    if (len > 63 || offset + 1 + len >= packet.length) return;
    labels.push(packet.toString("ascii", offset + 1, offset + 1 + len));
    offset += 1 + len;
  }

  if (offset + 5 > packet.length) return;
  const qtype = packet.readUInt16BE(offset + 1);
  const qclass = packet.readUInt16BE(offset + 3);
  const name = labels.join(".").toLowerCase();
  const question = packet.subarray(12, offset + 5);

  const success = name === allowedName && qtype === 1 && qclass === 1;
  const knownName = name === allowedName;

  const header = Buffer.from(packet.subarray(0, 12));
  // QR=1, recursion available, no error for an AAAA query of known name.
  header.writeUInt16BE(knownName ? 0x8180 : 0x8183, 2);
  header.writeUInt16BE(1, 4);
  header.writeUInt16BE(success ? 1 : 0, 6);
  header.writeUInt16BE(0, 8);
  header.writeUInt16BE(0, 10);

  const answer = success
    ? Buffer.from([
        0xc0, 0x0c,  // Pointer back to the name in question
        0x00, 0x01,  // TYPE=A
        0x00, 0x01,  // CLASS=IN
        0x00, 0x00, 0x00, 0x05, // TTL=5 seconds
        0x00, 0x04,  // 4-byte IPv4 address
        127, 0, 0, 1
      ])
    : Buffer.alloc(0);

  const response = Buffer.concat([header, question, answer]);
  dns.send(response, peer.port, peer.address);

  console.log("DNS:", name, "qtype=", qtype,
              "answer=", success ? "127.0.0.1" : "(none)");
});

dns.bind(15353, "127.0.0.1", () => {
  console.log("Lab DNS listening on 127.0.0.1:15353/udp");
});
~~~

This is an **ultra-minimal DNS server strictly for learning**: it returns one predefined A record and handles other queries minimally; it has no abuse protection, DNSSEC, forwarding, TCP fallback, multi-question support, or full protocol validation. Do not run it on a public interface or use it as a production DNS resolver.

Run in a lab terminal:

~~~bash
node dns-lab.js
~~~

In another terminal, if `dig` is available:

~~~bash
dig @127.0.0.1 -p 15353 api.backend.lab.test A
~~~

You should expect `127.0.0.1` with an illustrative TTL of 5 seconds. The lab DNS knowing `api.backend.lab.test` **does not make browsers or clients automatically know the hostname `front.lab.test`**.

### 11.2. Nginx Configuration for Two Routes

Place the following blocks in a file included by `http`. Do not wrap them in an outer `http { ... }` if the file is already inside the HTTP context:

~~~nginx
log_format dns_lab_trace
    'host="$host" request="$request_uri" '
    'server_ip="$server_addr" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time"';

server {
    listen 127.0.0.1:18080 default_server;
    server_name front.lab.test;

    access_log /var/log/nginx/dns-lab-access.log dns_lab_trace;
    error_log  /var/log/nginx/dns-lab-error.log warn;

    # Dynamic resolver on the Nginx side.
    resolver 127.0.0.1:15353 valid=5s ipv6=off;
    resolver_timeout 2s;

    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok host=$host\n";
    }

    # No upstream DNS needed because proxy_pass uses an IP literal.
    location /direct/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:18181;
    }

    # Nginx must use runtime DNS to look up api.backend.lab.test.
    location /dynamic/ {
        set $backend_name api.backend.lab.test;

        proxy_set_header Host $host;
        proxy_pass http://$backend_name:18181;
    }
}

# Simulated backend returning the hostname and URI actually received.
server {
    listen 127.0.0.1:18181;
    server_name backend.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend-ok host=$host uri=$request_uri\n";
    }
}
~~~

**Explanation:** `proxy_pass http://127.0.0.1:18181;` needs no DNS. In `/dynamic/`, the variable `$backend_name` supplies the hostname and Nginx uses `resolver 127.0.0.1:15353` to query the lab DNS. The lab DNS returns `127.0.0.1`, and Nginx appends `:18181` and connects to the simulated backend.

Both routes use `proxy_pass` **without a URI part**, so for unrewritten requests, the backend sees `/direct/...` or `/dynamic/...` respectively. This is an intentional choice to isolate DNS testing from `proxy_pass` prefix replacement behavior.

### 11.3. Test Nginx First, Then Load the Configuration

In a Linux environment with systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Reload only if `nginx -t` succeeds.** If Nginx is not running yet, start it according to your environment. In a container without systemd, use the appropriate Nginx control command.

Look for the `127.0.0.1:18080` and `127.0.0.1:18181` listeners. The lab DNS runs over UDP on port `15353`, so `ss -ltnp` (TCP only) **will not show UDP DNS**; you can use:

~~~bash
ss -lunp
~~~

Do not configure the lab on ports already used by another application. Verify that Nginx included your file by checking the effective configuration on the lab machine if needed (`nginx -T`).

### 11.4. Test Client DNS Without Public DNS

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/health-nginx
~~~

Expected output:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

nginx-ok host=front.lab.test
~~~

This request confirms the client reached the right Nginx listener using the public hostname **`front.lab.test`**. The lab DNS does not need to serve that name. There is no upstream involved, so `$upstream_addr` for this request is typically empty/`-`.

### 11.5. Test the Route Using an IP Literal

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/direct/test?x=1
~~~

Expected:

~~~text
backend-ok host=front.lab.test uri=/direct/test?x=1
~~~

For this route, Nginx does not need to send a DNS query for `api.backend.lab.test`. The upstream log will show `127.0.0.1:18181`, but **this is a directly configured IP**, not a result from runtime DNS.

### 11.6. Test the Route That Must Query Upstream DNS

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/dynamic/test?x=2
~~~

Expected:

~~~text
backend-ok host=front.lab.test uri=/dynamic/test?x=2
~~~

In the Node lab DNS terminal, when Nginx does not yet have a valid cached entry, you will see output similar to:

~~~text
DNS: api.backend.lab.test qtype= 1 answer= 127.0.0.1
~~~

Two things happen **independently**:

- The `curl` client uses `--resolve` to find Nginx from the name `front.lab.test`.
- Nginx uses the lab UDP DNS server to find the backend from the name `api.backend.lab.test`.

If `curl --resolve` still points correctly while the lab DNS is stopped, requests to `/health-nginx` and `/direct/` can still succeed, whereas `/dynamic/` can fail once the runtime cache expires or Nginx needs to re-resolve. This is a clear test **separating the two DNS directions**.

### 11.7. Trigger an Upstream DNS Failure in a Controlled Way

In the lab only, stop the `node dns-lab.js` process with Ctrl+C. Wait for Nginx's cache to expire per `valid=5s`, or use a fresh instance/attempt to observe the resolution step.

Send again:

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/dynamic/test?x=3
~~~

Because Nginx requires runtime DNS but no DNS responder is running, the request can end with **502** after the resolver timeout, with an error log entry about name resolution failure. Do not assume an exact identical error string across all versions; if the hostname resolution is still cached or another connection exists, the exact timing of failure may vary.

Control check:

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/direct/test?x=4
~~~

The `/direct/` route can still work because it does not require DNS lookups. **The public hostname did not change in either command.**

### 11.8. Testing an Invalid Name and a Missing Resolver

In an **isolated lab environment or after backing up your config**, you can try:

~~~nginx
location /no-resolver-demo/ {
    set $missing_backend unknown.backend.lab.test;
    proxy_pass http://$missing_backend:18181;
}
~~~

If there is no effective `resolver` at the location/server/http level, Nginx can return 502 at request time even though `nginx -t` reported OK. However, in the main lab above, the `server` block already declares `resolver` at the server level, so merely adding this location **will not demonstrate a missing-resolver error**. To verify that case, you must use an independent test server/listener with no inherited `resolver`, or temporarily adjust the config in a controlled lab.

The key takeaway is **directive inheritance scope**: you cannot trigger a "missing resolver" error inside a location if a resolver is already inherited from its parent `server` block.

### 11.9. Inspecting Access and Error Logs

~~~bash
sudo tail -n 60 /var/log/nginx/dns-lab-access.log
sudo tail -n 60 /var/log/nginx/dns-lab-error.log
~~~

For successful requests, `$upstream_addr` may be `127.0.0.1:18181` for both `/direct/` and `/dynamic/`. **This variable alone does not tell you whether Nginx queried DNS**; you need to combine the **route configuration** and the DNS server's logs to distinguish them.

### 11.10. Testing a Backend Hostname Changing Its IP

If you want to test TTL-based DNS updates, you can change the lab DNS to return another loopback IP **and set up a separate backend actually listening on that IP** in a compatible Linux environment. For instance, start a new listener on `127.0.0.2:18181` when the OS supports this loopback address, returning a response with a different marker. After changing the DNS address and waiting for the cache to expire, new requests to `/dynamic/` can switch to the new backend.

**Do not merely change DNS to return `127.0.0.2` without running a backend on that IP and conclude DNS did not update:** Nginx may resolve it accurately while the target socket has no service, producing a 502 due to **connection refused**.

## 12. Common Production Confusions

### 12.1. Changing Public DNS and Expecting the Backend to Change

Changing:

~~~dns
shop.example.com.  IN  A  203.0.113.20
~~~

can move **clients to a different ingress/Nginx**, but if that Nginx still proxies to the same `orders.service.internal`, the backend Nginx selects still depends on its own configuration and internal DNS. Public DNS is not Nginx's upstream configuration.

### 12.2. Changing Backend DNS and Expecting the Browser to Use the New IP

If `orders.service.internal` changes IP, clients still normally access only `https://shop.example.com`. The new backend IP may never appear in the browser's Network panel. The browser sees the IP address of the proxy/CDN or connection endpoint, not necessarily the upstream address Nginx calls.

### 12.3. DNS Changed, Yet Nginx Still Uses the Old IP

Possible causes:

- The backend hostname uses **static resolution at config load time** and has not been reloaded.
- The runtime resolver still has the entry cached per TTL/`valid`.
- A worker or upstream keepalive connection is still alive with the old peer.
- Nginx's resolver is querying **a different DNS server** than the tool the operator checked.
- CNAME/A/AAAA records on an intermediate resolver have not updated yet, or IPv6 points to a different address.
- You are looking at request logs from a different Nginx instance behind a load balancer.

Start by recording the `proxy_pass` pattern and the actual backend IP in `$upstream_addr`; then verify DNS from Nginx's exact environment.

### 12.4. Backend Hostname Matches an Upstream Group Name

~~~nginx
upstream api_pool {
    server 127.0.0.1:4000;
}

location / {
    set $backend "api_pool";
    proxy_pass http://$backend;
}
~~~

Nginx can resolve `api_pool` as a **defined upstream group**, without needing to query DNS for the group name. If the variable is changed to a hostname outside defined groups, resolution behavior changes and requires a runtime resolver.

Do not give a DNS record and an upstream group the exact same name without a clear design; it makes debugging and reading configurations error-prone.

### 12.5. An AAAA Record Exists, but the Backend Does Not Listen on IPv6

DNS returning an AAAA record does not guarantee the backend listens on IPv6 or that Nginx has an IPv6 route. Nginx's runtime resolver may use both A and AAAA depending on version/configuration; `ipv6=off` can be used when appropriate for **IPv4-only** infrastructure, though that is not a long-term fix for a misconfigured IPv6 backend.

### 12.6. Checking DNS Only from a Laptop

A laptop at home might not resolve `orders.service.internal` because the name only exists in VPN/Kubernetes/Docker DNS. Conversely, a laptop with an active VPN does not prove the **Nginx pod** has the same DNS server, query permissions, or network path.

**Always check upstream DNS from where Nginx runs**, while checking client DNS from the real client's perspective.

### 12.7. Using a Public Resolver to Query Internal DNS

Do not assume `8.8.8.8` or `1.1.1.1` can resolve `*.svc.cluster.local` or corporate internal names. Those public DNS servers are generally not authoritative for internal zones, and sending internal hostnames to external DNS can violate security policies.

Use internal DNS authorized by your organization; if split-horizon DNS is used, know clearly which resolver returns results for the **public** and **private** views.

## 13. Security and Availability with Upstream DNS

### 13.1. Do Not Take the Backend Name Directly from the Client

Risky example:

~~~nginx
# Do not use on a public reverse proxy.
location /proxy {
    proxy_pass http://$arg_backend;
}
~~~

Client-supplied query parameters can make Nginx attempt to access internal hosts, metadata endpoints, admin services, or disallowed addresses. **A DNS resolver does not prevent SSRF**; it only looks up IPs. If dynamic backend selection is required, use an approved allowlist of targets and control scheme/port, network egress, and trust boundaries.

Example routing from an allowlist:

~~~nginx
map $host $selected_backend {
    default          "";
    shop.example.com orders_api;
    users.example.com users_api;
}

upstream orders_api {
    server 10.0.2.21:3000;
}

upstream users_api {
    server 10.0.2.31:3000;
}
~~~

Only configure `proxy_pass http://$selected_backend;` inside a server/location that already **rejects empty/invalid hostnames** and after verifying that your Nginx version handles upstream group names as expected. When dynamic selection is not needed, separate `server`/`location` blocks with static `proxy_pass` are usually simpler and safer.

### 13.2. DNS Pointing to the Wrong IP Creates Data Exposure Risks

An altered internal DNS record can send requests containing cookies, API tokens, or user data to a different machine. Therefore you need:

- Restricted administrative permissions on DNS and service discovery.
- NetworkPolicy, firewalls, and egress allowlists for upstreams.
- HTTPS to the backend with **certificate/hostname verification** when trust boundaries require it.
- Application/backend authentication, rather than trusting an IP simply because it lies in a private network.
- Monitoring of DNS changes, actual upstream IPs, 502/504 errors, and anomalous traffic.

DNS only tells you the address published for a name; **successful DNS resolution does not prove the destination is the right or trustworthy backend**.

### 13.3. Long-Lived Connections and DNS Changes

WebSockets, SSE, gRPC server streaming, or large HTTP downloads can keep a connection/stream open for a long time. When a backend record changes, already-established connections may keep using the old backend or close according to proxy and application lifecycles.

When a backend must be replaced:

1. Bring up the new backend and verify API/data compatibility.
2. Update service discovery/DNS or the upstream group.
3. Wait for and monitor cache expiration and actual connection state.
4. Drain old connections if needed.
5. Let clients reconnect/replay or support resuming when streams are interrupted.
6. Do not assume a 5-second DNS TTL will migrate an open SSE stream after exactly 5 seconds.

## 14. Quick Troubleshooting Table

| Symptom | Possible Cause | Priority Checks |
| --- | --- | --- |
| Browser says `shop.example.com` not found | Wrong client DNS or public record. | `dig`/browser DNS, public DNS records, VPN/DoH. |
| Browser connects to wrong IP, gets another site's cert | Wrong public DNS/cache/LB, mismatched SNI/Host. | `curl --resolve` with the right IP, TLS certificate, Host/SNI. |
| `nginx -t` reports `host not found in upstream` | Static upstream hostname cannot resolve at config load. | DNS/NSS from Nginx host/container, backend name, and search domains. |
| `nginx -t` OK, but dynamic route returns 502 with `no resolver defined` | Variable `proxy_pass` uses a runtime hostname without a resolver. | Effective `resolver` config, group name / IP literal check. |
| Static route works, dynamic route fails | Runtime resolver, dynamic hostname, DNS port/network, or URI mapping. | Compare `proxy_pass` on both routes, resolver, and error log. |
| Nginx still hits old backend IP after DNS update | Static resolution, `valid` cache, keepalive, or wrong resolver. | Config type, `$upstream_addr`, DNS at the right resolver. |
| `dig` succeeds, `getent` gives a different result | Hosts/NSS, split DNS, different environment/namespace. | Check the exact resolution path Nginx uses. |
| Upstream DNS returns A, but Nginx still returns 502 | Wrong port, backend connection refused, firewall, protocol mismatch, or TLS error. | TCP connect, error log, HTTPS/SNI, backend health. |
| Backend returns 404 after DNS change | Reached the right IP, but URI/Host is wrong. | URI sent to backend, `proxy_pass` trailing slash, Host header. |
| Backend returns 503 | Backend intentionally unready or a downstream gateway failed. | `$upstream_status`, app logs; do not jump straight to DNS failure. |
| IPv6 fails only in one environment | AAAA record, routing/firewall, or IPv6 listener misconfigured. | `dig AAAA`, IPv6 networking, resolver flags. |
| Nginx in container uses `127.0.0.1` and fails to reach backend | Loopback points to the container itself. | Docker/Kubernetes network and service DNS. |
| Adding `server ... resolve` gives a syntax error | Build/version unsupported or missing context/zone. | Nginx docs for your version, `nginx -V`/`nginx -t`. |
| Backend IP replaced, but old streams stay on old IP | Connection was established before the DNS change. | Keepalive/stream lifecycle, draining, reconnect/replay. |

## 15. Essential Logging and Observability

In the `http` context:

~~~nginx
log_format upstream_dns_debug
    'server=$server_name host=$host '
    'client=$remote_addr request="$request_uri" '
    'server_addr=$server_addr status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time"';

server {
    listen 127.0.0.1:8080;
    server_name shop.example.test;

    access_log /var/log/nginx/upstream-dns-debug.log upstream_dns_debug;
    error_log /var/log/nginx/upstream-dns-error.log warn;

    location /api/ {
        proxy_pass http://orders_api;
    }
}
~~~

This last example assumes `upstream orders_api` is defined elsewhere under `http` in the **same valid configuration**, and is only meant to illustrate logging; it is not a standalone copy-and-run config.

The `$upstream_addr` variable shows the actual peer Nginx contacted, but **it does not directly record which DNS hostname was queried or which resolver answered**. To distinguish static vs. runtime DNS, combine the config, DNS resolver logs, query counters, and cache refresh timestamps.

A single request can have **multiple `$upstream_addr` values** if Nginx tries multiple peers via `proxy_next_upstream`. Do not treat the entire string as a single IP in that case. If a response is served from `proxy_cache`, there may be no new upstream contact for that request.

Logs can expose private IPs, backend hostnames, or query strings containing tokens. Restrict access and retention per policy, especially when debugging in production.

## 16. Thought Exercises

**Scenario A.** Public DNS for `shop.example.com` changes from `203.0.113.10` to `203.0.113.20`. Both corresponding Nginx instances use `proxy_pass http://orders.service.internal:3000;`. Does the backend necessarily have to change IP?

**Scenario B.** The client calls `curl --resolve shop.example.com:443:203.0.113.10 https://shop.example.com` and gets a success response, yet the API route still returns 502. What does this prove, and what does it not prove?

**Scenario C.** An Nginx container uses `proxy_pass http://$backend_host:3000;`, with `$backend_host=orders-api`; `getent hosts orders-api` succeeds inside the container, yet the Nginx error log says `no resolver defined to resolve orders-api`. Why?

**Scenario D.** Backend DNS changes from `10.0.2.21` to `10.0.2.22` with a 30-second TTL, yet Nginx with a static hostname still calls the old IP after one minute. What should you check?

**Scenario E.** `dig @10.0.0.53 orders.service.internal A` returns the right IP, but Nginx's connection to it is refused. Is this a DNS error?

**Scenario F.** The browser shows that the certificate for `shop.example.com` is valid. Does this prove the HTTPS certificate for `orders.service.internal` is valid when Nginx uses `proxy_pass https://...`?

**Scenario G.** Using a Kubernetes headless Service name returning multiple A records, Nginx with `upstream server name resolve` on a supported build can track IP changes. Does that completely replace readiness checks and retries?

**Scenario H.** SSE data is streaming over an already open connection to the old backend IP. DNS changes the record to the new IP. Can you guarantee the client switches to the new IP without dropping the stream?

### Suggested Answers

- **A:** No. Public DNS only determines which Nginx the client reaches. The backend name is resolved separately according to each Nginx's configuration.
- **B:** It shows the client can reach the right Nginx using the specified public hostname and address. It does not prove upstream DNS, backend TLS, or the application behind it is healthy.
- **C:** `getent` uses the system's resolution mechanism; a hostname coming from an Nginx variable requires a runtime `resolver` or a matching upstream group name.
- **D:** Check the static resolution type and reload timing, worker cached IPs, `nginx -T`, and which DNS server Nginx actually uses.
- **E:** DNS resolved the name, so the problem is with the socket, backend, or firewall. Do not classify connection refused as a DNS lookup failure.
- **F:** No. Inbound TLS and backend TLS are independent; you must check upstream SNI, CA, certificate, and verification policy.
- **G:** No. DNS updates do not guarantee each peer handles API requests healthily or has consistent data; you still need readiness/health checks, retries, network policies, and observability.
- **H:** No. A DNS change does not migrate an existing TCP/HTTP stream. You need draining, reconnects, and replay/resume when required by the business logic.

## 17. Checklist When Deploying a Hostname-Based Upstream

1. **Identify the public hostname** clients use: are public DNS, CDN/LB, HTTPS SNI, and `server_name` all correct?
2. **Identify the backend hostname** and who manages its records: corporate DNS, Docker, Kubernetes, service discovery, or external DNS?
3. **Choose the resolution timing**: static at config load, dynamic variable `proxy_pass`, or `upstream server ... resolve` on a supported build.
4. **Configure the right resolver for Nginx's network** if using runtime DNS: real DNS address, appropriate UDP/TCP connectivity, query permissions, and timeout.
5. **Test A/AAAA/CNAME records and TTL** from where Nginx runs, not just from your laptop.
6. **Verify backend port and protocol**: having the right IP is not enough if `:3000` is wrong or the backend requires HTTPS.
7. **Separate HTTP `Host` and TLS SNI** from the DNS target; verify upstream certificates and the application's host contract.
8. **Verify URIs** when switching from static `proxy_pass` to variable-based `proxy_pass`, especially trailing slashes, `$request_uri`, and `$uri$is_args$args`.
9. **Observe actual upstream IPs** via `$upstream_addr` and backend logs; check resolver logs too if available.
10. **Test DNS changes, timeouts, and NXDOMAIN** in a test environment; never break production DNS to verify.
11. **Plan for long-lived connections** and requests with side effects: draining, safe retries, idempotency, reconnect/replay.
12. **Apply configuration safely**: run `nginx -t`, reload the right instance, monitor, and keep a clear rollback path.

**Conclusion:** Client DNS and upstream DNS serve **two different addressing decisions**. The client only needs to know where the public service is hosted; Nginx must know the target backend per `proxy_pass` and the chosen resolution model. When errors occur, isolate step by step: **client DNS → connection/SNI/Host to Nginx → server/location → Nginx backend resolution mechanism → upstream TCP/TLS → HTTP response**. Analyzing stage by stage prevents changing public DNS by mistake when the fault lies in the backend, or vice versa, and keeps reverse proxying and load balancing reliable.
