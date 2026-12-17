# Setting Up a Multi-Application Environment and Tracing a Request Through Nginx

## 1. Lab Objectives

In the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy for multiple applications through virtual hosts, locations, upstreams, and load balancing. Production systems may also use TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting.

This hands-on lab sets up a small environment consisting of an Nginx gateway and multiple independent applications. You send requests from a client, observe Nginx selecting virtual hosts and locations, track which upstream is called, and then correlate the request ID across the response, access log, and application logs.

The environment has four backends:

- **web:** serves the web application.
- **catalog-a** and **catalog-b:** two replicas of the catalog API service to observe load balancing.
- **admin:** serves a separate administration application.

Nginx listens on the host machine's loopback interface and routes requests by hostname. The backends only open ports internally within the Docker network; clients cannot reach those ports directly from the host.

```text
                         Browser / curl
                               |
                               | 127.0.0.1:18080
                               v
                    +----------------------+
                    |      NGINX           |
                    |  virtual hosts       |
                    |  locations           |
                    |  request ID + logs   |
                    +----------+-----------+
                               |
              +----------------+----------------+
              |                |                |
              v                v                v
        web.lab.test     api.lab.test     admin.lab.test
              |                |                |
              v                v                v
          web_app        catalog_backend    admin_backend
                              |   |
                              v   v
                         catalog-a catalog-b

                 Docker bridge network (internal)
```

Request processing flow:

1. The client connects to Nginx's address and port.
2. Nginx selects a server block based on the listener and hostname.
3. Nginx selects a location based on the URI.
4. Nginx generates a request ID, sets forwarded headers, and selects an upstream.
5. Docker DNS resolves the service name inside the internal network.
6. The backend receives the request and logs it with the request ID.
7. The backend returns the response through Nginx.
8. Nginx writes an access log entry with the upstream address, status, and timing.
9. You combine the pieces of evidence to explain where the request went.

After completing this lab, you will be able to:

- Set up multiple independent applications behind a single Nginx gateway.
- Configure virtual hosts by hostname.
- Route requests by path using locations.
- Define upstreams for a single backend and a group of replicas.
- Observe round-robin load balancing.
- Pass Host, client address, scheme, and request ID to the backend.
- Trace a request across Nginx access logs and application logs.
- Distinguish errors caused by hostname, location, DNS, upstream connection, and application failures.
- Validate configuration with nginx -t and nginx -T.
- Extend the lab to TLS, WebSockets, caching, rate limiting, and gRPC.

## 2. Lab Architecture and Conventions

### 2.1. Components

| Component | Service Name | Role | Port |
| --- | --- | --- | --- |
| Reverse proxy | nginx | Receives requests and routes traffic | Host 18080 → container 80 |
| Web application | web | Web application | Container 3000 |
| Catalog replica A | catalog-a | First catalog backend | Container 3000 |
| Catalog replica B | catalog-b | Second catalog backend | Container 3000 |
| Admin application | admin | Administration application | Container 3000 |

All backends run the same Node.js program with different APP_NAME values. The response and logs indicate which replica handled the request.

### 2.2. Hostnames Used in the Lab

| Hostname | Nginx Server Block | Backend |
| --- | --- | --- |
| web.lab.test | web virtual host | web_app |
| api.lab.test | API virtual host | catalog_backend |
| admin.lab.test | admin virtual host | admin_backend |
| Other hostnames | default server | Returns 404 at Nginx |

There is no need to edit the machine's hosts file. The curl commands use --resolve to map lab hostnames to loopback.

### 2.3. Ports and Access Scope

- `127.0.0.1:18080` is the port Nginx publishes on the host.
- The backends only expose port 3000 inside the Docker network.
- Node.js binds to `0.0.0.0` inside the container so Nginx can connect.
- Do not publish port 3000 to the host.

Binding Nginx's port to loopback keeps the lab accessible only from the machine running Docker. Changing it to `0.0.0.0:18080:80` could expose the service to external networks depending on firewall rules; do not change it in this lab.

### 2.4. Request ID and Log Correlation

Nginx generates `$request_id` for each request and overwrites the `X-Request-ID` header sent to the backend. The backend records this value in its JSON logs and returns it in the response header.

The same ID appears in three places:

- Response header `X-Request-ID`.
- Nginx access log `request_id`.
- Application log `requestId`.

The Request ID helps correlate logs for a single request. It does not replace the trace ID/span ID of distributed tracing. In production, if W3C Trace Context is used, `traceparent` must be propagated and validated according to system instrumentation/policy.

### 2.5. Assumptions

The lab uses Docker Compose v2, Docker Engine, the Node.js image, and the Nginx image. The version tags in the examples are illustrative; production environments should pin image digests, review release notes, and update according to a compatibility process.

Commands use a Bash-compatible shell. On PowerShell, you can run commands individually or adapt loops to PowerShell syntax.

## 3. Preparing the Workspace

### 3.1. Verify Docker and Compose

```bash
docker version
docker compose version
```

