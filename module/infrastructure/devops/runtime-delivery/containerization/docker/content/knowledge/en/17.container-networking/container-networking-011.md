# Networking Differences Between Native Linux and Docker Desktop

## 1. Why Does the Same Docker Command Behave Differently Across Platforms?

An application running in Docker may work smoothly on a Linux server yet become difficult to reach when a developer switches to Docker Desktop on macOS or Windows. Common symptoms include:

- A container has an IP like `172.18.x.x`, yet the developer's machine cannot open that address.
- `curl http://localhost:8080` works on the host, while the same command **inside another container** returns `connection refused`.
- On Linux there is a `docker0` interface, whereas macOS or Windows hosts show no such interface.
- A container needs to call a service running on the laptop; calling `127.0.0.1` inside the container connects to the wrong target.
- Enabling a VPN or proxy makes Docker Desktop's connectivity behave differently from processes running directly on the host.
- Running `--network host` on Linux differs in limits and support compared to Docker Desktop.

The root cause: **Docker Engine running natively on Linux** and **Docker Desktop running Linux containers inside a virtualized Linux environment** have different network boundaries.

On native Linux, Docker Engine normally creates bridges and network namespaces directly inside the host's Linux kernel. On Docker Desktop for macOS/Windows, Linux containers run inside a Desktop-managed Linux VM or Linux environment; communication with the physical host passes through Docker Desktop's network forwarding layer.

```mermaid
flowchart TB
    subgraph L["Linux host: native Docker Engine"]
      LH["Host network stack"]
      LB["Bridge docker0 / br-*"]
      LC["Container network namespace"]
      LH <--> LB
      LB <--> LC
    end
    subgraph D["Mac/Windows: Docker Desktop with Linux containers"]
      DH["Host OS network stack"]
      DF["Docker Desktop port forwarding / networking backend"]
      subgraph VM["Desktop's Linux VM / Linux environment"]
        DB["Bridge network inside Linux"]
        DC["Container network namespace"]
        DB <--> DC
      end
      DH <--> DF
      DF <--> DB
    end
```

**Scope:** This lesson compares native Docker Engine on Linux against Docker Desktop **running Linux containers** on macOS/Windows. Docker Desktop also exists on Linux and uses a VM mechanism in some configurations; Windows containers are a separate mode and must not be assumed to share the Linux container network stack.

## 2. Network Model: Network Namespaces, Bridges, and Port Publishing

### 2.1. Native Docker Engine on Linux

Linux containers normally have their own **network namespaces**, containing isolated network interfaces, IPs, routing tables, and port spaces. With bridge networking, Docker sets up virtual links (typically via `veth` pairs) between containers and a bridge on the host.

```text
Linux host
├── Host network namespace
│   ├── eth0 / physical or VM interfaces
│   ├── docker0: default bridge (when configured)
│   └── br-...: user-defined bridge networks
└── Container A network namespace
    ├── lo: 127.0.0.1
    └── eth0: private address on Docker bridge
```

Network namespaces are isolated from one another. **`127.0.0.1` inside a container is the container's loopback**, not the host's loopback. Docker sets up routing/NAT and rules so containers can reach outbound networks, the host can reach containers via published ports, and containers on the same user-defined network can communicate.

On Linux, the host can usually see the bridges and container IPs, and in many setups has a direct route to container IPs. However, **direct reachability still depends on networking, rootless Docker, firewalls, bridge settings, routing, and security policies**; never assume every Linux host lets any client reach container IPs directly.

### 2.2. Docker Desktop on macOS/Windows

Docker Desktop runs the Docker Engine for Linux containers inside a dedicated Linux environment. Bridges, network namespaces, and container IPs exist **inside that Linux environment**, and do not necessarily appear as directly routable interfaces/IPs on the host OS.

Docker Desktop provides connectivity bridges between the VM network and host:

- Forwarding **published ports** from the host to containers.
- Enabling container outbound access per Docker Desktop settings, DNS/proxy, and host network environment.
- Providing special DNS names such as `host.docker.internal` so containers can contact the host in supported setups.

Therefore, on macOS/Windows, seeing `172.18.0.2` in `docker network inspect` **does not mean** a macOS/Windows browser can open `http://172.18.0.2:8080`. The supported path to reach a web service from the host is **port publishing**, such as `-p 127.0.0.1:8088:8080`, then opening `http://127.0.0.1:8088` on the host.

### 2.3. Overview Comparison Table

