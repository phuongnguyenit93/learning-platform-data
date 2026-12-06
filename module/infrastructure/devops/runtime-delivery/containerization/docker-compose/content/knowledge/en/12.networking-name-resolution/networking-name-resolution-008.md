# Evaluating `network_mode` and Platform Limitations

> **Chapter:** Networking and Name Resolution  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration testing stacks.

In most Docker Compose projects, services simply join the **project's default network** and can call each other by service name—for example, an API connecting to PostgreSQL at `database:5432`. However, when you need to isolate a job, run a monitoring agent sharing network ports with an application, or interact directly with the host machine's network stack, you may encounter the `network_mode` field.

`network_mode` **is not merely a way to pick a network name**. Certain values change the entire **network namespace** a container uses: no network connectivity (`none`), using the host's namespace (`host`), or sharing a namespace with another container/service (`container:...`, `service:...`). This choice affects DNS, `localhost`, IPs, port publishing, isolation level, lifecycle, and especially compatibility across Linux Docker Engine, Docker Desktop, Windows containers, and rootless environments.

This lesson helps you decide **when `network_mode` is needed and when to use `networks`**, then verify it with a self-contained Compose stack requiring no external services or secrets.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the relationship between **service name DNS**, **networks**, **network namespaces**, and **host port mappings**.
2. Distinguish `none`, `host`, `bridge`, `service:<service-name>`, and `container:<name-or-id>`.
3. Know why `network_mode` and `networks` cannot be declared simultaneously on the same service, and why `ports` cannot be used with `host` mode.
4. Predict whether `localhost`, service names, and host IPs are reachable in each mode.
5. Evaluate platform differences across Linux Engine, Docker Desktop on macOS/Windows, Windows containers, rootless Docker, and CI environments.
6. Inspect the effective network mode via `docker compose config`, `docker inspect`, DNS/TCP probes, and logs, without relying on dynamic IPs.
7. Choose appropriate settings for APIs, databases, sidecars, batch tasks, or integration tests while preserving reproducibility.

**Preparation:** Docker Engine or Docker Desktop and Docker Compose V2 running:

```bash
docker compose version
docker version
docker info
```

When reading the output, pay attention to **Server OS/daemon**, not just your terminal's OS. For example, you might open PowerShell on Windows while Docker Desktop runs **Linux containers** inside a virtualized Linux environment; Linux container networking modes still carry specific runtime conditions.

## 2. Three Concepts to Keep Separate

### 2.1. Network: The Connectivity Environment Between Containers

Compose typically creates a **user-defined network** for the project if you declare neither `networks` nor `network_mode`. Example:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  database:
    image: postgres:16
    # Snippet only illustrates service naming;
    # Real PostgreSQL requires valid initialization config.
```

Both services attach to the project's default network. The name `database` can be resolved via DNS **from the `api` container** on that network. The database's IP address can change when the container is recreated; applications should connect by service name rather than hardcoding IPs.

In standard network designs, you can declare custom networks:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - internal

  database:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - internal

networks:
  internal: {}
```

This is the recommended Compose pattern when the goal is **sharing or segmenting networks** and leveraging service-name DNS. `network_mode` is not needed for ordinary cases.

### 2.2. Network Namespace: The Space of Interfaces, Routes, and Ports

A Linux network namespace contains the network interfaces, addresses, routing tables, and port space visible to processes. Two containers in **different namespaces** can both bind `localhost:80` for two separate servers. Two containers **sharing a network namespace** see `127.0.0.1` and listening ports within the exact same space.

**Note:** Sharing a network namespace **does not** automatically share filesystems, users, process namespaces, hostname/UTS namespaces, volumes, or container lifecycles. A sidecar can share network ports with an API while remaining a distinct container with its own image and processes.

### 2.3. DNS Service Name vs. Host Port

