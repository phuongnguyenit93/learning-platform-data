# Relationship Between Listening Socket, Server Block, and Virtual Host

## 1. Three easily confused concepts

Suppose an Nginx machine has the IPv4 address `203.0.113.10` and serves two websites:

- `app.example.test`: forwards requests to a web application.
- `docs.example.test`: serves static documentation.

Both domains can point to **the same IP address**, clients connect to **the same port 443**, yet Nginx still returns the corresponding content for each website. This is achieved through the coordination of a **listening socket**, a **`server` block**, and a **virtual host**.

| Concept | Meaning | Question answered |
| --- | --- | --- |
| **Listening socket** | An operating system resource for Nginx to accept incoming connections to an address/port, with the appropriate transport protocol. | Over which **IP, port, and protocol** does the client connect to Nginx? |
| **`server { ... }` block** (*server block*, in HTTP context) | An Nginx configuration unit defining the conditions to receive requests and how to process them. | According to which **rule set** is the request processed? |
| **Virtual host** (*virtual server*, logical website) | A website or group of domain names distinguished and served on the same infrastructure. | Which **website** is the user accessing? |

**Core relationship:** multiple HTTP server blocks can declare the same listening address/port pair; Nginx selects the matching server block after knowing which address/port the request arrived on and which host name the client requested. A logical website may require multiple server blocks, for example one block to redirect HTTP and one block to serve HTTPS.

This lesson belongs to the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module. This knowledge is the foundation for configuring Nginx as a web server and reverse proxy, routing `location` to `upstream`, backend load balancing, setting up TLS/HTTPS, caching, WebSocket, gRPC, access control, and logging.

## 2. From network address to virtual host

Viewing a request layer by layer:

~~~mermaid
flowchart TB
    C["Client\napp.example.test"] --> DNS["DNS: resolve name to IP"]
    DNS --> TCP["Connect to Nginx\n203.0.113.10:443 (TCP)"]
    TCP --> S["Listening socket\nNginx accepts connection"]
    S --> H{"Determine virtual server\nSNI / HTTP host name"}
    H -->|"app.example.test"| A["server block: app"]
    H -->|"docs.example.test"| D["server block: docs"]
    H -->|"No matching name"| F["default server of address:port"]
    A --> LA["location /api/\nproxy_pass to backend"]
    D --> LD["location /\nserve static files"]
~~~

The diagram depicts the **logical processing flow**. Nginx does not necessarily create a separate OS socket for each server block. For HTTP server blocks sharing the same address/port, they typically share a listener; virtual server selection occurs at the HTTP processing layer and, for HTTPS, partially during the TLS handshake.

A request goes through main steps:

1. **DNS** (if used) helps the client find the destination IP. DNS does not directly specify an Nginx server block.
2. The client establishes a connection to the **IP address and port** Nginx is listening on. For regular HTTP/1.1/HTTP/2, this leg uses TCP; HTTPS also includes TLS.
3. Nginx determines the set of candidate virtual servers based on the **address/port receiving the connection**.
4. Nginx uses host name information at appropriate stages, such as **TLS SNI** or HTTP `Host`/`:authority`, to determine the virtual server configuration.
5. Once the HTTP server block is selected, Nginx evaluates **`location`** and performs processing: returning files, redirecting, proxying, or returning errors.

Therefore, **the path `/api/users` is not the first criterion to select a virtual host**. Nginx must know which server block the request belongs to before applying that block's `location` blocks.

## 3. Listening socket: address, port, and protocol

### 3.1. Distinguishing a listener from an accepted connection

In TCP networking, a server creates a **listening socket** to wait for new connections. When a client connects, the OS/Nginx manages the **accepted connection** separately from the listener. You can visualize it as:

~~~text
Listening endpoint: 203.0.113.10:443/TCP
       |
       +-- 198.51.100.25:53001 -> 203.0.113.10:443
       +-- 198.51.100.26:53002 -> 203.0.113.10:443
       +-- 198.51.100.27:53003 -> 203.0.113.10:443
~~~

The IPs above are illustrative addresses. All three clients connect to **one server-side endpoint**, but each TCP connection has its own source/destination address and port tuple. Nginx may handle these connections with different workers, while virtual host configuration is selected per request inside each connection.

