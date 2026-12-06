# Web Applications Must Listen on the Right Interface

A web application can **run normally inside a container** yet remain unreachable from a browser on the Docker host or from another container. Typical scenario: the application logs `Listening on 127.0.0.1:8000`, Docker has `-p 18094:8000` mapped, HTTP requests from inside the container succeed, yet requests from the host or another service fail with `Connection refused`.

An often-overlooked root cause is **the IP address the application itself binds to when opening its listening socket**. In Linux bridge networking, each container typically has its own network namespace. Consequently, `127.0.0.1` **inside the container is not** `127.0.0.1` on the host or inside another container.

For an HTTP server to accept traffic arriving on the container's network interface, it usually needs to bind to `0.0.0.0` for IPv4 (or an appropriate interface address). However, doing so **does not mean exposing the host port to the Internet**. Keep two independent decisions separate:

- **Inside the container:** which interface and port does the application/web framework bind to?
- **On the Docker host:** which host interface does Docker publish the port on, and which clients are allowed to reach it?

This lesson belongs to the **Application Containerization** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It includes a buildable and runnable Python web app, a non-root Dockerfile, loopback vs. wildcard comparison, Docker CLI and Compose exercises, healthchecks, reverse proxies, IPv6, troubleshooting, and security controls to prevent unintended port exposure.

## 1. Objectives and Practice Scope

After this lesson, you will be able to:

1. Explain `127.0.0.1`, `0.0.0.0`, specific interface IPs, `::1`, and `::` when a web server binds a socket.
2. Distinguish **app listen address**, **container port**, Dockerfile `EXPOSE`, **host published port**, and client URLs.
3. Write a web application whose `WEB_HOST`/`WEB_PORT` are configurable from the environment.
4. Package it into a Docker image with `CMD`, `USER`, `.dockerignore`, stdout logs, and a health endpoint.
5. Test connectivity from **inside the web container**, **the Docker host**, and a **peer container** to pinpoint bind issues.
6. Run the app in Compose and connect via service DNS without relying on fixed container IPs.
7. Understand the limits of local healthchecks, reverse proxies, IPv4/IPv6, host networking, and rootless/Docker Desktop.
8. Evaluate port exposure scope, authentication, TLS, and hardening requirements for real deployments.

**Core assumption:** Docker Engine runs **Linux containers on a bridge network**. Other network modes and environments with proxies or VMs can change results; always verify against the actual environment.

## 2. Loopback and Wildcard Inside the Container Network Namespace

| Server Bind | Meaning Inside Container | Typical Consequence |
| --- | --- | --- |
| `127.0.0.1:8000` | Listens only on the container namespace's IPv4 loopback | Processes in the same namespace reach it; peers/host forwarding to the bridge IP usually fail |
| `0.0.0.0:8000` | Listens on all local IPv4 addresses in the namespace | Accepts traffic to both loopback and the container's network interface |
| `172.18.0.2:8000` | Listens only on one specific container IP | Fragile when container recreation changes the IP |
| `[::1]:8000` | IPv6 loopback only | Does not accept IPv4 traffic by default |
| `[::]:8000` | IPv6 wildcard | Dual-stack behavior depends on socket options and `IPV6_V6ONLY` |

`172.18.0.2` is an **illustrative** IP, not a fixed address. A server can bind only to an IP present in its namespace. `0.0.0.0` is a **server-bind wildcard notation**, not a destination address clients should use over the network.

### 2.1. Whose Localhost Is It?

~~~mermaid
flowchart LR
    subgraph HOST["Docker host"]
        H["Host loopback<br/>127.0.0.1:18094"]
        subgraph WEB["Container web · namespace A"]
            WL["lo: 127.0.0.1"]
            WE["eth0: 172.18.0.2"]
            S["Server :8000"]
        end
        subgraph PROBE["Container probe · namespace B"]
            PL["lo: 127.0.0.1"]
            PE["eth0: 172.18.0.3"]
        end
    end
    H -->|"Docker port forwarding"| WE
    PE -->|"web:8000"| WE
    WL -->|"localhost inside web"| S
    WE -.->|"Accepted only when server binds<br/>interface IP or wildcard"| S
    PL -.->|"probe localhost ≠ web localhost"| PL
~~~

Examples:

- A process **inside `web`** calling `http://127.0.0.1:8000` calls **`web` itself**.
- A process **inside `probe`** calling the same URL calls **`probe` itself**.
- A process **on the host** calling `http://127.0.0.1:18094` hits the host published port, if Docker published it.
- A process **inside `probe`** calling `http://web:8000` via Docker DNS connects to **`web`'s bridge IP**, provided both share a user-defined network.

**Mental model:** `localhost` is not a cluster-wide host name in Docker; it always resolves to the **network namespace of the process initiating the connection**.

### 2.2. Binding Wildcard Does Not Mean Exposing to the Public Internet

An app binding `0.0.0.0:8000` is merely ready to **accept connections arriving at IPv4 interfaces inside its own namespace**. Another client still requires destination DNS or IP, routing, network policy, port publishing or ingress, firewall rules, and authentication.

A backend service with no `ports:` can still accept requests from peers on the same Docker network while having no host port reachable from a browser. **Reachability** and **authorization** are separate requirements.

## 3. Three Things Often Confused: App Bind, EXPOSE, and `-p`

Consider:

~~~bash
docker run --rm \
  -p 127.0.0.1:18094:8000 \
  appbind-web:lab004
~~~

You will build this image in the hands-on section. Syntax:

~~~text
-p 127.0.0.1 : 18094 : 8000
         |         |       |
      Host IP   Host port  Container port
~~~

If the app inside the image uses:

~~~text
WEB_HOST=0.0.0.0
WEB_PORT=8000
~~~

then:

~~~text
Server in container:       0.0.0.0:8000
Docker host publishing:    127.0.0.1:18094 → container:8000
Browser on Docker host:    http://127.0.0.1:18094/
Peer in Docker network:    http://web:8000/
~~~

**Host-side `127.0.0.1` is not container-side `127.0.0.1`.** Docker port forwarding sends traffic to the container's network interface IP; it does not make a server bound to container loopback listen on the bridge interface.

### 3.1. Key Verification Matrix

| App Bind | Docker Publish | Host → Published Port | Peer → Container IP |
| --- | --- | --- | --- |
| `127.0.0.1:8000` | `-p 127.0.0.1:18094:8000` | Usually fails | Usually fails |
| `0.0.0.0:8000` | `-p 127.0.0.1:18094:8000` | Usually succeeds | Usually succeeds |
| `0.0.0.0:8000` | `-p 18094:8000` | Succeeds on published host interfaces | Usually succeeds |
| `0.0.0.0:8000` | Not published | No automatic host published port | Usually succeeds if sharing network |
| `127.0.0.1:8000` | Not published | No host port | Usually fails |

This table describes **standard bridge networking** when the service is running and unblocked by firewalls or policies. Docker Desktop, rootless Docker, host networking, and remote daemons can introduce differences.

### 3.2. Dockerfile `EXPOSE` Is Metadata

~~~dockerfile
EXPOSE 8000/tcp
~~~

`EXPOSE` **does not start a server**, **does not change the bind address**, and **does not publish a host port**. It only documents the port and protocol the image expects to use.

`docker run -P` can automatically publish `EXPOSE`d ports to backend-chosen host ports, yet still requires the application to actually listen on the right interface and port.

Similarly, Compose `expose:` does not publish host ports. Containers on the same user-defined bridge can usually reach a listening port even without `expose:`, as long as networking and routing permit it.

### 3.3. Risk of `-p` Without a Host IP

~~~bash
# Local development: restrict published port to host loopback
docker run -p 127.0.0.1:18094:8000 appbind-web:lab004

# No host IP specified: typically publishes on all host interfaces
docker run -p 18094:8000 appbind-web:lab004
~~~

The second command can expose the service to devices on the LAN or Internet depending on routing, firewalls, and security groups. Therefore, **never widen host port publishing just to work around an app binding to loopback**.

## 4. Designing a Web App for Containerization

A container-friendly web app typically features:

1. **Configurable listen address and port** via environment variables, CLI flags, or config files.
2. **No hardcoded container IPs**, since IPs can change upon recreation.
3. **Logging to stdout/stderr** for `docker logs` and centralized collection.
4. **A clear main process** handling stop signals for controlled shutdown.
5. **Health and readiness endpoints** with clear semantics and timeouts.
6. **Persistent state outside image layers** in a database, volume, or object storage.
7. **No credentials baked into the image**, supplied via secrets/secret managers when needed.
8. **Least-privilege runtime identity**, avoiding unnecessary root execution.
9. **Retry/reconnect logic** when dependencies recreate or drop transiently.

An application may expose multiple listeners:

~~~text
Public API:       0.0.0.0:8000
Admin endpoint:   127.0.0.1:9000
Metrics endpoint: per collection method and policy
Database client:  db:5432
~~~

Do not switch every endpoint to `0.0.0.0` blindly. An admin or debug listener meant only for same-namespace processes may intentionally bind loopback; a metrics collector in another container requires a controlled access path.

## 5. Building a Verifiable Python HTTP Application

This lab uses the **Python standard library**, avoiding external package downloads. Python's `http.server` here is solely for learning Docker networking; **do not use it as a production web server**.

Files created by the learner:

~~~text
web-interface-lab/
├── app.py
├── Dockerfile
├── .dockerignore
└── compose.yaml
~~~

### 5.1. `app.py`: Server Reading Listen Address from Environment

