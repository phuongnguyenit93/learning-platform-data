# Testing Host Connectivity and Network Mode Support Across Platforms

An application running in Docker Compose may reach the `db` service via hostname `db`, yet fail when using `localhost` to reach an API running on the developer machine. On Docker Desktop, `host.docker.internal` may solve this; on plain Linux Docker Engine, that name may not exist unless you declare a mapping. In another case, a user sets `network_mode: host` expecting the app on macOS or Windows to inherit the physical machine's network namespace like on Linux, yet behavior is not equivalent across platforms and container modes.

These errors are especially confusing when moving a dev/integration testing stack across **Linux Docker Engine, Docker Desktop macOS, Docker Desktop Windows with WSL2, Docker Engine installed directly inside WSL2**, or a **remote Docker daemon**. The `compose.yaml` file may be valid on every machine while networking, DNS, host ports, firewalls, and host reachability differ.

This lesson belongs to the **Platform Differences** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to pinpoint **which host**, **which network namespace**, and **which method** the platform supports, then verify layer by layer: Docker context, container DNS, listening ports, routing, port publishing, and firewalls. You will practice a Compose lab with an HTTP service, a `probe` container, and an HTTP server running on the host, then compare connecting via service name, `host.docker.internal`, `extra_hosts: host-gateway`, and the `network_mode: host` option.

> **Scope and safety:** Examples assume Linux containers via Docker Compose V2. Host networking on Docker Desktop depends on version and enabled options, and **is not equivalent by default to native Linux host networking**. The lesson describes commands for learners to run on authorized test machines/VMs; STEP 4 does not run Docker runtime. Do not use production daemons, do not disable machine-wide firewalls, and do not expose HTTP servers holding sensitive data just to test connectivity.

## 1. Four Connection Directions, Four Different Addresses

A very common mistake is treating `localhost`, `host.docker.internal`, Compose service hostnames, and the server's IP as four ways of writing the same destination. **They are not equivalent.**

```text
       Dev machine / machine running Docker CLI
       ┌─────────────────────────────────────────┐
       │ HTTP host app :18083                    │
       │                                         │
       │  Docker Engine / Docker Desktop VM      │
       │  ┌─────────────────────────────────────┐│
       │  │ Compose project                    ││
       │  │                                     ││
       │  │ [probe] ─── http://web:80 ──► [web] ││
       │  │    │                               ││
       │  │    ├─ 127.0.0.1 → probe itself     ││
       │  │    │                               ││
       │  │    └─ host.docker.internal ─────────┼┼─► host app :18083
       │  └─────────────────────────────────────┘│
       │                                         │
       │  localhost:18084 ── published port ──► web:80
       └─────────────────────────────────────────┘
```

| Where are you calling from? | Where do you want to reach? | Address to try | Conditions |
| --- | --- | --- | --- |
| Container `api` | Container `db` on same Compose network | `db:5432` | Both on shared network; DB server listens on appropriate interface |
| Container `probe` | Container `web` in same project/network | `http://web:80` | Compose network service-name DNS works |
| Container `probe` | Process on the **Docker host** | `http://host.docker.internal:18083` | Desktop provides this name; Linux Engine needs proper mapping |
| Host machine | Container `web` with published port | `http://127.0.0.1:18084` | `ports` binds host loopback, daemon local or forwarded properly |
| Container using native Linux `network_mode: host` | Process on the Linux host | `http://127.0.0.1:18083` | Container shares host network namespace on Linux Engine |
| CLI machine | Docker daemon on another machine | Depends on network/VPN/SSH tunnel and **remote host** address | Laptop's `localhost` does not become remote localhost |

**Quick rule of thumb:** `localhost` means **the calling process's own network namespace**. In a standard bridge container, `127.0.0.1` is the container's loopback, **not the host** and not a neighbor container. In a Linux container genuinely using host network mode, that namespace is the host, so the meaning of `localhost` changes.

### The Docker CLI Host Is Not Always the Docker Daemon Host

When running `docker --context qa-ssh compose ...`, the Docker CLI may be on your laptop while the daemon runs containers on the QA machine. Here, the container's "host" is **the machine hosting the QA endpoint's Docker daemon/VM**, **not automatically the laptop typing commands**. `host.docker.internal` or `host-gateway` (if present) points toward the host side of the **daemon running the container**, not a magic way to locate your laptop over the Internet.

## 2. Platform Support Table: Read Before Editing Compose

| Platform running Docker Engine | Bridge container calling service hostname | Container calling host via `host.docker.internal` | `network_mode: host` | Practical notes |
| --- | --- | --- | --- | --- |
| **Native Linux Docker Engine**, rootful | Yes on user-defined Compose network | Often needs `extra_hosts: ["host.docker.internal:host-gateway"]` or proper host routing | **Yes**, shares host network namespace | Linux firewall, bridge gateway, rootless, and daemon config can alter routes |
| **Docker Desktop macOS**, Linux containers | Yes | Special name provided by Desktop | Depends on Desktop version and enabled host networking feature; has limits | Containers run inside a Linux VM; does not mean direct Darwin network namespace |
| **Docker Desktop Windows + WSL2 backend**, Linux containers | Yes | Special name provided by Desktop | Depends on Desktop version/feature; not uniform across all Windows network modes | Windows host, WSL2 distro, and Linux VM are separate layers |
| **Docker Engine installed natively inside WSL2 distro** | Yes per Linux Engine | **Do not** assume Desktop behavior; needs mapping/route like Linux | Shares **WSL2 Linux instance** host namespace, not automatically Windows namespace | Depends on WSL2 NAT/mirrored networking and Windows firewall |
| **Remote Linux Engine via SSH/TCP** | Yes on remote daemon's network | If mapped, target is the **remote Engine host** | Yes per remote Linux Engine capabilities | Docker context determines target host; port publishing also occurs on remote host |
| **Windows containers / Windows Engine mode** | Follows Windows networking drivers and specific support | Do not infer from Linux container guides | Do not assume `network_mode: host` matches Linux | Check Windows containers docs and environment's network drivers |

