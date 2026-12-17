# Proxying to IP Addresses, DNS Names, and Unix Domain Sockets

## 1. Three Ways Nginx Connects to a Backend

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a **web server and reverse proxy**: accepting HTTP/HTTPS from clients, selecting virtual hosts and locations, forwarding to upstreams, load balancing, logging, and handling errors. Nginx can forward to a backend via an **IP address**, a **DNS name**, or a **Unix domain socket**. That choice affects deployability, updating backend addresses, permissions, TLS handling, and troubleshooting.

Suppose a client sends:

~~~http
GET /api/orders/42?lang=vi HTTP/1.1
Host: shop.example.test
~~~

Nginx can connect to the same application in one of three ways:

~~~text
1. IP/TCP:             127.0.0.1:3000
2. DNS/TCP:            api.internal.example:3000
3. Unix domain socket: /run/myapp/api.sock
~~~

On the client side, the entry point can still be **https://shop.example.test/api/orders/42?lang=vi**. The difference lies in **how Nginx workers connect to the backend**.

~~~mermaid
flowchart LR
    C["Client<br/>HTTPS request"]
    N["Nginx<br/>reverse proxy"]
    I["IP Backend<br/>127.0.0.1:3000"]
    D["DNS Backend<br/>api.internal.example:3000"]
    U["Unix Socket Backend<br/>/run/myapp/api.sock"]
    C --> N
    N -->|TCP| I
    N -->|DNS then TCP| D
    N -->|AF_UNIX| U
~~~

The diagram shows three **connection options**, not that each request is sent simultaneously to all three targets. Nginx chooses an upstream based on the location configuration and upstream group rules.

### Learning Objectives

After this lesson, you will be able to:

- Configure **proxy_pass** to IP addresses, DNS names, and Unix domain sockets.
- Explain the difference between DNS resolution at configuration load time and dynamic resolution at runtime.
- Distinguish **connection destination**, **Host header**, and **hostname used for TLS verification**.
- Predict the URI path received by the backend when **proxy_pass** includes or omits a URI part.
- Use **upstream** to group backends and reduce configuration duplication.
- Test TCP connectivity, DNS, local sockets, and troubleshoot **502/504** errors using logs.

## 2. General Structure of a Reverse Proxy

An Nginx HTTP reverse proxy can consist of:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://app_backend;
        }
    }
}
~~~

Here:

1. Nginx accepts requests on port **8080** and selects a server by listening address/port and hostname.
2. **location /api/** matches URI paths with the **/api/** prefix.
3. **proxy_pass** instructs workers to open or reuse a connection to a target belonging to **app_backend**.
4. The worker sends the HTTP request to the backend and forwards the response back to the client.

An **upstream** block configures a backend group, **not a second proxy process**. Nginx workers make the connections directly. The group name **app_backend** is an internal logical name in Nginx, distinct from a DNS name.

### Components Often Confused

| Component | Example | Role |
| --- | --- | --- |
| **Client-facing host** | shop.example.test | Name clients use to reach Nginx. |
| **Listening socket** | 0.0.0.0:8080 | Address/port where Nginx accepts client connections. |
| **Backend endpoint** | 127.0.0.1:3000 | Address/port where Nginx connects to the application. |
| **Upstream name** | app_backend | Name of the backend group in Nginx config. |
| **Outbound Host header** | shop.example.test | Hostname the backend app receives in the HTTP header; configurable. |
| **URI sent to backend** | /api/orders/42?lang=vi | Request path the backend receives; affected by proxy_pass/rewrite. |

Swapping an IP for DNS or a Unix socket does not automatically change the HTTP Host header or request URI to match the app's needs. Design all three parts: **connection target, HTTP headers, and request path**.

## 3. Proxying Directly to an IP Address

### 3.1. IPv4 Configuration

With an HTTP backend already listening at **127.0.0.1:3000**, you can use:

~~~nginx
server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

The URL in **proxy_pass** contains:

~~~text
http://127.0.0.1:3000
|      |         |
scheme  IP      port
~~~

- **http://** states that Nginx communicates with the backend over HTTP. This is independent of clients connecting to Nginx via HTTPS.
- **127.0.0.1** is the loopback address within **the network namespace of the Nginx process itself**.
- **3000** is the port on which the backend must be listening and accepting connections.

Without a URI part after the port, Nginx normally forwards the original URI to the backend if no rewrite occurred. For example, **/api/orders/42?lang=vi** passes through with the **/api/** prefix intact.

### 3.2. When Is an IP Appropriate?

IP configuration is typically appropriate when the backend resides on the same host, uses static addresses, or connects to a stable service with managed IPs. Its advantage is avoiding DNS lookup for a static target. Conversely, whenever the backend changes IP, the configuration or upstream management mechanism must be updated.

**Understanding `127.0.0.1` in containers:** if Nginx runs in container A and the backend runs in container B, **127.0.0.1** inside the Nginx container points to **container A**, usually not container B. When two containers share an appropriate container network, use the service name or platform-provided address.

An IP configuration may work when tested on a host yet fail when moved into Docker/Kubernetes due to network namespace separation. Do not randomly alter firewalls or ports before confirming where Nginx and the backend actually run.

### 3.3. IPv6 and Non-Loopback IPs

When connecting to IPv6 directly in a URL, wrap the IPv6 address in square brackets to separate it from the port colon:

~~~nginx
location /api/ {
    proxy_pass http://[::1]:3000;
}
~~~

This example only works if the backend actually listens on IPv6 loopback **::1**. For private IPs in an internal network, substitute the proper backend address and verify firewall rules, routes, and ACLs. An IP address does not prove the backend is trusted; network controls and upstream TLS may still be required.

## 4. Proxying to a DNS Name

DNS names let you configure by **service name** instead of hardcoding an IP:

~~~nginx
server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api.internal.example:3000;
    }
}
~~~

Assume **api.internal.example** is configured in the deployment environment's internal DNS. The name does not automatically exist merely by appearing in nginx.conf.

Conceptual processing flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant D as DNS resolver
    participant B as Backend
    C->>N: GET /api/orders
    Note over N,D: Name is resolved per configuration mechanism
    N->>D: Query api.internal.example (when lookup is needed)
    D-->>N: Backend IP
    N->>B: TCP connection to IP:3000
    B-->>N: HTTP response
    N-->>C: HTTP response
~~~

The DNS diagram is **conceptual**: with static hostnames, Nginx typically resolves the name at config load time, so **there is not a fresh DNS query per request**. With dynamic resolution, DNS queries and caching follow the resolver mechanism and validity TTL.

### 4.1. Static DNS Names: Typically Resolved at Startup or Reload

In a traditional setup:

~~~nginx
http {
    upstream api_pool {
        server api.internal.example:3000;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

Static backend hostnames are normally resolved when Nginx parses/loads configuration. Consequences:

- If DNS cannot resolve at startup or config validation time, you may see errors like **host not found in upstream**.
- If the DNS address changes while Nginx stays running, a static upstream group may continue using the previously resolved IP until configuration is reloaded or a separate DNS-refresh mechanism is used.
- A DNS record returning multiple addresses does not mean Nginx runs active health checks like a dedicated load balancer; check load-balancing and retry behavior for your version.

**Key question:** when you update a DNS record, does Nginx automatically switch to the new IP? The answer depends on the **resolution mechanism** in the configuration, not whether the name has an internal or public suffix.

### 4.2. Dynamic Resolution When the `proxy_pass` Target Contains Variables

When runtime name resolution is needed, one technique combines **resolver** with an Nginx variable:

~~~nginx
http {
    # Replace 10.0.0.53 with a DNS resolver actually reachable from Nginx.
    resolver 10.0.0.53 valid=30s ipv6=off;
    resolver_timeout 5s;

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            set $backend_address "api.internal.example:3000";
            proxy_set_header Host $host;
            proxy_pass http://$backend_address;
        }
    }
}
~~~

When **proxy_pass** must look up a hostname constructed via variables that does not match a defined upstream group name, Nginx uses the configured **resolver** to resolve it. **valid=30s** sets how long results stay valid in Nginx's resolver cache; it does not mean every request runs a DNS lookup. **ipv6=off** in the example restricts lookups to IPv4, not as a universal recommendation to disable IPv6.

Points to note:

1. **10.0.0.53 is illustrative only**; use the DNS server matching the current network. In Docker, internal DNS may use a runtime-provided address, but do not apply Docker's address to other environments.
2. When using **variables in proxy_pass**, URI processing rules differ significantly if you include a URI part in the directive. Never add a trailing **/** out of habit; verify which path the backend actually receives.
3. Without a proper resolver, logs may report **no resolver defined to resolve ...** and requests fail with a gateway error.
4. Dynamic DNS targets do not guarantee the backend is healthy. Once DNS returns a new address, Nginx still has to connect, handle timeouts, and process HTTP errors per config.
5. Never take an arbitrary hostname from client-controlled queries/headers and interpolate it directly into proxy_pass: that can open **server-side request forgery (SSRF)** risks or unintended forwarding to internal networks.