**Do not confuse** the port Nginx receives from clients with the backend port. For example, if Nginx listens on `:443` and then `proxy_pass http://127.0.0.1:3000;`, `3000` is the **upstream** destination Nginx connects to, not the public port of the virtual host.

### 3.2. The `listen` directive

Inside an HTTP server block, `listen` declares how Nginx accepts connections:

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    # ...
}
~~~

This is the common way to listen for HTTP on port 80 on the IPv4 side under a standard setup. Some variants:

| Directive | Practical meaning |
| --- | --- |
| `listen 80;` | Listens on port 80, usually on the IPv4 wildcard address when no specific IP is given. |
| `listen 0.0.0.0:80;` | Listens on port 80 across all suitable local IPv4 addresses. |
| `listen 127.0.0.1:8080;` | Restricts the listener to the IPv4 loopback of the current host/container. |
| `listen 192.0.2.10:80;` | Targets a specific IPv4 address (the machine must have that address and matching network config). |
| `listen [::]:80;` | Declares a listener on the IPv6 wildcard address. |
| `listen 443 ssl;` | Accepts HTTPS/TLS connections over TCP on port 443 per the HTTP server's TLS config. |

`0.0.0.0` is a **local-side wildcard address** when binding a socket; it is not an address for Internet clients to access. `127.0.0.1` only allows loopback connections within the corresponding network namespace. If Nginx runs inside a container, `127.0.0.1` is the loopback of **the Nginx container**, not the host or a backend container by default.

Declaring `listen [::]:80;` is for IPv6. Depending on the `ipv6only` option and environment, an IPv6 listener may accept only IPv6 or have a different relationship with IPv4; to support both address families explicitly, configure and test **both IPv4 and IPv6** according to the actual platform.

### 3.3. Does one `listen` correspond to one physical socket?

**Do not infer the number of OS sockets from the number of `listen` lines.** Nginx optimizes how listeners are bound: multiple server blocks with the same address/port pair are usually grouped, and wildcard or specific address configs can affect actual socket counts. Options such as `bind` or `reuseport` also impact socket creation.

For instance, `reuseport` can cause Nginx to create separate listening sockets for each worker on the same address/port, based on OS support. Even though the number of OS sockets changes, the meaning of selecting a **virtual host by address/port and host name** remains the same. This is an advanced detail, not a reason to create extra server blocks.

To observe listening sockets:

~~~bash
sudo ss -ltnp
~~~

The `-l`, `-t`, `-n`, and `-p` flags respectively display TCP listeners, numeric addresses, and processes. For HTTP/3/QUIC (when supported by Nginx and configuration), QUIC uses **UDP**, so you must also inspect UDP listeners:

~~~bash
sudo ss -lunp
~~~

Having a listener on the machine does not guarantee external connections are permitted: firewalls, container port mappings, security groups, and load balancers still affect the client's path.

## 4. Server block: where an HTTP virtual server is declared

An **HTTP server block** is placed inside the `http` context:

~~~nginx
http {
    server {
        listen 80;
        server_name app.example.test;

        location / {
            return 200 "Hello from app\n";
        }
    }
}
~~~

This is an **illustrative structure of the main config file**. When placing content inside a file that is already `include`d inside `http { ... }`, write only `server { ... }`; do not nest another `http` block.

Inside a server block:

- `listen` determines the address/port the block can handle.
- `server_name` declares the HTTP host names the block matches.
- `location` defines how URIs are handled inside the selected server block.
- `root`, `try_files`, `proxy_pass`, TLS policies, headers, and access logs can be configured in the appropriate context.

Multiple server blocks can share `listen 80;`:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        return 200 "application\n";
    }
}

server {
    listen 80;
    server_name docs.example.test;

    location / {
        return 200 "documentation\n";
    }
}
~~~

Both blocks target one **listening endpoint**, but are distinguished by the request's host name. Changing the URL from `http://app.example.test/` to `http://docs.example.test/` makes the same IP/port return different content without changing backends or creating separate ports per website.

Several uses of the word "server" must be distinguished:

| Term in Nginx | Role |
| --- | --- |
| `server { ... }` inside `http` | HTTP virtual server / server block. |
| `server_name` | Host name used to match requests to an HTTP server block. |
| `server 127.0.0.1:3000;` inside `upstream` | Declares a **backend** of an upstream group. |
| Nginx server | Physical machine, VM, or container running the Nginx process. |

