# Connecting Containers Without Publishing Ports to the Host

## 1. Why Can Two Containers Communicate Without `-p`?

In multi-component applications, a web frontend calls an API, and the API calls a database or message broker. These connections occur **between containers**, and do not need to pass through a *published host port* on the Docker host.

Suppose two containers `web` and `api` sit on the same **user-defined bridge network**. If the API listens on TCP port `8080` on its network interface, `web` can call:

```text
http://api:8080/
```

Even when the `api` launch command **has no `-p`** and Compose **declares no `ports:`**. The name `api` is resolved by Docker DNS to the container's address on the shared network, and `8080` is **the port inside the target container**.

```mermaid
flowchart LR
    subgraph H["Single Docker Engine / host"]
      subgraph N["User-defined bridge: app-net"]
        W["Container web<br/>client"] -->|"http://api:8080"| A["Container api<br/>listen 0.0.0.0:8080"]
        A -->|"db:5432"| D["Container db<br/>listen 5432"]
      end
      P["Host port mapping"]
    end
    N -. "No -p needed for internal traffic" .-> P
```

**Distinguish three things:**

1. **The application listening on a port** — the program opens a socket inside the container's network namespace.
2. **Another container connecting to that port** — over a Docker network shared by both containers.
3. **Docker publishing the port to the host** — adding an entry path from the host or authorized clients to a host port via `-p`/`--publish`.

They are related, not synonymous. An internal port is not "closed" merely because it is unpublished; nor does it become public merely by appearing in a Dockerfile.

## 2. Internal Ports, Host Ports, and Bind Addresses

A TCP connection uses a **destination address and destination port**. With Docker bridges, understand:

| Concept | Example | Meaning |
|---|---|---|
| **Container port** | `8080` on API | Port the server opens inside the container's network namespace |
| **Container IP** | `172.19.0.3` (illustrative) | Container's address on a Docker network; can change |
| **Container/service name** | `api` | Internal DNS name supported on user-defined networks |
| **Host port** | `18080` | Port on the Docker host when port publishing **is used** |
| **Published mapping** | `127.0.0.1:18080:8080` | Host loopback port `18080` forwarding to container port `8080` |
| **Listener bind address** | `0.0.0.0:8080` | App accepts connections arriving on IPv4 interfaces of the container network namespace |

If two containers share a network, the client calls `http://api:8080` — **not `localhost:18080`, and not a host port**. Docker DNS and network routing deliver the request to the target container.

### 2.1. Why Must Servers Typically Bind `0.0.0.0`?

Consider a server inside a container:

```bash
# Accepts connections only from the container's own network namespace.
python -m http.server 8080 --bind 127.0.0.1

# Accepts IPv4 connections across the container's interfaces.
python -m http.server 8080 --bind 0.0.0.0
```

In the first mode, the server listens only on **the container's loopback**; another container on the same network normally cannot reach it via the server's network IP. In the second mode, the server accepts connections arriving at the container's bridge IP if the network and access policies allow.

`0.0.0.0` in the server command is a **bind address**, not a target URL for clients to call. Other containers call `api` or the appropriate IP, never sending requests to `0.0.0.0`.

With IPv6, applications may also use different listeners and bindings, such as `::`; dual-stack behavior depends on the application, kernel, and Docker network configuration. Examples in this lesson focus on IPv4 to keep concerns separate.

### 2.2. `localhost` Always Depends on Where the Process Runs

`localhost` or `127.0.0.1` inside container A points to **container A**, not container B. `localhost` on a Linux host points to the host; `localhost` on a developer machine using a remote Docker context points to the developer machine, not the remote server.

Therefore:

```text
Inside frontend container:
  http://localhost:8080  -> frontend container itself
  http://api:8080        -> api container/service on shared Docker network

On host:
  http://127.0.0.1:18080 -> api container ONLY IF this host port was published
```

Never change `api` to `localhost` simply because two containers run on the same host machine.

## 3. User-Defined Bridge: Shared Network and Internal Docker DNS

On a standard Linux Docker Engine, containers created without a network flag attach to the default `bridge` network. For clean **name resolution** and isolated management, best practice is to create a **user-defined bridge network**.

```bash
docker network create --driver bridge app-net
docker network ls
docker network inspect app-net
```

When containers join `app-net`:

- Each container receives an IP and route on that network per Engine settings.
- Docker provides **internal DNS**, allowing lookups by container name or network alias instead of relying on fixed IPs.
- Containers can communicate over the ports their target programs listen on; **there is no need to publish** ports for same-network containers to call each other.
- One container can join **multiple Docker networks** to reach different groups of services.

### 3.1. Default Bridge and User-Defined Bridge Are Not Equivalent

| Feature | Default `bridge` | User-defined `bridge` |
|---|---|---|
| Network creation | Usually pre-created by Engine | `docker network create ...` |
| Automatic DNS by container name | Lacks automatic name discovery like user-defined bridge; legacy approach relied on links | Includes Docker embedded DNS for names/aliases |
| Grouping/managing apps | Unrelated containers may share the default bridge | Easy isolation by project/service |
| Attaching containers at runtime | Determined by selected network mode | Supports attach/detach via `docker network connect/disconnect` |
| Need `-p` for two containers to talk? | Sharing a bridge does not require publishing, though name/IP discovery is harder | **No**; use names and container ports |

This lesson focuses on **container → container** flows. When service-name resolution is needed, prefer a user-defined bridge or Compose's project default network. Legacy `--link` is not recommended for new deployments.

### 3.2. Scope of Network Names

The name `api` is resolved by Docker DNS only when the client is on a **network that `api` belongs to**, or via a suitable network alias. Two containers on two separate networks do not automatically discover and call each other simply because they share a host.

Internal addresses shown by `docker network inspect` can change when containers are recreated. Consequently, hostnames/service names form a **far better connection contract** than hardcoding `172.x.x.x`.

## 4. Self-Contained Lab: HTTP Between Two Containers Without Publishing Ports

This example uses `python:3.13-alpine` as the HTTP server and `alpine:3.20` as the client. No Dockerfile, source repo, or extra libraries are needed. A working Docker CLI/Engine and ability to pull base images if uncached are required.

**Before starting:** use only new lab resources named `private-net-lab` and `private-api-lab`. If those names already exist, check ownership and pick different names; never stop or delete a running app just to free a name.

### 4.1. Step 1 — Create a Dedicated Network

```bash
docker network create --driver bridge private-net-lab
docker network inspect private-net-lab
```

Examples use POSIX shell (Linux/macOS). For PowerShell, collapse multi-line commands onto one line or use PowerShell line continuation. All operations target the **Docker Engine selected by your current Docker context**.

### 4.2. Step 2 — Run the API Server Without `-p`

```bash
docker run -d \
  --name private-api-lab \
  --network private-net-lab \
  python:3.13-alpine \
  sh -c 'mkdir -p /site && printf "private-api-ok\n" > /site/index.html && exec python -m http.server 8080 --bind 0.0.0.0 --directory /site'
```

Notice the run command has **no `-p`, `--publish`, or `-P`**. The HTTP server still listens on port `8080` inside the container. `exec` replaces the shell with the Python process so Docker delivers stop signals cleanly to the main process.

Inspect status:

```bash
docker ps --filter name=private-api-lab
docker logs --tail 20 private-api-lab
docker port private-api-lab
```

Because no port is published, `docker port private-api-lab` normally **shows no host port mappings**. This proves only that Docker published no port—**not that the server failed to open socket 8080**.

### 4.3. Step 3 — Second Container Calls the API via Internal DNS

```bash
docker run --rm \
  --network private-net-lab \
  alpine:3.20 \
  wget -qO- http://private-api-lab:8080/
```

Expected output:

```text
private-api-ok
```

Here there are two network namespaces and two independent containers sharing `private-net-lab`. Docker DNS resolves `private-api-lab` to its network address, and BusyBox `wget` in Alpine connects directly to **container port 8080**.

**No step ever calls a host port.** A container can serve HTTP to another container without exposing any entry point on a published host port.

If the command runs before the server is ready, you may hit a temporary `connection refused`. Read `docker logs private-api-lab`, verify the server is listening, and retry; real systems should use healthchecks/readiness rather than relying on startup timing.

### 4.4. Step 4 — Prove Name Resolution Depends on Network Membership

Try a client **not attached to** `private-net-lab`:

```bash
docker run --rm --network bridge alpine:3.20 \
  wget -qO- http://private-api-lab:8080/
```