Some Nginx versions support **server ... resolve** inside upstream combined with a shared memory zone and resolver. Support varies by version/edition; if you want dynamic IP updates while retaining upstream group features, check documentation for your Nginx version before applying.

### 4.3. Host Machine DNS and Nginx's DNS Resolver Are Not Always the Same

For example, **getent hosts api.internal.example** on Linux checks OS hostname resolution, whereas **resolver** configured inside Nginx sends DNS queries directly to the specified server. They can differ in data sources, caches, and network paths. Do not conclude "DNS definitely works inside Nginx" simply because a DNS command succeeded on the admin's shell.

### 4.4. DNS Does Not Dictate the HTTP Host Header

Suppose Nginx connects to **api.internal.example:3000** while the client requests **shop.example.test**. The two names serve distinct functions:

- **api.internal.example** locates the backend connection address.
- **shop.example.test** is the host the client used when calling Nginx.
- **Host header** sent by Nginx to the backend depends on **proxy_set_header Host ...**, and is not automatically overwritten by DNS resolution.

If the backend accepts multiple virtual hosts, decide explicitly whether it expects the public Host or an internal name.

## 5. Proxying to a Unix Domain Socket

### 5.1. What Is a Unix Domain Socket?

A **Unix domain socket (UDS)** is an inter-process communication mechanism on the same OS (or shared socket environment) using a local socket path. Instead of a TCP connection to **127.0.0.1:3000**, Nginx connects to a path such as **/run/myapp/api.sock**.

Suppose the backend application is configured to listen for HTTP on a Unix socket:

~~~text
Backend listen: /run/myapp/api.sock
Nginx connect:  /run/myapp/api.sock
Client URL:     http://shop.example.test:8080/api/orders
~~~

The socket path is an **IPC endpoint**, not a web content directory or a regular file where Nginx writes HTTP bodies.

UDS fits well when Nginx and the app share a host, when you want to avoid opening extra TCP ports, or when using an app/gateway deployed with local sockets. However, two isolated containers cannot automatically see each other's sockets; sharing UDS requires compatible volume mounts and permissions.

### 5.2. Recommended: Declaring the Unix Socket in Upstream

Clear, maintainable approach:

~~~nginx
http {
    upstream local_api {
        server unix:/run/myapp/api.sock;
    }

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://local_api;
        }
    }
}
~~~

Nginx connects to **/run/myapp/api.sock** and exchanges HTTP over the local socket. The **http://** scheme in **proxy_pass** indicates the application-layer HTTP protocol; referencing an upstream name lets the underlying backend address be a Unix socket.