An upstream having multiple backends does not mean Nginx automatically has extra virtual hosts. Conversely, two virtual hosts can share one backend.

## 5. Server block selection process by address/port and hostname

Nginx processes HTTP requests through two key condition groups:

**Group 1 — destination address/port:** on which `listen` set was the connection accepted? Candidate server blocks are those matching that address/port.

**Group 2 — server name:** which hostname does the request want to reach? When the HTTP request carries `Host` (HTTP/1.1) or `:authority` (HTTP/2/HTTP/3), Nginx searches for a matching `server_name` among the candidate server blocks.

For HTTPS, there is also **TLS SNI** at the handshake stage; details are explained separately below.

### 5.1. `server_name` and matching styles

An example declaring a primary name and an alias:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;
    # ...
}
~~~

Both hostnames can enter the same server block. Nginx supports exact names, wildcard names, and regular expressions in `server_name` syntax:

~~~nginx
# Exact name:
server_name api.example.test;

# One-sided wildcard:
server_name *.example.test;

# Regular expression:
server_name ~^user[0-9]+\.example\.test$;
~~~

These are **independent example lines**, not three `server_name` lines to combine into one server block. When multiple names match within the candidate virtual server set, Nginx prioritizes in a defined order: **exact name**, **longest wildcard starting with `*`**, **longest wildcard ending with `*`**, then **first matching regular expression in configuration order**.

Therefore, avoid broad wildcards when exact names can be used; also check when different sites have overlapping name rules.

### 5.2. Select server block first, then evaluate `location`

Suppose two server blocks both have:

~~~nginx
location /api/ {
    # ...
}
~~~

A `GET /api/users` request with `Host: app.example.test` is handled according to the `location` **of the `app.example.test` server block**, and does not automatically run through the `location` of `docs.example.test`. `server_name` primarily distinguishes websites; `location` distinguishes paths and processing styles **within** that website.

Common diagnostic sequence:

1. Check whether the request arrives at the right IP and port.
2. Identify the default/candidate virtual servers for that address/port.
3. Check the hostname in the request and the names declared with `server_name`.
4. Determine which `location` is actually selected.
5. Check `root`, `proxy_pass`, `grpc_pass`, or how the response is generated.

Doing this in reverse easily leads to editing a `location` in a virtual host that the request **never actually entered**.

## 6. Default server: where requests go when no name matches

Within each listening group by **address/port**, Nginx has a default HTTP virtual server (*default server*). It can be declared explicitly:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    return 404 "Unknown host\n";
}
~~~

If a client sends a hostname that does not match the `server_name` of any candidate server block, Nginx uses the corresponding default server. Default server **is tied to `listen`**, not a global property across all domains on the machine.

Two important points:

- `default_server` is a **parameter of `listen`**. Do not put `default_server` in `server_name`.
- `server_name _;` is merely an **unusual name commonly used as a placeholder**. The `_` character **is not a special wildcard** and by itself does not make the block the default server.

If `default_server` is not explicitly declared, Nginx picks the default server according to the rules for that `listen` set, usually the first server block loaded for that address/port. Do not rely on file ordering to design security policies; declare an explicit default server when needed.

### Default server is per IP and port, not just per hostname

Example:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;
    return 404;
}

server {
    listen 127.0.0.1:8081 default_server;
    server_name _;
    return 403;
}
~~~

The same request with an unknown hostname can receive **404** on port 8080 and **403** on port 8081. These are two different listener sets with different default servers.

With configurations containing both IPv4 and IPv6, the corresponding `listen` groups must also be checked separately. On the same address/port, declaring **two** server blocks both with `default_server` will cause `nginx -t` to report a duplicate default server error.

### Requests without `Host`

HTTP/1.1 requires the `Host` header; missing or invalid requests may be rejected by Nginx. Some other request formats may not supply a hostname as expected. Selecting a server block with an empty name (e.g., `server_name "";`) is a special configuration case and depends on how the request is parsed.

Do not use a request lacking `Host` to draw conclusions about server selection rules for normal browsers. Test with requests that have an explicit host name.

## 7. Virtual host and server block are not necessarily a one-to-one relationship

In practical docs, people often call a `server` block "a virtual host." That phrasing is convenient, but conceptually, **a virtual host is a logical website/service**, whereas **a server block is a configuration unit**.

### One server block serving multiple hostnames

