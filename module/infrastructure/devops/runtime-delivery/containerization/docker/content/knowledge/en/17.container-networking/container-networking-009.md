# IPv4, IPv6 Connectivity, and Required Configuration Conditions

A container may serve a web app normally over IPv4 yet be completely unreachable over IPv6. Conversely, `docker network inspect` might show that a container received an IPv6 address, while connections from an external browser still fail. The reason is that **“having an IP address,”** **“the application listening on that address,”** **“DNS resolving properly,”** and **“the network actually routing/permitting packets”** are **four separate conditions**.

Within the **Container Networking** chapter of the Docker module covering Docker Engine, images, containers, Dockerfiles, BuildKit, Compose, and operations, this lesson explains how Docker handles **IPv4**, **IPv6**, or **dual-stack (both)** connectivity; Engine and per-network prerequisites; how Docker DNS, port publishing, firewalls, and the OS affect behavior; plus a self-contained lab to verify connectivity on the exact address family desired.

**After this lesson**, you should be able to pinpoint whether an issue lies in **Docker network/IPAM**, **application socket listening**, **DNS**, **host routing/firewalls**, or **deployment topology**, rather than blindly adding `--ipv6` or opening ports.

## 1. Concepts to Align

### 1.1. How Do IPv4 and IPv6 Differ?

| Criterion | IPv4 | IPv6 |
|---|---|---|
| Address length | 32 bits | 128 bits |
| Example address | `172.30.90.12` | `fd42:abcd:1234:1::12` |
| Loopback | `127.0.0.1` | `::1` |
| Listen on all interfaces | `0.0.0.0` | `::`, though accepting IPv4-mapped traffic depends on socket/OS |
| Common DNS record | `A` | `AAAA` |
| Common internal ranges | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | ULA in `fc00::/7`; practically `fd00::/8` is commonly used |
| Link-local | `169.254.0.0/16` | `fe80::/10` |
| URL syntax with port | `http://172.30.90.12:8080/` | `http://[fd42:abcd:1234:1::12]:8080/` |

`2001:db8::/32` is reserved for **documentation examples**, not real Internet deployment prefixes. ULA addresses used in this lesson's labs are also **not public IPv6 addresses**. In production, plan dedicated prefixes rather than copying sample subnets blindly where network conflicts could occur.

IPv6 is not merely “longer IPv4”: header structure, Neighbor Discovery, link-local addresses, `AAAA` DNS records, routing/firewall rules, and many network behaviors differ. From a Docker application perspective, however, the core remains **selecting the right address family and having a valid connectivity path**.

### 1.2. Container Network Namespace

On Docker Engine running Linux containers, a container normally has its own **network namespace**: interfaces, IP addresses, routing table, and sockets are scoped to that namespace. Docker network drivers connect namespaces to appropriate networking environments.

~~~mermaid
flowchart LR
    C1["Container web<br/>eth0: IPv4 + IPv6"] <-->|"veth / bridge"| BR["Docker bridge<br/>IPv4 subnet + IPv6 subnet"]
    C2["Container client<br/>eth0: IPv4 + IPv6"] <-->|"veth / bridge"| BR
    BR --> FW["Host routing / firewall<br/>NAT or appropriate routing"]
    FW --> OUT["Network outside host"]
    DNS["Docker embedded DNS<br/>container / service names"] -.-> C1
    DNS -.-> C2
~~~

On a **user-defined bridge network**, Docker usually assigns an IPv4 address to each endpoint and can also assign IPv6 if IPv6 is enabled on the network. These are **addresses inside the Docker network**, not automatically addresses that users outside the host can reach directly.

### 1.3. Four Connectivity Scopes Not to Collapse Together

1. **Container → container on the same network:** requires valid addresses on both ends, working DNS/target, and an app actively listening.
2. **Host → container:** typically uses `-p`/`--publish` or an environment-designed network/routing path; behavior differs across Docker Engine/Desktop and configurations.
3. **Container → external network:** requires routes, DNS, NAT/firewall/gateway policies, and upstream connectivity.
4. **External machine → container:** requires public addresses/routes or proper port publishing and firewalls; an internal ULA IPv6 address does not automatically become Internet-reachable.

Internal connectivity succeeding does not prove host port publishing works. Conversely, a host having Internet IPv6 does not prove Docker networks have IPv6 enabled for containers.

## 2. Minimum Conditions for a TCP Connection to Work

A reliable way to analyze connectivity moves left to right:

~~~mermaid
flowchart TD
    REQ["Want IPv6 TCP connection"] --> N{"Does network assign<br/>IPv6 to endpoint?"}
    N -->|"No"| NC["Check Docker network IPv6<br/>and Engine configuration"]
    N -->|"Yes"| D{"Does target name have AAAA<br/>or is target IP right?"}
    D -->|"No"| DC["Check DNS and service name<br/>or test literal IPv6"]
    D -->|"Yes"| L{"Does app bind on<br/>IPv6 socket + right port?"}
    L -->|"No"| LC["Check AF_INET6 listener<br/>and 0.0.0.0 vs ::"]
    L -->|"Yes"| R{"Do route, gateway, firewall<br/>allow packets through?"}
    R -->|"No"| RC["Check network scope,<br/>NAT/routing, published port"]
    R -->|"Yes"| OK["TCP connection can succeed<br/>inspect app layer next"]
~~~

Comparison table:

| Condition | IPv4 | IPv6 |
|---|---|---|
| Docker network configured for that family | Assigned by default on user-defined bridges | Must **enable IPv6** on the network with compatible IPAM range/mechanism |
| Container receives an IP address | Check `IPAddress`/`IPv4Address` | Check `GlobalIPv6Address`/`IPv6Address` in inspect |
| App opens socket for the right family | `AF_INET`; typically binds `0.0.0.0` | `AF_INET6`; typically binds `::` or a specific IPv6 address |
| Name resolution on network | `A` record | `AAAA` record |
| Path and packet filtering | IPv4 routes, NAT/port mapping, IPv4 firewall | IPv6 routes/gateway, port mapping or direct routing, IPv6 firewall |
| Environment outside Docker | Host/network must route IPv4 to target | Host/network needs valid IPv6 path; ULAs are not Internet-routable |