From the client's perspective, **/api/orders** remains a normal HTTP URI. Nginx can forward it to the backend with the **/api/** prefix intact if proxy_pass omits a replacement URI and no rewrite occurs. Verify which routes the application listens for.

### 5.3. Direct `proxy_pass` Syntax to a Unix Socket

Nginx also supports a direct Unix socket URL syntax:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_pass http://unix:/run/myapp/api.sock:/;
}
~~~

In this syntax:

~~~text
http://unix:/run/myapp/api.sock:/
       |---- socket path ----| URI /
~~~

The **:** before the trailing **/** separates the Unix socket path from the URI part used in proxy_pass. Because the location is **/api/** and proxy_pass has the **/** URI part, request **/api/orders** is normally forwarded to the backend as **/orders**, matching prefix replacement with TCP backends.

The difference between the two examples is intentional:

- **proxy_pass http://local_api;**: no replacement URI, normally keeps **/api/**.
- **proxy_pass http://unix:/run/myapp/api.sock:/;**: has URI part **/**, normally strips the **/api/** prefix.

For systems that benefit from separating connection details from path handling, defining **upstream local_api** is generally easier to read and extend.

### 5.4. Unix Socket Permissions

Pathname Unix sockets are governed by filesystem permissions and OS security mechanisms:

- The socket file must exist with the backend listening; Nginx does not create backend sockets.
- **Nginx workers** need permission to connect to the socket and traverse parent directories.
- The backend needs permission to create the socket in the target directory, and must clean up stale sockets if required by its startup workflow.
- SELinux/AppArmor, service manager sandboxing, or container security profiles can block connections even when file mode bits look permissive.

Verification commands on Linux:

~~~bash
# Inspect socket file and permissions along the path.
ls -l /run/myapp/api.sock
namei -l /run/myapp/api.sock

# List listening Unix sockets.
sudo ss -xlpn

# Inspect Nginx processes and actual worker user.
ps -o pid,ppid,user,cmd -C nginx
~~~

Never fix socket permission errors by blindly setting **777**. Grant access to the appropriate group, inspect parent directory permissions, and verify OS security policies.

### 5.5. Testing the Backend Directly Over a Unix Socket

If the backend serves HTTP on the socket and your curl build supports Unix sockets:

~~~bash
curl --unix-socket /run/myapp/api.sock \
  -i http://localhost/health
~~~

In this command, **localhost** supplies the HTTP request's host part; the actual connection goes to **/run/myapp/api.sock** via **--unix-socket**, not TCP to localhost. If the application requires a specific Host, set the Host header explicitly.

Some applications use Unix sockets for non-HTTP protocols; Nginx **proxy_pass http://...** only works when the listener speaks a protocol compatible with the HTTP proxy module.

## 6. Comparing IP, DNS, and Unix Sockets

| Criterion | IP/TCP | DNS/TCP | Unix Domain Socket |
| --- | --- | --- | --- |
| Example endpoint | 127.0.0.1:3000 | api.internal.example:3000 | /run/myapp/api.sock |
| Connection scope | Same host or over IP network | Same host or over IP network after name resolution | Typically same host / shared socket space |
| DNS dependency | None for literal IP | Yes | None |
| When backend moves address | Must update config/target IP | Can update DNS, but must know when Nginx refreshes | Same pathname can be recreated by backend |
| Access control | Firewall, bind address, network, and app | Same as TCP/IP plus DNS security | Socket/directory permissions, sandbox, and app |
| Observability tools | **ss -lntp**, TCP curl | DNS lookup, **ss -lntp**, curl | **ss -xlpn**, ls/namei, curl --unix-socket |
| Common pitfalls | Wrong IP/port, firewall, namespace | Unresolved DNS, stale IP, wrong resolver | Missing socket, permission denied, unmounted volume |
| Best fit | Stable backend or same-host TCP | Relocatable backends, service discovery | Local backend using IPC socket |