**Do not treat this table as an absolute version contract.** Docker Desktop changes networking capabilities across releases and settings; rootless Engine, VPNs, firewalls, enterprise policies, and WSL2 network modes affect outcomes. When a feature does not work, check **Engine/Compose version, container OS mode, and enabled features** before redesigning the entire architecture.

### Identify Platform/Runtime Before Testing

```bash
docker context show
docker compose version
docker version
docker info --format 'os={{.OSType}} platform={{.OperatingSystem}} engine={{.ServerVersion}}'
```

`docker info` describes the **connected Engine**, not necessarily the laptop's OS. Docker Desktop can report a Linux Engine even though the physical host is Windows/macOS. When using a remote context, also record the endpoint:

```bash
# Replace qa-ssh with an existing context you are authorized to inspect.
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'

docker --context qa-ssh info \
  --format 'name={{.Name}} os={{.OSType}} engine={{.ServerVersion}}'
```

Do not switch Docker contexts or send `up`/`down` just because `info` prints a name resembling "dev." For real environments, cross-check the approved endpoint/daemon identity.

## 3. `host.docker.internal` and `gateway.docker.internal` on Docker Desktop

Docker Desktop provides special DNS names to bridge containers inside the Linux VM and the host machine:

- `host.docker.internal`: commonly used when a **container needs to call a service running on the host**.
- `gateway.docker.internal`: used to identify the **Docker Desktop VM/network gateway** per Desktop's mechanism. It is **not** an arbitrary alias for every HTTP service running on your laptop.

For instance, if an API runs directly on the dev machine listening on TCP port `18083`, a container can try:

```bash
curl --noproxy '*' -v \
  http://host.docker.internal:18083/probe.txt
```

This syntax runs **from a container environment that has curl**; running it verbatim on the host shell may yield different DNS behavior and does not prove the container-to-host path. In the lab, we will call it from the `probe` service via `docker compose run`.

### Special Names Are Not Universal Across Every Docker Engine

On plain Linux Docker Engine, `host.docker.internal` is often not automatically defined like in Docker Desktop. You may see:

```text
curl: (6) Could not resolve host: host.docker.internal
```

This is a **DNS mapping error**, not yet a TCP, host server, or firewall failure. You must add the name via `extra_hosts` or design a different network connection; **do not** alter the `db` Compose service hostname.

### When DNS Resolves Yet Still Returns "Connection refused"

Suppose `host.docker.internal` resolves to a routable IP, yet the host app only binds `127.0.0.1:18083`. On a Linux Engine bridge, containers call the **host gateway IP**, not loopback, so a loopback-only socket **does not accept connections at the gateway IP**.

Check from the host itself:

```bash
# Linux host: inspect TCP listeners; privileges may be needed for process names.
ss -lnt
```

On macOS:

```bash
lsof -nP -iTCP:18083 -sTCP:LISTEN
```

On Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 18083 -State Listen
```

If the host process listens only on `127.0.0.1`, decide **whether it is permitted to listen on a container-reachable interface**. In the lab we use `0.0.0.0` for testing, though `0.0.0.0` can also make the service listen on the LAN: keep firewall active, use dummy data only, and stop it once done. For production, bind a specific interface, apply ACLs, or design an explicit service endpoint rather than opening the whole host.

## 4. Linux Docker Engine: Using `extra_hosts` and the Special `host-gateway` Value

On Linux Docker Engines supporting `host-gateway` (Docker Engine 20.10+), you can inject `host.docker.internal` into the container's `/etc/hosts` via Compose:

```yaml
services:
  probe:
    image: curlimages/curl:8.11.1
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

`host-gateway` is a **special value interpreted by Docker Engine** as the host gateway address per daemon configuration. It is **not** a static IP address and **does not** indicate the host app is definitely listening on that IP. The entry goes into container host config; it does not open ports, disable firewalls, or turn host loopback into container loopback.

### Do Not Hard-Code `172.17.0.1` as Universal Truth

Many old tutorials write:

```yaml
# ANTI-PATTERN HARD TO REPRODUCE: IP assumed from one host.
extra_hosts:
  - "host.docker.internal:172.17.0.1"
```

`172.17.0.1` is often the `docker0` bridge on some rootful Linux Docker Engines, yet can differ when the daemon configures custom subnets, runs rootless, Docker Desktop, WSL2, or a remote Engine. Even when a project's network has another gateway, `host-gateway` does not necessarily equal the current gateway of every Compose network; it is based on daemon configuration.

To inspect the actual mapping from a container, use DNS/host lookup or `curl -v` and inspect `/etc/hosts`:

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