For instance, if a container has `fd42:...::12` yet the app binds only `127.0.0.1`, **other containers cannot connect to that IPv6 address**. If the app binds `0.0.0.0`, it proves only IPv4 listening. If the app binds `::`, whether that IPv6 socket also accepts IPv4-mapped connections depends on `IPV6_V6ONLY` and the OS; **do not rely on that as an implicit dual-stack design**.

## 3. Default Network, User-Defined Bridges, and Other Drivers

### 3.1. Default `bridge`

Linux Docker Engine typically provides a default network named `bridge`. It has different characteristics and configuration scope than a **user-defined bridge**.

Inspect without modifying settings:

~~~bash
docker network ls
docker network inspect bridge
~~~

In many setups, the default `bridge` allocates IPv4 only. Enabling IPv6 on the **default bridge** can require **daemon-level** settings like `ipv6` and `fixed-cidr-v6`, followed by a managed daemon restart.

Do not alter daemon settings on a shared machine just for a lesson exercise. Daemon/network changes can disrupt running containers and affect host firewall policies.

### 3.2. User-Defined Bridge: The Right Place to Practice Dual-Stack

User-defined bridges isolate container groups and provide **embedded DNS by container/service name**. You can declare both an IPv4 subnet and an IPv6 subnet when creating a network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.90.0/24 \
  --ipv6 \
  --subnet fd42:abcd:1234:1::/64 \
  netlab-dual
~~~

This command targets **Linux Docker Engine supporting IPv6 on user-defined bridges**. Some versions or backends require extra daemon, kernel, or policy settings; if creation fails, verify platform support before editing host configs.

Components:

- `--driver bridge`: bridge driver on a single Docker Engine.
- `--subnet 172.30.90.0/24`: dedicated IPv4 range for the network.
- `--ipv6`: enables IPv6 on the network.
- `--subnet fd42:abcd:1234:1::/64`: IPv6 ULA range used to assign endpoint addresses.
- `netlab-dual`: lab network name.

**Subnets are illustrative only.** On machines with VPNs, VPCs, or existing Docker networks, `172.30.90.0/24` or `fd42:abcd:1234:1::/64` may collide with existing routes. If Docker reports pool overlap, pick non-conflicting subnets per your local network design; for long-lived ULAs, generate a random RFC 4193 prefix instead of copying a sample prefix.

### 3.3. IPv4-Only, Dual-Stack, and IPv6-Only

| Mode | Characteristics | Approach |
|---|---|---|
| **IPv4-only** | Endpoints use IPv4 only on the network | User-defined bridge without `--ipv6` under matching daemon/network settings |
| **Dual-stack** | Endpoints hold both IPv4 and IPv6 | Enable IPv6 on the network; IPAM provides ranges for both families |
| **IPv6-only** | No IPv4 assigned to endpoints on that network | Use only if Docker Engine/driver supports disabling IPv4 and apps/dependencies are compatible |

Modern Docker Engine versions support options such as:

~~~bash
# CONDITIONAL EXAMPLE: run only if "docker network create --help"
# and your driver/Engine support --ipv4=false.
docker network create \
  --driver bridge \
  --ipv4=false \
  --ipv6 \
  --subnet fd42:abcd:1234:2::/64 \
  netlab-v6only
~~~

**Do not assume `--ipv4=false` works on every Docker version.** Check `docker network create --help` and backend limits. An IPv4-only app, dependency using literal IPv4 addresses, or tool opening only `AF_INET` sockets will break on an IPv6-only network.

### 3.4. Do Other Drivers Follow the Same Rules?

- **`host` network:** in supported environments, the container shares the host's network namespace rather than receiving separate bridge interfaces/addresses; `-p` normally has no bridge-style effect. Do not apply bridge IPAM instructions directly to host networking.
- **`none` network:** the container receives no standard networking beyond loopback; the host having IPv6 does not give the container external connectivity.
- **`overlay`, `macvlan`, `ipvlan`:** each has distinct networking, L2/L3, backend, or multi-node requirements. IPv6 support depends on driver/config and environment; do not blindly copy `bridge` commands.

The hands-on labs focus on a **user-defined bridge on a single Linux Docker Engine**, because it is easy to observe and has minimal external infrastructure dependencies.

## 4. Address Allocation and Inspecting IPAM

After creating the network, verify:

~~~bash
docker network inspect netlab-dual
docker network inspect netlab-dual --format '{{.EnableIPv6}}'
docker network inspect netlab-dual --format '{{json .IPAM.Config}}'
~~~

`.IPAM.Config` should show `Subnet`/`Gateway` entries per family. `EnableIPv6` is an important indicator, yet **by itself does not prove** IPv6 Internet reachability.

### 4.1. Who Assigns Endpoint Addresses?

Docker Engine/IPAM manages IP assignment for containers attached to a network. You can let Docker allocate automatically; on a user-defined bridge with IPv6 enabled, containers normally receive both IPv4 and IPv6 addresses from the declared subnets.

Example:

~~~bash
docker run -d --name netlab-inspect \
  --network netlab-dual \
  alpine:3.21 sleep 600

docker inspect netlab-inspect \
  --format '{{json .NetworkSettings.Networks}}'
~~~

In the output, inspect `netlab-dual` for fields like `IPAddress`, `GlobalIPv6Address`, `Gateway`, and `IPv6Gateway`. Field names can vary slightly across tools/versions; verify actual JSON structure rather than relying on abbreviated columns.

You can also inspect directly from inside the container:

~~~bash
docker exec netlab-inspect ip -4 addr show dev eth0
docker exec netlab-inspect ip -6 addr show dev eth0
docker exec netlab-inspect ip -4 route
docker exec netlab-inspect ip -6 route
~~~

