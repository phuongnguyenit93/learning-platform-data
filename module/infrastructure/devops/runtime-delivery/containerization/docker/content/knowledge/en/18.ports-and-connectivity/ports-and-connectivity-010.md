# Hands-On: Tracing a Request from Client to the Exact Handling Process

A user calls `http://localhost:18080/trace` and gets `502 Bad Gateway`. The development team sees the container is `Up`, Docker published the port, and the app logged "server started." So **how far did the request get**: did it never leave the client, stop at the host port, reach the reverse proxy without reaching the backend, or hit the right socket yet get handled by another process?

This lesson belongs to the **Ports and Connectivity** chapter of the Docker module. We trace with evidence from **client → DNS/target IP → host port → Docker publishing/forwarding → reverse proxy container → internal network → listening socket → application PID and handler → response**. The emphasis is verifying **which exact process actually handled the request**, instead of guessing from container names, image tags, or a single startup log line.

You will build a Docker Compose lab with Nginx and Python, generate a **request ID** to correlate logs across every hop, and use `curl`, `docker compose port`, `docker inspect`, `docker top`, `docker logs`, and appropriate socket/route tools. The lesson concludes with intentional failure scenarios, an investigation checklist, and safe practices across Linux Docker Engine, Docker Desktop, and CI/CD.

**Scope:** examples prioritize Linux containers on a user-defined bridge network. Docker Desktop on Windows/macOS adds its own VM/port-forwarding layer; Docker Engine may use NAT/PAT, firewall rules, and optionally a userland proxy. Never assume every host runs a `docker-proxy` process or routes container IPs directly from the host.

## 1. Mapping Every Hop Along an HTTP Request Path

In the main lab, the client calls `127.0.0.1:18080`. Docker publishes that port to port `80` inside the Nginx container (`edge`). Nginx receives the HTTP request and forwards it to upstream `api:8000`, where Python actually serves it.

```mermaid
flowchart LR
    CLIENT["Client<br/>curl 127.0.0.1:18080"] --> HOST["Host / Docker Desktop<br/>published 18080"]
    HOST -->|"Docker port publishing"| EDGE["Container edge<br/>Nginx LISTEN :80"]
    EDGE -->|"Docker DNS: api → IP<br/>TCP :8000"| APP["Container api<br/>Python LISTEN :8000"]
    APP --> HANDLER["Handler /trace<br/>os.getpid() + request_id"]
    HANDLER --> APP
    APP --> EDGE
    EDGE --> CLIENT
```

Each arrow corresponds to a **testable hypothesis**:

| Hop | Question to answer | Appropriate evidence |
| --- | --- | --- |
| 1. Client | Are URL, scheme, IP, hostname, and port right? | `curl -v` or `curl -i`, DNS lookup |
| 2. Host entry | Which host IP/port does Docker publish to which container? | `docker compose port`, `docker ps`, `docker inspect .NetworkSettings.Ports` |
| 3. Docker forwarding | Do packets traverse NAT/port forwarding/firewalls cleanly? | Docker mappings, routes/firewalls, and packet trace only when needed |
| 4. Reverse proxy | Which request did Nginx receive, and what status did it return? | Access/error logs, `$request_id`, `$upstream_addr` |
| 5. Internal network | Can Nginx resolve and connect to `api:8000`? | Docker network inspect, DNS, TCP/HTTP probe from `edge` |
| 6. Application socket | Is the app listening on the right IP/port? | Bind address, `ss -lnt` if available, socket check in namespace |
| 7. Process/handler | Which PID received and handled the exact request? | Response ID and process logs, `os.getpid()`, `docker top`, `/proc` |
| 8. Response | Did the response traverse back through the proxy with intact status/body? | HTTP headers/body, logs on both ends, trace ID |

A proxied request spans **at least two distinct TCP connections**: client → Nginx and Nginx → Python. Thus, the peer IP Python sees is usually **Nginx's IP**, not necessarily the original user's IP. That is why you correlate proxy logs via request ID rather than relying solely on backend `remote_addr`.

## 2. Distinguishing Four Ports/IPs So You Never Trace the Wrong Target

Assume:

```text
Host loopback:          127.0.0.1:18080
Container edge:         :80
Internal Docker DNS:    api
Container api:          :8000
```

| Value | Meaning | Who uses it directly? |
| --- | --- | --- |
| `127.0.0.1:18080` on local client | Host IP/port published by Docker | `curl`/browser on the host itself |
| `0.0.0.0:80` inside `edge` | Nginx listens on all interfaces **in `edge`'s container namespace** | Docker port forwarding and permitted internal clients |
| `api:8000` | Service DNS + container port on the Compose network | Nginx or same-network containers |
| `0.0.0.0:8000` inside `api` | Python binds all interfaces in `api`'s namespace | Connections arriving at container IP from `edge` |
| `127.0.0.1:8000` inside `api` | Python listens only on **`api`'s own** loopback | Processes in `api`'s network namespace |

**`0.0.0.0` is a bind/listen address**, not a concrete destination IP to type into a browser when testing. **`localhost` is always inside the calling network namespace**: `localhost` in Nginx is not `localhost` in Python, and `localhost` inside a container is not by default the host laptop.

### `EXPOSE` Is Not Port Publishing

In a Dockerfile:

```dockerfile
EXPOSE 8000
```

only declares metadata that the app expects to use port 8000. It **does not open a host port**, does not make a process listen, and does not guarantee firewall permission.

In Compose:

```yaml
ports:
  - "127.0.0.1:18080:80"
```

`18080` is the host port; `80` is the **container port being published**. To reach `api` on the Compose network, Nginx must use **application port `8000`**, not host port `18080`.

## 3. Main Lab: Project Layout and Observation Goals

We create two containers:

