# IP Ranges, Subnets, Gateways, and Conflicts with Host Networks

A container can run cleanly and resolve service names yet still fail to reach a VPN, internal corporate network, or database inside a VPC. Sometimes the root cause is not the application, Dockerfile, or DNS: **the IP range Docker assigned to the container network overlaps or collides with an IP range the host needs to reach**. The operating system picks paths from its routing table; if a route to a Docker subnet competes with a LAN/VPN route, packets can go to the wrong place.

This lesson belongs to the **Container Networking** chapter of the Docker module. You will learn how to read IPv4/CIDR notation; distinguish **subnets**, **IP allocation ranges**, **gateways**, **routes**, and **published ports**; see how Docker IPAM distributes addresses on bridge networks; spot conflicts with hosts, VPNs, and other Docker networks; configure proper IP ranges in Docker CLI/Compose; and investigate issues without disrupting active networks.

Examples use Docker Engine with **Linux containers** and user-defined bridge networks. Docker Desktop on Windows/macOS adds a VM/virtual network layer, while Windows containers, Swarm overlay, macvlan, and other drivers carry additional rules. IP ranges in this lesson are **illustrative only**: before creating real networks, always cross-check existing Docker networks, LANs, VPNs, cloud networks, and your organization's IP addressing policy.

## 1. Mental Model: Container IPs Live Inside a Subnet, Gateways Lead Outward

A container attached to a bridge network typically receives an IP address from that network's subnet, such as `10.250.236.130/24`. The Docker bridge holds a gateway address, e.g., `10.250.236.1`; the container uses that gateway as the next hop for destinations outside directly connected networks, depending on its routing table and attached networks.

```mermaid
flowchart LR
    subgraph NET["Docker bridge: 10.250.236.0/24"]
        APP["Container app<br/>10.250.236.130"]
        DB["Container db<br/>10.250.236.131"]
        GW["Bridge gateway<br/>10.250.236.1"]
        APP <-->|"Within same subnet"| DB
        APP --> GW
    end
    GW --> ROUTE["Host routing / forwarding / NAT"]
    ROUTE --> EXT["LAN, VPN, Internet (when permitted)"]
```

Three key points:

1. **Container IP** is the endpoint's address on a specific network. A container attached to multiple networks can have **multiple IP addresses**.
2. **Gateway** on a user-defined bridge is typically the bridge's address on the daemon host. It is not the LAN router, the IP of the machine running your browser, or the app's published port.
3. **Routes** determine where packets travel. Distinct IP ranges only help when they do not **overlap under route-selection rules** with networks the host/VM must reach.

### Five Concepts Often Confused

| Concept | Example | Question answered |
| --- | --- | --- |
| **IP address** | `10.250.236.130` | Which endpoint uses this address? |
| **Subnet/CIDR** | `10.250.236.0/24` | Which addresses belong to the same IP network? |
| **IP allocation range** | `10.250.236.128/25` | From which range may IPAM dynamically allocate? |
| **Gateway** | `10.250.236.1` | For default/next-hop routes, where does the container send packets? |
| **Published port** | `127.0.0.1:18080:8000` | On which host port is the service exposed? |

**Do not confuse `-p 18080:8000` with assigning a static IP.** Port publishing configures inbound access from the host/outside per policy, whereas subnets and gateways govern container network addressing.

## 2. Reading CIDR Notation and Determining Address Ranges

IPv4 addresses are 32 bits. In `10.250.236.130/24`, `/24` indicates **24 bits for the network prefix**; the remaining 8 bits identify addresses within the subnet.

| Example CIDR | Subnet mask | Total addresses | Interpretation |
| --- | --- | ---: | --- |
| `10.250.0.0/16` | `255.255.0.0` | 65,536 | Addresses with the first two octets fixed |
| `10.250.236.0/24` | `255.255.255.0` | 256 | Range from `10.250.236.0` through `10.250.236.255` |
| `10.250.236.128/25` | `255.255.255.128` | 128 | Upper half of `10.250.236.0/24` |
| `10.250.236.0/28` | `255.255.255.240` | 16 | Small range; must account for gateway and reserved addresses |

In the example network `10.250.236.0/24`:

- **Network address:** `10.250.236.0`.
- **Broadcast under standard IPv4 subnetting:** `10.250.236.255`.
- **Example gateway:** `10.250.236.1`.
- **Example container addresses:** `10.250.236.10`, `10.250.236.130`.
- **Optional dynamic allocation range:** `10.250.236.128/25`, a subset of the `/24` subnet.

Do not subtract 2 from 256 and assume Docker can always allocate exactly 254 containers. Network/broadcast addresses, the gateway, addresses reserved by Docker or the driver, `aux-address`, existing endpoints, and allocation policies all affect actual capacity.

### Subnet vs. IP Range

Suppose you configure:

```text
subnet   = 10.250.236.0/24
gateway  = 10.250.236.1
ip_range = 10.250.236.128/25
```

`subnet` defines the entire network; `gateway` must fit within it; `ip_range` limits **the pool IPAM uses when automatically allocating addresses**. You can reserve valid addresses outside the dynamic pool for endpoints needing static IPs, provided you avoid the gateway, other endpoints, and reserved addresses.

An address like `10.250.237.10` **does not belong** to `10.250.236.0/24`. Conversely, `10.250.236.0/24` and `10.250.236.128/25` **overlap** because the `/25` lies inside the `/24`. Writing a different prefix length **does not** make them two independent networks.

### Common Private IPv4 Ranges