~~~python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get("WEB_HOST", "0.0.0.0")
PORT = int(os.environ.get("WEB_PORT", "8000"))
VERSION = os.environ.get("APP_VERSION", "v1")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status = 200
            body = b"ok\n"
        elif self.path == "/":
            status = 200
            body = f"hello from {VERSION}\n".encode("utf-8")
        else:
            status = 404
            body = b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Listening on {HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
~~~

The app exposes three environment variables:

| Variable | Default | Role |
| --- | --- | --- |
| `WEB_HOST` | `0.0.0.0` | IPv4 bind address for the web server |
| `WEB_PORT` | `8000` | Internal port opened by the app |
| `APP_VERSION` | `v1` | Response payload to verify version |

Endpoints:

- `GET /` → HTTP 200, string `hello from v1` or configured version.
- `GET /healthz` → HTTP 200, string `ok`.
- Any other path → HTTP 404.

**Note:** Printing `Listening on ...` helps observation, yet that log alone does not prove the host or peers can connect. Always test from the actual client locations.

### 5.2. `Dockerfile`: Non-Root and Exec-Form CMD

~~~dockerfile
FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8000

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001

EXPOSE 8000/tcp
CMD ["python", "/app/app.py"]
~~~

Explanation:

- Base image supplies the Python standard library.
- `PYTHONUNBUFFERED=1` ensures stdout flushes promptly to Docker logs.
- `WEB_HOST=0.0.0.0` sets a sensible default for Linux container bridge networking.
- `COPY --chown=10001:10001` assigns read/ownership of the script to the app UID/GID.
- `USER 10001:10001` needs no named account in the image to run Python; port 8000 requires no root privileges.
- `EXPOSE 8000/tcp` is metadata only.
- `CMD` uses exec form, invoking Python directly without an unnecessary shell wrapper.

In production, mutable tags like `python:3.13-alpine` should be digest-pinned when reproducibility is required, scanned for vulnerabilities, tracked with SBOM/provenance, and backed by an appropriate WSGI/ASGI server instead of the demo HTTP server.

### 5.3. `.dockerignore`

~~~dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
*.pem
*.key
logs/
tmp/
~~~

This excludes unneeded files from the build context. It reduces the chance of shipping extra files or local secrets into builds, but **does not remove secrets already committed to Git** and does not replace BuildKit secret mounts when builds need credentials.

### 5.4. Build and Inspect the Image

Inside `web-interface-lab`:

~~~bash
docker build -t appbind-web:lab004 .

docker image inspect appbind-web:lab004 \
  --format 'User={{.Config.User}} Ports={{json .Config.ExposedPorts}}'

docker image inspect appbind-web:lab004 \
  --format 'Cmd={{json .Config.Cmd}}'
~~~

Illustrative output:

~~~text
User=10001:10001
Ports={"8000/tcp":{}}
Cmd=["python","/app/app.py"]
~~~

These verify image metadata, **not whether the process runs or the web port is reachable**. Next come two live test phases.

## 6. Lab A: Web Binds Only `127.0.0.1` Inside the Container

Goal: demonstrate that the web app answers **container-localhost** yet **cannot serve traffic arriving on the container's bridge IP**.

**Preflight:**

- Using a Linux Docker Engine or Docker Desktop supporting Linux containers.
- Built image `appbind-web:lab004`.
- Host TCP port `18094` is free.
- Container names `web-iface-loop-004`, `web-iface-all-004`, and network `web-iface-lab-004` do not belong to other workloads.
- Run only on an authorized lab host, never in production.

### 6.1. Create a User-Defined Bridge

~~~bash
docker context show
docker ps -a --filter name=web-iface-
docker network inspect web-iface-lab-004
~~~

If existing resources share these names under another workload, **rename your lab resources consistently** instead of deleting or taking over someone else's.

~~~bash
docker network create web-iface-lab-004
~~~

This bridge gives peer containers a shared network to resolve the server container's name via Docker DNS.

### 6.2. Run the Server Bound to Container Loopback

~~~bash
docker run -d \
  --name web-iface-loop-004 \
  --network web-iface-lab-004 \
  -p 127.0.0.1:18094:8000 \
  -e WEB_HOST=127.0.0.1 \
  -e WEB_PORT=8000 \
  -e APP_VERSION=loopback \
  appbind-web:lab004
~~~

The two occurrences of `127.0.0.1` have **different meanings**:

- `-p 127.0.0.1:18094:8000`: published port on **host loopback**.
- `WEB_HOST=127.0.0.1`: Python binds on **container loopback**.

### 6.3. Test Inside the Container Itself

The image includes Python, so neither `curl` nor `ss` is required:

~~~bash
docker exec web-iface-loop-004 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=3).status)'
~~~

Once the server is up, output:

~~~text
200
~~~

**Only valid conclusion:** inside the container's namespace, the loopback HTTP server works. There is still no evidence the host or peers can connect.

### 6.4. Test from the Host via Published Port

~~~bash
docker port web-iface-loop-004
docker ps --filter name=web-iface-loop-004

curl -v --max-time 3 http://127.0.0.1:18094/healthz
~~~

`docker port` prints:

~~~text
8000/tcp -> 127.0.0.1:18094
~~~

Yet `curl` from the host **usually fails** in Linux bridge mode: Docker forwards traffic to the container's network IP, while the server listens solely on container loopback.

If the Docker CLI targets a **remote** daemon, `127.0.0.1` on your laptop is not the remote daemon host's loopback; test from the daemon host itself or an approved tunnel.

### 6.5. Test from a Peer Container

~~~bash
docker run --rm \
  --network web-iface-lab-004 \
  busybox:1.36 \
  wget -qO- -T 3 http://web-iface-loop-004:8000/healthz
~~~

DNS for `web-iface-loop-004` resolves to the server's bridge IP. Since the app listens only on `127.0.0.1`, the request **is refused or times out**.

Do not change the URL to `http://127.0.0.1:8000` inside BusyBox: that targets **BusyBox itself**, not the web server.

### 6.6. Inspect Logs and Configuration

~~~bash
docker logs --tail 30 web-iface-loop-004

docker inspect web-iface-loop-004 \
  --format 'Ports={{json .NetworkSettings.Ports}}'

docker inspect web-iface-loop-004 \
  --format 'NetworkMode={{.HostConfig.NetworkMode}} Networks={{json .NetworkSettings.Networks}}'
~~~

App logs should show:

~~~text
Listening on 127.0.0.1:8000
~~~

`docker port` and `inspect` report **what Docker was asked to publish**, whereas app logs show **where the server actually listens**. You need both to avoid false diagnoses.

Clean up Phase A while keeping the network for Phase B:

~~~bash
docker rm -f web-iface-loop-004
~~~

## 7. Lab B: Bind `0.0.0.0`, Keeping Image and Host Port Unchanged

Run the same image again, changing **only the app bind address**:

~~~bash
docker run -d \
  --name web-iface-all-004 \
  --network web-iface-lab-004 \
  -p 127.0.0.1:18094:8000 \
  -e WEB_HOST=0.0.0.0 \
  -e WEB_PORT=8000 \
  -e APP_VERSION=wildcard \
  appbind-web:lab004
~~~

The host published port **remains** `127.0.0.1:18094`, without widening exposure to external networks.

### 7.1. Test Inside the Container

~~~bash
docker exec web-iface-all-004 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=3).status)'
~~~

Expected:

~~~text
200
~~~

### 7.2. Test from the Docker Host

~~~bash
curl -fsS --max-time 5 http://127.0.0.1:18094/
curl -fsS --max-time 5 http://127.0.0.1:18094/healthz
~~~

Expected:

~~~text
hello from wildcard
ok
~~~

### 7.3. Test from a Peer on the Bridge