- **`edge` (Nginx):** accepts external requests on port 80, published as `127.0.0.1:18080` on the host, attaches a request ID, proxies to `api:8000`, and writes access logs.
- **`api` (Python):** serves `/trace`, returns JSON containing **request ID, hostname, PID, local socket, remote socket**, and writes JSON logs to stdout.

Project directory `ps010-trace-lab`:

```text
ps010-trace-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── server.py
└── nginx/
    └── default.conf
```

**Prerequisites:** Docker Engine, Docker Compose v2, permission to pull images, and a terminal with `curl`. Multi-line commands use Bash/POSIX shell; in PowerShell, keep each command on one line or use appropriate line continuation. Port `18080` must be free on host `127.0.0.1`. Do not run on a shared daemon unless permitted to create/remove lab containers.

The lesson uses dedicated names `ps010-trace` and port `18080` to avoid colliding with existing apps. **Still verify those names/ports are unused by other projects before running.**

## 4. Writing the Python App: Returning the Handling Process PID

Create `api/server.py`:

```python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


HOST = os.environ.get("BIND_HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Avoid default log lines colliding with our structured JSON logs.
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        request_id = self.headers.get("X-Request-ID", "not-provided")
        local_ip, local_port = self.connection.getsockname()[:2]
        peer_ip, peer_port = self.connection.getpeername()[:2]

        body = {
            "request_id": request_id,
            "handler": "Python Handler.do_GET",
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "container_hostname": socket.gethostname(),
            "path": path,
            "local_socket": f"{local_ip}:{local_port}",
            "peer_socket": f"{peer_ip}:{peer_port}",
            "host_header": self.headers.get("Host", ""),
            "forwarded_for": self.headers.get("X-Forwarded-For", ""),
        }

        if path == "/healthz":
            body = {"status": "ok", "pid": os.getpid()}
            status = 200
        elif path == "/trace":
            status = 200
        else:
            body = {"error": "not found", "path": path, "pid": os.getpid()}
            status = 404

        payload = (json.dumps(body, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

        print(json.dumps({
            "event": "request_handled",
            "time_unix": time.time(),
            "request_id": request_id,
            "pid": os.getpid(),
            "path": path,
            "status": status,
            "peer_ip": peer_ip,
        }), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(json.dumps({
        "event": "server_started",
        "pid": os.getpid(),
        "bind_host": HOST,
        "port": PORT,
        "container_hostname": socket.gethostname(),
    }), flush=True)
    server.serve_forever()
```

The app uses Python's `ThreadingHTTPServer` for simple HTTP serving. Each request can run in **a thread**, while `os.getpid()` returns the **Python process** PID, not the thread ID. In real multi-worker apps, the PID can vary across requests—making logging both request ID and PID even more essential.

Create `api/Dockerfile`:

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY server.py ./server.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8000
USER 10001:10001
CMD ["python", "-u", "server.py"]
```

Intentional choices:

- Uses only Python standard library, needing no `pip install`.
- Exec-form `CMD` keeps Python as the main process without an intermediate shell wrapper.
- Port 8000 is above 1024 so a non-root user can bind it on standard Linux setups.
- `EXPOSE 8000` documents the interface without **publishing a host port**.
- Logs go to stdout for `docker logs`/`docker compose logs`.
- `BIND_HOST` toggles between `0.0.0.0` and `127.0.0.1` for controlled failure labs.

**Security:** `forwarded_for` reflects proxy-forwarded headers and can include client-supplied values from earlier hops. In production, trust client-identity headers only from **trusted proxies** that strip/normalize untrusted inputs; never treat arbitrary `X-Forwarded-For` values as an authenticated identity.

## 5. Writing the Nginx Reverse Proxy: Generating Request IDs and Logging Upstream

Create `nginx/default.conf`:

```nginx
log_format trace
    'rid=$request_id client=$remote_addr '
    'method=$request_method uri="$request_uri" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';

access_log /dev/stdout trace;
error_log /dev/stderr warn;

server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        add_header X-Request-ID $request_id always;
        add_header X-Trace-Hop edge always;
    }
}
```

In standard Nginx images, `/etc/nginx/conf.d/default.conf` is included inside Nginx's `http` context, where `log_format` is valid.

Notable fields:

| Nginx variable | Meaning | What does it prove? |
| --- | --- | --- |
| `$request_id` | ID generated by Nginx per request | Correlates response, edge access log, and app log |
| `$remote_addr` | Peer IP seen by Nginx | Not always the original end-user IP |
| `$status` | HTTP status returned by Nginx | Distinguishes proxy errors from backend errors |
| `$upstream_addr` | Upstream IP/port Nginx connected to | Confirms where traffic was forwarded to `api` |
| `$upstream_status` | HTTP status from upstream if received | Confirms whether the backend replied |
| `$request_time` | Total request duration per Nginx | Measures proxy-side total duration |
| `$upstream_response_time` | Upstream response duration if any | Pinpoints slow hops; not a full distributed trace |

Because `proxy_pass http://api:8000` uses a static hostname, Nginx queries Compose network DNS to resolve `api`. Container IPs can change on recreate; Nginx configured with a static upstream hostname **may cache the initial resolution until reloaded or restarted**, depending on resolver settings. In this lab, after recreating `api`, we restart `edge` so stale DNS caching is not confused with the failure under test.

`X-Trace-Hop` is solely an illustrative header showing the response passed through Nginx. It **does not authenticate** requests or prove trustworthiness when other clients/proxies can inject or alter headers.

## 6. Compose: Publishing the Right Port Only on the Host

Create `compose.yaml`:

```yaml
name: ps010-trace

services:
  api:
    build:
      context: ./api
    environment:
      BIND_HOST: "0.0.0.0"
      PORT: "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 5s

  edge:
    image: nginx:1.28-alpine
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

**Explanation:**

- Compose creates a project-scoped default network connecting `api` and `edge`.
- `api` has no `ports`, yet **Nginx can reach `api:8000` on the shared network**.
- `edge` publishes **host `127.0.0.1:18080` → `edge` container port `80`**, without publishing Python's port 8000.
- `read_only: true` prevents the container from modifying the mounted Nginx config under normal conditions.
- `create_host_path: false` fails early if `./nginx/default.conf` is missing instead of accidentally creating a host directory.
- `depends_on: condition: service_healthy` waits for `api`'s healthcheck to turn healthy before starting `edge`; note that the healthcheck **only verifies `/healthz` inside `api`'s namespace**, not the client → Nginx → api path.

Using `127.0.0.1` on the host limits external access during the lab. Docker Engine versions older than 28.0 have a security advisory regarding localhost-bound ports potentially being reachable from same-L2 hosts; production must always verify Docker version, firewalls, and actual network policies.

## 7. Lab 1 — Sending the First Request and Confirming Both Hops

### Step 1. Pre-Flight Checks

From inside `ps010-trace-lab`:

```bash
docker compose version
docker compose config
docker compose ps
```

If files are missing or YAML is invalid, fix them before proceeding. If host port `18080` is already in use, pick a **free** port and update `compose.yaml` and subsequent `curl` commands consistently rather than stopping someone else's app.

### Step 2. Build and Run

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 api
docker compose logs --tail 30 edge
```

Once healthy, `api` logs contain `server_started` with `bind_host=0.0.0.0`, `port=8000`, and PID. That is **evidence the process started**, not **proof that requests actually reach this process**.

### Step 3. Call from the Client

```bash
curl -i "http://127.0.0.1:18080/trace?case=first"
```

Headers should look like:

```text
HTTP/1.1 200 OK
X-Request-ID: <request-id-do-nginx-tao>
X-Trace-Hop: edge
Content-Type: application/json; charset=utf-8
```

Illustrative body:

```json
{
  "request_id": "<request-id-do-nginx-tao>",
  "handler": "Python Handler.do_GET",
  "pid": 1,
  "ppid": 0,
  "container_hostname": "<hostname-api>",
  "path": "/trace",
  "local_socket": "<ip-api>:8000",
  "peer_socket": "<ip-edge>:<ephemeral-port>",
  "host_header": "127.0.0.1",
  "forwarded_for": "<ip-nhin-thay-tu-edge>"
}
```

**Values are illustrative, not measured logs.** PID is often `1` when Python is the main process with no init wrapper, though not mandatory; peer address, IPs, and ephemeral port are runtime-assigned. `ppid` can also differ by namespace/process tree.

### Step 4. Correlate Request ID in Nginx Logs

```bash
docker compose logs --tail 50 edge
```

Find the `rid=...` line matching the `X-Request-ID` header. It looks like:

```text
rid=<same-id> client=<client-visible-ip> method=GET
uri="/trace?case=first" status=200 upstream=<api-ip>:8000
upstream_status=200 request_time=... upstream_time=...
```

Seeing `status=200` and `upstream_status=200` in `edge`'s access log confirms Nginx received the request and obtained an HTTP reply from the upstream. `upstream_addr` reveals the actual destination `edge` connected to—stronger evidence than the intended container name in config.

### Step 5. Correlate the Same ID in Python Logs

```bash
docker compose logs --tail 50 api
```

Find the `request_handled` event with matching `request_id`, `path=/trace`, and `status=200`. Cross-check the `pid` in the log with the `pid` in the JSON response. **This is application-layer proof that this exact request reached that specific handler inside that Python process.**

With multi-worker or multi-threaded apps, request IDs map **which request → which worker**, instead of assuming PID 1 always handles requests. In production, enforce correlation/trace IDs and structured logging while keeping sensitive request data out of logs.

### Step 6. Direct Check of `/healthz`

```bash
curl -i http://127.0.0.1:18080/healthz
```

`200` on `/healthz` shows the proxy path works at that moment. Still, a trivial health route can pass while business routes fail; verify actual handlers using `/trace` and functional tests.

## 8. Tracing Back from Host Port to the Right Container

When multiple containers run, **never start by guessing container names from a project**. First establish which container Docker actually assigned the listening host port to.

### 8.1. Using Compose to Inspect Port Mappings

```bash
docker compose ps
docker compose port edge 80
```

In this lab, `docker compose port edge 80` should print `127.0.0.1:18080`. Whenever you change ports in Compose, read the active mapping here instead of relying on memory.

### 8.2. Get the Container ID and Inspect `docker port`

```bash
docker compose ps -q edge

# Replace EDGE_ID with the actual ID from the previous command:
docker port EDGE_ID
docker inspect --format '{{json .NetworkSettings.Ports}}' EDGE_ID
```

`NetworkSettings.Ports` describes container ports and host bindings. Illustrative JSON:

```json
{
  "80/tcp": [
    {
      "HostIp": "127.0.0.1",
      "HostPort": "18080"
    }
  ]
}
```

Because `api` has `EXPOSE 8000` yet **no `ports`** in Compose, `docker port` for `api` prints no host mapping for 8000. That **does not stop** `edge` from calling `api:8000` over the shared Docker network.

### 8.3. `docker ps PORTS` Is a Hint; `inspect` Is Evidence

`docker ps` may print `127.0.0.1:18080->80/tcp`. Yet the `PORTS` column also lists ports that are merely `EXPOSE`d, such as `8000/tcp`, which newcomers often mistake for published ports. Read the **`->` arrow** carefully and confirm with `docker port` or `inspect`.

### 8.4. When Host Ports Are Dynamically Assigned by Docker

Example:

```bash
docker run --rm -d --name ps010-ephemeral -p 80 nginx:1.28-alpine
docker port ps010-ephemeral 80/tcp
docker rm -f ps010-ephemeral
```

