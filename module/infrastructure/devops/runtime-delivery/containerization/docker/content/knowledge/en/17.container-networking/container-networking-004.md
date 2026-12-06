# Creating, Listing, and Inspecting Networks with `docker network`

## Objectives and Context

In the **Container Networking** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we do not just run standalone containers—we also connect processes: an API calling a database, a reverse proxy forwarding requests to a backend, a monitoring tool scraping a service, and test containers communicating with one another. Docker Engine provides **network objects** and the `docker network` command group to manage how containers connect, resolve names, and exchange traffic.

When packaging applications with Dockerfiles, BuildKit, and Compose, knowing how to inspect networks helps separate application bugs from DNS, connectivity, driver, or firewall issues. This lesson focuses on **creating, listing, and inspecting networks**, while using `connect`, `disconnect`, and `rm` to verify what changes when a container joins or leaves a network.

### What You Will Be Able to Do After This Lesson

1. Explain what a Docker network is, distinguishing a network object from container endpoints, IPs, DNS, and port publishing.
2. List networks with `docker network ls`, read the `NETWORK ID`, `NAME`, `DRIVER`, and `SCOPE` columns, and use `--filter` and `--format`.
3. Create a **user-defined bridge** with `docker network create`, choose meaningful names, and configure drivers, labels, and IPAM as needed.
4. Use `docker network inspect` to read the driver, subnet/gateway, `Internal`/`Attachable` flags, container endpoints, and key options.
5. Run two containers on the same network, reach each other by **container name**, and verify both name resolution and real HTTP/TCP connectivity.
6. Use `docker network connect`/`disconnect`, explain network isolation, and understand why a container can join multiple networks.
7. Distinguish the default bridge from a user-defined bridge and understand the applicability of `host`, `none`, and `overlay`.
8. Detect wrong-network errors, missing DNS, `localhost` mistakes, wrong ports, subnet conflicts, and Compose misconfigurations.
9. Perform controlled cleanup without deleting networks still in use by other applications.

> **Mindset to remember:** `docker network create` creates a **network object**; it does not create an application, a fixed IP, or open public ports. `docker network ls` gives the list; `docker network inspect` gives the configuration and endpoints; to confirm services truly communicate, you still must verify **DNS, sockets, listeners, and policy**.

## 1. What Does a Docker Network Consist Of?

On Docker Engine running Linux containers, a standard user-defined bridge network uses Linux networking primitives (network namespaces, virtual Ethernet interfaces, a bridge, routing/NAT, and firewall rules matching Engine configuration). A container attaches to a network through an **endpoint**, which can hold IPv4/IPv6 addresses, a MAC address, and service-name resolution.

```mermaid
flowchart TB
    HOST["Docker Engine on Linux host"]
    HOST --> N["User-defined bridge: lab04-app"]
    N --> A["Container api<br/>Endpoint A / IP A"]
    N --> B["Container db<br/>Endpoint B / IP B"]
    A <-->|"Call db name and app port"| B
    HOST --> L["Host network interfaces / routing"]
    L -. "Egress or published ports<br/>depends on driver/firewall" .-> N
```

A network gives endpoints **network-layer transport**, but it does not guarantee that the remote process is listening, the application permits access, or a firewall is not blocking the connection. For example, container `api` may resolve `db`, yet `db:5432` still fails if the database is not ready or binds only to `127.0.0.1` inside container `db`.

### 1.1. Components Not to Equate

| Component | Example | Meaning |
| --- | --- | --- |
| Network object | `lab04-app` | Docker-managed connectivity group with driver and IPAM |
| Network driver | `bridge` | How connectivity is created and handled on a host/cluster |
| Endpoint | Container `api` attached to `lab04-app` | A container's membership attachment to a specific network |
| Container IP | `172.x.y.z` on that network | Address that can change when a container is recreated |
| DNS name/alias | `api`, `db` | More stable identity than an IP within a supported network scope |
| Container port | `8080/tcp` | Port a process listens on inside the container's network namespace |
| Published port | `127.0.0.1:8080:80` | Access rule from the host/outside per address binding, driver, and firewall |
| Docker context | `default`, remote context | Identifies which Docker daemon is being controlled |

**Important:** Containers on the **same user-defined bridge network** can normally communicate directly over each other's ports **without `-p`**. The `-p` flag exposes a container port through the host; it is not a prerequisite for internal container-to-container calls.

### 1.2. Scope per Docker Engine

A standard local `bridge` network exists within the scope of **a single Docker Engine host**. Identical network names on two separate hosts do not put containers on the same cross-host network. Multi-host networking in Docker Swarm uses the `overlay` driver and its own cluster prerequisites; orchestrators like Kubernetes have different networking models not managed solely by `docker network create`.

On Docker Desktop, the Engine may run inside a Linux VM; on rootless Docker and Windows containers, networking drivers and host exposure behave differently. In the hands-on sections, examples target **Docker Engine running Linux containers**, and commands should run against a test daemon with appropriate permissions.

## 2. Check Your Environment Before Creating Networks

Recommended inspection commands to run first:

```bash
docker version
docker context show
docker info --format 'Daemon={{.Name}} OS={{.OSType}}'
docker network ls
```

Verify the **Server** section of `docker version` succeeds. If the CLI cannot reach the daemon, fix your Docker context/socket before running `network create`. `docker context show` shows the selected context; variables such as `DOCKER_HOST` or `DOCKER_CONTEXT` can also affect the target endpoint, so compare the context and connected server whenever unsure.

### 2.1. Networks Commonly Seen on Linux Docker Engine

A fresh or standalone Linux Docker Engine usually includes built-in networks:

```text
NETWORK ID     NAME      DRIVER    SCOPE
...            bridge    bridge    local
...            host      host      local
...            none      null      local
```

This is **illustrative output**, not measured output from your machine. Additional networks may exist from Compose, Swarm, Docker Desktop, or other apps.