Suppose service `web` runs HTTP on **container port 80**, published to **host port 18090**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18090:80"
```

| Request origin | Usually correct address | Reason |
|---|---|---|
| Another container **on the same Compose network** | `http://web:80` | Service-name DNS, connecting to **container port** |
| Host machine with active port mapping | `http://127.0.0.1:18090` | Goes through **published host port** |
| Inside container `web` itself | `http://127.0.0.1:80` | Loopback in `web`'s namespace |
| Another container on the default network | Do not use `http://localhost:80` to call `web` | `localhost` points to **the calling container**, not `web` |

This is the basis for understanding why `network_mode: "service:web"` changes the meaning of `localhost`.

## 3. Common Values of `network_mode`

Per the Compose Specification, `network_mode` sets a container/service's networking mode, with common forms:

| Configuration | Network namespace used | Characteristics |
|---|---|---|
| **`network_mode` omitted** | Own namespace, attached to default network or networks in `networks` | Best default choice for most multi-service apps |
| `network_mode: "none"` | Own network namespace with no standard external connectivity | Suitable for offline tasks needing no network |
| `network_mode: "host"` | Host's network stack **if daemon/platform supports it** | No bridge-style namespace isolation; cannot use published `ports` |
| `network_mode: "bridge"` | Docker Engine's default bridge network, mainly on Linux | Not equivalent to a user-defined Compose network; service-name DNS is not auto-provided like custom networks |
| `network_mode: "service:web"` | Shares network namespace with service `web`'s container | Sidecar can use `127.0.0.1` to reach `web` |
| `network_mode: "container:<name-or-id>"` | Shares namespace with an existing specific container | Depends on container identity/lifecycle; usually less reproducible than referencing a service |

If you see another string like a custom network name, do not assume every daemon supports it as a mode. In Compose, **`networks` is the explicit and portable way to join user-defined networks by name**.

### 3.1. Do Not Use `network_mode` and `networks` Together

Example of an **invalid Compose model**:

```yaml
services:
  probe:
    image: alpine:3.20
    network_mode: "none"
    networks:
      - internal

networks:
  internal: {}
```

Because `network_mode` already specifies how the network namespace is set up, Compose **forbids** declaring `networks` on the same service. This is a modeling error to fix, not an option pair where one overrides the other.

If you want the service to attach to `internal` and get service-name DNS, **remove `network_mode`**. If you need `none`, **remove `networks`** and accept having no Compose network connectivity.

## 4. Default Mode vs. `bridge`: Don't Confuse the Two Bridges

### 4.1. A Compose Project's Default Network

When no network is declared, Compose creates a project-specific default network. With Linux containers this is typically a **user-defined bridge network**, supporting DNS between services sharing the network:

```yaml
name: example-net

services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  db:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

In this example stack, `api` can resolve `db`. Docker's DNS uses service/container names and network aliases; when a service is replaced, applications should re-resolve by name rather than holding an old IP forever. If two services share no network and lack an appropriate route, name-based DNS between them will not work automatically.

### 4.2. `network_mode: "bridge"` Means Something Different

On Linux Docker Engine, the string `bridge` normally refers to the **Docker daemon's default `bridge` network** (the pre-existing bridge), not the user-defined network Compose creates per project. Containers on the default `bridge` alone do not receive **automatic service-name DNS** like user-defined networks above.

Do not configure:

```yaml
services:
  api:
    image: alpine:3.20
    network_mode: "bridge"
    command: ["sleep", "3600"]
```

and expect `api` to automatically resolve every other service in the project by name. Choosing Compose's default network or explicit `networks` makes DNS, segmentation, and lifecycle far easier to control.

**Platform warning:** Driver names and network modes on Windows containers do not necessarily match Linux `bridge`. Do not treat `bridge` as a configuration that behaves identically everywhere.

## 5. `network_mode: "none"`: No Network Connectivity, Not an Absolute Sandbox

`none` places the container in a network namespace without normal network attachments to Compose networks, the Internet, or other services. On Linux, loopback `lo` usually remains for intra-namespace communication.

```yaml
services:
  offline-task:
    image: alpine:3.20
    network_mode: "none"
    command: ["sh", "-c", "echo 'offline task finished'"]