With `-p 80`, Docker picks the **host port** automatically, unlike `-p 18080:80`. Never guess port numbers in tests; read Docker's assignment after container creation. If `ps010-ephemeral` already exists, pick a different lab name instead of deleting someone else's container.

## 9. From Nginx to `api`: Internal DNS, Networks, and Container Port

`edge` and `api` share the Compose-created network; `api` is registered under its **service name**. This is a **container → container** hop, bypassing host port 18080.

### 9.1. Inspect Which Networks Each Container Joins

```bash
docker compose ps -q edge
docker compose ps -q api

# Replace IDs with actual output from each command:
docker inspect --format '{{json .NetworkSettings.Networks}}' EDGE_ID
docker inspect --format '{{json .NetworkSettings.Networks}}' API_ID

docker network ls
```

The default network is typically named `ps010-trace_default`; verify the real name with `docker network ls` because Compose project names can be overridden. Then inspect it:

```bash
docker network inspect ps010-trace_default
```

Match `api`'s actual endpoint IP against the `upstream_addr` logged by Nginx. When both match, you have linked the **proxy upstream** to the **exact network container**.

### 9.2. Probe Directly from the Nginx Container to Python

```bash
# Alpine-based Nginx normally includes BusyBox wget for HTTP tests:
docker compose exec edge \
  wget -S -O - http://api:8000/trace
```

This command bypasses the host port and goes straight across the internal network to `api`. The JSON response shows `request_id=not-provided` because it bypassed Nginx's `proxy_set_header` directives—completely expected.

If a container lacks `wget`, `curl`, `getent`, or `nslookup`, use tools inside an **approved debug container**, or run probes with the image's standard library. Never install tools into production containers just for one command.

### 9.3. Probe by Name Instead of IP

In Compose, Nginx should reference `http://api:8000` because service IPs can change on recreate. Avoid hardcoding `proxy_pass http://172.x.y.z:8000` from a one-off `inspect`. When using hostnames backed by multiple replicas or upstream pools, verify DNS/caching/load-balancing behavior and per-request logs to pinpoint the real backend.

## 10. Down to the Socket and PID: Main Process vs. Handler

A container is **not** guaranteed to be a single process. It may run PID 1 as init or master alongside multiple worker processes/threads serving requests.

### 10.1. `docker top` Shows Processes Inside the Container

```bash
docker compose ps -q api

# Replace API_ID with the actual ID:
docker top API_ID
```

Output shows `python -u server.py` and PIDs from the daemon host's view. Still, **listing a process does not prove that process handled the request**. Cross-check the PID in the response/logs against the process info to complete the chain of evidence.

### 10.2. Container PID Is Not Identical to Host PID

Inside the container:

```bash
docker compose exec api sh -c \
  'cat /proc/1/comm; tr "\000" " " < /proc/1/cmdline; echo'
```

This prints the name and command line of **PID 1 in the container's PID namespace**. On a Linux daemon host, `docker inspect` reveals the host PID of the root container process:

```bash
docker inspect --format '{{.State.Pid}}' API_ID
```

Host PID and container PID can **differ**. On Docker Desktop, `State.Pid` belongs to the daemon's Linux VM/backend namespace, **not a PID you can look up in Windows Task Manager or macOS Activity Monitor**.

**Debugging trap:** running `docker compose exec api python -c 'import os; print(os.getpid())'` spawns a **brand-new Python process created by `exec`**, not the listening HTTP server's PID. Read the PID returned by the handler or map via `docker top`/`/proc`.

### 10.3. Inspecting Listening Sockets

If a runtime/debug container includes `ss` from iproute2:

```bash
ss -lnt
ss -lntp
```

Target output in `api`'s namespace looks like:

```text
LISTEN 0 128 0.0.0.0:8000 0.0.0.0:*
```

Process/PID details from `ss -p` appear only when **privileges and PID namespace visibility allow**. A debug container sharing only the network namespace without the PID namespace sees the `LISTEN` socket **without seeing the owning process**. Conversely, running `ss` only on the Linux host misses sockets isolated inside container namespaces.

Do not assume `python:3.13-alpine` or `nginx:alpine` includes `ss`. In this lab, the app explicitly logs `bind_host`, PID, and `local_socket`, giving reliable verification without extra system tools.

### 10.4. Which Socket Is the Listener and Which Is the Connection?

An HTTP server has a **listening socket** at `0.0.0.0:8000` and **established sockets** for accepted requests. When Python reports `local_socket=<ip-api>:8000` and `peer_socket=<ip-edge>:<ephemeral-port>`, those are the endpoints of the **accepted connection**, not necessarily the original bind string.

Between Nginx and Python, Nginx's source port is an **ephemeral port**, distinct from 80 and 18080. Do not mistake it for a new port requiring publishing; it is the transient source port chosen by the TCP stack for the upstream connection.

## 11. Lab 2 — Intentionally Binding Backend to Loopback to Trigger 502

Goal: prove the app is **running and reachable on `127.0.0.1` inside the container itself**, yet Nginx **cannot reach it over the container IP** when Python binds only loopback.

### Step 1. Change `BIND_HOST` in Compose

In `compose.yaml`, under service `api`, edit:

```yaml
environment:
  BIND_HOST: "127.0.0.1"
  PORT: "8000"
```

Leave `edge` and `proxy_pass` untouched.

### Step 2. Recreate `api`, Then Restart the Proxy

```bash
docker compose up -d --no-deps --force-recreate api
docker compose restart edge
docker compose ps
docker compose logs --tail 20 api
```

`up --force-recreate` applies the updated environment to `api`. `restart edge` restarts Nginx so it resolves `api` to the new endpoint, avoiding stale cached IPs from before `api` was recreated.

The `/healthz` healthcheck inside `api` may still report **healthy** because it probes `127.0.0.1:8000` within `api`'s own namespace. This proves healthchecks **do not verify the path from the proxy**.