If the commands do not run, install Docker Engine/Desktop and the Compose plugin per your platform documentation. Ensure the Docker daemon is running.

### 3.2. Create the Lab Directory

```bash
mkdir -p nginx-multi-app-lab
cd nginx-multi-app-lab
```

All lab files will reside in this directory:

```text
nginx-multi-app-lab/
├── compose.yaml
├── nginx.conf
└── app.js
```

### 3.3. Confirm the Port Is Unused

On Linux:

```bash
ss -lntp | grep ':18080'
```

If another process is already using port 18080, choose a different loopback port and update the mapping as well as URLs in subsequent steps. Do not stop an unfamiliar process just to free the port.

## 4. Creating the Node.js Backend Application

### 4.1. Role of the Sample Application

A single `app.js` file is mounted read-only into all four containers. The APP_NAME environment variable distinguishes the application names. Each normal request will:

- Record the timestamp.
- Record the application name.
- Record the request ID passed by Nginx.
- Record the method, host, and path.
- Record forwarded headers.
- Return JSON so the client can identify the backend.
- Support `/healthz`, `/slow`, and `/fail` for testing.

### 4.2. Create app.js

```javascript
const http = require("node:http");

const appName = process.env.APP_NAME || "unnamed-app";

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://lab.local");
  const requestId = req.headers["x-request-id"] || "-";
  const appPath = url.pathname.startsWith("/api/")
    ? url.pathname.slice(4)
    : url.pathname;

  if (url.pathname === "/healthz") {
    res.writeHead(200, {
      "Content-Type": "text/plain",
      "Cache-Control": "no-store"
    });
    res.end("ok\n");
    return;
  }

  const record = {
    time: new Date().toISOString(),
    app: appName,
    requestId,
    method: req.method,
    host: req.headers.host || null,
    path: req.url,
    remoteAddress: req.socket.remoteAddress,
    xRealIp: req.headers["x-real-ip"] || null,
    xForwardedFor: req.headers["x-forwarded-for"] || null,
    xForwardedHost: req.headers["x-forwarded-host"] || null,
    xForwardedProto: req.headers["x-forwarded-proto"] || null,
    traceparent: req.headers.traceparent || null
  };

  console.log(JSON.stringify(record));

  const status = appPath === "/fail" ? 500 : 200;
  const delayMs = appPath === "/slow" ? 2000 : 0;

  setTimeout(() => {
    if (res.destroyed) {
      return;
    }

    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    });

    res.end(JSON.stringify(record, null, 2) + "\n");
  }, delayMs);
});

server.listen(3000, "0.0.0.0", () => {
  console.log(JSON.stringify({
    event: "server-ready",
    app: appName,
    address: "0.0.0.0:3000"
  }));
});
```

### 4.3. Key Points to Note

- `APP_NAME` differentiates backends when multiple services run the same image.
- `X-Request-ID` is the ID assigned by Nginx to the request.
- `X-Forwarded-For` contains the chain of addresses forwarded by proxies; do not automatically treat this entire chain as trustworthy.
- `X-Forwarded-Proto` indicates the scheme Nginx received from the client, such as `http`.
- `X-Forwarded-Host` preserves the external hostname.
- `/slow` waits two seconds before returning a response to observe upstream timing.
- `/fail` returns HTTP 500 to distinguish an application error from a gateway error.
- `/healthz` is used by container healthchecks and does not log normal requests.
- For API requests with the `/api/` prefix, appPath strips this prefix solely to recognize the two simulated routes `/slow` and `/fail`; the path field in logs retains the original URI forwarded by Nginx to the backend.

Node.js is only a simulated backend. Do not use this program as a production application.

## 5. Creating the Docker Compose Setup

### 5.1. Create compose.yaml

```yaml
services:
  nginx:
    image: nginx:1.28-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      web:
        condition: service_healthy
      catalog-a:
        condition: service_healthy
      catalog-b:
        condition: service_healthy
      admin:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/healthz"]
      interval: 5s
      timeout: 2s
      retries: 10

  web:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: web
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10

  catalog-a:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: catalog-a
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10

  catalog-b:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: catalog-b
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10

  admin:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: admin
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10
```

### 5.2. Understanding the Compose Configuration

- `nginx` publishes only a single port to the host and binds only to loopback.
- `web`, `catalog-a`, `catalog-b`, and `admin` do not publish ports to the host.
- `expose` documents the internal port a service provides; it does not create a host port mapping.
- Containers on the same Compose network can reach each other by service name.
- `depends_on` with `service_healthy` waits for backend healthchecks to pass before creating Nginx.
- Healthchecks verify an internal endpoint and do not prove that all application business logic works.

Compose creates a default network for the project if no custom network is declared. Internal DNS allows Nginx to reach `web`, `catalog-a`, `catalog-b`, and `admin`.

### 5.3. Validate Compose Syntax

```bash
docker compose config
```

This command renders and validates the Compose configuration. If there are YAML errors or invalid settings, fix the file before starting.

## 6. Configuring Nginx for Multiple Applications

