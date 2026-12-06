# Creating Two Networks and Testing Service-Name Communication

A Docker Compose application typically has at least two traffic zones: **inbound client-facing traffic** from a browser or client, and **internal traffic** between the gateway, API, database, or worker. When every container sits on a single network, calling one another seems easy, yet it becomes hard to prove which services are **allowed** to talk directly to which services. This lab creates **two Docker-managed networks via Compose**, attaches each service to the appropriate network(s), and tests connectivity by **service name** rather than hardcoding container IP addresses.

This lesson belongs to the **End-to-End Practice** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, applying Docker Engine architecture, images/containers, networking, Dockerfiles, Compose, config validation, and operational troubleshooting. The direct prompt is **"Create two networks and test communication by service name."** The objective is not merely getting one `curl` to succeed, but gathering **positive and negative evidence** for the connectivity design: services allowed to talk resolve and reach each other via DNS on their shared network, services on separate networks cannot reach each other directly, and the gateway acts as an intentional **application-layer** bridge.

**Expected outcomes:**

1. Create a Compose project with two networks `front` and `back`, ensuring services do not accidentally join the `default` network.
2. Attach `gateway` to both networks, `api` and `back-client` only to `back`, and `front-client` only to `front`.
3. Use `nslookup`/`wget` inside containers to test internal DNS for `gateway`, `api`, and the `backend-api` alias.
4. Prove that `front-client` can reach `gateway` by **service name** yet cannot reach `api` directly, while `back-client` reaches both `api:8000` and `gateway:80`.
5. Observe Docker's embedded DNS `127.0.0.11`, inspect endpoint IPs/networks, and distinguish DNS resolution from TCP/HTTP readiness.
6. Recreate the API to see that the container IP may change while the service name stays stable; troubleshoot missing networks, loopback binding, wrong ports, Nginx upstreams, and DNS caching.
7. Clean up only the created containers and networks without removing data volumes or resources belonging to other projects.

> **Operational scope:** Run container and network creation/deletion commands only on a **Docker Engine/lab VM you own or are authorized to use**, never on a production host or shared CI runner. This lesson uses public images for learning; real releases should pin digests, verify image provenance, run non-root, enforce resource limits, and restrict network privileges. No firewall disabling, Docker daemon config changes, Docker API exposure, or `--privileged` mode are needed.

## 1. Mental Model Before Typing: Network Membership Determines Which Names Resolve

A Docker user-defined bridge network provides name resolution for **container names, service names, and network aliases scoped to that network** via Docker's embedded DNS. In Compose, each service connects to the networks declared under it. When two services share a network, they can typically call each other by **service name** and **container port**, such as `http://api:8000`.

If service A is **only** on `front` and service B is **only** on `back`, A has no internal Docker DNS endpoint or route to B. However, if another service joins **both networks**, it can reach both and **proxy traffic** between them. This is the classic gateway or reverse proxy design.

### 1.1. Practice topology

```mermaid
flowchart LR
    H["Host browser / curl<br/>127.0.0.1:18088"] --> G
    subgraph F["front network (bridge)"]
        FC["front-client<br/>Alpine test shell"]
        G["gateway<br/>Nginx :80"]
    end
    subgraph B["back network (bridge, internal)"]
        API["api<br/>Python :8000<br/>alias: backend-api"]
        BC["back-client<br/>Alpine test shell"]
    end
    G -->|HTTP proxy to api:8000| API
    FC -->|HTTP gateway:80| G
    BC -->|HTTP api:8000| API
    BC -->|HTTP gateway:80| G
    FC -. "No direct connection" .-> API
```

**Important:** the `gateway` box in the diagram is **a single container attached to two networks**, not two separate gateways. Docker Compose creates no direct route from `front-client` to `api`. **Nginx inside `gateway` actively accepts an HTTP request on `front` and opens a new HTTP connection to `api` on `back`**, per its proxy configuration.

### 1.2. Expected connectivity matrix

| Source | Target | Shared network? | Expectation |
| --- | --- | --- | --- |
| `front-client` | `gateway:80` | Yes: `front` | DNS resolves and proxied HTTP succeeds |
| `front-client` | `api:8000` | No | No direct access via service DNS/network |
| `front-client` | `backend-api:8000` | No | Alias does not exist in `front` scope |
| `back-client` | `api:8000` | Yes: `back` | DNS resolves and HTTP API succeeds |
| `back-client` | `backend-api:8000` | Yes: `back` | Alias resolves to API and HTTP succeeds |
| `back-client` | `gateway:80` | Yes: `back` | Reaches Nginx gateway |
| `api` | `front-client` | No | No default path via service DNS |
| Host | `127.0.0.1:18088` | Host published loopback | HTTP to gateway succeeds |
| Host | `api:8000` | Outside Compose DNS | Service name does not auto-resolve like a container |

That last row is easy to misunderstand: **`api` is an internal Docker network DNS name, not a public hostname on the host machine**. If a LAN happens to have a machine named `api`, that belongs to a different DNS system, not this lab's Docker embedded DNS.

### 1.3. Three kinds of "names" to distinguish

| Name | Example | Who uses it? | Stability |
| --- | --- | --- | --- |
| **Service name** | `api`, `gateway` | Containers sharing a network | Stable across recreations within Compose project |
| **Network alias** | `backend-api` | Containers on the network with that alias | Scoped per network |
| **Container IP** | `172.x.y.z` | Docker network endpoint | Can change on recreate/reconnect |

Never hardcode IP `172.x.y.z` in application configs or Nginx upstreams when you can use the service name. **An IP is a property of the current endpoint, not a durable service contract.** Compose service names and aliases are also scoped: if multiple services/containers share the same alias, resolution may not consistently pick the intended target.

## 2. DNS Name, Container Port, and Published Port Are Three Distinct Concepts

Every network connects endpoints in a specific way. On **user-defined networks**, Docker's embedded DNS typically listens at `127.0.0.11` **inside the container's network namespace**. Service names are registered by Docker against network endpoints; Docker automatically assigns container IPs when attaching them to a network.

### 2.1. Pick the right port for each context

In this lab:

- The Python API listens on **`0.0.0.0:8000` inside the container**.
- The Nginx gateway listens on **`0.0.0.0:80` inside the container**.
- The host publishes **`127.0.0.1:18088 → gateway:80`**.
- Container `front-client` uses `http://gateway:80`, **not** `http://gateway:18088`.
- Container `back-client` uses `http://api:8000`, **not** a host-published port.

```text
Host:            127.0.0.1:18088
                       |
                 Docker port publish
                       |
front network:     gateway:80
                       |
                 Nginx proxy_pass
                       |
back network:        api:8000
```

**`EXPOSE 8000` in a Dockerfile is metadata only**; it does not open a host port. **`ports:`** instructs Docker to publish a container port to the host. Separating these prevents accidentally exposing the backend.

### 2.2. Why must the API bind `0.0.0.0`?

If the Python server binds only to `127.0.0.1:8000` **inside the `api` container**, that loopback address is reachable only from **within the `api` container itself**. The gateway in another container will encounter `Connection refused` or proxy errors (typically HTTP 502), even though both containers share `back`. Binding `0.0.0.0` allows the API to accept connections on the container's network interface; **omitting host port publishing** and attaching only to `back` keeps the path scoped within the lab.

### 2.3. What does `internal: true` mean?

The `back` network is declared with `internal: true` to restrict outbound external connectivity for containers **attached solely to `back`**. It narrows **external connectivity** of the network without turning a Docker network into an impenetrable firewall. `gateway` attaches to both `front` and `back`, so it retains its `front` interface; if the proxy app intentionally accepts and forwards requests, traffic still flows **through the gateway**. Rootful Docker API privileges, host firewalls, kernel/runtime isolation, and internal app policies remain separate trust layers.

**Never treat a single failed `wget` to the Internet as proof of "an airtight network"**: environment Internet access, host proxies, DNS, or firewalls can block outbound requests even when `internal` is off. We will use **network membership, DNS checks, and TCP/HTTP tests**, cross-checking them rather than relying on one probe.

## 3. Lab Preparation and Ownership Verification

### 3.1. Prerequisites

- Docker Engine running **Linux containers**; Docker Compose CLI v2 (`docker compose`).
- Ability to pull `nginx:stable-alpine`, `python:3.13-alpine`, `alpine:3.23`, and build Dockerfiles.
- Bash/WSL/Linux/macOS shell for the examples. PowerShell/Windows CMD requires adjusting quoting/loops; Docker Desktop on Windows uses the Linux backend.
- Host port **`127.0.0.1:18088`** is not bound by another process.
- Enough CPU/RAM for Nginx, Python API, and two small test containers.
- No Compose project named `e2e008-netlab` owned by someone else in the chosen Docker context.

**Never** run `docker compose down -v`, `docker system prune`, or `docker network prune` to make room for the lab. If the port or project name is taken, pick another name/port and substitute it **consistently** before running.

### 3.2. Verify Docker context

```bash
docker context show
docker version
docker compose version
docker info --format 'name={{.Name}} server={{.ServerVersion}}'
```