| Network / driver | General purpose | Notes |
| --- | --- | --- |
| Default `bridge` | Connects containers on the Engine's default bridge | Lacks automatic container-name DNS like user-defined bridges by default; prefer user-defined bridges for apps |
| User-defined `bridge` | Connects containers on one host, with DNS/aliases | Best for labs, local Compose, and most single-daemon apps |
| `host` | Shares the host's network namespace (where supported) | No bridge-style network isolation; `-p` does not apply as on bridge |
| `none` / `null` | Attaches no standard networking to the container | Useful for offline tasks; loopback may still exist |
| `overlay` | Multi-host network in Docker Swarm | Requires Swarm/setup; does not work cross-host via `network create` on a plain daemon |
| Plugin driver | Third-party managed network | Requires plugin, permissions, and dedicated operations |

Do not run `docker network rm bridge`, `host`, or `none` to “clean up”; built-in networks are not managed like custom lab networks.

### 2.2. How Default Bridge and User-Defined Bridge Differ

Docker usually attaches a container to the default `bridge` if `--network` is omitted and daemon settings allow. User-defined bridges allow containers to communicate via **names/aliases with Docker embedded DNS**, which is far cleaner than hardcoding IPs.

```bash
# Run on the default bridge (illustrative only):
docker run --rm --network bridge alpine:3.22 ip addr

# Run on a user-defined network (only when this network exists):
docker run --rm --network lab04-app alpine:3.22 ip addr
```

The difference is not just the network name: Docker manages isolation, options, and lifecycle separately for user-defined bridges, and containers can connect/disconnect after creation. Legacy `--link` on the default bridge should not be used for new service discovery designs.

## 3. Creating a User-Defined Bridge with `docker network create`

Basic command:

```bash
docker network create --driver bridge lab04-app
```

Normally this returns a network ID (hex string); `lab04-app` is the **name** for referencing it. Docker Engine creates the network object and allocates an IPAM subnet from the daemon's pool when no subnet is specified. A network existing does not mean any containers are attached yet.

The creation commands in Section 3 are **examples of different ways to configure the same network**; when doing the lab end-to-end, **pick one creation method at Step 2 of Section 6** instead of running every `network create lab04-app` example sequentially.

### 3.1. Syntax and Option Meanings

```text
docker network create [OPTIONS] NETWORK
```

| Option | Effect |
| --- | --- |
| `--driver bridge` or `-d bridge` | Selects the network driver; if omitted, default depends on Engine/config |
| `--label key=value` | Adds administrative metadata; useful for filtering lab/project networks |
| `--subnet CIDR` | Specifies the IPAM range; must avoid overlapping other subnets, host networks, or VPNs |
| `--gateway IP` | Sets the gateway for the corresponding subnet when supported by driver/IPAM |
| `--ip-range CIDR` | Restricts the dynamic allocation pool within the subnet (per IPAM support) |
| `--aux-address name=IP` | Reserves/excludes specific addresses in IPAM where appropriate |
| `--internal` | Creates a network that restricts external connectivity per driver/Engine mechanics |
| `--ipv6` | Enables IPv6 on the network; requires Engine/IPAM/host support |
| `--attachable` | Allows standalone containers to attach to networks requiring attachability, often key for Swarm overlays |
| `--opt key=value` | Driver-specific options, such as bridge networking options |
| `--config-only` / `--config-from` | Used for advanced network configuration management |

Do not turn on every flag simply because the CLI accepts it. Some apply only to specific drivers; `--attachable` is not needed for simple **local user-defined bridges**. For `overlay`, Swarm prerequisites and attachability must be evaluated separately.

### 3.2. Naming and Labeling for Operations

Lab example:

```bash
docker network create \
  --driver bridge \
  --label training.module=docker-networking \
  --label training.lesson=network-004 \
  lab04-app
```

Duplicate or similar network names can cause ambiguity in references and administration depending on daemon version and scope. Do not treat a network name as a security identity or a substitute for checking IDs. When repeating labs, run `docker network ls`/`inspect` first to avoid modifying or deleting someone else's resources.

Labels help automation target the right resources:

```bash
docker network ls --filter 'label=training.lesson=network-004'
docker network inspect lab04-app --format '{{json .Labels}}'
```

Labels help with inventory, but they are **not ACLs**: anyone with permission to manage Docker networks can create resources with identical labels. Do not use labels as sole proof before deleting networks on a shared daemon.

### 3.3. When Should You Specify a Subnet/Gateway?

By default, Docker picks an IPAM subnet from available daemon pools. That is usually sufficient for Compose/local apps.

**Syntax illustration** with a dedicated lab range:

```bash
# DO NOT run verbatim if this range overlaps an existing LAN/VPN/route.
docker network create --driver bridge \
  --subnet 172.30.44.0/24 \
  --gateway 172.30.44.1 \
  lab04-custom-ipam
```

If a container needs a static IP, runtime `--ip` can be used on a user-defined network with matching IPAM config. Still, application designs should prefer **DNS names or service names**, because IPs can change when containers recreate. Custom subnets can conflict with VPNs, cloud networks, corporate networks, or other bridges; survey routing tables and IP plans first.

### 3.4. Caution with `--internal`, IPv6, and NAT

`--internal` is useful for restricting egress from containers on that network per Docker's mechanism. However, it **does not replace firewalls, network policies, or host controls**: if a container has multiple network attachments, the app can still exit via another network; driver/IPv6/gateway options also change traffic paths.

`--ipv6` depends on Docker Engine and host support, IPAM addresses, and routing/firewall configuration; it does not automatically give containers globally routable Internet IPv6. When exposing public ports or altering `com.docker.network.bridge.*` driver options, assess firewall/NAT rules rather than assuming safety from `docker network inspect` alone.

## 4. Listing and Filtering with `docker network ls`

Common command:

```bash
docker network ls
```

Sample output:

```text
NETWORK ID     NAME          DRIVER    SCOPE
7f8e9d0a1b2c   bridge        bridge    local
3a4b5c6d7e8f   host          host      local
0a1b2c3d4e5f   none          null      local
8b9c0d1e2f3a   lab04-app     bridge    local
```

