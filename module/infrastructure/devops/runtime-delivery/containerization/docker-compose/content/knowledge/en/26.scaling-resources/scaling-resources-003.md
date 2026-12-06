# Scaling and Resources

## Handling Fixed Host Ports Across Multiple Replicas

Docker Compose can create multiple containers from one service using **docker compose up --scale api=3**. Each API replica has its own network namespace and IP address, so all three can simultaneously open **port 8000 inside the container**. The problem arises when every replica simultaneously requests to publish **the same fixed host port**, for example:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

When scaled to three, each replica attempts to bind **127.0.0.1:8080/TCP on the same host machine**. A standard binding on the same host IP, protocol, and port number cannot be granted by Docker to multiple independent containers. Typical outcomes are **port is already allocated**, **address already in use**, or an equivalent error. One replica may already start before the next container fails.

**Primary solution:** Keep API replicas listening only on **internal port 8000** on the Docker network and create **a single gateway/reverse proxy** that publishes a stable host port, such as **127.0.0.1:8080**. The gateway connects to the **api** service name and selects backend replicas. When scaling from one to three or five API replicas, the host port remains managed by that **single gateway**.

This lesson belongs to the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches declaring and operating multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, persistent data, and troubleshooting; examples target reproducible development or integration-testing environments. This topic specifically addresses **host port conflicts when scaling**, while connecting to DNS, load balancing, resource usage, and application state.

### 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish **container port**, **published host port**, **host IP**, **TCP/UDP**, and service DNS names.
2. Explain why multiple API replicas can use the same container port but cannot hold the same fixed host port simultaneously.
3. Use **docker compose config** to detect conflicting host mappings before running.
4. Reproduce in a controlled manner the failure when **--scale api=3** runs on a service with fixed **ports: 8090:8000**.
5. Design a single **Nginx gateway** publishing **8080**, while API replicas declare no `ports`.
6. Scale the API from 1 to 3 and 5 replicas, then inspect container counts and response hostnames.
7. Use Docker service DNS and understand why container IPs must not be hard-coded.
8. Distinguish DNS/service discovery from request distribution and mechanisms for excluding failing backends.
9. Use **dynamic** published host ports when debugging individual replicas and query them with **docker compose port --index**.
10. Avoid fixed **container_name**, **network_mode: host**, and confusing **expose** with **ports**.
11. Recognize the impact of scaling on CPU/RAM, database connections, session state, and volumes.
12. Clean up the lab project safely without deleting persistent data.

### 2. Two network address domains: container and host

Suppose the HTTP application inside the API container listens on:

~~~python
server = ThreadingHTTPServer(("0.0.0.0", 8000), handler)
~~~

Because each container typically has its own network namespace, you can picture:

~~~text
Container api-1: 172.x.x.2:8000/TCP
Container api-2: 172.x.x.3:8000/TCP
Container api-3: 172.x.x.4:8000/TCP
~~~

These IPs are illustrative only, not fixed addresses or values to configure. On the same Docker network, another container can call **api:8000** to reach the API via service DNS.

When Compose declares:

~~~yaml
ports:
  - "127.0.0.1:8080:8000"
~~~

it requests an access path from the **host**:

~~~text
Host client
    → 127.0.0.1:8080/TCP
    → one API container:8000/TCP
~~~

Each replica can own port 8000 in its own namespace; however, if all of them try to claim **127.0.0.1:8080/TCP** on the host, they collide.

| Concept | Example | Scope |
|---|---|---|
| **Container port** | 8000/TCP | Each API container's network namespace |
| **Container IP** | 172.x.x.y | Docker network; may change on recreate |
| **Service DNS name** | api | Name resolved on the Compose network |
| **Published host port** | 8080/TCP | Port allocated on the host machine |
| **Host bind address** | 127.0.0.1 | Host interface permitted to receive traffic |
| **Gateway container port** | 80/TCP | Port Nginx listens on inside the gateway |
| **Gateway host mapping** | 127.0.0.1:8080:80 | Fixed entry point for host clients |
| **Upstream** | api:8000 | Target service on the internal network |

**Host binding rule:** Duplication is evaluated by host IP, protocol, and port. A **0.0.0.0:8080** mapping typically claims the port across IPv4 interfaces, so it can conflict with **127.0.0.1:8080**. Do not assume changing 127.0.0.1 to 0.0.0.0 will fix scaling; doing so can also widen the exposure surface.

### 3. Three port configurations to distinguish

**No `ports` declared:**

~~~yaml
services:
  api:
    image: example/api:dev
~~~