Under RFC 1918, private IP ranges are:

| Private range | Prefix |
| --- | --- |
| `10.0.0.0` – `10.255.255.255` | `10.0.0.0/8` |
| `172.16.0.0` – `172.31.255.255` | `172.16.0.0/12` |
| `192.168.0.0` – `192.168.255.255` | `192.168.0.0/16` |

**Private does not mean “unused.”** Home networks, corporate VPNs, cloud VPCs, Kubernetes pod/service networks, and other Docker networks can all use these ranges. A subnet not routed on the public Internet can still conflict severely with internal corporate routing.

## 3. Docker IPAM: Who Assigns IPs, Subnets, and Gateways?

**IPAM (IP Address Management)** manages address allocation for Docker networks. When you create a user-defined bridge without specifying a subnet, Docker Engine typically picks a subnet from its **default address pools**. When you pass `--subnet`, you tell IPAM to use a specific range.

```bash
# Docker Engine selects a suitable subnet from configured pools:
docker network create --driver bridge ps008-auto

# View the actual subnet/gateway assigned by the Engine:
docker network inspect ps008-auto \
  --format '{{json .IPAM.Config}}'
```

**Do not assume Docker always uses `172.17.0.0/16`.** That range is common on the default `bridge` on many Linux installs, whereas user-defined networks can draw from various pools depending on daemon configuration and already existing networks.

### Default `bridge` Network vs. User-Defined Bridge

| Attribute | Pre-created `bridge` network | User-defined bridge |
| --- | --- | --- |
| Creation | Created/maintained by Docker Engine | Created by user/Compose |
| Addressing | Often configured separately via `bip`/`fixed-cidr` if needed | Chosen by Docker from pools or via `--subnet`/Compose `ipam` |
| Container-name resolution | Lacks automatic name-based DNS service discovery like user-defined bridges, aside from legacy mechanisms | **Has embedded DNS** for names/aliases on the network |
| Service separation | All containers omitting `--network` usually share the default bridge | Separated by network/project/service |
| Usage | Default/simple compatibility | Usually better for multi-container apps |

A user-defined bridge maintains its own broadcast/routing scope and Docker tracks attached endpoints. Two containers on the same network can talk by **service/container name** when embedded DNS works; they do not need static IPs for one another.

### `network inspect` Differs from `container inspect`

```bash
# Inspect network-level design and addressing:
docker network inspect ps008-auto

# Inspect which networks/IPs a specific container actually uses:
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER
```

In network inspect, `IPAM.Config` typically shows `Subnet` and `Gateway`. In container inspect, `NetworkSettings.Networks` contains per-network endpoint details such as `IPAddress`, `Gateway`, and `MacAddress` where applicable.

Do not assume a container uses `10.x.y.z` purely from the network's subnet config. Read the **IP assigned to the endpoint**, since not every IP in the subnet is in use.

## 4. Gateways and Routing Tables: Packet Paths

On a Linux bridge network, the gateway is typically the **daemon-side bridge interface address**, such as `10.250.236.1`. When a container sends traffic to a host outside its directly connected networks, the route can specify `via 10.250.236.1`.

Illustrative routing table inside a container attached to a single bridge:

```text
default via 10.250.236.1 dev eth0
10.250.236.0/24 dev eth0 proto kernel scope link src 10.250.236.130
```

Looking at both lines:

- Destinations inside `10.250.236.0/24` go **directly out `eth0`**.
- Destinations not matching a more specific route use the **default route via the gateway**.

This is an example; actual routes depend on driver, how many networks attach to the container, `internal` mode, custom route config, and Docker version.

### Longest-Prefix Match

When a host/router holds multiple routes to a destination, the route with the **more specific (longer) network prefix** normally takes precedence before considering tie-breakers like metric.

Example routing table on a Linux host:

```text
10.8.0.0/16       dev br-docker
10.8.20.0/24      dev tun0
0.0.0.0/0         via 192.168.1.1 dev wlan0
```

Packets to `10.8.20.15` match both `/16` and `/24`, so `/24` normally wins as more specific. Packets to `10.8.30.15` do not match `/24` and may be sent into Docker's `/16` bridge, even though the user expected the VPN to handle all of `10.8.0.0/16`.

**Do not actually create `10.8.0.0/16` to test colliding with your company's VPN.** This example merely illustrates how an overlapping Docker address range can misroute a portion of traffic.

### Docker Gateway Is Not a Published Port

If an app listens on port `8000` at container IP `10.250.236.130`, passing:

```bash
docker run -p 127.0.0.1:18080:8000 IMAGE
```

lets the host connect to `127.0.0.1:18080` in supported setups, but **does not require the container's gateway to be `127.0.0.1`**. Inside the container, `127.0.0.1` is **that container's own loopback**, not the host's loopback.

## 5. Identifying IP Conflicts with LANs, VPNs, VPCs, and Docker Networks

Conflicts arise when two systems use **overlapping prefixes** and routing has no clean disambiguation. Common sources:

| Source | Illustrative example | Possible symptom |
| --- | --- | --- |
| Office LAN | `192.168.10.0/24` | Containers cannot reach a NAS/database on the LAN |
| Corporate VPN | `10.8.0.0/16` or another private range | Certain APIs/VPCs over VPN time out after Docker creates a network |
| Cloud VPC | `10.20.0.0/16` | Accessing VPC services from runners/containers routes wrongly |
| Other Docker network | `172.28.0.0/16` | Docker refuses to create a new network because pool is in use |
| Kubernetes Pod/Service CIDR | Cluster-dependent | Route conflicts on nodes running Docker and kubelet together |
| Docker Desktop VM/internal network | Version/config-dependent | Conflicts between VM layer, VPN, and host, hard to spot from host OS alone |

