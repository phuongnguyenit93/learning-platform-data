# Distinguishing Container Application Ports from Host Published Ports

## 1. One Application, Two Port Numbers — Why?

Suppose an HTTP application runs **inside a container** and listens on port `80`. A user opens a browser on the development machine at `http://127.0.0.1:8080` to access the application. Both numbers `80` and `8080` relate to the same request, but they serve different roles:

- **Container port:** the port on which the **application process actually listens** inside the container's network namespace, for example `80/tcp`.
- **Host published port:** the port that Docker Engine sets up on the **host running Docker** to forward traffic from outside the container network to the application port, for example `8080/tcp`.
- **Port mapping/publishing:** the relationship between a host address/port and a container port, declared via `ports` in a Docker Compose service.

In the **Ports and Access** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson helps you read port mappings accurately, decide when to publish, verify access paths from the host and between services, and troubleshoot connection errors in development/integration-testing stacks with networks, volumes, environment variables, healthchecks, and secrets.

Minimal example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Read from left to right: **host address `127.0.0.1`, host port `8080` → TCP port `80` of container `web`**. When talking to Nginx over the **internal Compose network**, another container typically calls `http://web:80`, **not** `http://web:8080`.

> **Rule to remember:** the process inside the container does not “listen on port 8080” just because the user accesses port 8080 on the host. Port 8080 is the entry point published by Docker, while the application still listens on port 80.

## 2. Path of a Connection

```mermaid
flowchart LR
    Browser["Browser/curl on host<br/>127.0.0.1:8080"]
    Host["Docker host:8080<br/>port publishing"]
    Web["Container web<br/>Nginx listening :80"]
    Probe["Container probe<br/>HTTP client"]
    Cache["Container cache<br/>Redis listening :6379"]
    Browser -->|"TCP to host port"| Host
    Host -->|"Forward to container port 80"| Web
    Probe -->|"http://web:80 on network"| Web
    Probe -->|"cache:6379 on network"| Cache
```

There are **two independent addressing paths**:

1. **From the host/outside the Compose network:** the client connects to `HOST_IP:HOST_PORT`, such as `127.0.0.1:8080`. Docker's publishing mechanism forwards to `web:80`.
2. **Between services on the same Docker network:** the client connects directly to the **service name and container port**, such as `web:80` or `cache:6379`. This path normally **does not require `ports`**.

All examples assume Docker Compose uses the default bridge network or a user-defined bridge and Docker Engine is operating normally. Special network drivers, firewalls, and routing policies can change reachability.

### Quick Comparison Table

| Characteristic | Container port | Host published port |
|---|---|---|
| Belongs to | The process and network namespace of the container | A network interface address on the machine running Docker Engine |
| Examples | Nginx `80/tcp`; PostgreSQL `5432/tcp` | `8080/tcp`, `15432/tcp` |
| Who usually uses it? | Other services in the same Docker network | Browsers, tools on the host, or external clients when permitted |
| Must `ports` be declared? | No; the application can still listen | Yes, in the standard bridge model if you want Docker to publish it |
| Does it change the app port? | Determined by application configuration | No, it only creates a mapping to the application port |
| Can they use the same number? | Yes | Yes; for example `"80:80"` |
| Can they use different numbers? | Yes | Yes; for example `"8080:80"` |
| Conflict scope | Within the respective network namespace | On the same host/IP/protocol; Compose projects can compete for ports |

A host port can be any number allowed by system permissions and configuration, as long as it does not conflict with another port on the same address/protocol. The host port **does not need** to match the container port.

## 3. How to Declare `ports` in `compose.yaml`

### 3.1. Short Syntax: `HOST_PORT:CONTAINER_PORT`

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
```

Meaning:

- `80`: TCP port Nginx listens on inside the container.
- `8080`: published host port.
- Omitting the host IP usually means publishing on the **interfaces configured by Docker by default**, often including `0.0.0.0`; IPv6 behavior depends on the host and Docker networking.
- Omitting the protocol defaults to **TCP**.

To restrict to host loopback for local practice:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

The `127.0.0.1` address at the start of the mapping is the **bind IP on the Docker host**, not the IP that Nginx must listen on **inside the container**.

A form declaring only the container port:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "80"
```