```

Suitable use cases:

- Tasks processing input files already inside the image or a volume, needing no external service calls.
- An offline analysis step in CI aimed at eliminating outbound network paths.
- Testing whether an application accidentally depends on networking, when workflows permit such testing.

**Important limitations:**

- `none` prevents the container from calling `database`, `cache`, or registries at runtime over normal networking. `depends_on` only orchestrates lifecycles; it creates no network route.
- The container **can still read/write files** in volumes and bind mounts, and still retains whatever CPU/RAM/processes and capabilities you grant. This is not complete data isolation.
- If a program requires DNS, remote authentication, package updates, or license servers at runtime, it will fail.
- Image building is a separate phase: setting `network_mode: "none"` on a **runtime service** does not automatically isolate `RUN` instructions during **build**; builds have their own networking controls.

The continued presence of `/etc/resolv.conf` does not prove the container can reach DNS; verify the network mode and run a suitable connectivity test. Do not rely on cached DNS results to conclude a container has external access.

## 6. `network_mode: "host"`: Trading Isolation for the Host Network Stack

### 6.1. On Linux Docker Engine

When Docker Engine on Linux supports host networking, the container shares **the host's network namespace**:

```yaml
services:
  telemetry:
    image: alpine:3.20
    network_mode: "host"
    command: ["sleep", "3600"]
```

This example only illustrates the mode and starts no listener. If a program in a host-mode container listens on TCP port `9090` on a permitted interface, that port belongs directly to the host network stack—no host port publishing is needed or **possible** as in bridge mode.

Consequences:

- `127.0.0.1` inside a host-mode container points to the host's loopback **in the corresponding Linux Engine environment**, not a bridge container's loopback.
- Ports bound by the app can directly collide with other processes or host-mode containers on the host.
- Firewalls, bind address rules, and host network permissions must be evaluated just like deploying a process directly on the host.
- The service gets no dedicated bridge container IP and does not automatically join Compose user-defined networks to resolve `api`/`database` via standard service DNS.
- Sharing the network namespace **does not mean** sharing all other namespaces or having host root privileges, though it removes an important layer of network isolation.

### 6.2. `host` Cannot Be Combined with `ports`

**Do not write:**

```yaml
services:
  web:
    image: nginx:alpine
    network_mode: "host"
    ports:
      - "18090:80"
```

Port publishing only makes sense when Docker must bridge a **host port** to a **container port** in a different network namespace. With host networking, `ports` is incompatible and may be rejected by Compose or the daemon. Remove `ports`; if genuinely running in host mode, configure the application itself to listen on the **desired host port**.

For example, the default Nginx image listens on `80`. Changing a Compose port mapping to `18090:80` will **not** make host-mode Nginx listen on `18090`. You must change Nginx's own configuration and verify the port is free.

### 6.3. Docker Desktop on Windows/macOS Is Not Traditional Linux Host Networking

On Docker Desktop, Linux containers run inside a virtualized Linux environment. The Linux Engine concept of "host" **should not be mechanically equated** to the entire Windows/macOS network stack. Docker Desktop versions that support host networking (starting from the 4.34 line, when the corresponding feature setting is enabled) provide TCP/UDP exchange at the appropriate network layer, yet **have limitations** compared to sharing the host network namespace of a native Linux Docker Engine.

Before using `network_mode: host` on Desktop:

1. Verify your version and that the **host networking** feature is enabled in Docker Desktop.
2. Confirm you are running **Linux containers** and the feature is supported under your current security setup.
3. Read Desktop's documented limits on TCP/UDP connections, binding specific IPs, and accessing host network interfaces; do not expect direct control over every Windows or macOS interface/route.
4. Test on the actual target machine and verify ports/bind addresses, rather than relying on an example working on native Linux.

Enhanced Desktop isolation features may also be incompatible with host networking; always check documentation for your exact Docker Desktop version when designing environments.

### 6.4. Windows Containers and Rootless Docker

- **Windows containers:** use Windows network stacks/drivers such as NAT/transparent/l2bridge in supported environments. Do not assume Linux `network_mode: host` exists or that `bridge` has the same meaning. Check your Windows version, container isolation mode, Docker daemon networking, and Windows container networking docs.
- **Rootless Docker:** the daemon and networking components run in a different user/network namespace context than rootful Docker Engine. A mode named `host` may **not equal** full access to the physical host's network stack as you might expect. Verify actual connectivity, port publishing behavior, and rootless networking limitations.
- **Remote Docker context / CI:** "host" means the machine/daemon **running the containers**, not necessarily the laptop where you type commands. `localhost` in host mode on a remote daemon does not point back to the Docker CLI user's laptop.

**Recommendation:** When the goal is merely letting a bridge container reach a service running on your development machine, first evaluate `host.docker.internal` on Docker Desktop or explicit `host-gateway` mapping on Linux Engine instead of switching the entire service to host mode. Those mechanisms have platform requirements and are **not** Compose service DNS names.

## 7. `network_mode: "service:<name>"`: Sidecar Sharing Another Service's Network

This is one of the most commonly misunderstood modes. Suppose a sidecar needs to probe `web`'s HTTP endpoint at `127.0.0.1:80`. You can declare:

```yaml
services:
  web:
    image: nginx:alpine

  sidecar:
    image: alpine:3.20
    network_mode: "service:web"
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_started
```

Compose configures `sidecar` to share **the network namespace of the `web` service's container**. When `web` listens on port 80 on an appropriate interface, processes inside `sidecar` can connect to `http://127.0.0.1:80`. Two processes in separate containers see **the exact same IP/port space**.

