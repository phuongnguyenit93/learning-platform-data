# Service-to-service communication by name and project network

When running an application with Docker Compose, developers typically have multiple services: `frontend`, `api`, `database`, `cache`, or `worker`. Each service can be backed by one or more containers, and each container can be assigned its own IP address. If `frontend` is configured to call a specific backend container's IP, running `docker compose up` to recreate the backend can easily break connectivity.

Compose solves most communication needs within the **same project** by creating a **default project network** and registering **service names in internal DNS**. Instead of tracking dynamic IPs, a client container typically calls `http://api:8080` or connects to a database using hostname `db` on **the port the process actually listens on inside the container**.

This lesson belongs to the **Docker Compose** chapter of the Docker module. It focuses on how one service finds another, the relationship between service names and project networks, when custom or external networks are needed, and how to troubleshoot common DNS/port errors. It connects directly with Docker Engine, container networking, port publishing, healthchecks, and reproducible deployment organization.

> **Scope:** Examples use Docker Compose CLI `docker compose` (Compose v2) with Linux containers and Docker Engine/Docker Desktop. The lab uses `python:3.13-alpine` and `busybox:1.36` images without writing custom source code. Project names `compose-net-lab`, `cross-back`, and `cross-front` are for lab practice only; do not overwrite existing projects with them.

## 1. Distinguishing project, service, container, and network

In Compose, a `compose.yaml` file describes **services and resources of one project**. These related concepts are not identical:

| Concept | Example | Meaning |
| --- | --- | --- |
| Project | `compose-net-lab` | Group of Compose resources distinguished by project name |
| Service | `api`, `client` | Workload definition and execution config; may have multiple replicas |
| Container | `compose-net-lab-api-1` | Actual instance created from a service; exact naming can vary across versions/configs |
| Network | `compose-net-lab_default` | Compose-managed network, typically a bridge on a single Docker Engine |
| Endpoint | A container's IP and attachment on a network | Created when a container joins a network; can change upon recreate |
| Service name | `api` | Name used by containers on a **shared network** to find each other via DNS |
| Container port | `8080` | Port the server application listens on inside its network namespace |
| Host published port | `18080` | Port mapped on the Docker host via `ports` when external access is needed |

**Internal Compose communication primarily relies on service name + container port, not host published ports.** For example, calling `http://api:8080` from `client` does not require `api` to declare `ports`.

```mermaid
flowchart LR
    HOST["Machine running Docker CLI<br/>or user"] -. "Only via published port if set" .-> API["Service api<br/>HTTP :8080"]
    subgraph PROJECT["Compose project: compose-net-lab"]
      subgraph NET["compose-net-lab_default"]
        CLI["Service client<br/>BusyBox"] -->|"DNS: api → current IP<br/>TCP :8080"| API
      end
    end
    ISO["Service isolated<br/>other network"] -. "No shared network<br/>cannot see DNS api" .-> API
```

If two containers do not share a network, **a container's service name is not automatically published by Compose to every network**. Docker DNS is scoped to the networks an endpoint joins.

## 2. How does Compose create the default network?

A very short configuration:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

When running `docker compose up -d`, Compose creates a `default` network for the project by default and attaches both `api` and `client` to it. For a project named `myapp`, the network is typically named **`myapp_default`**; a matching name appears in `docker network ls`.

Equivalent Compose model:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      default: {}
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      default: {}

networks:
  default: {}
```

These are **two equivalent illustrative variants**, not two files to run simultaneously. When a service omits `networks`, it is normally connected to `default`. If a service declares an **explicit list of networks** without listing `default`, do not assume it stays attached to `default`.

### 2.1. Where is the project name determined from?

Compose can infer the project name from the file's directory or receive it from config/CLI. Common precedence order, from highest to lowest:

1. The `-p` / `--project-name` flag in `docker compose`.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` in the Compose model.
4. Directory containing the Compose file or project directory per Compose rules.
5. Current directory name when no Compose file is specified.

Example:

```bash
docker compose -p compose-net-lab config
docker compose -p compose-net-lab up -d
docker network ls
```

When explicitly passing `-p compose-net-lab`, the default network name is expected to be `compose-net-lab_default`, regardless of the learner's working directory name (unless custom network names are configured).