If the CLI points to a remote Docker Engine or production runner, **do not proceed with the lab**. `docker context show` is only one indicator; `DOCKER_HOST`/`DOCKER_CONTEXT` or flags can override the endpoint. Verify the actual Docker daemon identity and obtain authorization if needed.

### 3.3. Check expected project resource names

```bash
# Read-only commands checking resource names Compose would create.
docker network inspect e2e008-netlab_front
docker network inspect e2e008-netlab_back
docker ps -a --filter label=com.docker.compose.project=e2e008-netlab
```

Expect the networks not to exist before the lab. If resources with those names already exist, **do not delete or overwrite them**. Change `name:` in Compose and redo preflight, or stop to clarify ownership.

### 3.4. Directory layout

```text
e2e008-two-networks-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── server.py
└── nginx/
    └── default.conf
```

```bash
mkdir -p e2e008-two-networks-lab/api e2e008-two-networks-lab/nginx
cd e2e008-two-networks-lab
pwd
```

All files in this structure are **examples you create in your own lab workspace**; no files are written into this lesson repository. Learners create them on an authorized test Docker Engine.

## 4. Create a Python API Returning Service and Request Metadata

The API needs no real database or external dependencies. It returns JSON showing **exactly which process** served the request from the gateway. Using only the Python standard library reduces variables when debugging networking.

### 4.1. `api/server.py`

```python
import json
import os
import socket
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


APP_NAME = "api"
INSTANCE_ID = uuid.uuid4().hex
STARTED_AT = time.time()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/", "/healthz", "/whoami"):
            self.send_json(404, {"error": "not found", "path": path})
            return

        if path == "/healthz":
            self.send_json(200, {"ok": True, "service": APP_NAME})
            return

        self.send_json(
            200,
            {
                "service": APP_NAME,
                "instance_id": INSTANCE_ID,
                "started_at": STARTED_AT,
                "hostname": socket.gethostname(),
                "pid": os.getpid(),
                "path": path,
                "client_ip": self.client_address[0],
                "host_header": self.headers.get("Host", ""),
                "x_forwarded_for": self.headers.get("X-Forwarded-For", ""),
                "x_request_id": self.headers.get("X-Request-ID", ""),
            },
        )

    def send_json(self, status, obj):
        data = (json.dumps(obj, sort_keys=True) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        request_id = self.headers.get("X-Request-ID", "-")
        print(
            f"client={self.client_address[0]} "
            f"request_id={request_id} "
            f"message={fmt % args}",
            flush=True,
        )


if __name__ == "__main__":
    print(
        f"service={APP_NAME} instance_id={INSTANCE_ID} "
        f"hostname={socket.gethostname()} listen=0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Field explanations:**

- `service=api` identifies the target application; not the user-assigned container name.
- `instance_id` is generated **once when the process starts**. Recreating the API changes this value, proving a new process started.
- `hostname` typically matches the container hostname and changes upon container recreation.
- `pid` is the PID in the container's process namespace, not necessarily the host PID.
- `client_ip` seen by the API is the gateway's IP on `back` when proxied through Nginx, whereas direct calls from `back-client` show that client's IP.
- `host_header` and `x_forwarded_for` distinguish proxied requests from direct requests.
- `x_request_id` is added by the gateway to correlate logs. Direct requests in this lab lack this header.

**Never trust `X-Forwarded-For` as an authenticated client identity** unless the gateway validates request sources under a trusted-proxy policy. Clients can spoof HTTP headers. This lab uses them solely to trace traffic paths.

### 4.2. `api/Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY server.py /app/server.py

# Use an unprivileged numeric UID/GID solely to read and run the script.
USER 65532:65532
EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
```

`EXPOSE 8000` only documents that the container intends to listen on port 8000. **There is no `ports:` mapping on the `api` service**, so the API is never published directly to the host. The Dockerfile uses a public tag for lab convenience; production should pin verified digests, scan images, and govern base-image updates.

### 4.3. The API does not join both networks

Once Compose creates the containers, the Python API sits strictly on `back`. The Nginx gateway resolves `api` via DNS over the shared network. No `/etc/hosts` edits, hardcoded `container_name`, or static IPs are required.

## 5. Create an Nginx Gateway Accessing the Backend by Service Name

### 5.1. `nginx/default.conf`

```nginx
# default.conf is included by the Nginx image inside the "http" context.
log_format e2e008_trace
    'client=$remote_addr method=$request_method uri=$request_uri '
    'status=$status request_id=$request_id '
    'upstream=$upstream_addr upstream_status=$upstream_status';