| Topic | Native Docker Engine on Linux | Docker Desktop with Linux containers |
|---|---|---|
| Where Docker Engine runs | Linux host | Desktop-managed Linux VM/environment |
| Where bridge networks exist | Inside Linux host's kernel network stack | Inside Desktop's Linux VM/environment |
| `docker0` interface on host OS | Normally visible with default bridge | Typically **absent** on macOS/Windows hosts |
| Container private IP | Linux host can route directly in many configs | Typically **not directly routable from macOS/Windows host** |
| Host accessing container web app | Publish port or direct access when permitted | **Port publishing** is the standard method |
| Container calling service on host | Via gateway/host networking or suitable host address | Typically uses `host.docker.internal` |
| Port publishing | Rules/forwarding created by Engine on Linux host | Adds a forwarding layer between host OS and Linux environment |
| `--network host` | Uses Linux host's network namespace | Depends on Desktop feature/version; not automatically identical to bare-metal host |
| VPN, firewall, proxy | Depends on Linux host and daemon settings | Can affect host OS, Desktop backend, and Linux VM |
| Diagnosing bridges/routing | Inspect Linux host interfaces/rules directly | Must separate host OS side from Linux VM side |

This is a conceptual overview. **Docker Engine/Desktop versions, virtualization backends, image stores, rootless mode, host networking, and corporate configurations** can alter exact behavior. When troubleshooting, inspect the live system instead of relying on rigid “Linux always does X, Desktop always does Y” rules.

## 3. Understanding Four Frequently Confused Addresses

Suppose an application inside a container listens on port `8080`. Distinguish four address forms:

| Address / name | Accessed from where? | What does it point to? |
|---|---|---|
| `127.0.0.1:8080` in container | Process inside **that same container** | Loopback of the container's network namespace |
| `127.0.0.1:8088` on host, when publishing `127.0.0.1:8088:8080` | Browser/CLI on host | Entry point of Docker's port forwarding |
| `web:8080` on user-defined Docker network | Another container on the **same network with DNS service discovery** | Container/service carrying alias `web` |
| `host.docker.internal:PORT` from container | Container needing to contact a host service | Host address provided by Docker/Desktop mechanism |

These strings **cannot be swapped arbitrarily**. Specifically:

- `localhost` inside a container **does not automatically point to your laptop**.
- `localhost` in container A **does not automatically point to container B**, even when both sit on the same bridge network.
- `localhost` on the host reaches **published host ports**, not arbitrary internal container ports.
- `host.docker.internal` lets a container call the host; it is not a general DNS name for containers to find other containers. For container-to-container calls, use the **container/service name on a shared network**.

### 3.1. The Application Must Listen on the Right Interface

Example running an HTTP server:

```bash
# Server inside container listens only on container loopback.
python -m http.server 8080 --bind 127.0.0.1

# Server inside container listens on all IPv4 interfaces of the container.
python -m http.server 8080 --bind 0.0.0.0
```

If it listens only on `127.0.0.1` **inside the container**, port publishing from the host to the container's network IP may fail to connect. For web apps accepting traffic from outside the container, bind `0.0.0.0` or the required container interface, **then restrict access via host port publishing, network policies, firewalls, and application auth**.

`0.0.0.0` here is only a **listener bind address**, not a target URL for users to visit. And binding `0.0.0.0` **does not publish any Docker port automatically**.

## 4. Port Publishing: Reaching a Container from the Host

Docker uses the parameter:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/tcp|udp]
--publish [HOST_IP:]HOST_PORT:CONTAINER_PORT[/tcp|udp]
```

Examples:

```bash
# Publish port 8088 only on the host's IPv4 loopback.
docker run --rm -p 127.0.0.1:8088:8080 IMAGE