Alpine typically provides `ip` via BusyBox; for minimal images, run a separate diagnostic container on the same network instead of installing tools into production images.

### 4.2. Link-Local IPv6 Addresses Do Not Mean Routable Dual-Stack

Linux network interfaces can carry a **link-local IPv6 address** (`fe80::/10`) even when you have not configured an IPv6 prefix for planned container communication. Seeing `fe80::...` in `ip -6 addr` **does not prove** the network has IPAM-managed ULA/global IPv6 or Internet routing.

When inspecting, distinguish:

- `fe80::/10`: link-local, typically needing an interface scope in socket/API calls.
- `fd...`: internal ULA, requiring proper routing/NAT to leave the local network.
- Global unicast: prefix managed by upstream networks, requiring real routing and security policies.

### 4.3. Are Static IPs Required for IPv6 Connectivity?

No. On Docker user-defined networks, **service/container-name DNS** is generally preferable to hardcoded IPs, since IPs can change when containers recreate.

If an app specifically requires a fixed IPv6 address, the network needs matching IPAM subnets and conflict tracking. Docker CLI provides `--ip6` on IPv6-enabled networks:

~~~bash
# Optional example only: address must fall within the configured subnet
# and not be used by another endpoint.
docker run --rm --network netlab-dual \
  --ip6 fd42:abcd:1234:1::50 \
  alpine:3.21 ip -6 addr show dev eth0
~~~

Do not use static IPs as your primary service discovery mechanism in Compose when service names work. Static addresses must be coordinated with IPAM, scaling, and deployment workflows.

## 5. Daemon-Level IPv6: The Default Bridge Case and System Limits

Adding `--ipv6` is not always sufficient everywhere. Enabling IPv6 on the **default bridge** in Linux Docker Engine typically uses daemon settings such as:

~~~json
{
  "ipv6": true,
  "fixed-cidr-v6": "fd42:abcd:1234:100::/64",
  "ip6tables": true
}
~~~

This is an **example snippet**, not an instruction to overwrite your existing `daemon.json`. Real files may already set logging, registry mirrors, storage drivers, proxies, or network options. Never replace an entire config file with these three example keys.

Meaning:

- `ipv6: true`: enables IPv6 support for the default bridge per daemon mechanics.
- `fixed-cidr-v6`: IPv6 prefix for default bridge addresses; pick per network plan to avoid overlaps.
- `ip6tables: true`: lets Docker manage IPv6 firewall/NAT rules on supported Linux systems. Host policy may also involve nftables, sysctl, kernel modules, and firewall governance.

**Do not edit daemon config or restart Docker Engine on a shared lab machine.** Daemon changes can require restarting services/VMs and disrupt active workloads. That belongs to authorized operators with backup, validation, and rollback plans.

Distinguish three separate layers:

1. **Enabling IPv6 for the default bridge:** tied to daemon configuration.
2. **Creating an IPv6-capable user-defined bridge:** uses `--ipv6`/IPAM network config as supported by the Engine.
3. **Permitting IPv6 traffic to/from the host or Internet:** requires checking routes, gateways, NAT/firewalls, and upstreams; `ipv6: true` alone is not enough.

### 5.1. Can IPv6 ULA Addresses Reach the Internet?

You cannot tell simply by seeing `fd...`. ULA addresses **are not routed on the public Internet** like global unicast. With Docker bridges, traffic may go through NAT66/masquerading or gateway/routing policies depending on version, driver, and host; without a valid egress path, connections to public IPv6 Internet hosts will fail.

For NAT-free end-to-end IPv6, upstream networks must route a prefix to the Docker host, firewalls must permit it, and the host must forward packets. Never assume Docker automatically hands containers public global IPv6 addresses merely because the host has one public IPv6 address.

### 5.2. Signs of Host-Side Constraints

Check per host administration policies:

- Is IPv6 disabled in the Linux kernel or on network interfaces?
- Do your Docker Engine and driver support the requested network IPv6 options?
- Does the new subnet overlap prefixes already used on the host, VPN, or other Engines?
- Does the host have a route to the destination and does upstream have a return route?
- Does the IPv6 firewall permit the relevant traffic?
- Does Docker Desktop enforce IPv6 limits or administrator-managed network modes?

Never disable firewalls, SELinux, or TLS checks just to make a ping succeed. Investigate starting from the smallest network scope.

## 6. Lab A — IPv4 and IPv6 Connectivity Between Two Containers

This lab is designed to **open no ports on the host or Internet**. We create a dual-stack network and start two Python HTTP servers: one **binding IPv4 only** and one **binding IPv6 only**. The client uses Python `socket.AF_INET` or `socket.AF_INET6` to force testing each exact address family.

**Preparation:** Docker Engine running Linux containers with IPv6 user-defined bridge support, Docker CLI, and ability to pull `python:3.12-alpine` if missing. Network/container names start with `netlab-`; if already used by another project, pick fresh names before running.

### 6.1. Create a Dual-Stack Network

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.90.0/24 \
  --ipv6 \
  --subnet fd42:abcd:1234:1::/64 \
  netlab-dual

docker network inspect netlab-dual --format '{{.EnableIPv6}}'
docker network inspect netlab-dual --format '{{json .IPAM.Config}}'
~~~

Expected output: `EnableIPv6` is `true` and IPAM lists both IPv4 and IPv6 subnets. If the first command fails, stop at this step and review Sections 3–5 for Engine/driver support; **do not assume the host permits IPv6**.

### 6.2. Start an IPv4-Only Listening Server

~~~bash
docker run -d \
  --name netlab-v4 \
  --network netlab-dual \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

`--bind 0.0.0.0` specifies an IPv4 socket. The server listens on port 8080 **inside the container**, publishing nothing to the host.

### 6.3. Start an IPv6 Listening Server