### Step 3. Compare Both Call Locations

Inside `api`, call its own loopback:

```bash
docker compose exec api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/trace', timeout=3).read().decode())"
```

Expected: HTTP 200. Now from `edge`:

```bash
# Expected to FAIL while Python binds only 127.0.0.1:
docker compose exec edge wget -S -O - http://api:8000/trace
```

And from the host:

```bash
curl -i http://127.0.0.1:18080/trace
```

Expect **502 Bad Gateway** from Nginx. Nginx error logs may show `connect() failed (111: Connection refused) while connecting to upstream`, while `api` logs have no `request_handled` event for Nginx's request.

**Conclusions from evidence:**

- Python is running and the loopback socket inside `api`'s namespace works.
- Nginx received the host request, yet could not connect to `<api-ip>:8000`.
- The fault is the **bind address**, not Python failing to start or missing `EXPOSE`.

### Step 4. Restore the Lab

Restore `BIND_HOST: "0.0.0.0"` and run:

```bash
docker compose up -d --no-deps --force-recreate api
docker compose restart edge
curl -i http://127.0.0.1:18080/trace
```

Verify HTTP 200 and matching request IDs across both logs again. **Never use `--network host` or `--privileged` to work around a loopback bind error.**

## 12. Lab 3 — Publishing the Wrong Container Port: Stopping at Host Entry

In the main lab, Nginx **listens on container port 80**. Intentionally change `edge`'s mapping to:

```yaml
ports:
  - "127.0.0.1:18080:9999"
```

This is a **fault-injection edit**, not a config to keep. Nginx still listens on `:80`, while Docker forwards host `:18080` to **container `:9999`**, where nothing is listening.

### Execute

```bash
docker compose up -d --no-deps --force-recreate edge
docker compose port edge 9999
curl -v --connect-timeout 3 http://127.0.0.1:18080/trace
```

Depending on port-forwarding implementation, the client sees `connection refused`, `connection reset`, or timeout. **This is not an HTTP 502 from Nginx**, because the request **never reached Nginx's `:80` listener**.

Check:

```bash
docker compose logs --tail 30 edge
docker compose logs --tail 30 api
```

Seeing no new access log line in `edge` for the request indicates it stopped **before reaching Nginx**; still match timestamps and IDs to avoid reading older log lines.

### Restore

Revert the mapping to:

```yaml
ports:
  - "127.0.0.1:18080:80"
```

And:

```bash
docker compose up -d --no-deps --force-recreate edge
docker compose port edge 80
curl -i http://127.0.0.1:18080/trace
```

Compare with Lab 2:

| Lab | TCP from client reaches Nginx `:80`? | Can Nginx reach API? | Typical error |
| --- | --- | --- | --- |
| **Lab 2:** API bound to loopback | Yes | No | HTTP **502** emitted by Nginx |
| **Lab 3:** Host published to `edge:9999` | No | Never reaches upstream step | TCP refused/reset/timeout; no Nginx access log for that request |

## 13. Tracing Hostnames, DNS, TLS, and HTTP Host

The lab uses literal IP `127.0.0.1` to skip external DNS. In real environments, users call `https://app.example.com`, requiring checks across **DNS → target IP → TLS endpoint → virtual host → upstream**.

### 13.1. What IP Does DNS Resolve To?

Depending on OS, run:

```bash
# Tools available on many Unix environments if installed:
getent ahosts app.example.com
nslookup app.example.com
```

This is an **example domain**, not a real lab endpoint. `curl -v` normally prints the IP it intends to connect to; `getent`/`nslookup` may differ due to resolver configs, DNS caches, IPv6, or split-horizon VPNs.

Resolving DNS properly **does not prove a port listens on the right service**. One host IP can also serve multiple hostnames/virtual hosts; HTTP `Host` headers and TLS SNI can determine which backend handles the request.

### 13.2. Pin DNS in a Single Test with `curl --resolve`

When you know the expected server IP and want to test a hostname:

```bash
# Syntax only: replace IP, domain, and port with an authorized test target.
curl --resolve app.example.com:443:192.0.2.10 \
  -v https://app.example.com/
```

`192.0.2.10` is a documentation-reserved address (TEST-NET), **not a real server**; this command is illustrative only. `--resolve` tells `curl` to connect to the specified IP while sending the URL's hostname for `Host`/SNI and validating certificates normally.

**Never add `-k`/`--insecure` just to bypass TLS errors** during production investigations: doing so disables one of the key checks confirming you reached the authentic target.

### 13.3. HTTP Status Codes vs. TCP Errors

| Outcome | Hops traversed | Indication |
| --- | --- | --- |
| `Could not resolve host` | Failed before resolving IP | DNS / client configuration |
| `Connection refused` | TCP failed to connect at target | Wrong port, no listener, active reject |
| `Connection timed out` | Connection incomplete / no timely reply | Route/firewall/NAT/silent target |
| HTTP `404` with request ID from API | Traversed proxy; handler found no route | Wrong path/method/app routing |
| HTTP `502` from Nginx | Reached reverse proxy; upstream returned invalid/no response | Bind address, stale DNS, port, backend crash |
| HTTP `504` from Nginx | Proxy waited on upstream past configured timeout | Slow backend, incomplete connection, timeout |
| HTTP `200` with wrong data | Some backend handled the protocol successfully | Wrong service/version/route, proxy, or cache |

Classify based on **headers, logs, and request IDs from the exact timestamp**. Never treat HTTP 200 as proof the request hit **the right process version** until you verify instance identity, digest, hostname, and PID.

## 14. Linux Host: NAT/Firewall and Limits of `ss`/`tcpdump`

On Linux Docker Engine using bridge mode, port publishing can be implemented via **firewall/NAT rules** (iptables or nftables, depending on backend) and optionally **userland-proxy**. Extra network layers apply on Docker Desktop.