# HOST_IP omitted: Docker uses default publish address,
# often listening across multiple host interfaces.
docker run --rm -p 8088:8080 IMAGE
```

`HOST_PORT` is the host port; `CONTAINER_PORT` is the port used by the container process. On Docker Desktop for macOS/Windows, Desktop's backend also forwards from the host OS into the Linux VM. **The `-p` syntax remains similar**, while the underlying network path differs.

### 4.1. Why Is `-p 8088:8080` Not the Same as `EXPOSE 8080`?

`EXPOSE 8080` in a Dockerfile is **metadata** describing the port the application expects to use. It does not open a port on the host.

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

To allow host clients to connect, publish with `-p` or an equivalent network mechanism. `-P` publishes `EXPOSE`d ports onto Docker-chosen host ports; inspect with `docker port` or `docker inspect` to see the assigned ports. Avoid `-P` when exact port mappings or narrow exposure boundaries are required.

### 4.2. Inspecting Published Ports

```bash
docker ps
docker port CONTAINER_NAME
docker inspect CONTAINER_NAME --format '{{json .NetworkSettings.Ports}}'
```

These commands read configuration of an existing container; replace `CONTAINER_NAME` with the real name or ID. `docker port` reports the host→container mapping, yet does not guarantee the app is listening or the firewall permits requests to reach it.

### 4.3. Security Boundaries

`-p 8088:8080` can expose a service across multiple host interfaces depending on Engine config, IPv4/IPv6, and network policy. For local development, explicitly use `-p 127.0.0.1:8088:8080` when only your laptop needs access.

Still, loopback publishing does not replace authentication and firewall layers. Remote daemons, Docker Desktop/WSL networking, reverse proxies, and different Engine versions have nuances that must be tested when assessing real exposure. **Never assume a published port is automatically safe merely because it runs in a container.**

## 5. Self-Contained Lab: One HTTP Server, Two Connection Paths

This lab uses `python:3.13-alpine` as an HTTP server and `alpine:3.20` as a client. No custom image build or extra packages are required. An active Docker Engine/CLI and ability to pull both images if not cached are needed.

Objectives:

1. Create a **user-defined bridge network**.
2. Run an HTTP server listening on `0.0.0.0:8080`.
3. From the **host**, connect via published port `127.0.0.1:8088`.
4. From **another container on the same network**, connect by name `net-web:8080`.
5. Inspect the container's IP and understand why it should not be used as a fixed endpoint.

Multi-line commands below use POSIX shell `\` line continuations (Linux/macOS). In PowerShell, write `docker run` commands on one line or use PowerShell line continuation. On Windows, `curl` in older PowerShell may be an alias; use `curl.exe` if needed.

### 5.1. Step 1 — Create a Dedicated Bridge Network

```bash
docker network create net-lab
docker network ls
docker network inspect net-lab
```

`net-lab` is a **user-defined bridge network** on the current Docker Engine. It provides embedded DNS so containers on the same network find each other by name/alias. Do not reuse names serving real apps; if `net-lab` already exists with other containers, choose a new name instead of deleting it.

On native Linux, the Engine creates a corresponding Linux bridge, typically named `br-...`. On Docker Desktop with Linux containers, that bridge lives **inside Docker Desktop's Linux environment**.

### 5.2. Step 2 — Run the Web Server and Publish to Host Loopback

```bash
docker run -d --name net-web \
  --network net-lab \
  -p 127.0.0.1:8088:8080 \
  python:3.13-alpine \
  sh -c 'printf "hello-from-container\n" > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp'
```

In this example:

- The HTTP server runs inside the Python image in the foreground; `-d` runs the container detached.
- `exec python ...` replaces the shell with the main server process, avoiding an unnecessary wrapper shell.
- The server listens on **container port 8080 across all IPv4 container interfaces**.
- Host **port 8088** is published on `127.0.0.1` for local testing.
- The HTML file resides in the container's writable layer, not persistent storage; removing the container deletes it.

Verify:

```bash
docker ps --filter name=net-web
docker logs --tail 20 net-web
docker port net-web
```

If `net-web` already exists or host port 8088 is taken, Docker returns an error. Check names/ports before modifying; never delete another application's container.

### 5.3. Step 3 — Connect from the Host via Port Publishing

Run **on the Docker Desktop host or the Linux host running the connected Engine**:

```bash
curl http://127.0.0.1:8088/
```

Expected output:

```text
hello-from-container
```

On native Docker Engine, the Engine forwards connections from the host port across Linux networking to the container. On macOS/Windows Docker Desktop, Desktop forwards connections from the host OS into the Linux VM/container.

**If Docker CLI targets a remote daemon**, `127.0.0.1:8088` on your laptop **does not automatically reach the remote machine**. The host port is published on the remote daemon's host; use an authorized remote address/path, SSH tunnel, or reverse proxy. Do not expose services publicly just for lab testing.

### 5.4. Step 4 — Call the Service Name from Another Container

```bash
docker run --rm --network net-lab alpine:3.20 \
  wget -qO- http://net-web:8080/