### 7.1. Consequences for `localhost`, Ports, and IP Addresses

```text
Compose Project
   |
   +-- web container
   |    +-- Network namespace N
   |    +-- Nginx listening on 0.0.0.0:80
   |    +-- Can publish host 18090 -> N:80
   |
   +-- sidecar container
        +-- network_mode: service:web
        +-- SHARES Network namespace N
        +-- wget http://127.0.0.1:80 -> web's Nginx
        +-- NO independent network namespace/IP/ports
```

- `sidecar`'s `localhost` and `web`'s `localhost` belong to **the same network namespace**.
- Programs in the two containers will collide if both attempt to bind the same TCP/UDP port on the same address.
- **Port publishing must be configured on the namespace-owning service** (`web` here). Do not try declaring separate `ports` on the namespace-sharing sidecar; Docker does not support publishing ports on a container using `container:...` namespace sharing.
- `sidecar` **cannot declare its own `networks`** because it uses `network_mode`. If `web` joins multiple networks, `sidecar` shares `web`'s existing network stack rather than creating separate network attachments.
- Sharing a network namespace does not automatically share filesystems. To share files, logs, or filesystem sockets, mount shared volumes or appropriate IPC mechanisms.

### 7.2. Startup Order and Owner Service Lifecycle

For `sidecar` to reference `web`'s namespace, the `web` container must exist/run appropriately. `depends_on` helps Compose order startup; if the sidecar needs the endpoint to be ready, consider `condition: service_healthy` with a real `web` healthcheck.

**However, `depends_on` does not guarantee permanent stability.** If `web` is recreated, the old network namespace may no longer match the new `web` container's namespace. A running sidecar may remain attached to the old container's namespace or lose access to the service as expected; you must manage **coordinated recreate/restart** and verify runtime state whenever the owner is replaced.

Because service-name referencing resolves to a specific container, do not assume `network_mode: "service:web"` behaves cleanly when **`web` has multiple replicas**, scales dynamically, or deploys distributedly. This sidecar pattern fits **one-to-one** relationships with explicitly controlled lifecycles best.

### 7.3. When Should It Be Used?

- Monitoring/testing agents needing to reach endpoints bound only to loopback inside an application's namespace.
- Helper sidecars requiring the exact same port/IP space as the main process.
- Scenarios simulating a sidecar model in test environments, within single-host Docker Compose limits.

If you merely need `api` to call `database:5432`, **do not use `service:database`**. Two containers on the same user-defined Compose network already have service DNS and connectivity while keeping independent namespaces.