~~~bash
docker run -d \
  --name netlab-v6 \
  --network netlab-dual \
  python:3.12-alpine \
  python -m http.server 8080 --bind ::
~~~

Python `http.server` with `--bind ::` opens an IPv6 socket. On some Linux systems, an IPv6 socket may also accept IPv4-mapped traffic if `IPV6_V6ONLY` is off; this lab **does not depend on that behavior**. Our client will explicitly choose `AF_INET6` when connecting to this server.

### 6.4. Verify Networks and Server State

~~~bash
docker ps --filter name=netlab-
docker logs --tail 10 netlab-v4
docker logs --tail 10 netlab-v6
docker inspect netlab-v4 --format '{{json .NetworkSettings.Networks}}'
docker inspect netlab-v6 --format '{{json .NetworkSettings.Networks}}'
~~~

Both containers should be running. Under network settings, verify both received IPv4 and IPv6 addresses on the same network. Exact IPs may differ from examples because IPAM assigns them.

If a server exits immediately, inspect `docker logs` before running the client; do not mistake a crashed process for an “IPv6 routing bug.”

### 6.5. Client Explicitly Tests **IPv4** Connectivity

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(5); s.connect(("netlab-v4", 8080)); print("IPv4 OK", s.getpeername()); s.close()'
~~~

What to observe:

- `socket.AF_INET` **forces IPv4**.
- `netlab-v4` is resolved by Docker's embedded DNS on the user-defined network.
- TCP connection to port 8080 succeeds only when the server listens and networking permits.
- `-p` is unnecessary because both containers share a Docker network.

### 6.6. Client Explicitly Tests **IPv6** Connectivity

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; s=socket.socket(socket.AF_INET6, socket.SOCK_STREAM); s.settimeout(5); s.connect(("netlab-v6", 8080)); print("IPv6 OK", s.getpeername()); s.close()'
~~~

Expected output prints `IPv6 OK` and the server's IPv6 address. With `AF_INET6`, Python selects only an `AAAA`/IPv6 address and does not silently fall back to IPv4.

**If the connection fails:** inspect in order: network IPv6 enabled, container `IPv6Address`, `AAAA` DNS record, server logs, socket binding, and Docker Engine/host policy. Never conclude IPv6 must work simply because IPv4 does.

### 6.7. Inspect `A` and `AAAA` DNS Records Separately

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; print("A:", socket.getaddrinfo("netlab-v4", 8080, socket.AF_INET, socket.SOCK_STREAM)); print("AAAA:", socket.getaddrinfo("netlab-v6", 8080, socket.AF_INET6, socket.SOCK_STREAM))'
~~~

`socket.getaddrinfo` tests resolution per address family. On user-defined networks, Docker embeds DNS for container names; exact returned addresses depend on IPAM.

Do not assume DNS returning both `A` and `AAAA` means the same server process listens on both families: **DNS records and socket listeners are independent**.

### 6.8. Intentionally Test an Address-Family Mismatch

To see the difference between **assigned addresses** and **listening sockets**, try connecting via IPv6 to the IPv4-only server:

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; s=socket.socket(socket.AF_INET6); s.settimeout(5); s.connect(("netlab-v4", 8080)); print("unexpected success")'
~~~

This command **is expected to fail** (usually with connection refused) even though `netlab-v4` holds an IPv6 address. That is not a network failure: the app listens on **`AF_INET`**, not **`AF_INET6`**.

Likewise, do not assume an IPv4 test to `netlab-v6` always fails, because binding `::` on some systems accepts IPv4-mapped traffic. To enforce IPv6-only listening at the socket level, an app must set `IPV6_V6ONLY`; `--bind ::` alone does not guarantee that across all OSes.

### 6.9. Safe Lab Cleanup

~~~bash
docker rm -f netlab-v4 netlab-v6
~~~

Run only after verifying these names belong **to this lab**. If you created `netlab-inspect` in Section 4, remove it **before removing the network**:

~~~bash
docker rm -f netlab-inspect
~~~

Once all lab containers are detached/removed from the network:

~~~bash
docker network rm netlab-dual
~~~

Docker refuses removing a network that still holds endpoints. Never run `docker network prune` to wipe unrelated networks. This lab creates no named volumes or databases to preserve.

## 7. Lab B — IPv4-Only Network and IPv6-Only Network

The main lab demonstrates **dual-stack**. For comparison, create an IPv4-only network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.91.0/24 \
  netlab-v4only

docker run --rm --network netlab-v4only \
  alpine:3.21 ip -6 addr show dev eth0
~~~

If you see a `fe80::...` IPv6 address, do not jump to concluding the network assigned ULA/global IPv6. Cross-check:

~~~bash
docker network inspect netlab-v4only --format '{{.EnableIPv6}}'
docker network inspect netlab-v4only --format '{{json .IPAM.Config}}'
~~~

In standard configurations, a network without `--ipv6` does not assign managed IPv6 prefixes like the dual-stack lab, though exact behavior depends on daemon/backend.

If your Docker Engine supports **`--ipv4=false`**, you can explore an IPv6-only network using the pattern from Section 3.3; skip it if `docker network create --help` omits the flag or your infrastructure does not support it.

**Prediction exercise:** a container with only IPv6 on a network cannot make an `AF_INET` TCP connection over that network to a container lacking an IPv4 endpoint. However, a container can attach to **multiple networks** simultaneously, so always inspect full `docker inspect ... .NetworkSettings.Networks` before claiming a container “has no IPv4 anywhere.”

Clean up the IPv4-only network:

~~~bash
docker network rm netlab-v4only
~~~

## 8. Host Publishing: Having IPv6 Inside a Container Is Not Enough

### 8.1. `EXPOSE` Differs from `-p`

A Dockerfile can declare:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
~~~

`EXPOSE 8080` is metadata about the intended port; it **does not publish** the port to the host. To let the host connect in standard bridge mode, use `-p`/`--publish`.

For the host IPv4 loopback:

~~~bash
docker run -d \
  --name netlab-publish-v4 \
  --network netlab-dual \
  -p 127.0.0.1:18080:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

If you cleaned up `netlab-dual` in Section 6, **recreate the network** before testing. This command publishes port 18080 on the **host's IPv4 loopback** to container port 8080.

On a host with curl:

~~~bash
curl -4 http://127.0.0.1:18080/
~~~

In PowerShell, use `curl.exe -4 http://127.0.0.1:18080/` if needed. This succeeds only when the container is running, port mapping is valid, and firewall/Engine allow it.

### 8.2. What If the Host Needs to Accept IPv6 Connections?

Depending on Docker Engine and host setup, you can specify an IPv6 host binding using square brackets:

~~~bash
# OPTIONAL: run only on hosts with IPv6 loopback and Docker support.
docker run -d \
  --name netlab-publish-v6 \
  --network netlab-dual \
  -p '[::1]:18081:8080' \
  python:3.12-alpine \
  python -m http.server 8080 --bind ::
~~~

Test:

~~~bash
curl -6 'http://[::1]:18081/'
~~~

Here:

- `[::1]` is the **host's IPv6 loopback**, not the container's IPv6 address.
- `18081` is the **host** port; `8080` is the **container** port.
- The app is instructed to bind IPv6 `::`.
- Host/networking and Docker must support IPv6 publishing as expected. Docker Desktop/VMs can have separate limits or forwarding layers.

If the host IPv6 loopback test fails, do not conclude **internal container-to-container IPv6** failed—those are two separate scopes.

### 8.3. Warning When Binding All Interfaces

Running:

~~~bash
docker run -d -p 8080:8080 IMAGE
~~~

can publish the port across **multiple host addresses** per daemon config, including IPv4 and/or IPv6. Actual exposure also depends on Docker firewall/proxy/gateway mode and host environment.

Do not assume `-p 8080:8080` binds only to `localhost`. For labs, prefer `127.0.0.1:PORT:PORT` or `[::1]:PORT:PORT` matching your family. For production, design firewall allowlists, ingress/reverse proxies, TLS, authentication, and clear network boundaries.

### 8.4. Port Mapping and IPv4-to-IPv6 Proxying Can Mislead

Some Docker bridge/userland-proxy setups can **forward an IPv4 host connection to a container's IPv6 endpoint**, even in configurations that do not resemble end-to-end IPv4 inside the container. Therefore, `curl -4` succeeding against a host published port **neither proves the container has an IPv4 address** nor proves which socket family the app listens on.

To be certain:

1. Check `docker inspect ... .NetworkSettings.Networks` to see endpoint addresses.
2. Check `docker port CONTAINER` or `docker inspect ... .NetworkSettings.Ports` to see host published ports.
3. Inspect the application's socket family inside the container.
4. Test directly between two containers on the same network with `AF_INET`/`AF_INET6`.

Clean up the port-publishing examples if run:

~~~bash
docker rm -f netlab-publish-v4 netlab-publish-v6
~~~

If you ran only one, removing the other will report not found; never delete unrelated containers sharing those names.

## 9. DNS `A`/`AAAA` Records vs. How the Application Actually Binds

On a user-defined bridge, Docker resolves container/service names within the network. When an endpoint holds both families, DNS may return both `A` and `AAAA` depending on configuration.

### 9.1. Why Does TCP Fail Even When DNS Is Right?

Suppose:

~~~text
web.internal -> A    172.30.90.10
web.internal -> AAAA fd42:abcd:1234:1::10
~~~

This is hypothetical data for analysis. If the app only opens `0.0.0.0:8080`, connecting to `A` succeeds while connecting to `AAAA` fails even though `AAAA` is accurate.

Conversely, an app binding only `::1` (IPv6 loopback **inside the container**) will not accept connections from other containers arriving at `eth0`'s IPv6 address. Likewise, `127.0.0.1` inside a container is not the loopback of the host or another container.

### 9.2. Listener Modes to Distinguish

| Listener | Family | Another container connecting to `eth0` address |
|---|---|---|
| `127.0.0.1:8080` | IPv4 loopback in same container | Normally **cannot** reach via `eth0` IPv4 |
| `0.0.0.0:8080` | All IPv4 interfaces | Reachable via IPv4 when network/firewall allow |
| `[::1]:8080` | IPv6 loopback in same container | Normally **cannot** reach via `eth0` IPv6 |
| `[::]:8080` | All IPv6 interfaces | Reachable via IPv6; IPv4-mapped behavior depends on socket policy |
| Binding IPv4 and IPv6 on two sockets | Both | Explicitly handles each family where supported by the app |

Production web servers may require configuring multiple listen directives or enabling explicit dual-stack mode. Syntax varies across Java, Node.js, Nginx, Apache, Go, Python, and app frameworks. Never assume `--host=0.0.0.0` automatically enables IPv6.

### 9.3. The `localhost` Case

Inside a container:

- `localhost` may resolve to `127.0.0.1` and/or `::1`.
- It always points to **the container's own network namespace**, never another service container.
- Container `web` calling `http://localhost:5432` will not automatically reach PostgreSQL in another container.
- On a user-defined network, use the service/container name and internal port, such as `http://api:8080`.

If an app has a dual-stack client, `A`/`AAAA` attempt order and fallback mechanisms (such as Happy Eyeballs) can mask an IPv6 failure because IPv4 succeeds. When diagnosing, **force the address family** with `curl -4/-6` or `socket.AF_INET/AF_INET6` rather than just calling a URL and guessing.

## 10. Docker Compose for Dual-Stack Networks

Compose example using the two servers from Lab A and a family-enforcing client:

~~~yaml
services:
  ipv4-web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      - dual_net

  ipv6-web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "::"]
    networks:
      - dual_net

  tester:
    image: python:3.12-alpine
    profiles: ["lab"]
    command:
      - python
      - -c
      - >-
        import socket;
        s=socket.socket(socket.AF_INET6, socket.SOCK_STREAM);
        s.settimeout(5);
        s.connect(("ipv6-web",8080));
        print("compose-ipv6-ok",s.getpeername());
        s.close()
    networks:
      - dual_net