~~~nginx
server {
    listen 80;
    server_name docs.example.test www.docs.example.test;
    return 200 "Same documentation site\n";
}
~~~

Both hostnames are aliases within the same configuration. One server block suffices to handle both.

### One logical website using multiple server blocks

The website `app.example.test` often needs one HTTP block to redirect and one HTTPS block to serve content:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    return 301 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app.example.test.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.test.key;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Two server blocks can together represent **one** logical website, serving different endpoints and protocol stages. This is an **illustrative** configuration: certificate and key files must exist, the backend must be running, paths may vary by system; appropriate TLS policies are needed when deploying publicly.

### One listening socket serving multiple websites

One client-facing IP/port can serve multiple domains thanks to **name-based virtual hosting**. This does not require each domain to have its own IP or separate listener socket. However, if services must be separated by IP or port, you can also use **IP-based** or **port-based** virtual hosting via distinct `listen` lines.

~~~mermaid
flowchart LR
    S["127.0.0.1:8080\nSingle endpoint"] --> A["server app.example.test"]
    S --> B["server docs.example.test"]
    S --> D["default server"]
    T["127.0.0.1:8081\nAnother endpoint"] --> E["server admin.example.test"]
~~~

In practice, the diagram shows the logical relationship between listeners and candidate server blocks; the number of OS sockets can vary depending on how Nginx binds listeners.

## 8. HTTPS: SNI and HTTP Host play roles at two different times

With HTTPS, one must distinguish **selecting the certificate during the TLS handshake** from **routing the HTTP request after TLS decryption**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx :443
    participant B as Backend
    C->>N: TCP connect
    C->>N: TLS ClientHello (SNI: app.example.test)
    N-->>C: Matching TLS certificate if available
    C->>N: Encrypted HTTP request (Host / :authority)
    Note over N: Select HTTP processing by virtual server
    N->>B: Proxy request if location requires
    B-->>N: HTTP response
    N-->>C: HTTPS response
~~~

**TLS SNI (Server Name Indication)** is the name the client typically sends in ClientHello so the server can pick the right certificate when multiple HTTPS websites share an IP/port. This information arrives at a stage **before Nginx reads the HTTP request content**.

**HTTP `Host` or `:authority`** is the requested server name information at the HTTP layer. These two values are usually identical, but technically can be inconsistent. Nginx may use name information across multiple stages; some SSL directives are decided before the HTTP Host is known, and the server may reject invalid name combinations or cause errors such as certificate mismatch.

Therefore, when testing an HTTPS virtual host, **only changing the `Host` header in a request to an IP address does not guarantee proper testing of SNI and certificates**.

### Testing properly with hostname and SNI

When Nginx runs at `127.0.0.1:443` with a matching certificate:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

`--resolve` lets you specify the target IP for a hostname/port during testing while the URL still uses `app.example.test`. As a result, the client sends the appropriate server name in both TLS SNI and HTTP Host.

If using a private CA in a test environment, you can instruct curl to trust that CA:

~~~bash
curl -i --cacert /path/to/test-ca.pem \
  --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

Do not use certificate-verification-bypassing options as proof that a TLS configuration is correct.

You can observe the handshake independently of HTTP with:

~~~bash
openssl s_client -connect 127.0.0.1:443 \
  -servername app.example.test
~~~

To evaluate certificate validity, check the hostname, CA chain, and proper verification result, not merely seeing that a TLS connection was established.

### Same hostname on two ports can still be different websites

`https://app.example.test:443` and `http://app.example.test:80` pass through two different `listen` sets. A block on port 80 may redirect, while a block on 443 proxies to a backend. **Identical `server_name` values do not make two blocks share configuration or the same port.**

If deploying HTTP/3/QUIC, also note that QUIC uses UDP and requires a listener/configuration compatible with an Nginx build supporting HTTP/3. Do not deduce Nginx accepts QUIC merely because TCP port 443 is open.

## 9. Distinguishing Nginx ingress ports from upstream and location

A reverse proxy can accept client requests on one address/port and then send new requests to a backend on another address/port:

~~~mermaid
flowchart LR
    C["Client\napp.example.test:443"] -->|"HTTPS"| N["Nginx\nlisten 443 ssl"]
    N -->|"location /api/"| U["Upstream API\n127.0.0.1:3000"]
    N -->|"location /assets/"| F["Static files or cache"]
~~~