This is **illustrative data**. Actual Network IDs differ per Docker daemon. Memorable names help humans reference networks; the **network ID** uniquely identifies a network object and should be verified before controlled edits or deletions.

### 4.1. Reading the Columns

| Column | Question answered |
| --- | --- |
| `NETWORK ID` | Which network object? `docker network ls` truncates IDs by default; `--no-trunc` prints full IDs |
| `NAME` | Network name assigned by Docker or the user |
| `DRIVER` | Which driver backs the network, e.g., `bridge`, `host`, `null`, `overlay` |
| `SCOPE` | Driver/network scope, e.g., `local` or `swarm` |

`SCOPE=local` does not mean the network permits only container-local traffic. It describes the network's management scope; Internet access, host access, and inter-container reachability depend on driver, firewalls, and runtime settings.

### 4.2. Filtering by Name, Driver, Label, and Scope

```bash
# List only networks whose name matches the filter.
docker network ls --filter name=lab04

# List only bridge networks.
docker network ls --filter driver=bridge

# List only local-scope networks.
docker network ls --filter scope=local

# Filter by a specific label value.
docker network ls --filter 'label=training.lesson=network-004'

# Show full network IDs instead of truncated ones.
docker network ls --no-trunc
```

A single command can take multiple `--filter` flags; exact matching semantics depend on how the Docker CLI/Engine handles each key and version. If a filter matches multiple similarly named/labeled networks, verify **each ID and `inspect` output** before deleting.

### 4.3. `--format`: Structured Output for Scripts

```bash
# Table format example.
docker network ls \
  --format 'table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}'

# Compact format for inventory logs:
docker network ls \
  --format '{{.Name}} {{.Driver}} {{.Scope}}'

# Print only bridge network names:
docker network ls --filter driver=bridge --format '{{.Name}}'
```

Note: supported template fields differ between `docker network ls`, `docker network inspect`, and container `docker inspect`. `ls` gives a **summary**; to inspect subnets, gateways, or attached containers, use `inspect`.

### 4.4. Does `ls` Tell You Whether a Network Is Active?

Not completely. `docker network ls` lists network objects even when **zero containers** are attached. It does not guarantee DNS resolves, a service is listening, or endpoints are allowed to connect. Those must be checked at the network inspect, container inspect, and live request levels.

## 5. Checking Configuration and Endpoints with `docker network inspect`

Basic command:

```bash
docker network inspect lab04-app
```

This returns a JSON array. Common fields for a **user-defined bridge on Linux**:

```json
[
  {
    "Name": "lab04-app",
    "Id": "<network-id>",
    "Created": "<timestamp>",
    "Scope": "local",
    "Driver": "bridge",
    "EnableIPv6": false,
    "IPAM": {
      "Driver": "default",
      "Config": [
        {
          "Subnet": "172.x.y.0/24",
          "Gateway": "172.x.y.1"
        }
      ]
    },
    "Internal": false,
    "Attachable": false,
    "Containers": {},
    "Options": {},
    "Labels": {
      "training.module": "docker-networking"
    }
  }
]
```

This is **abbreviated JSON to illustrate structure**, not a complete payload from Docker Engine. `172.x.y.0/24` and `<network-id>` are placeholders, not valid addresses/IDs. Different daemons may include extra fields or values, especially with overlay/Swarm, IPv6, or Docker Desktop.

### 5.1. Key Fields

| Field | Meaning | How to use it |
| --- | --- | --- |
| `Name`, `Id` | Name and ID of the network object | Verify you are inspecting the right object |
| `Driver`, `Scope` | Network technology and scope | Distinguish local bridge from Swarm overlay |
| `IPAM.Driver`, `IPAM.Config` | IP allocation driver, subnet, gateway, IP ranges if set | Spot IP range conflicts |
| `EnableIPv6` | IPv6 status on the network | Assess v4/v6 connectivity |
| `Internal` | Whether the network is configured as internal | Check against egress requirements |
| `Attachable` | Whether standalone containers can attach per driver behavior | Important for certain overlay networks |
| `Containers` | Endpoints/containers currently tracked by the network | Identify who is using the network |
| `Options` | Driver-specific settings | Analyze bridge name, gateway/NAT options when present |
| `Labels` | Administrative metadata | Trace projects/labs |

Do not treat `Containers: {}` as absolute proof that no non-Docker process uses a Linux bridge; it reports endpoints **managed by Docker**. On overlay networks, the endpoint list may reflect only what is visible from that node/daemon rather than cluster-wide service state.

### 5.2. Extracting Specific Fields with Go Templates

```bash
docker network inspect lab04-app \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'

docker network inspect lab04-app \
  --format 'Internal={{.Internal}} Attachable={{.Attachable}} IPv6={{.EnableIPv6}}'

docker network inspect lab04-app \
  --format '{{json .IPAM.Config}}'

docker network inspect lab04-app \
  --format '{{json .Containers}}'

docker network inspect lab04-app \
  --format '{{json .Labels}}'
```

For networks with multiple containers, list the names and IPs of Docker-tracked endpoints:

```bash
docker network inspect lab04-app \
  --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}}{{println}}{{end}}'
```

`IPv4Address` typically appears in CIDR notation like `172.x.y.z/16`, not as a bare IP without a prefix. Use this output for verification; **do not hardcode dynamic IPs** into applications or store them as permanent addresses.

### 5.3. Distinguishing `network inspect` from `container inspect`

The network object tells you **who is connected to that network**. Container inspect tells you **which networks a specific container belongs to**:

```bash
# Requires an existing real container.
docker inspect <container-id> \
  --format '{{json .NetworkSettings.Networks}}'
```

When a container attaches to multiple networks, each network can have a different IP, gateway, aliases, and endpoint ID. Looking at a single IP from `docker inspect` and assuming the container has one interface is insufficient.

To extract the endpoint for a network whose name contains a hyphen from a container template:

```bash
docker inspect <container-id> \
  --format '{{json (index .NetworkSettings.Networks "lab04-app")}}'
```