In a standard lab setup, this command fails because a container on the default bridge **has no Docker DNS entry for `private-api-lab` from the custom network**. A non-zero exit code is the expected result—do not try to "fix" it by publishing a host port.

If external DNS or special networking is configured, the message may differ. Draw conclusions only after checking network memberships and resolvers; **do not treat one specific exit code as universal across every host**.

### 4.5. Step 5 — Verify Configuration and Path

```bash
# View which networks the container belongs to and assigned IPs.
docker inspect private-api-lab \
  --format '{{json .NetworkSettings.Networks}}'

# View the network and attached containers.
docker network inspect private-net-lab

# Check whether Docker published any host ports.
docker inspect private-api-lab \
  --format '{{json .NetworkSettings.Ports}}'
```

`.NetworkSettings.Ports` may be empty or list unbound container ports depending on image and configuration; **never confuse an `8080/tcp` entry with a host mapping like `0.0.0.0:18080->8080/tcp`**. Look for whether `HostIp`/`HostPort` values are allocated.

To verify DNS resolution, inspect the resolver inside a container on the same network:

```bash
docker run --rm --network private-net-lab alpine:3.20 \
  cat /etc/resolv.conf
```

On user-defined networks, Docker typically provides embedded DNS at `127.0.0.11` inside containers. That is a **container-internal** resolver address, not the API's IP or a DNS IP to hardcode in application configs.

### 4.6. Step 6 — Clean Up Only the Lab

```bash
docker stop private-api-lab
docker rm private-api-lab
docker network rm private-net-lab
```

Remove only the resources you created during the lab. If another container still references the network, Docker refuses deletion; use `docker network inspect` to identify the owner rather than forcing removal.

## 5. How Do `EXPOSE`, `--expose`, `-p`, and `-P` Differ?

This is the single most common source of confusion around "not publishing ports."

| Syntax | Effect | Creates host port mapping? | Required for same-network containers to call each other? |
|---|---|---|---|
| `EXPOSE 8080` in Dockerfile | Metadata describing the port the app is expected to listen on | **No** | **No** |
| `docker run --expose 8080` | Adds exposed-port metadata to the container | **No** | **No** |
| `docker run -p 18080:8080` | Publishes container port 8080 via host port 18080 | **Yes** | **No** |
| `docker run -p 127.0.0.1:18080:8080` | Publishes via host IPv4 loopback per configured scope | **Yes** | **No** |
| `docker run -P` | Publishes exposed ports to Docker-selected host ports | **Yes** | **No** |
| `ports:` in Compose | Declares host port mappings | **Yes** | **No** |
| `expose:` in Compose | Declares container ports documented for services, not published to host | **No** | **No** |

Dockerfile example:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

Even if you **delete the `EXPOSE 8080` line**, the server can still run and be accessed by same-network containers on port 8080. Conversely, declaring `EXPOSE 8080` without running a listening process **creates no HTTP server**.

Some network-discovery or config-generation tools read `EXPOSE`/`expose` metadata as descriptive hints. Actual connectivity still depends on listening sockets, Docker networks, DNS, routing, and access policies.

## 6. Docker Compose: Internal Communication Without `ports:`

Docker Compose creates a default network for each project and provides DNS names matching **service names**. Two services can talk over internal names without publishing any ports to the host.

Example `compose.yaml`:

```yaml
services:
  api:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - 'mkdir -p /site; printf "compose-private-ok\n" > /site/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /site'
    # No ports:; expose: is optional too.

  client:
    image: alpine:3.20
    command: ["wget", "-qO-", "http://api:8080/"]
```

Run in the directory containing `compose.yaml`:

```bash
docker compose up -d api
docker compose ps
docker compose run --rm client
```

Expected output from `client`:

```text
compose-private-ok
```

In Compose, `client` and `api` join the project's default network; `api` resolves via Docker DNS to the API container. The call targets **service port 8080**, not a host port. Neither `links`, `container_name`, nor static IPs are needed for standard service discovery.

Important points:

1. Use the **service name** as the stable DNS name; container IPs can change on `docker compose up --force-recreate` or rollouts.
2. `docker compose up -d api` starts the container without guaranteeing the API is ready milliseconds later. If `client` hits an initial connection error, inspect logs/readiness and retry.
3. `docker compose run --rm client` runs a one-off container and removes it afterward; no published port is needed.
4. By default, a Compose network serves services within the same project. Two different Compose projects do not automatically share network DNS just because they run on the same host.
5. `docker compose down` removes containers/networks managed by that project; run it only in the exact lab project directory, never against a live production stack.

