# Core Terminology: Client, Server, Upstream, Downstream, Origin, and Virtual Host

In a web system, a request may travel through a browser, CDN, Nginx, application, and multiple internal services before producing a response. The same component sometimes acts as a **server** on one connection and a **client** on the next. Understanding these terms accurately is the foundation for configuring Nginx as a web server and reverse proxy, selecting virtual hosts, routing to upstreams, and troubleshooting errors.

This lesson belongs to the **Overview** chapter of the **NETWORK_PROXY_NGINX** module. Examples focus on Nginx; topics such as load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging are connected as needed to form a mental model before diving into individual configurations.

## 1. The Big Picture: Who Talks to Whom?

Consider a system serving the page `https://app.example.com/products/42`:

~~~mermaid
flowchart LR
    C["Browser\nClient"] -->|"HTTPS: request /products/42"| N["Nginx\nReverse proxy"]
    N -->|"Internal HTTP"| A["App A\nBackend"]
    N -.->|"May select"| B["App B\nBackend"]
    A --> D[("Database")]
    B --> D
~~~

In this example, the browser connects to Nginx. Nginx receives the request, selects a backend, forwards the request, and returns the backend's response to the browser. Nginx can simultaneously serve static files without calling a backend.

Two directions must be distinguished:

- **Request direction:** browser → Nginx → backend.
- **Response direction:** backend → Nginx → browser.

The arrows describe logical processing flow. Each hop can use a separate network connection, protocol, or security level. The browser using HTTPS **does not automatically** mean Nginx also uses HTTPS to connect to the backend.

| Term | Question to answer | Example in diagram |
| --- | --- | --- |
| **Client** | Which party initiates the request on the connection under consideration? | Browser is Nginx's client; Nginx is the backend's client. |
| **Server** | Which party receives and processes the request on that connection? | Nginx is the server to the browser; App A/B is the server to Nginx. |
| **Upstream** | Which system does Nginx send the request to for further processing? | App A and B. |
| **Downstream** | Which side faces the client receiving service from Nginx? | Browser; if a CDN sits in front of Nginx, the CDN is the direct downstream hop. |
| **Origin server** | Which component is the authoritative source providing the content/resource? | The application generating product data, or Nginx if it serves the original static file itself. |
| **Virtual host** | Which logical website/domain does the request belong to on Nginx? | `app.example.com` can be one virtual host. |

These roles describe **relationships between components**, not permanent labels on a machine.

## 2. Client and Server: Hop-by-Hop Roles

A **client** is the party sending a request, while a **server** is the party receiving, processing, and generating or forwarding the response. In HTTP, the browser might send:

~~~http
GET /products/42 HTTP/1.1
Host: app.example.com
Accept: application/json
~~~

Nginx receives the request at the IP address and port it listens on, e.g. `203.0.113.10:443`. As a reverse proxy, Nginx opens or reuses a connection to the backend, such as `127.0.0.1:3000`, and sends a corresponding HTTP request.

Therefore, for the exact same request:

1. On the **browser ↔ Nginx connection**, the browser is the client and Nginx is the server.
2. On the **Nginx ↔ application connection**, Nginx is the client and the application is the server.
3. If the application queries a database, the application in turn becomes the client of the database server.

The word **server** also carries several other meanings in Nginx documentation:

- **Host machine:** physical or virtual machine running services.
- **Server software:** the Nginx process or application process accepting requests.
- **Nginx `server { ... }` block:** configuration for a virtual server, usually corresponding to a website or group of domains.
- **`server` directive inside an `upstream` block:** a backend address Nginx can connect to.

Do not conflate these four meanings. One machine can run multiple processes, one Nginx process can serve multiple virtual hosts, and one upstream group can contain multiple backends.

### Where Does the Reverse Proxy Sit?

In the **reverse proxy** model, public clients connect to Nginx and usually do not know the internal addresses of backends. Nginx can decide where to forward the request based on domain name, path, or configuration policies. This creates a single entry point for TLS termination, access control, rate limiting, caching, or logging.

A **forward proxy** also sits in the middle, but typically represents the client side when clients want to access multiple destination servers. This distinction clarifies why in this lesson, the phrase "Nginx's client" usually refers to a browser, mobile app, or a proxy/CDN sitting in front of Nginx.

## 3. Upstream and Downstream: Two Views from a Proxy

### 3.1. Upstream

In a reverse-proxy context, **upstream** is the side to which Nginx forwards requests for processing. It can be an HTTP application, API, gRPC server, or another reverse proxy. An upstream is not necessarily a single physical machine; a single upstream name can represent a **group of multiple backends**.