```

Expected output is likewise:

```text
hello-from-container
```

Here:

- Client and server are both attached to `net-lab`.
- Docker embedded DNS resolves `net-web`.
- The client calls **container port 8080**, without routing out through host port 8088.
- This pattern works identically on native Linux and Docker Desktop.

If client and server **are not on the same network** or aliases are misconfigured, `net-web` will fail resolution. In Compose, call by **service name** on a shared network instead of hardcoding container IPs.

### 5.5. Step 5 — Inspect the Container IP Without Relying on It

```bash
docker inspect net-web --format '{{json .NetworkSettings.Networks}}'
docker network inspect net-lab
```

You may see a private container IP such as `172.18.0.2`, **shown for illustration only**. Actual IPs vary across runs, machines, recreated networks, or reconnected containers.

Key takeaways:

- On native Linux, the host can often route directly to this IP, yet it is not a stable service contract.
- On macOS/Windows Docker Desktop, the host normally cannot route directly to this IP; use host port publishing.
- Other containers on the same user-defined network should use `net-web` instead of the IP.
- External clients on other machines must enter via an authorized host/ingress, not the container's bridge IP.

### 5.6. Step 6 — Clean Up Lab Resources

```bash
docker stop net-web
docker rm net-web
docker network rm net-lab
```

Run only for the container and network **you created for this lab**. If `docker network rm` reports the network is still in use, run `docker network inspect net-lab` to identify referencing containers and clean up according to ownership; never force-delete others' resources.

## 6. Containers Calling Services Running on the Host

Common scenario: an API inside a container needs to reach a database, mock server, or debugger running directly on your laptop. Beginners often write:

```text
DATABASE_URL=http://localhost:8765
```

Inside the container, `localhost` points to **the container itself**, not the host. The proper solution depends on the environment:

### 6.1. On Docker Desktop: `host.docker.internal`

Docker Desktop provides the name:

```text
host.docker.internal
```

so containers resolve an appropriate host address through Desktop's networking layer. For example, if **the host actually runs an HTTP service on port 8765 allowing connections from Docker Desktop**:

```bash
docker run --rm alpine:3.20 \
  wget -qO- http://host.docker.internal:8765/
```

This succeeds only if the host service exists, listens on a reachable address, is permitted by firewalls, and Desktop resolves the name. This name **does not start** an HTTP server on the host.

`gateway.docker.internal` can also be provided by Docker Desktop for the internal gateway. The two names are not identical across every network and version; for container→host services, prefer the documented `host.docker.internal`.

**Caution:** a host service binding only `127.0.0.1` may behave differently from one binding the interface Docker Desktop routes through, depending on backend and policy. If unreachable, check the bind listener, Docker Desktop/VPN/firewall; do not automatically switch to `0.0.0.0` on untrusted networks without access restrictions.

### 6.2. On Native Linux Docker Engine: `host-gateway`

On Linux Docker Engine versions supporting it, you can declare a host mapping with `--add-host`:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  cat /etc/hosts
```

Docker populates `host-gateway` with a daemon-determined gateway IP. This example only reads the mapping and needs no HTTP server on the host. To call a host service:

```bash
# Run only if the host actually has a service listening on port 8765.
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  wget -qO- http://host.docker.internal:8765/
```

**Do not assume** the gateway IP is always `172.17.0.1`; it varies by daemon, bridge/network, and `host-gateway` config. In particular, if the host service **listens only on `127.0.0.1`**, connections arriving at the gateway IP normally cannot reach that listener. Configure the host service and network permissions properly, or use a managed tunnel, reverse proxy, or host networking.

### 6.3. Remote Docker Context

When Docker CLI controls a Linux Engine on server B, `host.docker.internal` (if mapped via `host-gateway`) targets **Docker daemon host B**, not laptop A where you type commands.

Therefore the right question is: **“Which machine is the target service running on?”** If it runs on laptop A while the container runs on B, you need an authorized network route or tunnel, not `host.docker.internal`.

## 7. Container-to-Container Networking: More Alike Than Different

The recommended rule on both platforms is using a **user-defined network** and service/container names:

```bash
docker network create app-net

docker run -d --name service-a --network app-net alpine:3.20 sleep 600
docker run --rm --network app-net alpine:3.20 \
  sh -c 'cat /etc/resolv.conf'
```

On a user-defined bridge network, Docker provides embedded DNS, typically appearing as `127.0.0.11` in container resolver configs. Actual DNS values and paths depend on network/Engine version; never hardcode `127.0.0.11` as an app hostname or confuse it with public DNS.

Notes:

- Containers on the same network locate each other by name/alias where Docker DNS supports it.
- Default `bridge` and user-defined bridges differ in discovery; creating a dedicated network enables container-name DNS.
- Port publishing is **not required** for container→container traffic on the same network. Publish only when users or services **outside that network** need access along a valid path.
- Network aliases are not authentication; another container permitted on that network can connect if the listener allows.
- If multiple containers share one alias, applications must handle resolution and load balancing rather than assuming a single static IP.

**Cleaning up this standalone example:** stop and remove `service-a` before removing `app-net`. Do not run cleanup commands if you reused those names for real workloads.

## 8. Docker Compose: Consistent Network Behavior Across Linux and Desktop

Compose normally creates a **project default network**, allowing services to discover one another by service name.

Example `compose.yaml`:

```yaml
services:
  web:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - "printf 'compose-ok\\n' > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp"
    ports:
      - "127.0.0.1:8088:8080"

  client:
    image: alpine:3.20
    command: ["sleep", "3600"]
    depends_on:
      - web
```

Run in the directory containing the file:

```bash
docker compose up -d
docker compose ps
docker compose exec client wget -qO- http://web:8080/
curl http://127.0.0.1:8088/
```

Both calls return `compose-ok` once the app is ready:

1. `client` → `web:8080` uses **service-name DNS** on the project network.
2. Host → `127.0.0.1:8088` uses the **published port**.

What stays the same on Linux and Desktop is the **Compose configuration** and service names used between containers. What differs is **where the bridge actually resides, how host ports are forwarded, and whether the host OS routes directly to container IPs**.

Basic `depends_on` orders service startup, **without guaranteeing the HTTP server is ready to accept requests**. If `wget` fails due to a startup race, check logs/readiness and retry; real apps need healthchecks and proper dependency conditions.

When finished with the lab:

```bash
docker compose down
```

Run only inside the specific lab Compose project. Never run `docker compose down` on a project serving other workloads.

## 9. Container Network Modes: `bridge`, `host`, `none`

### 9.1. Bridge

`bridge` is the standard choice for services needing independent network namespaces. Use user-defined bridges for embedded DNS, membership control, and container→container connectivity.

```bash
docker network ls
docker network inspect bridge
docker network inspect net-lab
```

`net-lab` exists only between creation and lab cleanup. On Linux, `docker network inspect` shows Docker network config, while host tools like `ip addr` and `ip route` inspect Linux bridges/veths. On Desktop, bridge interfaces live inside the Linux VM, so the macOS/Windows host lacks the same view.

### 9.2. Host Networking

On **native Linux Docker Engine**, `--network host` makes the container share the **Linux host's** network namespace:

```bash
# Syntax example: container uses Linux host networking; -p is unnecessary.
docker run --rm --network host alpine:3.20 \
  sh -c 'cat /etc/resolv.conf'
```

Because there is no separate container bridge network, ports opened by container processes bind directly on the host. `-p`/`--publish` has no bridge-style effect and is normally ignored with a warning when combined with `--network host`.

**Limitations and risks:** ports easily collide with host processes, network isolation decreases, and internal services may become exposed. Never switch to host mode just to fix one failing `curl`. Network mode does not replace application permissions or firewalls.

On **Docker Desktop**, host networking support depends on version and settings. Newer Docker Desktop versions offer host networking as an **opt-in setting** operating mainly at the TCP/UDP layer; do not treat it as fully identical to sharing every physical macOS/Windows host interface or low-level socket. Check the options and limitations of your Desktop version before relying on host networking.

### 9.3. None

`--network none` intentionally attaches no standard Docker network to the container:

```bash
docker run --rm --network none alpine:3.20 \
  sh -c 'cat /etc/resolv.conf; cat /proc/net/route'
```

Suitable for network-free tasks or testing hidden network dependencies. It does not build a complete security sandbox by itself: containers still require privilege, mount, capability, and input controls.

## 10. Native Linux: Inspecting Host Routing and Firewalls

With Docker Engine directly on Linux, you can inspect:

```bash
# Run only on Linux hosts with these tools installed.
ip addr
ip route
docker network ls
docker network inspect bridge
```

A typical setup includes:

- Default bridge `docker0`, tied to the default `bridge` network.
- Separate bridges for user-defined networks, usually named `br-...`.
- `veth` interfaces, routes, and forwarding/masquerade rules created by Docker Engine.
- Host firewall/NAT backends: `iptables`, `nftables`, or another backend depending on version/config.