This command belongs to the lab created in Section 7. `curl -v` prints the resolved address and TCP/HTTP outcome; if a rootless/custom daemon's network does not reach the host along the expected path, check gateways, firewalls, and actual Engine config rather than just changing the alias again.

### When to Use `extra_hosts` and When Not To

| Case | Recommendation |
| --- | --- |
| Docker Desktop with Linux containers | Test built-in `host.docker.internal` first; do not override the special mapping with a guessed IP |
| Native Linux Docker Engine supporting `host-gateway` | Use `extra_hosts` inside a Linux-specific override file |
| Older Engine not understanding `host-gateway` | Upgrade if permitted, or use an environment-provided explicit endpoint/gateway; do not rely on hard-coded IPs |
| Two services on the same Compose network | Call the **service name**, e.g., `http://web:80`; do not loop out via the host |
| Connecting to a real host database | Configure URL, TLS, firewall, least privilege, and explicit endpoint; `host.docker.internal` is only part of the problem |

In a repository used across both Linux and Docker Desktop, keep the **base Compose file platform-independent** and place Linux mappings in an override. That way Desktop is not forced into a route suited only to Linux Engine.

## 5. `ports` Is Host → Container, Not Container → Host

Example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18084:80"
```

This mapping means **host TCP port 18084 → container port 80**, within platform and network policy limits. It does not let a container connect to a **service running on host port 18083**; that is the reverse direction and requires host routing/mapping as discussed earlier.

Three call paths not to swap:

```text
Container probe → container web:
    http://web:80

Docker host → container web with published port:
    http://127.0.0.1:18084

Container probe → process running on Docker host:
    http://host.docker.internal:18083
    (requires proper DNS/mapping, host listener, and firewall)
```

A Compose service can listen on an internal port **without** declaring `ports`. Containers sharing a user-defined bridge network still communicate by service name when processes listen on the right interface. Nor is `expose` a way to create mandatory firewall rules for internal traffic.

### Fixed Host Ports and Multiple Replicas

If `web` has two replicas both trying to bind `127.0.0.1:18084` on the **same host**, port collision can occur. For multiple backend replicas, use internal ports and an appropriate gateway/load balancer. This is independent of `host.docker.internal`, which addresses the container → host direction.

### On a Remote Docker Context, Host Ports Belong to the Remote Host

`docker --context qa-ssh compose up -d` with mapping `127.0.0.1:18084:80` publishes the port on the **QA Docker daemon machine**, not guaranteeing `curl http://127.0.0.1:18084` on your laptop reaches it. To access it, use a valid network mechanism like an approved VPN, ingress, or SSH tunnel; do not change the bind address to `0.0.0.0` just to work around target-machine confusion.

## 6. `network_mode: host`: Meaning, Benefits, and Limitations

On native Linux Docker Engine, `network_mode: host` lets a container share the **Linux host's network namespace**, instead of creating a dedicated bridge/NAT interface for the container:

```yaml
services:
  netprobe:
    image: alpine:3.20
    network_mode: host
    command:
      - sh
      - -ec
      - "wget -qO- http://127.0.0.1:18083/probe.txt"
```

With true Linux host networking, `127.0.0.1:18083` inside the container targets the listener on the **Linux host**. This differs sharply from bridge mode, where `127.0.0.1` always belongs strictly to the container. However, **host networking is a network-architecture choice**, not a blanket fix for `host.docker.internal` DNS issues.

### Important Limitations

- **Cannot be combined with `ports` on the same service.** Host mode has no bridge-style NAT/port publishing; depending on Compose/Engine, combining `ports` with `network_mode: host` is rejected or meaningless.
- **Cannot be combined with `networks` on the host-mode service itself** like a normal bridge service. Host-mode services do not join Compose user-defined networks with the same semantics.
- **Does not use Compose bridge service-name DNS by default.** Calling `http://db:5432` via internal Compose DNS is not guaranteed for a container switched to host mode; use an endpoint actually routable from the host namespace.
- **Ports can collide directly with host processes.** Two host-networked containers trying to listen on TCP port `8080` on the same host contend like two host processes.
- **Reduces network isolation.** A host-mode container sees/participates in more of the host's network surface than bridge mode. Do not casually add privileges, secrets, or the Docker socket.
- **Does not create multi-host networking.** Host mode on a remote Linux daemon shares the **remote host's** namespace, not the CLI machine's.

### Does Docker Desktop Support Host Mode?

Recent Docker Desktop versions support **host networking behind a specific feature and setting** for Linux containers, though it is not enabled by default on every release. Behavior runs through Docker Desktop's architecture and carries limitations compared to native Linux host namespaces, including interface/address and security-mode constraints.

Therefore:

1. Check the Docker Desktop version, Linux/Windows container mode, and host networking settings **directly on the test machine**.
2. Run a controlled **TCP/UDP** test before assuming all network-layer apps will behave like Linux.
3. Do not assume a host-mode container on Desktop can bind every physical macOS/Windows interface IP or use raw sockets like native Linux.
4. If the environment does not support host mode or policy blocks it, pick bridge networks + `ports` / `host.docker.internal` or a dedicated endpoint.

**Windows containers** must not be lumped together with Linux containers here. Windows networking drivers and host/process isolation have their own semantics; do not drop Linux `network_mode: host` into a Windows Compose file assuming it is guaranteed to work.

## 7. Reproducible Lab: Testing Three Connection Directions

This lab uses:

1. `web` — Nginx in Compose, listening on container port `80` and publishing `127.0.0.1:18084` on the host.
2. `probe` — client using `curlimages/curl`, run one-off via profile `tools` to observe DNS/TCP/HTTP.
3. **Host HTTP server** — Python running **outside Docker containers**, listening on `18083` and serving a non-sensitive marker file.

No real database, Docker socket, cloud token, or persistent volume is used. The lab assumes a local Docker Engine/Desktop machine; with a remote context, move the HTTP server setup onto the **remote daemon's host** to properly test the container → daemon host direction.

### 7.1. Lab File Structure

```text
host-connect-lab/
├── compose.yaml
├── compose.linux.yaml
├── compose.host-linux.yaml
└── public/
    └── probe.txt
```

**Note:** These files are **outputs created by the learner during the lab**, not files a lesson-system Worker may create in STEP 4.

### 7.2. Create the Test HTTP Server on the Host

Inside `host-connect-lab`, prepare the marker:

```bash
mkdir -p public
printf 'HOST_HTTP_OK\n' > public/probe.txt
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path .\public | Out-Null
Set-Content -Path .\public\probe.txt -Value 'HOST_HTTP_OK'
```

Open **a separate terminal in the exact lab directory** and run the Python HTTP server on the host (Bash/Zsh/WSL2):

```bash
python3 -m http.server 18083 \
  --bind 0.0.0.0 \
  --directory public
```

In Windows PowerShell with the Python Launcher:

```powershell
py -3 -m http.server 18083 --bind 0.0.0.0 --directory public
```

Leave that terminal running during the exercises. `--bind 0.0.0.0` enables testing from containers via the host IP, yet **can also allow other LAN devices to connect if the firewall permits**. Serve only the public marker file inside `public`, place no secrets there, use a test/trusted network, and stop with `Ctrl+C` right after finishing. If network policy forbids listening on `0.0.0.0`, use a controlled test interface or skip the host-server section rather than disabling the firewall.

On another host terminal:

```bash
curl --noproxy '*' -fsS \
  http://127.0.0.1:18083/probe.txt
```

Expected:

```text
HOST_HTTP_OK
```

This only proves the HTTP server is reachable from **the host machine**, not yet from containers. If host-side curl already fails, fix Python/process/port first; do not edit Compose networking yet.

### 7.3. Shared `compose.yaml` for Docker Desktop and Linux Engine

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18084:80"
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    profiles: ["tools"]
    entrypoint: ["curl"]
    command: ["--version"]
    networks:
      - lab_net

networks:
  lab_net: {}
```

In `compose.yaml`:

- `web` and `probe` share **the `lab_net` network**, so `probe` uses service name `web` without host DNS or port publishing.
- `web` publishes `127.0.0.1:18084:80` so the **host** can call HTTP into the container. The mapping targets host loopback per Engine/Desktop mechanics.
- `probe` does not start on `up -d web`; it belongs to profile `tools` yet can be **targeted directly** with `docker compose run --rm probe ...`.
- The lab network **does not set `internal: true`**, because the lesson tests container → host connectivity. An internal network may block egress paths, making test results unrepresentative of normal paths.
- The `web` healthcheck calls Nginx from **inside the web container itself**, avoiding confusion between host port `18084` and container port `80`.

### 7.4. Linux Override: `compose.linux.yaml`

Use only when native Linux Docker Engine does not auto-provide `host.docker.internal` and supports `host-gateway`:

```yaml
services:
  probe:
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

This file only **adds the host mapping for `probe`**. Do not use it as a standalone Compose file because it lacks full `web`/network definitions. Run with `-f compose.yaml -f compose.linux.yaml` in order so Compose merges the configuration.

### 7.5. Validate the Model on the Right Docker Daemon

Before creating containers:

```bash
docker context show
docker info --format 'os={{.OSType}} platform={{.OperatingSystem}}'
docker compose version
docker compose -p host-connect-lab -f compose.yaml config --quiet
```

On native Linux also run:

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  config --quiet
```

`config --quiet` catches Compose model errors yet **does not confirm** `host.docker.internal` DNS maps properly, the host firewall allows traffic, or the Python HTTP server is running.

If `docker context show` points to a remote daemon/shared production, **stop before `up`**. Project name `host-connect-lab` is also an example; on a shared QA daemon, verify it does not belong to another job.

## 8. Running the Lab on Docker Desktop

Commands in this section use **Docker Desktop with Linux containers** and the built-in `host.docker.internal` name. Do not add the Linux override before testing how Desktop supplies the name.

### Step 1 — Start the Nginx Container

```bash
docker compose -p host-connect-lab -f compose.yaml up -d web
docker compose -p host-connect-lab -f compose.yaml ps -a
```

Wait for `web` to become healthy. Test **host → container**:

```bash
curl --noproxy '*' -i http://127.0.0.1:18084/
```

Expect HTTP `200` and the default Nginx page. If port `18084` is already taken, Compose may report a bind failure; change the lab's host port rather than arbitrarily killing another process.

### Step 2 — Container → Container via Service-Name DNS

```bash
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -fsS http://web:80/
```

Expect the Nginx page content. This travels over **the Compose network and service name `web`**, independent of `host.docker.internal`. If this test fails, check `web` state/network before debugging container-to-host routing.

### Step 3 — Container → Host HTTP Server

The host Python server from Section 7 must be running:

```bash
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