## 8. `network_mode: "container:<name-or-id>"`: Sharing by Specific Container

Example:

```yaml
services:
  inspector:
    image: alpine:3.20
    network_mode: "container:existing-target"
    command: ["sleep", "3600"]
```

`existing-target` here is an **actual container name**, not automatically interpreted as a Compose service. Docker must find that container to attach to its network namespace; if it does not exist or is incompatible, `inspector` cannot be created/started.

Comparison:

| Criterion | `service:web` | `container:existing-target` |
|---|---|---|
| Reference method | By **Compose service name** | By **container name or ID** |
| Reproducibility within project | Better when Compose manages the owner and dependencies | Fragile when names/IDs change or owner is externally managed |
| Lifecycle when owner recreates | Needs coordinated sidecar/owner handling | Even more sensitive to the specific target container being replaced |
| Service DNS and port publishing | Uses owner's namespace; no separate networks | Same, uses the designated container's namespace |

Never use `container:<name>` as a substitute for DNS when two services simply need to talk. This mode is meant for cases requiring **true network namespace sharing** where you control container identity.

## 9. Decision Matrix by Goal

| Goal | Configuration to consider first | Why |
|---|---|---|
| API calls PostgreSQL/Redis by service name | Omit `network_mode`, use default network or `networks` | Service-name DNS, independent namespaces, easy to scale |
| Frontend needs to talk to API on a separate network | Declare `networks` explicitly | Controls network membership and aliases |
| Job processes offline data with no network needed | `network_mode: "none"` | Eliminates runtime network connectivity |
| Sidecar must reach a service's loopback listener | `network_mode: "service:web"` | Shares namespace so `localhost` is the same |
| Tool depends directly on the Linux host network stack | `network_mode: "host"` where platform supports it | Bypasses Docker bridge/NAT; requires security and port evaluation |
| Need to enter the network of a specific externally managed container | `network_mode: "container:<id/name>"` | Shares the fixed target's namespace |
| Container needs to reach a service on the dev machine | Consider `host.docker.internal` or supported host gateway | Usually less intrusive than host mode; preserves Compose networking |
| Segment public/private networks across services | `networks` with multiple networks and `internal` if appropriate | Clear traffic paths; `network_mode` doesn't replace segmentation |

**Key trade-off:** `host` and namespace-sharing modes reduce network/port isolation. They are **not default options to "make things faster"** or universal fixes for DNS errors. For most development and testing stacks, user-defined Compose networks are the easiest to maintain and reproduce.

## 10. Lab: Distinguishing DNS, Shared `localhost`, and `none`

This hands-on lab uses **Linux containers** with `nginx:alpine` and `alpine:3.20`. It requires no host mode, making it portable across Docker Engine/Desktop environments supporting Linux containers. No passwords, tokens, or persistent data are used.

### 10.1. Create the `compose.yaml` File

Create directory `compose-network-mode-lab` and put this file inside:

```yaml
name: network-mode-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18090:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 8

  client:
    image: alpine:3.20
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_healthy
    # No network_mode -> shares default network with web.

  sidecar:
    image: alpine:3.20
    command: ["sleep", "3600"]
    network_mode: "service:web"
    depends_on:
      web:
        condition: service_healthy
    # No separate networks/ports.

  isolated:
    image: alpine:3.20
    command: ["sleep", "3600"]
    network_mode: "none"
```

**Four distinct subjects:**

- `web`: Nginx serving HTTP on port 80 and published on host loopback `18090`.
- `client`: container with its own namespace on the **default Compose network**, calling `web` via service-name DNS.
- `sidecar`: container **sharing `web`'s network namespace**, calling Nginx at `127.0.0.1:80`.
- `isolated`: joins no Compose network; uses `none` to observe isolated connectivity.

If port `18090` on your host is occupied, change the host port **in `web.ports`** without changing container port 80 that Nginx listens on.

### 10.2. Validate Model and Start Up

In the directory containing `compose.yaml`:

```bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
```