### Does Docker Automatically Detect Every Conflict?

Docker Engine generally avoids auto-picking subnets it sees already in use and checks **overlap among Docker address pools/networks it manages**. However, you cannot assume it knows **every** current and future corporate VPN route, remote network, overlay, VPC, or split-tunnel rule.

Scenario:

1. A laptop creates a Docker network while **disconnected from the VPN**.
2. The network chooses a range overlapping the VPN prefix.
3. Later the user connects the VPN; the VPN client injects routes onto the host.
4. Certain corporate destinations fail, or fail only from inside containers.

Therefore, **`docker network create` succeeding does not verify the subnet is conflict-free across your infrastructure**. Check ahead of time and establish an addressing policy for developer machines and CI runners.

### Direct Overlap, Partial Overlap, and Route Precedence

| Situation | Overlaps? | Notes |
| --- | --- | --- |
| Docker `10.250.236.0/24` and LAN `192.168.1.0/24` | No | No prefix overlap between these two subnets |
| Docker `10.8.0.0/16` and VPN `10.8.20.0/24` | **Yes** | VPN `/24` may be chosen for `/24` targets while the rest goes to Docker |
| Docker `172.28.0.0/16` and Docker `172.28.128.0/17` | **Yes** | Docker may report pool overlap on creation |
| Docker `10.30.1.0/24` and VPN `10.30.2.0/24` | No | Still check broader aggregate routes, not just these two `/24`s |
| Two services with the **same IP** on one bridge | Endpoint collision | Not a CIDR error; Docker IPAM must assign unique endpoint IPs |

Note that “non-overlapping” only solves address collision. Traffic can still fail due to firewalls, NAT, DNS, TLS, routing policies, or a server not listening on the port.

## 6. Inspecting Before Picking a Subnet: Read-Only, Non-Destructive Checks

Perform these steps **before** trying `docker network create --subnet`, setting Compose IPAM, or editing `daemon.json`.

### 6.1. List Docker Networks

```bash
docker context show
docker network ls
docker network inspect bridge
```

For a specific network:

```bash
docker network inspect NETWORK_NAME \
  --format '{{json .IPAM.Config}}'
```

When an organization runs multiple Docker networks, inventory subnets created by Compose/other stacks as well, not just `bridge`. If the daemon runs on another server, `docker network ls`/`inspect` reports **that daemon's** networks, not every Docker Engine in the organization.

### 6.2. Inspect Host Addresses and Routes

On a **Linux host**:

```bash
ip -4 address show
ip -4 route show
ip -4 rule show
```

On **Windows PowerShell**:

```powershell
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
```

On **macOS**:

```bash
ifconfig
netstat -rn -f inet
```

These commands are **read-only**—they add no routes and change no IPs. With Docker Desktop, Windows/macOS host routes **do not match one-for-one** the routes inside Docker Desktop's Linux VM. When VPN traffic passes through the Desktop backend, check Docker Desktop network settings and diagnostics as well.

### 6.3. Ask Administrators About Future or Disconnected Networks

Do not look solely at currently active routes. A **disconnected** VPN, a VPC accessed only during deploys, or another branch office's subnet can still collide later. In corporate environments, reserve dedicated Docker ranges for dev hosts, build runners, and runtime nodes rather than letting individuals pick random private ranges.

### 6.4. Read Config Without Modifying the Daemon

```bash
docker info
docker network inspect bridge --format '{{json .IPAM.Config}}'
```

If authorized to view daemon settings, check for `default-address-pools` or custom bridge configuration. **Do not edit `/etc/docker/daemon.json` directly on Docker Desktop or a shared server** just to test: restarting the daemon can disrupt running workloads and networks.

## 7. Lab 1 — Create an Auto-Allocated Bridge, Observe Gateway and DNS

This exercise is **safer than forcing a fixed IP range upfront** because Docker Engine selects from existing pools. Still, if your corporate network uses special routes, inspect `network inspect` output before using it with sensitive workloads.

### Step 1. Create a Dedicated Network

```bash
# Verify ps008-auto does not belong to someone else's active network.
docker network ls
docker network create --driver bridge ps008-auto

docker network inspect ps008-auto \
  --format '{{json .IPAM.Config}}'
```

Output follows a structure like:

```json
[
  {
    "Subnet": "<docker-assigned-subnet>",
    "Gateway": "<docker-chosen-gateway>"
  }
]
```

Strings inside `<...>` are descriptive placeholders, **not literal IPs to copy**. Actual values depend on your daemon and active pools.

### Step 2. Run a Web Server on the Network

```bash
docker run -d \
  --name ps008-web \
  --network ps008-auto \
  python:3.13-alpine sh -c \
  'mkdir -p /site && printf "hello-from-docker-network\n" > /site/index.html && exec python -m http.server 8000 --bind 0.0.0.0 --directory /site'
```

The web server listens **inside the container** on port 8000. This lab **publishes no port to the host**; another container on the same user-defined bridge reaches it via `ps008-web`.