Simple HTTP example to observe this separation:

~~~nginx
upstream api_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://api_backend;
    }

    location /health-nginx {
        default_type text/plain;
        return 200 "Nginx alive\n";
    }
}
~~~

This example assumes it is placed in `http`, two HTTP backends exist on ports 3000/3001, and Nginx actually listens on port 8080. Understand the four layers:

1. `listen 8080;` governs the **client ↔ Nginx** side.
2. `server_name app.example.test;` selects the logical website within the matching server block group.
3. `location /api/` chooses how to process requests with matching URIs.
4. `proxy_pass http://api_backend;` selects the **Nginx ↔ backend** connection destination; `upstream` declares the backends in the group.

**Two backends are not two virtual hosts.** Backends do not need the site's public hostname, and clients do not need to know which port the backend listens on.

When enabling advanced features, virtual host selection rules remain similar:

| Feature | Relationship to server block and listener |
| --- | --- |
| **Load balancing** | Usually configures an `upstream` group in `http`, then references it from `location` via `proxy_pass`. |
| **Cache** | Configures cache zones in `http` and applies policies by `server`/`location`; does not create new virtual hosts. |
| **WebSocket** | Enters the HTTP/HTTPS virtual host, then `location` proxies protocol upgrade connections per proper config. |
| **gRPC** | Enters a listener supporting HTTP/2/TLS or appropriate protocol, then `grpc_pass` to the gRPC backend. |
| **Rate limiting** | Zones can be defined in `http` and `limit_req` applied at the appropriate server/location. |
| **Logging** | Can log selected virtual server name, client-requested host, and upstream to diagnose routing. |

When forwarded headers like `X-Forwarded-For` are needed, do not trust arbitrary values supplied by clients as security identity without defining a trusted proxy chain.

## 10. Practice: three server blocks, one address and port

Goal: directly observe one listener serving **two hostnames** and **one default server**. This lab requires no backend to eliminate application dependencies.

### 10.1. Environment preparation

Assume you have Nginx installed on Linux and permission to edit the lab environment config. Place **the three `server` blocks below inside the `http` context**; for example in a file `include`d by `http`, such as `conf.d/vhost-lab.conf` if your installation has `include /etc/nginx/conf.d/*.conf;`.

**Do not insert another `http { ... }` block** when the target file is already included inside `http`. If port 8080 already has other server blocks, pick a dedicated port and update the test commands consistently.

~~~nginx
# Receives requests with unmatched hostname on listener 127.0.0.1:8080.
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    default_type text/plain;
    return 404 "No matching virtual host\n";
}

# Application virtual host.
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    location / {
        default_type text/plain;
        return 200 "VHOST=app\n";
    }
}

# Documentation virtual host.
server {
    listen 127.0.0.1:8080;
    server_name docs.example.test;

    location / {
        default_type text/plain;
        return 200 "VHOST=docs\n";
    }
}
~~~

**Observation point:** all three blocks have `listen 127.0.0.1:8080;`. Nginx does not need three ports for three websites. Only the default block adds `default_server` to `listen`.

### 10.2. Validation and reload

For an Nginx service managed by systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Only reload **when `nginx -t` succeeds**. In containers or environments without systemd, use that environment's Nginx management mechanism. Do not reload a production instance without checking whether the test configuration conflicts with running sites.

Verify the listener on Linux:

~~~bash
sudo ss -ltnp
~~~

In the output, look for `127.0.0.1:8080`. If missing, check the service, config, and messages in the error log.

### 10.3. Send three requests to the same IP:port

~~~bash
# Host 1: application.
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/

# Host 2: documentation.
curl -i -H 'Host: docs.example.test' \
  http://127.0.0.1:8080/

# Unmatched: goes to default server.
curl -i -H 'Host: unknown.example.test' \
  http://127.0.0.1:8080/
~~~

Expected results:

| Request Host | HTTP status | Example body | Handling server block |
| --- | --- | --- | --- |
| `app.example.test` | `200` | `VHOST=app` | Application block |
| `docs.example.test` | `200` | `VHOST=docs` | Documentation block |
| `unknown.example.test` | `404` | `No matching virtual host` | Default server |

**All requests go to `127.0.0.1:8080`.** Differences in results come from the Host name and server block selection.

You can test equivalently with `--resolve` so URLs use hostnames:

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/