### 6.1. Create nginx.conf

```nginx
worker_processes auto;
error_log /var/log/nginx/error.log info;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format route_trace
        '$time_iso8601 '
        'request_id=$request_id '
        'host=$host '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/access.log route_trace;

    sendfile on;
    keepalive_timeout 30s;

    upstream web_app {
        server web:3000;
        keepalive 8;
    }

    upstream catalog_backend {
        server catalog-a:3000;
        server catalog-b:3000;
        keepalive 16;
    }

    upstream admin_backend {
        server admin:3000;
        keepalive 8;
    }

    server {
        listen 80 default_server;
        server_name _;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location / {
            default_type text/plain;
            return 404 "unknown host\n";
        }
    }

    server {
        listen 80;
        server_name web.lab.test;

        location / {
            proxy_pass http://web_app;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            add_header X-Proxy-Route "web" always;
            add_header X-Request-ID $request_id always;
        }
    }

    server {
        listen 80;
        server_name api.lab.test;

        location = /api {
            return 308 /api/;
        }

        location /api/ {
            proxy_pass http://catalog_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_next_upstream error timeout http_502 http_503;
            proxy_next_upstream_tries 2;

            add_header X-Proxy-Route "catalog" always;
            add_header X-Request-ID $request_id always;
        }
    }

    server {
        listen 80;
        server_name admin.lab.test;

        location / {
            proxy_pass http://admin_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            add_header X-Proxy-Route "admin" always;
            add_header X-Request-ID $request_id always;
        }
    }
}
```

### 6.2. Upstream Declarations

Each upstream group maps a logical name to one or more backends:

| Upstream Group | Servers | Purpose |
| --- | --- | --- |
| web_app | web:3000 | Single web application |
| catalog_backend | catalog-a:3000, catalog-b:3000 | Two catalog replicas |
| admin_backend | admin:3000 | Single admin application |

For an upstream group with multiple servers, Nginx Open Source defaults to round robin. Each new request is distributed in turn among eligible peers. Actual results also depend on retries, peer failure state, and concurrency; do not assume responses always alternate strictly.

`keepalive` sets the number of idle upstream connections retained in each worker's cache. To use upstream keepalive with HTTP/1.1, configure `proxy_http_version 1.1` and clear the `Connection` header with an empty value.

### 6.3. Virtual Host Selection

Nginx uses the listener and hostname to select a server block:

- `web.lab.test` goes to the web server.
- `api.lab.test` goes to the API server.
- `admin.lab.test` goes to the admin server.
- Other hostnames go to the default server and receive 404.

The hostname is sent by the client via the Host header in HTTP/1.1. With HTTPS, SNI also participates in selecting the TLS server/certificate before Nginx processes the HTTP Host.

### 6.4. Location Selection and Preserving the URI

The API virtual host has:

- `location = /api`: canonical redirect to `/api/`.
- `location /api/`: proxies to `catalog_backend`.

The `proxy_pass http://catalog_backend;` directive has no trailing URI, so the request URI is forwarded according to proxy module rules. For example, `/api/products/42` is received by the backend under path `/api/products/42`.

If changed to `proxy_pass http://catalog_backend/;`, the URI portion matching the location prefix can be replaced by `/`. The backend would then receive a different path. Always verify using application logs rather than guessing based on slashes.

### 6.5. Forwarded Headers

Nginx sends the following headers:

| Header | Value in Lab | Meaning |
| --- | --- | --- |
| Host | `$host` | Hostname requested by client |
| X-Real-IP | `$remote_addr` | Peer address seen by Nginx |
| X-Forwarded-For | `$proxy_add_x_forwarded_for` | Address chain across proxies |
| X-Forwarded-Host | `$host` | External host |
| X-Forwarded-Proto | `$scheme` | Scheme client used to reach Nginx |
| X-Request-ID | `$request_id` | ID generated by Nginx |

In the lab, Nginx is the edge and clients connect directly. In production, `$proxy_add_x_forwarded_for` appends to any X-Forwarded-For value the client may have sent. Only trust the forwarded chain once a trusted proxy boundary is defined, real IP is configured for trusted proxies, and it is explicitly defined which hops the application may trust. Do not arbitrarily use X-Forwarded-For as an authorization basis.

### 6.6. Access Log and Upstream Timing

The `route_trace` log format records:

- `request_id`: ID generated by Nginx.
- `host`, `method`, `uri`: the routed request.
- `status`: final status returned to the client.
- `upstream_addr`: upstream addresses attempted.
- `upstream_status`: status received from upstream per attempt.
- `request_time`: total time Nginx spent processing the request up to log writing.
- `upstream_response_time`: response time from upstream per attempt.

Upstream variables can contain multiple values when retries occur. A final 200 response can still have an initial failed attempt followed by a successful subsequent attempt.

### 6.7. Why Does the Default Server Return 404?

The default server prevents requests with an unmatched Host from accidentally falling into a real application. The `/healthz` route only serves Nginx's local healthcheck. Other routes return 404 to make hostname errors easy to identify.