`<container-id>` is a placeholder; replace it with a real name/ID. If not attached to `lab04-app`, `index` may return empty or vary by template/version; inspect `.NetworkSettings.Networks` as a whole first.

### 5.4. Questions `inspect` Does Not Fully Answer

`docker network inspect` **does not replace**:

- Checking whether the application binds `0.0.0.0`, `127.0.0.1`, or another address.
- Testing runtime DNS inside the container (`nslookup`, `getent hosts`) and actual HTTP/TCP requests.
- Checking iptables/nftables/host firewalls, cloud security groups, or external policies.
- Measuring latency, packet loss, MTU, or throughput.
- Evaluating whether traffic is encrypted **between nodes**.

Therefore, a diagnostic workflow should start with metadata and finish with **real connectivity tests** from the right source to the right destination.

## 6. Lab A — Creating and Inspecting a User-Defined Bridge

**Prerequisites:** Linux Docker Engine (or Docker Desktop running Linux containers), matching Docker CLI/Compose, permission to create networks/containers, and ability to pull `nginx:alpine` and `busybox:1.36`. Shell syntax differs between Bash and PowerShell when using shell variables; basic commands here need no host path interpolation.

**Safety:** Use an authorized lab Docker context/daemon. Do not run on a production daemon; do not delete similarly named networks/containers if they already existed beforehand. The names `lab04-app`, `lab04-web`, and `lab04-client` are **reserved for this lab**.

### Step 1 — Check Before Creating

```bash
docker context show
docker network ls
docker ps -a --format 'table {{.Names}}\t{{.Status}}'

# If these lab names already exist, do not overwrite or delete others' resources.
docker network inspect lab04-app
```

Before creation, `docker network inspect lab04-app` is expected to report **network not found**. If it already exists, stop and pick different demo names or verify it is your own leftover resource from an earlier run.

### Step 2 — Create the Network and Inspect Metadata

```bash
docker network create --driver bridge \
  --label training.module=docker-networking \
  --label training.lesson=network-004 \
  lab04-app

docker network ls --filter name=lab04-app
docker network inspect lab04-app \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
docker network inspect lab04-app \
  --format '{{json .IPAM.Config}}'
docker network inspect lab04-app \
  --format '{{json .Containers}}'
```

Expect `Driver=bridge`, `Scope=local`, and `Containers` initially `{}`. `IPAM.Config` shows the daemon-chosen subnet/gateway; **you do not need to memorize a specific IP range** to complete the lab.

### Step 3 — Run a Web Server on the Network Without Publishing Ports

```bash
docker run -d --name lab04-web \
  --network lab04-app \
  nginx:alpine

docker ps --filter name=lab04-web
docker network inspect lab04-app \
  --format '{{json .Containers}}'
```

`nginx:alpine` serves HTTP by default on **container port 80**. We **omit `-p`** to focus on container-to-container connectivity within the same network. Do not expect `http://localhost:80` on the host to reach this lab's Nginx.

### Step 4 — Run a Client on the Same Network and Query by Name

```bash
docker run -d --name lab04-client \
  --network lab04-app \
  busybox:1.36 sh -c 'sleep 3600'

# Test DNS on the user-defined bridge.
docker exec lab04-client nslookup lab04-web

# Verify HTTP without knowing the web container's IP.
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Expect `nslookup` to resolve `lab04-web` to an internal IP and `wget` to print Nginx's default HTML page. Utilities in `busybox:1.36` can vary slightly by tag/platform; if `nslookup` or `wget` is absent, use an approved debug image with suitable tools rather than modifying a production Nginx container.

**What this just proved:** The client reaches the server by **container name** on a user-defined bridge without publishing port 80 to the host or hardcoding IP addresses.

### Step 5 — Inspect Both Endpoints from Both Sides

```bash
docker network inspect lab04-app \
  --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}}{{println}}{{end}}'

docker inspect lab04-web \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect lab04-client \
  --format '{{json .NetworkSettings.Networks}}'
```

Expect `lab04-app` to show two endpoints. If the server's IP changes on recreation, the client should keep using `lab04-web` or a Compose **service name** rather than saving an IP in application config.

### Step 6 — Verify the True Meaning of `localhost`

```bash
# 127.0.0.1 inside client is client's own loopback, not lab04-web.
docker exec lab04-client sh -c \
  'wget -T 3 -qO- http://127.0.0.1:80/ || echo "no web server on client loopback"'
```

With no web server inside `lab04-client`, requests to `127.0.0.1:80` are expected to fail. This is the classic mistake when configuring an API to call a DB at `localhost:5432`: the API is actually calling itself, **not** the DB container. On a user-defined bridge, use the DB/service name and its listening application port.

## 7. Lab B — `connect`/`disconnect` and Network Isolation

A container can join **multiple Docker networks** simultaneously; each attachment creates a corresponding endpoint. This lets you place a reverse proxy on a frontend network, an API on both frontend/backend, and a database only on backend. However, a **multi-homed** container attached to multiple networks is a trust boundary: it can communicate across all networks it joins, even if those networks are otherwise separate.

### Step 1 — Create a Second Network Without Attaching Nginx

Continuing from the Section 6 lab while `lab04-web` and `lab04-client` are running:

```bash
docker network create --driver bridge \
  --label training.lesson=network-004 \
  lab04-isolated

docker network ls --filter name=lab04
docker network inspect lab04-isolated \
  --format '{{json .Containers}}'
```

Expect `lab04-isolated` to have no endpoints yet. The name `isolated` here simply means **a second network without Nginx**, **not** that the network was created with `--internal` or cut off from the Internet. Distinguish **isolation between network objects** from an **`--internal` network**.

### Step 2 — Attach the Client to the Second Network as Well

```bash
docker network connect lab04-isolated lab04-client

docker inspect lab04-client \
  --format '{{json .NetworkSettings.Networks}}'

docker network inspect lab04-app \
  --format '{{json .Containers}}'

docker network inspect lab04-isolated \
  --format '{{json .Containers}}'