### Step 3. Inspect Endpoint IP and Gateway

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' ps008-web
docker network inspect ps008-auto --format '{{json .Containers}}'
docker exec ps008-web sh -c 'ip -4 addr show; ip -4 route'
```

On Alpine images, BusyBox `ip` can have limited flags. If an image lacks `ip`, rely on `docker inspect` or an authorized diagnostic container with `iproute2`; **no host network changes** are needed to inspect.

Note the IP Docker assigned, the gateway, and the direct route to the subnet. Do not treat that IP as a constant across future deployments.

### Step 4. Access by Service Name

```bash
docker run --rm \
  --network ps008-auto \
  alpine:3.23 \
  wget -qO- http://ps008-web:8000/
```

Expected output:

```text
hello-from-docker-network
```

User-defined bridges resolve container names/aliases on the network. There is no need to hardcode `ps008-web`'s `IPAddress`. In multi-service systems, **service names** outlast container IPs because IPs can change on recreation.

### Step 5. Clean Up Only the Lab Network

```bash
docker rm -f ps008-web
docker network rm ps008-auto
```

Run only if you created these objects and they hold no workloads to keep. Do not use `docker network prune` or edit daemon config as lab cleanup.

## 8. Lab 2 — Specify a Subnet/Gateway and Dynamic IP Allocation Range

This lab uses the **example range `10.250.236.0/24`**, not a guaranteed free range in every environment. **Do not run verbatim if this subnet is used by Docker, your LAN, VPN, cloud, or internal routes.** Replace every address in the commands, explanations, and verification steps with a subnet allocated for your lab.

### Step 1. Check Prerequisites

Before creating the network:

```bash
docker network ls
ip -4 route show
```

`ip -4 route` applies to Linux hosts; use the equivalent commands from Section 6 on Windows/macOS. Verify **no managed route or prefix** overlaps `10.250.236.0/24`, including VPNs that may connect later.

### Step 2. Create the User-Defined Bridge

```bash
docker network create \
  --driver bridge \
  --subnet 10.250.236.0/24 \
  --gateway 10.250.236.1 \
  --ip-range 10.250.236.128/25 \
  ps008-static

docker network inspect ps008-static \
  --format '{{json .IPAM.Config}}'
```

In this configuration:

- `--subnet` defines network `10.250.236.0/24`.
- `--gateway` sets gateway `10.250.236.1` inside the subnet.
- `--ip-range` instructs IPAM to dynamically allocate from the `10.250.236.128/25` sub-range instead of the full range for new endpoints.

If Docker reports `Pool overlaps with other one on this address space`, **stop the lab here** and choose a verified free subnet; never delete other networks or disable firewall/daemon protections to force creation.

### Step 3. Assign an Intentional Static IP

```bash
docker run -d \
  --name ps008-static-node \
  --network ps008-static \
  --ip 10.250.236.10 \
  alpine:3.23 sleep 3600

docker inspect --format '{{json .NetworkSettings.Networks}}' ps008-static-node
docker exec ps008-static-node sh -c 'ip -4 addr show eth0; ip -4 route'
```

`10.250.236.10` sits within `/24` yet **outside the `.128/25` dynamic pool**; this illustrates avoiding collisions with IPAM-assigned dynamic IPs. You must still verify the static IP is not the gateway, reserved, or already used by another endpoint.

### Step 4. Create a Dynamic-IP Endpoint

```bash
docker run --rm \
  --network ps008-static \
  alpine:3.23 \
  sh -c 'ip -4 addr show eth0; ip -4 route'
```

The dynamic IP is expected within the configured range, subject to driver-reserved addresses and pool availability. Never build application logic expecting specific allocation order such as `.128`, `.129`, or “the first IP is always `.2`.”

### Step 5. Clean Up Lab

```bash
docker rm -f ps008-static-node
docker network rm ps008-static
```

**Do not delete a network while other containers remain connected.** Docker may refuse removing a network with active endpoints; run `docker network inspect ...` to identify them instead of cleaning up blindly.

## 9. Lab 3 — Docker Compose IPAM, Gateway, and Static IP

Compose creates a dedicated project network by default. When predictable subnets/gateways are required for enterprise network integration, declare `networks.*.ipam.config`. Still, **static IPs are unnecessary for most Compose service-to-service communication** thanks to service-name DNS.

### Step 1. Create `compose.yaml`

This example uses **a separate range `10.251.91.0/24`**, distinct from Lab 2 to avoid conflicts between labs. This range is also **illustrative only**; check routes and IPAM before running.

```yaml
name: ps008-compose

services:
  web:
    image: python:3.13-alpine
    command:
      - sh
      - -ec
      - |
        mkdir -p /site
        printf 'hello-from-compose\n' > /site/index.html
        exec python -m http.server 8000 --bind 0.0.0.0 --directory /site
    networks:
      appnet:
        ipv4_address: 10.251.91.10

  client:
    image: alpine:3.23
    command: ["sleep", "3600"]
    networks:
      - appnet

networks:
  appnet:
    driver: bridge
    ipam:
      config:
        - subnet: 10.251.91.0/24
          gateway: 10.251.91.1
```

Key points:

- `web` requests `10.251.91.10`, valid inside `10.251.91.0/24`.
- `client` lets IPAM assign an address automatically.
- `gateway` sets the bridge address on this network.
- `name: ps008-compose` sets the Compose project name; the actual network name typically becomes `ps008-compose_appnet`.
- No ports are published to the host: `client` still reaches `web` over the Compose network.

### Step 2. Start and Observe

```bash
docker compose config
docker compose up -d
docker compose ps