The API can still listen on container port 8000 and be reached by services on the same network via **api:8000**. No fixed host port is reserved per replica.

**Only `expose` declared:**

~~~yaml
services:
  api:
    image: example/api:dev
    expose:
      - "8000"
~~~

The **expose** field documents internal ports and **does not create a published host port**. On a user-defined Compose network, services can still communicate even without `expose`, provided the application listens and the network allows it. Do not treat `expose` as a firewall.

**`ports` declared:**

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

This requests publishing a fixed host port, causing conflicts when applied identically across multiple API replicas.

**Note on EXPOSE in Dockerfile:** The **EXPOSE 8000** instruction is only metadata describing which port the image intends to use. It does not mean automatically publishing host port 8000. Therefore, multiple containers sharing a Dockerfile with EXPOSE 8000 is completely normal.

### 4. Why can a scale command fail partway through?

With:

~~~yaml
services:
  api:
    build: ./api
    ports:
      - "127.0.0.1:8090:8000"
~~~

and the command:

~~~bash
docker compose up -d --build --scale api=3
~~~

Compose needs to create three containers with the same port definition. Depending on ordering and version, the first container may bind 8090 successfully; the next container cannot acquire the same binding. The command exits with a non-zero exit code.

Example of a common error message:

~~~text
Error response from daemon:
Bind for 127.0.0.1:8090 failed: port is already allocated
~~~

The exact error string varies by Docker Engine, platform, and host state. **Do not assume every container was rolled back just because `up` failed.** Inspect with **docker compose ps -a** and clean up the test project explicitly.

This conflict **is not a Linux limit allowing only one process to open port 8000 across all network namespaces**. It is an allocation limit on **published ports on the same host** within Compose's Docker port-publishing model.

### 5. Resolution strategies

| Approach | Host port per API replica | Single stable URL? | Best suited for |
|---|---|---|---|
| API publishes no ports; test runner uses api:8000 | None | Internal via service name | Integration tests, workers, service-to-service |
| Single gateway publishes host port | API publishes none; gateway holds one port | **Yes**, at the gateway | Local/CI and ingress architectures |
| API publishes dynamic host ports | Docker assigns a different host port to each replica | **No** directly | Debugging individual replicas |
| Multiple separate services with different fixed host ports | One mapping per service | No single shared URL automatically | Demos with a small, fixed number of instances |
| External ingress/load balancer outside the Docker host | Architecture-dependent | Possible | Multi-host production, HA, and advanced routing |

The approach used in the main lab is **one Nginx gateway + internal API replicas**. This strikes a good balance for learning Compose scaling: only the gateway holds a host port, while all API replicas stay uniformly configured.

**Do not simply change 8090 to 8091 in YAML and re-run scale.** Every replica still uses **the same 8091 mapping**, so the error will still occur. Change the publishing architecture, not just the number.

### 6. Diagram of a single entry point, multiple backends

~~~mermaid
flowchart LR
    C["Host client<br/>127.0.0.1:8080"] --> G["Nginx Gateway<br/>container :80"]
    G --> D["Docker DNS<br/>service api"]
    D --> A1["api replica 1<br/>:8000"]
    D --> A2["api replica 2<br/>:8000"]
    D --> A3["api replica 3<br/>:8000"]
    A1 --> H["Each replica has its own health"]
    A2 --> H
    A3 --> H
~~~

The gateway is **a separate container**. It publishes **127.0.0.1:8080:80**. Three API replicas listen on container port 8000 **without declaring `ports`**. The gateway discovers the API via Docker network DNS.

DNS returns service addresses that can change when scaling. However, **service discovery is not a guarantee of perfect load balancing**. The proxy needs to know how to choose backends, handle timeouts/dropped connections, and refresh DNS. For true HA, you must also avoid a single gateway becoming a single point of failure.

### 7. Lab structure

Create a standalone project:

~~~text
compose-scaling-ports-lab/
├── compose.yaml
├── compose.fixed.yaml
├── compose.ephemeral.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── nginx/
    └── default.conf
~~~

Three run modes:

- **Experiment A:** Base + **compose.fixed.yaml**, intentionally publishing host 8090 on every API replica to reproduce the error.
- **Experiment B/C:** **compose.yaml** only, gateway publishes 8080 and API scales 3 → 5 → 2.
- **Experiment D:** Base + **compose.ephemeral.yaml**, Docker assigns dynamic published host ports per replica for debugging.