networks:
  dual_net:
    driver: bridge
    enable_ipv6: true
    ipam:
      config:
        - subnet: 172.30.92.0/24
        - subnet: fd42:abcd:1234:3::/64
~~~

Explanation:

- `enable_ipv6: true`: instructs Docker Compose to create an IPv6-enabled network.
- `ipam.config`: explicitly declares two IPAM subnets, one for IPv4 and one for IPv6.
- `ipv4-web` and `ipv6-web`: both attach to the dual-stack network, while **each app listens on a different family**.
- `tester`: runs once under Compose profile `lab`, using Python `AF_INET6` to ensure the test strictly uses IPv6.
- **No `ports`:** connectivity stays internal among containers on the Docker network; nothing is exposed to the host.

Run in a dedicated lab directory containing `compose.yaml`:

~~~bash
docker compose config
docker compose up -d ipv4-web ipv6-web
docker compose ps
docker compose logs --tail 10 ipv6-web
docker compose run --rm tester
~~~

Expected output from `tester`: `compose-ipv6-ok`. If the server is not ready immediately when `tester` runs, you may see `Connection refused`; check logs and retry once the server is confirmed listening. Default `depends_on` does not mean the app is ready to handle requests.

Clean up:

~~~bash
docker compose down
~~~

**Do not run `docker compose down --volumes` carelessly** on real projects. Even though this example defines no persistent volumes, good Compose cleanup hygiene always respects scope.

### 10.1. Can Static IPs Be Assigned in Compose?

Compose supports `ipv4_address`/`ipv6_address` when network IPAM defines subnets covering the requested addresses, where supported by the backend:

~~~yaml
services:
  sample:
    image: alpine:3.21
    command: ["sleep", "600"]
    networks:
      labnet:
        ipv4_address: 172.30.93.20
        ipv6_address: fd42:abcd:1234:4::20

networks:
  labnet:
    driver: bridge
    enable_ipv6: true
    ipam:
      config:
        - subnet: 172.30.93.0/24
        - subnet: fd42:abcd:1234:4::/64
~~~

This is a **separate example** with a distinct subnet; do not paste it directly into the Compose file above. Static IPs require conflict management and network planning, especially when scaling services. For most service-to-service traffic, Compose service names via DNS are simpler and more durable.

### 10.2. Must Networks Be Recreated When Configuration Changes?

Enabling `enable_ipv6` or altering IPAM subnets is a **structural network change**, not just changing one container's command. Typically you must create a new network or recreate the network via an appropriate workflow and reattach/recreate containers using it. Docker does not turn an existing network dual-stack simply because you edit a Dockerfile.

In production, check:

- Which containers currently use the network.
- Whether new IPs/subnets conflict with routes or VPNs.
- Impact on DNS, firewalls, service discovery, and open connections.
- Rollout and rollback procedures for changing the network.

## 11. Outbound IPv6 to the Internet and Inbound IPv6 from the Internet

Lab A tests only **container ↔ container**. For Internet operation, you must analyze the infrastructure outside Docker as well.

### 11.1. Outbound IPv4

On standard IPv4 bridges, Docker can assign private IPv4 addresses to containers, configure a gateway, and NAT/masquerade through the host for outbound access. This depends on host forwarding, upstream networking, DNS, firewalls, and network driver/gateway mode.

Do not use successful ping to one public IP as proof that all protocols/ports are permitted.

### 11.2. Outbound IPv6

For a container to reach an IPv6 endpoint on the Internet:

1. The container needs a valid source address and **IPv6 route** to the appropriate gateway.
2. The host needs actual IPv6 connectivity upstream, or suitable NAT/routing.
3. Docker/host firewalls must permit the traffic per policy.
4. DNS must return `AAAA` for the target, or the client must receive a literal IPv6 target.
5. The external endpoint must listen on that port and accept connections.

If the container only holds an `fd...` ULA, the host may need NAT66 or a translation/routing mechanism; ULAs are not routed on the public Internet. If upstream routes a global prefix to the Docker host, direct routing plus firewalling can be designed, though that differs from the ULA bridge lab.

### 11.3. Inbound IPv6 from the Internet

A container with an internal IPv6 address **is not automatically a publicly reachable server**. For external clients to connect typically requires one of two patterns:

- **Port publishing / reverse proxy / ingress** on an IPv6-enabled host; the host forwards to the container per Docker settings.
- **Direct routing of an IPv6 prefix** to the network/container, paired with firewall/routing policies on the host and upstream network.

The second pattern requires strict controls: when containers hold directly routable addresses, “no NAT” does not mean automatic protection. IPv6 firewalls and application security must be engineered just as rigorously as IPv4.

### 11.4. Docker Desktop and Corporate Networks

Docker Desktop typically runs the Linux Engine inside a VM/WSL 2, so container internal networks, host addresses, and paths to LAN/Internet differ from bare-metal Linux Engine. An IPv6 test on the host does not necessarily reflect IPv6 config inside the Linux VM; admin-managed Desktop policies can also restrict dual-stack or DNS.

When differences appear between dev and CI/production, compare **Docker Engine backend, network driver, Docker context, host policies, and port publishing** rather than looking solely at the application Dockerfile.

## 12. Verifying Properly with Diagnostic Tools

### 12.1. Docker Engine Observation Commands

~~~bash
docker context show
docker network ls
docker network inspect netlab-dual
docker inspect netlab-v4 --format '{{json .NetworkSettings.Networks}}'
docker port netlab-v4
docker logs --tail 20 netlab-v4
~~~

`docker port netlab-v4` prints nothing in Lab A because the server **publishes no host ports**. That is expected, not a sign that internal networking fails.

For Docker Compose networks, use:

~~~bash
docker compose config
docker compose ps
docker compose logs --tail 20 ipv6-web
docker network ls
~~~

Compose normally prefixes network names with the project name; locate the exact name before running `docker network inspect`.

### 12.2. Choosing Tools by Layer

| Layer | Tool / check | Question to answer |
|---|---|---|
| Docker context | `docker context show`, `docker info` | Am I inspecting the right Docker Engine? |
| Docker network/IPAM | `docker network inspect` | Is IPv6 enabled? Are subnets/gateways right? |
| Container endpoint | `docker inspect .NetworkSettings.Networks` | Did the container get IPv4 and IPv6 on that network? |
| Interface/route | `ip -4/-6 addr`, `ip -4/-6 route` | Do addresses and routes exist for the right family? |
| DNS | `getaddrinfo(AF_INET/AF_INET6)`, `getent ahosts` if present | Which `A`/`AAAA` records does the name resolve to? |
| Socket | `ss -lnt` if present, app logs, socket test | Does the app listen on IPv4 or IPv6 on that port? |
| Container-to-container | Python socket with `AF_INET`/`AF_INET6` | Does internal connectivity work per family? |
| Host published port | `docker port`, `docker inspect .NetworkSettings.Ports` | Which host address/port is bound? |
| External route/firewall | Host tools, firewall/gateway logs per admin rights | Can packets traverse the path and are they allowed? |

**Ping is not enough**: ICMPv4/ICMPv6 can be filtered separately; TCP apps can behave differently. When verifying a service, test the **exact TCP port and exact address family**.

### 12.3. Literal IPs vs. Service Names

In labs, literal IPv6 addresses help separate DNS errors from network errors. In real deployments, container IPs can change after recreation. On user-defined networks/Compose, prefer **service names** and verify `A`/`AAAA` records when needed.

Literal IPv6 addresses in URLs always require square brackets:

~~~text
http://[fd42:abcd:1234:1::12]:8080/
~~~

Never write `http://fd42:abcd:1234:1::12:8080/` because colons make the boundary between host and port ambiguous.

## 13. Common Errors, Causes, and Fixes

| Symptom | Likely cause | Check / fix |
|---|---|---|
| Container has IPv4 but no ULA/global IPv6 | Network lacks `--ipv6` or daemon/backend lacks support | `docker network inspect`, IPAM, check driver/version; create suitable dual-stack network |
| `docker network create --ipv6` fails | Engine/driver/kernel lacks support, subnet overlaps, or host IPv6 config mismatch | Read exact error, check `docker network create --help`, IPAM/routes; do not edit daemon carelessly |
| Only `fe80::` appears in container | Link-local IPv6, not requested IPAM IPv6 | Check `GlobalIPv6Address`, `EnableIPv6`, and network subnet |
| IPv4 TCP connects yet IPv6 gets `Connection refused` | App listens only on `0.0.0.0`/`AF_INET` | Check listener; configure IPv6 socket or dual listeners |
| DNS returns `A` but no `AAAA` | Endpoint/network lacks IPv6 or DNS policy omits `AAAA` | Inspect network, IPAM, container/service name, and embedded DNS |
| DNS returns `AAAA` yet connection times out | Missing route, firewall drop, wrong endpoint, or app not ready | Test `AF_INET6` from same network; inspect routes/firewalls and logs |
| `curl -6 localhost` fails | Host lacks `::1` listener or wrong localhost family | Check host IPv6 published port; test `http://[::1]:PORT/` |
| Another container cannot reach `127.0.0.1:8080` | That is the target container's own loopback, not `eth0` | Bind `0.0.0.0` or `::` appropriately and connect via service name |
| Host has public IPv6 yet container cannot reach IPv6 Internet | Only host has IPv6; Docker network lacks route/NAT/firewall or DNS | Separate address, route, upstream, and ULA/global checks |
| Using ULA and expecting direct public Internet access | ULA is not publicly routed | Design reverse proxy/port mapping or routed global IPv6 prefix |
| `-p 8080:8080` unexpectedly exposed externally | Host publish not restricted to loopback by policy | Specify loopback host IP; audit firewall/ingress |
| Host IPv4 port works, leading to assumption container has IPv4 | Docker proxy/gateway may translate families | Inspect endpoint and test direct TCP via `AF_INET`/`AF_INET6` |
| `no route to host` / `network unreachable` | Missing IPv6 route, `internal` network, or host policy | `ip -6 route`, network inspect, gateway/firewall |
| Docker Desktop behaves differently from Linux server | VM/WSL/backend, routing, DNS, and publish policies differ | Compare Docker context, Engine, network driver, and host setup |
| Compose `enable_ipv6` does not take effect | Network already existed with old settings or backend unsupported | `docker compose config`, inspect real network; recreate network cleanly |
| IPv6-only container cannot call literal IPv4 | No IPv4 endpoint/route; dependency is IPv4-only | Enable dual-stack if needed or design valid network translation |
| Static IPv6 conflicts or outside subnet | IPAM/prefix mismatch or endpoint collision | Verify subnet, allocations, and DNS; prefer service names |
| `AAAA` present yet HTTP errors after TCP succeeds | App/TLS/virtual-host layer error, not addressing | Inspect HTTP Host/SNI, certificates, app logs |

### 13.1. Ordered Investigation Workflow

1. **Which connection is the goal?** Container-to-container, host-to-container, outbound, or inbound Internet? Note IPv4/IPv6 and port.
2. **Right Docker Engine/context?** Dev machine networking can differ from CI/production.
3. **Right network and IPAM?** Verify `EnableIPv6`, IPv4/IPv6 subnets, and attached endpoints.
4. **Are addresses and routes present?** Distinguish IPv6 link-local, ULA, and global; inspect IPv6 routes.
5. **Does DNS return the right family?** Test `getaddrinfo` with `AF_INET` or `AF_INET6`; check service name.
6. **What does the app listen on?** Check `AF_INET`/`AF_INET6`, `0.0.0.0`, `::`, loopback, and port.
7. **Does direct TCP work on the same network?** If yes, the bug is host publishing/routing; if no, inspect container/network.
8. **Do host and Internet paths allow it?** Check port publishing, gateway/NAT, IPv4/IPv6 firewalls, upstream DNS/routes.
9. **Stale container or network?** Changing Compose network config does not update existing container endpoints automatically; recreate cleanly.
10. **Verify with logs/healthchecks** and record real configuration rather than stopping at a “Connected” message.