curl -i --resolve docs.example.test:8080:127.0.0.1 \
  http://docs.example.test:8080/
~~~

`--resolve` does not modify OS DNS; it instructs curl to use the specified name/address/port mapping for that test.

### 10.4. Experiment with changing port or address

In an isolated lab environment, try changing `listen 127.0.0.1:8080;` on **one** server block to `listen 127.0.0.1:8081;`, validate the config, and reload. Now the port-moved server block is no longer a candidate for requests arriving on `:8080`. A request carrying the right hostname but sent to the **wrong port** may still hit the default server or another server block for that port.

This proves that **the right hostname alone is not enough**: the address and port must match first.

If changing `127.0.0.1` to the machine's IP address, check that the address exists, bind permissions, firewall, and interface. Do not open lab listeners to the Internet without appropriate access policies.

## 11. Logging: proving which server block a request entered

When a website returns the wrong content, seeing the Nginx process `active` does not tell you where the request went. Log variables let you observe both the listener side and the virtual server:

| Variable | Information provided |
| --- | --- |
| `$server_addr` | Local address receiving the connection in the processing context. |
| `$server_port` | Local port on which Nginx received the request. |
| `$server_name` | Primary server name of the selected virtual server. |
| `$host` | Host inferred by Nginx from the request (with variable priority and fallback rules), not necessarily verbatim from the header. |
| `$http_host` | Value of the HTTP `Host` header if sent. |
| `$ssl_server_name` | SNI name received during the TLS handshake (may be empty if not applicable). |
| `$request_uri` | Original URI requested by the client, including query string if present. |
| `$upstream_addr` | Backend contacted, if the request was forwarded to an upstream. |
| `$status` | HTTP status code Nginx returned to the client. |

Example declaration in `http` context:

~~~nginx
log_format vhost_debug
    'local=$server_addr:$server_port '
    'host=$host http_host=$http_host '
    'sni=$ssl_server_name chosen=$server_name '
    'uri=$request_uri status=$status upstream=$upstream_addr';

access_log /var/log/nginx/vhost-debug.log vhost_debug;
~~~

If there is another `access_log` at the `server` or `location` level, check inheritance/logging behavior to know where requests are actually logged. Log files require an existing directory and write permissions.

An illustrative log line for an HTTP request to `app.example.test`:

~~~text
local=127.0.0.1:8080 host=app.example.test http_host=app.example.test sni=- chosen=app.example.test uri=/ status=200 upstream=-
~~~

`sni=-` matches an HTTP connection without TLS in this example; `upstream=-` because the response was returned directly with `return` rather than going through a backend. When routing via reverse proxy, `$upstream_addr` helps confirm which backend was selected.

Distinguish:

- **`$http_host`**: value the client sent in the Host header (may include port).
- **`$host`**: name normalized/inferred by Nginx per variable rules, with possible fallback.
- **`$server_name`**: primary name in the selected virtual server's configuration.
- **`$ssl_server_name`**: TLS SNI information; not a guaranteed copy of Host.

Comparing these values can reveal requests sent to the right socket with the **wrong hostname**, or TLS SNI differing from HTTP Host.

## 12. Common errors and reasoning

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| Accessing a new hostname shows the default page | Name does not match `server_name` in the `listen` set; request hits wrong IP/port; new block not loaded | Check DNS/connection target, `listen`, `server_name`, `nginx -T`, and request Host. |
| Two domains always show the same website | Both enter default server or same block with multiple `server_name` entries | Check `$server_name` in logs, actual name in request, and block contents. |
| `curl` to `127.0.0.1:8080` works but other machines cannot connect | Listener binds loopback only; or firewall/network blocks | Check `ss -ltnp`, `listen` address, port mapping, and firewall. |
| Config reports `duplicate default server` | Multiple blocks marked default for one address/port group | Keep only one appropriate `default_server` per group. |
| Warning `conflicting server name ... ignored` | Conflicting virtual server names on the same `listen` group | Check included files and duplicate `server_name` definitions. |
| HTTPS access receives another site's certificate | TLS SNI or certificate/default server config mismatch | Test with `curl --resolve`, inspect SNI, certificate, and `listen 443 ssl`. |
| `nginx -t` passes but `502 Bad Gateway` occurs | Server block received the request but upstream failed or is unreachable | Check `proxy_pass`, backend status, error log, `$upstream_addr`. |
| Domain works over HTTP but fails over HTTPS | Block exists for port 80 but missing/misconfigured block for port 443 or TLS | Check TCP 443 listener, certificate, SNI, and firewall. |
| IPv4 works, IPv6 fails | Missing IPv6 listener, wrong DNS AAAA, or IPv6 firewall | Check `listen [::]:...`, `ss`, AAAA, and IPv6 network path. |
| Right Host but wrong `location` | Location matching rules or URI transformation issue | Verify server block first, then inspect `location` and actual URI. |
| Request blocked by Nginx even though backend is healthy | Default server, access control/rate limit policy, or error-returning location | Check status and logs in selected block; review `allow`, `deny`, `limit_req`. |
| Everything looks right in files but no changes take effect | Edited file not included or wrong Nginx instance reloaded | Use `nginx -T`, `nginx -t`, unit/process, and reload logs. |