Do not rely on the default server as the sole security measure. Production also requires firewalls, TLS policies, authentication, and appropriate listener configurations.

## 7. Starting the Environment

### 7.1. Pull Images and Create Containers

In the directory containing compose.yaml, nginx.conf, and app.js:

```bash
docker compose pull
docker compose up -d
```

Compose creates the network, starts the backends, waits for healthchecks, and then starts Nginx.

### 7.2. Check Status

```bash
docker compose ps
```

Expect all five services in the running state; the backend and Nginx healthchecks transition to healthy in turn.

If a service is unhealthy:

```bash
docker compose logs --tail=100 web catalog-a catalog-b admin nginx
```

Check for file mount errors, Node.js syntax errors, healthcheck issues, and Nginx configuration errors. Do not proceed to routing tests while Nginx is not yet healthy.

### 7.3. Verify Configuration Inside the Container

```bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
```

`nginx -t` validates syntax and checks that configuration files can be opened. `nginx -T` prints the effective configuration along with included files. Output may contain internal details; do not share it verbatim in public tickets.

### 7.4. Check the Nginx Health Endpoint

```bash
curl --noproxy '*' -i http://127.0.0.1:18080/healthz
```

Expect HTTP 200 and body `nginx-ok`. This endpoint confirms the Nginx listener is responding; it does not replace per-application healthchecks.

## 8. Testing Each Virtual Host

### 8.1. Call the Web Application

```bash
curl --noproxy '*' -i \
  --resolve 'web.lab.test:18080:127.0.0.1' \
  http://web.lab.test:18080/
```

Expect HTTP 200, `X-Proxy-Route: web`, `X-Request-ID` present in the response headers, a JSON body with `"app": "web"` and the same request ID, and host equal to `web.lab.test`.

### 8.2. Call the Catalog API

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/products
```

Expect HTTP 200, `X-Proxy-Route: catalog`, a body showing the backend is `catalog-a` or `catalog-b`, the path received by the backend is `/api/products`, and the request ID in the body matches the response header.

### 8.3. Call the Admin Application

```bash
curl --noproxy '*' -i \
  --resolve 'admin.lab.test:18080:127.0.0.1' \
  http://admin.lab.test:18080/
```

Expect a body containing `"app": "admin"` and header `X-Proxy-Route: admin`.

### 8.4. Call an Undeclared Hostname

```bash
curl --noproxy '*' -i \
  --resolve 'unknown.lab.test:18080:127.0.0.1' \
  http://unknown.lab.test:18080/
```

Expect HTTP 404 and body `unknown host`. If the response comes from a backend, inspect the default server and Host header.

### 8.5. Comparing Host Header and --resolve

You can also test hostnames with:

```bash
curl --noproxy '*' -i \
  -H 'Host: api.lab.test' \
  http://127.0.0.1:18080/api/products
```

This sets the Host header while keeping the URL as an IP. `--resolve` keeps the hostname in the URL while mapping the hostname to the IP only for that request. With HTTPS, `--resolve` also ensures the client sends SNI matching the URL hostname.

## 9. Observing Catalog Load Balancing

### 9.1. Send Multiple Requests

```bash
for i in 1 2 3 4 5 6 7 8; do
  curl --noproxy '*' -sS \
    --resolve 'api.lab.test:18080:127.0.0.1' \
    http://api.lab.test:18080/api/products
done
```

In the responses, the `app` field indicates whether the request was handled by `catalog-a` or `catalog-b`.

### 9.2. Read Backend Logs

```bash
docker compose logs --since=2m catalog-a catalog-b
```

Both replicas should appear in the logs after sending enough requests. The order is not guaranteed to alternate strictly when concurrency, keepalive, retries, or worker scheduling are involved.

### 9.3. Read Upstream Info in the Nginx Access Log

```bash
docker compose logs --since=2m nginx
```

Official Nginx images typically send access/error logs to stdout/stderr for Docker to collect. Look for `request_id`, `host=api.lab.test`, `uri=/api/products`, `upstream_addr`, `upstream_status`, `request_time`, and `upstream_response_time`.

Correlate upstream IPs with container IPs:

```bash
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' $(docker compose ps -q catalog-a)
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' $(docker compose ps -q catalog-b)
```

The commands above use shell command substitution syntax. If your shell does not support it, obtain the container IDs with `docker compose ps -q catalog-a` and `catalog-b`, then run `docker inspect` separately for each ID.

### 9.4. Find a Request by ID

Take `X-Request-ID` from the response, then search the logs:

```bash
docker compose logs --since=5m nginx catalog-a catalog-b | grep 'ID_CAN_TIM'
```

Replace `ID_CAN_TIM` with the actual ID. Having the same ID in both the access log and application log proves the request passed through Nginx to that backend.

If the ID is missing from backend logs, possibilities include the request being blocked before proxying, a cache HIT, a local route, an upstream connection failure before the app received the request, or backend logs not being collected.

## 10. Tracing a Request End-to-End

### 10.1. Create an Identifiable Request

```bash
curl --noproxy '*' -sS -D /tmp/lab-response-headers.txt \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/products/42 \
  -o /tmp/lab-response-body.json