**Never paste sample firewall rules into production without understanding the chains Docker manages.** Docker manipulates firewall rules, and host firewall tools can interact or conflict with them. In some setups, published ports traverse a different path from standard host input rules.

When strict access policies are needed, use firewall mechanisms supported by Docker and your OS, and test from **an external machine**, not just `localhost`. `docker port` proves a mapping exists, not that the firewall blocks or permits traffic as designed.

## 11. Docker Desktop: VM Network Layer, DNS, Proxies, and VPNs

### 11.1. Not Seeing `docker0` on macOS/Windows Is Not a Bug

On macOS/Windows, Linux bridges and network namespaces do not run directly in the host OS kernel. Not finding `docker0` on macOS/Windows is completely normal.

When `docker network inspect` shows an internal subnet, it reflects Docker networking inside the Engine; it does not mean the host OS has a direct route to that subnet. **Do not manually add static routes to container IPs just because a native Linux guide suggests it.** Docker Desktop uses supported forwarding mechanisms, and internal subnets can change.

### 11.2. DNS and External Network Access

Containers use Docker-provided/forwarded DNS; Docker Desktop coordinates with host OS or Linux VM DNS and networking. When DNS fails, distinguish:

- **Docker service name** fails to resolve: likely different networks or wrong alias.
- **`host.docker.internal`** fails to resolve: likely Engine/backend/version differences or DNS config.
- **Internet/corporate domain** fails to resolve: likely host DNS, VPN, proxy, or corporate policy.
- DNS succeeds yet TCP fails: likely firewall, proxy, server not listening, or routing.

Inspect from inside a container:

```bash
docker run --rm alpine:3.20 cat /etc/resolv.conf
docker run --rm alpine:3.20 cat /etc/hosts
```

Do not assume the nameserver IP seen inside the container is the final physical DNS server. An internal resolver may forward queries through the backend and receive results governed by VPN/split DNS.

### 11.3. Proxies and VPNs

Docker Desktop integrates with host proxies and VPNs. Some corporate networks restrict VM traffic or require distinct proxy configs for builds, image pulls, and runtime requests. These three flows can follow different paths:

1. **Docker CLI/registry:** `docker pull`/`push` talks via the daemon/registry.
2. **BuildKit:** `RUN` steps during builds fetch dependencies via the builder's network/proxy settings.
3. **Container runtime:** apps inside containers reach the network according to network mode and runtime variables.

Hence `docker pull` succeeding **does not prove** `curl` inside a running container will reach every domain. Conversely, containers having Internet access while builds fail can reflect different builder proxy settings.

On Windows with the WSL 2 backend, interactions also occur among the Windows host, WSL distros, and Docker Desktop. Keep track of where each command runs, which environment `localhost` belongs to, and which Docker context is active. Do not treat every WSL distro as an independent Docker Engine when Desktop integration is active.

## 12. Observing and Troubleshooting Each Connection Hop

Identify which path a request takes before debugging:

```mermaid
flowchart TD
    A{"Where is the client?"}
    A -->|"Host OS"| B["Host -> published port"]
    A -->|"Container on same network"| C["Service name -> container port"]
    A -->|"Container calling host"| D["host.docker.internal / host gateway"]
    A -->|"Container calling Internet"| E["Container DNS / route / proxy"]
    B --> F{"Is listener bound properly?"}
    C --> G{"Shared Docker network + DNS?"}
    D --> H{"Which interface is host service listening on?"}
    E --> I{"DNS, VPN, NAT, firewall?"}
```

### 12.1. Common Errors and Causes Table