### 6.1. Do You Need to Add `expose: ["8080"]`?

Not required for the API to accept connections from other services. To document the internal port in Compose:

```yaml
services:
  api:
    image: python:3.13-alpine
    expose:
      - "8080"
```

`expose` is not `ports` and creates no host port mapping. Even without `expose`, other containers on the shared network can reach **ports the target server actually opens**.

### 6.2. What If Both Internal Connectivity and Host Access to the API Are Needed?

Only when host access is required (e.g., developer testing in a browser), add:

```yaml
services:
  api:
    image: python:3.13-alpine
    ports:
      - "127.0.0.1:18080:8080"
```

Then:

- Other containers still call `http://api:8080/`.
- The host can call `http://127.0.0.1:18080/` via the mapping.
- **Host port 18080** is not a port other services on the Docker network should use.

This snippet illustrates `ports`; to run it standalone, ensure the API container actually starts a server on port 8080.

## 7. Multi-Network Design: Only Containers That Must Talk Share a Network

A single shared network suffices for a lab, yet production usually restricts **who can connect to whom**. Consider frontend → API → database:

```mermaid
flowchart LR
    subgraph FN["frontend-net"]
      F["frontend"]
      A["api"]
      F -->|"api:8080"| A
    end
    subgraph BN["backend-net"]
      A2["api (same container)"]
      DB["database"]
      A2 -->|"db:5432"| DB
    end
    A -. "API attached to both networks" .-> A2
```

Compose file illustrating isolated networks:

```yaml
services:
  frontend:
    image: nginx:alpine
    networks:
      - frontend_net

  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      - frontend_net
      - backend_net

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: "LAB_ONLY_NOT_A_REAL_SECRET"
    networks:
      - backend_net

networks:
  frontend_net:
  backend_net:
    internal: true
```

This is a **topology illustration**, not a production stack: `frontend` has no reverse proxy config; the Python API does not talk to PostgreSQL; the lab password must never be used outside testing. Real databases require proper secret management and persistent volumes.

Topology intent:

- Frontend and API share `frontend_net`, so frontend can resolve `api`.
- API and DB share `backend_net`, so API can resolve `db`.
- Frontend **is not attached to `backend_net`**, so it has no direct path over this network to DB.
- `internal: true` requests an externally isolated network per driver capabilities; it does not give the DB authentication or encrypt traffic.

**Security note:** Docker network membership shrinks the connectivity surface, yet is not an absolute trust boundary. A container with Docker daemon access can alter network topology; a multi-homed container can also act as a forwarder if app/OS configs permit. Layer authentication, TLS, secrets, firewalls/network policies, and least privilege.

### 7.1. Network Aliases

When a service should be reachable by a logical name other than its container name:

```bash
docker network create alias-lab
docker run -d --name api-real --network alias-lab \
  --network-alias api.internal \
  python:3.13-alpine python -m http.server 8080 --bind 0.0.0.0

docker run --rm --network alias-lab alpine:3.20 \
  wget -qO- http://api.internal:8080/
```

The server in this example returns an HTML directory listing rather than a fixed string. Network aliases operate within the declared network. Do not use `api.internal` expecting external non-Docker DNS to resolve it automatically.

Clean up these illustrative resources once confirmed as lab objects: `docker stop api-real`, `docker rm api-real`, `docker network rm alias-lab`.

## 8. Does Not Publishing Mean Total Isolation from Host and Internet?

**No.** "Not publishing" means only that you did not ask Docker to configure a **host port mapping** via `-p`/`ports`. It **does not mean**:

- Other containers on the same network are blocked from reaching the port.
- The Docker host cannot reach the container IP in every configuration.
- The container cannot make **outbound** connections to the Internet.
- Services inside the container have authentication or TLS.
- No container on the host can sniff traffic or access the Docker API.

### 8.1. A Linux Host May Have a Route to the Container IP

On Docker Engine running directly on Linux, the host typically has a bridge interface and route to the container network. In many setups, **processes on the host** can connect straight to the container IP without publishing a port, if the listener and firewall permit.