cat /tmp/lab-response-headers.txt
cat /tmp/lab-response-body.json
```

Note the request ID in the header and body.

### 10.2. Identify the Virtual Host

The URL has hostname `api.lab.test`, and host port 18080 is mapped to container port 80. Nginx receives Host `api.lab.test` and selects the `server_name api.lab.test` server block.

### 10.3. Identify the Location

Path `/api/products/42` matches `location /api/`. Nginx forwards the request to upstream group `catalog_backend`.

### 10.4. Identify the Upstream Peer

Nginx selects a peer in `catalog_backend`. If both peers are healthy, default round robin distributes requests between catalog-a and catalog-b.

### 10.5. Identify the Receiving Application

The backend writes a JSON log with app name, requestId, method, host, path, remoteAddress, and forwarded headers. The `app` field shows which replica received the request. The `requestId` field links the log to the response and the Nginx access log.

### 10.6. Identify the Response Returning to the Client

The backend returns JSON and the X-Request-ID header. Nginx forwards the response to the client while adding `X-Proxy-Route` and `X-Request-ID`.

### 10.7. Record the Path

Fill out the table for the executed request:

| Step | Evidence to Record | Result |
| --- | --- | --- |
| Client URL | Host, port, path | |
| Nginx listener | Container IP/port | |
| Virtual host | Selected server_name | |
| Location | location match | |
| Upstream group | Upstream name | |
| Upstream peer | Actual IP:port | |
| Backend | app name | |
| Request ID | Matching ID across logs | |
| Final status | HTTP status | |
| Timing | request_time/upstream_response_time | |

A good result should clearly identify the hostname, location, upstream peer, backend app, and the same request ID across both log layers.

## 11. Checking Forwarded Headers and Request Context

### 11.1. Inspect Headers in the Response Body

The backend returns `host`, `xRealIp`, `xForwardedFor`, `xForwardedHost`, `xForwardedProto`, and `traceparent`. In the HTTP lab, `xForwardedProto` is expected to be `http`. `xForwardedHost` is the public hostname requested by the client.

### 11.2. Test Sending X-Forwarded-For from the Client

```bash
curl --noproxy '*' -sS \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  -H 'X-Forwarded-For: 203.0.113.77' \
  http://api.lab.test:18080/api/headers
```

In the lab configuration, `$proxy_add_x_forwarded_for` appends the peer address seen by Nginx to the value sent by the client. Thus the backend may see a chain containing the test value and the loopback/bridge address.

This demonstrates why applications must not trust every element in X-Forwarded-For. Production environments must identify which proxies are trusted, configure real_ip for those CIDRs, and define how to extract the canonical client IP.

### 11.3. Distinguishing Request ID from Trace Context

`X-Request-ID` is a simple correlation ID generated by Nginx. `traceparent` belongs to W3C Trace Context and carries trace ID/span ID/flags. Passing a traceparent header alone does not create a distributed trace; services require instrumentation and must manage parent/child spans properly per specification.

In this lab, the request ID is sufficient to trace logs. Trace context is an extension topic.

## 12. Creating Controlled Failure Scenarios

### 12.1. Backend Returns HTTP 500

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/fail
```

Expect HTTP 500 passed from the application through Nginx. The access log records upstream_status 500. This is an application error, not a failure by Nginx to connect to the backend.

### 12.2. Slow Backend Processing

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/slow
```

Expect a 200 response after about two seconds. `upstream_response_time` and `request_time` will be higher than for normal requests.

This is simulated latency, not a timeout. To observe a 504, lower `proxy_read_timeout` in the API location below two seconds, run `nginx -t`, reload Nginx, and resend the request. After testing, restore a reasonable timeout.

### 12.3. Stop Only the Admin Backend

```bash
docker compose stop admin
```

Send a request:

```bash
curl --noproxy '*' -i \
  --resolve 'admin.lab.test:18080:127.0.0.1' \
  http://admin.lab.test:18080/
```

Expect Nginx to fail connecting to the upstream and return 502. Check the error log to see the connect failure. Restart it:

```bash
docker compose start admin
docker compose ps
```

Wait for admin's healthcheck to pass and retry.

### 12.4. Stop One Catalog Replica

```bash
docker compose stop catalog-a
```

Send several GET requests to the API and observe retries/passive failure:

```bash
for i in 1 2 3 4 5; do
  curl --noproxy '*' -sS \
    --resolve 'api.lab.test:18080:127.0.0.1' \
    http://api.lab.test:18080/api/products