```

Expect `lab04-client` to have endpoints on **both networks**, while `lab04-web` remains only on `lab04-app`. The client **can still reach** Nginx because both containers still share `lab04-app`:

```bash
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

This is an important verification: connecting to a second network **does not automatically disconnect the first**.

### Step 3 — Disconnect the Client from the Shared Network with Web

```bash
docker network disconnect lab04-app lab04-client

docker inspect lab04-client \
  --format '{{json .NetworkSettings.Networks}}'
docker network inspect lab04-app \
  --format '{{json .Containers}}'
```

Expect `lab04-client` to have only `lab04-isolated`, while `lab04-web` stays on `lab04-app`. Test resolution/connectivity:

```bash
# Expected to fail reaching web via a DNS name that exists only on another network.
docker exec lab04-client sh -c \
  'if wget -T 3 -qO- http://lab04-web:80/; then \
     echo "UNEXPECTED: investigate other routes or DNS"; \
   else \
     echo "EXPECTED: client cannot reach web by lab04-app name"; \
   fi'
```

On standalone lab networks, the expected outcome is failure because no resolution/routing path remains. **Do not treat a single timeout as sole proof of isolation**: check `.NetworkSettings.Networks`, DNS servers, host routing, and whether published ports or other paths exist. If an external DNS server happens to resolve `lab04-web` unusually, investigate.

### Step 4 — Reconnect to Restore Communication

```bash
docker network connect lab04-app lab04-client
docker exec lab04-client nslookup lab04-web
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Expect the request to succeed again. The client's IP on `lab04-app` may differ from before disconnection; **names** are more stable service identifiers than dynamic IPs.

### Step 5 — Distinguish Running vs. Stopped Containers

`docker network connect`/`disconnect` supports changing attachments on existing containers in many cases, including running ones, though runtime endpoint behavior depends on driver and Engine version. In production, declare connections in Compose or your orchestrator rather than relying on manual `connect` edits: manual changes outside declarative config can be lost when containers recreate.

Testing on a running container shows immediate effects, but does not automatically update Compose-managed deployments.

## 8. Properly Scoped Network Removal with `docker network rm`

After finishing the lab, Docker requires endpoints using a network to be removed before removing the network:

```bash
# Remove only the two containers with exact lab names,
# after confirming you created them.
docker ps -a --filter name=lab04-web
docker ps -a --filter name=lab04-client
docker rm -f lab04-client lab04-web

# Re-inspect before removing networks.
docker network inspect lab04-app --format '{{json .Containers}}'
docker network inspect lab04-isolated --format '{{json .Containers}}'

# Remove only the two networks created by this lab.
docker network rm lab04-app lab04-isolated
docker network ls --filter name=lab04
```

`docker rm -f` **force-stops and removes** the named containers. Use it only when certain they are your own test containers; if pre-existing containers shared those names, stop and investigate instead of deleting. `docker network rm` normally **returns an error** if active endpoints remain; do not detach critical application containers.

### 8.1. Why Should You Not Use `docker network prune` to Finish a Lesson?

```bash
# Syntax display only; DO NOT run on a shared daemon without inventorying first.
docker network prune
```

This command can delete **many custom networks not currently referenced by any container**, including networks belonging to other paused projects. It is not a “remove only lab04 networks” tool. You can filter with `--filter label=...` in proper administrative workflows, yet you should still verify scope and network IDs first.

If a network has zero containers yet is needed for an upcoming deployment, `prune` can break automation or Compose `external: true` configs. The safe option is **deleting only verified names/IDs** after inspecting.

### 8.2. Networks and Containers Have Separate Lifecycles

- `docker network create` creates a network object independently of containers.
- `docker run --network ...`/`network connect` attaches endpoints.
- `docker stop` does not delete containers or networks; endpoint visibility depends on lifecycle state.
- `docker rm` deletes a container and its network attachment references.
- `docker network rm` deletes a **network object** once no active endpoints remain; it does not delete images, Dockerfiles, host data, or volumes.

Do not lump all object lifecycles into one cleanup command to “simplify”: images, containers, networks, volumes, and BuildKit cache each have different retention policies.

## 9. Networks Created and Managed by Docker Compose

Compose places multi-container applications onto declared networks. By default, a Compose project does not attach to every host network; it usually creates a dedicated **user-defined bridge network** for the project unless configured otherwise.

### 9.1. Default Compose: Service-Name DNS

Example `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
  client:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 600"]
```

Then:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec client nslookup web
docker compose exec client wget -T 5 -qO- http://web:80/
```

Compose uses the project's default network and provides the DNS name **`web`** within that network, so `client` can call `http://web:80/`. You do not need the Compose-generated container name or Engine-assigned IP. In Compose, prefer **service names** over container IDs and avoid setting `container_name` unless truly necessary.

### 9.2. Explicit Frontend/Backend Declarations

```yaml
services:
  proxy:
    image: nginx:alpine
    networks: [frontend]
    ports:
      - "127.0.0.1:8080:80"

  api:
    image: alpine:3.22
    command: ["sleep", "600"]
    networks: [frontend, backend]

  db:
    image: alpine:3.22
    command: ["sleep", "600"]
    networks: [backend]

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

This is a **topology model**, not a real API/DB stack: `api` and `db` only run `sleep`, with no real services listening. `proxy` has an endpoint on `frontend`, `db` on `backend`, and `api` attaches to both. `backend: internal: true` restricts external access per Engine mechanics; it **does not block all paths** when `api` also attaches to `frontend`. If `api` is compromised, it can still access backend services allowed on the network; segmentation is only **one defensive layer**.

Port mapping `127.0.0.1:8080:80` scopes host exposure per Engine configuration, though actual source reachability depends on version, Docker Desktop, firewalls, and host network settings. Do not equate port publishing with **same-network container-to-container communication** over internal ports.

### 9.3. Actual Network Names May Carry a Project Prefix

With:

```yaml
networks:
  backend:
    driver: bridge