docker compose exec client wget -qO- http://web:8000/
```

Expect `hello-from-compose`. If called too soon before `web` is ready, check `docker compose logs web` and retry. Service-name DNS **needs no static IP**, and `depends_on` is not a readiness check.

### Step 3. Inspect Actual IPs

```bash
docker network ls
docker network inspect ps008-compose_appnet \
  --format '{{json .IPAM.Config}}'

docker compose ps -q web
docker compose ps -q client
```

Grab the actual IDs and inspect:

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
```

Expect `web` to hold `10.251.91.10` and `client` another IP in the subnet. If `-p` or an environment variable overrides the project name, the network name may differ; read the **exact name from `docker network ls` or `docker compose config`** instead of assuming the default prefix.

### Step 4. Clean Up

```bash
docker compose down
```

This lab creates no persistent volumes. On other projects with databases, **do not pass `-v` to `down`** just to remove a network, because `down -v` can delete volume data.

### Is a Static IP Always a Good Choice?

No. When recreating services, scaling multiple replicas, or refactoring networks, static addresses can cause IP collisions, hurt config reuse, and block scaling. Most applications should use **DNS service names** like `web`, `db`, or network aliases instead of embedding container IPs in code. Use static IPs only when integration or address zoning truly requires them under clear IPAM governance.

## 10. Default Address Pools and Docker Daemon Configuration

If Docker Engine frequently picks ranges that collide with a VPN/LAN, the systematic fix is **planning and configuring `default-address-pools`** for new networks. Overriding subnets per Compose file may work for one project, whereas across developer laptops and CI nodes, a shared policy works better.

### What Is `default-address-pools`?

This is a Docker daemon setting used when Docker **automatically picks subnets** for newly created networks that omit an explicit subnet. Illustrative `daemon.json` snippet:

```json
{
  "default-address-pools": [
    {
      "base": "10.252.0.0/16",
      "size": 24
    }
  ]
}
```

Meaning:

- `base: 10.252.0.0/16` is the **supernet pool** reserved for auto-allocated networks.
- `size: 24` is the **prefix length of each allocated subnet**, not “number of IPs” or “number of networks.”
- Mathematically in CIDR, a `/16` divides into **256 `/24` subnets** (before excluding any reserved/unavailable ranges).

**This range is not guaranteed free.** `10.252.0.0/16` may already belong to an organization's VPC or VPN. Use only genuinely allocated ranges; replace all example addresses before applying.

### What Does This Configuration Affect?

| Configuration | Scope of impact |
| --- | --- |
| `default-address-pools` | Auto-allocation pool for **new networks** created without explicit ranges |
| `--subnet` on `docker network create` | Subnet of **that specific network**, bypassing the default pool |
| `networks.*.ipam.config[].subnet` in Compose | Subnet of **that specific Compose network** |
| `bip`/`fixed-cidr` | Address/allocation boundaries for the **default `bridge`** (Linux Docker Engine) |
| DNS or `-p HOST:CONTAINER` | Does not replace subnet allocation for Docker networks |

**Important:** changing `default-address-pools` **does not renumber existing networks**. Pre-existing networks keep their assigned subnets. The default `bridge` also has separate settings like `bip`; `default-address-pools` does not replace every daemon network setting.

### Warnings When Editing `daemon.json`

On Linux Engine, daemon config typically lives at `/etc/docker/daemon.json`; on Docker Desktop, daemon settings live inside Desktop's VM/settings UI. **Do not overwrite production config files or restart the Docker daemon using examples from this lesson.**

If an administrator decides to update pools, the proper workflow is:

1. Inventory existing Docker networks, LAN/VPN/VPC routes, CI/node networks, and prefixes to avoid.
2. Choose an approved non-overlapping pool; calculate `base` and `size` for capacity.
3. Back up and **merge** into existing `daemon.json` keys rather than replacing the entire file.
4. Validate JSON/config and prepare a rollback plan, assessing impact on active containers/networks.
5. Apply changes and restart during an authorized maintenance window.
6. Create a **new test network**, inspect `IPAM.Config`, and test live connectivity rather than assuming from config files.
7. Migrate **existing overlapping networks** through controlled recreation, since updating the pool does not move them automatically.

Never run `docker network prune` as a “quick fix” on a shared daemon: it can remove currently idle networks belonging to projects that restart later.

## 11. Docker Desktop: VM Networking Differs from Windows/macOS Host Networking

Docker Desktop for Linux containers runs inside a virtualized Linux backend with its own networking, DNS, and NAT layers. Therefore:

- `docker network inspect` reflects **networks managed by the Linux/VM daemon**.
- `ip route` on a bare-metal Linux host and `Get-NetRoute` on Windows/macOS reflect only **one layer**; they do not always match routing inside Docker Desktop.
- Containers typically reach external services via Desktop-managed NAT/forwarding; you cannot always connect directly from the host to a container IP as on native Linux Engine.
- Docker Desktop may allocate **internal subnets for its own services** (e.g., backend/host communication) alongside user-defined Docker bridge subnets.
- VPN clients, split tunneling, and corporate policies can interfere with backend routing and DNS.

### Do Not “Fix the Subnet” When the Bug Is Actually DNS

If `curl http://api.internal` fails, check:

1. What IP does `api.internal` resolve to **on the host and inside the container**?
2. Does that target IP fall inside a Docker subnet or a VPN route?
3. If you substitute the real IP, does connectivity still fail (without carelessly disabling TLS verification)?
4. Is DNS subject to split-horizon over the VPN?