| Symptom | Possible error source | How to verify |
|---|---|---|
| Host calling `127.0.0.1:8088` gets refused | Container not running, wrong publish, app not listening, or bound to loopback inside container | `docker ps`, `docker port`, logs, check listener |
| Desktop host cannot reach `172.18.x.x` | Bridge IP lives inside the Linux VM | Use published host port; never treat bridge IPs as host endpoints |
| Container A calling `localhost:8080` misses B | Loopback of A, not B | Use `http://B:8080` on a shared network |
| Container cannot resolve `web` | Different networks or wrong service/alias | `docker network inspect`, `docker compose ps` |
| Container calling `host.docker.internal` fails on native Linux | Missing host-gateway mapping | Use `--add-host=host.docker.internal:host-gateway` when Engine supports it |
| `host-gateway` resolves to an IP yet host service refuses | Host service binds only `127.0.0.1` or firewall blocks gateway traffic | Check host listener/interface/firewall |
| Docker Desktop host publish works locally; another machine fails | Host port bound to loopback only or firewall/VPN blocks | Check `docker port`, OS firewall, and test from authorized client |
| `EXPOSE 8080` set yet no host port shown | `EXPOSE` is metadata, not published | Use `-p` or Compose `ports` |
| Port publishing reports `port is already allocated` | Host port already occupied by another process/container | `docker ps`, OS host port tools; choose another lab port |
| `--network host` differs from native Linux on Desktop | Desktop host networking disabled or Layer 4 limitations | Check Desktop version/options; use bridge + publish if sufficient |
| Container has no Internet despite host having network | DNS/proxy/VPN/route or VM/container policy differs | Check DNS, Docker Desktop settings, runtime network |
| `docker pull` succeeds yet `RUN apk add` fails | Builder network/proxy path differs from pull path | Check BuildKit build logs, resolver/proxy, and target registry |
| Linux host shows no `docker0` bridge | Rootless/different backend, no bridge created yet, or Desktop VM | Check Docker context, driver, and actual Engine |
| Same image gets different IPs on Linux vs. Desktop | Different Docker network subnets | Use DNS service names/port mappings; never hardcode container IPs |
| Container service listens only on `127.0.0.1` | Listener ignores traffic arriving on container's network interface | Bind appropriate container interface and restrict access at publish/firewall layer |
| Remote context build/run works yet laptop `localhost` fails | Published port sits on the remote daemon host | Use permitted remote address or approved tunnel |

### 12.2. Read-Only Diagnostic Command Set

```bash
# Confirm which daemon is targeted.
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'

# Inspect Engine networks and containers.
docker network ls
docker network inspect bridge
docker ps -a

# When target container name is known and exists:
docker port CONTAINER_NAME
docker inspect CONTAINER_NAME --format '{{json .NetworkSettings}}'
docker logs CONTAINER_NAME

# Check DNS/hosts inside a test container.
docker run --rm alpine:3.20 cat /etc/resolv.conf
docker run --rm alpine:3.20 cat /etc/hosts
```

`CONTAINER_NAME` is a placeholder. Distinguish Docker network configuration from application listener state and from live requests sent from **the client's actual location**. Reading config without running a probe is rarely enough to prove end-to-end connectivity.

### 12.3. Ordered Debug Checklist

1. Determine whether the request runs **inside a container, on the host OS, or on another machine**.
2. Identify the active Docker context and real daemon/host.
3. Check the application process, port, and bind address.
4. If the client is on the host: check `-p`/Compose `ports`, host IP, and firewalls.
5. If the client is another container: check network membership and service-name DNS.
6. If a container calls the host: check `host.docker.internal`/`host-gateway` and the host listener.
7. If Internet/domain access fails: separate DNS, proxies, VPNs, and routing.
8. Compare native Linux vs. Desktop layer by layer rather than comparing raw bridge IPs.

## 13. Network Security When Moving Between Linux and Docker Desktop

### 13.1. Publish Only Necessary Ports

When an app only serves the developer's machine:

```bash
docker run --rm -p 127.0.0.1:8088:8080 IMAGE
```

This assumes the image listens on `8080`. When external access is needed, explicitly design host bindings, TLS, authentication, reverse proxies, and firewalls instead of removing `127.0.0.1` casually.

In multi-user hosts or environments where malware could run locally, loopback is not a complete security boundary. Authorized processes or containers may reach host loopback services; enforce application-layer protection as well.

### 13.2. Do Not Treat a Bridge Network as an Absolute Trust Boundary

User-defined networks scope connectivity and provide service discovery, but do not replace authentication. Containers on the same network can call services without port publishing. Omitting host port publishing for a database **reduces exposure outside the Docker network**, yet other apps on the same network can still connect.

For production, segment networks by necessity, run containers with least privilege, keep secrets out of images, apply patches, and enforce infrastructure network policies. On Docker Desktop, also guard Docker socket access, filesystem sharing, and which apps may invoke Docker Engine.

### 13.3. Do Not Use Host Networking as a Default “Patch”

Host networking helps certain specialized workloads, but brings port conflict risks and reduces network isolation. It also has limits on Docker Desktop. Prefer **user-defined bridges + service DNS + precise port publishing** for standard web/API and container-to-container workloads.

### 13.4. Validate from the Real Client's Vantage Point

A URL opening on your laptop does not prove users on a LAN, VPN, or the Internet can reach it—and vice versa. When auditing security, test from the **expected connection sources** and document host interfaces, firewalls, reverse proxies, and active network policies.