With this form, Docker can automatically choose an **available host port** to publish to container port 80. In that case, do not assume the host port will be 80 or 8080; check with `docker compose port web 80` or `docker compose ps` after starting.

### 3.2. Long Syntax to Clearly Separate Each Attribute

Equivalent to loopback mapping `127.0.0.1:8080:80/tcp`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

| Field | Role |
|---|---|
| `target` | Target port **inside the container**. |
| `published` | Port that the host **publishes**. |
| `host_ip` | Host IP address to bind the published port to. |
| `protocol` | `tcp` or `udp` depending on how the application communicates. |

The long form is useful when there are many ports or when learners want to avoid misreading the positional numbers. `published` is written as a string to prevent YAML type inference and to match the Compose Specification syntax.

### 3.3. TCP and UDP Are Two Different Socket Types

```yaml
services:
  dns:
    image: your-dns-image:approved
    ports:
      - "127.0.0.1:1053:53/udp"
      - "127.0.0.1:1053:53/tcp"
```

This is an **illustrative example**: the image `your-dns-image:approved` must be provided and the application must actually listen on both TCP and UDP on port 53. DNS can use both protocols; a TCP mapping **does not automatically publish UDP**, and vice versa.

When diagnosing conflicts, compare the full **host IP + host port + protocol**, not just the port number.

### 3.4. Port Interpolation by Environment

In development or CI, you may want to change the host port per instance:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_HOST_PORT:-8080}:80"
```

The `WEB_HOST_PORT` value supplied via the shell or an environment file is used for **Compose interpolation**. For example, `WEB_HOST_PORT=8081` changes the **host port** to 8081, while Nginx inside the container still listens on **port 80**.

Do not write:

```yaml
ports:
  - "127.0.0.1:8080:${WEB_HOST_PORT:-8080}"
```

if the goal is only to change the host port. That instead changes the **target container port**, potentially pointing to a port the application is not listening on.

## 4. `ports`, `expose`, and Dockerfile `EXPOSE` Are Different

The following three declarations look similar, but they are **not equivalent**.

### 4.1. `ports`: Publish from the Docker Host to the Container

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Docker Engine creates an entry path from host loopback port 8080 to container port 80. This is required when a browser or tool on the host wants to access a service in a bridge network without using another special access mechanism.

### 4.2. `expose`: Describe Internal Ports, Do Not Publish to the Host

```yaml
services:
  api:
    image: your-api-image:dev
    expose:
      - "8000"
```

`expose` only indicates which ports a service can provide on the container network; it **does not create a host port mapping**. In fact, another service on the same user-defined Docker network can reach an application port **without `expose`**, provided the application is listening on the appropriate address and network policy allows it.

Therefore, `expose` is **not a firewall**, nor is it a security mechanism blocking other ports between containers on the same network.

### 4.3. `EXPOSE` in Dockerfile: Image Metadata

```dockerfile
FROM nginx:stable-alpine
EXPOSE 80
```

The `EXPOSE 80` instruction documents the intended port of the image and can be used by tools as metadata. It **does not automatically open a host port** when Compose runs the container. To allow host clients to connect, an appropriate `ports` mapping (or another environment-managed mechanism) is needed.

| Declaration | Where is it? | Automatically publishes a host port? |
|---|---|---|
| `ports: ["8080:80"]` | Compose service | **Yes**, when the container is created/run with this configuration. |
| `expose: ["80"]` | Compose service | **No**. |
| `EXPOSE 80` | Dockerfile/image metadata | **No**. |
| Application `listen(80)` | Process inside container | **No**; only creates a listening socket inside the network namespace. |

What must be verified is that the **application is actually listening**, not merely that `EXPOSE` or `expose` has been declared.

## 5. Two `127.0.0.1` Addresses Do Not Have the Same Meaning

This is a common reason why a port mapping looks right yet requests still fail.

### 5.1. Application Binding Inside the Container

An application can listen on:

- `0.0.0.0:8000` **inside the container**: accepts connections to port 8000 across the container's IPv4 interfaces, including the interface provided by the Docker network.
- `127.0.0.1:8000` **inside the container**: only accepts connections going to **that container's** loopback.

If the application only binds `127.0.0.1:8000` inside the container, a mapping `8080:8000` from the host normally **will not allow the application to receive requests** through the container's network interface. Docker port publishing forwards to the container's network address; it cannot turn a socket listening only on container loopback into one listening on the container interface.

Example Python HTTP server suited for a Compose bridge network:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8080:8000"
```