Never claim a Unix socket is always faster than TCP loopback across every workload. Performance depends on the application, OS, serialization cost, connection count, and operational environment; only benchmarking justifies conclusions.

**Architectural choice:** for distributed application replicas or orchestrated containers, DNS service names are typically convenient; for a backend on the same machine, loopback IP or Unix socket can both fit well. No single option is optimal for every system.

## 7. Connection Target Is Distinct from the URI the Backend Receives

When switching a proxy target from IP to DNS or Unix socket, the URI can still be modified by **proxy_pass** syntax. Consider:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        # No URI part in proxy_pass.
        location /original/ {
            proxy_pass http://api_pool;
        }

        # "/" URI part in proxy_pass.
        location /stripped/ {
            proxy_pass http://api_pool/;
        }
    }
}
~~~

| Client Request | Location | Configuration | URI Backend Typically Receives |
| --- | --- | --- | --- |
| /original/users?id=1 | /original/ | **proxy_pass http://api_pool;** | /original/users?id=1 |
| /stripped/users?id=1 | /stripped/ | **proxy_pass http://api_pool/;** | /users?id=1 |

- When **proxy_pass** has no URI part, Nginx normally forwards the original URI if no rewrite occurred.
- When **proxy_pass** has a **/** URI part in a prefix location, Nginx replaces the matched normalized prefix with that URI.
- Query strings are preserved in these typical cases.
- With **rewrite**, regex locations, named locations, or variables in proxy_pass, URI rules have exceptions; verify specifically.

URI replacement applies equally across **IP**, **DNS**, and **Unix socket**: choosing backend transport and choosing path rewriting are two separate decisions.

### Example Combining All Three Targets

~~~nginx
http {
    upstream by_ip {
        server 127.0.0.1:3001;
    }

    upstream by_dns {
        server api.internal.example:3002;
    }

    upstream by_socket {
        server unix:/run/myapp/api.sock;
    }

    server {
        listen 8080;
        server_name proxy.example.test;

        # All three locations strip the outer prefix.
        location /ip/ {
            proxy_pass http://by_ip/;
        }

        location /dns/ {
            proxy_pass http://by_dns/;
        }

        location /socket/ {
            proxy_pass http://by_socket/;
        }
    }
}
~~~

For **GET /ip/health**, **GET /dns/health**, or **GET /socket/health**, each backend normally sees **GET /health**. Actual results depend on whether the backend is listening, DNS resolves, and the socket exists with valid permissions.

This is a learning example comparing transports, **not** a production configuration without logging, timeouts, TLS/ACLs, and backend handling.

## 8. Host Header, IP Address, and Upstream TLS

### 8.1. The Host Header Is Not the Socket Address

If a client calls Nginx using **shop.example.test** and Nginx proxies to **127.0.0.1:3000**, the application may need the public hostname. Then configure:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:3000;
}
~~~

**$host** typically reflects the request host per Nginx rules. With **proxy_set_header Host $host**, the backend receives the client-side Host rather than `127.0.0.1`. Conversely, if the backend requires an internal virtual host, send an allowed internal Host such as **api.internal.example**, or use **$proxy_host** in an appropriate context.

When Host is not overridden, Nginx HTTP proxy defaults to `$proxy_host`; never guess which Host the backend receives solely from the client URL. Check actual configuration and inspect backend/logs.

**Security note:** client-supplied Host headers can be abused if the application uses them to build redirects/links or make authorization decisions; restrict valid hosts and configure an appropriate default server.

### 8.2. Client HTTPS Does Not Imply Backend HTTPS

There are two connection hops:

~~~text
Client -- HTTPS/TLS --> Nginx -- HTTP or HTTPS/UDS --> Backend
~~~

If Nginx terminates TLS on port 443 yet proxies to **http://127.0.0.1:3000**, the Nginx-to-backend connection is HTTP. That may fit a local backend or trusted network, but it is not end-to-end TLS.

To have Nginx encrypt and verify the connection to a backend by DNS name:

~~~nginx
location /secure-api/ {
    proxy_pass https://api.internal.example:8443;

    # SNI and backend certificate verification.
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

This example assumes the backend has a certificate signed by the CA in the trust file and matching **api.internal.example**. The CA file must exist and be readable, and DNS/port 8443 connectivity must work.

When proxying TLS over an **IP address** while the backend certificate is issued for a **DNS name**, override the verification/SNI name with an appropriate directive such as **proxy_ssl_name api.internal.example;**, while enabling **proxy_ssl_server_name on** and **proxy_ssl_verify on**. Sending a different HTTP Host header does not adjust the name verified in TLS.

Avoid disabling **proxy_ssl_verify** to mask name/cert mismatches in production. If the backend uses gRPC, use **grpc_pass** and the gRPC module's TLS directives rather than assuming HTTP **proxy_pass** handles every protocol.

## 9. Practical Configuration Example with Logging and Timeouts

This lab compares all three backend types through one Nginx instance. Assumptions:

- HTTP backend 1 listens on **127.0.0.1:3001**.
- HTTP backend 2 resolves at **api.internal.example:3002** with working TCP connectivity.
- HTTP backend 3 listens on Unix socket **/run/myapp/api.sock**, accessible to Nginx workers.
- The practitioner can edit Nginx configuration and the log directory already exists.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format backend_trace
        '$remote_addr "$request" status=$status '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'connect=$upstream_connect_time response=$upstream_response_time '
        'request_time=$request_time';

    upstream ip_api {
        server 127.0.0.1:3001;
    }

    upstream dns_api {
        server api.internal.example:3002;
    }

    upstream uds_api {
        server unix:/run/myapp/api.sock;
    }

    server {
        listen 8080;
        server_name proxy.example.test;

        access_log /var/log/nginx/backend-trace.log backend_trace;

        # Common headers inherited by locations unless a location
        # declares its own proxy_set_header.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok";
        }

        location /ip/ {
            proxy_pass http://ip_api/;
        }

        location /dns/ {
            proxy_pass http://dns_api/;
        }

        location /socket/ {
            proxy_pass http://uds_api/;
        }
    }
}
~~~