### 14.1. `ss -lntp` on the Host Is Not the Whole Truth

```bash
# Run on Linux host if iproute2 is installed:
ss -lnt
ss -lntp
```

You **may** see a listener or `docker-proxy` on host port 18080 if userland proxy is enabled. Yet when forwarding uses kernel NAT/firewalls, **there need not be a user-space process visible in `ss` holding that host TCP port**. Therefore:

- `docker compose port`/`docker port` and `docker inspect .NetworkSettings.Ports` show publishing configuration/intent.
- `curl` and logs prove requests actually traverse the path.
- `ss` helps find host processes occupying ports or active sockets, yet **cannot prove Docker did not publish a port**.

### 14.2. Inspect Firewalls/NAT Only When Authorized

On some Linux hosts:

```bash
# Read-only; requires admin rights and installed tools:
sudo iptables -t nat -S
sudo nft list ruleset
```

Exact commands vary by backend and policy. **Never directly edit Docker-managed chains** as a "quick fix" for routing errors: Docker may recreate rules, and manual edits can expose ports unexpectedly or break networking for other containers.

### 14.3. Packet Capture Is a Last Step, Not the First

On a Linux host with `tcpdump` and authorization:

```bash
# Run only in labs or with explicit security/privacy approval:
sudo tcpdump -ni any 'tcp port 18080 or tcp port 8000'
```

On a host/VM, capture location determines which hop you observe; NAT rewrites source/destination fields across hops. On Docker Desktop, capturing on the Windows/macOS host **does not by default see bridge traffic inside the Linux VM**. Captures can expose sensitive data; enforce strict time limits, filters, access controls, and retention policies.

**Never conclude no traffic exists merely because one interface capture missed packets.** Whether you captured on the right namespace/interface is itself a hypothesis to verify.

### 14.4. Inspecting Network Namespaces with `nsenter`

On a **Linux daemon host**, with admin privileges and appropriate tools:

```bash
# HOST_PID is the verified value from docker inspect .State.Pid.
# Illustrative command entering the network namespace to inspect sockets/routes:
sudo nsenter -t HOST_PID -n ss -lnt
```

`-n` enters only the **network namespace**. Mapping sockets to PIDs via `ss -p` also depends on permissions and PID namespace/procfs alignment; **`nsenter -n` alone may not suffice**. On Docker Desktop, never treat the Linux VM's PID as a Windows host PID.

## 15. Why Request IDs Matter Across Multiple Proxies and Workers

In the lab, Nginx generates `$request_id` and forwards it to Python via `X-Request-ID`. In production, requests can traverse a CDN, load balancer, API gateway, Nginx, and multiple services:

```mermaid
flowchart LR
    USER["Client"] --> CDN["CDN / LB"]
    CDN --> EDGE["Ingress / Nginx"]
    EDGE --> SVC["Service A"]
    SVC --> DEP["Service B / DB"]
    NOTE["Correlation / trace IDs"] -.-> EDGE
    NOTE -.-> SVC
    NOTE -.-> DEP
```

An ID helps only when components **log and forward it consistently**:

- Log timestamp, service, container/pod identity, request ID, path/method, and status.
- Log **`upstream_addr`/`upstream_status`** at the reverse proxy.
- Log PID/worker identity or span/trace ID in the application when needed.
- Keep logs searchable and **never log passwords, tokens, session cookies, or sensitive payloads** just for tracing.
- For distributed tracing, adopt standards like **W3C Trace Context** (`traceparent`) with proper instrumentation rather than treating a lone `X-Request-ID` as full distributed tracing.

**Never unconditionally trust client-supplied request IDs.** The edge proxy should validate/normalize or generate fresh IDs before relying on them for sensitive decisions. In the lab, Nginx generates the ID per incoming request; Python simply **logs** it and never treats it as proof of authorization.

### HTTP 200 Yet Wrong Process

A classic deployment incident occurs when both `api-v1` and `api-v2` return HTTP 200, yet users receive responses from v1. Tracing to the exact handling process requires at least:

1. Request ID and timestamp.
2. Proxy `upstream_addr` for that request.
3. Network endpoint → backend container ID.
4. Container's image digest/version or deployment revision.
5. PID/worker and handler log carrying the matching request ID.

Seeing container v2 "Up" in `docker ps` **does not prove** the proxy routes requests to v2.

## 16. Common Errors Mapped by Stopping Point