Changing a subnet fixes **route conflicts**, not broken DNS servers, proxies, CA trust, or VPN policies. Nor should you turn on `--network host`/`--privileged` as a default workaround just because an internal network is unreachable.

## 12. Network Configuration When a Container Joins Multiple Networks

A container can join multiple bridge networks, such as frontend and backend. It then holds **one endpoint/IP per network**, and the OS must pick which route leads outbound.

```mermaid
flowchart LR
    FRONT["frontend: 10.251.10.0/24"] --> APP["app container<br/>2 interfaces"]
    APP --> BACK["backend: 10.251.20.0/24"]
    APP --> DEF["Default route via chosen gateway"]
    BACK --> DB["db in backend"]
```

With multi-network setups:

- Do not assume a container has only `eth0` or only one `Gateway`.
- Read `docker inspect .NetworkSettings.Networks` to inspect each network's endpoint.
- Run `ip route` **inside the container** to see the active default gateway.
- When gateway precedence must be controlled, use options supported by your Docker Engine/Compose version (such as gateway priority) instead of relying on ambiguous attach order.
- If two networks have overlapping subnets, routing becomes even more unpredictable; fix IPAM design first.

In particular, a service reaching both frontend and backend must respect network segmentation, firewalls, and authentication. **Sharing a subnet does not authorize access to every port or dataset.**

## 13. Why `localhost` and Service Names Usually Beat Container IPs

In a Docker Compose user-defined bridge:

```text
web  --->  http://api:3000
api  --->  postgres://db:5432
```

`api` and `db` are service names/aliases resolved by Docker network DNS to active endpoints. When containers recreate, IPs may change while service names stay usable.

**By contrast, `localhost` inside a container is that container itself.** If container `web` calls `http://localhost:3000`, it **does not** reach container `api` on the same host—it calls port 3000 inside `web`'s own network namespace.

| Scenario | What to use |
| --- | --- |
| Container `web` → container `api` on the same Compose network | `http://api:3000` |
| Dev machine → port published on host loopback | `http://127.0.0.1:18080` |
| Container → service running on Docker Desktop host | `host.docker.internal` when supported and configured properly |
| Service with a stable org-managed endpoint | Configured internal DNS, not hardcoded container IPs |
| Strict static IP routing required by an integrated system | Explicit CIDR/IPAM, permissions, and IP management |

`host.docker.internal` is not universally pre-defined on every Linux Docker Engine. When a container needs to reach the host, use the official mechanism supported by your platform rather than assuming a specific gateway IP is always the host.

## 14. Common Network Errors and Remediation Paths

| Symptom | Possible cause to check | Next step |
| --- | --- | --- |
| `Pool overlaps with other one on this address space` on creation | New subnet overlaps an existing Docker pool/network | Run `docker network inspect`; pick an approved free range |
| `invalid subnet` or `invalid gateway` | Malformed CIDR, gateway outside subnet, or invalid value | Recalculate network/prefix/gateway |
| `address already in use` when passing `--ip` | Static IP already assigned to another endpoint or unavailable | Check allocations and select a free IP |
| `no available IPv4 addresses on this network` | Pool too small or exhausted | Inventory endpoints; resize/replan the network |
| Corporate VPN drops right after Docker creates a network | Docker range overlaps VPN/LAN or routes compete | Compare host routes, VPN prefixes, and Docker IPAM; move Docker subnet per plan |
| Only a subset of VPC IPs fail | A more specific or broader overlapping route exists | Run route lookup for destination IP; compare subnets |
| Container has an IP but cannot call service by name | Different DNS/networks, wrong alias, or service not ready | `docker inspect`, `docker compose ps`, check DNS/port |
| Connecting by IP succeeds while hostname fails | Wrong DNS resolver or split-DNS issue | Check `/etc/resolv.conf`, resolvers, and VPN DNS |
| Calling `localhost` from container misses host or another API | Loopback belongs to the current network namespace | Use service name, published port, or proper host access |
| Host cannot reach container IP directly on Docker Desktop | Bridge lives inside Linux VM/backend | Use `-p`/Compose `ports` instead of routing directly to container IPs |
| Container has no Internet even without subnet overlap | NAT, firewall, IP forwarding, proxy, DNS, or outbound policy | Check layer by layer, not just gateway |
| Compose recreate changes container IP | IPAM reassigned address or recreated network | Use service DNS rather than hardcoded IPs |
| Updated `default-address-pools` yet old networks keep old subnets | Pool changes apply only to newly allocated subnets | Recreate networks cleanly while preserving data and services |
| Multi-network container picks unexpected gateway | Multiple default routes, gateway priority/config | Inspect routes inside container; adjust gateway priority where supported |
| Container reaches host yet outside cannot connect inbound | Port not published, or bind address/firewall blocks it | Check `ports`, service listen address, firewall, and exposure |

### Distinguishing Timeouts, Connection Refused, and DNS Errors

- **DNS resolution failed:** hostname never resolved to an IP; check the resolver first.
- **Connection refused:** traffic likely reached the destination IP, but nothing listens on that port or an active rule rejects it.
- **Connection timeout:** can be wrong route, firewall drop, VPN issue, unreachable target, or silent service.
- **TLS/certificate error:** TCP may already work; the problem lies in TLS verification/transport, not necessarily subnetting.

One symptom can have multiple causes. **Never delete networks or alter gateways before checking real routes and logs.**

## 15. Low-Risk Workflow for Investigating Subnet Conflicts

Suppose an app inside a container cannot reach a corporate service at `10.8.30.15` after connecting to a VPN:

### Step 1. Record Current State

```bash
docker context show
docker network ls
docker ps -a
```

Identify the daemon, images/services, when the VPN connected, and which containers/networks were recently created. Do not rush to restart the Docker daemon or VPN on a shared machine.

### Step 2. Inventory IPAM of the Container's Networks

```bash
docker network inspect NETWORK_NAME \
  --format '{{json .IPAM.Config}}'
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER
```

If a Docker network uses `10.8.0.0/16`, `10.8.30.15` falls inside that subnet. That is a **strong indicator of routing overlap**, though you should still inspect actual routes before concluding.

### Step 3. Compare Host and Container Routes

On a Linux host:

```bash
ip -4 route show
ip -4 route get 10.8.30.15
```

Inside a container with `iproute2`:

```bash
ip -4 route show
ip -4 route get 10.8.30.15
```

The container commands run **in a container shell or via `docker exec`**, not on the host by default. On Windows/macOS, use the OS route tools and account for Docker Desktop's VM network. `route get`/`ip route get` reads the expected route without sending ICMP packets or modifying routes.

### Step 4. Check DNS and Target Service Layers

If the target is a hostname, determine what IP it resolves to on the host and inside the container, then compare against prefixes. On a Docker user-defined bridge, `/etc/resolv.conf` typically points to Docker's embedded DNS; external lookups depend on forwarders/VPN DNS.

Verify the server **actually listens on the target IP and port**, firewalls permit traffic, and VPN policies allow container/VM traffic. Ping succeeding or failing alone never proves HTTP/TCP works.

### Step 5. Plan the Fix

If you confirm a Docker CIDR overlaps a required network:

1. Select a new Docker range **that does not overlap any related corporate/VPN networks**.
2. Check whether services rely on static IPs or route configs tied to the old subnet.
3. Plan network/container recreation via Docker CLI/Compose, backing up any related data.
4. Test service-to-service, Internet, and VPN/VPC reachability from inside the container.
5. If this recurs across hosts, adopt `default-address-pools` and a unified IPAM policy.

**Do not edit host routes or disconnect the VPN to “mask” a conflict as a permanent fix**, unless the network team carefully evaluated the impact. Likewise, do not use `--network host` or `--privileged` to bypass proper network design.

## 16. Security and Operations: Subnets Are Not Sole Trust Boundaries

Network addresses govern routing, not authentication or authorization:

- **Segment networks by communication need:** `web` does not need to attach to every database network. User-defined bridges and Compose networks isolate service groups cleanly.
- **Restrict published ports:** in labs prefer `-p 127.0.0.1:18080:8000` over exposing all interfaces with `-p 18080:8000` when public access is not required. Verify Docker version/host firewall behavior and real reachability.
- **Use service names instead of dynamic IPs:** reduces breakage on recreation/scaling and avoids pool-sensitive hardcoding.
- **Manage network changes carefully:** changing subnets/gateways can disrupt connections; require review, rollback plans, and continuous observation.
- **Do not use `macvlan`/`ipvlan` casually:** these drivers place endpoints closer to physical networks with strict IPAM, parent interface, and switch/VLAN/router prerequisites; swapping drivers does not magically solve conflicts.
- **Inspect host firewall/NAT:** Docker establishes forwarding/NAT rules on Linux; do not hand-edit Docker-managed bridges or iptables/nftables rules without coordinated processes.
- **Do not rely on private subnets as your sole defense:** secrets, TLS, service authorization, and firewall policies remain essential.

### When Should You Look at IPv6?

Docker supports IPv6 when daemon/network settings are configured appropriately; prefixes like `fd00::/8` belong to ULA for internal addressing. IPv6 networks are commonly sized as `/64` per standard IPv6 practices, though exact requirements vary by architecture and driver.

Do not pick a random IPv6 range and assume conflicts vanish: you still must manage prefixes, routes, AAAA DNS, and firewall/forwarding policies. The IPv4 labs above **do not prove** IPv6 is operational on your system.

## 17. Addressing Design Checklist for Docker Engine and Compose

- **Do you have an inventory of existing networks?** Including Docker networks, host routes, VPNs, VPCs, Kubernetes, and future subnets.
- **Does the new range fall within RFC 1918 and is it genuinely reserved?** Private only means non-publicly routed, not internally unique.
- **Is the subnet mask sensible?** A `/24` holds 256 total addresses, while usable endpoint capacity is smaller.
- **Does the gateway belong to the subnet?** Avoid colliding with static IPs or reserved addresses.
- **Is `ip_range` needed?** Use it to separate dynamic pools from static allocations when clearly justified.
- **Are static IPs truly needed?** Prefer Compose DNS service names.
- **Does the new network overlap any other Docker pool?** Validate with `docker network inspect` and network creation checks.
- **Does the host hold more specific routes to LAN/VPN?** Check longest-prefix match, including disconnected VPNs.
- **Are you using Docker Desktop or a remote daemon?** Check where the networks and routes actually live.
- **Does a container attach to multiple networks?** Verify default gateway and route priority.
- **What NAT/proxy/firewall rules govern outbound traffic?** Never check only whether “the container got an IP.”
- **Are ports published on the right interface?** Distinguish `127.0.0.1` from `0.0.0.0` on host and container.
- **Are network rollout and rollback policies ready?** Never alter daemon pools on live servers without a plan.
- **Is post-change verification scheduled?** Test DNS, service-to-service, VPN/VPC, external HTTPS, and healthchecks.