## 14. When Must Your Deployment Approach Adapt?

| Requirement | On native Linux | On Docker Desktop | Recommendation |
|---|---|---|---|
| Developer opens web app | Publish `127.0.0.1:8088:8080` | Same syntax, via Desktop port forwarding | Use published ports; do not rely on container IP |
| Service A calls Service B | User-defined bridge + DNS | User-defined bridge + DNS inside VM | Use service names and container ports |
| Container calls mock API on host | Gateway/host address or host network per design | `host.docker.internal` where supported | Verify host listener and policy |
| Debug container IP directly from host | Often works when routes/firewalls allow | Normally unreachable directly | Prefer published ports or debug from a container on the same network |
| Reach Internet over VPN | Linux host kernel DNS/routing/policy | Host VPN + Desktop backend/VM | Verify DNS/proxy per environment |
| Need host networking for special workload | Linux host's network namespace | Check Desktop feature/limitations | Never assume identical behavior |
| Deploy to remote server | Host ports belong to remote server | Unrelated to laptop's localhost | Use valid remote endpoint/tunnel |
| Connect from laptop to containerized DB | Controlled host port publishing | Controlled host port publishing | Never publish DB on all interfaces unnecessarily |

In workflows spanning Dockerfiles, BuildKit, Compose, and registries, networking rules must align with **Docker context** and target infrastructure architecture. The same image can run identically in dev and production while connectivity varies with network namespaces, host/VM layers, firewalls, and port publishing.

## 15. Self-Check Questions

1. On native Linux, where does `docker0` typically live? Why isn't it visible on a macOS/Windows host running Docker Desktop?
2. Is a container IP like `172.18.0.2` from `docker inspect` a stable endpoint directly reachable from every host?
3. Why does `curl http://localhost:8080` from container A fail to connect to container B on the same network?
4. What is the difference between a server binding `127.0.0.1` vs. `0.0.0.0` **inside a container** when accepting traffic from a published host port?
5. Does `EXPOSE 8080` automatically open a host port? What does `-p 127.0.0.1:8088:8080` do?
6. Why should two containers on the same user-defined bridge call each other by service name instead of internal IP?
7. On Docker Desktop, where does `host.docker.internal` connect? Does it replace Docker service DNS?
8. On Linux Docker Engine, what does `--add-host=host.docker.internal:host-gateway` solve? Why might calling a loopback-bound host service still fail?
9. When Docker CLI uses a remote context, does `127.0.0.1` on the laptop automatically point to the remote daemon's published ports?
10. Why should `--network host` on Docker Desktop not be treated as completely identical to native Linux host networking?
11. Why does `docker pull` succeeding not guarantee BuildKit `RUN` steps or running apps inside containers have Internet access?
12. If the host reaches `127.0.0.1:8088` yet another machine on the LAN cannot, name at least three things to inspect.
13. Why should you not publish a database on `0.0.0.0` just for debugging convenience?
14. In Compose, should `client` call `web:8080` or `localhost:8088`? When is the second address used?
15. When moving from Docker Desktop to Linux production, which network configuration assumptions should be re-verified rather than hardcoded?

### Reference Answers

- **Q1–2:** Bridges/network namespaces live in the Linux kernel running the Engine; Docker Desktop uses a Linux VM. Container IPs are not fixed public endpoints.
- **Q3–5:** `localhost` is per-namespace; apps should listen on the required container interface. `EXPOSE` is metadata, while `-p` creates host-port access.
- **Q6–8:** Service DNS solves container→container; `host.docker.internal` or `host-gateway` serves container→host and still depends on listeners/firewalls.
- **Q9–11:** Remote contexts and Docker Desktop have distinct network layers; host networking has caveats, and build/runtime/pull follow different network paths.
- **Q12–15:** Check host binding, firewalls, VPNs, and client location; open only necessary ports. Compose containers call services by service name and container port.

**Conclusion:** The biggest difference lies not in Docker CLI syntax, but in **the boundaries of Linux network namespaces and where Docker Engine executes**. On native Linux, bridges and routing live on the Linux host; on Docker Desktop, they mainly live inside a virtualized Linux environment and the host reaches containers through forwarding. By using service names, proper port publishing, `host.docker.internal` or suitable gateways—and verifying listeners, DNS, firewalls, and Docker contexts—teams can move applications cleanly between laptops and Linux servers without brittle assumptions about `localhost` or internal container IPs.