Expect body `HOST_HTTP_OK`, and in verbose mode curl reports `host.docker.internal` resolving to an internal IP and opening a TCP connection. **Specific IPs should not be hard-coded** as they depend on Docker Desktop version/network.

If `curl` returns `Could not resolve host` on Desktop, verify Linux containers mode, Desktop version, container DNS, and settings. If it resolves yet times out, check the host listener, firewall/VPN, and policy; if it returns HTTP `404`, the server may be serving the wrong directory/path rather than a Docker network fault.

## 9. Running the Same Lab on Native Linux Docker Engine

On a Linux Engine lacking Desktop's mapping, use the base file **and** override to create `host.docker.internal` via `host-gateway`.

### Step 1 — Start `web`, Verify Host → Container

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  up -d web

curl --noproxy '*' -i http://127.0.0.1:18084/
```

On the local host sharing the daemon, expect HTTP `200`. A host-side `curl` does not prove containers have a route to the host.

### Step 2 — Test Service DNS

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  run --rm -T probe -fsS http://web:80/
```

This tests container → container; if it passes, the user-defined bridge network and Docker DNS handle basic routing.

### Step 3 — Test Host Mapping and TCP

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

Expect `HOST_HTTP_OK` if `host-gateway` is recognized by Engine, the Python server listens on a container-reachable interface, and firewall permits it. On daemons with custom `host-gateway-ip`, rootless networking, or nftables/iptables policies, paths may differ from defaults.

If rejected for not understanding `host-gateway`, check Docker Engine version/daemon; do not "fix" it by grabbing `172.17.0.1` off a blog and applying it everywhere.

### Step 4 — Observe Actual Network and Mapping

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  ps -a

docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  port web 80

docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  ps -q web
```

Take `CONTAINER_ID` from the last command and inspect `web`'s network:

```bash
docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'
```

`CONTAINER_ID` is only a placeholder; do not run it verbatim. `docker compose port` returns the published port mapping; `docker inspect` gives network metadata and container IP. **Container IPs are not stable addresses** for apps to hard-code; service-name DNS is the standard approach inside a Compose network.

## 10. Optional Lab: Demonstrating `network_mode: host` on Linux

Run this section **only** on an **authorized native Linux Docker Engine**. Newer Docker Desktops may support partial host networking when enabled, yet do not use Desktop results to claim equivalence with a Linux host namespace. Do not run on Windows containers or unapproved remote daemons.

### 10.1. Create `compose.host-linux.yaml`

```yaml
services:
  hostprobe:
    image: alpine:3.20
    profiles: ["host-mode"]
    network_mode: host
    command:
      - sh
      - -ec
      - |
        echo "Testing host localhost from Linux host networking"
        wget -qO- http://127.0.0.1:18083/probe.txt
```

There are no `ports`, `networks`, or `extra_hosts` on this service; their omission **is intentional** because the container uses the host network namespace.

### 10.2. Run a Single One-Off Host-Mode Container

While the Python HTTP server **on the same Linux host as the Docker Engine** is still running:

```bash
docker compose -p host-network-demo \
  -f compose.host-linux.yaml config --quiet

docker compose -p host-network-demo \
  -f compose.host-linux.yaml \
  run --rm -T hostprobe
```

Expected:

```text
Testing host localhost from Linux host networking
HOST_HTTP_OK
```

This proves a process in a host-networked container reaches a listener on `127.0.0.1:18083` of the **Linux Docker host**. It **does not** prove multi-node host networking, does not test Windows/macOS Docker Desktop equivalently, and does not prove the container can isolate access permissions.

### 10.3. Comparing with Bridge Mode

In bridge mode, a normal container calling `127.0.0.1:18083` attempts to connect **inside itself**. Without a server listening there, you get `Connection refused`, even when the host runs a Python server.

In Linux host mode, the container lacks its own isolated bridge network namespace; hence `localhost` points to the host. Switching to host mode just to "make localhost work" also alters port sharing, isolation, and service discovery. **It is a trade-off**, not a default fix for every Compose service.

### 10.4. Clean Up the Lab

After finishing tests and saving needed logs:

```bash
docker compose -p host-connect-lab -f compose.yaml down

# Needed only if you created a project from the Linux override file:
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  ps -a
```

The lab defines no named volumes. Never run `docker system prune` or `docker network prune` on a shared daemon just to clean up a demo. Stop the Python HTTP server in its separate terminal with `Ctrl+C` to close host listener `18083`.

## 11. Key Differences on Windows, WSL2, and macOS

### Windows Docker Desktop Running Linux Containers via WSL2

On Windows with the Docker Desktop WSL2 backend, you typically encounter at least three "host" concepts:

```text
Windows host (PowerShell, Windows services)
        │
        ├── WSL2 Linux distro (Ubuntu/Debian ...)
        │       └── Linux shells and apps may run here
        │
        └── Docker Desktop backend / Linux Engine
                └── Compose containers