On Docker Desktop with Linux containers on macOS/Windows, the bridge resides inside a Linux VM, so the host OS normally **does not route directly** to container IPs. Port publishing is the standard host access path there.

This matters for security reviews: **omitting `-p` does not justify claiming "the host can never reach it."** Verify actual reachability based on network backend and client location.

### 8.2. Containers Can Still Make Outbound Connections

Standard bridge networks permit outbound traffic via suitable routing/NAT. An API with no published host port can still reach package registries, external HTTP APIs, or remote databases if routing and policies allow.

To actively restrict outbound traffic, consider `internal` networks and host/orchestrator egress controls, verifying enforcement under your specific Docker network driver. A container may also attach to **multiple networks**, one of which provides egress.

### 8.3. Internal Networks Still Require Authentication

Not publishing a database port to the host reduces exposure outside the Docker network. However, if a compromised container shares the database's network, it can connect to the database port. Databases therefore still require credentials, least-privilege permissions, TLS where appropriate, and access monitoring.

## 9. What Changes on Docker Desktop or Other Hosts?

### 9.1. Native Linux vs. Docker Desktop

| Scenario | Native Linux Docker Engine | Docker Desktop (Linux containers) |
|---|---|---|
| Two containers on same user-defined bridge call `api:8080` | Works via Docker DNS/networking | Works via Docker DNS/networking inside the Linux VM |
| Need host port publishing for container→container? | No | No |
| Host OS reaching container IP directly | Possible in many setups depending on routes/firewall | Usually no, since the bridge lives inside the Linux VM |
| Host browser accessing the API | Publish port or environment-specific route | Publishing a port is standard |
| Container calling a service on the host | Appropriate host gateway/address; `host.docker.internal` may need mapping | Typically `host.docker.internal` where supported |

With Docker Desktop, Docker CLI and Engine coordinate through a VM/network backend. Even so, **container→container connections on the same user-defined network still use service names and container ports**, with no need to detour via host loopback.

### 9.2. Two Containers on Two Different Docker Engines

A user-defined **bridge** generally provides connectivity within **one Docker Engine/host**. A container on server A will not automatically resolve container names on server B just because both created a network named `app-net`.

When an application spans multiple machines:

- Use a network driver/orchestrator supporting **multi-host networking** (such as an overlay network in an appropriate Docker environment), or
- Provide cross-host service discovery, ingress/service endpoints, load balancers, and routing, or
- Use a DNS/IP endpoint managed at the network infrastructure layer instead of relying on local Docker bridge names.

Do not run `docker network create --driver bridge app-net` on two hosts expecting them to connect automatically. Matching network names **do not create tunnels or cross-host service discovery**.

### 9.3. Remote Docker Context

If your laptop uses `docker context use remote-server`, all `docker run`/`docker network create` commands act on the remote server's Docker Engine. A client container running on that remote server calls internal services over **that server's** network; `localhost` on your laptop is a separate machine.

Always run:

```bash
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}}'
docker network ls
```

before concluding "Docker cannot connect," especially when local and remote hosts have similarly named containers or networks.

## 10. Diagnostic Workflow from DNS to TCP to Application

When container A cannot call B, test **layer by layer**:

```mermaid
flowchart TD
    S["Client wants to call http://api:8080"] --> D{"On the same Docker network?"}
    D -->|"No"| DN["Attach right network / fix Compose networks"]
    D -->|"Yes"| N{"Does DNS resolve api?"}
    N -->|"No"| NN["Check service/container name, alias, DNS"]
    N -->|"Yes"| T{"Does TCP connect to port 8080?"}
    T -->|"No"| TT["App bind, port, process, firewall"]
    T -->|"Yes"| H{"Does HTTP return expected result?"}
    H -->|"No"| HH["Application, path, auth, readiness, logs"]
    H -->|"Yes"| OK["Internal connectivity works"]
```

### 10.1. Step 1 — Check Docker Context and Network Membership

```bash
docker context show
docker network ls
docker network inspect private-net-lab
docker inspect private-api-lab --format '{{json .NetworkSettings.Networks}}'
```

Command names reference the Section 4 lab; if already cleaned up or inspecting a real system, substitute existing network/container names. Network membership shows whether client and server share a network.