**Benefit:** Two projects can both define an `api` service without implicitly sharing the same network:

```text
Project dev
  Network dev_default
  DNS: api → api in dev

Project staging
  Network staging_default
  DNS: api → api in staging
```

The name `api` resolves only when queried from a container on the **right project network**. Project names isolate resources by default, **not as an absolute security guarantee** if you intentionally attach a shared external network.

### 2.2. Inspecting Compose-created resources

```bash
docker compose -p compose-net-lab ps
docker compose -p compose-net-lab config
docker network inspect compose-net-lab_default
```

Run these only while project `compose-net-lab` is created/running. The `Containers` section of `docker network inspect` reveals active endpoints; Docker Compose also attaches labels such as `com.docker.compose.project` and `com.docker.compose.network` to help identify project-managed resources.

## 3. Docker DNS: calling service names instead of tracking IPs

On a **user-defined bridge network**, Docker provides built-in DNS resolution for containers sharing the network. Compose registers service names so clients find the right endpoint without hardcoding IP addresses.

Example:

```text
Client container:
  URL = http://api:8080/

Internal Docker DNS:
  api -> current endpoint IP of service api on shared network

TCP:
  client -> current IP of api:8080
```

**Conditions for connectivity to actually work:**

- Client and server containers **share at least one reachable network**.
- The server **is running and listening on the right port**; for cross-container calls, normally bind `0.0.0.0` or the appropriate interface, not just `127.0.0.1`.
- DNS in the client resolves `api` on the shared network.
- The client calls the **container port** (e.g., `8080`), not the host port from `ports`.
- Firewall/network policies, authentication, and application protocols allow the request.

### 3.1. Whose `localhost` is it?

`localhost` or `127.0.0.1` **inside the `client` container** is **`client`'s own loopback**, not `api`'s loopback or the Docker host's. Therefore:

| Caller location | Example URL | Meaning |
| --- | --- | --- |
| Container `client` | `http://api:8080/` | Finds service `api` via DNS on shared network |
| Container `client` | `http://localhost:8080/` | Calls `client` itself, **not** `api` |
| Container `api` | `http://127.0.0.1:8080/` | Calls the server inside the same container |
| Docker host with `127.0.0.1:18080:8080` | `http://127.0.0.1:18080/` | Calls through the host published port |
| Another user machine | Hostname/IP and port opened per policy | Depends on firewall, binding, routing, TLS, and platform |

**Never try to fix service DNS errors by changing `http://api:8080` to `http://localhost:8080` inside the client container.** That usually just redirects the error to a different target.

### 3.2. Service name vs `hostname` and `container_name`

In Compose, the **service name** `api` is usually enough for other containers on the same network to reach the API. You do not need to add:

```yaml
services:
  api:
    container_name: my-hardcoded-api
    hostname: custom-api-host
```

These two fields have specific purposes: `hostname` changes the container's OS hostname; `container_name` fixes the container name in the Engine. Setting `container_name` prevents the service from **scaling to multiple containers via Compose** under normal operation. Using service names for inter-service connections preserves flexibility when changing replicas or recreating containers.

## 4. Complete lab: API, client, and isolated service

We will use a Compose project containing:

- `api` running an HTTP server in `python:3.13-alpine`, listening on `0.0.0.0:8080` with a healthcheck.
- `client` using BusyBox and `wget` to reach `api:8080`; both implicitly join `default`.
- `isolated` running BusyBox attached only to a separate network, **sharing no network with `api`**.

### 4.1. Write `compose.yaml`

Create a dedicated lab directory and write `compose.yaml`:

```yaml
services:
  api:
    image: python:3.13-alpine
    command:
      - python
      - -u
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=2).close()"
      interval: 5s
      timeout: 3s
      start_period: 10s
      retries: 3

  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy

  isolated:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - isolated_net

networks:
  isolated_net:
    driver: bridge
    internal: true
```

**Lab prerequisites:** Docker can pull public images. `python -m http.server` serves a simple directory listing to illustrate HTTP 200; **do not use this file-listing HTTP server in production**. There are no `ports`, so the lab intentionally does not publish the API port to the host.

Configuration breakdown:

1. `api` and `client` **omit `networks`**, so both join the project's `default` network.
2. `isolated` joins only `isolated_net`, so it does not automatically join `default`.
3. `api`'s healthcheck uses the Python standard library to probe `127.0.0.1:8080` from **inside the API container**.
4. `depends_on: condition: service_healthy` tells Compose to wait for the API healthcheck before starting `client`. It **does not create a network link** and does not replace reconnect logic if `api` fails later.
5. `internal: true` restricts `isolated_net` from external network connectivity per Docker design, though `isolated` still exists and can be managed from an authorized Docker host.

### 4.2. Validate model and start

Inside the **directory containing `compose.yaml`**:

```bash
docker compose -p compose-net-lab config
docker compose -p compose-net-lab up -d
docker compose -p compose-net-lab ps
docker network ls
```

Expected outcome: `api` transitions to `healthy` once the HTTP server is up, `client` runs `sleep`, and `isolated` runs as well. Created networks typically include `compose-net-lab_default` and `compose-net-lab_isolated_net`.

**Do not equate Compose `healthy` with full business readiness**: this healthcheck only checks whether Python HTTP returns 200 on `/`.

### 4.3. `client` calls `api` by service name

```bash
docker compose -p compose-net-lab exec -T client \
  wget -qO- http://api:8080/
```

Expected output is an **HTTP 200** response, typically HTML listing the contents of `/tmp` inside the API container. This output is not byte-identical across environments; the listing varies with `/tmp` contents.

Verify DNS directly:

```bash
docker compose -p compose-net-lab exec -T client nslookup api
docker network inspect compose-net-lab_default
```

`nslookup api` returns the IP Docker DNS registered for `api` on the shared network. `docker network inspect` shows the containers attached to the network. Actual IPs vary across machines and runs; **never copy that IP into application configuration**.

### 4.4. `client` using `localhost` will not reach `api`

Test from `client`:

```bash
docker compose -p compose-net-lab exec -T client sh -c \
  'if wget -qO- http://127.0.0.1:8080/ >/dev/null 2>&1; then echo "unexpected-local-server"; else echo "localhost-is-client"; fi'
```

Output should be `localhost-is-client` because `client` only runs `sleep` and opens no HTTP listener on port 8080. **Do not treat this sample output string as guaranteed across every image**—if you modified the image to run a server inside `client`, loopback would behave differently.

### 4.5. `isolated` does not automatically see DNS `api`

Test name resolution from the service on the **separate network**:

```bash
docker compose -p compose-net-lab exec -T isolated sh -c \
  'if nslookup api >/dev/null 2>&1; then echo "check-dns-configuration"; else echo "api-not-resolved-in-isolated-net"; fi'

docker network inspect compose-net-lab_isolated_net
docker network inspect compose-net-lab_default
```

In the standard lab setup, `api` is not advertised by Docker DNS on `isolated_net`. `nslookup` can be affected by external DNS settings depending on the environment, so the **decisive proof** is `docker network inspect`: the two services **share no common network**. External network policies or host routing outside the lab could create other paths; do not derive an absolute security claim from a single DNS command.

### 4.6. Inspect each service's network endpoints

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q api)"

docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q client)"

docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q isolated)"
```

Under `NetworkSettings.Networks`, each key represents a network the container joined. Fields like `IPAddress`, `Gateway`, `Aliases`, or endpoint ID verify **actual runtime state**, not just YAML on disk.

### 4.7. Clean up the lab

When finished:

```bash
docker compose -p compose-net-lab down
```

This stops/removes containers and project-managed networks once no endpoints remain; it **does not delete data volumes by default**. Do not run `docker compose down -v` or `docker network prune` on a shared Docker host just to clean up a DNS experiment.

## 5. Container ports, `expose`, and `ports`: which port does service-name communication use?

Suppose `api` listens on port 8080 inside its container, and you want to reach it from the host on port 18080:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:18080:8080"

  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

In this configuration:

| Caller | Correct address | Why? |
| --- | --- | --- |
| Container `client` | `http://api:8080/` | Docker DNS returns the API endpoint; use **container port** |
| Docker host machine | `http://127.0.0.1:18080/` | `ports` publishes host loopback 18080 → container 8080 |
| Container `client` calling `api:18080` | **Normally wrong** | 18080 is the host port; API does not listen on 18080 inside the container |
| Container `client` calling `localhost:18080` | **Wrong target** | `localhost` is `client`, not the host |