```

Compose normally creates a network named `<project>_backend`, not simply `backend`. The project name depends on the project directory, `-p`, `COMPOSE_PROJECT_NAME`, and Compose settings. Therefore:

```bash
docker compose config
docker network ls --filter driver=bridge

# Filter Compose networks by project label, substituting the actual project name:
docker network ls --filter 'label=com.docker.compose.project=<project>'
```

`<project>` is a documentation placeholder; replace it with the real name. Do not guess network names from folder names without checking `docker compose config`/labels.

### 9.4. Using a Pre-Existing Network with `external: true`

If you already created `lab04-app` separately and want a Compose project to join it:

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: lab04-app
```

Compose **does not create** `lab04-app` in this case: an external network must already exist. Standard `docker compose down` does not delete networks marked external. That does not make the network global across hosts; `lab04-app` remains a network object on the Docker daemon Compose targets.

If Compose reports `network ... declared as external, but could not be found`, verify the active Docker context and run `docker network ls/inspect` on that daemon rather than switching `external: false` carelessly in production.

## 10. Security: Creating a Dedicated Network Does Not Mean Full Isolation

A user-defined bridge helps organize internal communication, but **should not be treated as the sole security boundary**. Evaluate port publishing, firewalls, Docker daemon permissions, network endpoints, and what applications actually listen on.

### 10.1. Container-to-Container vs. Host-to-Container

Two containers on the same user-defined bridge can call each other by name and application port. By contrast, `-p` creates an entry path to the container port through the host per runtime configuration:

```bash
# Extension example only; lab04-app must still exist (or be recreated
# after the Section 8 cleanup), and lab04-public-web must be unused.
docker run -d --name lab04-public-web \
  --network lab04-app \
  -p 127.0.0.1:8088:80 \
  nginx:alpine
```

In this example, the host is intended to access Nginx via `127.0.0.1:8088`, while other containers on `lab04-app` still call the service on **port 80**. Actual behavior depends on Docker Engine, networking driver, and host firewall; on some older versions/setups, loopback-bound published ports had edge-case reachability exceptions. Test from an external vantage point before treating it as proof that external networks are blocked.

**Note:** `-p 8088:80` without a host IP typically publishes on host interfaces by default, risking unintended exposure. Always audit firewalls, daemon settings, and ingress policies in deployment environments.

Checking published ports:

```bash
docker port lab04-public-web
docker inspect lab04-public-web --format '{{json .NetworkSettings.Ports}}'
```

This is port-mapping information, **distinct** from `docker network inspect lab04-app` (network configuration and endpoints). To clean up this extra example if created:

```bash
docker rm -f lab04-public-web
```

Remove that container only if you are sure you created it in your lab environment.

### 10.2. Frontend/Backend Networks: Who Actually Shares a Network?

Common design:

```mermaid
flowchart LR
    HOST["Host / reverse proxy ingress"] --> FRONT["frontend network"]
    FRONT --> P["proxy"]
    FRONT --> A["api"]
    A --> BACK["backend network"]
    BACK --> DB["database"]
    OTHER["Other worker only on frontend"] -. "No direct endpoint<br/>on backend" .-> DB
```

Docker does not let a container attached only to `frontend` resolve names of containers attached only to `backend` via the other network's embedded DNS. However, published ports, proxy layers, host routing, privileged access, or a dual-homed container forwarding traffic can change the effective path. Therefore, inspect both **network membership and all other access paths**.

### 10.3. `--internal` Networks Are Not a General Firewall

```bash
# Syntax example only; not required in the main lab.
docker network create --driver bridge --internal lab04-internal
docker network inspect lab04-internal \
  --format 'Internal={{.Internal}}'
```

An internal network under Docker's mechanism helps isolate external connectivity for that network, yet if a container joins **multiple networks**, egress via another network can still exist. It neither inspects application payloads nor prevents secret leaks in logs/images. Do not use `--internal` in place of infrastructure firewall/egress network policies.

Do not claim “Internet is completely cut off” merely because `.Internal=true` appears in inspect: test actual connectivity from the target container and verify what other endpoints exist in routing/firewalls.

### 10.4. Docker Engine Control Permissions Are Highly Sensitive

Anyone authorized to use the Docker socket on a **rootful daemon** can usually launch privileged containers, access host data, and modify network/port mappings. Never grant Docker API access to an untrusted application just so it can create networks at will. In CI/CD, use isolated service accounts/daemons, restrict endpoints, and prohibit arbitrary `docker network prune` on shared hosts.

### 10.5. IPs Are Not Business Identities

When `docker network inspect` displays an IP, you only see the current endpoint state. IPs can be reused after a container is deleted, and a network or service name is not enough to authenticate the peer on a sensitive connection.

For access between critical services, pair network segmentation with **application authentication, TLS/mTLS where appropriate, secrets management, access control, and auditing**. Never use “they share a Docker network so it's safe” as an excuse to skip API/database authentication.

## 11. Troubleshooting Common Issues