Never “fix” IPv6 errors by disabling all firewalls, enabling `--privileged`, or switching to `--network host` without understanding the root cause. Those choices widen access and introduce new security risks.

## 14. Network Safety and Supply-Chain Security with IPv6

IPv4 and IPv6 require **equivalent security policies**, even when an environment transitions to dual-stack:

- **Define which ports genuinely need opening.** Never assume IPv6 is scanned less and therefore needs no firewall.
- **Bind publish interfaces to intended targets:** loopback for labs, controlled ingress/reverse proxy for production.
- **Apply policies to both families.** Blocking IPv4 while ignoring IPv6 can expose services over IPv6.
- **Audit inbound routes to containers.** IPv6 addresses may come from global prefixes in some architectures; absence of NAT is not a firewall and does not replace firewalling.
- **Keep application authentication and TLS.** Successful IPv6 connectivity does not mean traffic is encrypted or authorized.
- **Never bake dynamic container IPs into images.** Use environment/Compose/DNS instead of hardcoding in Dockerfiles; manage pinned targets separately in release configuration.
- **Monitor IPv6 logs thoroughly.** Parsers, allowlists, and metrics must handle colons and bracketed IPv6 URLs rather than assuming dotted-decimal IPs.
- **Check egress** when containers hold credentials/secrets. Enabling IPv6 can open an alternate outbound path needing egress restrictions matching IPv4.
- **Protect the Docker Engine API.** Permissions to create networks and publish ports have wide security impact; never mount the Docker socket or run privileged containers just to tweak lab networking.

When an image built by BuildKit is pushed to a registry and deployed with Compose, IPv6 support **is not solely a property of the image**. An image can run in many places; networks, hosts, firewalls, and listening processes are configured at build/deploy/runtime within their proper scopes. Version-control network configuration alongside operational runbooks and verify after every change.

## 15. Capstone Exercise and Self-Assessment Questions

**Scenario:** a team runs a Java API and Redis in Docker Compose. IPv4 service-to-service works, yet an external IPv6 client cannot reach the API. The team enables `enable_ipv6: true`, sees an `fd...` address on the container, and declares victory. Upon re-checking, the API binds only `127.0.0.1` and the host lacks proper IPv6 port publishing rules. Redesign the verification steps and deployment plan.

### 15.1. Hands-On Tasks

| Step | Required evidence | Question to explain |
|---|---|---|
| 1 | Distinguish `A` and `AAAA` in DNS | Does a name having both records guarantee the server listens on both families? |
| 2 | Create `netlab-dual` and inspect IPAM | What do `--ipv6` and the two `--subnet` flags do? |
| 3 | Run `netlab-v4` and `netlab-v6` | Why does `0.0.0.0` differ from `::`? |
| 4 | Use Python `AF_INET` and `AF_INET6` from client | Why force the family during diagnostics? |
| 5 | Try IPv6 against an IPv4-bound server | Why does the container hold an IPv6 address yet still return `Connection refused`? |
| 6 | Inspect `fe80::` and `fd...` | How does link-local differ from ULA/global? |
| 7 | Inspect host published ports separately | Why does a server working inside the bridge not guarantee host IPv6 access? |
| 8 | Write dual-stack Compose and run `tester` | How do `enable_ipv6`/IPAM relate to service names? |
| 9 | Propose an IPv6 Internet access design | What routes, gateways, NAT, or global prefixes and firewalls are required? |
| 10 | Draft an image/service release checklist | Why must image, network, DNS, socket listener, and host policy be verified separately? |

### 15.2. Self-Check Questions

- **Does a network with `EnableIPv6=true` prove the app listens on IPv6?** No. The network provides addressing capability; the app socket must support `AF_INET6`.
- **Does binding `0.0.0.0` accept IPv6 connections?** No under IPv4 socket semantics; IPv6 requires an appropriate IPv6 listener.
- **Does binding `::` guarantee accepting IPv4?** No. It depends on `IPV6_V6ONLY` and the platform; for clarity, configure both families explicitly.
- **Why can two containers communicate without `-p`?** Sharing a user-defined Docker network provides internal reachability; `-p` publishes ports to the host.
- **If DNS returns `AAAA` yet IPv6 TCP fails, what is the next step?** Check the listener, `IPv6Address`/routes, firewall, and target port.
- **Does `fe80::` mean the container has IPv6 Internet access?** No. Link-local does not prove prefix assignment or Internet routing.
- **Are `fd...` ULA ranges routed directly on the Internet?** No. They require appropriate routing/translation if communicating outside internal scope.
- **Does editing only the Dockerfile enable IPv6 for a container?** No. Network/daemon/host settings are configured at deployment time, not solely in the Dockerfile.
- **Why does Compose have `enable_ipv6` yet an old container keeps using the old network?** Network structure changes must be applied through clean network/endpoint creation/recreation workflows.
- **If a host has public IPv6, should every container port be exposed?** No. Publish only necessary services, and enforce TLS, auth, and firewalls for both IPv4 and IPv6.

**Conclusion:** IPv4 or IPv6 connectivity in Docker works reliably only when **the network assigns addresses for the right family, DNS or target address is right, the application listens on the right socket/port, and routes/firewalls permit the traffic**. User-defined bridges and Compose can build dual-stack networks; Docker Engine and the host govern routing and publishing. Separating these layers helps you troubleshoot quickly, deploy safely, and avoid accidentally widening the attack surface when expanding systems from IPv4 to IPv6.