`docker compose config --quiet` catches modeling errors such as declaring both `networks` and `network_mode` on one service. `up -d` creates containers; `depends_on.condition: service_healthy` waits for `web` to be evaluated healthy before dependents start.

If a minimal Nginx image variant lacks `wget`, the illustrative healthcheck may fail because **the tool is missing** rather than due to networking. With alternative tags or custom images, adjust the healthcheck to match tools available in the image.

### 10.3. Test Service-Name DNS from `client`

```bash
docker compose exec -T client sh -c 'wget -T 3 -q -O /dev/null http://web/ && echo "SERVICE_DNS_AND_HTTP_OK"'
```

Expected `SERVICE_DNS_AND_HTTP_OK`: `client` resolves `web` on the default network and connects to container port 80.

Next check:

```bash
docker compose exec -T client sh -c 'if wget -T 2 -q -O /dev/null http://127.0.0.1/; then echo "UNEXPECTED_LOCAL_SERVER"; else echo "LOCALHOST_IS_CLIENT"; fi'
```

Expected `LOCALHOST_IS_CLIENT` because `client` is **not** running Nginx on its own loopback. This assumes nothing else listens on port 80 inside `client`, which holds in this lab.

### 10.4. Test Shared Loopback from `sidecar`

```bash
docker compose exec -T sidecar sh -c 'wget -T 3 -q -O /dev/null http://127.0.0.1/ && echo "SHARED_LOOPBACK_OK"'
```

Expected `SHARED_LOOPBACK_OK`: in `service:web` mode, `127.0.0.1:80` belongs to the exact same network namespace where Nginx listens. This is the clearest contrast with `client`.

**Do not misinterpret:** `sidecar` does not become a process inside the `web` container and does not share `web`'s filesystem. Running `docker compose exec sidecar ...` still executes inside the `sidecar` container.

### 10.5. Test `none`

```bash
docker compose exec -T isolated sh -c 'if wget -T 2 -q -O /dev/null http://web/; then echo "UNEXPECTED_CONNECTED"; else echo "ISOLATED_FROM_COMPOSE_NETWORK"; fi'
```

Expected `ISOLATED_FROM_COMPOSE_NETWORK` because `isolated` joins no Compose network and has no network route. The test is designed to **require no Internet connectivity**; it probes only the project's `web` service.

You can inspect routes in Linux environments:

```bash
docker compose exec -T isolated sh -c 'cat /proc/net/route'
```

Under `none`, you do not expect routes to Compose networks as in `client`; exact output depends on kernel and environment. Reading routes only aids diagnostics and does not replace application-specific checks.

### 10.6. Inspect Each Container's Actual Network Mode

Get each container ID:

```bash
docker compose ps -q web
docker compose ps -q client
docker compose ps -q sidecar
docker compose ps -q isolated
```

Replace `CONTAINER_ID` below with one of the IDs retrieved:

```bash
docker inspect --format '{{.HostConfig.NetworkMode}}' CONTAINER_ID
```

Expected:

- `isolated` shows `none`.
- `web` and `client` show the project-attached network.
- `sidecar` may show `container:<ID-of-web>` in Docker metadata, because Compose resolved the `service:web` reference to a specific container. Inspect output does **not** necessarily preserve the literal YAML string `service:web`.

For services using standard Compose networks, also inspect:

```bash
docker compose ps
docker network ls
```

Do not hardcode assumptions about exact network names: Compose project names change prefixes, and network IDs/IPs can change on recreation.

### 10.7. Verify Published Host Port and Clean Up

```bash
docker compose port web 80
```

On the host, call the corresponding URL if port mapping is active:

```bash
curl -I http://127.0.0.1:18090
```

In PowerShell use `curl.exe -I http://127.0.0.1:18090` to avoid the `curl` alias in some versions.

Finally:

```bash
docker compose down
```

`down` stops and removes containers and Compose-managed project networks. This lab uses no persistent volumes; in projects with databases, never blindly add `--volumes` when data must be preserved.

## 11. Diagnostic Workflow When "It Won't Connect"