done
```

The `proxy_next_upstream` configuration allows retrying certain gateway errors. Nginx can try the remaining peer after the first peer errors. Inspect upstream_addr/upstream_status to see multiple attempts within the same request.

Open Source Nginx uses per-request passive failure detection; it does not perform comprehensive active health checks out of the box. During testing, when a peer is marked unavailable depends on `max_fails`/`fail_timeout` and upstream state. The lab configuration does not set `max_fails`, so do not assume a down peer is removed from the pool immediately.

Restore:

```bash
docker compose start catalog-a
```

### 12.5. Test an Incorrect Hostname

Send a nonexistent Host. If the request returns 404 from the default server, hostname routing works as configured. If the request reaches an app, check server_name/default_server and the Host header at any upstream proxy.

### 12.6. Test an Incorrect Location

Request `/products` instead of `/api/products` on the api virtual host. The request does not match `/api/`, so it is not forwarded to the catalog upstream; no default location is declared in the API server block either, so Nginx returns 404. This is a route/location error, not a backend down issue.

## 13. Modifying Configuration and Reloading Safely

### 13.1. View the Running Configuration

```bash
docker compose exec nginx nginx -T
```

Look for server_name, location, upstream, proxy_pass, forwarded headers, and access_log.

### 13.2. Edit the Configuration

Change only one target at a time. For example, add an `/api/healthz` route or change the timeout for `/api/slow`. Before reloading, save a diff of nginx.conf.

### 13.3. Test Syntax

```bash
docker compose exec nginx nginx -t
```

If the test fails, do not reload. Read the error pointing to the file and line, fix it, and re-run.

### 13.4. Reload Nginx Inside the Container

```bash
docker compose exec nginx nginx -s reload
```

Reload instructs the master process to read the new configuration and spawn new workers. Old workers can finish in-flight requests via graceful shutdown.

### 13.5. Verify After Reload

Call all three hostnames again, checking request ID, route header, backend name, status, and access log. If results degrade, restore the previous nginx.conf, run nginx -t, and reload again.

### 13.6. Distinguish Reload from Container Recreation

- `nginx -s reload` reloads configuration within the current process.
- `docker compose restart nginx` restarts the container/service.
- `docker compose up -d --force-recreate nginx` recreates the container.

If a backend container is recreated and receives a new IP, Nginx may retain the address it resolved when loading the upstream config. Recreate/reload Nginx in the lab so it re-resolves service names. Production environments may require runtime resolvers or service discovery appropriate to the version/edition and architecture.

## 14. Inspecting Docker Network and DNS

### 14.1. List Networks

```bash
docker compose ps
docker network ls
```

Identify the network created by the Compose project. Use `docker network inspect` with the network name from `docker network ls` to inspect members and addresses.

### 14.2. Test DNS from the Nginx Container

```bash
docker compose exec nginx getent hosts web
docker compose exec nginx getent hosts catalog-a
docker compose exec nginx getent hosts catalog-b
docker compose exec nginx getent hosts admin
```

The service hostnames should resolve within the Docker network. If resolution fails:

- Confirm the service is running.
- Confirm Nginx is on the same network.
- Inspect Docker network inspect output.
- Check container logs and the Compose project.
- Recreate/reload Nginx if upstream addresses have changed.

### 14.3. Test Backends Directly from the Nginx Container

```bash
docker compose exec nginx wget -qO- http://catalog-a:3000/healthz
docker compose exec nginx wget -qO- http://catalog-b:3000/healthz
```

If DNS resolves but HTTP connect fails, check the backend process/listener, container health, and network policy. There is no need to publish backend ports to the host for testing.

## 15. Extending the Lab Across Nginx Features

### 15.1. Adding TLS/HTTPS

To enable HTTPS in the lab:

1. Create a `certs` directory.
2. Generate a self-signed certificate for lab use only.
3. Mount the certificate and key read-only into the Nginx container.
4. Publish a separate loopback port, such as 18443.
5. Add a `listen 443 ssl` listener to the virtual hosts.
6. Configure `ssl_certificate` and `ssl_certificate_key`.
7. Run `nginx -t`, reload, and test with curl using `--resolve` along with `--cacert` or by trusting the lab certificate.

Example certificate generation:

```bash
mkdir -p certs
openssl req -x509 -nodes -days 7 -newkey rsa:2048 \
  -keyout certs/lab.key \
  -out certs/lab.crt \
  -subj "/CN=web.lab.test" \
  -addext "subjectAltName=DNS:web.lab.test,DNS:api.lab.test,DNS:admin.lab.test"
```

This is a test certificate. Do not use this self-signed private key in production. Production requires certificates from an appropriate CA, renewal, and secret management.

### 15.2. Adding WebSockets

WebSockets require forwarding Upgrade/Connection headers and typically use longer timeouts than regular HTTP requests. In the `http` context, declare a map:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

In the WebSocket location:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
```

Only add this route when an actual WebSocket backend exists. Test the 101 handshake, ping/pong, idle timeout, and behavior when draining the backend.

### 15.3. Adding Caching for API GETs

You can create a cache zone in the `http` context and enable selective caching for read endpoints:

```nginx
proxy_cache_path /var/cache/nginx levels=1:2
    keys_zone=catalog_cache:10m
    max_size=100m
    inactive=10m;

location /api/public/ {
    proxy_cache catalog_cache;
    proxy_cache_methods GET HEAD;
    proxy_cache_valid 200 30s;
    proxy_cache_bypass $http_authorization;
    proxy_no_cache $http_authorization;
    add_header X-Cache-Status $upstream_cache_status always;
    proxy_pass http://catalog_backend;
}
```

Examples must be reviewed against actual caching policies. Do not cache personalized responses or data with Authorization unless cache keys and bypass/no-cache rules are fully designed. Test HIT/MISS/BYPASS and verify no data leaks between users.

### 15.4. Adding Rate Limiting

Declare a zone in the `http` context:

```nginx
limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;
```

Apply to the API location:

```nginx
location /api/ {
    limit_req zone=api_rate burst=10 nodelay;
    proxy_pass http://catalog_backend;
}
```

Numbers are illustrative only. When Nginx sits behind a load balancer, trusted real IP must be configured accurately before using the client address as a key. This zone lives in shared memory within a single Nginx instance and does not automatically create a cluster-wide quota.

### 15.5. Adding gRPC

For gRPC backends, Nginx needs the gRPC module and HTTP/2 per the deployment architecture. For example:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

`grpc_backend` must be an upstream group with gRPC servers. If using TLS to upstream, configure gRPC TLS and certificate verification per the module/documentation for your deployed version. Test unary RPC, streaming RPC, deadlines, and status codes.

### 15.6. Adding Distributed Tracing

To move from request IDs to distributed tracing:

- Instrument each application to create spans.
- Propagate W3C `traceparent` and `tracestate` per standard.
- Send spans to an OpenTelemetry Collector.
- Use the trace ID to locate spans across edge, gateway, and application.
- Keep request ID in logs for correlation.
- Do not use trace ID as a high-cardinality metric label.

A single request ID does not create a distributed trace. Appropriate SDKs/agents or instrumentation are required in the applications.

## 16. Acceptance Testing Matrix

| Test | How to Perform | Expected Result |
| --- | --- | --- |
| Nginx health | GET `/healthz` | 200 from default server |
| Web virtual host | Host `web.lab.test` | Backend `web` |
| API virtual host | Host `api.lab.test` | Backend catalog-a or catalog-b |
| Admin virtual host | Host `admin.lab.test` | Backend `admin` |
| Unknown host | Undeclared host | 404 from default server |
| API path | GET `/api/products` | Request reaches catalog upstream |
| Round robin | Send multiple GETs | Both catalog replicas receive requests |
| Request ID | Check response and logs | Matching ID between Nginx and backend |
| Forwarded headers | Inspect JSON body | Appropriate Host/scheme/client metadata |
| Backend 500 | GET `/api/fail` | 500 from application |
| Slow backend | GET `/api/slow` | 200 after delay; timing increases |
| Backend down | Stop admin then GET admin host | 502 and connect failure in error log |
| DNS | getent hosts inside Nginx | Service names resolve |
| Config syntax | nginx -t | Syntax test passes |
| Config routing | nginx -T | Correct server/location/upstream |
| Reload | Edit config, test, and reload | Requests use new configuration |
| TLS extension | HTTPS with lab certificate | Handshake and hostname match |
| WebSocket extension | WebSocket client | 101 handshake and stable stream |
| Cache extension | Call cacheable endpoint twice | HIT/MISS matches policy |
| Rate limit extension | Send burst | Behavior matches rate/burst |
| gRPC extension | Unary/stream test | Correct RPC status and deadline |

## 17. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Nginx container unhealthy | Config error or health endpoint failing | docker compose logs nginx, nginx -t |
| Backend unhealthy | Node process error or wrong healthcheck | docker compose logs service |
| All hostnames hit one app | Wrong Host header or server_name mismatch | curl -v, nginx -T |
| Unknown host serves app instead of 404 | Wrong default server or server block | Check listen/default_server |
| API returns 404 | URI doesn't match location or backend route | Access log, app path, proxy_pass URI |
| API returns 502 | Backend not listening, DNS, or connection failure | Error log, getent, wget/curl from Nginx |
| API returns 504 | Backend didn't respond in time | upstream timing, proxy_read_timeout, app log |
| Only one catalog replica gets traffic | Other replica unhealthy or low request volume | docker compose ps/logs, upstream_addr |
| Backend log missing request ID | Header not set or request didn't reach backend | proxy_set_header, access log |
| Incorrect X-Forwarded-For | Proxy chain or real IP trust unconfigured | Headers at each hop, trusted CIDR |
| DNS resolves old IP | Backend container recreated | getent, docker inspect, reload Nginx |
| Nginx didn't load new config | Not reloaded or reload failed | nginx -t, error log, nginx -T |
| Mismatched Request IDs | Client ID not overwritten or app logs wrong header | proxy_set_header and application code |
| 500 mistaken for 502 | Application returned 500, Nginx just proxied it | upstream_status and backend log |
| Healthcheck passes but API errors | Health endpoint doesn't check route/dependencies | Call actual route and inspect backend |
| Cache serves stale data | Validity/key/bypass policy | X-Cache-Status, cache key |
| Unexpected 429 | IP-based key, NAT, or burst policy | real IP, limit_req_status, rate/burst |
| WebSocket closes early | Upgrade headers or timeouts | Handshake, connection headers, ping/pong |
| gRPC fails to connect | Module/protocol/TLS/deadline | Nginx build, HTTP/2, gRPC client test |