```

A Windows service running on `127.0.0.1:18083` does not automatically share a network namespace with a Linux container. Docker Desktop provides `host.docker.internal` so containers reach the host through Desktop's supported path, yet results still depend on WSL2 networking mode, bind addresses, and Windows Defender Firewall/VPN. If you run an HTTP server **inside a WSL2 distro**, the path from a Docker Desktop container to that service can **differ from** the path to a Windows process; test separately instead of assuming one unified host.

If you install **native Docker Engine inside a WSL2 distro** instead of using Docker Desktop integration, treat it as a **Linux Engine inside the WSL2 VM namespace**. Then `host-gateway` may point to the WSL2 Engine host side, **not** automatically the Windows host address. WSL2 NAT/mirrored networking modes alter paths between the distro and Windows; verify against your actual Windows/WSL2 release.

### macOS with Docker Desktop

Linux containers normally run inside Docker Desktop's VM, not directly in the macOS network namespace. Docker Desktop coordinates port publishing and provides `host.docker.internal` for container → macOS host traffic. `ip addr` or a bridge IP inside the Linux VM is not the Mac's physical address; changing macOS network interfaces/VPNs can affect routing and firewalls.

Host networking, if supported by your Desktop version and enabled in settings, still carries limitations compared to native Linux; do not use it to demand containers bind a macOS interface address absent from the Linux VM.

### Windows Containers Are Not Linux Containers

In Windows container mode, the Linux Alpine/Nginx images in the lab **do not run as on Linux Engine**. Windows container networking has its own network drivers, isolation modes, and DNS/port behaviors. If an organization needs Compose with Windows containers, pick compatible images, verify specific Compose/network mode support, and write dedicated Windows tests; **do not assume** Docker Desktop `host.docker.internal` or Linux `network_mode: host` share identical semantics.

### Why Hard-Coding "Today's Discovered IP" Is Discouraged

WSL2, Docker Desktop, and VPNs can change private addresses across VM restarts, network switches, or upgrades. Do not put `DB_HOST=172.x.x.x` into a shared Compose file if that IP is merely one machine's transient value. Prefer **service DNS**, platform-supported special names, or managed test endpoints; for remote services use proper DNS/TLS/credentials.

## 12. Layered Debugging Guide: DNS → TCP → HTTP → Application

When `curl http://host.docker.internal:18083` fails, do not change everything at once. Gather evidence layer by layer:

```text
Right Docker daemon and platform?
  │
  ├─ No → fix context/endpoint, container OS mode
  │
  ▼
Does the container resolve host.docker.internal?
  │
  ├─ No → Desktop DNS / Linux extra_hosts:host-gateway
  │
  ▼
Is there a TCP route and listener at that IP:port?
  │
  ├─ No → host bind address, firewall, VPN, rootless,
  │       routing, port, remote daemon
  │
  ▼
Is an HTTP status/body returned?
  │
  ├─ No → TLS/SNI, proxy, HTTP path/virtual host
  │
  ▼
Does the app return expected data/business behavior?
  │
  ├─ No → dependency, database, secret, logic
  │
  ▼
PASS within the scope of tests performed
```

### Step A — Verify Commands Reach the Right Daemon

```bash
docker context show
docker info --format 'name={{.Name}} os={{.OSType}} platform={{.OperatingSystem}}'
docker compose -p host-connect-lab -f compose.yaml ps -a
```

Docker Desktop Linux VM, native Linux Engine, and remote daemons yield different outputs/paths. If connected to a remote daemon, the laptop's Python HTTP server is not the container's natural target.

### Step B — Inspect the Effective Compose Model and Docker Network

```bash
docker compose -p host-connect-lab -f compose.yaml config --quiet
docker compose -p host-connect-lab -f compose.yaml ps -a
docker compose -p host-connect-lab -f compose.yaml port web 80
```

With the Linux override, always pass **the exact same `-f` set in the same order** when inspecting. If `network_mode: host` is active, do not rely on Compose bridge service-name DNS or port publishing as before.

### Step C — Run Verbose Curl from the Right Network Namespace

```bash
# From a one-off container on the same Compose network:
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://web:80/

# Docker Desktop: container → host
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

`--noproxy '*'` forces curl to bypass any environment HTTP proxy when testing internal URLs; if production genuinely **needs** a valid proxy, test the designed path rather than disabling proxies permanently. A misconfigured proxy can route requests through another host and mislead DNS/network conclusions.

Distinguishing curl logs:

| Message | Error scope to check |
| --- | --- |
| `Could not resolve host` | DNS, `/etc/hosts`, extra_hosts, service name, Docker DNS |
| `Connection refused` | Host/IP:port is routable yet no TCP listener accepts or traffic is rejected |
| `Connection timed out` | Firewall drop, route/VPN, unresponsive host, or TCP never arrives |
| `HTTP 404` | TCP/HTTP reached a web server, yet path/route is wrong |
| `HTTP 401/403` | Network path works, yet app auth/ACL denied access |
| `HTTP 502/503` | Proxy/upstream or backend dependency not ready |
| `TLS certificate verify failed` | TLS hostname, CA, certificate, or proxy; do not disable verification to mask |
| `Could not connect to server` | Broaden checks to DNS, IP, port, listener, firewall, and context |

**Do not assume every `Connection refused` error means the Docker bridge is broken.** It usually stems from the host service binding the wrong interface, the app not starting yet, or calling the wrong port.

### Step D — Check the Host Side

First test `curl http://127.0.0.1:18083/probe.txt` on the **actual host running the Python server**, then run the platform's `ss`/`lsof`/`Get-NetTCPConnection` command to see which interface the listener binds.

Only if host curl succeeds while container curl fails should you analyze `host.docker.internal`, `extra_hosts`, host routes, firewalls, and container platforms. Never open public ports or grant Docker privileged mode just for an unverified diagnostic.

## 13. Host Networking Does Not Replace Production Network Architecture