There are **two independent decisions** here:

1. `--bind 0.0.0.0`: the server accepts connections via the container interface.
2. `127.0.0.1:8080:8000`: Docker publishes only to the **host loopback** on port 8080.

### 5.2. Host Bind IP Determines Publishing Scope

| `ports` configuration | Access intent |
|---|---|
| `"127.0.0.1:8080:80"` | Restricted to the **Docker host** loopback, typically for local dev. |
| `"8080:80"` | Published on host interfaces per Docker's default; may be reachable from external networks if routing/firewall allow. |
| `"0.0.0.0:8080:80"` | Requests binding on all applicable IPv4 host addresses; access surface must be evaluated. |
| `"192.0.2.10:8080:80"` | Illustrates binding to a specific host IP; the IP must actually be available on the host. |

The address `192.0.2.10` is a documentation IP, **not a ready-to-use address** on a practice machine.

**Security note:** publishing a port on all interfaces can unintentionally expose an API/DB to untrusted networks if the host and firewall allow it. In dev environments, prefer loopback when access is only needed from the host machine. Loopback restriction still needs to be verified against your Engine version, Docker Desktop, routing, and network policy; do not rely on port binding as the sole access control layer.

## 6. Services Call Each Other by Service Name and Container Port

Docker Compose usually creates a **default network** for the project if networks are not explicitly declared. Services on the same network can resolve each other's names via Docker DNS, such as `web` and `cache`.

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  cache:
    image: redis:7.4-alpine
```

Both services on the same default network can communicate via service name and **actual container port**:

- From another container to Nginx: `http://web:80`.
- From another container to Redis: `cache:6379`.
- From the host to Nginx: `http://127.0.0.1:8080`.
- From the host to Redis: **no port mapping** in this example; `localhost:6379` on the host does not automatically point to the Redis container.

### 6.1. `localhost` Inside a Container Is That Container Itself

If an `api` container is configured with:

```yaml
services:
  api:
    image: your-api-image:dev
    environment:
      DB_HOST: localhost
      DB_PORT: "5432"
```

then `localhost:5432` points to the **network namespace of the `api` container**, not the PostgreSQL container next to it. If the database is in service `db` on the same network, you typically need:

```yaml
environment:
  DB_HOST: db
  DB_PORT: "5432"
```

The `DB_PORT` in the application configuration must be the **port inside the database container**. Even if the operator publishes the database to the host at `15432:5432`, an API on the same network should still call `db:5432`, not `db:15432`.

### 6.2. Same Project Does Not Guarantee Same Network

```yaml
services:
  public_web:
    image: nginx:stable-alpine
    networks:
      - frontend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Two containers on two separate networks will **not automatically see each other by service name**. For `public_web` to connect to the database, a shared network or an appropriate gateway architecture is required. Sharing a Compose project does not bypass Docker network connectivity boundaries.

For this reason, not publishing database ports—combined with separate networks and proper authorization—is usually safer than letting every service reach the database via the host.

## 7. Hands-on Lab: Nginx, Redis, and a Probe Container

This lab illustrates **both access paths in the same stack** without writing application code:

- Nginx listens on **80 inside the container**; Docker publishes **8080 on host loopback**.
- Redis listens on **6379 inside the container**; **not published** to the host.
- `probe` runs Python on the same Docker network to call `web:80` and directly test connectivity to `cache:6379`.
- Redis uses a named volume and healthcheck to practice a stack with persistent data and basic readiness.

### 7.1. Create `compose.yaml`

In a dedicated practice directory (for example `ports-lab`), create:

```yaml
name: ports-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_HOST_PORT:-8080}:80"
    networks:
      - appnet

  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - appnet
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_started
      cache:
        condition: service_healthy

networks:
  appnet: {}

volumes:
  cache_data: {}
```

Read carefully:

| Component | Internal port | Host port published? | How to access |
|---|---|---|---|
| `web` | `80/tcp` | `127.0.0.1:8080` by default variable | Host: `http://127.0.0.1:8080`; probe: `http://web:80` |
| `cache` | `6379/tcp` | **No** | Probe: `cache:6379` |
| `probe` | No listening port needed | **No** | Use `docker compose exec probe ...` to run client commands |