server {
    listen 80;
    server_name _;

    # Docker embedded DNS inside containers on user-defined networks.
    resolver 127.0.0.11 ipv6=off valid=10s;

    access_log /dev/stdout e2e008_trace;
    error_log /dev/stderr warn;

    location / {
        # Using a variable makes Nginx query DNS per request/TTL;
        # avoids baking container IP into proxy_pass.
        set $backend "api:8000";
        proxy_pass http://$backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        add_header X-Request-ID $request_id always;

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

The Nginx service joins **front + back**. With this configuration:

1. `front-client` calls `http://gateway/whoami`.
2. Nginx accepts the request on port `80` over `front`.
3. Nginx resolves `api` via Docker DNS reachable by `gateway`, then connects to `api:8000` over `back`.
4. The Python API returns JSON; Nginx relays the response to the client.

**Watch out for caching:** many reverse proxies resolve upstream names only at startup or cache them for a TTL. This lab sets `resolver 127.0.0.11` and a `$backend` variable with `valid=10s` so Nginx re-resolves periodically, allowing recovery after recreating the API once the cache expires. That **does not guarantee zero errors during the API restart window**—production still needs retries, readiness checks, and multiple replicas.

### 5.2. Why not proxy directly to an IP?

Example to avoid:

```nginx
# Illustrative anti-pattern: this IP is an example, not guaranteed to exist.
proxy_pass http://172.25.0.7:8000;
```

After `docker compose up --force-recreate api`, Docker may assign a new IP. Nginx pointing at the stale IP will fail until reconfigured. **Service DNS names** provide a much more stable contract within Compose networks.

### 5.3. On which networks does Nginx listen?

`listen 80` instructs Nginx to listen on port 80 inside the container (typically across attached interfaces). Attaching the container to **two networks** means clients on both `front` and `back` can reach `gateway:80`. Nginx does not automatically enforce "only `front` may connect"; if strict separation is required, add authentication/authorization, network/firewall rules, and consider architecture changes.

## 6. Compose File Creating Exactly Two Networks

### 6.1. `compose.yaml`

```yaml
name: e2e008-netlab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: e2e008-api:lab
    expose:
      - "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 3s
    networks:
      back:
        aliases:
          - backend-api

  gateway:
    image: nginx:stable-alpine
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:18088:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - front
      - back

  front-client:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    networks:
      - front

  back-client:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    networks:
      - back

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

### 6.2. Explanation of each service

| Service | Image | Networks | Role | Published port |
| --- | --- | --- | --- | --- |
| `api` | Built from `python:3.13-alpine` | `back` | Backend HTTP `:8000` | **None** |
| `gateway` | `nginx:stable-alpine` | `front` and `back` | Reverse proxy listening on `:80` | **Host loopback `18088` only** |
| `front-client` | `alpine:3.23` | `front` | Simulated frontend client | None |
| `back-client` | `alpine:3.23` | `back` | Simulated backend client | None |

### 6.3. Explanation of the `networks:` section

Compose declares **two network objects**: `front` and `back`. Without an explicit per-network `name`, Compose scopes them to the project—typically `e2e008-netlab_front` and `e2e008-netlab_back`. Letting Compose prefix names prevents colliding with another project's networks on the same Docker Engine.

**Every service explicitly specifies `networks:`**, so Compose does not auto-create or attach a `default` network. Omitting `networks:` on any service causes Compose to attach it to the project's `default` network, breaking the topology and changing name-resolution tests.

`backend-api` is a **network alias for service `api` strictly on `back`**. `front-client` does not see that alias; `gateway` and `back-client` can resolve either `api` or `backend-api`. Aliases are neither public domains nor security credentials/ACLs.

`internal: true` on `back` restricts external connectivity for backend-only containers per Docker network semantics. **It does not block internal traffic between `gateway` and `api` on `back`**—exactly what we want for the reverse proxy. Because `gateway` has two interfaces, do not treat `back` as an isolated air-gap.

### 6.4. Why omit `container_name` and static IPs?

Compose projects recreate services; container names, IDs, and IPs can change, while service key `api` remains meaningful across attached networks. Setting `container_name` hinders scaling/multiple replicas and increases multi-project collisions. Use static IPv4 only with explicit IPAM design and valid requirements; this demo intentionally **avoids hardcoded IPs**.

### 6.5. `expose` is not a network firewall

`expose: ["8000"]` documents the container port intended for intra-network communication; it **does not restrict which peers on the same Docker network can connect**, nor does it publish a host port. If Python listened on port 9000, setting `expose: 8000` would not move the server to 8000. Conversely, if the API listens on 8000 without `expose`, peers on the same network can still connect.

## 7. Validate Configuration Before Creating Containers

Inside the directory containing `compose.yaml`, `api/`, and `nginx/`:

```bash
docker compose config --quiet
docker compose config --services
docker compose config
```

`docker compose config --quiet` validates Compose parsing and model syntax, **without proving image builds/pulls succeed** or runtime connectivity works. Fix YAML indentation, network/service keys, mount paths, and Compose syntax before running `up`.

### 7.1. Expect exactly four services

```text
api
gateway
front-client
back-client
```

Display order depends on Compose; what matters is having **these four names**, and only `front`/`back` declared under top-level `networks` in the resolved config.

### 7.2. Visually verify membership

```text
api          -> back
gateway      -> front, back
front-client -> front
back-client  -> back

Network front: driver bridge
Network back : driver bridge, internal=true

Single published port:
gateway : container 80 -> host 127.0.0.1:18088
```

**If `api.ports` appears or `front-client` is also attached to `back`**, the negative test will fail. That is a model error, not a Docker DNS bug.

### 7.3. Verify Nginx and Python file paths exist

```bash
# Only inside the lab directory; do not touch unrelated app files:
test -f compose.yaml
test -f api/Dockerfile
test -f api/server.py
test -f nginx/default.conf
```

Bind-mounting a wrong path can cause Docker to reject the Nginx config mount or auto-create an unwanted directory. Never fix path errors with `chmod 777` or `--privileged`.

## 8. Launch the Two-Network Compose Project

### 8.1. Build the API and start services

```bash
# Only on the ownership-verified lab Docker Engine:
docker compose up -d --build

docker compose ps
docker compose logs --tail=50 api gateway
```

Compose builds `api`, creates the networks and containers, and starts the services. `gateway` sets `depends_on: api: condition: service_healthy`, so Compose **waits for `api` to become healthy at startup** before starting `gateway`; this **does not auto-restart `gateway` if `api` becomes unhealthy later**.

If `api` fails its healthcheck, inspect `docker compose logs api` and `docker compose ps` before editing anything. A container showing `Up` is not guaranteed to be `healthy`.

### 8.2. Expectations in `docker compose ps`

| Service | Expected state | Port |
| --- | --- | --- |
| `api` | Running (healthy) | `8000/tcp` internal, unpublished |
| `gateway` | Running | `127.0.0.1:18088->80/tcp` |
| `front-client` | Running | Unpublished |
| `back-client` | Running | Unpublished |

Do not rely rigidly on how a specific Compose version formats the `PORTS` column. An entry showing `8000/tcp` **with no arrow host mapping** denotes an internal port, not a host-published port.

### 8.3. Test HTTP from the host

```bash
# Wait for gateway to begin accepting requests; startup may take a moment.
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
    break
  fi
  sleep 1
done

curl --max-time 5 -i http://127.0.0.1:18088/healthz
curl --max-time 5 -i http://127.0.0.1:18088/whoami
```

Expect `HTTP/1.1 200 OK` and a body like:

```json
{
  "service": "api",
  "instance_id": "example-random-value",
  "hostname": "example-container-hostname",
  "pid": 1,
  "path": "/whoami",
  "client_ip": "example-gateway-back-ip",
  "host_header": "127.0.0.1",
  "x_forwarded_for": "example-client-ip",
  "x_request_id": "example-request-id"
}
```

This is **illustrative output**, not byte-for-byte JSON copied from a live run (`started_at` is omitted above and real values differ). Container `pid` may be `1` because Python is `CMD`, though a fixed PID is not required to prove the service works. Seeing `service=api` confirms the request traversed `gateway` to `api`.

### 8.4. Verify `gateway` is published while `api` is not

```bash
docker compose port gateway 80
docker compose ps api gateway
```

Expect `docker compose port gateway 80` to return `127.0.0.1:18088` or an equivalent mapping. Running `docker compose port api 8000` is expected to report that the service does not publish that port—this is **by design**, not an error to fix by adding `ports:`.

**Do not add `"8000:8000"` "just to test easily"** when the goal is restricting API access to the backend network. The lab uses `docker compose exec back-client` to test the API directly.

## 9. Inspect Docker Networks and Endpoint Identities

### 9.1. List the project's two networks

```bash
docker network ls \
  --filter label=com.docker.compose.project=e2e008-netlab
```

Expect **two project networks** (typically `e2e008-netlab_front` and `e2e008-netlab_back`) using driver `bridge`. Built-in Engine networks (`bridge`, `host`, `none`) belong to the Docker Engine and **do not count as networks created by this Compose project**.

### 9.2. Inspect config and the internal flag

```bash
docker network inspect e2e008-netlab_front \
  --format 'name={{.Name}} driver={{.Driver}} internal={{.Internal}}'

docker network inspect e2e008-netlab_back \
  --format 'name={{.Name}} driver={{.Driver}} internal={{.Internal}}'
```

Expected:

```text
front: driver=bridge, internal=false
back : driver=bridge, internal=true
```

Actual output includes the `name=...` prefix. If you changed the Compose project name during preflight, substitute the **real network names from `docker network ls`** instead of assuming the old prefix.

### 9.3. Check which containers belong to each network

```bash
docker network inspect e2e008-netlab_front \
  --format '{{json .Containers}}'

docker network inspect e2e008-netlab_back \
  --format '{{json .Containers}}'
```

Cross-check container names/IDs:

- `front` contains `gateway` and `front-client`.
- `back` contains `gateway`, `api`, and `back-client`.

**Not seeing `api` inside `front` confirms proper configuration**, yet you still must test live traffic; IPs/topology can be affected by Compose override files, manual `docker network connect`, or the wrong context.

### 9.4. Verify `gateway` has two network interfaces

```bash
docker inspect "$(docker compose ps -q gateway)" \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect "$(docker compose ps -q api)" \
  --format '{{json .NetworkSettings.Networks}}'
```

`gateway`'s JSON shows two project-prefixed network keys (`front` and `back`), each with its own `IPAddress`. `api` shows only one `back` entry. **Never copy IPs from this output into Nginx**; use the `api` service DNS name.

### 9.5. Read DNS settings inside containers

```bash
docker compose exec front-client cat /etc/resolv.conf
docker compose exec back-client cat /etc/resolv.conf
docker compose exec gateway cat /etc/resolv.conf
```

On user-defined Docker networks, you normally see `nameserver 127.0.0.11`. That address is **Docker's embedded DNS inside the container namespace**, not a public host DNS server. Differences in `search`/`options` lines do not need forcing; DNS behavior varies by daemon/container/resolver config.

## 10. Positive Tests: Services Calling Each Other by DNS Name

All commands below run **inside a specific container** via `docker compose exec`; names like `gateway`/`api` resolve within that container's attached networks.

### 10.1. `front-client` resolves `gateway`

```bash
docker compose exec front-client nslookup gateway
docker compose exec front-client wget -qO- http://gateway/healthz
docker compose exec front-client wget -qO- http://gateway/whoami
```

**Expected:** `nslookup gateway` returns `gateway`'s IP on `front` (`172...` depending on Docker IPAM), and `wget` receives the `service=api` JSON body. This simultaneously tests frontend DNS and HTTP proxying through `gateway`.

Note that `front-client` still has no direct path to `api`: **`gateway` performed the HTTP proxy**. Success on `wget http://gateway/whoami` does not prove `front-client` can reach `api` directly.

### 10.2. `back-client` resolves and calls `api` directly

```bash
docker compose exec back-client nslookup api
docker compose exec back-client wget -qO- http://api:8000/healthz
docker compose exec back-client wget -qO- http://api:8000/whoami
```

**Expected:** `api` resolves to its IP on `back` and returns JSON. `host_header` is typically `api:8000`, and `x_request_id` is empty because traffic bypassed the Nginx gateway.

### 10.3. `back-client` uses the `backend-api` network alias

```bash
docker compose exec back-client nslookup backend-api
docker compose exec back-client wget -qO- http://backend-api:8000/whoami
```

**Expected:** `backend-api` also resolves to the API endpoint on `back` and HTTP succeeds. It is an **alias for service `api`**, not a separate container or external DNS zone.

### 10.4. `back-client` can also reach `gateway`

```bash
docker compose exec back-client nslookup gateway
docker compose exec back-client wget -qO- http://gateway/whoami
```

**Expected:** DNS lookup for `gateway` from `back-client` returns **`gateway`'s IP on `back`**, which differs from what `front-client` saw. A dual-homed service can resolve to different addresses depending on the caller's network scope.

### 10.5. Inspect request paths and headers

Compare both results:

```bash
# Request via Nginx proxy:
docker compose exec front-client wget -qO- http://gateway/whoami

# Direct request to API:
docker compose exec back-client wget -qO- http://api:8000/whoami
```

Via `gateway`, `x_request_id` carries an Nginx-generated ID and `x_forwarded_for` records the client IP before the proxy. Direct from `back-client`, proxy headers are empty. This proves **the same API process is being reached via two distinct paths**, rather than just observing HTTP 200.

## 11. Negative Tests: Separate Networks Block Direct API Calls

This step is mandatory to prove the two networks actually isolate traffic. If you test only what succeeds via `gateway`, you could accidentally have placed **all** services on one network without noticing.

### 11.1. `front-client` attempts to resolve `api`

```bash
docker compose exec front-client nslookup api
```

In a normal lab, `front-client`'s Docker DNS **has no `api` endpoint on `front`**, so name resolution fails. Depending on daemon/upstream DNS, an unqualified name outside Docker scope **might be forwarded to an external resolver**, so never assume an arbitrary DNS answer is the Docker API's IP. Cross-check returned IPs against `docker network inspect` and test HTTP connectivity.

### 11.2. `front-client` attempts a direct connection to `api:8000`

```bash
# This command is EXPECTED TO FAIL; --timeout 2s caps the wait.
docker compose exec front-client sh -c '
  if wget -T 2 -qO- http://api:8000/healthz; then
    echo "UNEXPECTED: front-client reached api directly"
    exit 1
  else
    echo "EXPECTED: direct api access failed from front-client"
  fi
'
```

Expect `EXPECTED` and no HTTP success. **DNS failures** typically return `bad address`/cannot resolve; if a hostname unexpectedly resolves yet TCP times out or refuses, investigate rather than lumping everything under "Docker DNS is secure."

**If it prints `UNEXPECTED`, do not immediately delete the network.** Inspect actual network membership, Docker context, external DNS collisions, proxy env vars used by `wget`, and Compose override files. This test verifies topology **in the lab**, not a full penetration test or ACL audit.

### 11.3. Alias `backend-api` is likewise absent on `front`

```bash
docker compose exec front-client sh -c '
  if wget -T 2 -qO- http://backend-api:8000/healthz; then
    echo "UNEXPECTED: back-only alias is reachable from front"
    exit 1
  else
    echo "EXPECTED: back-only alias not reachable from front"
  fi
'
```

This proves **aliases are scoped per network**. An alias on `back` does not leak onto `front` merely because `gateway` sits on both networks.

### 11.4. `back-client` attempts to resolve a `front`-only service

```bash
docker compose exec back-client nslookup front-client
```

Expect no **front-client endpoint IP** from Docker DNS on `back`. Again, upstream DNS might answer external names, so check actual endpoints before concluding.

### 11.5. Why is Nginx still a valid path to the API?

`front-client` calls `http://gateway/whoami` and Nginx inside `gateway` opens a second request to `http://api:8000/whoami`. Networks `front` and `back` **still separate endpoints**. `gateway` holds **two network attachments and a proxy policy** allowing traffic to cross the boundary along the chosen route.

If the proxy exposes every path or arbitrary destinations without auth/rate limits, `gateway` itself expands the attack surface. **Network isolation does not replace HTTP application-layer protections.**

### 11.6. Experimental pass/fail summary matrix

| Test | Expected | Interpretation |
| --- | --- | --- |
| `front-client → gateway:80` | PASS | Share `front`; Nginx listens on 80 |
| `front-client → api:8000` | FAIL | No `api` endpoint on `front` |
| `front-client → backend-api:8000` | FAIL | Alias exists only on `back` |
| `back-client → api:8000` | PASS | Share `back` and API binds properly |
| `back-client → backend-api:8000` | PASS | Network-scoped alias works |
| `back-client → gateway:80` | PASS | `gateway` is also on `back` |
| `host → 127.0.0.1:18088` | PASS | Host publishes `gateway` on loopback |
| `host → api:8000` | Outside Docker DNS path | Service name does not appear in host resolver |

**PASS/FAIL is not an absolute security metric:** rootful Docker daemon access, host networking, privileged containers, or altered host firewalls can create other paths. The goal is verifying **the declared Compose model**.

## 12. Correlate Evidence Using HTTP Request IDs and Logs

### 12.1. Send a host request and capture headers

```bash
curl -i --max-time 5 http://127.0.0.1:18088/whoami
```

In response headers, Nginx can return:

```text
HTTP/1.1 200 OK
X-Request-ID: <nginx-generated-identifier>
Content-Type: application/json; charset=utf-8
```

JSON field `x_request_id` in the body must match the identifier `gateway` sent to `api` for that request, confirming both proxy and app configs work together.

### 12.2. Read Nginx access logs and Python logs

```bash
docker compose logs --tail=60 gateway
docker compose logs --tail=60 api
```

Nginx `log_format e2e008_trace` records `request_id`, `upstream`, and `upstream_status`. The API log prints the received request ID. Match **the same request ID** across both logs; seeing `upstream_status=200` on the gateway alongside the matching Python log entry proves the request flowed through `gateway` to `api`.

**Note:** A `502` with `upstream_status=-` or `502` generally means the gateway failed to contact the backend; do not blame DNS from status alone. Also inspect Nginx error logs, DNS probes, TCP probes, and API listen state.

### 12.3. Why does the API's `client_ip` differ from the real client address?

On the API, `client_ip` is the IP of the **`gateway` container on `back`** when reverse-proxied. The original client IP appears in `X-Forwarded-For`, though HTTP proxy headers can contain spoofed client-supplied entries. Production requires **trusted proxies**, header sanitization, and authenticated observability; never rely on unverified headers for access control.

### 12.4. Isolate faults by layer

```text
Client cannot resolve gateway:
  check DNS and front-client network membership.

Client resolves gateway but TCP :80 fails:
  check Nginx process/listener, firewall, and gateway endpoint.

Gateway returns 502 while direct API from back-client returns 200:
  check gateway -> api network/DNS/upstream/cache/config.

Gateway returns 502 and direct API also fails:
  check Python bind :8000, health/logs, and API container.

Gateway returns 200 with wrong service body:
  check upstream target, proxy route, image/version, and aliases.
```

Never change DNS, networks, and Dockerfiles all at once. **Each test must isolate a single layer**, then re-verify with both positive and negative paths.

## 13. Recreate the API to Observe IP Changes While Service Name Remains Stable

### 13.1. Record container ID and IP before recreating

```bash
docker inspect "$(docker compose ps -q api)" \
  --format 'before_id={{.Id}} endpoints={{json .NetworkSettings.Networks}}'

docker compose exec back-client nslookup api
docker compose exec back-client wget -qO- http://api:8000/whoami
```

Note the container ID, `api`'s IP on `back`, and Python's `instance_id`. Do not save or embed that IP in any config.

### 13.2. Recreate **only the lab `api` service**

```bash
# ONLY on your e2e008-netlab project:
docker compose up -d --force-recreate --no-deps api

docker compose ps api
docker compose logs --tail=30 api
```

`--force-recreate` recreates the `api` container even though image/config did not change. `--no-deps` avoids recreating `gateway`, letting us watch `gateway` **stay running** while the `api` endpoint changes. **A brief window of 502 responses may occur while `api` stops and restarts**, because the lab runs a single API replica.

### 13.3. Repeat DNS and HTTP checks once `api` is healthy

```bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
    break
  fi
  sleep 2
done

docker inspect "$(docker compose ps -q api)" \
  --format 'after_id={{.Id}} endpoints={{json .NetworkSettings.Networks}}'

docker compose exec back-client nslookup api
docker compose exec back-client wget -qO- http://api:8000/whoami
docker compose exec front-client wget -qO- http://gateway/whoami
```

**Expected:** the container ID and `instance_id` change; **the container IP may change or be reassigned the same address by Docker** depending on IPAM/reuse. More importantly, `api` and `backend-api` remain valid names on `back` without editing `front-client` or Nginx config. Nginx may wait up to its configured DNS cache TTL or need a retry to recover.

### 13.4. When recreating the API leaves the gateway broken

```bash
docker compose exec gateway nginx -t
docker compose exec gateway nslookup api
docker compose logs --tail=80 gateway api
docker compose exec back-client wget -qO- http://api:8000/healthz
```

If `back-client` reaches `api` while `gateway` still returns 502, inspect the Nginx resolver, `proxy_pass`, Nginx error logs, and DNS cache; do not blame the API's health. If both fail, inspect the API process, port, and network first.

**Warning:** When modifying `nginx/default.conf`, updating the bind-mounted file does not automatically reload Nginx config. In the lab, only after `nginx -t` passes should you consider `docker compose exec gateway nginx -s reload` or recreating `gateway`; never run ad-hoc reloads in production without a maintenance/change plan.

## 14. Extension Lab A — Intentionally Detach `back` from Gateway, Then Restore

**Optional; disposable lab projects only.** Goal: prove `gateway` must share a network with `api` for DNS `api` to resolve. Never apply to a gateway serving live traffic.

### 14.1. Record baseline

```bash
docker compose exec front-client wget -qO- http://gateway/healthz
docker compose exec gateway nslookup api
docker network inspect e2e008-netlab_back \
  --format '{{json .Containers}}'
```

Expect healthy responses and both `gateway` and `api` attached to `back`.

### 14.2. Intentionally edit `gateway` membership only

In the **lab's `compose.yaml`**, change:

```yaml
  gateway:
    # ... keep image, depends_on, ports, volumes ...
    networks:
      - front
      - back
```

to:

```yaml
  gateway:
    # ... keep image, depends_on, ports, volumes ...
    networks:
      - front
```

**These snippets show only the changed section, not the full Compose file.** Keep the complete file from section 6 and remove only `- back` under `gateway`; do not remove the `back` network definition, as `api` and `back-client` still need it.

### 14.3. Validate and recreate only `gateway`

```bash
docker compose config --quiet

# ONLY on your lab project and gateway:
docker compose up -d --force-recreate --no-deps gateway

docker compose exec gateway nslookup api
docker compose exec front-client wget -qO- http://gateway/healthz
docker compose logs --tail=40 gateway
```

Expect `gateway` to lose the `api` DNS endpoint on `back`; Nginx may return `502 Bad Gateway` because it cannot resolve/connect to upstream. `front-client` still resolves `gateway` on `front`, yet **HTTP proxying to the backend fails**. Meanwhile, `back-client` still calls `api:8000` directly:

```bash
docker compose exec back-client wget -qO- http://api:8000/healthz
```

This proves the fault lies in **gateway-back network membership**, not the API process.

### 14.4. Restore the original topology

In `compose.yaml`, add `- back` back under `gateway.networks`, then:

```bash
docker compose config --quiet
docker compose up -d --force-recreate --no-deps gateway
docker compose exec gateway nslookup api
docker compose exec front-client wget -qO- http://gateway/healthz
```

Expect HTTP 200 to return. **Never "fix" this by attaching `api` to `front`**, as that violates separating backend from frontend.

## 15. Extension Lab B — API Binds Only Loopback Inside the Container

**Optional, isolated lab only**—illustrates a subtle failure: **the internal API healthcheck stays green while the gateway returns 502**.

### 15.1. Change only the Python server's bind address

In `api/server.py`, change the last line:

```python
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

to:

```python
# ONLY to inject a lab fault:
ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
```

### 15.2. Rebuild the API and recreate the service

```bash
docker compose up -d --build --force-recreate --no-deps api
docker compose ps api
docker compose logs --tail=30 api gateway

# Probe INSIDE api still succeeds:
docker compose exec api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/healthz',timeout=2).read().decode())"

# Probes from OTHER containers fail to connect:
docker compose exec back-client wget -T 2 -qO- http://api:8000/healthz
curl -i --max-time 3 http://127.0.0.1:18088/healthz
```

**Analysis:** The Compose healthcheck queries `127.0.0.1:8000` **from inside the `api` container itself**, so it reports `healthy`. However, Nginx and `back-client` connect to **`api`'s IP on `back`**, not `api`'s internal loopback. Python listens only on loopback → connections are refused or gateway returns 502.

### 15.3. Fix the root cause properly

Restore binding `("0.0.0.0", 8000)` in `api/server.py` and run:

```bash
docker compose up -d --build --force-recreate --no-deps api
docker compose exec back-client wget -qO- http://api:8000/healthz
docker compose exec front-client wget -qO- http://gateway/healthz
```

The first gateway call might briefly return 502 if the DNS cache held the old endpoint; retry once `api` is healthy and cache expires. **Do not "solve" this by adding `ports: "8000:8000"` to `api`**; host publishing does not fix a container-loopback-only listener.

### 15.4. Lesson on health and readiness

A solid healthcheck tests **actual ability to serve traffic**, yet an in-container healthcheck **cannot verify the full client → gateway → API path**. Add external/synthetic probes through `gateway` plus negative tests; otherwise cross-namespace connectivity bugs go undetected.

## 16. Common Networking Mistakes and How to Analyze Them

### 16.1. Wrong port when calling from another container

Wrong:

```bash
# 18088 is the HOST port, not gateway's container port.
docker compose exec front-client wget -T 2 -qO- http://gateway:18088/healthz
```

Right:

```bash
docker compose exec front-client wget -qO- http://gateway:80/healthz
```

`127.0.0.1:18088` is strictly for host access (per the lab mapping); containers communicate service-to-service using **service name and container port**.

### 16.2. Using `localhost` in the wrong namespace

Inside `front-client`:

```bash
docker compose exec front-client sh -c 'wget -T 2 -qO- http://127.0.0.1:80/healthz'
```

Loopback here refers to **`front-client` itself**, not Nginx `gateway` or the Docker host. Failure is expected; use `http://gateway:80`.

### 16.3. Accessing service names from the host fails to resolve

```bash
# Uses host DNS; do not expect Docker Compose service DNS:
curl --max-time 3 http://api:8000/healthz
```

The host does not participate in Docker's network-scoped DNS by default. **Do not edit host `/etc/hosts` with container IPs** to get through the lab; they go stale after recreation. Use `127.0.0.1:18088` to test ingress or `docker compose exec back-client` to test the internal backend.

### 16.4. Nginx DNS cache holds a stale endpoint

After recreation, Nginx may retain an old IP during its cache/worker lifecycle. The lab configures dynamic `resolver 127.0.0.11 valid=10s`, which **still does not guarantee every single request succeeds mid-IP-swap**. Multi-replica production systems need retries, health/readiness gates, proper service discovery, and graceful shutdown rather than just tiny TTLs.

### 16.5. Reusing the same alias across multiple services

Compose allows per-network aliases; if two services share the same alias on one network, Docker DNS can return either endpoint with **no guarantee of picking the backend the app expects**. Never share aliases uncontrollably across backends holding different data or trust levels.

### 16.6. Compose override files silently expose the backend

`docker compose -f compose.yaml -f override.yaml up` can alter `networks`, `ports`, or service definitions. When debugging or running CI, always inspect **the resolved Compose config for the exact file set in use**, not just the base `compose.yaml`. An override attaching `api` to `front` breaks negative tests even when the main file looks clean.

### 16.7. Docker Desktop and native Linux differ in host network paths

Native Linux Engines use host Linux bridges and network namespaces; Docker Desktop on Windows/macOS runs a Linux Engine inside a **backend VM** and forwards host-published ports. **Do not treat `ip addr` on a Windows/Mac host or host `iptables` as direct evidence of bridges inside the VM.** Prioritize `docker network inspect`, in-container probes, and host-published ports before inspecting the backend VM if authorized.

### 16.8. These two networks are not a multi-host overlay

`front` and `back` use the **bridge driver on a single Docker Engine**. Connecting services across **multiple Docker hosts** requires multi-host networking (such as Swarm overlay or another orchestrator's networking) plus matching control-plane security. Creating two bridge networks **does not turn one machine into a multi-host cluster**.

## 17. Two-Network / Service-Discovery Diagnostic Table

| Symptom | First hypothesis | Evidence / resolution |
| --- | --- | --- |
| `docker compose config --quiet` fails | Bad YAML indentation, missing service/network key | Check error line; compare resolved Compose model |
| `docker compose up` creates no networks | Model lacks declarations or CLI targets wrong project | `docker compose config`, context, startup output |
| Unexpected `default` network appears | A service omitted `networks:` | Audit every service and overrides |
| More than two project networks exist | Override files or leftover resources with same project | Check project labels/ownership; do not prune blindly |
| `api` container unhealthy | Python error, bad bind address, broken health command | `docker compose logs api`, health details, listener |
| `gateway` does not start while `api` unhealthy | `depends_on: service_healthy` is waiting | Check `api` health; never drop the gate blindly |
| `front-client` cannot resolve `gateway` | Not sharing `front`, broken container, DNS config | Inspect networks, `/etc/resolv.conf`, `nslookup` |
| `back-client` cannot resolve `api` | `api` not on `back`, service missing, wrong project | Inspect `back` membership and `docker compose ps` |
| `backend-api` fails to resolve from `back` | Alias not declared on `back` | Check `docker compose config` and network aliases |
| `backend-api` resolves from `front` | External resolver answered colliding name or wrong membership | Compare returned IP against real Docker endpoints |
| `front-client` reaches `api` directly | `front`/`back` not separated, override, or host/proxy path | Inspect networks, test target IP/headers |
| `gateway` returns 502, direct `api` succeeds | `gateway` lost `back`, wrong upstream, DNS cache | Nginx logs, `nslookup api` inside `gateway` |
| `gateway` returns 502, direct `api` also fails | `api` process/bind/port failure | Python logs, `api` health, listening socket |
| `gateway` accepts TCP yet returns 404 | Path/proxy routing or application route | Check `/healthz`, `/whoami`, and upstream URI |
| `docker compose port api 8000` errors | `api` publishes no host port | **By design**; use `back-client` |
| `gateway:18088` refused from `front-client` | Confused host port with container port | Call `gateway:80` |
| `127.0.0.1:80` refused from `front-client` | Loopback belongs to `front-client` | Call `gateway:80` |
| Host `curl api:8000` fails to resolve | Host does not use Docker embedded DNS | Host calls `127.0.0.1:18088` |
| Host port 18088 already in use | Another process/container bound it | Check ownership; pick another port in `ports` |
| Nginx config mount fails | Wrong path/file or permissions | Verify `nginx/default.conf` is a readable file |
| `nginx -t` reports error | Invalid Nginx syntax/context | Keep `log_format` in `http` context (included file); check resolver |
| After API recreate IP shifts, gateway briefly 502 | Re-resolution/cache/startup window | Wait for healthy, check logs, retry; never hardcode IP |
| API health green yet gateway 502 | API bound container loopback or upstream error | Test from `back-client`; ensure `0.0.0.0:8000` |
| Direct and proxied requests show same hostname | Same API container reached via two paths | Compare request ID and `client_ip` to distinguish |
| `front-client` shows DNS `127.0.0.11` | Docker embedded DNS | Normal on user-defined networks |
| Backend-only container cannot reach Internet | `back.internal` or host egress policy | Distinguish network semantics from host policy |
| Nginx reaches both `front` and `back` | Dual-homed gateway | Matches diagram; production security needs auth/ACLs |
| Test passes on Linux yet differs on Docker Desktop | Backend VM/port forwarding differences | Use `docker network inspect` and in-container probes |
| DNS passes yet HTTP fails | Resolver works while port/listener/app fails | Run TCP/HTTP tests, check health/logs, not just `nslookup` |

### 17.1. Least-destructive diagnostic order

1. **Right Docker context and project?** Check context, Compose project name, and resource labels.
2. **Valid Compose model?** Run `docker compose config` and verify exact two network definitions.
3. **Containers running?** Check `docker compose ps`, health, and logs.
4. **Endpoints share a network?** Run `docker network inspect`.
5. **Service names resolve inside the right container?** Run `nslookup` and inspect `/etc/resolv.conf`.
6. **TCP/HTTP to container port succeeds?** Run `wget -T` from the source service.
7. **Gateway truly proxies to the right API?** Compare response body, upstream logs, and request IDs.
8. **Any overrides, duplicate aliases, or DNS caching?** Recreate/reload per lab runbook.

**Never change networks, DNS, ports, and Dockerfiles simultaneously**: you lose the ability to link symptoms to root causes.

## 18. Security Limits of a Two-Network Compose Topology

### 18.1. Network segmentation supports least connectivity, not a complete firewall policy

A service on `front` only has no direct Docker endpoint to `api` on `back`, yet:

- Anyone with **rootful Docker daemon access** can spawn/reconnect containers or alter networks.
- Processes inside `gateway` attached to both `front` and `back` can receive data and issue requests to the backend.
- Elevated host/network namespace access or privileged containers bypass isolation assumptions.
- An accidental host port publish on the backend or an override attaching it to another network breaks isolation.
- Services sharing `back` can typically connect to any listening port on peers, not only `expose`d ports.

Thus production still requires **network/firewall policies, identity/authentication, authorization, TLS per threat model, Docker API access controls, and observability**. Two networks form a **baseline segmentation architecture**, not complete security proof.

### 18.2. Why should only the gateway publish a host port in the lab?

`api` omits `ports:`, so host traffic enters via `gateway`. This reduces unintended exposure. If the backend holds databases, admin metrics, or credential APIs, avoid publishing them "for convenient debugging" without authentication and firewalls.

`ports: ["127.0.0.1:18088:80"]` restricts host binding to loopback per Docker runtime semantics, though you must still account for Docker Engine version, host firewalls, Docker Desktop forwarding, and local users/processes on that host. **Never treat loopback binding as a substitute for TLS/authentication or sandboxing on an untrusted host.**

### 18.3. `internal: true` does not make the gateway harmless

The dual-homed gateway is explicitly allowed to **call the backend**. If Nginx config creates an open proxy or lets clients specify arbitrary upstream URLs, a client could abuse the gateway to reach internal resources. The lab hardcodes backend `api:8000` and rejects client-supplied upstream targets. In production, enforce route allowlists, auth, header sanitization, rate limits, SSRF defenses, and egress rules.

### 18.4. Service DNS is not authentication

Knowing the string `api` does not authorize a caller; conversely, any container on the same network knowing the IP can reach the API without using DNS. DNS handles **name → endpoint** resolution, not issuing auth tokens or mutual TLS. To control data access, applications need real identity and authorization mechanisms.

### 18.5. Logging and privacy

The lab returns `hostname`, `client_ip`, and `X-Forwarded-For` in JSON to teach networking. **Do not expose internal fields like these to public clients in production** unless required. Never print secrets, HTTP `Authorization` headers, or PII into access logs. Request IDs aid correlation and should not be treated as secrets or credentials.

### 18.6. Images, resource limits, and supply chain

Tags `nginx:stable-alpine`, `python:3.13-alpine`, and `alpine:3.23` can update in registries. For real deployments:

- Pin verified digests and enforce SBOM/provenance and vulnerability scanning.
- Run non-root where compatible; test capability drops and read-only rootfs.
- Set CPU/memory/PIDs/log retention/health timeouts to match real workloads rather than copying lab defaults.
- Never grant Docker sockets, host PID/network namespaces, or privileged flags to these services.
- Store Compose configs in reviewed source control to block unintended overrides/exposures.

**This lab focuses on service-DNS connectivity rather than full security hardening**; every hardening tweak must be re-tested so listeners, file permissions, and Nginx temp directories continue working.

## 19. Capturing Lab Evidence as a Reviewable Report

Build a results table **in your own notes** (no repository files required):

| Item | Evidence to collect | Passing criterion |
| --- | --- | --- |
| Exact Compose project | `docker compose config` and project name | Dedicated project, 4 services |
| Exact two networks | `docker network ls` with project label | Only `front` and `back` |
| Internal network | `docker network inspect back` | `internal=true` |
| Accurate membership | Inspect `.Containers` on both networks | Front: gateway/client; back: gateway/api/client |
| Dual-homed gateway | Container `NetworkSettings.Networks` | Both `front` and `back` present |
| Unpublished API | `docker compose ps`/`docker compose port` | No host mapping for API |
| Front DNS | `front-client nslookup gateway` | Gateway endpoint on `front` |
| Front → gateway HTTP | `wget http://gateway/whoami` | 200 and body `service=api` |
| Back DNS | `back-client nslookup api` | API endpoint on `back` |
| Alias | `back-client nslookup backend-api` | Alias resolves to API endpoint |
| Back → API HTTP | `wget http://api:8000/whoami` | 200 and JSON |
| Direct front → API blocked | Negative `wget` test | No direct access via service DNS |
| Request trace | `X-Request-ID` across gateway/API logs | Same ID for a single request |
| API recreate | Container ID before/after, name test | ID changes, `api` name still works |
| Fault injection (optional) | Gateway loses `back` → 502, restore → 200 | Root cause properly identified |
| Cleanup | `docker compose down` and `network ls` | Project containers/networks cleaned in scope |

### 19.1. Do not publish secrets or Docker host identities publicly

When sharing results, **redact private host IPs, internal domains, Docker daemon endpoints, tokens, and user-specific paths**. Service names, membership models, and HTTP statuses suffice for this lesson. On shared CI or servers, never post full `docker inspect`/`docker compose config` outputs unreviewed.

### 19.2. Record conclusions from observations, not wishful thinking

Good example:

```text
PASS: project created 2 networks (front/back); no service on default.
PASS: gateway attached to both; api attached only to back.
PASS: front-client called gateway by name, received response from api.
PASS: back-client called api and backend-api by name.
PASS: front-client could not directly reach api:8000.
PASS: API recreated; service name kept working.
KNOWN LIMITATION: gateway acts as an application-layer bridge;
                  internal network does not replace identity/auth policies.
```

If any check FAILS, document **command, source container, target service, network, HTTP/TCP error, DNS behavior, and remediation**; never replace "FAIL" with "PASS" simply because you expected it to work.

## 20. Clean Up All Lab Compose Resources Within Scope

**Clean up only the `e2e008-netlab` project you created**, after confirming no one else uses it. If you changed the project name or used `-p`, target **that exact running project identity** rather than guessing from folder names. Never run cleanup against a production/shared Docker context.

### 20.1. Restore lab files to standard topology

If you ran fault-injection exercises:

- Restore `gateway.networks: [front, back]`.
- Restore Python bind `("0.0.0.0", 8000)`.
- For a final pre-teardown check, run `docker compose up -d --build` followed by one positive and one negative test.

Restoring source files clarifies the final state; **Docker runtime does not auto-update merely because `compose.yaml` or `server.py` was edited**, so re-testing requires recreating/rebuilding to apply changes.

### 20.2. Inspect what the project created

```bash
docker context show
docker compose ps -a
docker network ls --filter label=com.docker.compose.project=e2e008-netlab
docker ps -a --filter label=com.docker.compose.project=e2e008-netlab
```

If you spot resources **unrelated to this lesson**, stop and clarify ownership. The next commands are safe only when the project's containers/networks belong strictly to the lab.

### 20.3. Stop containers and delete project networks

```bash
# ONLY inside the lab directory matching compose.yaml and project:
docker compose down
```

`docker compose down` stops and removes service containers and Compose-managed project networks. **This lesson declares no named data volumes**, so `-v` is unnecessary. Never pass `--remove-orphans` without checking who owns any other containers carrying the project label.

### 20.4. Verify after cleanup

```bash
docker ps -a --filter label=com.docker.compose.project=e2e008-netlab
docker network ls --filter label=com.docker.compose.project=e2e008-netlab
```

Expect zero lab containers/networks remaining. `docker compose down` does not delete the built `e2e008-api:lab` image or pulled base images by default. **Deleting caches is not required** to finish this lesson.

If you want to remove **only the local lab image** after confirming no container references it:

```bash
# OPTIONAL; never run on an image shared by another project:
# docker image inspect e2e008-api:lab
# docker image rm e2e008-api:lab
```

Never run `docker system prune`, `docker network prune`, or `docker volume prune` as lab cleanup; their scope exceeds these two networks and can impact other projects.

### 20.5. When `docker compose down` cannot remove a network

Do not force `docker network rm` by deleting unfamiliar containers. Another container may still be attached to the network (manual `docker network connect`/Compose override), causing Docker to report the network is in use. Inspect `docker network inspect`, container IDs, and ownership; detach endpoints only with scoped approval.

## 21. Real-World Scenarios to Explain

### Scenario A — "We have two networks yet `front` still reaches `api`"

A team creates `front`/`back` but writes:

```yaml
services:
  api:
    networks: [front, back]
  front-client:
    networks: [front]
networks:
  front: {}
  back:
    internal: true
```

**Analysis:** `api` has an endpoint **directly on `front`**, so `front-client` calling `api` is allowed. Having two network objects **does not create segmentation if service membership is wrong**. Fix `api` to attach only to `back`, then verify with the negative test.

### Scenario B — "Gateway has an IP yet returns 502"

`front-client` resolves `gateway`, Nginx container is Up, yet `/healthz` returns 502. `back-client` reaches `api:8000` with 200.

**Analysis:** `front` DNS/HTTP to `gateway` is fine; the **`gateway → api`** leg is broken. Check whether `gateway` joins `back`, `nginx -t`, `nslookup api` inside `gateway`, `proxy_pass` config, and caching. Do not publish a host port for `api` as a knee-jerk workaround.

### Scenario C — "API is healthy yet gateway cannot reach it"

The Python API listens on `127.0.0.1:8000` inside the container. Its container-local healthcheck hits loopback and reports healthy, yet Nginx and `back-client` both fail.

**Analysis:** The listener did not bind the endpoint interface on `back`. Fix the API to bind `0.0.0.0`, keep the backend unpublished, and test from another container to verify.

### Scenario D — "Same service name, different IP addresses"

`front-client` and `back-client` both run `nslookup gateway` and see different IPs.

**Analysis:** `gateway` has two network endpoints. Docker embedded DNS returns the IP scoped to the requester's network. Do not look for a "single canonical IP" for `gateway`; rely on the valid service name and network.

### Scenario E — "Operator hardcoded a container IP"

Nginx `proxy_pass` points to `172.25.0.9`. After recreating `api`, its IP shifts and Nginx returns 502 despite `api` being healthy.

**Analysis:** Container IPs follow endpoint lifecycles. Switch to service DNS `api:8000` and an appropriate reverse-proxy DNS re-resolution strategy. Do not freeze IPs with `ipv4_address` merely to avoid fixing upstream config.

### Scenario F — "`back` has `internal=true` so no auth is needed"

`api` on `back` exposes an unauthenticated delete endpoint; the team trusts `internal: true` for total protection. Meanwhile, `gateway` proxies any path to `api`.

**Analysis:** Clients entering through `gateway` can still trigger that delete endpoint. **Network segmentation does not replace authentication, authorization, or route-level policies.** Restrict gateway routes, enforce auth, validate requests, and apply backend least privilege.

### Scenario G — "Changing project name causes DNS collisions?"

Two separate Compose projects both have a service key `api`, each with **its own** user-defined networks.

**Analysis:** When networks are not shared, each project's `api` service DNS stays isolated to its own networks without colliding. However, if both projects attach to **a shared external network** or reuse colliding aliases, lookups become ambiguous. Manage projects/networks/aliases by ownership.

### Scenario H — "API has no `expose` yet peers still connect"

A team deletes `expose: ["8000"]` from `api`. `back-client` still succeeds with `wget http://api:8000`.

**Analysis:** Expected behavior: `expose` is not a firewall rule; containers sharing a user-defined network can reach listening ports. Restricting access requires network membership/policies and application authorization, not `expose`.

### Scenario I — "Back-only container fails to download packages"

A worker attached solely to `back` with `internal: true` tries to download packages from the Internet at runtime and fails.

**Analysis:** Determine whether the runtime service **genuinely needs Internet egress**. Prefer baking dependencies at Dockerfile build time from controlled registries/mirrors, or designing a dedicated egress proxy/policy, instead of turning off `internal` just for a bootstrap task.

### Scenario J — "Same commands run on a different Docker host"

Terminal A uses the local Docker context; terminal B sets `DOCKER_HOST` pointing to a remote Engine. One sees the networks; the other says they do not exist.

**Analysis:** Those are likely two separate Docker daemons. Check context, server identity, and environment overrides; never recreate networks elsewhere without confirming the target.

## 22. Lesson Completion Checklist

### 22.1. Configuration and startup

- [ ] Confirmed target Engine/Compose is an authorized lab VM or host?
- [ ] Checked project/network names do not collide with others' resources?
- [ ] `compose.yaml` declares **exactly two networks** (`front`/`back`)?
- [ ] **Every service** declares `networks:` explicitly without accidentally using `default`?
- [ ] `gateway` joins both `front`/`back`; `api`/`back-client` only `back`; `front-client` only `front`?
- [ ] `back.internal=true` and `front.internal=false` as specified?
- [ ] `api` listens on `0.0.0.0:8000` without publishing a host port?
- [ ] `gateway` publishes host loopback `127.0.0.1:18088` to container port 80?
- [ ] Compose config parses cleanly; `api` is healthy and `gateway` is running?

### 22.2. DNS and HTTP

- [ ] `front-client nslookup gateway` succeeds?
- [ ] `front-client → gateway/whoami` returns JSON from `api`?
- [ ] `back-client nslookup api` and `backend-api` succeed?
- [ ] `back-client → api:8000` succeeds?
- [ ] `back-client → gateway:80` succeeds?
- [ ] `front-client → api:8000` **fails** as expected?
- [ ] `front-client → backend-api:8000` **fails** as expected?
- [ ] Matched IPs/Nginx upstream and request IDs in logs?
- [ ] After recreating `api`, service name still works without hardcoded IPs?

### 22.3. Understanding limits

- [ ] Distinguished service name, network alias, container hostname, container IP, and host port?
- [ ] Understands `127.0.0.1` inside each container differs from Docker host loopback?
- [ ] Understands `expose` is not a firewall and `ports` publishes to the host?
- [ ] Understands `internal` does not replace gateway security, auth, or daemon access control?
- [ ] Understands `depends_on service_healthy` only orders startup and does not cure later outages?
- [ ] Understands two bridge networks are **not a multi-host overlay**?
- [ ] Cleaned up only exact Compose resources without broad pruning?

## 23. Self-Test Questions and Exercises

**Question 1.** In this lab, which Docker network driver do `front` and `back` use? Is this a multi-host overlay?

**Question 2.** What are the four Compose services? Which service attaches to both networks?

**Question 3.** Why can `front-client` resolve `gateway` yet normally cannot resolve `api` via Docker service DNS?

**Question 4.** Which URL does `back-client` use to call the API directly?

**Question 5.** Which URL does `front-client` use to call the backend indirectly? Who opens the second HTTP connection?

**Question 6.** Why doesn't the backend `api` need `ports: "8000:8000"`?

**Question 7.** Is `EXPOSE 8000` or `expose: ["8000"]` a Docker firewall for port 8000?

**Question 8.** When calling Nginx from `front-client`, do you use `gateway:80` or `gateway:18088`? Why?

**Question 9.** Is `127.0.0.1` inside `front-client` the Docker host's loopback?

**Question 10.** Where is `backend-api` declared and which services can use it?

**Question 11.** What can happen if two services declare the same alias `backend-api` on one network?

**Question 12.** What does `internal: true` on `back` provide? Does it block `gateway` from calling `api`?

**Question 13.** Why shouldn't `internal: true` be treated as user authentication?

**Question 14.** Is `gateway` having two different IP addresses an error or normal behavior?

**Question 15.** Why can `api`'s IP change after `docker compose up --force-recreate api` while the name `api` still works?

**Question 16.** Is the container IP guaranteed to change on every recreation?

**Question 17.** Which nameserver address normally appears in `/etc/resolv.conf` inside containers on a user-defined network?

**Question 18.** Why doesn't Docker embedded DNS make `http://api:8000` automatically work in a host browser?

**Question 19.** Give two reasons `nslookup api` can succeed while HTTP `api:8000` still fails.

**Question 20.** `api` binds only `127.0.0.1:8000` inside the container. Why does `back-client` fail to connect?

**Question 21.** Why can the internal API healthcheck report healthy while Nginx returns 502?

**Question 22.** What does `depends_on: condition: service_healthy` solve, and what does it not solve?

**Question 23.** Why does Nginx need a DNS re-resolution mechanism when the API container is recreated?

**Question 24.** Which command checks whether `api` is truly connected to `back`? Which command checks a Docker network's `internal` flag?

**Question 25.** Should you use `docker compose exec` or `docker compose run` when testing from an already running `front-client` container?

**Question 26.** Why is the negative result from `front-client` to `api:8000` just as important as the positive result to `gateway`?

**Question 27.** If `front-client` suddenly reaches `api` directly after adding a Compose override file, what should you inspect?

**Question 28.** Does `docker compose config --quiet` prove containers can reach the Internet or the API?

**Question 29.** Why doesn't seeing `bridge`, `host`, and `none` in `docker network ls` mean the project created more than two networks?

**Question 30.** `docker compose port api 8000` may report no mapping. Is the API broken?

**Question 31.** Which two JSON API fields help verify that the process was recreated and that traffic passed through Nginx?

**Question 32.** Should you trust `X-Forwarded-For` as authenticated identity without a trusted-proxy policy?

**Question 33.** If Nginx loses the `back` network while `api` stays healthy and `back-client` reaches `api`, at which layer is the fault?

**Question 34.** Why does production still require authentication/authorization even when `api` sits solely on `back`?

**Question 35.** Does `docker compose down` delete the built `e2e008-api:lab` image by default? Should you use `docker system prune` to clean up the lab?

**Question 36.** If a user changes `name: e2e008-netlab` to another name, how do Docker network names and inspect commands change?

**Question 37.** `nginx/default.conf` was edited on the host yet Nginx still uses the old config. Explain.

**Question 38.** If Nginx logs `status=502 upstream_status=-`, can you conclude it is solely a DNS failure? What else should you check?

**Question 39.** Why doesn't creating two bridge networks on a single Docker Engine provide fault tolerance or multi-host scheduling?

**Question 40.** Design an evidence table simultaneously proving network count, membership, DNS scope, HTTP connectivity, API recreation, and cleanup.

### Guided answers

1. Both `front` and `back` use `bridge` on one Docker Engine, not a multi-host Swarm overlay.
2. `api`, `gateway`, `front-client`, and `back-client`; `gateway` joins both `front` and `back`.
3. `gateway` has an endpoint on `front`, whereas `api` only has an endpoint on `back`; Docker service DNS is scoped per network.
4. `http://api:8000` or `http://backend-api:8000` on `back`.
5. `http://gateway:80`; the Nginx gateway opens the second HTTP connection to `api:8000`.
6. Containers sharing `back` communicate via container ports without publishing to the host.
7. No. `EXPOSE`/`expose` documents ports; it is not an access-control firewall rule.
8. `gateway:80`; `18088` is the published **host** port.
9. No. Each container has its own network namespace/loopback unless configured otherwise.
10. Declared under `api.networks.back.aliases`; active for containers sharing the `back` network.
11. Docker DNS can return an ambiguous endpoint/app; avoid uncontrolled duplicate aliases.
12. Restricts external connectivity of `back`-only endpoints; `gateway` still reaches `api` internally over `back`.
13. It is a network attribute, not HTTP identity or authorization; `gateway`/proxies can still forward requests.
14. Normal. `gateway` has separate interfaces/IPs on `front` and `back`; DNS answers per caller scope.
15. The service name is a logical DNS endpoint; Docker updates it when the service container/network endpoint is recreated.
16. No. Docker IPAM may reuse the same IP, though container ID and process still change.
17. Typically `127.0.0.11` in the container namespace on user-defined networks.
18. The host does not automatically use containers' Docker embedded DNS; host tests go through the published loopback port.
19. API bound only to loopback, listener on wrong port, crashed app, firewall/network/health failure, or service not ready.
20. `gateway` and `back-client` connect to `api`'s endpoint IP on `back`, not `api`'s internal `127.0.0.1`.
21. An in-container healthcheck hits loopback inside `api`, which does not prove cross-namespace connectivity.
22. Delays `gateway` startup until `api` is healthy; does not handle later outages or live DNS reloads.
23. `api`'s IP can shift on recreation; a static cached upstream can go stale, needing re-resolution/retries/availability.
24. `docker network inspect e2e008-netlab_back` checks attached endpoints; `--format '{{.Internal}}'` checks the flag.
25. `exec` runs a command inside the running container; `run` creates a separate one-off container with a different lifecycle.
26. Positive tests prove the allowed path works; negative tests prove direct API access is absent per topology.
27. Inspect resolved `docker compose config` across all files, network memberships, aliases, DNS outputs, and proxy paths.
28. No. It checks only the Compose model, not runtime DNS/TCP/HTTP/egress.
29. Those are built-in Docker Engine networks without the Compose project label.
30. No. Not publishing a host port on `api` is by design; `back-client` calls container port 8000.
31. `instance_id` changes after recreate; `x_request_id` and `x_forwarded_for` help verify the Nginx proxy path.
32. No. Clients can spoof headers; a trusted-proxy/identity policy is required.
33. The fault is in `gateway`-`back` membership/service discovery or Nginx upstream, not the API listener given the evidence.
34. `gateway` is an application-layer bridge; network scope does not replace authorization, secret protection, route policies, or Docker API security.
35. It does not delete the image by default; never use broad prunes—clean only Compose resources and optionally the exact lab image.
36. Network names typically change to `<new-project>_front` and `<new-project>_back`; always pull actual names from `network ls`/project labels.
37. Editing a bind-mounted file does not force Nginx to auto-reload config; run syntax check then reload/recreate in authorized environments.
38. No. It could be DNS, network, upstream TCP, port, or process failure; check Nginx error logs, `nslookup`, direct API probes, and membership.
39. Bridge networks belong to a single Engine host and provide neither multi-host scheduling nor replicated storage.
40. Record `docker compose config`, `network ls/inspect`, positive/negative `nslookup/wget`, pre/post-recreate IDs, request IDs, and cleanup status.

## 24. Lab Summary in One Table

| Component | Access scope | Verification command | Expected result |
| --- | --- | --- | --- |
| `front` | `gateway`, `front-client` | `docker network inspect ..._front` | Only `front` endpoints |
| `back` | `gateway`, `api`, `back-client` | `docker network inspect ..._back` | Only `back` endpoints, `internal=true` |
| `gateway` | `front` and `back` | `docker inspect gateway ID` | Two network attachments |
| `api` | `back` only | `docker inspect api ID` | Single network attachment, internal port 8000 |
| `api` service DNS | `back` network | `back-client nslookup api` | Resolves to API endpoint |
| `backend-api` alias | `back` network | `back-client nslookup backend-api` | Resolves to API |
| `front-client → api` | No direct route in model | Negative `wget` | Expected FAIL |
| `front-client → gateway → api` | Allowed reverse proxy | `wget gateway/whoami` + logs | PASS, body from API |
| Host → gateway | Published loopback 18088 | `curl 127.0.0.1:18088` | PASS |
| Recreate API | Endpoint may change | `force-recreate`, repeat `nslookup` | ID changes, service DNS still works |

**Core answer to the prompt:** To create two networks and verify communication by service name, you must prove **network membership + service DNS + container port + application behavior**. An HTTP 200 response alone is **insufficient** if you do not know which networks source and target sit on and whether unintended direct paths exist.

## Official References

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default networks, service discovery, changing IPs on update, and service names.
- [Docker Docs — Compose file networks reference](https://docs.docker.com/reference/compose-file/networks/): `driver`, `internal`, `external`, `name`, network definitions.
- [Docker Docs — Compose file services reference](https://docs.docker.com/reference/compose-file/services/): `networks`, aliases, `ports`, `expose`, `depends_on`, and healthchecks.
- [Docker Docs — Docker Engine networking overview](https://docs.docker.com/engine/network/): container networks, published ports, DNS, and network drivers.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge networks and embedded DNS behavior.
- [Docker Docs — Networking driver overview](https://docs.docker.com/engine/network/drivers/): bridge, host, none, overlay, and usage scope.
- [Docker Docs — Docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): `Internal`, `Containers`, IPAM, and network endpoints.
- [Docker Docs — Docker network connect](https://docs.docker.com/reference/cli/docker/network/connect/): attaching endpoints, scoped aliases, and runtime effects.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): resolved model and validation.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): building/starting/recreating and service dependencies.
- [Docker Docs — Docker Compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): running diagnostics inside an existing service container.
- [Docker Docs — Docker Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off service containers, distinct from `exec` lifecycle.
- [Docker Docs — Docker Compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/): service/container states, ports, and health.
- [Docker Docs — Docker Compose port](https://docs.docker.com/reference/cli/docker/compose/port/): host mapping for a published service port.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): cleaning project containers/networks and volume scope.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): published ports, Docker firewall rules, and limiting exposure.
- [Nginx Docs — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, proxy headers, timeouts.
- [Nginx Docs — HTTP core resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver): DNS resolver config and caching in reverse proxies.
- [Python Docs — http.server](https://docs.python.org/3/library/http.server.html): standard-library HTTP server used in the demo.

**Conclusion:** This lab built **two isolated Docker Compose networks**: `front` holding the client and gateway, and `back` holding the API, backend client, and gateway; `gateway` holds two interfaces to reverse-proxy to `api:8000` via service DNS. The name `api` and alias `backend-api` are **network-scoped**, not host DNS; container IPs can shift on recreation, so avoid hardcoding them. A verified topology requires both **positive tests** (proxied gateway path and internal backend path succeed) and **negative tests** (`front` cannot reach `api` directly), backed by inspect/logs, post-recreate checks, and scoped cleanup. Finally, **network segmentation is a connectivity layer—it does not replace authentication, authorization, TLS, Docker daemon security, or backups**.