When Compose operates multiple services, user-defined bridge networks are usually the better default:

```yaml
services:
  api:
    image: example/api:1.0
    networks: [app_net, data_net]
  db:
    image: example/db:1.0
    networks: [data_net]

networks:
  app_net: {}
  data_net:
    internal: true
```

This is only a **topology illustration**, not a full lab: `example/*` images are placeholders. The API reaches the database via `db:5432` on `data_net`; host networking is not needed to reach `db`. Separating the data network reduces some connectivity paths, yet **does not replace TLS, SQL GRANTs, firewalls, backups, or secrets**.

### When Should Host Mode Be Avoided?

- The service needs consistent networking across Linux and Docker Desktop from the same stack.
- Multiple replicas need to listen on the same container port **without** sharing the same host port.
- You need Compose service-name discovery and network segmentation.
- You only need to call a host HTTP service; `host.docker.internal` / `host-gateway` or a dedicated endpoint disrupts the network model far less.
- CI runs multiple jobs on one daemon: host-mode ports and processes can collide directly.
- Security requirements demand clear network isolation across frontend, backend, DB, and host.

### When Might Host Mode Be Considered?

An application requires explicit Linux host network semantics such as protocol inspection, certain discovery/broadcast flows, or specialized network handling; and you understand the isolation, port-conflict, privilege, and Engine-topology limits. In that case, **test on the exact deployment platform**, use least privilege, and do not assume the same Compose file repeats identically on Desktop/Windows.

In multi-host production, `network_mode: host` **does not** merge separate hosts' networks into a single fabric. For containers on host A and host B to communicate, you need proper routing, ingress/overlay, or purpose-built network infrastructure.

## 14. CI Testing and Cross-Platform Config Management

A repository deployed across multiple OSes should separate **portable** parts from platform overrides:

```text
compose.yaml                 → shared services/networks/volumes/healthchecks
compose.linux.yaml           → host-gateway mapping for Linux Engine
compose.host-linux.yaml      → host-mode test strictly for compatible Linux
CI variables                 → Docker context/Engine/platform/permissions
```

### Testing by Platform Matrix

| Test | Docker Desktop Linux containers | Native Linux Engine | Windows containers |
| --- | --- | --- | --- |
| `probe → web:80` via Compose DNS | Use base file | Use base or base + override | Needs dedicated Windows images and Compose tests |
| Host → published `127.0.0.1:18084` | Verify Desktop port forwarding | Verify Linux published port | Verify Windows networking/driver |
| `probe → host.docker.internal:18083` | Verify built-in DNS + host listener | Use `extra_hosts: host-gateway`, check route/firewall | Do not assume Linux container mappings exist |
| `network_mode: host` | Only if Desktop version/setting supports it, with limits | Test native Linux host namespace | Do not infer semantics from Linux host mode |
| Remote daemon | Host is the corresponding remote Engine/VM | Host is the remote Engine | Windows remote addresses/mechanisms must be verified separately |

In CI, skip tests a platform **does not support**, yet document the reason and remaining coverage gaps. Never report "Compose networking is portable" solely because `docker compose config --quiet` PASSED: that command checks the model, not cross-platform DNS/TCP/HTTP.

### Minimal CI Command Skeleton

```bash
set -eu

docker context show
docker compose version
docker compose -p host-connect-lab -f compose.yaml config --quiet
docker compose -p host-connect-lab -f compose.yaml up -d web

# Verify service discovery inside the Compose network.
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -fsS http://web:80/ >/dev/null

docker compose -p host-connect-lab -f compose.yaml ps -a
```

This is only an **internal smoke test**; to test container → host, the runner also needs a pre-provisioned host HTTP server, proper firewall, Docker context, and override. Never run `down --volumes` or `docker system prune` on shared runners. If DB volumes exist, protect persistent data and keep tests away from production credentials/endpoints.

### Do Not Accidentally Leak Secrets When Debugging Networks

`docker inspect` and `docker compose config` can print environments, mounts, port mappings, and secret paths. Output only needed fields; never log tokens/passwords or URLs containing credentials. If running a temporary HTTP server for testing, serve only public markers and shut it down right after. In real environments, connecting to host services needs authentication/TLS and egress restrictions; a successful TCP route **does not** mean that access is authorized.