`appnet` is a project user-defined bridge network; Docker DNS lets `probe` resolve `web` and `cache`. `cache_data` retains Redis data when containers are recreated. `depends_on` makes `probe` wait for Redis to be healthy at startup, but **does not guarantee Redis remains healthy afterward**; real applications still need retries/timeouts.

The Redis server command in the example uses append-only mode to illustrate data persistence; this is not a complete production backup or durability setup. No secret is needed for this lab because Redis authentication is not configured and the lab network is intended only for practice on a development host. **Do not publish Redis externally** or use this configuration as an unprotected production service.

### 7.2. Verify the Configuration and Target Engine

From inside the `ports-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps
```

`docker compose config --quiet` validates the Compose model before creating containers; it does not confirm that ports are free or that servers are listening. `docker compose up -d` is what asks Docker Engine to create networks, volumes, containers, and publish ports.

To inspect Nginx's port mapping after startup:

```bash
docker compose port web 80
```

Expected output under the default configuration looks like:

```text
127.0.0.1:8080
```

This is the **host address/port**, not the port Nginx binds inside the container. You can also run `docker compose ps` to check the ports column; display formatting depends on the Compose version.

### 7.3. Access from the Docker Host Machine

On the machine running the **local Docker Engine**:

```bash
curl -I http://127.0.0.1:8080/
```

Expected output includes `HTTP/1.1 200 OK` or an equivalent successful HTTP response for the default Nginx page.

If using Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`; use instead:

```powershell
(Invoke-WebRequest -Method Head -Uri 'http://127.0.0.1:8080/').StatusCode
```

Even though accessed from the host on `8080`, inside the container Nginx still listens on `80`.

### 7.4. Access from Another Container Without Going Through the Host Port

Run a Python HTTP client inside the `probe` service:

```bash
docker compose exec probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:80/', timeout=5).status)"
```

Expected output:

```text
200
```

The command uses **`web:80`** because `probe` and `web` share the `appnet` network. If you try `http://web:8080`, you are asking whether Nginx is listening on **8080 inside the container**; the default example app has no such socket, so it will fail.

Check TCP reachability to Redis:

```bash
docker compose exec probe python -c "import socket; socket.create_connection(('cache', 6379), timeout=3).close(); print('redis port reachable')"
```

Expected output:

```text
redis port reachable
```

Redis does not need `ports: ["6379:6379"]`; `probe` connects over the internal network to `cache:6379`. The command only verifies a TCP connect, **not Redis application-level authentication/health**. Check that Redis responds:

```bash
docker compose exec cache redis-cli ping
```

Expected output:

```text
PONG
```

### 7.5. Proving `expose` Is Not a Prerequisite for Communication

In this example, neither `cache` nor `web` needed `expose` for `probe` to connect. They can communicate because:

1. The applications are actually listening on their container ports.
2. The containers share the `appnet` network.
3. Network/routing/firewalls do not block the connection.

You can add `expose: ["6379"]` to Redis to **document the internal port**, but doing so does not make Redis appear on host `localhost:6379`, nor does it “unlock” special access for `probe`.

### 7.6. Changing the Host Port Without Changing the Container Port

The Compose file uses:

```yaml
ports:
  - "127.0.0.1:${WEB_HOST_PORT:-8080}:80"
```

To select port 8081 on Bash/Zsh, run (when no other app is using the port):

```bash
WEB_HOST_PORT=8081 docker compose up -d
docker compose port web 80
```

If you want subsequent commands to stay consistent with the same configuration, export the variable in the shell:

```bash
export WEB_HOST_PORT=8081
docker compose up -d
docker compose port web 80
```

On PowerShell, set the environment variable for the terminal session:

```powershell
$env:WEB_HOST_PORT = "8081"
docker compose up -d
docker compose port web 80
```

The host port changes to `8081`, yet the **container port remains `80`**, and `probe` still calls `http://web:80`. Compose may recreate the `web` container when the mapping changes; avoid changing ports while real users are connected without planning for interruption.

In this example, use `docker compose up -d` to apply the model and verify again with `docker compose port web 80`. Do not infer ports from the project name or container name.