| Symptom | Suspected hop | Non-destructive check | Remediation |
| --- | --- | --- | --- |
| `curl: Could not resolve host` | Client DNS | `curl -v`, hostname lookup, VPN DNS | Fix resolver/hostname; don't tweak Docker ports blindly |
| `curl: Connection refused` to `127.0.0.1:18080` | Host port / mapping / listener | `docker compose port edge 80`, `inspect Ports`, container status | Fix publish and target port; confirm host port is free |
| Connection timeout from external LAN machine | Firewall / host bind address / route | Check `ports` and firewall; test from host first | Publish only on required interfaces when approved |
| Container `Up` yet no HTTP response | App not listening on right port, worker crash, or unready startup | App logs, bind address, healthcheck, sockets | Fix listener/health/startup |
| Nginx returns `502`, Python healthcheck healthy | Python binds `127.0.0.1` only or wrong upstream | Call from `api` loopback, then from `edge` to `api:8000` | Bind `0.0.0.0` in container and verify upstream |
| Nginx returns `502` after recreating `api` | Nginx kept stale upstream DNS IP | Compare `upstream_addr` with new endpoint IP | Reload/restart proxy or configure dynamic resolver properly |
| Nginx returns `504` | Upstream timeout | Proxy access/error logs, app latency, request ID | Optimize app, tune timeouts deliberately |
| Nginx returns `404` while app logs matching ID | App route/handler | Compare `path` and handler in response/logs | Fix route/path/method |
| Nginx returns `404`, app sees no ID | Proxy routing / local static handler | Proxy config and access log | Fix `location`/`proxy_pass` |
| Host hits right port, lands on wrong service | Wrong Compose project/daemon/context or other process owns port | `docker context show`, `docker compose port`, inspect | Target right daemon/project/container |
| `docker ps` shows only `8000/tcp` | `EXPOSE` without publish | `docker port API_ID` | Publish only if host access is genuinely needed |
| `curl localhost` inside Nginx misses Python | Wrong namespace | Test `http://api:8000` | Use service DNS instead of loopback |
| `api` DNS fails from `edge` | Not sharing network or service down | `inspect Networks`, `docker network inspect` | Attach both to the same user-defined network |
| `docker exec ... print(os.getpid())` differs from app log PID | `exec` spawns a new process | `docker top`, `/proc`, PID from handler | Read handling process's PID, not a test tool PID |
| Host `ss` shows no `docker-proxy` | NAT-only implementation | Docker mappings + request logs | Do not assume this is an error |
| App returns 200 from stale version | Stale routing / load balancing / cache | Request ID + upstream IP + image revision | Update routing/deployment and verify exact instance |
| HTTPS certificate error while HTTP works | TLS/SNI/trust chain | `curl -v`, hostname, cert chain | Fix TLS config; never use `-k` as a fix |
| Port access on Docker Desktop differs from Linux | VM forwarding differs from native daemon host | `docker compose port`, Desktop networking, host request | Use published ports; don't rely on container IPs |

### Separating Where Logs Appear vs. Where They Are Missing

| Evidence observed | Likely explanation |
| --- | --- |
| Client fails before DNS; no edge log | Connection never reached host target |
| Docker mapping valid, yet no edge access log | Wrong target port/firewall, listener down, wrong timestamp, or traffic hitting another daemon |
| Edge access log has 502; app has no request ID | Proxy received request, yet upstream failed to process/reply |
| Edge status 200 and app logs matching ID/PID | Request reached backend handler and returned a response |
| App logged ID, yet edge returned 504 | Backend processed/logged it, yet proxy did not receive reply in time |

Never prove a "non-occurrence" solely from an absent log line: logs can be filtered, buffered, lost, read from the wrong container/timezone, or truncated beyond the last 50 lines. Correlate **timestamps and IDs** alongside actual log config.

## 17. Comparing Docker Compose, Docker Desktop, and Production

### Docker Compose on a Linux Host

With a user-defined bridge:

- Clients on the Linux host target the published port.
- Docker handles publishing via firewall/NAT/userland proxy per config.
- `edge` has its own IP and listens on port 80.
- `edge` calls `api:8000` directly over the Docker network, needing **no host port** on `api`.

### Docker Desktop on Windows/macOS

Linux containers live inside a VM/backend; Desktop forwards published ports from host to container environment. Therefore:

- Use `127.0.0.1:18080` on the laptop to test properly published ports.
- Do not assume `curl http://<container-ip>:80` from Windows/macOS works directly.
- `docker inspect .State.Pid` and bridge interfaces live inside the Linux backend, not native host OS processes/interfaces.
- Desktop VPNs, proxies, and DNS can add another hop. Inspect Docker Desktop settings/diagnostics when host requests behave differently from container requests.

### Production Reverse Proxies / Load Balancers

In production, clients may traverse:

```text
Client -> Internet/LAN -> firewall -> load balancer -> TLS proxy
       -> host/ingress -> Docker/Kubernetes network -> service -> worker PID
```

To trace to the exact process, record **the real hops traversed** instead of assuming every request hits one Docker host port. In Kubernetes, trace Ingress/Gateway, Service endpoints, Pod/container identity, and app traces; in Swarm, include routing mesh/overlay. This Docker Compose lab builds the investigative habit—it **does not replace** production infrastructure diagrams.

### When Is `--network host` Appropriate?

Host network mode works differently: the container shares the host's network namespace and `-p` does not perform bridge publishing. It is **not a quick fix for a bad port mapping or a loopback-bound app**. Use it only after evaluating requirements, risks, and platform/version support.

## 18. Checklist for Tracing Requests from Outside In

When handed a ticket saying "cannot reach the Docker app," follow this order:

1. **Record the exact request:** timestamp, method, URL, hostname/IP, port, protocol, and request ID if present—omit tokens.
2. **Test from the client:** `curl -v` to separate DNS/TCP/TLS/HTTP.
3. **Check Docker context:** avoid querying the wrong daemon.
4. **Locate published ports:** `docker compose port`, `docker port`, `docker ps`, and `inspect Ports`.
5. **Match target port:** does Nginx/app **listen on that exact port inside the container**?
6. **Check container state/health:** `docker compose ps` and `docker inspect .State`.
7. **Inspect reverse proxy logs:** request ID, status, upstream addr/status/time.
8. **Verify network membership:** `edge` and `api` share a network with working service DNS.
9. **Probe from proxy container:** `wget/curl http://api:8000` on the shared network.
10. **Check bind address:** `0.0.0.0` vs. `127.0.0.1` inside API's namespace.
11. **Identify worker PID:** handler response/logs, `docker top`, `/proc`; account for PID namespaces.
12. **Correlate response with logs:** matching ID across hops, plus matching timestamp/status/path.
13. **Check backend version:** image digest and revision, especially for HTTP 200 returning stale data.
14. **Only when needed, inspect host system:** routes, firewalls/NAT, `ss`, authorized packet captures.
15. **Apply minimal fix and retest end-to-end:** avoid restarting daemons, opening entire firewalls, or adding `--privileged` unnecessarily.

### Clean Up Lab Resources

Once all labs are complete and `compose.yaml` is restored to normal:

```bash
# Run inside ps010-trace-lab after confirming the right Compose project.
docker compose ps
docker compose down
```

`down` removes containers/networks created by the project; it **does not delete host source code or configs**. This lab uses no named volumes or databases. Never run `docker system prune` or mass-delete containers/networks on a shared machine.

## 19. Self-Check Questions and Exercises

**Q1.** A client calls `127.0.0.1:18080` in the lab. List in order every port and main process the request traverses.

**Q2.** Why does `EXPOSE 8000` in Python's Dockerfile not create host port 8000?

**Q3.** Why does `edge` call `http://api:8000` instead of `http://127.0.0.1:18080`?

**Q4.** A request returns HTTP 200 and header `X-Trace-Hop: edge`. Is that enough evidence that a specific Python PID handled it? What else is needed?

**Q5.** Nginx logs show `rid=abc`, `upstream_addr=172.x.y.z:8000`, `upstream_status=200`. How do you tie this to the exact container and Python handler?

**Q6.** Why does `docker compose exec api python -c 'import os; print(os.getpid())'` not return the server's PID?

**Q7.** Container healthcheck `127.0.0.1:8000/healthz` is healthy, yet Nginx returns 502. What bind address setup explains this?

**Q8.** Host maps `127.0.0.1:18080:9999`, yet Nginx listens on `:80`. Why do Nginx access logs usually show no entry for new requests?

**Q9.** `ss -lntp` on a Linux host shows no `docker-proxy` process on the published port. Can you conclude Docker failed to publish it?

**Q10.** On Docker Desktop, why should you not treat container IPs or `State.Pid` as Windows host IPs or PIDs?

**Q11.** A request returns HTTP 404. How do you tell whether Nginx or the API handler generated it?

**Q12.** Why is `peer_socket` logged by Python usually not the original client's socket?

**Q13.** Why do request IDs in logs matter when `api` runs multiple worker processes or replicas?

**Q14.** After recreating `api`, Nginx still sends traffic to the old IP. What caused this and what is the proper fix?

**Q15.** Distinguish DNS error, TCP connection refused, TLS certificate error, and HTTP 502 by failing hop.

**Q16.** An operator wants to use `--network host` or `--privileged` to fix a port-mapping failure. What should you verify first?

**Q17.** An API returns HTTP 200 from an old code version. What artifacts must you gather to find the exact container/worker?

**Q18.** Why should you never automatically trust an `X-Forwarded-For` header sent by an arbitrary client for authorization?

### Answer Hints

1. Client → host `127.0.0.1:18080` → Docker publish to `edge:80` (Nginx) → Compose network to `api:8000` → Python handler/PID → response back in reverse.
2. `EXPOSE` is metadata only; host ports require `ports` or `-p`, and an app must actually listen.
3. `api` is another service on the internal network; `127.0.0.1` inside `edge` is `edge`'s loopback, while `18080` is a host port.
4. Not enough. You need a shared ID, `upstream_addr`, container IP, and backend response/log containing PID/handler.
5. Take ID `abc`, match `request_handled` in `api` logs, map the IP via `NetworkSettings.Networks`, and confirm PID and image revision.
6. `docker exec` spawns a **new process**; obtain the PID from the HTTP handler/logs, `docker top`, or the process tree.
7. Python binds only `127.0.0.1:8000` in `api`'s namespace; calls from `edge` to `api`'s IP are refused.
8. Traffic is forwarded to port `9999` with no listener, never reaching Nginx on `80`.
9. No. Docker may use NAT/firewalls without an observable `docker-proxy` listener in `ss`.
10. Docker Desktop uses a Linux VM/backend; container IDs/routes/processes live inside that backend, not directly on the host OS.
11. Correlate the request ID across `edge` access logs and `api` logs, checking `upstream_status` and response body/headers.
12. The reverse proxy opens a **new TCP connection** to the API; Python's peer is Nginx.
13. IDs tie a specific request to a specific worker/replica rather than guessing from a container's `Up` status.
14. Nginx may cache upstream DNS at startup; restart/reload it or configure a proper dynamic resolver, then re-verify `upstream_addr`.
15. DNS: failed before finding IP. Refused: TCP failed to reach a listener. TLS: handshake/cert. 502: proxy received HTTP yet upstream failed.
16. Inspect `docker compose port`, `inspect Ports`, listener bind addresses, internal networks, and logs; never raise privileges to mask config errors.
17. Record ID/timestamp, upstream IP, backend container ID, image digest/revision, handler/PID, and app logs.
18. Clients can spoof headers; trust only data sanitized by trusted proxies under explicit security policies.

## Official References

- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host IP/port, NAT/PAT, loopback bindings, and security notes.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): container networks, addressing, and published ports.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges, service DNS, and container communication.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): firewall backends, NAT, and host firewall interactions.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service names, dynamic IPs, container ports, and host ports.
- [Docker Docs — Compose port](https://docs.docker.com/reference/cli/docker/compose/port/): finding a service's host port.
- [Docker Docs — docker port](https://docs.docker.com/reference/cli/docker/container/port/): inspecting container port mappings.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): container network, process, and mount metadata.
- [Docker Docs — Compose depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on): healthcheck gating and service startup ordering.
- [Docker Docs — Docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): reading stdout/stderr captured by the log driver.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log formats and log variables.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` and header forwarding.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` standard for cross-service tracing.

**Key takeaway:** tracing to the exact process handling a request requires a **chain of evidence**, not just one `docker ps` or `curl`. Start from the URL and host port, confirm Docker publishes to the right container port, follow proxy access/upstream logs, inspect network endpoints, and **correlate the request ID with backend handler logs and PID**. When connectivity fails, pinpoint the stopped hop before editing configs; when HTTP 200 succeeds, still verify **the right backend, right version, and right worker**.