| Symptom / message | Possible cause | Appropriate check |
| --- | --- | --- |
| `network ... not found` on `docker run --network ...` | Wrong name, not yet created, or targeting another daemon | `docker context show`, `docker network ls`, `docker network inspect <name>` |
| `network with name ... already exists` | Name already exists on daemon, perhaps from an earlier lab or another user | Inspect ID/labels/containers; do not delete blindly |
| `pool overlaps with other one on this address space` | `--subnet` overlaps another Docker/IPAM-managed network | Check `.IPAM.Config` across networks; adjust IPAM plan |
| VPN loses routes after creating a bridge | Docker network CIDR conflicts with VPN/routes or firewall policy | Inspect host routes/VPN; avoid hardcoding unverified subnets |
| `driver not found` / `overlay` unsupported | Missing driver/plugin or Swarm not enabled when required | `docker info`, `network ls`, verify Swarm mode/driver |
| `cannot connect to network` on container | Container missing, driver unsupported, or endpoint conflict | `docker ps -a`, `docker network inspect`, `docker inspect` |
| `network has active endpoints` when removing | Containers still attached, including stopped containers | Inspect `.Containers`, handle lifecycle of those specific resources |
| `nslookup: can't resolve ...` | Containers not on same user-defined network, wrong name, or DNS config | `docker inspect ... .NetworkSettings.Networks`, `network inspect` |
| Name resolves but request gets `connection refused` | Wrong port or process not listening on the right interface | Check logs, container processes, `0.0.0.0` listener |
| Request times out while endpoint exists | Firewall, route, policy, hung app, or wrong network | Layer-by-layer DNS/IP/port checks; not just `ping` |
| `localhost` from API fails to reach DB | `127.0.0.1` points to API's own network namespace | Use DB's DNS/service name and container port |
| `docker network ls` shows network but inspect shows `Containers: {}` | No endpoints currently tracked by Docker | Check `docker ps -a` and network attachment |
| Client sees IP but host cannot reach `localhost:80` | Port not published to host or bound to another address | `docker port`, `.NetworkSettings.Ports`, `-p`, and firewall |
| Compose service cannot reach another service name | Different networks/Compose projects, wrong alias, or container not ready | `docker compose config`, `ps`, `network inspect` |
| Container has two networks yet traffic exits wrong interface | Route/default gateway selection or network priority | Inspect network endpoints, routes, gateway settings |
| Connectivity unstable after recreate | IP changed, DNS cache, stale endpoint, or startup timing | Use service name, reconnect/backoff/healthchecks |
| `bridge` network fails while `host` works | NAT/firewall, bind address, route, or MTU differences | Investigate bridge config rather than moving production to host mode |
| Docker Desktop behaves differently from native Linux | VM/file-sharing/network forwarding and host reachability differ | Verify OS/context/Engine before drawing conclusions |

### 11.1. `docker network inspect` Is the First Step, Not the Last

```bash
# Confirm daemon.
docker context show
docker version

# List and inspect network.
docker network ls
docker network inspect <network-name>

# Confirm network attachments, port mappings, and container state.
docker ps -a
docker inspect <container-id> \
  --format '{{json .NetworkSettings.Networks}}'
docker inspect <container-id> \
  --format '{{json .NetworkSettings.Ports}}'

# View logs if the app is not listening.
docker logs --tail 100 <container-id>
```

`<network-name>`/`<container-id>` are placeholders; substitute real values. Output may reveal internal IPs and service names; do not post logs or inspect JSON containing sensitive info publicly without authorization.

### 11.2. Send Test Requests from the Right Namespace

To test communication between `client` and `web`, run network tools **inside the client** (or a debug container on the same network), not only from the host:

```bash
# While lab04-client and lab04-web are running on lab04-app:
docker exec lab04-client nslookup lab04-web
docker exec lab04-client wget -T 5 -qO- http://lab04-web:80/
```

Testing from the host to `localhost:8080` tests the **published port**, which does not substitute for testing internal client-to-web traffic. `ping` only tests certain ICMP traffic, not TCP/HTTP application readiness; in ICMP-restricted environments, ping can fail even while TCP works fine.

### 11.3. Root-Cause Flowchart

```mermaid
flowchart TD
    A["Container A cannot reach B"] --> B["Verify context/daemon and container names"]
    B --> C["docker network ls + inspect"]
    C --> D{"Do A and B share<br/>an appropriate network?"}
    D -- "No" --> E["Fix --network, connect,<br/>or Compose networks"]
    D -- "Yes" --> F{"Does DNS resolve<br/>B's name?"}
    F -- "No" --> G["Check user-defined bridge,<br/>aliases, container health, DNS"]
    F -- "Yes" --> H{"Is B's port listening<br/>and accepting?"}
    H -- "No" --> I["Logs/app bind address,<br/>port, startup readiness"]
    H -- "Yes" --> J["Check firewall, routes,<br/>policies, proxy, app auth"]
    E --> K["Test HTTP/TCP from A's namespace"]
    G --> K
    I --> K
    J --> K
```

Do not respond to `Connection refused` by deleting the network right away. A process bound only to `127.0.0.1` inside **container B** will not listen on the container IP that A uses, even though both share the same network. Fix the app's listener configuration and redeploy, rather than merely swapping networks.

## 12. Repeatable Operational Workflow

For an application on a single Linux Docker daemon, follow this verification sequence:

1. **Confirm the right daemon:** `docker context show` and `docker version`.
2. **List:** `docker network ls` and filter for the target network.
3. **Create when needed:** `docker network create --driver bridge --label ... <name>`; specify a custom subnet only after surveying IPAM.
4. **Verify config:** `docker network inspect` for driver, scope, IPAM, internal flag, and labels.
5. **Attach containers:** via `docker run --network`, `docker network connect`, or Compose declarations.
6. **Verify endpoints:** cross-check `network inspect` and `container inspect` for names, networks, and IPs/aliases.
7. **Test real connectivity:** DNS + TCP/HTTP application checks from the actual source container.
8. **Record security posture:** which ports are published, which networks carry sensitive data, and any multi-network attachments.
9. **Clean up by owner:** only run `docker network rm` on networks verified to be unused; avoid blind pruning.

In CI/CD-managed systems, network config should live in version-controlled **Compose or orchestration manifests** rather than unrepeatable manual `connect` commands. `docker network inspect` serves as post-deployment state verification.

## 13. Applied Exercises and Self-Check Questions

### Exercise A — Predict `docker network inspect` Output

Suppose you run:

```bash
docker network create --driver bridge practice-net
docker run -d --name frontend --network practice-net nginx:alpine
docker run -d --name debug-client --network practice-net \
  busybox:1.36 sh -c 'sleep 3600'
```

This exercise is for a **test daemon**; use these names only if unused. Answer:

1. What information does `docker network ls --filter name=practice-net` return?
2. In `docker network inspect practice-net`, what are `Driver` and `Scope` expected to be on Linux Engine?
3. How many endpoints are expected under `.Containers`?
4. Does `debug-client` need `-p 8080:80` to call `frontend:80`?
5. If `frontend` is deleted and recreated, should the old IP be kept in the client's config?