**`ports` is unnecessary for services on the same network to reach each other.** Adding `ports` alters reachability **via the Docker host**; restrict bind addresses, firewalls, and access policies accordingly.

### 5.1. `expose` is not a firewall

Compose `expose` and Dockerfile `EXPOSE` **document which ports an application expects to use**. Example:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    expose:
      - "8080"
```

This **creates no host port**. Nor does it **block** containers on a shared network from connecting to other ports `api` happens to listen on if network policies permit. To enforce access control, use network segmentation, firewalls/policies, and application-level authentication.

### 5.2. The server must listen on an accessible interface

If the Python API binds only `127.0.0.1:8080` inside the API container, `api` itself can call `127.0.0.1:8080`, yet other containers on the network **cannot connect to the API endpoint IP**. That is why the lab explicitly runs:

```bash
python -u -m http.server 8080 --bind 0.0.0.0
```

The *listening interface* requirement is distinct from *DNS resolution*: `nslookup api` can return the right IP while TCP still fails with `Connection refused`.

## 6. Service recreation: IP changes, name stays

Compose treats the **service name** as a logical identifier. When running `docker compose up -d` after changing config/image, Compose may delete the old container and create a new one with a **different IP**, while still registering the **same service name** on the network.

```mermaid
sequenceDiagram
    participant C as Client
    participant DNS as Docker DNS
    participant A1 as Old API container
    participant A2 as New API container
    C->>DNS: Resolve api
    DNS-->>C: 172.x.x.5
    C->>A1: TCP :8080
    Note over A1,A2: Compose recreates API
    A1-->>C: Connection closed / endpoint lost
    C->>DNS: Re-resolve api
    DNS-->>C: 172.x.x.9
    C->>A2: Reconnect TCP :8080
```

IPs in this diagram are illustrative only, **not guaranteed addresses**. Therefore:

- Never put an API IP inside `environment`, code, or long-lived config files.
- Configure HTTP clients and database pools with **timeouts, bounded retry/reconnect, and DNS re-resolution** when old connections drop.
- Do not assume an in-flight request to an old container is seamlessly transferred by Docker to the new container.
- Apps caching DNS indefinitely may keep dialing the stale IP; inspect your runtime's resolver and connection-pooling policies.
- `depends_on` only addresses **part of startup ordering**, not retries for failures occurring after services are running.

### 6.1. Exercise observing recreation

After starting the lab from Section 4 again:

```bash
docker compose -p compose-net-lab ps -q api
docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q api)"

# Recreate only api for practice; never run blindly in production.
docker compose -p compose-net-lab up -d --force-recreate api

docker compose -p compose-net-lab ps -q api
docker compose -p compose-net-lab exec -T client \
  wget -qO- http://api:8080/
```

You may see the container ID/IP change; the new IP **might happen to match the old IP** if Docker IPAM reuses the address, so do not use "IP must change" as the success criterion. What you are verifying is that **`client` can still reach `api` by service name after backend recreation**, once the server is ready.

## 7. Custom networks: controlling which services see each other

The default network is convenient, yet larger applications often need to separate **frontend** and **backend**. Compose allows declaring multiple top-level networks and attaching each service to one or more:

```yaml
services:
  frontend:
    image: nginx:alpine
    networks:
      - front

  gateway:
    image: nginx:alpine
    networks:
      - front
      - back

  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      - back

  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - back

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

This is a **topology configuration illustration**, not a claim that the two sample Nginx containers are already configured to proxy to the API; `gateway` needs its own reverse proxy config to forward HTTP.

```mermaid
flowchart LR
    subgraph FRONT["Network front"]
      F["frontend"]
      G1["gateway: front endpoint"]
    end
    subgraph BACK["Network back — internal"]
      G2["gateway: back endpoint"]
      A["api"]
      W["worker"]
    end
    G1 --- G2
    G2 -->|"api:8080"| A
    W -->|"api:8080"| A
    F -. "No shared back network" .-> A
```

**Connectivity scope:**