Use distinct project names **ports-fixed**, **ports-scale**, and **ports-ephemeral** to keep results separated, noting that **distinct project names do not resolve host port conflicts** if multiple projects still publish the same host port. Therefore, run the lab steps **sequentially** and tear down the previous project before starting the next.

Prerequisites: running Docker Engine, Docker Compose v2 plugin, an editor, and network access to pull images initially. Host TCP **8080** and **8090** must be free. Run all commands below from **compose-scaling-ports-lab**.

Verify:

~~~bash
docker version
docker compose version
docker info
~~~

### 8. Write an API returning its hostname to distinguish replicas

Create **api/app.py**:

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


REPLICA = socket.gethostname()
STARTED = time.monotonic()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        if self.path == "/health":
            payload = {"status": "ok"}
        else:
            payload = {
                "service": "api",
                "replica": REPLICA,
                "pid": os.getpid(),
                "container_port": 8000,
                "uptime_seconds": round(time.monotonic() - STARTED, 1),
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(
        f"API listening 0.0.0.0:8000; replica={REPLICA}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Each API container gets a Docker-assigned hostname. **GET /** returns the **replica** field so you can see which backends handled requests. **GET /health** returns 200 as long as the HTTP server is serving.

This is a demo server, **not a production application**. It has no authentication and does not check Redis/a database; never expose it directly to the Internet. The hostname is only a runtime trace, not a durable business identifier, since containers can be recreated.

**Binding 0.0.0.0 is mandatory for this lab:** The gateway lives in a different container and must reach the API over the API container's network IP. If the server binds only **127.0.0.1:8000 inside `api`**, the localhost healthcheck may pass while the gateway fails to connect.

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Again: **EXPOSE 8000 does not publish a host port**, so this image can be used across multiple API replicas without host port contention.

### 9. Write the Nginx gateway with Docker DNS

Create **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker resolver on Compose's user-defined network.
    resolver 127.0.0.11 valid=3s ipv6=off;

    location / {
        # Force backend lookup via resolver instead of pinning IP at startup.
        set $backend api;
        proxy_pass http://$backend:8000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
~~~

How to read it:

1. **listen 80:** Nginx listens on port 80 inside the gateway container.
2. **resolver 127.0.0.11:** uses Docker's embedded DNS when running on a Compose-created network.
3. **set $backend api:** stable target service name in Compose.
4. **proxy_pass http://$backend:8000:** proxies HTTP to API container port 8000, not host port 8080.
5. **valid=3s:** requests a short DNS cache TTL in the demo. When scaling, the gateway may take a moment to see new addresses.
6. **proxy_connect_timeout/proxy_read_timeout:** prevents waiting too long on an unresponsive upstream.

This is one DNS-based reverse proxy setup for the lab. When Docker DNS returns multiple addresses, the gateway can use multiple resolved backends; however, **even request distribution across replicas is not guaranteed**. Caching, connections, DNS refresh timing, and upstream errors all affect results. For production, evaluate health-aware load balancing, proper retries, connection draining, TLS, and telemetry.

**Do not mount the Docker socket into Nginx in the lab.** If you use a reverse proxy with a Docker provider that auto-discovers containers, Docker socket access must be treated as a sensitive privilege, not a harmless setting.

### 10. Create the base compose.yaml

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      PYTHONUNBUFFERED: "1"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 5
      start_period: 5s

  gateway:
    image: nginx:1.27-alpine
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:80"
~~~

Explanation of design choices:

| Component | Role |
|---|---|
| **api.build** | One image reused across multiple API replicas |
| **No api.ports** | No host port contention among replicas |
| **api.healthcheck** | Each container checks its own HTTP localhost endpoint |
| **gateway.ports** | Only the gateway has fixed host mapping **8080** |
| **gateway.depends_on** | Compose waits for API to become healthy when starting the gateway per the dependency graph |
| **gateway.volumes** | Mounts the proxy configuration file read-only |
| **No container_name** | Allows Compose to name multiple API containers |
| **No shared writable volume on API** | Avoids introducing data synchronization issues into the lab |

The lesson uses **nginx:1.27-alpine** and **python:3.12-slim** as pullable examples. For environments requiring bit-by-bit reproducibility, pin image digests and use a managed update process. A tag can point to an updated image build later.

**Scope of depends_on:** The **service_healthy** mechanism enforces startup ordering, not a continuous controller that restarts the gateway whenever an API replica's health changes. If a backend is lost after startup, recovery strategies are needed at the proxy and application layers.

### 11. Override that intentionally causes a host port error

Create **compose.fixed.yaml**:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8090:8000"
~~~

This file does not change gateway 8080. It only adds published host port 8090 to **every API replica** when combined with the base file. Using 8090 separately shows that the failure comes from scaling the API, not from the gateway.

**Do not use this override outside the lab environment.** The broken configuration is kept in a clearly named file—not in **compose.override.yaml**—so it is not auto-loaded when running Compose without `-f`.

### 12. Dynamic host port override

Create **compose.ephemeral.yaml**:

~~~yaml
services:
  api:
    ports:
      - "8000"
~~~

The **"8000"** mapping form lets Docker allocate a **dynamic host port** to publish container port 8000, unlike the fixed **"8090:8000"** mapping.

Keep in mind:

- Each replica will need a different host port; Docker selects a free port during publishing.
- After a container is recreated, the host port may change.
- By default the host bind may be on a wildcard interface such as **0.0.0.0**, meaning multiple ports are opened beyond loopback. **Test only in a trusted lab** and verify with Docker CLI/firewall rules.
- Dynamic host ports do not provide a single URL for clients, so they do not replace a gateway.

### 13. Experiment A: run and observe the failure

From the lab directory, validate the merged configuration:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml config --quiet
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml config
~~~

In the effective output, the **api** service has host port mapping **8090**. The **config** command only evaluates configuration; it does not allocate ports or prove services can run.

Run the intentional conflict experiment:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml up -d --build --scale api=3
~~~

**Expected:** The command errors because multiple API replicas all demand **127.0.0.1:8090/TCP**. The message typically mentions **port already allocated** or **address already in use**. The command may create one replica before failing, so keep inspecting:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml ps -a
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml logs --tail=60 api gateway
~~~

The gateway may not have started because its dependency could not finish initializing. An API container might also still be running even though `up` failed. **Never assume everything was rolled back automatically**.

Clean up the error-test project:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml down
~~~

You do not need to delete volumes or prune the entire Docker host to fix a port error. The fix is **not publishing a fixed port on the service being scaled**.

### 14. Experiment B: run three API replicas behind the gateway

Use **compose.yaml only**, without the fixed override:

~~~bash
docker compose -p ports-scale -f compose.yaml config --quiet
docker compose -p ports-scale -f compose.yaml up -d --build --scale api=3
docker compose -p ports-scale -f compose.yaml ps -a
~~~

Expected after startup:

- Three containers of service **api** exist and can become **healthy**.
- One **gateway** container has published host port **127.0.0.1:8080**.
- API replicas **have no fixed published host ports**.
- API containers all use container port 8000.
- The gateway reaches the API via service DNS, not host IP/port 8080 as upstream.

List IDs of the API replicas:

~~~bash
docker compose -p ports-scale -f compose.yaml ps -q api
~~~

Expect three lines of IDs. If you see only one or two, inspect **ps -a**, logs, and the exit code of `up` instead of immediately concluding Docker does not support scaling.

Call the gateway:

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Example response for **GET /**:

~~~json
{
  "service": "api",
  "replica": "e8f3c9a1b2c3",
  "pid": 1,
  "container_port": 8000,
  "uptime_seconds": 20.5
}
~~~

Hostname and uptime are examples; actual output will differ. **replica** shows which backend handled the request, while the client only needs one stable URL **http://127.0.0.1:8080/**.

Call repeatedly with Bash or a POSIX-compatible shell:

~~~bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do
  curl -fsS http://127.0.0.1:8080/
  echo
done
~~~

On PowerShell:

~~~powershell
1..12 | ForEach-Object {
  (Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8080/).Content
}
~~~

**You may observe multiple different hostnames.** However, seeing all three hostnames within 12 requests is not guaranteed: DNS caching, backend selection, and connection behavior can affect results. **ps -q api** is the direct proof that Compose is managing the replica count, while requests through the gateway test routing.

### 15. Inspect individual replicas with exec --index

Once the service is scaled, you can target containers by index:

~~~bash
docker compose -p ports-scale -f compose.yaml exec --index 1 api python -c "import socket; print(socket.gethostname())"
docker compose -p ports-scale -f compose.yaml exec --index 2 api python -c "import socket; print(socket.gethostname())"
docker compose -p ports-scale -f compose.yaml exec --index 3 api python -c "import socket; print(socket.gethostname())"
~~~

Expect three different hostnames. Test HTTP inside the first replica:

~~~bash
docker compose -p ports-scale -f compose.yaml exec --index 1 api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/').read().decode())"
~~~

**127.0.0.1** in this command is the loopback of the **first API container**, not the host or gateway. If every replica listens on port 8000 cleanly, there is no container port contention.

Check Docker DNS for the service name from inside a container:

~~~bash
docker compose -p ports-scale -f compose.yaml exec --index 1 api python -c "import socket; print(sorted({entry[4][0] for entry in socket.getaddrinfo('api', 8000, type=socket.SOCK_STREAM)}))"
~~~

DNS can return multiple container IPs of replicas currently on the network. Those IPs are runtime addresses; never put them into YAML or test scripts as fixed identifiers since they change on scale/recreate.

### 16. Experiment C: scale up to five, down to two replicas

While project **ports-scale** is running three API replicas, scale up to five:

~~~bash
docker compose -p ports-scale -f compose.yaml up -d --scale api=5
docker compose -p ports-scale -f compose.yaml ps -a
docker compose -p ports-scale -f compose.yaml ps -q api
~~~

Expect five API containers and one gateway. Host port **8080 remains managed by the gateway**, unaffected by scaling the API.

Call the gateway again:

~~~bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do
  curl -fsS http://127.0.0.1:8080/
  echo
done
~~~

If Nginx is still caching old DNS records, some requests right after scaling may not reach new replicas yet. **Do not assume scaling failed from just a few requests**; check container count, health, and logs, then re-observe after the configured cache window.

Scale down to two API replicas:

~~~bash
docker compose -p ports-scale -f compose.yaml up -d --scale api=2
docker compose -p ports-scale -f compose.yaml ps -a
~~~

Compose removes excess replicas as requested. During the transition, the gateway may still hold a removed backend's address or active connections may break. A few requests may briefly return **502/504**. The lab lacks a full health-aware controller or connection draining; **zero downtime is not guaranteed by `--scale` alone**.

In real products, configure graceful shutdown, timeouts, conditional retries, DNS/upstream refresh, and readiness before accepting traffic. For data-writing POST requests, do not retry unconditionally unless the operation is idempotent.

### 17. Experiment D: each API replica receives a dynamic host port

First, stop project **ports-scale** to free host port 8080:

~~~bash
docker compose -p ports-scale -f compose.yaml down
~~~

Launch a new project with the dynamic host port override:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml config --quiet
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml up -d --build --scale api=3
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml ps -a
~~~

Here the gateway still holds 8080, while API replicas also receive individual **non-fixed** host ports. Query the port for each container:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml port --index 1 api 8000
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml port --index 2 api 8000
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml port --index 3 api 8000
~~~

Example output, for illustration only:

~~~text
0.0.0.0:49161
0.0.0.0:49162
0.0.0.0:49163
~~~

**Do not copy these literal numbers into configurations.** Host ports are allocated at runtime and can change when recreated. Where Docker shows **0.0.0.0**, the port may be exposed across multiple host interfaces; evaluate firewall and network policies.

To call the API replica with port **49161** directly per the example:

~~~bash
curl http://127.0.0.1:49161/
~~~

**Replace 49161 with the actual port returned by `docker compose port`.** This approach is useful for debugging individual containers, but if users need a single fixed address, a gateway is the proper solution.

Clean up the dynamic port test project:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml down
~~~

### 18. Why does a fixed container_name block scaling?

A configuration often seen in small projects:

~~~yaml
services:
  api:
    image: example/api:dev
    container_name: my-api
~~~

When scaling to three, Docker cannot create three containers all named **my-api**. Compose prohibits scaling a service beyond one container when a fixed **container_name** is specified.

Omit **container_name** on services intended to scale. Compose automatically manages container names by project/service/index, and other services should connect via **service DNS name `api`** instead of guessed container names.

**Do not hard-code replica indices in application code.** Replicas can be recreated, scaled down, or assigned new IP addresses. Business IDs, session keys, and locks must be managed by appropriate systems, never using the container hostname as a durable identifier.

### 19. Why is network_mode: host not the solution?

With the configuration:

~~~yaml
services:
  api:
    image: example/api:dev
    network_mode: host
~~~

on platforms supporting host networking, the application shares the host's network namespace. If three processes all try to listen on **0.0.0.0:8000/TCP on the same host**, port conflicts still occur unless special socket-sharing designs are used. Moreover, host networking alters network isolation and service DNS compared to the default Compose network.

**Do not switch to `network_mode: host` just to sidestep port publishing.** In this lab, a user-defined Docker network + gateway is the clean way to run multiple API replicas on the same container port.

### 20. Docker DNS does not automatically become a production load balancer

A service name **api** can resolve to multiple container addresses when multiple replicas exist. However:

- Clients may pick only the first address and keep a long-lived connection.
- Reverse proxies cache DNS and must re-resolve when replicas change.
- A recently dead backend may linger in cache.
- Docker health status **unhealthy** does not automatically make a proxy drop that backend.
- Connection pooling or keep-alive can skew request distribution.
- A restarting backend can cause transient request failures.
- Long-lived WebSocket or streaming connections need different strategies than short HTTP requests.
- Sticky sessions and server-side state require explicit design rather than relying on DNS round-robin.

The lab Nginx uses **resolver 127.0.0.11 valid=3s** to refresh DNS on a short cache TTL. This is basic service discovery practice, **not a guarantee of active health checking or zero-downtime during replica changes**. For real traffic, choose a proxy/ingress solution with proper backend health checks, retries, draining, metrics, and SLAs.

Some reverse proxies can discover Docker labels or container lifecycles via the Docker API. If you choose that approach, **do not mount the Docker socket by default**: Docker Engine access is highly privileged and must be restricted according to security policy.

### 21. Healthcheck and scaling are two separate mechanisms

Each replica can have its own health status, for example:

~~~text
api replica 1: running / healthy
api replica 2: running / unhealthy
api replica 3: running / healthy
gateway: running
~~~

Healthchecks run inside each container, so the same **127.0.0.1:8000/health** check can yield different results per replica. An unhealthy replica does not automatically trigger Docker to restart the container; Docker's restart policy primarily tracks the main process lifecycle. Meanwhile, the gateway may still route requests to a failing backend unless the proxy has an appropriate upstream ejection mechanism.

In **compose.yaml**, **depends_on: api: condition: service_healthy** waits for readiness when the gateway is created per Compose's supported mechanism. It **does not continuously reconfigure the gateway** whenever a replica's health changes after startup.

When an API uses a database/Redis, healthchecks should reflect meaningful readiness conditions while avoiding commands with side effects such as incrementing counters or writing to the database every few seconds. Applications still need timeouts, retry/backoff, and reconnection logic.

### 22. Host resources when increasing replica count

Scaling does not create physical CPU/RAM. Suppose one API replica consumes on average:

~~~text
CPU: 0.4 core
RAM: 180 MiB
Max database connections: 20
~~~

When running five replicas, hypothetical demand may be:

~~~text
CPU: ~2 cores
RAM: ~900 MiB
Potential DB connections: up to ~100
~~~

These are **illustrative numbers**, not lab benchmarks. If the database allows only 50 connections, the combined connection pools of five replicas can exceed that limit. If the host runs out of RAM, some replicas may be OOM-killed or slow down enough to fail healthchecks.

You can set resource limits on a service on supported Compose/Engine versions:

~~~yaml
services:
  api:
    image: example/api:dev
    cpus: "0.50"
    mem_limit: 256m
~~~

These values apply per container in supported environments, not as a cluster-wide total. With three replicas, the configured RAM limit for the API corresponds to **3 × 256 MiB** per-container ceiling, excluding the gateway/database, kernel, and overhead.

**docker compose up --scale api=3** in this lesson runs multiple containers in the active Docker environment; it is not an autoscaler or multi-host high-availability scheduler. When you need load balancing across multiple machines, automated scheduling/recovery, and HA, choose an appropriate platform.

### 23. State, sessions, and volumes when scaling

A purely stateless API generally scales more easily than an API keeping state inside the container. Considerations:

| Data/state | Risk with multiple replicas | Design approach |
|---|---|---|
| **In-RAM session** | Requests hitting another replica may lose login state | Shared session store or suitable token design |
| **In-container file uploads** | Replica B cannot see files just received by replica A | Object storage or consistent shared storage |
| **SQLite on a shared volume** | Concurrent writes/locking can fail | Database server suited for concurrency |
| **Cron jobs running in every API replica** | Jobs execute multiple times | Separate one-shot worker/scheduler, locking, or leader election |
| **Local in-memory cache** | Replicas return inconsistent data | Cache invalidation or external cache |
| **Database pool** | Total connections multiply by replica count | Cap pool sizes, capacity plan, and monitor |
| **Startup migrations per replica** | Multiple processes run schema migrations concurrently | Dedicated migration job with ordering/locks |
| **Shared named volume** | Concurrent writes, permissions, and corruption risk | Evaluate filesystem/app semantics and backups |

**A named volume is not an application synchronization mechanism.** If all API replicas mount the same writable volume, data may be shared on the host yet still suffer race conditions; if each replica has separate storage, data can become fragmented. Do not assume adding volumes to Compose automatically solves session consistency.

**Never run `docker compose down -v` to fix scaling or port-allocated errors.** That command can delete named volumes containing PostgreSQL/Redis data. Fix host bindings and service topology first; preserve source data.

### 24. Common errors and fixes

| Symptom | Possible cause | Check/fix |
|---|---|---|
| **port is already allocated** when scaling | `api.ports` keeps a fixed host port on every replica | Remove `ports` from `api`; publish only on the gateway or use dynamic host ports |
| 8080 already in use before scaling | Another process/container holds the host port | Check host processes and other Docker projects publishing that port |
| **Cannot scale... container_name** | Fixed container name | Remove `container_name`; use service DNS |
| Nginx returns 502/504 | API not ready, stale backend IP, wrong bind, or timeout | Check gateway/api logs, health, and DNS resolver |
| API localhost health 200 yet gateway fails | API binds 127.0.0.1 inside container | Bind 0.0.0.0:8000 |
| Nginx reports **no resolver defined** | Config uses variables in `proxy_pass` without a valid resolver | Check `resolver 127.0.0.11` and network |
| Gateway always returns one replica | DNS cache, connection reuse, backend selection algorithm | Check `ps -q api`, health, and multiple requests |
| Scaled to 5 replicas but routing does not change immediately | Gateway caches DNS briefly | Wait for refresh interval, check logs and proxy config |
| Scale-down causes brief 502 errors | Proxy holds stale IP or active requests are severed | Graceful shutdown, draining, safe retries |
| No host port seen on `api` with base file | API intentionally does not publish | Call via gateway or Docker network |
| Dynamic host ports change | Docker reassigns them on container recreate | Re-query `docker compose port --index` |
| Two Compose projects both use gateway 8080 | Project names do not isolate host bindings | Do not run both on the same host port concurrently; change port or skip publishing |
| API replicas OOM when scaled | Insufficient host resources or `mem_limit` | Check logs, inspect `OOMKilled`, reduce replicas/optimize |
| DB exhausts connection pool | Each replica opens many connections | Calculate total connections, limit pools |
| Login/sessions drop randomly | State kept in per-replica RAM | Shared session storage |
| Uploads appear only on some requests | Files exist only inside a specific replica | Appropriate consistent storage |
| Unhealthy status yet container keeps running | Healthcheck does not automatically trigger restart | Diagnose root cause and recovery strategy |
| `down -v` causes data loss | Wrong project cleanup or deleted volumes | Never delete volumes to fix ports; back up before destructive operations |

Debugging workflow:

1. **Verify the right project and file set:** avoid accidentally merging `compose.fixed.yaml`.
2. **Run `config --quiet`/`config`:** check whether `api` has fixed host `ports`.
3. **Check `container_name` and `network_mode`:** verify nothing blocks scaling.
4. **Run `up --scale` and check the exit code:** do not look at just one log line.
5. **Run `ps -a` and `ps -q api`:** check actual replica count and health status.
6. **Test each replica with `exec --index`:** separate app bugs from gateway bugs.
7. **Call the gateway at 127.0.0.1:8080:** observe responses and backend hostnames.
8. **Check Nginx resolver/logs** when replica counts are right yet the gateway does not route.
9. **Evaluate CPU/RAM, DB pools, state, and volumes** if failures happen only under load.
10. **Clean up the right project** with `down`; leave unrelated volumes intact.

### 25. Questions and exercises

**Exercise 1 — Fixed host ports.** Why can three containers all listen on internal port 8000, whereas three containers cannot all publish `127.0.0.1:8080:8000`? Explain the scope of network namespaces and host bindings.

**Exercise 2 — Fixing Compose.** Given an `api` service with `ports: ["8080:8000"]`, write an alternative design where `api` does not publish ports and a `gateway` publishes a single port 8080. Explain what URL host clients use.

**Exercise 3 — EXPOSE and expose.** Distinguish Dockerfile `EXPOSE 8000`, Compose `expose: ["8000"]`, and `ports: ["8080:8000"]`. Which configuration actually creates a host binding?

**Exercise 4 — Verifying scale.** After running `up -d --scale api=3`, which command lists the IDs of the three API replicas? Why is a single HTTP 200 response through the gateway insufficient to prove all three containers are healthy?

**Exercise 5 — Multi-IP DNS.** From the first replica, call `getaddrinfo` for service name `api`. Why should the resulting IPs not be hard-coded into Nginx or the application?

**Exercise 6 — Load balancing.** Call the gateway 12 times and record the `replica` hostname. If one hostname appears more often, does that mean Compose scaling is broken? List factors affecting request distribution.

**Exercise 7 — Dynamic host ports.** Write the commands using `docker compose port --index` to look up the host ports of replicas 1, 2, and 3. Why should these ports not be saved statically in production client configs?

**Exercise 8 — Host IP and wildcard.** Why does changing `127.0.0.1:8080` to `0.0.0.0:8080` not solve three replicas claiming the same port? How does it also change exposure scope?

**Exercise 9 — `container_name`.** Service `api` has `container_name: my-api`. Predict what happens with `scale=3` and fix the configuration so Compose manages replica names.

**Exercise 10 — `network_mode: host`.** If three API processes all listen on `0.0.0.0:8000` under host networking on the same host, is the conflict avoided? Why should this not be the default solution?

**Exercise 11 — Scale-down.** When scaling down from 5 to 2 replicas, Nginx occasionally returns 502. Explain the roles of DNS caching, connection draining, healthchecks, and retries.

**Exercise 12 — Session state.** The API stores sessions in container RAM. When the gateway selects another backend, what error can users experience? Propose a stateless or external session store solution.

**Exercise 13 — Resources.** Each replica uses about 180 MiB RAM and opens up to 20 DB connections. What is the estimated/maximum consumption for five replicas? What limits should be measured in practice?

**Exercise 14 — CI isolation.** Two jobs with different project names both publish gateway 8080 on one host. Why does `port allocated` still happen? How can a test runner on the network operate without publishing a host port?

**Exercise 15 — Data.** A teammate wants to run `down -v` to fix a port-binding error. State why this is the wrong measure and the risk when the stack includes Redis/PostgreSQL volumes.

**Exercise 16 — Production assessment.** The lab has one Nginx gateway and multiple API replicas on a single Docker host. Why can you not claim high availability yet? List the missing pieces: multiple hosts, ingress HA, TLS, backend health, monitoring, auto-recovery, and data consistency.

### 26. End-of-lesson checklist

- [ ] I distinguish container ports from host published ports.
- [ ] I understand three replicas can all listen on 8000 across three network namespaces.
- [ ] I understand the same fixed host IP + TCP port cannot normally be published by multiple replicas.
- [ ] I do not confuse Dockerfile `EXPOSE`/Compose `expose` with `ports`.
- [ ] I know how to use `docker compose config` to inspect effective mappings.
- [ ] I reproduced the `port allocated` error in a controlled way using `compose.fixed.yaml`.
- [ ] I do not assume a failed `up` always removes all created containers.
- [ ] I removed `ports` from the `api` service being scaled.
- [ ] I configured a single gateway publishing `127.0.0.1:8080`.
- [ ] I understand Docker service name `api` and dynamic container IPs.
- [ ] I used `docker compose up --scale api=3` and `ps -q api`.
- [ ] I used `exec --index` to inspect individual replicas.
- [ ] I observed `replica` hostnames through Nginx and understand even distribution is not guaranteed.
- [ ] I understand DNS re-resolution, health, timeouts, and graceful shutdown when scaling.
- [ ] I know how to use `ports: ["8000"]` and `docker compose port --index` when dynamic published host ports are needed.
- [ ] I know dynamic host ports may bind on wildcard interfaces.
- [ ] I avoid fixed `container_name` on services that need scaling.
- [ ] I do not use `network_mode: host` as a workaround for host-port conflicts.
- [ ] I understand scaling increases CPU/RAM and can multiply total DB connections.
- [ ] I do not treat in-replica sessions, files, and caches as automatically shared state.
- [ ] I understand a single gateway on one host is not multi-host HA.
- [ ] I do not use `down -v` to fix port conflicts.

### 27. Wrap-up and cleanup

Clean up the base project if running:

~~~bash
docker compose -p ports-scale -f compose.yaml down
~~~

Clean up the dynamic host ports project:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml down
~~~

Clean up the fixed-port failure reproduction project:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml down
~~~

Run these commands only for the corresponding lab projects. **`down` does not delete named volumes by default**, so when the lab is extended with Redis or PostgreSQL, data is not deleted merely because you finish the port exercise. If a host port remains occupied, inspect other processes/containers on the host; do not run `prune` or `down -v` without confirming which resources should be deleted.

**Expected outcome:** You have reproduced the **fixed host port conflict when scaling multiple replicas**, explained the root cause at the host IP/protocol/port level, and resolved it with **non-published APIs + a single gateway holding a stable URL**. You know when to use **dynamic host ports** to debug individual replicas, how to verify DNS/routing/health, and the constraints around resources, state, availability, and persistent data when container counts change.