**Hints:** Driver is typically `bridge`, scope `local`, with two endpoints while both containers are attached; the client can call by name on the shared network without host port mapping. Use names/aliases instead of dynamic IPs. Clean up this exercise's containers/networks separately when finished.

### Exercise B — Distinguish Default `bridge` from User-Defined Bridge

A learner starts two containers without `--network`, then tries calling each other via `http://name:8080` and fails. After creating a user-defined bridge and attaching both, name lookup succeeds.

Explain the service discovery behavior of a **user-defined bridge** and why you should not work around the failure by inspecting IPs manually and hardcoding them. Which verification step avoids mistaking a DNS issue for an app not listening on the port?

### Exercise C — Choosing Subnets Based on Real Networks

Team A proposes:

```bash
docker network create --driver bridge \
  --subnet 10.10.0.0/16 \
  --gateway 10.10.0.1 \
  billing-net
```

However, the corporate VPN also uses `10.10.0.0/16`. Describe the routing/subnet overlap risks, how to check existing Docker-allocated subnets with `docker network inspect`, and why letting Docker IPAM pick subnets automatically is often preferable to picking fixed ranges arbitrarily. Do not execute this network creation command on a host connected to that VPN.

### Exercise D — A Container Attached to Multiple Networks

Network `frontend` has `proxy` and `api`; network `backend` has `api` and `db`. `proxy` and `db` share no network. Build a table of direct name-resolution/internal-communication capabilities for `proxy→api`, `api→db`, and `proxy→db`, then analyze why **`api` is a critical trust pivot**.

Next, explain what changes if an admin runs `docker network connect backend proxy`: how potential access expands, and why manual changes outside Compose cause drift on recreation.

### Exercise E — Network Exists but Application Cannot Be Reached

A learner observes:

```text
docker network inspect demo-net:
  Driver: bridge
  Containers: api and db both have endpoints

docker exec api getent hosts db:
  returns db's IP

Request to db:5432:
  Connection refused
```

Explain why **working DNS does not prove a TCP listener is active**. List how to check database logs/processes/readiness, verify the right port, and check whether the database binds only `127.0.0.1` inside container `db`. Do not delete the network or switch to `network_mode: host` before checking the listener.

### Exercise F — Compose External Network

Compose includes:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: team-shared-net
```

Predict what happens when `team-shared-net` **does not exist** on the selected Docker daemon; explain why Compose does not create external networks automatically, and list the commands to verify beforehand (`docker context show`, `docker network ls`, `docker network inspect team-shared-net`).

### Exercise G — Security and Port Publishing

Given two commands:

```bash
# Illustrative only; do not run simultaneously on the same host port.
docker run -d --network app-net -p 8080:80 nginx:alpine
docker run -d --network app-net -p 127.0.0.1:8080:80 nginx:alpine
```

What is the difference in **host bind address**? Why must you still check firewalls, Engine version, and actual network exposure? Why can containers on `app-net` still talk on internal port 80 even without publishing a host port?

### Self-Assessment Table

| Criterion | Evidence of mastery |
| --- | --- |
| Understand network objects | Distinguish network, endpoint, container IP, and port publishing |
| Proficient with `create` | Create user-defined bridges with sensible names/labels |
| Proficient with `ls` | Filter by name/driver/label; know `ls` omits IPAM details |
| Proficient with `inspect` | Read driver, scope, IPAM, internal flag, and endpoint/container lists |
| Understand DNS | Have two containers on the same user-defined bridge call each other by name |
| Understand isolation | Know separate networks/multi-network attachments and the limits of network segmentation |
| Know `connect`/`disconnect` | Demonstrate changing membership and connectivity |
| Understand Compose | Use service names, project networks, and external networks |
| Troubleshooting | Separate DNS, listener, wrong-network, port-publishing, and IPAM-conflict issues |
| Safe operations | Avoid deleting active networks or pruning recklessly |

## 14. Conclusion

`docker network create` creates a network object with a driver, IPAM settings, and connectivity scope options. `docker network ls` inventories networks on the selected Docker daemon. `docker network inspect` provides essential evidence on which networks exist, which subnets/gateways are assigned, which containers hold endpoints, and whether a network is internal or attachable.

However, network metadata **does not guarantee the application works**. When an API cannot connect to a DB, inspect in order: **correct Docker context → network membership → DNS → port/listener → firewall/policy → application**. On a user-defined bridge, prefer container names or Compose service names over hardcoded IPs, and never confuse internal container ports with published host ports.

In real deployments, use Docker Compose or an orchestrator to store versioned network configuration, pairing network segmentation with application authentication and least privilege. During cleanup, delete only networks verified to belong to the lab or project—never use `docker network prune` as a default habit.

## References

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network types, containers, Docker DNS, host exposure, and drivers.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): default bridge, user-defined bridge, DNS, and isolation.
- [Docker Docs — `docker network create`](https://docs.docker.com/reference/cli/docker/network/create/): `--driver`, `--subnet`, `--gateway`, `--internal`, labels, and options.
- [Docker Docs — `docker network ls`](https://docs.docker.com/reference/cli/docker/network/ls/): network listing, filters, and `--format`.
- [Docker Docs — `docker network inspect`](https://docs.docker.com/reference/cli/docker/network/inspect/): network metadata, IPAM, and endpoints.
- [Docker Docs — `docker network connect`](https://docs.docker.com/reference/cli/docker/network/connect/) and [`docker network disconnect`](https://docs.docker.com/reference/cli/docker/network/disconnect/): modifying membership.
- [Docker Docs — `docker network rm`](https://docs.docker.com/reference/cli/docker/network/rm/) and [`docker network prune`](https://docs.docker.com/reference/cli/docker/network/prune/): cleanup and impact scope.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): differences between internal ports and host mappings.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, project networks, and recreation.
- [Docker Docs — Compose networks reference](https://docs.docker.com/reference/compose-file/networks/): topology, driver, internal, external, and name.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): identifying local/remote Docker daemons.
- [Docker Docs — Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): Swarm multi-host networking and deployment prerequisites.