In this example, **proxy_set_header** at the **server** level is inherited by the three proxy locations because none of them declare `proxy_set_header`. If a location adds any **proxy_set_header**, module inheritance rules drop the parent header group; redeclare all needed headers there or include a standard header snippet.

**Timeout boundaries:** **proxy_connect_timeout** covers establishing the connection; **proxy_send_timeout** limits wait time between successive writes to the upstream; **proxy_read_timeout** limits wait time between successive reads from the upstream. They do not mean the entire request must complete within that total elapsed time.

### 9.1. Step-by-Step Verification

~~~bash
# 1) Validate configuration before loading.
sudo nginx -t

# 2) Inspect loaded configuration, including included files.
sudo nginx -T

# 3) Once nginx -t passes, reload in an authorized environment.
sudo nginx -s reload

# 4) Send requests to Nginx to test each target.
curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/ip/health

curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/dns/health

curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/socket/health
~~~

The last three requests are designed so the backend sees **/health** (without **/ip/**, **/dns/**, or **/socket/**). If the **/health** route does not exist on the backend, the app may return 404 even though Nginx forwarded correctly.

Do not treat an HTTP 200 from Nginx's own **/health** as proof that all three backends are healthy. It only confirms Nginx answered on the test listener.

### 9.2. Testing Backends Without Going Through Nginx

~~~bash
# Connect directly to IP/TCP in the same network namespace.
curl -i http://127.0.0.1:3001/health

# Check name resolution and DNS HTTP backend (if supported by environment).
getent hosts api.internal.example
curl -i http://api.internal.example:3002/health

# Test Unix socket endpoint directly.
ls -l /run/myapp/api.sock
curl --unix-socket /run/myapp/api.sock \
  -i http://localhost/health
~~~

Run these commands in the same network namespace and filesystem view as Nginx. Running **curl** on a developer laptop can yield different results from inside an Nginx container.

### 9.3. Reading Logs to See Which Backend Was Actually Tried

After sending requests, tail the access log:

~~~bash
sudo tail -f /var/log/nginx/backend-trace.log
~~~

Useful variables:

| Variable | Purpose |
| --- | --- |
| **$upstream_addr** | Backend IP/socket actually used or attempted by Nginx. |
| **$upstream_status** | Upstream status; may contain multiple values on retries. |
| **$upstream_connect_time** | Upstream connection time as measured by Nginx. |
| **$upstream_response_time** | Time to receive response from upstream. |
| **$request_time** | Total Nginx request processing time. |
| **$status** | HTTP status Nginx returned to the client. |

If a request was retried across multiple backends, upstream variables may show multiple entries accordingly. If Nginx answered the request directly, upstream variables may show **-**. Combine access logs with the error log to distinguish connection errors, backend timeouts, application 404s, and proxy errors.

## 10. Common Errors with IP, DNS, and Unix Sockets

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| **connect() failed (111: Connection refused)** using IP | Nothing listening on IP/port, or backend bound to another address | **ss -lntp**, test direct curl in the right namespace |
| Request hangs or **504 Gateway Timeout** | Connection/backend/network timeout | Check route, firewall, **proxy_connect_timeout**, **proxy_read_timeout**, backend latency |
| **host not found in upstream** | Static DNS name failed to resolve on config load | Check DNS from Nginx environment, hostname, and network |
| **no resolver defined to resolve ...** | Dynamic hostname via variable without runtime resolver | Configure **resolver** in proper context with working DNS server |
| DNS IP changed yet Nginx still hits old IP | Static resolution has not refreshed hostname | Check resolution method, valid reload, or switch to suitable dynamic mechanism |
| **connect() to unix:/... failed (2: No such file or directory)** | Socket missing at path seen by Nginx | Verify backend created socket, path, volume mount, service lifecycle |
| **connect() to unix:/... failed (13: Permission denied)** | Worker lacks permissions or security policy blocks it | Check worker user, socket/parent directory permissions, SELinux/AppArmor |
| Backend returns 404 for API | Proxy forwards wrong path prefix | Compare **proxy_pass** with/without **/** URI part and backend logs |
| Backend returns 400 due to invalid Host | Host header mismatches expected backend virtual host | Check **proxy_set_header Host** and backend config |
| Upstream HTTPS cert or SNI error | Wrong CA, verification name, or SNI | Check **proxy_ssl_verify**, **proxy_ssl_server_name**, **proxy_ssl_name**, backend cert |
| Nginx returns 502 even though **nginx -t** passed | Valid syntax, but target fails at request time | Read error log, check real endpoint and backend logs |
| Nginx in container cannot reach **127.0.0.1** of app in another container | Loopback belongs to Nginx's network namespace | Use service discovery/DNS or shared container network |

**502** typically relates to connection failures, invalid upstream responses, or abnormal connection closures; **504** typically relates to upstream timeouts. However, a 502/504 does not automatically mean the backend "crashed"; use specific error log messages and timeout metrics to conclude.

### Example Diagnostic Sequence

If **/dns/health** returns **502**:

1. Confirm the request entered the right virtual host/location (Host, URI, config via **nginx -T**).
2. Inspect **upstream_addr**, status, and error log to see what Nginx attempted.
3. Test how **api.internal.example** resolves from Nginx's environment.
4. Confirm the app is actually listening on port **3002**, check TCP reachability and firewalls.
5. If upstream uses HTTPS, check SNI/CA/cert; if HTTP, confirm the backend speaks HTTP on that port.
6. Confirm the backend receives the expected URI **/health**; a backend 404 points to a route issue, not DNS.

Do the same for a Unix socket, replacing DNS/TCP steps with checking pathname, permissions, and the backend listener.

## 11. Practice Exercises and Self-Check Questions

### Exercise 1 – Choosing the Right Target

Given three applications:

| Application | Backend Endpoint | Requirement |
| --- | --- | --- |
| Admin API on same host | 127.0.0.1:4000 | Nginx proxies **/admin/**, preserving prefix |
| Catalog on internal network | catalog.internal.example:5000 | Nginx proxies **/catalog/** and strips prefix |
| Worker dashboard on same host | /run/dashboard/web.sock | Nginx proxies **/dashboard/**, stripping prefix |

Write the **upstream** and **location** blocks to satisfy these requirements. Explain why **proxy_pass http://name;** and **proxy_pass http://name/;** produce different URIs.

### Exercise 2 – DNS Resolution

Suppose Nginx started when **api.internal.example** pointed to **10.20.1.10**. Later DNS updated to **10.20.1.20**, yet requests still go to the old IP.

Explain the differences between:

- Static hostname inside **upstream server**.
- Hostname in **proxy_pass** using a variable and **resolver**.
- Dynamic upstream DNS refresh if supported by your Nginx version.

Propose how to check active configuration and verify which backend is selected via **$upstream_addr**.

### Exercise 3 – Unix Socket in Containers

Nginx runs in container A, backend in container B, and the backend creates **/run/app/api.sock**. Nginx reports "No such file or directory."

Explain why the path existing inside container B is not enough, what conditions are required for Nginx to use that socket, and how to inspect worker permissions/user.

### Exercise 4 – HTTPS Backend

Nginx proxies to IP **10.20.1.30:8443**, while the backend holds a certificate for **api.internal.example**. Show what configuration changes are needed to use HTTPS, enable certificate verification, and set the proper name for SNI/identity checks. Explain why setting **proxy_set_header Host api.internal.example;** alone does not substitute for TLS configuration.

### Check Questions

1. Why can **127.0.0.1** point to two different places when Nginx and the app run in separate containers?
2. With a static DNS hostname, why might changing a DNS record not immediately change the IP Nginx uses?
3. When is **resolver** used in Nginx, and when is it unnecessary for literal IPs?
4. Why does **upstream app_pool** not mean a DNS hostname **app_pool** exists?
5. What permissions does a Unix socket need besides the socket file existing?
6. Why can a backend return 404 even after Nginx → backend connection succeeded?
7. Does client-side HTTPS guarantee Nginx → backend uses HTTPS?
8. At what layer do **proxy_ssl_name**, **proxy_ssl_server_name**, and **proxy_set_header Host** differ?
9. What happens to URI **/api/users** if **location /api/** uses **proxy_pass http://backend/;**?
10. When encountering 502/504, why inspect **$upstream_addr** and error logs before increasing timeouts?

## 12. Key Takeaways

- Nginx can connect to HTTP backends via **IP/TCP**, **DNS name/TCP**, or **Unix domain socket**. Clients need not know which internal transport is used.
- **Literal IP** is simple and skips DNS lookups yet relies on stable addressing; **DNS** supports service naming yet requires understanding static vs. runtime resolution; **Unix sockets** suit local IPC and require proper filesystem permissions.
- **proxy_pass** can target an address directly or reference an **upstream** group; an upstream group is a logical configuration block, not a separate proxy daemon.
- **Connection address**, **HTTP Host header**, **URI received by backend**, and **TLS verification name** are distinct decisions. You cannot simply change an IP to DNS/socket and assume every other behavior stays valid.
- In container deployments, account for **network namespaces**, runtime DNS, socket volume mounts, and Nginx worker permissions.
- When troubleshooting, follow the order **location → forwarded URI → connection target → DNS/socket/TLS → backend response → logs**, combining **nginx -t**, **nginx -T**, **curl**, **ss**, file permissions, and upstream variables.