~~~bash
docker run --rm \
  --network web-iface-lab-004 \
  busybox:1.36 \
  wget -qO- -T 5 http://web-iface-all-004:8000/
~~~

Expected:

~~~text
hello from wildcard
~~~

The peer calls **container port 8000** via Docker DNS; it never needs host port 18094.

### 7.4. Three-Location Result Comparison

| Test Location | Bind `127.0.0.1` | Bind `0.0.0.0` |
| --- | --- | --- |
| Inside server container, calling `localhost:8000` | Succeeds | Succeeds |
| On host, calling published `localhost:18094` | Usually fails | Usually succeeds |
| Bridge peer, calling `server-name:8000` | Usually fails | Usually succeeds |
| `docker port` shows mapping | Yes | Yes |
| Image ID changed | No | No |
| Must public host interfaces be exposed? | No | No; example binds host loopback only |

**Key takeaway:** after changing **the application's bind address**, both host and peer paths succeed. You did not need to publish ports more broadly, grant `--privileged`, or switch network drivers.

### 7.5. Clean Up Containers and Network

~~~bash
docker rm -f web-iface-all-004
docker network rm web-iface-lab-004
~~~

Remove only resources created for the lab; never run `docker network prune` on a shared host.

## 8. Compose: Configuring Service Bind and Connecting via DNS

Inside `web-interface-lab`, create `compose.yaml`:

~~~yaml
services:
  web:
    build: .
    image: appbind-web:lab004
    environment:
      WEB_HOST: "0.0.0.0"
      WEB_PORT: "8000"
      APP_VERSION: "compose"
    ports:
      - "127.0.0.1:18094:8000"
    networks:
      - app_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - app_net
    depends_on:
      web:
        condition: service_healthy

networks:
  app_net: {}
~~~

Do not confuse these three values:

- `WEB_HOST: "0.0.0.0"`: **Python's listen address** inside the container.
- `ports: "127.0.0.1:18094:8000"`: **host-side port binding**.
- `http://web:8000/`: **URL used by peer service `probe`** via DNS on `app_net`.

### 8.1. Validate the Effective Model and Start

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config

docker compose up -d --build
docker compose ps
docker compose logs --tail 30 web
~~~

With `depends_on.condition: service_healthy` on `probe`, supported Compose versions wait for `web` to become healthy at startup. Yet a healthcheck is a scoped signal; it **does not guarantee** external clients can connect.

### 8.2. Test from Host and Probe

~~~bash
# Browser or curl on the Docker host
curl -fsS http://127.0.0.1:18094/healthz

# Peer service on the same Docker network using DNS service name
docker compose exec probe \
  wget -qO- -T 5 http://web:8000/
~~~

Output:

~~~text
ok
hello from compose
~~~

If `curl` runs before `web` finishes starting, check health and logs and retry. Do not conclude the app is broken from a single startup race.

### 8.3. Not Every Service Needs a Published Port

If `web` only serves an internal gateway or sibling container on a Compose network:

~~~yaml
services:
  web:
    build: .
    expose:
      - "8000"
    networks:
      - backend

networks:
  backend: {}
~~~

This is a **standalone Compose snippet** illustrating a backend without host port publishing. The app still needs to listen on the interface receiving peer traffic, typically `0.0.0.0:8000`.

`expose` is only internal port metadata/documentation; containers on the same network can normally reach a listening port even without `expose`.

### 8.4. Changing Environment Requires Recreation, Not Just Restart

If you change `WEB_HOST` in `compose.yaml`, `docker compose restart web` **does not apply the updated environment** to the existing container. Run `docker compose up -d web` so Compose applies the effective model and recreates the container, then re-verify with `docker inspect`, logs, and requests.

Updating `web` can briefly drop active TCP connections to peers; peers need retry/reconnect logic rather than relying solely on Docker DNS.

Clean up the Compose stack:

~~~bash
docker compose ps
docker compose down
~~~

Never run `down --volumes` on projects with real data; this lab has no named volumes to delete.

## 9. How Other Web Frameworks Configure Listen Addresses

| Tool / Runtime | Example Appropriate IPv4 Bind in Bridge | Notes |
| --- | --- | --- |
| Python `http.server` in lesson | `ThreadingHTTPServer(("0.0.0.0", 8000), Handler)` | Demo only; not for production |
| Uvicorn / ASGI | `uvicorn main:app --host 0.0.0.0 --port 8000` | Requires real ASGI app and Uvicorn |
| Gunicorn / WSGI | `gunicorn --bind 0.0.0.0:8000 module:app` | Requires real WSGI app; tune workers/timeouts |
| Flask development | `flask run --host=0.0.0.0 --port=5000` | Dev-only; never expose debugger publicly |
| Django development | `python manage.py runserver 0.0.0.0:8000` | Dev-only; `ALLOWED_HOSTS` is a separate config layer |
| Node.js HTTP | `server.listen(3000, "0.0.0.0")` | Requires actual `server` code |
| Express | `app.listen(3000, "0.0.0.0")` | Configure auth and proxy trust separately |
| Vite dev server | `vite --host 0.0.0.0` | Dev-only; HMR/debug endpoints pose exposure risks |
| Go `net/http` | `http.ListenAndServe(":8080", handler)` | Empty host usually binds wildcard per Go/OS |
| Spring Boot | `server.address=0.0.0.0` and `server.port=8080` when needed | Review HTTP and Actuator endpoints separately |
| ASP.NET Core Kestrel | `ASPNETCORE_URLS=http://0.0.0.0:8080` | Can be overridden by other Kestrel endpoint configs |
| Nginx | `listen 80;` | Inspect the actual config file loaded |

**Never assume every framework defaults to loopback**, and do not copy CLI flags blindly across tools. Always verify the actual startup command, loaded config, and listening sockets.