- `worker` and `gateway` share `back`, so they can call `api:8080` when `api` is up.
- `frontend` is only on `front` and cannot resolve DNS `api` on `back`.
- `gateway` sits on **both networks**, giving it access to both; if compromised, its network reach is broader than `frontend` alone.
- `internal: true` isolates a network from external traffic per the network model, yet a service **also attached to another network** still has an external path through that second network. Never treat `internal` as a complete zero-trust architecture.

**Do not attach every service to every network just so DNS always works.** Shared networks should reflect actual communication needs and limit exposure.

### 7.1. Services do not automatically stay on `default` when `networks` is specified

If a service specifies:

```yaml
services:
  api:
    image: python:3.13-alpine
    networks:
      - back
```

then it joins `back` and **does not automatically join `default`**. To join both, declare:

```yaml
services:
  api:
    image: python:3.13-alpine
    networks:
      - back
      - default

networks:
  back: {}
  default: {}
```

Thus adding `networks` is not just tagging: it **changes network membership**, DNS scope, and reachability.

## 8. DNS aliases scoped to individual networks

Beyond the service name `api`, Compose can register **network-specific aliases**. For instance, `api` can get the alias `internal-api` on the `back` network:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      back:
        aliases:
          - internal-api

  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - back

networks:
  back:
    driver: bridge
```

On `back`, `worker` can call both `http://api:8080/` and `http://internal-api:8080/`. An alias **is not global DNS** and does not appear on other networks that `api` has not joined.

A service can carry **different aliases on two networks**. Multiple services/containers can also declare the same alias; in that case, the Compose specification **does not guarantee which container the alias resolves to**. Never use a shared alias as a deterministic load balancer or unique identifier for a database writer.

### 8.1. When to use aliases?

Aliases fit cases where a service must preserve a stable connection hostname on a specific network—such as a legacy app expecting `db-internal` while the Compose service is named `postgres`. Otherwise, for clients connecting directly to another service in the same project, **the service name is usually simpler and easier to maintain**.

## 9. Two Compose projects needing to communicate

By default, Project A and Project B have **separate `default` networks**. Containers in Project A do not automatically resolve DNS `api` from Project B. When communication **across projects on the same Docker daemon** is genuinely required, one Compose-supported approach is creating an **external network beforehand** and attaching services from both projects to it.

### 9.1. External network example

Create a dedicated lab network (executed on your Docker host, unrelated to other projects):

```bash
docker network create compose-cross-lab
```

In your lab directory, create `backend.compose.yaml`:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/tmp"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: compose-cross-lab
```

Create a second file `frontend.compose.yaml`:

```yaml
services:
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: compose-cross-lab
```

Start with **two different project names**:

```bash
docker compose -p cross-back -f backend.compose.yaml up -d
docker compose -p cross-front -f frontend.compose.yaml up -d

docker compose -p cross-front -f frontend.compose.yaml exec -T client \
  wget -qO- http://api:8080/

docker network inspect compose-cross-lab
```

Both services attach to `compose-cross-lab`, allowing internal DNS to resolve `api` from `client`. Having `api` in another project **does not turn the service name into an Internet hostname**; it simply reflects both endpoints sitting on the shared network.

Clean up both projects and the lab network cleanly:

```bash
docker compose -p cross-front -f frontend.compose.yaml down
docker compose -p cross-back -f backend.compose.yaml down
docker network rm compose-cross-lab
```

**Note:** Compose does not delete an external network during `down`; that is why `docker network rm` is run separately and only once you are certain no non-lab endpoints/services still use it.

### 9.2. Risks of external networks

Joining services from multiple projects to one external network **expands connectivity and DNS scope** across those projects. If both projects define a service or alias named `api` on the same network, resolution becomes ambiguous. Establish network ownership, naming/alias conventions, Docker host access controls, firewalls, and application-layer access policies.

External networks also **do not automatically bridge traffic across two different Docker daemons**. If projects run on two separate Engine hosts, bridge networks with the same name on each host are still **two separate networks**. Multi-host connectivity requires overlay/routing infrastructure or properly exposed and secured endpoints.

## 10. Scaling services and DNS resolution

Compose supports increasing a service's container count (when not blocked by unscalable settings):

```bash
# Example when running the lab project and API lacks fixed container_name/host port.
docker compose -p compose-net-lab up -d --scale api=2