### 17.1. Investigation Order

1. Save a sample request and X-Request-ID.
2. Confirm the hostname, port, and URI sent by the client.
3. Confirm Nginx received the request on the right listener.
4. Read access log and error log at the same timestamp.
5. Check server_name and location match via nginx -T.
6. Check upstream_addr/upstream_status.
7. Resolve the service name from the Nginx container.
8. Call the backend health endpoint from the Nginx container.
9. Search for the request ID in application logs.
10. Correlate response status and timing.
11. Make one small config change, run nginx -t, and reload.
12. Retest the same request and record the result.

## 18. Cleaning Up the Environment

Once practice results are saved:

```bash
docker compose down
```

This command stops and removes containers and networks created by the Compose project; it does not delete lab source files in the current directory.

Do not run `docker system prune` on a shared machine as it may delete images, caches, or resources belonging to other workloads.

To bring it back up from scratch:

```bash
docker compose up -d
```

Then re-run healthchecks, nginx -t, and smoke tests.

## 19. Extension Exercises

### Exercise 1 — Add a Fourth Application

Add a `reports` service with APP_NAME=reports. Create an upstream and virtual host `reports.lab.test`. Verify the service publishes no port to the host yet remains reachable via Nginx.

### Exercise 2 — Path-Based Routing

On a single virtual host, route `/api/` to the catalog backend and `/admin/` to the admin backend. Check the URI received by the backend when proxy_pass has a URI versus when it has no URI.

### Exercise 3 — Load Balancing

Send at least 20 requests to catalog. Count how many requests each replica receives. Stop one replica, observe retries and passive failure; then restore it and evaluate how long it takes the peer to return.

### Exercise 4 — Trace a Request

Take a request ID and find it in the response header, Nginx access log, and backend log. Draw a path diagram including listener, server block, location, upstream, and backend.

### Exercise 5 — Generate 502 and 504 Errors

Stop admin to produce a connection error. Lower proxy_read_timeout below `/slow`'s delay to produce a 504. Distinguish the two errors using the error log and upstream timing.

### Exercise 6 — Enable TLS

Create a lab certificate with SANs for all three hostnames. Publish an HTTPS loopback port, configure SNI, and verify the certificate. Explain why self-signed certificates are only for lab use.

### Exercise 7 — Add WebSockets

Set up a WebSocket backend, configure Upgrade/Connection, and test the handshake, idle timeout, and reconnection when the backend restarts.

### Exercise 8 — Caching and Privacy

Create a cacheable public endpoint and a non-cacheable personalized endpoint. Verify cache status and prove one user's response is never served to another user.

### Exercise 9 — Rate Limiting

Apply limit_req to the API. Test rate, burst, and nodelay. Simulate multiple clients sharing NAT and propose a key suited to the identity model.

### Exercise 10 — gRPC

Add a gRPC backend, configure grpc_pass, and test unary/streaming calls. Note deadlines, statuses, and TLS behavior.

### Exercise 11 — Tracing

Instrument the backend with OpenTelemetry, propagate traceparent, and send traces to a Collector. Find a trace by trace ID, then correlate it with the request ID in Nginx logs.

### Exercise 12 — Write an Incident Report

Write an incident report for a scenario where the API returns 502 after catalog-b is stopped. Include request ID, upstream attempts, error log, hypothesis, recovery actions, and outcome.

### Acceptance Criteria

- Set up a Compose project with one Nginx and multiple backends.
- Correctly route three virtual hosts by hostname.
- Route the API by location and preserve URIs as designed.
- Observe requests distributed across both catalog replicas.
- Forward the request ID and required headers to backends.
- Correlate a request across the response, access log, and application log.
- Induce and diagnose 404, 500, 502, and 504 errors.
- Verify Docker DNS and internal connectivity from Nginx.
- Validate config before reload and verify after changes.
- Clean up the lab environment without affecting other workloads.

## 20. Official References

- [NGINX Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): configuration structure, server, and location.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): server_name, location, return, root, and HTTP directives.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy headers, buffering, and timeouts.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups, load balancing, and keepalive.
- [NGINX Logging](https://nginx.org/en/docs/http/ngx_http_log_module.html): access_log, log_format, and request variables.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listeners, certificates, and SNI.
- [NGINX WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade and Connection headers.
- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): grpc_pass and gRPC upstreams.
- [NGINX Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): rate limiting.
- [Docker Compose Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery and inter-container networking.
- [Docker Compose Services](https://docs.docker.com/reference/compose-file/services/): service, healthcheck, expose, and depends_on.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent and tracestate.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): instrumentation, context propagation, and Collector.