## 15. Common Errors and Remediation Matrix

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| Container calls `localhost:5432` when DB is another service | Loopback belongs to the calling container | Use `db:5432` over shared Compose network |
| `host.docker.internal` does not resolve on native Linux | Hostname unmapped or older Engine | `extra_hosts: host-gateway` on supporting Engine, or explicit host endpoint |
| Desktop has DNS yet host service is unreachable | Host server bound only to loopback, firewall/VPN, or wrong port | Check host listener, routes, and Desktop policy |
| Linux maps `host-gateway` successfully yet TCP refused | Host server not listening on reachable IP | Bind appropriate interface per policy; do not just edit DNS |
| Container reports `Could not resolve host: web` | Not on shared user-defined network or wrong service name | `docker compose config`, `ps`, inspect networks |
| Host `curl :18084` fails while `probe → web:80` passes | Port publishing/host bind/firewall/Desktop forwarding | `docker compose port web 80` and listener on daemon host |
| Remote Docker context, laptop curl localhost fails to reach container | Published port resides on remote host | Approved VPN/ingress/tunnel; do not assume laptop localhost |
| `network_mode: host` works on Linux yet `ports` errors | Host mode does not use bridge-style NAT/published ports | Remove `ports` on host-mode service; check direct port conflicts |
| `network_mode: host` does not work on Desktop | Desktop version/setting/container mode unsupported or limited | Check release/settings; use bridge + DNS/ports where appropriate |
| Host-mode container cannot resolve `db` | Not participating in Compose bridge DNS | Use host-reachable endpoint or keep app on Compose network |
| Two host-mode replicas fail to start on same port | Shared host network namespace, TCP port contention | Separate ports/change topology or use bridge + gateway |
| WSL2 reports a different host IP after reboot | WSL2 NAT/mirrored mode/VPN changed network | Use valid DNS/routing mechanisms; do not hard-code previous IP |
| Windows container mode fails to run Alpine image | Engine running Windows containers | Select matching image/container OS mode; use dedicated tests |
| `curl` receives HTTP 404 while TCP connects | Wrong URL path/host routing | Fix path, verify root directory of HTTP server |
| `curl` reports TLS certificate error | Wrong CA/server name/proxy/TLS | Fix trust/config properly; do not disable certificate verification |
| `docker compose ps` healthy yet business logic fails | Healthcheck does not cover end-to-end DB/API | Run requests, check data and logs |
| `internal: true` blocks container from reaching host | Network designed to restrict egress | Use appropriate network for test; do not strip production policy |

### Checklist Before Changing Network Mode

1. Correct Docker context, daemon host, Linux/Windows container mode, and versions?
2. Is the tested path **container → service**, **container → host**, **host → container**, or **client → remote host**?
3. Whose process namespace does `localhost` belong to?
4. Does DNS resolve properly, and is a TCP listener bound to **that IP/port**?
5. Are firewalls, VPNs, proxies, rootless Engine, or network policies restricting the path?
6. Is the host port occupied or published on a **daemon machine other than the laptop**?
7. Is `extra_hosts` scoped only to native Linux so it avoids overriding Desktop's special DNS?
8. Is `network_mode: host` actually supported by the platform and needed, or are bridge + service DNS sufficient?
9. Are you breaking network segmentation, elevating privileges, or exposing host services to the LAN just to fix a DNS discovery bug?
10. After fixing, did you verify from the **right container and right client path** with a meaningful HTTP/SQL test?

## 16. Self-Check Questions

**Question 1:** Container `api` needs to connect to PostgreSQL `db` on the same Compose network. Should it use `localhost:5432` or `db:5432`? **Use `db:5432`.** `api`'s `localhost` points to `api` itself, not the database container.

**Question 2:** Why does `host.docker.internal` work on Docker Desktop yet fail to resolve on plain Linux Engine? **Because Desktop provides the special DNS name**, whereas Linux Engine usually requires an explicit mapping like `extra_hosts: "host.docker.internal:host-gateway"` if supported by the Engine.

**Question 3:** `host.docker.internal` resolved yet `curl` was refused. Is DNS definitely still broken? **No.** DNS returned a result; inspect which interface/port the host listener binds and firewall/routing.

**Question 4:** A container on native Linux Docker Engine uses `network_mode: host` and calls `127.0.0.1:18083`. Whose loopback is that? **The Linux host sharing the network namespace.** In a bridge-mode container, `127.0.0.1` belongs to the container.

**Question 5:** Can you declare `ports: ["18084:80"]` and `network_mode: host` on the same service to publish another port? **Not in the bridge-mode sense.** Host networking does not use NAT port publishing like bridge mode; combining them is invalid or meaningless depending on implementation.

**Question 6:** Since Docker Desktop macOS has a host networking mode, do containers by default use all macOS interfaces like native Linux processes? **No.** Desktop runs a Linux VM and has version-dependent limits/features that must be verified specifically.

**Question 7:** You connect to remote context `qa-ssh` while running the Python server on your laptop. Why can't the remote container reach your laptop via `host.docker.internal`? **Because that name points to the host side of the remote Docker daemon/VM**, not automatically back to the CLI machine.

**Question 8:** From the host, `curl http://127.0.0.1:18084/` returns Nginx successfully. Does that prove containers can call host HTTP server `18083`? **No.** That is the host → container direction; test container → host separately.

**Question 9:** Does a native Docker Engine inside WSL2 mean `host-gateway` points to the Windows host? **No.** It refers to the gateway configured for the Engine inside WSL2; reaching Windows also depends on WSL2 networking mode and firewalls.

**Question 10:** Why avoid `network_mode: host` just to let one Compose app talk to another Compose database? **Because it changes isolation, DNS service discovery, and port sharing**, whereas using service names on a user-defined network is simpler and safer.

**Conclusion:** Testing host connectivity in Docker Compose must start from **Docker context, network namespace, and traffic direction**. On Docker Desktop, `host.docker.internal` is the usual path to the host; on Linux Docker Engine, `extra_hosts: host-gateway` may be needed; with `network_mode: host` on Linux, containers share the host network namespace at the cost of isolation and bridge port publishing/service DNS semantics. Windows, WSL2, macOS, Desktop Linux VMs, and remote daemons all have differences that must be **verified directly on the target platform**. Measure DNS → TCP → HTTP → business logic in the exact connection direction, keep ports/firewalls/secrets within permitted bounds, and prefer Compose service networking for services in the same stack rather than using host mode to mask a configuration error.