### 11.1. Start from the Model, Not from `ping`

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --tail=100
```

Check:

1. Is the service using `network_mode` or `networks`? Are any fields conflicting per schema?
2. Do source and target services **share a network**, or are they intentionally using `service:<name>` to share a namespace?
3. What port is the target process actually listening on? Is it bound to `127.0.0.1` or `0.0.0.0`, and in which namespace?
4. Should the client call **service name + container port** or **host address + published port**?
5. Is the dependency ready? Is the healthcheck meaningful?
6. What daemon and container OS are running? Are `host`/`bridge` modes supported on that platform?

**`ping` is not an adequate HTTP or TCP test.** ICMP may be blocked or `ping` may be absent from minimal images. Prefer probing the application's actual port/protocol with `curl`, `wget`, `nc`, or whatever suitable tool exists in the image.

### 11.2. Distinguish DNS, Network Path, and Application

| Symptom | Reasoning direction | How to verify |
|---|---|---|
| `Could not resolve host: database` | Wrong DNS name, no shared network, or using `host`/`none`/default `bridge` without service DNS | Check `networks`/`network_mode` and service names; test resolution from source container |
| `Connection refused` | Target resolved and reachable, yet no listener on that IP/port, or rejected | Check actual port, bind address, process, and healthcheck |
| `Connection timed out` | Target unreachable, firewall/routing, or unresponsive service | Check network attachments, routes, policies, and endpoint |
| `localhost` works in `web` yet fails in `client` | Containers on networks normally have separate namespaces | Use `web:PORT` from `client` instead of `localhost` |
| `localhost` works from `sidecar` yet not from `client` | `sidecar` has `network_mode: service:web` | Likely expected behavior; check namespace owner |
| Host port not behaving as expected in `host` mode | `ports` is unused with host namespace | Configure the app's own listening port or switch back to bridge mode and publish ports |
| `port is already allocated` | Two processes using the same host port or same network namespace | Inspect listeners, published ports, and host/sidecar services |
| `network_mode: host` works on Linux yet fails on Desktop/Windows | Platform/daemon OS differences | Check container mode, Desktop/Engine version, and host networking setting |
| `network_mode: service:web` fails after owner recreate | Sidecar still bound to old namespace or recreate order mismatched | Coordinate recreating sidecar after owner; check `docker inspect` |
| `none` has `/etc/resolv.conf` yet cannot call services | Existence of DNS file does not mean network path exists | Check mode, routes, and test actual application connection |

### 11.3. Host Networking and Security

If you must use `host`:

- Audit ports, bind addresses, firewalls, access policies, and other host processes before deploying.
- Do not assume the app listens only on `127.0.0.1`; it might bind `0.0.0.0` and become reachable across more interfaces than intended.
- Do not assume host mode on Docker Desktop or rootless behaves identically to native Linux; verify on the actual target environment.
- Never grant `privileged`, `cap_add: NET_ADMIN`, or sensitive mounts just to "fix" a network error without knowing the cause. Those changes widen system privileges and will not fix a wrong service DNS name.
- On CI runners shared by multiple jobs, host port collisions can make builds/tests non-reproducible. User-defined networks with controlled published ports are usually far better.

## 12. Common Misconceptions

### 12.1. "With `depends_on`, pinging the service name will work"

False. `depends_on` coordinates startup order/conditions; it does not add network attachments, undo `none`, or turn a host namespace into a Compose network. Two services must have **valid network connectivity** first; readiness comes after.

### 12.2. "`network_mode: host` makes every service resolve each other's names"

False. Host mode uses the host network stack and does not automatically join user-defined Compose networks or get service-name DNS like Compose network containers. It often makes service-name DNS errors more confusing.

### 12.3. "`ports` is required for containers to call each other"

False. Containers on the same user-defined network connect directly to **container ports** by service name. `ports` is only needed to publish ports to the host or outside the network. Opening ports does not connect two services sitting on separate networks.

### 12.4. "A sidecar using `service:web` can be treated as the same container"

False. Only **the network namespace** is shared. Sidecar and `web` remain separate containers with potentially distinct images, processes, filesystems, lifecycles, and healthchecks. If the owner is replaced, inspect the sidecar's namespace binding.

### 12.5. "`network_mode: none` guarantees a completely safe sandbox"

False. It restricts only standard runtime network connectivity of the container. Volumes, bind mounts, filesystem permissions, secrets, process capabilities, and other IPC interfaces still require separate evaluation.

### 12.6. "Host mode works on Docker Desktop, so it deploys identically to Windows containers"

False. Docker Desktop running Linux containers and native Windows containers are completely different environments. Check **daemon/container OS**, networking features, and version limitations before selecting a solution.

## 13. Checklist for Choosing `network_mode`

- [ ] I identified the **actual need**: normal service communication, network isolation, host networking, or namespace sharing.
- [ ] If services just need to call each other by name, I prefer the default network or explicit `networks`, avoiding `network_mode`.
- [ ] I never declare both `network_mode` and `networks` on the same service.
- [ ] With `none`, the application and healthcheck require no external network; volumes and permissions are audited separately.
- [ ] With `host`, the platform/daemon supports it, `ports` is omitted, and bind addresses, port collisions, firewalls, and security are evaluated.
- [ ] With `service:<name>` or `container:<id/name>`, I understand `localhost`/ports are shared while filesystems, PIDs, and lifecycles are not.
- [ ] I control startup order and coordinated owner/sidecar recreation rather than assuming automatic recovery when the owner changes.
- [ ] I do not depend on fixed container IPs or DNS behavior of Docker's default `bridge`.
- [ ] I verified the target runtime environment: Linux Engine, Desktop, Windows containers, or rootless.
- [ ] I use `docker compose config --quiet`, `docker inspect`, and concrete TCP/HTTP probes instead of `ping` alone.
- [ ] I do not use host mode or excessive privileges to mask a simple DNS, port, or healthcheck mistake.
- [ ] I kept deployment/testing reproducible across local machines, CI, and integration environments.

**Self-Check Questions**

1. Why does a TCP connection to `database:5432` work from service `api` on the default network, whereas connecting to `localhost:5432` inside `api` does not reach `database`'s PostgreSQL?
2. When is `network_mode: "none"` appropriate, and why does it not automatically clean or protect data stored on named volumes?
3. Why shouldn't `network_mode: "host"` be paired with `ports`? To change the listening port, where must the change be made?
4. Why is `network_mode: "bridge"` not equivalent to a Compose user-defined network regarding service-name resolution?
5. With `sidecar` using `network_mode: "service:web"`, which container's port space does `127.0.0.1:80` target? Does `sidecar`'s filesystem automatically become `web`'s filesystem?
6. When `web` is recreated while `sidecar` keeps running, what must be checked before assuming `sidecar` still connects properly?
7. What conditions must be checked when a `host` configuration runs on Linux Engine yet fails on Docker Desktop?
8. You want `api` to call `database` in CI by service name and container port: should you choose `network_mode` or `networks`, and why?

## Official References

- [Compose file reference — services: network_mode](https://docs.docker.com/reference/compose-file/services/#network_mode)
- [Compose file reference — services: networks](https://docs.docker.com/reference/compose-file/services/#networks)
- [Compose file reference — networks](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Engine — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker Engine — Host network driver](https://docs.docker.com/engine/network/drivers/host/)
- [Docker Engine — None network driver](https://docs.docker.com/engine/network/drivers/none/)
- [Docker Desktop — Host networking](https://docs.docker.com/engine/network/drivers/host/#docker-desktop)
- [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Engine — Networking with Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/container-networking/architecture)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)

**Key Takeaway:** `network_mode` determines **which network namespace a container uses**, not simply picking a network name. For typical multi-service connectivity, use **Compose networks + service-name DNS**. Only switch to `none`, `host`, or namespace sharing when there is a clear requirement and you have evaluated ports, DNS, lifecycles, isolation level, and platform support on the exact runtime environment.