docker compose -p compose-net-lab ps api
docker compose -p compose-net-lab exec -T client nslookup api
```

With multiple `api` replicas on the same network, DNS may return multiple addresses or rotate order/targets across queries. **Never treat a single `nslookup` as a complete load-balancing mechanism**; behavior also depends on client resolvers and TCP/HTTP connection pooling. When you need proper load balancing, session stickiness, or health-aware routing, put an appropriate reverse proxy, load balancer, or service discovery layer in front.

**Avoid `container_name` on scalable services**, because Compose cannot scale a service beyond one container when that field is set. Also avoid binding the same fixed host published port across replicas, which causes host port conflicts.

### 10.1. Why IP lists must never be treated as static config

Upon scaling, restarting, or recreating, container endpoints change. Design clients to **connect by service name and tolerate reconnects**. Because DNS caches or keep-alive pools can pin clients to an old IP, configure timeouts, retries, circuit breakers, and monitoring beyond Compose itself.

## 11. `depends_on` and healthchecks order startup, not network links

A service may declare:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy
```

However, `worker` having `depends_on` on `api` **does not attach `worker` to `api`'s network**, nor does it fix `api` listening on the wrong interface or port.

| Mechanism | Role | Does not guarantee |
| --- | --- | --- |
| `depends_on: [api]` | Startup/create ordering for dependent service | That API is ready or client shares its network |
| `condition: service_healthy` | Waits for API healthcheck before starting dependent | That API stays healthy later or clients auto-retry |
| `networks: [back]` | Grants network membership to service | That app authenticates or port is open |
| `ports` | Publishes port to Docker host | That internal services should dial host port |
| `healthcheck` | Evaluates the probe's defined condition | That the entire end-to-end system is ready |

A production rollout needs **all** of accurate topology, health/readiness, access controls, retry/reconnect logic, and observability; no single Compose field replaces the rest.

## 12. Cases where default service-name DNS does not apply

### 12.1. `network_mode: host` or `none`

```yaml
services:
  diagnostic-host:
    image: busybox:1.36
    command: ["sleep", "3600"]
    network_mode: host

  diagnostic-offline:
    image: busybox:1.36
    command: ["sleep", "3600"]
    network_mode: none
```

These are illustrative snippets, **not meant to run in the lab**. `network_mode: host` shares the host network stack on supported platforms; Compose bridge service-name DNS **does not work normally**, and `ports` publishing does not apply separately. `network_mode: none` disables normal container networking.

Compose **forbids combining** `network_mode` and `networks` on the same service under the Compose specification. Do not try to fix DNS by adding `networks: [default]` while `network_mode: host` is set.

### 12.2. Calling a service running on the Docker host

When a container must reach a program running **directly on the host**, that hostname is not a Compose service name. Docker Desktop typically provides `host.docker.internal` in supported setups. Some Linux Docker Engines allow configuring a `host-gateway` mapping:

```yaml
services:
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

**This is a separate mechanism** and does not replace `http://api:8080` when `api` is a Compose service on a shared network. Furthermore, `host.docker.internal` only resolves the host address; **it does not ensure the host service listens on a reachable interface or is permitted by the host firewall**.

### 12.3. `docker build` time is not `docker compose up` runtime

Dockerfile `RUN` instructions execute **inside the builder**, not attached to the `PROJECT_default` runtime network of Compose services. Hence:

```dockerfile
# Bad design: relying on runtime service name during image build.
FROM alpine:3.22
RUN wget -qO- http://api:8080/
```

You **cannot** assume `api` will resolve during a build step the way it does in `docker compose exec client ...`. Separate build-time dependencies (package registries, Git, BuildKit secrets/SSH) from Compose runtime networking.

## 13. Diagnosing DNS and service-to-service connectivity errors