### 9.1. Node.js Reading `WEB_HOST` Like Python

~~~javascript
const http = require("node:http");

const host = process.env.WEB_HOST || "0.0.0.0";
const port = Number(process.env.WEB_PORT || 3000);

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("hello\n");
}).listen(port, host, () => {
  console.log("Listening on " + host + ":" + port);
});
~~~

Containerizing this Node app requires its own source and Dockerfile. Example runtime once a Node image is built:

~~~bash
docker run -p 127.0.0.1:18095:3000 \
  -e WEB_HOST=0.0.0.0 \
  IMAGE_NODE_APP
~~~

`IMAGE_NODE_APP` is a placeholder. `WEB_HOST` is not a special Docker variable: **the application or framework must explicitly read it**.

### 9.2. Why Can a Valid Dockerfile Still Produce the Wrong Runtime Bind?

Dockerfile `CMD` can be overridden by Compose `command:`, `ENTRYPOINT` may invoke a shell wrapper, or an app config file may override environment variables.

When diagnosing, check:

- `docker inspect .Config.Cmd` and `.Config.Entrypoint`.
- Startup logs from the server/framework itself.
- The actual env/config loaded by the running process.
- The port and protocol the server bound.
- Healthchecks and tests from peers and host.

Never edit Dockerfile `EXPOSE` while overlooking that `command:` starts the server on a different port.

## 10. IPv4 and IPv6: `0.0.0.0` Is Not `::`

~~~text
127.0.0.1    IPv4 loopback
0.0.0.0      IPv4 wildcard
::1          IPv6 loopback
::           IPv6 wildcard
~~~

IPv6 literals in URLs require square brackets, such as `http://[::1]:8000/`. A socket bound to `::` may accept IPv6 only or dual-stack IPv4-mapped connections depending on `IPV6_V6ONLY`, kernel defaults, and the framework; never assume an IPv6 wildcard implies dual-stack.

Test separately:

~~~bash
curl -4 -v http://localhost:18094/healthz
curl -6 -v http://localhost:18094/healthz
~~~

These make sense only when host port publishing matches. In the lab, `-p 127.0.0.1:...` specifies **IPv4 loopback**, so `curl -6` is not expected to succeed.

Some operating systems resolve `localhost` to `::1` before `127.0.0.1`, causing IPv6 attempts to fail while IPv4 works. Test with `curl -4` and literal IPs before concluding Docker failed to publish the port.

## 11. Special Network Modes: When `localhost` Changes Meaning

### 11.1. `--network host`

On Linux Docker Engine supporting host networking:

~~~bash
docker run --rm --network host \
  -e WEB_HOST=127.0.0.1 \
  -e WEB_PORT=18096 \
  appbind-web:lab004
~~~

The container shares the **host's network namespace**, so `127.0.0.1` is host loopback. `-p` is unnecessary in host mode; Docker does not perform normal bridge port publishing.

Use this only on authorized lab hosts, as the container binds host ports directly with reduced network isolation. Docker Desktop supports host networking only under specific version and configuration conditions; do not assume identical behavior to native Linux Engine.

### 11.2. Sharing a Namespace with Another Container

~~~bash
docker run --rm \
  --network container:TEN_CONTAINER_DICH \
  busybox:1.36 \
  wget -qO- http://127.0.0.1:8000/
~~~

`TEN_CONTAINER_DICH` is a placeholder. When a helper and server **share a network namespace**, the helper can reach the server's loopback. However, that test **does not prove** a container in a different namespace can reach `web:8000`.

### 11.3. Docker Desktop, Rootless, and Remote Daemons

Docker Desktop runs the Linux Engine inside a VM; rootless Docker uses a different network forwarder. A Docker CLI on your laptop may also target a remote daemon.

Check:

~~~bash
docker context show
docker version
docker info --format 'Name={{.Name}} OSType={{.OSType}}'
~~~

Never assume a published host port lives at `127.0.0.1` **on the laptop running the CLI**. Verify the Docker daemon host/VM, port mappings, and real client path.

### 11.4. `--network none`

A container started with `--network none` has no standard bridge interface. A server can answer internal loopback, yet has no bridge route or interface for peers or host access.

Changing to `0.0.0.0` **does not create a network interface**. Check the network mode before changing the bind address.

## 12. Internal Healthcheck Healthy While External Network Fails

A healthcheck commonly probes:

~~~text
http://127.0.0.1:8000/healthz
~~~

inside the container itself. An app bound strictly to `127.0.0.1:8000` still returns HTTP 200 to that probe, even though peers calling `web:8000` and the host calling the published port both fail.

| Verification Layer | Example Target | What It Proves |
| --- | --- | --- |
| Internal HTTP liveness | `127.0.0.1:8000/healthz` inside `web` | Server responds within `web`'s namespace |
| Peer connectivity | `http://web:8000/healthz` inside `probe` | Service DNS, network membership, and container bind interface work |
| Host publishing | `http://127.0.0.1:18094/healthz` on host | Port forwarding and host reachability work |
| Real ingress / client | System HTTPS URL | Proxy/TLS, routing, auth, and end-to-end readiness work |

**`healthy` does not mean every network layer works.** In standalone Docker Engine, an `unhealthy` state also does not automatically restart the container; restart policies track main process exit, not health status.

Health endpoints should be lightweight, bounded by timeouts, free of side effects, and never log passwords, tokens, or sensitive config. Heavy probes can cause false `unhealthy` states under CPU throttling or slow dependencies.

## 13. Reverse Proxy: Two Listeners and Two Network Paths

A common setup has browsers connect over HTTPS to a proxy, which calls the web app over an internal Docker network:

~~~mermaid
flowchart LR
    CLIENT["HTTPS client"] -->|"443/TLS"| PROXY["Gateway / reverse proxy"]
    PROXY -->|"http://web:8000"| WEB["Web app container"]
    WEB -->|"db:5432"| DB[("Database")]
    PROXY --- FRONT["Frontend network"]
    PROXY --- BACK["Backend network"]
    WEB --- BACK
    DB --- BACK
~~~

For this architecture to work:

1. The proxy listens on the external IP/port clients are allowed to reach.
2. The web app listens on the container interface receiving proxy traffic, usually `0.0.0.0:8000`.
3. The proxy connects to **DNS service name `web`**, not the proxy's own `localhost`.
4. Proxy and web share a network.
5. The web service does not necessarily publish `ports:` to the host.
6. Authentication, TLS, trusted proxy headers, timeouts, and routing must be verified separately.

Illustrative Nginx server block:

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://web:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

This is not yet a TLS or production-hardened config. If the app reads forwarded headers, trust them only from controlled reverse proxies to prevent origin/IP spoofing.

### 13.1. Do Not Expose Both Proxy and Backend Unnecessarily

If the web app sits behind a gateway enforcing auth and rate limits, publishing `web` directly to the host creates a path **bypassing** gateway protections.

Use separate networks for ingress and backend, publish only the gateway when needed, and apply authentication and TLS at the proper layers. **An internal Docker network does not replace application authorization**: a compromised container on the backend network can still attempt upstream connections.

### 13.2. CORS and TLS Errors Are Not App Bind Errors

If the browser reports a CORS error while the HTTP response arrived, TCP/HTTP connectivity already succeeded; the issue lies in origin policies or HTTP headers. If the proxy returns 502/503, inspect upstream readiness, DNS, and proxy config.

Never change `0.0.0.0` or open extra host ports to fix CORS or TLS. Identify the failing layer before altering configuration.

## 14. Security When Choosing a Listen Interface

**Binding `0.0.0.0` inside a container** lets it receive connections via the container's IP; it **does not force** the Docker host to publish on every host interface:

~~~text
Web app:               0.0.0.0:8000 inside container
Host development port: 127.0.0.1:18094 → container:8000
Peer Docker service:   web:8000
Production ingress:    Gateway/TLS/auth, opening only required ports
~~~

### 14.1. Layered Controls

| Layer | Example | Role |
| --- | --- | --- |
| Server bind | `0.0.0.0:8000` | Lets the socket accept traffic reaching container IPv4 |
| Host port binding | `-p 127.0.0.1:18094:8000` | Restricts published endpoint to host loopback |
| Network | Frontend/backend networks | Narrows which containers have direct network paths |
| Host/cloud firewall | Explicit IP/port rules | Filters allowed traffic |
| Reverse proxy | TLS, routing, rate limiting | Protects external ingress |
| App security | Authentication, authorization, input validation | Governs who can perform what actions |
| Runtime security | Non-root, read-only rootfs, cap drop, secrets | Limits impact if the app is compromised |

A loopback-bound service is **not unconditionally safe** against actors with host/Docker daemon privileges or same-namespace processes. Conversely, a wildcard-bound app isolated on an internal network behind an authenticated TLS proxy can be a sound architecture.

### 14.2. Keep Development Servers Off Untrusted Networks

Flask/Django dev servers, Vite HMR, debuggers, Jupyter, and admin consoles can leak source code, stack traces, environment variables, or unintended functionality.

Sensible development setup:

- App binds `0.0.0.0` **inside the container**.
- Docker publishes only `127.0.0.1` **on the host**.
- Remote access goes through a controlled tunnel, VPN, or authenticated ingress.
- Never run a dev debugger in production simply because it offers a `--host` flag.

### 14.3. Edge Cases with Docker Firewalls and Localhost Publishing

Docker manages NAT and packet-filtering rules to implement published ports. For high-assurance isolation, never rely solely on `docker ps` output or a frontend host firewall. Test reachability from an external machine and enforce firewall policies matching your Docker Engine and kernel version.

Some older Docker Engine versions had edge cases regarding external reachability of localhost-published ports from adjacent networks; review your version and patching policy where strict isolation is required.

### 14.4. Production Requirements Beyond the Bind Address

- Pin image digests per release policy, scan for CVEs, and check SBOM/provenance.
- Keep secrets out of `ARG`, `ENV`, Dockerfiles, and build contexts; use BuildKit/runtime secrets appropriately.
- Run non-root with least-privilege filesystem and mount permissions.
- Restrict Docker daemon/socket access; never mount the Docker socket into web apps.
- Set CPU, memory, and resource limits, monitoring OOM and throttling.
- Implement signal handling, graceful shutdown, retries, and connection draining.
- Enable TLS, auth, rate limiting, observability, backups, and rollback for live users.

## 15. Layered Connection Diagnostics

~~~mermaid
flowchart TD
    A["Client cannot reach web app"] --> B{"Is container running?"}
    B -->|No| LOG["Logs, PID 1, CMD/ENTRYPOINT, exit code"]
    B -->|Yes| C{"Does app answer loopback<br/>inside container?"}
    C -->|No| APP["Check app startup, bind, port"]
    C -->|Yes| D{"Where is the client?"}
    D -->|Peer container| NET["Shared network, service DNS,<br/>container interface bind"]
    D -->|Host/ingress| PUB["-p host IP/port, Docker context,<br/>routing, firewall, reverse proxy"]
    NET --> TEST["Re-test from the target client"]
    PUB --> TEST
    TEST --> HTTP{"Reached HTTP server?"}
    HTTP -->|Yes, with error| L7["Path, HTTP status, Host, TLS,<br/>CORS, auth, dependencies"]
    HTTP -->|Yes, succeeds| OK["Record result and monitor"]
~~~

### 15.1. Read-Only Docker Engine Commands

~~~bash
docker context show
docker version
docker ps -a

docker logs --tail 100 TEN_CONTAINER
docker port TEN_CONTAINER