### 7.7. Cleaning Up the Lab With Data Awareness

Targeting the right Engine and project:

```bash
docker compose down
```

`down` normally stops and removes project-managed containers and networks while **preserving the named volume** `cache_data`. Only when you intentionally want to delete the lab data:

```bash
docker compose down -v
```

`down -v` can delete named volumes and the data inside them. **Do not use `-v` as a fix for port binding errors** on databases or volumes containing real data.

## 8. Remote Docker Engine: Which Machine Is the Host?

Suppose the CLI on your laptop controls a Docker Engine using context `staging`:

```bash
docker --context staging compose ps
docker --context staging compose port web 80
```

When configured to publish `"127.0.0.1:8080:80"`, `127.0.0.1` refers to the **loopback of the Docker host running the staging Engine**, **not** the loopback of the laptop where you type commands.

Therefore:

- On the laptop, opening `http://127.0.0.1:8080` may fail even while the container on staging is healthy.
- When bound to staging's loopback, remote users normally cannot connect directly to that host port.
- Accessing it from the laptop requires an authorized mechanism, such as an SSH tunnel or proxy/gateway, along with appropriate network/firewall policies.
- Do not blindly change it to `"0.0.0.0:8080:80"` just to “make it work,” as that can expose access more broadly than intended.

With Docker Desktop, the Engine may run inside a VM while Docker Desktop provides host port forwarding. Even so, the **conceptual model remains host port → container port**; the actual path depends on Desktop, the OS, and networking configuration.

## 9. Port Conflicts Across Multiple Compose Projects

Two different projects can each have a `web` service listening on `80` inside its container:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

If both run on the **same Docker Engine** and both try to bind `127.0.0.1:8080/tcp`, the second project usually fails with an error like:

```text
Bind for 127.0.0.1:8080 failed: port is already allocated
```

Different project names group containers, networks, and volumes separately, **they do not create separate host port spaces**.

How to handle this:

1. Use `docker compose ps` and `docker ps` to see which container holds the mapping; if needed, use host tools to identify the process holding the port.
2. If you want both instances running together, choose **different host ports**, such as 8080 and 8081, while keeping both container ports at 80.
3. Only stop/remove a container occupying a port after verifying it belongs to the right project and you are authorized to do so.
4. Never delete networks/volumes or run `down -v` to resolve a port conflict.

For parallel CI runs, use a separate project name per job, avoid publishing unnecessary ports, and rely on internal service DNS communication. If host access is strictly required, assign distinct host ports per job or use dynamic ports appropriately.

## 10. Diagnosing by Client and Server Location

An effective method is to **test sequentially from inside the container outward to the host**, rather than changing port configurations at the first sign of an error.

### 10.1. Diagnostic Workflow

```mermaid
flowchart TD
    A["Client cannot connect"]
    B{"Where is the client?"}
    C["Inside Docker network<br/>use service_name:container_port"]
    D["On host/external<br/>use HOST_IP:HOST_PORT"]
    E["Check server is listening<br/>with right bind address in container"]
    F["Check networks/DNS<br/>of the services"]
    G["Check ports mapping,<br/>host IP, port conflict"]
    H["Check firewall, context,<br/>remote host/routing"]
    I["Check logs, healthcheck,<br/>and application permissions"]
    A --> B
    B -->|"Container"| C --> E --> F --> I
    B -->|"Host/external"| D --> E --> G --> H --> I
```

Identifying the **client's location** is key. A request from the `api` container to `localhost:5432` is a different issue from a request from the laptop to `localhost:15432`.

### 10.2. Useful Inspection Commands

```bash
docker compose config --quiet
docker compose ps
docker compose port web 80
docker compose logs --tail=100 web
docker compose exec web sh -c 'wget -qO- http://127.0.0.1:80/ | head -n 3'
```

The last command assumes `nginx:stable-alpine` has BusyBox `sh`, `wget`, and `head`. With distroless images that lack a shell or tools, use another debugging mechanism rather than concluding the port is broken.

You can test from a container on the same network using the lab's `probe` command:

```bash
docker compose exec probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:80/', timeout=5).status)"
```

If `probe` can reach `web:80` but the host fails on `127.0.0.1:8080`, focus on **host port publishing/binding, Docker context, or host firewall**, rather than hastily modifying the server configuration.