| Symptom | Common cause | Check or fix |
| --- | --- | --- |
| `Name or service not known` for hostname `api` | No shared network, typo in service name, service not created, or custom DNS issue | `docker compose config`, `network inspect`, `nslookup api` from client |
| Used `localhost` to call another service | Loopback refers to the client container itself | Use `api:CONTAINER_PORT` on shared network |
| DNS returns right IP yet `Connection refused` | API not listening on port or bound only to `127.0.0.1` | Check API logs and listener; fix bind interface |
| API returns HTTP 404 | Network reachable, yet URL/path does not exist | Check route/base path; do not tweak Docker network |
| Host reaches API yet client container fails | Host port mapping works, yet client lacks shared network or uses wrong URL | Check networks and `api:CONTAINER_PORT` |
| Client calling `api:18080` fails | 18080 is host port, 8080 is container port | Use `api:8080` |
| Two services in same project cannot find each other | One declared custom `networks`, leaving `default` | Attach both to at least one shared network |
| Two projects both have `api` and cannot see each other | Each project has its own `PROJECT_default` | Use a controlled external network if genuinely required |
| DNS points inconsistently after adding a service | Duplicate alias shared on the same network | Give each functional role a unique alias |
| Service loses connections after recreate | Container IP changed; pool holds stale IP/socket | Re-resolve DNS, retry/reconnect, cap DNS cache TTL |
| Client connects yet gets authorization error | Networking works; service rejects credentials/permissions | Investigate app-level authentication; do not open networks blindly |
| `depends_on` set yet API still fails | Startup order does not guarantee readiness or shared network | Use healthchecks, conditions, retries, and shared networks |
| Scaling API fails | Fixed `container_name` or static host port collision | Remove hardcoded `container_name`; use load balancer/proxy |
| Container on `internal` network cannot reach Internet | Expected behavior of network isolation | Attach an egress-capable network only if permitted |
| `docker network inspect` cannot find project network | Project not up, wrong `-p`, deleted network, or custom name | `docker compose ls`, `docker compose config`, `docker network ls` |
| Commands from Windows/Mac hit wrong paths/hosts | Docker CLI on host, daemon inside VM/WSL | Verify context, network driver, and platform-appropriate access |

### 13.1. Layered verification workflow

```mermaid
flowchart TD
    A["Client cannot reach another service"] --> B{"Target service and container running?"}
    B -->|"No"| C["compose ps/logs, healthcheck, startup"]
    B -->|"Yes"| D{"Share a network?"}
    D -->|"No"| E["Compose networks, network inspect"]
    D -->|"Yes"| F{"DNS resolves service name?"}
    F -->|"No"| G["Service name/alias, client DNS settings"]
    F -->|"Yes"| H{"Right CONTAINER_PORT and listener?"}
    H -->|"No"| I["Bind 0.0.0.0, port, process and logs"]
    H -->|"Yes"| J["HTTP response, auth, TLS, application"]
```

Sample commands on the lab project (while running):

```bash
docker compose -p compose-net-lab config
docker compose -p compose-net-lab ps
docker compose -p compose-net-lab logs --tail=30 api
docker network inspect compose-net-lab_default
docker compose -p compose-net-lab exec -T client nslookup api
docker compose -p compose-net-lab exec -T client wget -qO- http://api:8080/
```

**When DNS resolves the name yet HTTP fails**, shift focus to the application, port, protocol, and readiness rather than guessing network edits. **When two containers lack a shared network**, fix `services.<service>.networks` instead of trying to modify Docker Engine's DNS server.

## 14. Security, operations, and reproducibility

- **Shared networks are reachability domains:** containers on the same user-defined network can attempt connections to any port another service listens on. Never treat service DNS names as authorization.
- **Avoid publishing databases to the host needlessly:** `db:5432` across a shared network suffices; open host ports only with explicit approval.
- **Segment frontend/backend:** attach each service only to the minimal networks it needs. A dual-homed gateway holds wider network reach.
- **Use external networks purposefully:** they enable cross-project traffic, so control who attaches, prevent alias collisions, and avoid exposing internal services.
- **Never treat container IPs as an API contract:** Compose recreates services and IPs change. Use service names, client retry/reconnect, and monitoring.
- **Keep configuration declarative:** when topology changes, edit `compose.yaml` and run a controlled `docker compose up -d`; manual `docker network connect` commands on Compose-managed containers are not written back to YAML and vanish on recreate.
- **TLS and authentication remain essential:** bridge networks do not encrypt or authenticate inter-service traffic; manage tokens and secrets properly.
- **Verify startup/readiness:** use healthchecks and `service_healthy` where helpful, yet applications must still handle dependency outages.
- **Account for runtime environment differences:** Docker Desktop/WSL, remote Docker Engines, rootless mode, and multi-host overlays behave differently from a local single-daemon user-defined bridge.
- **Keep credentials out of URLs/logs:** when debugging DNS and HTTP, never print bearer tokens, cookies, or passwords to public channels.