docker inspect TEN_CONTAINER \
  --format 'Ports={{json .NetworkSettings.Ports}}'

docker inspect TEN_CONTAINER \
  --format 'NetworkMode={{.HostConfig.NetworkMode}}'

docker inspect TEN_CONTAINER \
  --format 'Networks={{json .NetworkSettings.Networks}}'

docker inspect TEN_CONTAINER \
  --format 'Cmd={{json .Config.Cmd}} User={{.Config.User}}'

docker inspect TEN_CONTAINER \
  --format 'Health={{json .State.Health}}'
~~~

`TEN_CONTAINER` is a placeholder. `Health` may be absent if no healthcheck is configured. `docker port` verifies **Docker publish metadata**, not that HTTP responses actually succeed.

In images with socket inspection tools:

~~~bash
docker exec TEN_CONTAINER ss -lnt
~~~

Meaningful output examples:

~~~text
127.0.0.1:8000   container loopback only
0.0.0.0:8000     IPv4 wildcard
[::]:8000        IPv6 wildcard
~~~

**Do not assume Alpine, scratch, distroless, or production images include `ss` or a shell.** In the Python lab image, use `urllib.request` via `docker exec`. For deep debugging, use authorized tooling rather than adding `--privileged` or mounting the Docker socket.

### 15.2. Common Error Table

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Loopback works inside container, host port fails | App binds container loopback only | Check app startup logs/sockets; bind appropriate interface |
| `docker ps` shows port mapping, requests refused | Docker publish does not ensure a matching listener IP/port | Test container loopback and container IP/peer |
| Peer calling `localhost:8000` misses web | `localhost` points to the peer itself | Use Docker service DNS `web:8000` |
| Peer calling `web:8000` gets DNS error | Different networks or wrong service name | Inspect networks and Compose service name |
| DNS resolves, TCP refused | Nothing listening on container IP/port or app crashed | Check app bind, logs, sockets |
| `EXPOSE 8000` set, browser cannot connect | `EXPOSE` is metadata only | Publish host port if needed and test server |
| Compose `expose: 8000` set, host cannot connect | `expose` is not `ports` | Use `ports:` for host/ingress access |
| `0.0.0.0` still unreachable | Wrong port, network mode, firewall, route, or app crash | Debug layer by layer |
| `Address already in use` inside app | Port collision within container namespace | Check listeners/processes |
| Docker says host port already allocated | Collision on host IP:port | Find owner, pick another host port |
| Host `127.0.0.1` fails with remote daemon | Published port lives on remote daemon host | Check Docker context and remote path |
| `localhost` fails while `127.0.0.1` works | Client tries `::1` while server listens IPv4 only | Test `curl -4/-6`, check IPv6 sockets |
| App bound old `172.x.x.x` IP and fails to start | Container IP changed after recreation | Bind wildcard or valid interface |
| Healthcheck healthy while ingress fails | Probe checks internal loopback only | Test from peer, host, and proxy |
| Proxy uses `localhost` as upstream | Proxy calls itself | Use service DNS `web:8000` |
| Browser reports CORS | HTTP origin policy | Fix app/proxy headers, not ports |
| Nginx returns 502 | Upstream unreachable or not ready | Check DNS, bind, proxy config, app logs |
| App listens IPv6 only while IPv4 fails | `IPV6_V6ONLY` socket or differing v4/v6 routing | Check `::`, v6only, IPv4 binding |
| Host network mode alters loopback vs. bridge | Container shares host network namespace | Check network mode and remove `-p` |
| Edited `WEB_HOST` in Compose with no effect | Only restarted old container | Run `docker compose up -d` to apply updated model |

### 15.3. Interpreting Client Error Messages

~~~text
Could not resolve host  → DNS / service name / network
Connection refused      → Target rejected connection (usually no listener or explicit reject)
Connection timed out    → Dropped packets / routing / filtering / unresponsive endpoint
HTTP 404                → HTTP connection succeeded; wrong path or resource
HTTP 502/503            → Proxy received request, but upstream/app failed
TLS handshake error     → TLS/protocol layer failure after TCP connected
CORS browser error      → Browser/application origin policy
~~~

Each message only **hints** at the failing layer rather than proving a single cause. Combine logs, network state, runtime inspection, and tests from the exact namespace.

## 16. Web Container Deployment Checklist

### Before Building

- [ ] Server host/port are runtime-configurable instead of hardcoded container IPs.
- [ ] Public API, admin/debug, metrics, and readiness listeners are separated deliberately.
- [ ] Dockerfile runs the right process via `CMD`/`ENTRYPOINT`, non-root when appropriate.
- [ ] Dockerfile `EXPOSE` documents the true application port.
- [ ] Build context contains no credentials, sensitive files, or clutter.
- [ ] App logs to stdout/stderr, exposes a light health endpoint, and handles stop signals.
- [ ] Durable data resides in volumes, databases, or object storage.

### Before Running Compose

- [ ] Verified active Docker context and Linux/Windows container mode.
- [ ] App binds `0.0.0.0` if host or peer containers must reach it over IPv4 bridge.
- [ ] Only genuinely required host ports are published.
- [ ] Host ports bind `127.0.0.1` when intended strictly for local development.
- [ ] Services share appropriate networks and use exact DNS service names.
- [ ] DB and admin services are not published around reverse proxies or auth.
- [ ] IPv6, firewalls, TLS, origins, secrets, and resource limits are reviewed.

### After Deploying

- [ ] Docker container is `running` and logs confirm the expected listen address/port.
- [ ] HTTP request from **inside the web container** succeeds.
- [ ] HTTP request from a **peer service** succeeds when required.
- [ ] Request from **host/ingress/real client** succeeds when published.
- [ ] Verified from an external machine when ensuring host ports are not unintentionally exposed.
- [ ] Healthcheck reflects true readiness goals rather than loopback alone.
- [ ] Smoke tests ran against the real client URL and protocol.
- [ ] Recorded artifact digest, runtime config, monitoring, and rollback plan.

