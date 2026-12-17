# Distinguishing Web Server, Reverse Proxy, Forward Proxy, and Load Balancer

## 1. Four Roles in a Web System

When a user visits a website, an HTTP request may pass through several components before reaching the application. A **web server**, **reverse proxy**, **forward proxy**, and **load balancer** can all receive and forward traffic, yet they solve different problems.

- **Web server** serves content or accepts requests for a website.
- **Reverse proxy** sits in front of one or more backend servers, receiving user requests and forwarding them to the appropriate target.
- **Forward proxy** sits on the user or internal network side, accessing external services on behalf of users.
- **Load balancer** distributes traffic across multiple servers to share load and improve availability.

These four concepts describe **roles**, not necessarily four physical machines or four separate pieces of software. A single Nginx process can simultaneously serve static files, act as a reverse proxy for an API, and load balance across multiple backends.

In the `NETWORK_PROXY_NGINX` module, Nginx is the primary hands-on tool for understanding web servers, virtual hosts, `location`, `upstream`, HTTPS/TLS, and backend routing. Advanced topics such as caching, WebSocket, gRPC, access control, rate limiting, and logging all build on identifying Nginx's exact role along the request path.

### Learning Objectives

After this lesson, learners can:

1. Draw the request path and identify which component represents the client and which represents the server.
2. Distinguish a reverse proxy from a forward proxy even when both are simply called "proxy".
3. Explain why a reverse proxy can also act as a load balancer, yet not every reverse proxy performs load balancing.
4. Write basic Nginx configurations for a web server, reverse proxy, and HTTP load balancer.
5. Choose the right component and isolate failures when deploying multiple backends.

## 2. Looking from the Path of a Request

```text
Direct access case:

Browser ──HTTP/HTTPS──> Web server / application


Intermediate layers case:

 Browser
     │
     ▼
 [Forward proxy]       ← optional: used by the client / organization side
     │
     ▼
 Internet
     │
     ▼
 [Reverse proxy]       ← entry point of the website / system
     │
     ▼
 [Load balancing]      ← request-distribution function, may live
     │                    right inside the reverse proxy
     ├──────────────┬──────────────┐
     ▼              ▼              ▼
 Backend A      Backend B      Backend C
```

The diagram above illustrates **logical roles**. In real-world deployments:

- If an Nginx reverse proxy uses an `upstream` with multiple backends, the "reverse proxy" and "load balancing" boxes can be **the same Nginx instance**.
- A backend can be a Node.js, Java, Python, or PHP-FPM application over an appropriate protocol, or another web server.
- Small systems may not use a proxy; Nginx serves static pages and returns content directly.
- Browsers usually do not know the addresses of internal backends. They only know the public domain name and service port.
- A forward proxy is not a mandatory layer for accessing a website; it typically appears when the client's device or network is configured to use one.

For example, when opening `https://shop.example.com/products`, the browser connects to the entry point of `shop.example.com`. The reverse proxy can terminate TLS, read the `/products` path, select a backend API, and return the result to the browser. If the user's organization uses a forward proxy, the request first goes through that organization's proxy.

## 3. Web Server: Where Web Resources Are Served

A **web server** receives HTTP/HTTPS requests and returns responses. The simplest case is serving static content such as HTML, CSS, JavaScript, images, and downloadable files.

For example, a website has `/srv/www/site/index.html`. The following configuration can be placed in a file under `/etc/nginx/conf.d/` when the main Nginx configuration includes that directory inside the `http` block:

```nginx
server {
    listen 80;
    server_name static.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Meaning:

- `server` defines a virtual host; `server_name` selects the website based on the request's host name.
- `root` specifies the content directory; `index` specifies the default home page file.
- `location /` matches HTTP paths within this server scope.
- `try_files` looks for an actual file or directory; if neither exists, it returns `404`.

In this example, if the file exists, Nginx reads it from the filesystem and **returns the response directly**. No backend application behind it is needed.

A web server can also work with dynamic content. For instance, Nginx often passes PHP requests to PHP-FPM via `fastcgi_pass`, or forwards HTTP to another application via `proxy_pass`. Nginx itself does not execute business code from frameworks like Node.js, Django, or Spring Boot.

**Identifying sign:** when a component directly generates or serves the HTTP response for a requested resource, it is acting in the web server role. It can simultaneously act as a proxy for other paths.

## 4. Reverse Proxy: Representing Backend Servers

A **reverse proxy** sits on the service-provider side of the system. Clients send requests to the service's domain name without needing to know where the backend servers actually live.

Example:

```text
Client ──GET /orders──> Nginx :80 ──GET /orders──> API :3000
Client <─────────────── Nginx <────────────────── API
```

A basic reverse proxy configuration:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The application is listening on `127.0.0.1:3000`. Upon receiving a request for host `app.example.test`, Nginx forwards the HTTP request to the application and relays the application's response back to the client.

Key capabilities of a reverse proxy include:

- **Routing:** `/api/` to the API, `/admin/` to the admin service, while `/` can serve static files.
- **Hiding internal topology:** clients only see the public entry point; backends can reside in a private network. This is not a security mechanism that replaces firewalls, authentication, or authorization.
- **TLS termination:** Nginx receives HTTPS and decrypts at the entry point, then can use HTTP or HTTPS to call the backend.
- **Shared edge processing:** access control, rate limiting, caching, compression, headers, and logging.
- **Protocol support:** forwards WebSocket when proper connection-upgrade headers are configured; forwards gRPC with dedicated directives such as `grpc_pass`.

The headers in the example carry different meanings:

| Header | Purpose |
|---|---|
| `Host` | Tells the backend which host was requested by the client |
| `X-Real-IP` | Passes the IP address Nginx sees as the direct sender |
| `X-Forwarded-For` | Records the chain of IP addresses across proxies; a proxy typically appends an address |
| `X-Forwarded-Proto` | Tells the backend the protocol the client used with the current proxy, e.g. `http` or `https` |

**Trust note:** a client can spoof an `X-Forwarded-For` header itself. Backends should only use IP information supplied by trusted proxies according to an explicit trust configuration. If Nginx sits behind another load balancer, `$remote_addr` is usually that load balancer's IP unless an appropriate real-IP mechanism is configured.

A commonly confusing detail is a trailing `/` on `proxy_pass`. For example, with `location /api/`:

- `proxy_pass http://127.0.0.1:3000;` typically preserves the `/api/users` path when forwarding.
- `proxy_pass http://127.0.0.1:3000/;` replaces the matched `/api/` prefix with `/`, so the backend receives `/users` in standard URI cases.

Nginx's URI replacement rules also depend on the `location` type and variable usage; verify specifically for complex routing.

## 5. Forward Proxy: Representing the User Side

A **forward proxy** is chosen by the client or the client's organization as an intermediary to reach external servers. In this model, the target website typically does not need to know that a proxy is being used.

```text
Employee machine ──> Corporate forward proxy ──> Website on the Internet
                              │
                    Access policy,
                    logging, target control
```

Use cases:

- An enterprise wants to control which websites workstations may access.
- A lab needs a group of machines to reach the Internet through a single egress point.
- An organization wants to log, filter, or cache certain HTTP traffic by policy.

With **plain HTTP**, the client can send a request via the proxy, where the proxy knows the destination server and forwards the request. With **HTTPS over a traditional HTTP proxy**, the client typically uses the `CONNECT` method to request a TCP tunnel to the destination server. Once the tunnel is established, TLS happens end-to-end through the tunnel between the client and the destination server. The proxy does not inherently see the HTTP content inside TLS.

Example test command when **an appropriate forward proxy is already available**:

```bash
curl -v -x http://proxy.corp.example:3128 https://www.example.org/
```

`curl` connects to the proxy and requests a tunnel to the HTTPS target. The address `proxy.corp.example` is illustrative only, not a live service.