## 18. Self-Check Questions and Exercises

**Q1.** Which subnet does `10.250.236.130/24` belong to? Mathematically, how many IPv4 addresses does a `/24` contain?

**Q2.** Distinguish `--subnet`, `--ip-range`, and `--gateway` in `docker network create`.

**Q3.** Docker assigns IP `10.250.236.130` and gateway `10.250.236.1`. When an app in the container calls `10.250.236.140` on the same subnet, must traffic go through the default gateway?

**Q4.** Do Docker network `10.8.0.0/16` and VPN `10.8.20.0/24` overlap? Why might some IPs remain reachable while others fail?

**Q5.** Does `docker network create` succeeding guarantee the subnet does not overlap any corporate VPN or VPC?

**Q6.** Why does `default-address-pools` with `base=10.252.0.0/16` and `size=24` not mean Docker allocates 24 addresses?

**Q7.** Does changing `default-address-pools` automatically assign new subnets to existing Docker networks?

**Q8.** In Compose, why can `web` call `http://api:3000` without knowing container `api`'s current IP?

**Q9.** A container calls `localhost:5432`, yet the database runs in another container. Where is the mistake?

**Q10.** Why can a Windows machine running Docker Desktop call a container via a published port yet fail to reach the container's bridge IP directly?

**Q11.** Describe at least five checks before assigning a static subnet in a Compose project on a laptop running a corporate VPN.

**Q12.** If a container holds endpoints on two bridge networks, why should you not infer the default gateway solely from the first network under `.NetworkSettings.Networks`?

**Q13.** Why might a container with a valid IP and working DNS still fail to reach the Internet?

**Q14.** How does `docker run -p 127.0.0.1:18080:8000` differ from a gateway IP or a container static IP?

**Q15.** A user proposes using `--network host` or `--privileged` to bypass a VPN overlap error. What safer workflow would you recommend?

**Q16.** When is `ip_range` used to separate dynamic IPs from static IPs, and what conditions must be verified?

### Suggested Answers

1. It belongs to `10.250.236.0/24`, containing **256 total addresses**; actual usable container IPs depend on the gateway and reserved addresses.
2. `subnet` defines the whole network, `ip_range` bounds dynamic allocation, and `gateway` is the next-hop/bridge address.
3. No. Traffic to IPs on the same subnet normally uses a **direct route**, bypassing the default gateway.
4. Yes; `/24` lies inside `/16`. The longer-prefix route typically takes precedence for the `/24`, while remaining IPs can misroute into the bridge.
5. No. Docker only knows networks/routes visible to the daemon, not necessarily disconnected VPNs or remote infrastructure.
6. `size=24` is the **prefix length** of each new subnet; `/16` divides theoretically into **256 `/24` subnets**.
7. No. Pool config affects subnet allocation for new networks; existing networks require planned migration.
8. User-defined bridges/Compose provide **service-name DNS**, eliminating hardcoded endpoint IPs.
9. `localhost` inside a container points to its own network namespace, not another database container. Use the DNS service name.
10. Linux container bridges live inside Docker Desktop's VM/backend; NAT/port publishing is required to reach them from the Windows host.
11. Inventory Docker IPAM, host/VPN routes, VPC prefixes, overlap checks, gateway/size planning, inspect Compose config, and test endpoints after creation.
12. Each network has its own gateway/IP; the actual default route depends on priority/driver/config and must be checked in the container's routing table.
13. NAT, forwarding, firewalls, proxies, upstream routes, or policies can block traffic; IP/DNS alone only covers part of the path.
14. `-p` publishes a port onto the host loopback; the gateway is the next hop on the Docker bridge; the container IP is the endpoint's subnet address.
15. Read `docker network inspect`, host/container routes, pinpoint CIDR overlap, pick an approved non-overlapping subnet, and recreate cleanly.
16. When static and dynamic IPs need separate sub-ranges or IPAM planning; every IP must belong to the subnet and avoid the gateway, reserved addresses, and active endpoints.

## Official References

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network drivers, automatic subnet allocation, and `default-address-pools` config.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges, gateways, DNS, and configuring the default `bridge`.
- [Docker Docs — docker network create](https://docs.docker.com/reference/cli/docker/network/create/): `--subnet`, `--gateway`, `--ip-range`, and overlap handling.
- [Docker Docs — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): reading IPAM, endpoints, and network metadata.
- [Docker Docs — Compose network reference](https://docs.docker.com/reference/compose-file/networks/): `ipam.config`, `subnet`, `ip_range`, `gateway`.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service discovery, default Compose networks, and network aliases.
- [Docker Docs — Compose container networking](https://docs.docker.com/reference/compose-file/container-spec/): `ipv4_address`/`ipv6_address` on services.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): VM networking, NAT, host access, and container IP limitations.
- [Docker Docs — Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): Docker subnets and network settings in Desktop.
- [Docker Docs — dockerd reference](https://docs.docker.com/reference/cli/dockerd/): daemon configuration, network options, and administrative prerequisites.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): the three private IPv4 address blocks.

**Key point:** `subnet` defines the addresses belonging to a Docker network, `ip_range` constrains IPAM's auto-allocation pool, and `gateway` acts as the container's next hop when routing requires it. Picking a private range **does not guarantee** avoiding collisions: cross-check Docker, host, Docker Desktop, LAN, VPN, VPC, and planned network routes. Prefer DNS service names over hardcoded IPs wherever possible, and apply IPAM or daemon network changes **through tested plans** rather than guessing on production networks.