### 10.3. Practical Troubleshooting Table

| Symptom | First hypothesis | Check / remediation |
|---|---|---|
| Host `localhost:8080` cannot connect | `ports` not declared or wrong host/container port mapping | `docker compose ps`, `docker compose port web 80`, inspect `ports`. |
| Inside container `web:8080` fails while `web:80` succeeds | Host port confused with container port | Use application port `80` when calling over Docker network. |
| `ports: "8080:8000"` is right yet app gets no requests | App only listens on `127.0.0.1:8000` inside container | Configure app to listen on container interface, usually `0.0.0.0:8000`. |
| Host port reports `address already in use` | Host port is already bound by another process/container | Choose a different host port or stop the right service after verifying. |
| Local host works, other machines cannot reach | Bound to `127.0.0.1`, or firewall/routing blocks | Clarify access needs; use proper gateway/firewall/bindings, do not expose indiscriminately. |
| CLI targets remote Engine, laptop `localhost:8080` fails | Host port is on the **remote Engine host** | Check context/`docker info`; use an authorized tunnel/gateway. |
| `api` cannot reach `db:5432` | Different networks, DB not listening/healthy, DNS, or auth | Check `networks`, `ps`, `logs db`, and application config. |
| `api` uses `localhost:5432` and gets connection refused | `localhost` refers to `api` container, not service `db` | Change to `db:5432` on the shared network. |
| Added `expose: ["6379"]` yet host still cannot reach Redis | `expose` does not publish a host port | Publish only if truly needed; usually keep Redis internal. |
| Container healthy yet HTTP returns 401/403 | Application auth/authorization logic | Port is working; move investigation to app/auth. |
| HTTP responds but from the wrong service | Host port bound to another container or reverse proxy | Cross-check `docker compose port`, mappings, and proxy routing. |

A passing healthcheck **does not prove clients outside the host can connect**: a healthcheck may only query container loopback, while port mappings/firewalls differ. Conversely, successful port publishing does not guarantee the business endpoint is healthy.

## 11. Advanced Details to Know

### 11.1. `docker compose run` Differs from `up` in Publishing Behavior

For a service with `ports: ["127.0.0.1:8080:80"]`:

```bash
docker compose up -d web
```

normally applies the port mapping in the service definition. However:

```bash
docker compose run --rm web nginx -v
```

creates a one-off container that **does not publish service ports by default**. When you genuinely want a one-off container to use the service's port mappings, you can pass:

```bash
docker compose run --rm --service-ports web
```

Note that host port 8080 must be free; if the long-running `web` service is already running and holding that port, the one-off container may hit a **port conflict**. Do not pass `--service-ports` when just running tests, migrations, or a shell that does not serve host clients.

### 11.2. `network_mode: host` Is a Special Case

A service using `network_mode: host` operates networking differently from a bridge network. In Compose configuration, **do not combine `network_mode: host` with `ports`**; that configuration is incompatible because host networking does not use bridge-style NAT/publishing and Compose may throw an error.

Host network mode reduces standard network namespace isolation, is platform-dependent, and risks direct socket conflicts on the host. Labs should use bridge networks as shown unless there is an explicit system requirement.

### 11.3. Prefer Service Names Over Container IPs

A container's internal IP can change after `up` recreates the service. Within a user-defined network, service names like `web` and `cache` are the stable identifiers in the Compose model. Avoid configuring an API to point to a manually fetched container IP unless there is a special requirement.

### 11.4. Do Not Open Database Ports Just Because an API Needs the DB

In an API + PostgreSQL application:

```yaml
services:
  api:
    image: your-api-image:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
    # No ports needed for the API to connect over the default network.

volumes:
  db_data: {}
```

This is an **illustrative structure** and will not run as-is if the API image does not exist and PostgreSQL initialization/secrets are not configured. The key point: the API connects to `db:5432` on the internal network without requiring the DB to publish `5432` to the host.

If DB administration from the dev machine is needed, consider temporarily publishing on loopback with proper access controls, or using an approved tunnel/admin tool. Do not expose the DB across all host interfaces by default.

## 12. Safe Deployment Checklist

Before running `docker compose up -d`:

1. **Identify process port:** which port and TCP/UDP protocol does the application actually listen on?
2. **Check container bind:** does the app listen on `0.0.0.0`/the appropriate interface or only container `127.0.0.1`?
3. **Classify clients:** do requests come from containers on the same network, the Docker host, a LAN, or the Internet?
4. **Publish only when needed:** service-to-service traffic can use DNS and container ports without host ports.
5. **If publishing, set `HOST_IP:HOST_PORT:CONTAINER_PORT` accurately** and avoid host port collisions across projects.
6. **Limit access scope:** dev should prefer loopback if only host-local access is needed; deployed environments need gateways, firewalls, and dedicated auth.
7. **Verify Engine/context:** `localhost` means different machines on a laptop vs. a remote Engine.
8. **Verify after deployment:** use `docker compose ps`, `docker compose port`, and HTTP clients from both the host and another container.
9. **Check healthchecks, networks, and secrets:** healthy status or DB permissions are separate layers from port publishing.
10. **Protect data:** never run `down -v` or delete named volumes to fix a port connection error.

## 13. Self-Check Exercises

**Q1.** Configuration:

```yaml
ports:
  - "127.0.0.1:9090:3000"
```

Which port does the application listen on inside the container? Which port does a browser on the Docker host access?

**Answer:** The container port is **3000/tcp**; the host port is **9090/tcp** on the Docker host's loopback address `127.0.0.1`.

**Q2.** Two services `api` and `db` share the default network. PostgreSQL listens on port 5432, but Compose declares no `ports` for `db`. Can `api` use `db:5432`?

**Answer:** **Yes**, provided PostgreSQL listens on an appropriate interface, both services share the network, and DB credentials/permissions are valid. `ports` is only required for publishing to the host or outside the network.

**Q3.** A container `web` has `ports: ["8080:80"]`. From container `probe` on the same network, calling `http://web:8080` fails, while `http://web:80` succeeds. Why?

**Answer:** `8080` is the **host port**, whereas Nginx listens on `80` **inside the container**. From a container on the same network, use `web:80`.

**Q4.** An application only listens on `127.0.0.1:8000` inside the container. Even with `"8080:8000"` published, the host cannot connect. Where should you fix it?

**Answer:** Fix the **application** configuration to listen on `0.0.0.0:8000` or the appropriate container interface, while keeping the host port mapping as needed. Host binding and container binding are two separate layers.

**Q5.** Can `expose: ["6379"]` be used to make Redis reachable from a browser on the host?

**Answer:** **No.** `expose` does not publish a host port, nor is it an internal firewall. When host access is genuinely needed, an appropriately secured port publishing mechanism is required.

**Q6.** Two Compose projects on the same Engine both publish `127.0.0.1:8080:80/tcp`. Can they run simultaneously?

**Answer:** Usually **no**, because the same host IP, host port, and protocol combination is already taken. Both projects can keep the same **container port 80** but need different host ports, such as 8080 and 8081.

**Q7.** A laptop uses `docker --context staging` to run Compose with `"127.0.0.1:8080:80"`. Why does opening `localhost:8080` on the laptop not show the web app?

**Answer:** `127.0.0.1` in the mapping belongs to the **staging Docker host**, not the laptop. You must connect through a valid network path, tunnel, or gateway to the target host.

**Q8.** When `docker compose port web 80` returns `127.0.0.1:8080`, does that prove Nginx is healthy?

**Answer:** **No.** The command only reflects the service container's published port mapping. Check `docker compose ps`, healthchecks, logs, and send a test HTTP request to verify the application.

---

## References

- [Docker Docs — Compose services: ports](https://docs.docker.com/reference/compose-file/services/#ports)
- [Docker Docs — Compose services: expose](https://docs.docker.com/reference/compose-file/services/#expose)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/)
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — Dockerfile EXPOSE](https://docs.docker.com/reference/dockerfile/#expose)

**Key takeaway:** the **container port** is where the application listens; the **host port** is the access point published by Docker on the host machine. `"127.0.0.1:8080:80"` means host `127.0.0.1:8080` forwards to container `80`. Containers on the same network normally call each other by **service name and container port**, without publishing ports. Designing both port layers cleanly, verifying the target Docker Engine, and opening only truly necessary ports makes Docker Compose stacks easier to operate, reproducible, and safer.