**Distinction from Nginx:** Nginx is normally used as a web server and reverse proxy. Standard open-source Nginx does not provide a complete out-of-the-box HTTPS forward proxy with `CONNECT` handling in the manner of dedicated proxy software. To deploy a forward proxy for a user network, choose an appropriate tool such as Squid or a solution that supports this function; do not assume merely adding `proxy_pass` to an Nginx configuration is sufficient.

The key distinction of a forward proxy is **who configures and uses the proxy**: the client/client network actively sends outbound traffic through the proxy, whereas a reverse proxy is deployed by the target service side to receive inbound traffic.

## 6. Load Balancer: Distributing Requests to Multiple Targets

A **load balancer** selects one of several eligible servers to handle a connection or request. The main goals are distributing load, enabling horizontal scaling, and reducing impact when a backend fails.

```text
                      ┌──> App A :3000
Client ──> Nginx ─────┼──> App B :3000
                      └──> App C :3000
```

Unlike a reverse proxy that forwards to a single backend, a load balancer must have **a set of targets and a selection method**. Nginx performs application-layer HTTP load balancing using `upstream`:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 weight=2 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:3000 weight=1 max_fails=3 fail_timeout=10s;
}

server {
    listen 80;
    server_name scale.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Both `upstream` and `server` in the example are placed inside the `http` context. The IPs `10.0.0.11` and `10.0.0.12` are illustrative addresses and must be replaced with actual reachable backends.

With the configuration above:

- Nginx defaults to **weighted round-robin** to select backends sequentially by weight. Backend A has `weight=2` and backend B has `weight=1`, so A typically receives a higher share of requests over time; there is no strict guarantee of an exact 2:1 split in every group of three requests.
- `max_fails=3 fail_timeout=10s` provides a passive failure-evaluation mechanism via upstream parameters. This is not a continuously running active health check.
- `proxy_pass http://app_pool;` turns Nginx into a **reverse proxy that also performs load balancing**.

Common algorithms and characteristics:

| Backend selection method | Principle | Best suited when |
|---|---|---|
| Round-robin | Alternates across backends, optionally with weights | Backends are relatively uniform |
| `least_conn` | Prefers the backend currently having fewer active connections per Nginx's mechanics | Connection durations vary significantly |
| `ip_hash` | Maps by client IP to increase likelihood of returning to the same backend | Simple affinity is needed and NAT/proxy limitations are acceptable |

To use `least_conn`, you can add the `least_conn;` directive at the top of the `upstream` block instead of the default selection. `ip_hash` does not replace proper session design: multiple clients can share one NAT IP, IPs can change, and backends can still fail. Stateless applications or shared session stores are generally more favorable for scaling.

### Layer 4 and Layer 7 Load Balancing

- **Layer 4 (L4):** distributes TCP/UDP connections based on connection and address metadata without needing to understand HTTP paths. Nginx can handle TCP/UDP through the `stream` module when the build supports it.
- **Layer 7 (L7):** understands HTTP and can select backends by host, path, header, or request attributes. The `http` and `upstream` examples in this lesson belong to this group.

An L4 load balancer is not necessarily an HTTP reverse proxy. Conversely, an Nginx reverse proxy can serve a single backend without performing load balancing.

**Availability limit:** having multiple backends does not automatically give the system high availability. If there is only one Nginx entry point and that Nginx stops, all access can still be interrupted. Avoiding this single point of failure requires redundancy at the entry-point layer and appropriate routing/failover mechanisms.

## 7. Quick Comparison Table

| Criterion | Web server | Reverse proxy | Forward proxy | Load balancer |
|---|---|---|---|---|
| Typical location | At the system serving the website | In front of backend services | Client side or Internet-using network | In front of a group of servers |
| Primarily represents | Web resources/services | Target server side | Client side | Pool of targets needing load distribution |
| Primary job | Return HTTP responses, serve content | Receive inbound requests and forward to backends | Receive outbound requests and reach targets for clients | Select a backend to handle work |
| Needs multiple backends? | No | No | No | Typically two or more targets |
| What does client usually know? | Website domain name | Reverse proxy domain name, no need to know backends | Proxy address the client is configured to use | Common service domain/address |
| Tool examples | Nginx, Apache HTTP Server | Nginx, HAProxy, Envoy | Squid and dedicated proxies | Nginx, HAProxy, network/cloud load balancers |
| Is Nginx commonly used for this role? | Yes | Yes | Not the default choice for an HTTPS forward proxy | Yes, with HTTP or appropriate TCP/UDP |

How to identify roles when reading an architecture diagram:

1. **Component directly serving HTML/CSS/images?** Has the web server role.
2. **Component receiving requests for a website and calling APIs behind it?** Has the reverse proxy role.
3. **Component employee machines use to reach the Internet?** Is a forward proxy.
4. **Component choosing among multiple instances serving the same app?** Is performing load balancing.

A single component can satisfy multiple questions at once; in that case, name each **function** rather than forcing the system under a single label.

## 8. Combining Roles in an Nginx Deployment

Suppose an e-commerce service has:

- A static website served from `/srv/shop/frontend`.
- Two API instances at `10.0.0.21:8080` and `10.0.0.22:8080`.
- One public domain name `shop.example.test`.

Desired architecture:

```text
Browser ──> Nginx: shop.example.test
              ├── /assets/...  ──> static files at Nginx
              └── /api/...     ──> upstream api_pool
                                        ├── API 1
                                        └── API 2
```

Illustrative configuration:

```nginx
upstream api_pool {
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 80;
    server_name shop.example.test;

    root /srv/shop/frontend;
    index index.html;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

This configuration is intentionally written for a **single-page application (SPA)**, so requests not matching a static file fall back to `/index.html`. If not using an SPA, choose an appropriate `try_files` rule to avoid returning HTML for nonexistent paths.

Reading each path:

- `GET /assets/logo.svg`: Nginx serves the file directly → **web server**.
- `GET /api/products`: Nginx forwards to an instance in `api_pool` → **reverse proxy + load balancer**.
- `GET /cart`: Nginx returns `index.html` for the browser-side SPA to route → **web server**.

There is no forward proxy in this diagram. It only appears if the client or the client's network is configured to use an external proxy.

### Adding HTTPS/TLS

In production environments, the public entry point usually uses HTTPS. Inside the reverse proxy's `server` block, a basic TLS configuration looks like:

```nginx
listen 443 ssl;
ssl_certificate     /etc/nginx/tls/site.fullchain.pem;
ssl_certificate_key /etc/nginx/tls/site.key;
```

These three lines **illustrate configuration placement**: replace the certificate/key with real, valid files for the deployed domain; configure HTTP-to-HTTPS redirection and suitable TLS policies before public use.

When terminating TLS at Nginx, the **client → Nginx** segment is encrypted. The **Nginx → backend** segment is an independent connection: if `proxy_pass` uses `http://`, that segment is plain HTTP, whereas `https://` requires configuring TLS to the upstream appropriately. Protect internal connections according to your network model and security requirements.

When WebSocket is involved, do not use a plain HTTP proxy configuration unmodified and expect protocol upgrades to succeed by default: you must handle `Upgrade`, `Connection` headers, and related timeouts. For gRPC, the forwarding mechanism is `grpc_pass`, which has appropriate HTTP/2 requirements. These deeper configurations are covered in their respective hands-on lessons.

## 9. Practical Verification and Error Isolation

After creating the configuration file, the basic workflow on an Nginx host is:

```bash
sudo nginx -t
sudo nginx -s reload

curl -i -H 'Host: static.example.test' http://127.0.0.1/
curl -i -H 'Host: app.example.test' http://127.0.0.1/
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
```

The `curl` commands assume the corresponding `server_name` configurations are loaded on the **same machine** and the backends are running. `nginx -t` validates syntax and configuration loadability; reload only after validation succeeds. `.test` addresses are illustrative names for test environments; DNS configuration or the `Host` header/`--resolve` is required when testing locally.

To observe distribution between two backends, have each API return a distinct marker, such as an `X-Backend: api-1` or `X-Backend: api-2` header, then issue multiple requests:

```bash
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
```

Several consecutive requests hitting the same backend is not enough to prove the load balancer is broken: algorithms, weights, connections, worker count, and backend health all affect the outcome. To draw an accurate conclusion, inspect backend responses and logs across many requests.

| Symptom | Check first |
|---|---|
| `404 Not Found` | Did it match the right `server_name` and `location`? Are `root`/`try_files` right? Did the backend receive the expected URI? |
| `502 Bad Gateway` | Is the backend running, on the right host/port, using the right protocol, and reachable from Nginx? |
| `504 Gateway Timeout` | Is the backend responding slowly or not at all? What are the timeouts and network path? |
| Wrong client IP header | Is there a proxy/LB in front? Are the `X-Forwarded-For` chain and trusted proxy list configured properly? |
| Requests not balancing as expected | Does `upstream` have multiple healthy backends? What are weights, algorithm, affinity, and per-backend logs? |
| HTTPS to proxy works but backend fails | Is TLS terminated only at Nginx, or must Nginx also establish HTTPS to the backend? Are `proxy_pass` and upstream config suitable? |

Default logs are typically at Nginx's `access.log` and `error.log`, depending on OS and installation layout. To measure proxy performance, configure logs to record `$upstream_addr`, `$upstream_status`, `$request_time`, and `$upstream_response_time`. These values help determine which backend received the request and where time was spent.

For proxy errors, trace along three hops: **client → Nginx entry point → backend → return response**. Which hop fails determines whether to inspect DNS, virtual host, TLS, `location` routing, `upstream`, the application, or the network.

## 10. Selection Scenarios and Self-Check

**Scenario A:** A company needs to log and control which websites workstations access on the Internet. The primary component is a **forward proxy** because policy applies to client-side outbound traffic.

**Scenario B:** A website only has HTML, CSS, and images, with no API yet. An **Nginx web server** is enough to serve the content.

**Scenario C:** A website uses `/api` for an application on port 3000 and wants clients to connect over port 443. Use an **Nginx reverse proxy** and configure TLS at the entry point.

**Scenario D:** An API has four identical instances and needs requests split to scale. Use **load balancing**; if handled at HTTP, an Nginx reverse proxy with `upstream` can perform both roles.

**Scenario E:** You want to forward TCP to a group of non-HTTP services. Consider an **L4 load balancer** rather than expecting an HTTP reverse proxy to understand application paths.

Answer these questions yourself before moving on:

1. **Can a single Nginx instance be both a web server and a reverse proxy?** Yes. It can serve static files at `/assets/` and proxy `/api/` to a backend.
2. **Must a reverse proxy always be a load balancer?** No. A reverse proxy can forward to just one backend; load balancing requires a mechanism to choose among multiple targets.
3. **Can a standard HTTPS forward proxy read the `/orders` path inside a TLS tunnel?** No, if it only uses `CONNECT` to establish a tunnel and does not intercept the TLS session.
4. **Are two healthy backends enough to guarantee the website is always available?** No. The proxy entry point, network, shared data, and other dependencies can still cause outages.
5. **When Nginx reports `502`, what should you check first?** Check whether the backend configured in `proxy_pass`/`upstream` is running, reachable, and speaking the expected protocol.

The key takeaway when designing is **which side owns the proxy and what the proxy decides**: a web server provides content; a reverse proxy represents the service receiving requests; a forward proxy represents the client sending requests; a load balancer selects a backend. In Nginx, these roles are concretely expressed via `server`, `location`, `proxy_pass`, and `upstream`.