### 10.2. Step 2 — Check DNS and Routes from **Inside the Client**

```bash
docker run --rm --network private-net-lab alpine:3.20 \
  sh -c 'cat /etc/resolv.conf; cat /etc/hosts'

docker run --rm --network private-net-lab alpine:3.20 \
  nslookup private-api-lab
```

BusyBox in Alpine usually includes `nslookup`, though lookup behavior can vary by image version. If tools are absent, use an approved debug image; never install packet analyzers into production images just to check DNS.

### 10.3. Step 3 — Check TCP/HTTP and Server State

```bash
docker ps -a --filter name=private-api-lab
docker logs private-api-lab

docker run --rm --network private-net-lab alpine:3.20 \
  wget -S -O- http://private-api-lab:8080/
```

If DNS resolves yet TCP is refused, verify the server is running, which port it listens on, and whether it binds `0.0.0.0` or `127.0.0.1`. If it connects and returns `404`/`500`, that is usually an **application/path** issue rather than a missing host port.

Minimal images may omit `ss`, `netstat`, or a shell; use a debug container on the same network or authorized host observation tools instead of adding utilities to an app image just for a one-off debug session.

### 10.4. Step 4 — Verify No Host Port Is Actually Published

```bash
docker port private-api-lab
docker inspect private-api-lab \
  --format 'Ports={{json .NetworkSettings.Ports}}'
```

Seeing no mappings confirms **no port was published to the host**. Never add `-p` just to fix `api:8080` between two containers; fix DNS, network membership, target port, or listener instead.

## 11. Common Errors Matrix

| Symptom | Common cause | Resolution |
|---|---|---|
| `wget http://api:8080` reports host not found | Containers not on same network; wrong service name | Check networks, use correct service/alias name |
| DNS resolves, yet `Connection refused` | Server not running, bound to loopback, wrong port | Check logs/listener, bind appropriately (`0.0.0.0`) |
| Container calls `localhost:8080` and misses API | `localhost` points to client itself | Call `http://api:8080` on a shared network |
| API lacks `EXPOSE 8080` so learner thinks it cannot be called | Confusing `EXPOSE` metadata with sockets/networking | `EXPOSE` not needed; server just needs to listen |
| Dockerfile has `EXPOSE 8080`, yet requests fail | App not listening or wrong network | Check process, bind, DNS, firewall |
| `docker port api` returns no mapping | No `-p` or `ports:` used | Expected for internal-only services |
| Adding `-p` still leaves client unable to resolve `api` | Host publishing does not create shared DNS between containers | Attach client to the right network |
| Two Compose projects both have `api` service and cannot call each other | Default project networks are separate | Use a managed shared network and aliases to avoid collisions |
| macOS host cannot open `172.x.x.x` IP | Bridge IP lives inside Docker Desktop Linux VM | Not a standard supported host endpoint; publish if needed |
| Linux host can reach container IP without `-p` | Host has route to bridge; unpublished does not mean host-blocked | Check firewalls/routing and real security requirements |
| Container reaches Internet despite not publishing | Outbound traffic differs from inbound publishing | Design egress policies/`internal` networks if required |
| Using `ports:` just so services can reach the database | Publishing is unnecessary for internal connectivity | Remove mapping if no off-network host client needs it |
| API container has two networks and frontend still reaches DB through API | API can act as an application-layer intermediary | Enforce privilege separation, auth/TLS, and access policies beyond networks |
| Service on host B cannot resolve container hostname on host A | Bridge networks do not span hosts | Use multi-host networking / proper service discovery |
| Compose client runs too early and times out | API service not yet ready | Healthchecks and controlled retries |
| Duplicate names/aliases send traffic to wrong target | Multiple endpoints share an alias on the network | Plan network/service naming and inspect DNS results |

## 12. Optimizing Architecture: Which Ports Need Publishing?

A three-tier project might adopt this strategy:

| Component | Who needs access? | Recommended connection | Needs host port mapping? |
|---|---|---|---|
| Reverse proxy / ingress | External users | Host/ingress → proxy | **Yes**, at the proper entry point |
| Web frontend called only by proxy | Reverse proxy | Proxy → `frontend:PORT` on same network | No |
| Internal backend API | Frontend or reverse proxy | `api:8080` on shared network | No, if no direct host client |
| PostgreSQL / Redis | Authorized API/worker only | `db:5432` or `redis:6379` on backend network | Usually **no** |
| Internal worker | Message broker/API | Service name/container port | Usually no |
| Internal-only metrics endpoint | Collector on same network | `service:METRICS_PORT` | No if collector shares the network |