## 15. Operational checklist and self-assessment questions

### 15.1. Pre-deployment checklist for a Compose project

1. Set a clear **project name** so `dev`, `staging`, and `production` never mix.
2. Verify `docker compose config` passes cleanly and reflects intended network membership per service.
3. Confirm client and server services that must communicate share **at least one network**.
4. Confirm server apps listen on the right **address and container port**—not container loopback only—when called by peers.
5. Configure connections with **service names** (or managed aliases), never static endpoint IPs.
6. Declare `ports` only when host/external access is needed; protect with bind addresses, firewalls, and auth/TLS.
7. Distinguish `expose` from `ports`; never treat `EXPOSE` as a firewall.
8. When services depend on readiness, declare healthchecks and `depends_on: condition: service_healthy` deliberately alongside retry/reconnect logic.
9. Segment internal/external networks via Compose networks, governing external shared networks and alias collisions.
10. Observe `docker compose ps/logs`, `docker network inspect`, and run HTTP/DNS tests from the **actual client container**.
11. Confirm connectivity survives recreate/scaling without caching stale IPs or hardcoding unnecessary `container_name`.
12. Clean up within the right project scope; avoid `down -v` or `network prune` on hosts holding valuable data.

### 15.2. Reasoning questions

1. Why does `http://api:8080` normally work inside the same Compose project without declaring `ports`?
2. What is the difference between **service**, **container**, and **project network**?
3. What inputs determine the `PROJECT_default` network name in Docker Compose?
4. Why doesn't `localhost:8080` inside `client` reach container `api`?
5. Does a service declaring `networks: [back]` stay attached to `default` automatically?
6. If `api` sets `ports: ["127.0.0.1:18080:8080"]`, should `client` call `api:8080` or `api:18080`? Why?
7. Does `expose: ["8080"]` guarantee other ports are blocked?
8. Docker may change `api`'s IP upon recreate; why do service names stay helpful, and how should apps tune DNS caching and retries?
9. Why doesn't `depends_on: condition: service_healthy` fix two services lacking a shared network?
10. Does an alias `internal-api` configured on `back` work automatically on `front`?
11. What prerequisites and risks apply when connecting two different Compose projects via an external network for internal DNS?
12. Why does a service with a fixed `container_name` struggle to scale multiple replicas?
13. In a front/back topology, why does `gateway` attached to both networks require stricter security controls?
14. If `docker build` fails calling `http://api:8080`, why doesn't that prove Compose runtime DNS is broken?

### 15.3. Applied exercises

1. Run the lab in Section 4; verify `api` and `client` belong to `compose-net-lab_default`, while `isolated` sits only on `compose-net-lab_isolated_net`.
2. From `client`, compare `wget http://api:8080/` against `wget http://127.0.0.1:8080/`.
3. Record `api`'s IP via `docker inspect`, recreate the service, and confirm it remains reachable by service name.
4. Add `ports` publishing to host loopback to test with `curl` from the host, while verifying `client` still uses the container port.
5. Move `api` to another network that `client` does not share; observe DNS from `client`, then fix by adding a shared network.
6. Set alias `internal-api` on `back` and verify only clients on `back` can resolve it.
7. Create a lab external network, connect two distinct projects, verify DNS, and remove the external network after both projects are brought `down`.
8. Explain why DNS can resolve properly while HTTP still fails to connect if the server inside the container binds only `127.0.0.1`.

## References

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default project network, service-name DNS, dynamic IPs, port mappings, and cross-project networks.
- [Docker Compose Specification — Networks](https://docs.docker.com/reference/compose-file/networks/): top-level `networks`, `default`, `internal`, `external`, and `name`.
- [Docker Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/): `services.<name>.networks`, aliases, `ports`, `expose`, and `container_name`.
- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): project naming and precedence of `-p`, env, `name`, and directory name.
- [Docker Docs — Control startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `service_healthy` condition.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): inter-container DNS, user-defined bridges, and network isolation.
- [Docker CLI — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): inspecting endpoints/containers attached to a network.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): creating/recreating services and updating project state.