Nginx uses the word `upstream` in two ways:

- **Networking concept:** the backend sitting behind Nginx in the request-processing chain.
- **`upstream name { ... }` configuration block:** defines a backend pool that `proxy_pass`, or corresponding directives like `grpc_pass`, can reference.

Example:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

Here `app_backend` is the **upstream group name**, and the two `server 127.0.0.1:...;` lines are its members. Nginx defaults to round-robin distribution when a group has multiple servers and no other load-balancing configuration is present. The backends must actually be listening at these addresses; merely declaring an upstream does not start the application.

You can also proxy directly without naming a group:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

In this example, `127.0.0.1:3000` is still the upstream architecturally, even without an `upstream` block. When `proxy_pass` has no URI part after the host and port as in the two examples above, Nginx forwards the request URI according to the proxy module's rules; using a trailing `/` after the address in `proxy_pass` can alter path mapping and should be evaluated separately when configuring `location`.

### 3.2. Downstream

**Downstream** is the side facing the client that receives responses from the proxy. For Nginx in the first example, the downstream side is the browser. If a CDN sits in front of Nginx, the CDN is Nginx's **direct** downstream hop; the browser is further out in the same direction.

~~~mermaid
flowchart LR
    U["User"] --> C["CDN"] --> N["Nginx"] --> A["Application"]
~~~

| Observed component | Its upstream | Its downstream |
| --- | --- | --- |
| CDN | Nginx (the source the CDN turns to when needed) | User's browser |
| Nginx | Backend application | CDN |
| Application | Possibly downstream APIs/services the application calls next | Nginx |

The terms "upstream" and "downstream" **depend on the point of observation**. Nginx is the CDN's upstream, while the CDN is Nginx's downstream. Do not think of "upstream" as data going up and "downstream" as data going down for all packets: both requests and responses travel in opposite directions across the same proxy chain.

In performance measurement, people typically distinguish:

- **Upstream response time:** time associated with Nginx receiving a response from the backend, such as the `$upstream_response_time` log variable.
- **Total request time:** time Nginx spent handling the client-side request, such as `$request_time`.

The two values can differ because client-side networking, data transfer, proxy processing, and other factors are involved. You cannot conclude the backend is slow solely from total client-side time.

## 4. Origin: Content Source and Avoiding Ambiguity

In HTTP and caching architectures, an **origin server** is the authoritative server providing a resource's content. When a proxy or CDN caches a copy, it can return responses from cache; when a refresh is needed, it goes back to the origin.

Example: a user requests `/products/42` through CDN → Nginx → application. If the application itself owns the data and generates the response for that path, the application is the content source at the end of the chain. In a CDN's configuration, **Nginx can also be declared as the "origin"** that the CDN connects to, even though Nginx proxies onward to the application. Thus, when reading CDN documentation, check whether "origin" means the host configured as the CDN's source or the component actually generating content.

For static assets, Nginx reads files under `root` itself and returns the response. In that case, Nginx directly serves as the origin server for those resources.

Three uses of the word **"origin"** must be distinguished:

| Context | What does "Origin" mean? | Example |
| --- | --- | --- |
| Origin server / CDN / cache | Server from which an intermediary fetches original or authoritative content. | Nginx or backend called by a CDN. |
| Browser web origin | The **scheme + hostname + port** tuple defining same-origin. | `https://app.example.com:443` differs from `http://app.example.com:80`. |
| HTTP `Origin` header | Header indicating the web origin that initiated a request in scenarios such as CORS. | `Origin: https://shop.example.com`. |

`Origin` is a header related to web origin policy, **not an upstream address** and not proof of which backend generated a response. This header must not be used as proof of client authentication.

### Origin and Cache

Suppose Nginx or a CDN has cached a copy of `/images/logo.png`. On a cache hit, the request can be served immediately without contacting the application or origin machine. On a cache miss or revalidation, the proxy reaches out to the upstream/origin as configured. Thus:

- **Upstream** answers *where the proxy connects*.
- **Origin server** answers *who the authoritative source of the resource is*.
- **Cache** answers *whether a stored copy can be used instead of contacting the source*.

The three concepts are often related, yet are not always the same entity.

## 5. Virtual Host: Multiple Websites on One Nginx

A **virtual host** (virtual server) is a website or group of domain names served through its own logical configuration. One Nginx process can listen on the same IP/port and choose configuration per request based on the hostname.

Example of two domains pointing to one IP:

~~~text
app.example.com      -> 203.0.113.10
static.example.com   -> 203.0.113.10
~~~

Nginx can serve both: the first name proxies to an application, while the second reads static files. **DNS** helps the client find the IP address to connect to; DNS itself **does not select** the virtual host block inside Nginx.

A minimal illustrative configuration in the `http` context:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

# Virtual host 1: proxy to application
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# Virtual host 2: Nginx serves static files directly
server {
    listen 80;
    server_name static.example.com;

    root /srv/www/static;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

**Assumptions of the example:** the config sits inside `http { ... }` or a file loaded by `http`; applications are running on ports 3000/3001; the `/srv/www/static` directory and appropriate read permissions exist. The example uses HTTP port 80 to focus on terminology; public websites normally require HTTPS configuration, certificates, and proper redirects.

How Nginx processes the request:

1. The client resolves the domain name and connects to the published IP and port.
2. Nginx accepts the request on a matching `listen` socket.
3. With HTTP/1.1, the name in the `Host` header is used to identify the virtual host; with HTTP/2 and HTTP/3, the corresponding HTTP authority is typically passed via the `:authority` pseudo-header.
4. Nginx selects the `server` block matching the address/port and hostname, then evaluates `location` **inside the chosen `server` block**.
5. `app.example.com` can be forwarded to `app_backend`; `static.example.com` is served from the filesystem.

If no name matches, Nginx uses the default virtual server for that `listen` address/port (which can be explicitly declared with `default_server`). An unmatched domain name **does not automatically** create a new virtual host.

### How Do Virtual Host, Host, and TLS SNI Differ?

Three elements often appear together yet operate at different layers:

| Component | Where does it live? | Role |
| --- | --- | --- |
| DNS (`A`/`AAAA`/`CNAME`) | Name resolution | Helps client find connection destination; does not decide `location`. |
| HTTP `Host` / `:authority` | HTTP request | Tells Nginx the requested HTTP website name to pick the right config. |
| TLS **SNI** | TLS handshake, before HTTP is read | Tells the server which TLS hostname the client intends to access, typically to select the certificate and TLS settings. |
| Nginx `server_name` | Virtual server config | Declares which names this `server` block accepts. |
| Nginx `location` | Inside virtual server | Chooses how to process the path after the virtual server context has been determined. |

With HTTPS, Nginx normally needs SNI to present the appropriate certificate **before** processing the HTTP request. Hence configuration and outcomes can be surprising if SNI, the hostname in the HTTP request, and the certificate are inconsistent. When testing HTTPS by IP, use a tool that sets the right hostname in both the TLS handshake and HTTP; changing only the `Host` header may not suffice.

### Distinguishing `server_name` from `upstream`

- `server_name app.example.com;` specifies the **website name requested by clients reaching Nginx**.
- `proxy_pass http://app_backend;` specifies the **destination behind Nginx**.
- `server 127.0.0.1:3000;` inside `upstream` is **a backend**, not a new virtual host.
- `location /api/` decides **path handling** inside the already selected virtual host.

Multiple virtual hosts can point to the same upstream, and one virtual host can use multiple upstreams for different paths.

## 6. Following a Request from Start to Finish

Consider the request:

~~~http
GET /products/42 HTTP/1.1
Host: app.example.com
~~~

Assume DNS records for `app.example.com` point to Nginx and both backends are healthy:

| Step | What happens | Related terms |
| --- | --- | --- |
| 1 | Browser finds the IP and connects to Nginx. | Browser = client; Nginx = server for this hop. |
| 2 | Nginx reads the requested website name. | Virtual host `app.example.com`. |
| 3 | Nginx matches `location /`, sees `proxy_pass`. | Request routing. |
| 4 | Nginx picks a backend in `app_backend` and sends the request. | Backend = upstream; Nginx = client of the backend. |
| 5 | Backend processes data and generates a response. | Backend may be the origin server for dynamic resources. |
| 6 | Nginx forwards the response back to the browser. | Browser sits downstream of Nginx. |

In a chain that includes a CDN, the CDN is the server to the browser yet a client to Nginx. When analyzing logs or drawing diagrams, always state **which connection is being observed** to avoid misassigning roles.

### Common Forwarded Headers

In the configuration example, Nginx sends several pieces of information to the backend:

- `Host: app.example.com`: website name the backend needs to know for routing, URL generation, or applying matching config.
- `X-Real-IP`: IP address of the peer connecting directly to Nginx per `$remote_addr`.
- `X-Forwarded-For`: list of addresses extended along the proxy chain to help trace client-side addresses.
- `X-Forwarded-Proto`: scheme of the connection Nginx received, typically `http` or `https`.

`X-Forwarded-*` headers can be supplied by the client or an upstream front proxy. When using them for security decisions, real client IP determination, or access control, **trust only explicitly configured trusted proxies** and account for the entire proxy chain. If Nginx sits behind a CDN or load balancer, default `$remote_addr` is usually that hop's IP, not necessarily the end-user IP.

## 7. Testing and Reading Logs to Identify Roles Accurately

Once a configuration similar to section 5 is loaded locally, validate syntax and reload:

~~~bash
nginx -t
nginx -s reload
~~~

Reload only after syntax validation succeeds, using permissions and service management appropriate for the runtime environment.

Use `curl --resolve` to simulate DNS pointing domains to Nginx at `127.0.0.1`. This lets you test HTTP virtual hosts on a local machine without editing public DNS:

~~~bash
curl -i --resolve app.example.com:80:127.0.0.1 \
  http://app.example.com/products/42

curl -i --resolve static.example.com:80:127.0.0.1 \
  http://static.example.com/
~~~

The first command hits virtual host `app.example.com` and attempts to connect to upstream `app_backend`. The second uses virtual host `static.example.com` to look up content in the static directory. Exact responses depend on the application and actual files present.

Useful Nginx variables when reading access logs:

| Variable | Meaning when observed |
| --- | --- |
| `$remote_addr` | IP of the peer connecting to Nginx, unless real-IP extraction via trusted proxies is configured. |
| `$host` | Hostname Nginx derives from the request or configuration according to this variable's precedence rules. |
| `$server_name` | Primary server name of the virtual server handling the request. |
| `$upstream_addr` | Address of the contacted backend, if any; may contain multiple addresses on retries. |
| `$upstream_status` | Status code received from the upstream, if any. |
| `$status` | Status code Nginx returned to the client. |
| `$request_time` | Client-side request processing time measured by Nginx. |
| `$upstream_response_time` | Time associated with receiving the response from upstream. |

Example log format declaration in the `http` context:

~~~nginx
log_format route_debug
    'client=$remote_addr host=$host server=$server_name '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';

access_log /var/log/nginx/route_debug.log route_debug;
~~~

When Nginx serves static files directly, upstream variables typically have no value (usually shown as `-`). When a request is proxied, `$upstream_addr` identifies which backend was contacted. If a request lands in the wrong virtual host, compare the domain sent by the client against `server_name`, `listen`, and default server configuration before inspecting the application.

### Three Common Misunderstandings

**Case A — Typing the IP into a browser shows a different website.** The browser sends a different hostname or none matching a configured name; Nginx may pick the default virtual host. Check `Host`/`:authority`, `server_name`, `listen`, and `default_server`.

**Case B — Nginx returns `502 Bad Gateway`.** This usually indicates Nginx encountered an error communicating with the upstream, such as the backend being down, refusing connections, or producing a protocol error. Check the endpoint in `proxy_pass`/`upstream`, network connectivity, Nginx error log, and backend status. A `502` does not by itself prove the backend is the system's sole "origin".

**Case C — Backend logs Nginx's IP instead of the user's.** The backend connection is initiated by Nginx, so the backend's peer IP is usually Nginx's IP. Information can be passed via appropriate headers, but the application must interpret headers against a trusted proxy list.

## 8. Self-Check

1. In the chain `browser → CDN → Nginx → API`, which component is Nginx a server to, and which component is Nginx a client to?
2. If `app.example.com` and `static.example.com` point to the same IP, what does Nginx rely on to serve different content?
3. Must `upstream app_backend` be a single machine or a single origin server?
4. When Nginx returns `/logo.svg` itself, must that request go to an upstream?
5. Why is adding only a `Host` header sometimes insufficient when testing an HTTPS virtual host?

**Suggested answers:** (1) Nginx is the server to the CDN and the client to the API; (2) the combination of `listen`, the HTTP request's hostname, and `server_name` config, plus SNI/certificate when using HTTPS; (3) no, it can be a group of multiple backends; (4) no, Nginx can act directly as the server serving the content; (5) because TLS SNI and certificate selection occur before Nginx processes HTTP.

When designing or troubleshooting a reverse-proxy diagram, identify the **connection hop under inspection**, **virtual host name requested by the client**, **upstream target Nginx calls**, and **actual source creating content**. Those four pieces of information ensure accurate use of client, server, upstream, downstream, origin, and virtual host across virtually all Nginx configurations.