If an ops tool needs database access from the host, consider a controlled channel (tunnel, proxy, or network-attached admin job) instead of publishing the database across host interfaces. **Not publishing** reduces entry paths from outside the Docker network, though internal ports must still be secured.

### 12.1. Pre-Release Checklist

1. Are internal-only services placed on the **appropriate networks**?
2. Do clients use **service names and container ports** rather than hardcoded container IPs or host ports?
3. Do servers listen on the right interfaces and ports, avoiding loopback-only binds when bridge traffic is expected?
4. Can `ports:`/`-p` be **omitted** for databases, caches, and worker APIs without host clients?
5. Do sensitive services have proper network segmentation, authentication, TLS, and secrets?
6. Do images or Compose files accidentally declare `-P` or auto-publish ports?
7. Does the system run on one Engine, multiple Engines, or a multi-host orchestrator? Does DNS/service discovery match?
8. Verified connectivity from a **real client container** and verified no unintended host ports are published?
9. Where host access is needed, reviewed host bind IP scope, firewalls, and TLS?
10. Are healthchecks, logs, and DNS/TCP/HTTP troubleshooting procedures ready without opening extra public ports?

## 13. Self-Check Questions

1. Why can two containers on the same user-defined bridge call each other without `docker run -p`?
2. Is `8080` in `http://api:8080` a host port or a container port?
3. Can a server bound only to `127.0.0.1:8080` in container B easily be called by container A over a Docker bridge? Why or why not?
4. How do `EXPOSE 8080`, `--expose 8080`, and `-p 18080:8080` differ?
5. In Compose, if you omit both `ports:` and `expose:`, can service A still call service B on the port the app opens?
6. Why does calling `localhost` from a client container fail to reach a server in another container?
7. Why is `docker network create app-net` better than relying on the default bridge for container DNS?
8. If client and server are on different Docker networks, does adding `-p` on the server resolve the service name DNS for the client?
9. Does `docker port` returning no host mappings prove the TCP port inside the container is closed?
10. Does not publishing a database port eliminate the need for database passwords and access permissions?
11. Under what conditions can a Linux Docker host reach the IP of an unpublished container? How does Docker Desktop differ?
12. Can a container without any published ports send HTTP requests out to the Internet?
13. Do two Docker Engines on two hosts both having a bridge named `app-net` automatically form one shared network?
14. Why should you use a service name instead of fixing `172.x.x.x` when containers are recreated?
15. When DNS resolves the name properly yet requests return `500`, which layer should you inspect before adding a host port mapping?
16. In a frontend → API → database architecture, which component truly needs host port publishing?

### Answer Key Hints

- **Q1–3:** Containers on the same network have routing and Docker DNS; `8080` is the container port. A loopback-only listener receives no traffic arriving on the container's bridge interface.
- **Q4–6:** `EXPOSE`/`expose` are metadata, while `-p` publishes a host port; internal communication needs no metadata declaration. `localhost` is bound to the client's network namespace.
- **Q7–9:** User-defined bridges support name resolution. Publishing a host port provides no DNS to other networks; an empty `docker port` does not prove the app is not listening.
- **Q10–12:** Not publishing narrows inbound exposure but does not replace auth, firewalls, or egress policies; Linux hosts can have routes to container IPs, while Desktop usually does not.
- **Q13–14:** A bridge is scoped to one Docker Engine, so matching names do not create a multi-host overlay; service names are more stable than container IPs.
- **Q15–16:** HTTP 500 indicates an application issue; only ingress/reverse proxies or endpoints genuinely needing external clients should publish host ports.

**Conclusion:** Container-to-container connectivity **does not require publishing ports to the host**. The core prerequisites are a shared/appropriate network, clients using **service name + container port**, servers listening on an interface receiving network traffic, and permissive policies. `EXPOSE` opens no host port; `-p` is a separate mechanism when host/external entry is desired. Separating these two flows lets you design Docker and Compose topologies cleanly, shrink the attack surface, avoid container IP coupling, and troubleshoot connectivity accurately.