~~~mermaid
flowchart LR
    I["Docker image builds OK"] --> R["Container running"]
    R --> L["Server listens on right interface:port"]
    L --> P["Peer/network path reachable"]
    P --> H["Host/ingress reachable if needed"]
    H --> A["TLS/auth/routes/dependencies valid"]
    A --> READY["Application ready to serve"]
~~~

A container in the **running** state has not automatically reached full service readiness. After changing images, app binds, networks, host ports, or reverse proxies, re-test the **real client path**.

## 17. Self-Check Questions

1. **In a bridge container, whose `localhost` is `127.0.0.1`?** That container's own network namespace.
2. **What does `0.0.0.0` mean when a server binds?** IPv4 wildcard across interfaces in that namespace.
3. **Should clients call `http://0.0.0.0:8000` to reach a service?** No; use a routable destination IP or DNS name.
4. **What does `-p 127.0.0.1:18094:8000` configure?** Host IP, host port, and container port; it does not alter app bind settings.
5. **Does binding `0.0.0.0` automatically expose the app to the Internet?** No; routing, publishing, firewalls, and policies still govern exposure.
6. **Does Dockerfile `EXPOSE 8000` start or publish an HTTP server?** No.
7. **Does Compose `expose:` publish a host port?** No.
8. **What URL should a peer container on the same network call to reach `web`?** `http://web:8000`.
9. **Why does a peer calling `localhost:8000` fail to reach `web`?** It calls itself.
10. **Can the host published port differ from the app listen port?** Yes; e.g., host `18094` → container `8000`.
11. **Why do `localhost` in Python on your laptop and `localhost` inside a container differ?** They live in separate network namespaces.
12. **What is the risk of binding a fixed `172.x.x.x` IP?** Container IPs can change when recreated.
13. **Does a loopback HTTP 200 healthcheck prove the reverse proxy can reach the app?** No.
14. **Does a non-root app binding port 8000 need `--privileged`?** Generally no.
15. **Are `0.0.0.0` and `::` equivalent?** No; IPv4 wildcard vs. IPv6 wildcard.
16. **Why can `curl -4` and `curl -6` behave differently?** IPv4 and IPv6 sockets, port bindings, and routes differ.
17. **How does `--network host` change `localhost`?** On supported platforms, the container shares the host network namespace.
18. **Can a helper launched with `--network container:APP` reach `APP`'s loopback?** Yes, when sharing the namespace.
19. **Should a reverse proxy on the same network call `localhost` or the service name?** Service name `web`.
20. **If only the proxy handles ingress, must `web` publish a host port?** No; `web` can remain on the backend network only.
21. **Why avoid publishing Flask/Vite dev servers across a LAN?** They can expose debuggers, source code, or dev endpoints.
22. **Is a CORS error always caused by a wrong app bind address?** No; it is typically an HTTP origin policy issue.
23. **Does `docker port` showing a mapping prove the server is reachable?** No; test from actual clients.
24. **Why isn't `restart` enough after changing an environment variable in Compose?** Restarting an existing container keeps its original model/environment.
25. **If an image lacks `ss` and a shell, how can you inspect connectivity?** Use logs, app endpoints, `docker inspect`, or authorized debug tooling.
26. **What are the three locations to test connectivity?** Inside the server container, from a peer container, and from the host/ingress as required.
27. **Must an admin listener meant only for same-namespace processes bind wildcard?** No; binding loopback can be intentional.
28. **To fix `Connection refused` from a peer, what should you check first?** Verify the app listens on the IP/port the peer targets, plus network/DNS membership.
29. **Is application authentication still needed when services sit inside a Docker network?** Depending on threat model, yes; network membership does not replace authorization.
30. **What defines successful web containerization?** Correct image/process, proper listen interface, working client paths, safe publish scope, and passing smoke tests.

## References

- [Docker Docs – Networking overview](https://docs.docker.com/engine/network/): drivers, namespaces, and container communication.
- [Docker Docs – Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host IPs, published ports, and network safety.
- [Docker Docs – Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and service DNS.
- [Docker Docs – Dockerfile EXPOSE](https://docs.docker.com/reference/dockerfile/#expose): image port metadata.
- [Docker Docs – Dockerfile USER](https://docs.docker.com/reference/dockerfile/#user): running images as non-root.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--network`, and environment flags.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service DNS and default networks.
- [Docker Docs – Compose services](https://docs.docker.com/reference/compose-file/services/): `ports`, `expose`, `networks`, `healthcheck`.
- [Docker Docs – Host network driver](https://docs.docker.com/engine/network/drivers/host/): host mode and `localhost`.
- [Docker Docs – IPv6 networking](https://docs.docker.com/engine/network/ipv6/): IPv6 support.
- [Docker Docs – Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): firewalls with published ports.
- [Docker Docs – Build best practices](https://docs.docker.com/build/building/best-practices/): Dockerfiles and supply-chain practices.
- [Python Docs – http.server](https://docs.python.org/3/library/http.server.html): illustrative HTTP server and production limitations.

**Key takeaway:** **In bridge networking, a web app must listen on the interface where incoming traffic actually arrives** (typically `0.0.0.0` for IPv4). **`127.0.0.1` inside a container is only container loopback**, whereas **`-p 127.0.0.1:HOST:CONTAINER` restricts the host-side published port**. Dockerfile `EXPOSE` opens no socket, Compose `ports` does not alter app binding, and a passing loopback healthcheck does not prove ingress works. Test from the server container, peers, and host/ingress; combine sound networking, TLS/auth, secrets, and runtime hardening for safe web deployments.