### Two important mental traps

**Trap 1 — "Once `server_name` is declared, any port will accept it."** A server block is only a candidate on the addresses/ports covered by its `listen`. If a block has `listen 8080;`, requests arriving on `:443` are handled by the `:443` server block set and do not automatically jump to the port 8080 block just because the hostname matches.

**Trap 2 — "Every virtual host must have its own socket."** Name-based virtual hosting allows multiple websites to share a single endpoint. Conversely, one site may need multiple listeners, such as HTTP port 80 and HTTPS port 443. Keep **network socket**, **configuration server block**, and **logical website** clearly separated.

## 13. Reasoning exercises

**Exercise 1.** Three blocks share `listen 80;`, respectively having `server_name a.example.test`, `server_name b.example.test`, and a `default_server` block. A client connects to the same IP/port and sends `Host: a.example.test` then `Host: other.example.test`. Which block handles each request?

**Exercise 2.** Website `app.example.test` has one `listen 80` block redirecting to HTTPS, and one `listen 443 ssl` block proxying to a backend. How many logical websites and how many server blocks are there?

**Exercise 3.** You create a block `listen 127.0.0.1:8080; server_name api.example.test;`. A colleague on another machine cannot connect to public-IP:8080, even though you curl localhost successfully. Why?

**Exercise 4.** A client uses `https://docs.example.test/` but you only configured `listen 80; server_name docs.example.test;`. Will Nginx automatically accept HTTPS on port 443?

**Exercise 5.** A request to `app.example.test` returns 502. In what order should you check to tell whether the error is in the virtual host or the backend?

**Exercise 6.** Why is `server_name _;` insufficient to create a default server, and what must be explicitly declared?

**Exercise 7.** On an HTTPS IP/port, the client's SNI is `a.example.test` while the HTTP Host sends `b.example.test`. Can one assume both the certificate and HTTP processing will follow `b.example.test`?

**Exercise 8.** When Nginx listens on both IPv4 and IPv6, why is testing only `curl http://127.0.0.1:8080` insufficient to prove IPv6 clients can access it too?

### Reference answers

1. The request with `Host: a.example.test` enters the `a.example.test` block; the other unmatched hostname goes to the default server of that `listen` set.
2. One logical website and two HTTP server blocks, typically serving separate HTTP and HTTPS stages.
3. `127.0.0.1` is loopback; that listener does not bind the public address. Firewall and port mapping also need to be checked.
4. No. There must be an appropriate HTTPS listener/configuration on the target port, along with TLS certificates and deployment prerequisites.
5. Verify address/port, `Host`/SNI, `server_name`, `location`; then inspect `proxy_pass`, `$upstream_addr`, connectivity/backend, and error logs.
6. `_` is just a name commonly used as a placeholder. Use `listen ... default_server;` to explicitly mark the default for the desired address/port group.
7. No. SNI is used during the TLS handshake before HTTP Host is read; mismatches can cause wrong certificates or be handled/rejected per configuration.
8. Because IPv4 and IPv6 use listeners, network addresses, and firewall policies that can differ; you must test the IPv6 address and verify the corresponding listener.

When deploying a virtual host, ask yourself in order: **Which IP/port/protocol does the client connect to? Which server block does Nginx select? Which `location` does Nginx select? Does the request continue to a backend or is it returned directly by Nginx?** These four questions clearly separate causes across connection, TLS/hostname, HTTP routing, and upstream layers — the foundation for running Nginx as a web server and reverse proxy verifiably.
