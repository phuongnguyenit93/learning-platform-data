# Bridge Networks and Port Publishing in Container Network Security

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain how **network namespaces, virtual Ethernet (veth), Linux bridges, routing, and netfilter** work together to give a container its own network address and host connectivity.
2. Distinguish **default bridge**, **user-defined bridge**, internal DNS, container-to-container, container-to-host, and container-to-external traffic; identify actual isolation boundaries.
3. Explain the meaning of Docker **`-p`/`--publish`, `-P`/`--publish-all`, `EXPOSE`, Compose `ports`, and `expose`**; determine who can connect to the application.
4. Describe the packet path from client to **host IP:published port → container IP:target port**, the role of DNAT, conntrack, source NAT, and engine/mode exceptions.
5. Evaluate misconfigurations such as **host binds on `0.0.0.0`/`::`, IPv6, host firewalls, direct container-subnet routing, multi-network containers, rootless/desktop forwarding, host-network mode, and the Docker daemon socket**.
6. Design frontend/backend/database segmentation, publish only at the edge, and apply **network policies, host/cloud firewalls, reverse proxies, TLS, and application authorization** appropriately.
7. Build a **positive/negative test** matrix, perform read-only inspections, run a cleanable local Docker lab, and distinguish network port exposure from application/TLS errors.

## 1. The Problem: A Running Container Does Not Mean Only Authorized Users Can Access It

A development team runs a web app in a container using:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

The application responds at `http://localhost:8080`. The developer may assume only their laptop can reach it; however, on many Linux Docker Engine environments, **`-p 8080:80` publishes the port on host addresses according to the default bind configuration**, which can include the LAN interface or a public IP. When host routing and firewalls permit, others can access **host:8080**.

Why does this matter?

- Experimental APIs or admin pages not meant for the Internet can become exposed.
- A database/cache container accidentally gets a **published port** even though only the frontend needs it.
- The host firewall might not process Docker traffic through the exact filter chain the operator expects.
- A compromised container can connect to other containers on the same bridge if no appropriate blocking layer exists.
- IPv4 may be controlled while IPv6, bridge gateway mode, cloud NAT, port-forwarding, or another network mode opens an unexpected access path.
- Developers may mistake **`EXPOSE 80` for publishing**, or mistake **`ports:` as intended solely for inter-service communication**.

**Bridge networks and port publishing** are foundational for understanding the boundary between **the network inside the container, the host's network namespace, Docker networks, and external clients**.

Within the `SECURITY_NETWORK_SECURITY` module, this topic builds on **segmentation, firewalls, IDS/IPS, TLS, DNS, VPNs, cloud network security, and threat modeling**.

> **Principle:** **Publish only ports that external users or gateways outside the host must reach.** Service-to-service connections on the same network do not require port publishing; "being published" does not automatically provide authentication, authorization, or TLS.

### 1.1. Easily Confused Terms

| Concept | Actual Definition | Does Not Mean |
|---|---|---|
| **Container port** | Port an application listens on inside the container's network namespace | Port automatically opened on the host |
| **Published/host port** | Entry point on the host mapped/forwarded to a container | Port protected by ACLs or app auth |
| **Docker bridge network** | Virtual L2 network connecting container interfaces, typically with a host gateway | Automatic VLAN/microsegmentation |
| **Default Docker `bridge`** | Docker Engine's default bridge-type network | User-defined bridge with identical DNS/service features |
| **User-defined bridge** | User-created bridge aiding service grouping and name-based discovery | A firewall blocking every container on the same bridge |
| **Dockerfile `EXPOSE`** | Metadata describing expected application ports | Immediately opening a host port |
| **Compose `expose`** | Declares internal service ports in Compose metadata | Policy blocking all remaining ports |
| **Compose `ports`** | Declares host-to-container port mappings | Accessible only to services on the same network |
| **`-P` / `--publish-all`** | Publishes all exposed ports to dynamically chosen host ports | Automatically keeping those ports private |
| **`127.0.0.1` port binding** | Requests host-side binding on IPv4 loopback | User authentication mechanism |
| **Docker daemon API socket** | Control interface with privileges to manage containers/networks | An ordinary application port |
| **Host network mode** | Container shares the host's network namespace on supported platforms | Standard bridge + `-p` behavior |

## 2. First Distinguish Host, Container, and Namespace

### 2.1. Network Namespaces Create Separate Network Views

On Linux, a **network namespace** can have:

- Its own list of network interfaces and addresses.
- Its own routing table.
- Its own loopback interface.
- Its own listening sockets and transport tables.
- Certain netfilter objects/network settings depending on privileges/kernel.

An application in a container listening on `0.0.0.0:8080` means **all IPv4 interfaces inside that container's network namespace**—not that it automatically binds `0.0.0.0:8080` in the host namespace.

**`127.0.0.1` inside a container differs from `127.0.0.1` on the host** in bridge network mode. A service inside a container bound solely to `127.0.0.1` may not receive traffic DNATed to the container's bridge IP.

### 2.2. Veth and Linux Bridge

When creating a container with bridge networking on a Linux Engine, the runtime may create a **veth** interface pair:

```text
Container network namespace                   Host network namespace
+------------------------------+             +---------------------------+
| lo: 127.0.0.1                |             | Host LAN interface        |
| eth0: 172.28.0.2/16         |             | Docker bridge gateway     |
|      |                       |             |       |                   |
|    veth endpoint             |<-- veth --> | veth peer                 |
+------------------------------+             |       |                   |
                                             |    Linux bridge           |
+------------------------------+             |       |                   |
| Container B                  |<-- veth --> | veth peer                 |
| eth0: 172.28.0.3/16         |             +---------------------------+
+------------------------------+
```

Addresses are illustrative; Docker automatically allocates subnets/gateways or uses specified configurations. Do not assume every host has `docker0` with the same CIDR; user-defined bridges usually have distinct interfaces, and Docker Desktop runs inside a VM.

### 2.3. Linux Bridge and Path to the Gateway

Conceptually:

- If two containers are on the same bridge and network policy permits, frames can traverse the bridge without going out to the Internet.
- A container connecting to a destination outside its subnet routes through its configured gateway/interface.
- Docker Engine may install **NAT/firewall rules** and use kernel conntrack for traffic entering/leaving a bridge in default mode.
- Host/cloud routing and policies determine whether traffic can continue upstream.
- The application must still listen on the appropriate IP/port and enforce its own application authorization.

**A bridge is not an automatic "trust boundary between all containers on the same bridge."** Containers A and B on the same bridge can communicate directly using container IPs and listening ports, even without published ports.

### 2.4. Layers to Inspect

```mermaid
flowchart LR
    C["External client"] --> H["Host NIC / cloud public IP"]
    H --> F["Host firewall / netfilter"]
    F --> P["Publish / DNAT mapping"]
    P --> B["Linux bridge"]
    B --> V["Container veth / eth0"]
    V --> S["Application listening port"]
    X["Same-bridge container"] --> B
    S --> A["TLS / application auth"]
```

The diagram illustrates a typical Linux Engine path. Netfilter hook ordering, NAT, userland proxies, and Docker Desktop/rootless setups may **differ from the diagram**, so do not use a diagram as proof that actual packets traversed the intended firewall rule.

## 3. Default Bridge vs User-Defined Bridge

### 3.1. Default Bridge

Docker Engine typically provides a network named `bridge`. If you run a container without specifying a network, it usually attaches to the default bridge.

Notable characteristics:

- Legacy service-discovery mechanisms on the default bridge differ from user-defined bridges.
- Do not expect **automatic container-name resolution via Docker embedded DNS** on the default bridge to behave identically to a user-defined bridge.
- Containers on the default bridge can see one another by IP when inter-container communication mode and related policies permit.
- Using the default bridge for many unrelated applications easily creates overly broad communication scope.

For modern designs, **user-defined bridges** make boundaries and internal DNS far easier to structure.

### 3.2. User-Defined Bridge

Create an application-owned bridge:

```bash
# Illustrative command in an authorized Docker lab environment:
docker network create --driver bridge lab_front
```

When multiple containers share `lab_front`, they can use service names/aliases to communicate on that network where supported by the runtime. On Docker Engine user-defined bridges, Docker provides **embedded DNS**, typically via the `127.0.0.11` resolver inside the container's network namespace.

Benefits:

- Groups containers by application instead of putting all projects on one shared bridge.
- Name-based service discovery within the network.
- Containers can be connected/disconnected dynamically across their lifecycle.
- Supports custom network, bridge, and driver configuration options as needed.

**However, a user-defined bridge does not block traffic between containers on that same network by default.** When microsegmentation is needed, separate networks or apply application controls, firewall/eBPF policies, or an appropriate orchestration platform.

### 3.3. Three-Tier Organization Example

```text
Internet -> host published 443 -> FRONTEND
                                  |
                             network_front
                                  |
                             APPLICATION
                                  |
                             network_data
                                  |
                               DATABASE
```

A typical topology might be:

- `frontend` resides only on `network_front` and has a published port.
- `application` sits on **two networks**, `network_front` and `network_data`, acting as an intermediary service.
- `database` resides only on `network_data` and is **not published** to the host.
- Host/Internet cannot route directly to the DB per design policy; no DB port mapping exists.
- The database must still require proper credentials/TLS; a compromised app can abuse whatever privileges it holds.

**A multi-network container is a bridge between security zones**, and a compromised application could issue requests into any network it is attached to. Do not assume "splitting into two bridges" suffices if the intermediary container has broad privileges or routes.

### 3.4. `internal: true` and Egress Scope

Docker supports creating networks with the **internal** attribute in applicable modes to restrict external connectivity from that network per driver mechanics.

```yaml
networks:
  data:
    driver: bridge
    internal: true
```

Keep in mind:

- `internal` is neither an authentication tool nor a block preventing containers on the same network from talking to one another.
- A **multi-homed** container attached to another network with egress can still exit via that interface.
- Host/kernel routing/firewalls, platforms/versions, or driver modes have behaviors that require verification.
- Do not assume an internal network blocks every path to metadata services, the host daemon, link-local addresses, or the control plane.

Use **deny tests and route inspection**, rather than merely reading a flag in Compose.

## 4. Port Publishing Mechanics: Two Ports, Two Addresses

### 4.1. Common Syntax

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]

Examples:
-p 8080:80
-p 127.0.0.1:8080:80
-p 192.0.2.10:8080:80
-p 127.0.0.1:5353:53/udp
```

This is a general syntax representation; IPv6 literals use **square brackets** and product-specific IP-family settings—do not copy IPv4 examples verbatim for IPv6 addresses.

Meaning:

- `HOST_IP`: host interface address to publish the port on (when specified).
- `HOST_PORT`: port clients connect to on the host.
- `CONTAINER_PORT`: destination port inside the container's network namespace.
- `PROTOCOL`: `tcp` or `udp`; if omitted, defaults to TCP in the Docker CLI.

**Host port and container port do not have to match.** For example, host `8080` can forward to container `80`.

### 4.2. When `HOST_IP` Is Omitted

```bash
docker run --rm -d --name web-lab -p 8080:80 nginx:alpine
```

In many default Linux Engine environments, Docker publishes on **all applicable host addresses** (commonly IPv4 `0.0.0.0` and potentially IPv6 `::` depending on daemon/network/proxy settings). Thus:

- `localhost:8080` may work.
- `host-LAN-IP:8080` may also work.
- `host-public-IP:8080` may work if upstream routing and cloud firewalls/security groups allow it.
- Behavior may differ on Docker Desktop, rootless Docker, custom host-binding options, or network gateway modes.

**Do not conclude "only `localhost` is open" simply because testing `localhost` succeeded.**

### 4.3. Publishing Only on Loopback

```bash
# Lab: request IPv4 loopback-only host-side binding.
docker run --rm -d --name web-local \
  -p 127.0.0.1:8080:80 nginx:alpine
```

In an appropriate Linux Docker Engine environment, this host bind setting restricts normal inbound paths to host IPv4 loopback. However:

- This is **not** application authorization or TLS protection.
- Local processes or a local reverse proxy can still call the endpoint.
- Older Docker versions or special direct-routing configurations can have exceptions; keep the engine updated and **test reachability from unauthorized sources**.
- The container IP may still be reachable directly by same-bridge containers or routed/authorized sources.
- If the app has an IPv6 port or another listener, check them separately.
- A port-forward, SSH tunnel, or public reverse proxy could intentionally expose a `localhost` service externally.

### 4.4. When `HOST_IP` Is a Non-Loopback Address

```text
-p 192.0.2.10:8443:443
```

Docker attempts to configure the host-side published port on the selected address. Depending on Linux routing and gateway mode, **packet paths can involve other interfaces** rather than solely the displayed destination address. Never treat a bind address as an **authentication source** or a substitute for host/cloud firewalls.

Multi-NIC systems must inspect **routing, IP forwarding, host firewalls, NAT, and address-family behavior**.

## 5. Dockerfile `EXPOSE`, CLI Publish, and Compose `expose`/`ports`

### 5.1. `EXPOSE` Is Metadata Only

Example Dockerfile:

```dockerfile
FROM python:3.12-alpine
WORKDIR /srv
EXPOSE 8080/tcp
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

`EXPOSE 8080/tcp` **does not open a host port at build time or by default when the container runs**. It documents the port the application is expected to use.

If run with:

```bash
docker run --rm --network lab_front IMAGE_NAME
```

No host publishing happens merely because the Dockerfile contains `EXPOSE`. Containers on the same network can still call `container IP:8080` if the app listens and policies permit.

### 5.2. `-p` and `-P`

| Option | Purpose | Caveats |
|---|---|---|
| `-p 8080:80` | Publishes a specific host port to a container port | Default host address may be all interfaces |
| `-p 127.0.0.1:8080:80` | Publishes restricted to the host loopback IP | Does not block local processes or exceptional routing paths |
| `-p 5353:53/udp` | Publishes UDP | Does not publish TCP/53 |
| `-p 8080:80/tcp -p 8080:80/udp` | Same host port number for two different transports | TCP and UDP are separate protocols |
| `-P` / `--publish-all` | Automatically picks host ports for exposed ports | Can open unintended ports if multiple ports are `EXPOSE`d |
| No publish flags | Creates no default host port mapping | Does not mean the container is isolated from all networks |

`-P` is especially easy to misunderstand: it does not "enable protection," it **publishes all `EXPOSE`-declared ports** to dynamically selected host ports. Inspect `docker port` and actual binding configuration.

### 5.3. Compose `ports` vs `expose`

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - front

  app:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    expose:
      - "8080"
    networks:
      - front
      - data

networks:
  front:
    driver: bridge
  data:
    driver: bridge
    internal: true
```

In this example:

1. `web` has a **host publish** on IPv4 loopback `127.0.0.1:8080` → container port 80.
2. `app` has **no host publish**; `expose` documents an internal port and creates no blocking rule.
3. `web` and `app` share network `front` and can communicate per network policy and listeners.
4. Because `app` also joins `data`, it can communicate with workloads on that network; **do not assume it is automatically blocked from egress via `front`**.
5. If `app` listens on a port other than 8080, same-network containers can still connect to it absent a blocking policy; `expose` is not a firewall.
6. For `web` to actually proxy to `app`, **a separate Nginx upstream configuration** is needed; this Compose file only illustrates network structure and does not create a reverse proxy.

**Do not assume "no `ports` means the host cannot reach the container at all."** The host may have direct routing to the bridge IP; administrators/the daemon can also access it via other mechanisms.

### 5.4. Specify the Protocol

A DNS service may use **both UDP/53 and TCP/53**. Publishing `53:53/udp` does not open TCP/53; publishing `53:53/tcp` does not open UDP/53.

Ports used by different protocols have distinct **state and timeout** characteristics. Broadly exposing UDP can enlarge the attack surface and requires scoping to actual need, upper-layer authentication, and appropriate DDoS controls.

## 6. Packet Path of a Published Port on Linux Engine

### 6.1. Typical Path with DNAT

Suppose a container has IP `172.28.0.5`, the app listens on TCP/80, and the host uses `192.0.2.10:8080`:

```text
Remote client 198.51.100.22:53000
          |
          v
Host NIC 192.0.2.10:8080
          |
    Netfilter DNAT / Docker publish
          |
          v
Container IP 172.28.0.5:80
          |
     Container process HTTP listener
```

At the publish point, Docker Engine in **bridge NAT mode** may configure netfilter to **translate the destination address/port** (DNAT) before forwarding traffic through veth/bridge. Conntrack records the mapping so packets belonging to the flow and return traffic are handled accordingly.

Actual behavior may involve a **userland proxy** and vary between remote vs host-local requests, Docker Engine/kernel versions, firewall backend (iptables or nftables), gateway mode, and virtualization platform.

### 6.2. DNAT, SNAT, and MASQUERADE

| Mechanism | What Does It Modify? | Conceptual Example |
|---|---|---|
| **DNAT** | **Destination** address/port of a packet | Host `:8080` → container `:80` |
| **SNAT** | **Source** address/port of a packet | Rewrites source on container egress or hairpin path |
| **MASQUERADE** | Form of source NAT commonly used when outbound IP depends on interface | Container accessing Internet via host |
| **Conntrack** | Tracks flow mappings/state so return packets are translated back | Server replying to an external client |
| **Bridge forwarding** | Forwards frames between bridge ports/veths | Container A to B on the same bridge |

**Port mapping is not a single "open firewall" command.** It can involve packet redirection alongside various filter and NAT rules.

### 6.3. Container Calling the Internet

```text
Container 172.28.0.5:51000
  -> bridge gateway
  -> host routing + configured source NAT
  -> external server 203.0.113.20:443
```

In bridge NAT mode, external peers typically see the **host/NAT address** rather than the container's private IP. That does **not** automatically allow new inbound connections from the Internet to the container.

However, **direct routing/gateway mode** paths can follow different rules. Never assume all bridge networks always perform NAT and cannot be reached directly from outside the host.

### 6.4. Hairpinning and Container-to-Host Published Ports

A container may attempt to call the **host published port** of another container or itself. Depending on NAT hairpinning, routing, proxies, and host gateway addresses, results may differ from direct container-to-container paths.

For instance, a client on a bridge calling `host-gateway:8080` may show a different source IP to the server than when calling `app:80` directly. Never use one call pattern as proof that **every network path shares the same policy**.

## 7. Host Firewalls, Docker-Managed Rules, and Common Pitfalls

### 7.1. Why Can a Port Appear Open Even After Blocking It in UFW?

On Linux Engine in common iptables setups, traffic destined for a **published port** can be DNATed and traverse the **FORWARD** path rather than passing only through the host's **INPUT** chain.

Consequently, a UFW/firewalld policy inspected only at what the operator assumes is host INPUT may **fail to block Docker traffic as expected**. Combining Docker-managed firewalls with OS firewalls must be designed around the **active Docker networking backend**.

**Do not claim every Docker version bypasses UFW:** actual behavior depends on Docker Engine, nftables/iptables backend, OS, rule ordering, direct routing, and firewalld integration. Accurate conclusions require examining **packet paths and running real tests**.

### 7.2. Docker-Managed iptables Chains

On Linux Engine hosts using the **iptables backend**, Docker may create chains for NAT and filtering, such as `DOCKER` and **`DOCKER-USER`**.

In principle:

- Docker-managed rules allow port publishing and container networking to function.
- `DOCKER-USER` is a hook where operators can apply **appropriate filter policies** to forwarded traffic under the iptables backend model.
- Once a packet undergoes DNAT, the destination IP/port seen in certain chains may already be the **container IP/port**, not the host-published IP/port.
- Matching the original destination address/port of a connection may require **conntrack original-destination matching**, though performance impact and backend syntax must be verified.
- Do not insert arbitrary rules into Docker-owned chains where the engine may overwrite or modify them during operation.

### 7.3. Do Not Blindly Apply `DOCKER-USER` to nftables/Rootless/Desktop

Docker Engine supports **different firewall backends** across versions; an nftables backend does not automatically use `DOCKER-USER` like the iptables model. Rootless Docker and Docker Desktop also have distinct forwarding layers.

Before writing policies:

1. Identify the Docker Engine version and platform.
2. Identify the active firewall backend and who manages rules.
3. Understand remote, host-local, bridge-to-bridge, and IPv4/IPv6 packet paths.
4. Place rules in the **proper hook/chain with appropriate priority**.
5. Test **both legitimate traffic and prohibited traffic**.
6. Re-verify after Docker restarts, host reboots, firewall reloads, and failovers.
7. Never disable Docker firewall rules as an "easy fix" without understanding the impact on port publishing and routing.

### 7.4. Port Publishing and Cloud Security Groups

If a Docker host runs in the cloud:

```text
Internet
  -> Cloud SG/NSG/firewall + route
  -> VM host NIC :8080
  -> Docker port publish / NAT
  -> Container :80
```

Both layers matter:

- A **cloud SG blocking port 8080** can stop Internet traffic from reaching the host on 8080 if all paths traverse that layer.
- **Docker publishing on the host** does not open a port in the cloud SG.
- Conversely, a **cloud SG allowing 8080** does not guarantee the container is running or the port is published.
- LBs, IPv6, private links, VPNs, NAT, public IPs, or secondary NICs may create alternate paths.
- Cloud firewalls do not replace separating bridge networks, securing the host socket, or app auth.

### 7.5. Understanding the True Security Boundary

A **host firewall** must complement:

- Least privilege in the host OS and processes.
- Docker daemon/socket RBAC or container administration controls.
- Network segmentation across container networks.
- Cloud SG/NSGs and external routes.
- Application-side TLS/mTLS, authentication, and authorization.
- Monitoring/flow logging and controlled IaC configuration.

A single host firewall rule is insufficient when a container is deployed with `--network host`, when the data path traverses Desktop VM forwarding, or when a cloud LB routes via another interface.

## 8. Application Bind Address vs Host Bind Address

### 8.1. A Frequent Scenario

The app inside the container binds only to loopback:

```bash
# Run inside the container's network namespace:
python -m http.server 8080 --bind 127.0.0.1
```

Host publishes:

```text
-p 127.0.0.1:9000:8080
```

Even with the mapping, packets are forwarded to the **container's bridge IP:8080**, whereas the process listens only on `127.0.0.1:8080` **inside the container**. The typical outcome is **connection failure** to the process via the container interface.

To receive traffic over the container interface, the process must listen on the **container network IP** or wildcard `0.0.0.0` (or appropriate IPv6 address).

### 8.2. Binding Wildcard Inside a Container Does Not Automatically Expose It to the Internet

When an app listens on `0.0.0.0` inside a container:

- It accepts traffic targeting IPv4 interfaces in that namespace.
- If the host **does not publish** the port and no appropriate direct route/network access exists, the Internet does not gain access just because the app binds the wildcard address.
- Other containers on the same bridge can still reach `container IP:port`.
- The host can call the container IP directly when routes permit.
- A public publish rule can open an external path to the app; app policy must still protect it.

**Do not enforce a blanket rule to "always bind `localhost` inside containers for safety"** if the app must accept traffic from another reverse-proxy container; doing so breaks connectivity without creating the intended security boundary.

## 9. IPv4 and IPv6 in Bridge Publishing

### 9.1. `0.0.0.0` and `::` Are Not the Same Address Family

- `0.0.0.0`: IPv4 wildcard.
- `127.0.0.1`: IPv4 loopback.
- `::`: IPv6 wildcard.
- `::1`: IPv6 loopback.

When publishing without a host IP, Docker Engine/platforms may configure **IPv4 and/or IPv6 listeners/forwarding** depending on network settings, daemon options, and the userland proxy.

**Do not check only `ss -lnt4` and conclude there is no IPv6 exposure.** Check address families, routers/firewalls, container network IPv6 settings, and authorized external probing.

### 9.2. Docker Bridge IPv6 and Gateway Modes

Linux Engine supports **IPv6 bridge** configurations and, depending on version/options, **gateway modes** affecting NAT and direct routing. Key concepts:

- **NAT gateway mode:** may perform address/port translation with stateful return paths.
- **Routed mode:** the container prefix can be directly routed from upstream when paths and policies permit; host-port mappings may carry **different semantics** than in NAT mode.
- **Isolated/internal mode:** aims to reduce external ingress/egress per network driver, without replacing full security policy.
- **Direct routing:** sources outside the host with routes to the container subnet may take paths **not traversing host published-port mappings** as operators expect.

Do not apply a single `-p HOST:CONTAINER` mental model to every gateway mode. Read network parameters and verify **which addresses and ports are actually reachable**, including container IPs directly.

### 9.3. Scenarios to Test

| Scenario | Question to Answer |
|---|---|
| Host has public IPv4 and IPv6 | Does publishing open both address families? |
| Bound only to IPv4 `127.0.0.1` | Is there another IPv6 listener or proxy forwarding traffic? |
| Docker bridge has IPv6 | Do containers receive global/ULA addresses and direct routes? |
| Docker Desktop running a VM | Does host OS forwarding match native Linux Engine? |
| Routed gateway mode | Can clients bypass host port mapping to hit the container IP? |
| Host firewalld/UFW rules | Do rules cover both IPv4/IPv6 and the right netfilter hooks? |
| DNS A/AAAA | Do users hit a different frontend over IPv6? |
| SNI/HTTP Host | Does a TLS virtual host misroute to an admin port? |

**Defensive goals do not always mean "disable IPv6,"** but rather **designing parallel policies**. Blanket-denying ICMPv6 can break Path MTU Discovery or Neighbor Discovery in IPv6-enabled environments.

## 10. Rootless Docker, Docker Desktop, and Other Network Drivers

### 10.1. Rootless Docker

**Rootless mode** lowers privileges of the daemon and container processes compared to rootful Docker, but does not eliminate network attack surface.

Port forwarding may use **userspace networking/port forwarders** instead of traversing the rootful Linux Engine netfilter path. Consequences:

- Host-side binds, source-IP preservation, and port-forwarding behavior must be checked per tool/version.
- A rule placed only in rootful iptables' `DOCKER-USER` may **not apply** to the rootless data path.
- Low-numbered ports and binding privileges may be constrained by OS rules.
- Container-to-container segmentation, app auth, and Docker API access controls remain essential.

### 10.2. Docker Desktop

Docker Desktop on macOS/Windows typically runs Linux containers inside a **VM/virtualized environment** and provides host-to-VM port forwarding.

Therefore:

- `docker0` and bridge interfaces may **not appear on the host OS** as they do on Linux Engine.
- The host OS firewall and forwarding software participate in the path.
- Reaching a container IP directly from the host OS may not work as on Linux Engine.
- A published port may be forwarded from the host into the VM and then to the container.
- Inspect firewalls on **both the host OS and the VM environment** rather than inferring behavior from host Linux `iptables` commands outside the VM.

### 10.3. Host, none, macvlan, ipvlan, overlay

| Network Driver/Mode | Difference from Bridge | Security Guidance |
|---|---|---|
| **`bridge`** | Container has virtual interface/bridge; publishing uses gateway behavior | Design host mappings and container networks carefully |
| **`host`** | On supported platforms, container shares the host network namespace | App listeners can bind host ports directly; `-p` usually does not apply like bridge |
| **`none`** | No normal network attached (beyond loopback) | For network-less workloads; still review mounts/daemon access |
| **`macvlan`** | Container has an L2 identity on the physical/virtual network | Protect at LAN/VLAN/firewall layers rather than relying on host publish |
| **`ipvlan`** | Integrates container traffic into L2/L3 host networking per mode | Analyze addressing/routing and upstream ACLs |
| **`overlay`** | Connects containers across multiple hosts via overlay network | Network encryption/segmentation depends on driver/orchestrator |
| **Kubernetes CNI** | Pod networking per plugin/policy | Do not equate Docker bridge `-p` with Service/Ingress |

**Do not apply a single security-group or port-publishing rule across all network modes.** Whenever switching modes for performance or to "fix networking," re-evaluate trust boundaries and policies.

## 11. Segmentation Model for Frontend, Application, and Database

### 11.1. Connectivity Should Be Driven by Business Need

Suppose an order-processing system consists of:

- `edge`: reverse proxy accepting public HTTPS.
- `api`: business application, accepting requests only from edge.
- `db`: database, accepting connections only from API.
- `metrics`: collector, reading observability endpoints only.
- `admin`: operators, connecting via VPN/ZTNA and bastion.

Diagram:

```mermaid
flowchart LR
    I["Internet"] --> H["Host published HTTPS :443"]
    H --> E["edge container"]
    E --> F["network_front"]
    F --> A["api container"]
    A --> D["network_data"]
    D --> DB["database container"]
    M["Managed admin"] --> B["VPN/ZTNA + bastion"]
    B --> C["Approved control interface"]
    O["Monitoring"] --> S["Private metrics"]
    I -. "Not published / denied" .-> DB
```

**Only `edge` needs a published port.** `api` and `db` can communicate using service names on a dedicated network without any host port mapping for the DB.

### 11.2. Expected Policy Matrix

| Source | Destination | Port | Outcome |
|---|---|---|---|
| Internet | Host public HTTPS → edge | TCP/443 | Allow via edge + TLS/app policy |
| Internet | Host port 5432 → DB | TCP/5432 | Deny / not published |
| Internet | Host admin diagnostics | TCP/9901/other | Deny |
| edge | api via `network_front` | TCP/8080 | Allow per application |
| edge | db directly via `network_data` | TCP/5432 | No network attachment by design |
| api | db via `network_data` | TCP/5432 | Allow with app DB credentials |
| db | edge initiating new connection | Any | No route / no shared network by design |
| monitoring | metrics endpoint | TCP/9100 | Allow on private monitoring path |
| arbitrary container on front | api | TCP/8080 | Reachable unless additional policy restricts |
| arbitrary container outside front | api bridge IP | TCP/8080 | Deny per intended routing/network isolation |
| admin via bastion | approved control plane | Per policy | Allow JIT/MFA |
| guest/BYOD | DB/management | Any | Deny |

**The "arbitrary container on front" row is an important warning:** a bridge network is not a per-service firewall. If untrusted workloads share `front`, **further network separation or identity/process-based policies** are required.

### 11.3. Multi-Network API as a Bridge

`api` sits on both `front` and `data` and has two interfaces. Even though `edge` is not attached to `data`, a compromised API can still reach the DB because that capability was granted to the API.

Defense in depth:

- Run the API container unprivileged if unnecessary; restrict mounts and capabilities.
- Use dedicated DB passwords/roles and TLS/mTLS where needed.
- Provision only required secrets; never mount the Docker daemon socket.
- Never add routing/forwarding between the two container networks just for easy debugging.
- Monitor anomalous connections from the API to databases, metadata endpoints, or the Internet.
- Further separate backends with different trust levels or owners.

## 12. Common Risks When Publishing Ports

### 12.1. Exposing Admin/Database/Cache Services

Products such as databases, caches, dashboards, and debug UIs are often **not designed for direct Internet exposure by default**. One Compose line:

```yaml
ports:
  - "5432:5432"
```

can make the DB reachable on host interfaces under default binding if routing and other layers allow. When developers only need access via `docker compose exec`, VPN, or local tooling, avoid creating a public host port.

If publishing is genuinely needed for development, use **loopback binding, authentication, secret handling, and cloud/host firewalls**, and test external reachability. In production, prefer private service networks, bastions, or appropriate managed database endpoints.

### 12.2. Docker API Socket and Host Privileges

A container mounting `/var/run/docker.sock` (or accessing the Docker daemon API) can gain highly sensitive **capabilities to control containers, networks/volumes, mounts, and host resources**.

Never equate the Docker socket with an ordinary application port:

- Never publish an unprotected Docker daemon TCP API to the Internet.
- Restrict rootful daemon access; enforce identity/TLS and authorization if a vetted remote API is used.
- Never let a public-facing web app mount the Docker socket just to "self-deploy."
- Use a narrowly scoped broker/CI/controller with auditing and separation of duties.

**An application that only needs to read Docker metrics should never hold full daemon control.**

### 12.3. Same-Bridge Containers Are Not Multi-Tenant Isolation

If independent projects share a common `bridge`, a compromised container can connect to other containers' IPs/ports on that network when policy allows. `EXPOSE`/`expose` does not act as an ACL.

Design **a network per application/trust zone**, apply least privilege, enforce network ACLs/policies where supported, and restrict permissions to run `docker network connect` or call the daemon API.

### 12.4. Public IPs and Bypass Routes via IPv6

Omitting `-p` for a DB does not guarantee the DB is internal-only if:

- The container has a **directly routed global IPv6** address under the gateway mode/network driver.
- The container uses `host`, `macvlan`, or `ipvlan`.
- Another LB, proxy, SSH tunnel, or port-forward reaches the container.
- The Docker daemon socket or orchestration API permits creating arbitrary network paths.
- The host has DNAT/manual routing rules created by another tool.
- Multiple container networks or external routes alter reachability.

Verify **network mode, attached interfaces, routes, and every forwarded listener** against the live topology.

### 12.5. Using `-P` on Images with Many Exposed Ports

An image declaring multiple `EXPOSE` entries (such as web, debug, and admin) run with `-P` can cause **all of them to be published simultaneously**.

Therefore:

- Run `docker port CONTAINER` after deployment.
- Reconcile published ports against an inventory.
- Prefer `-p` with explicit host IP, host port, and target container port.
- Separate admin/debug endpoints from the frontend.
- Never assume random high host ports are hard to guess as an authentication control.

## 13. Threat Modeling: Where Can Boundaries Fail?

| Situation | Risk Scenario | Primary Defense |
|---|---|---|
| Default publish on all interfaces | Dev web/API exposed on LAN/Internet | Explicit loopback bind or edge-only publish |
| Public DB port mapping | DB/cache exposed to external sources | Do not publish; private network and DB auth |
| Host firewall wrong hook | INPUT rule fails to block forwarded Docker packets | Understand netfilter backend, place policy in right hook, test |
| Direct-routed container prefix | Client bypasses published host port | Review host/upstream routing & firewall and gateway mode |
| Overlooked IPv6 | `::` or container IPv6 expands reachability | Dual-stack testing and policy parity |
| Shared bridge across projects | Container-to-container lateral movement | Separate networks, workload policy, app auth |
| Multi-network app compromise | API acts as pivot to DB | Least privilege, DB auth, runtime hardening |
| Docker socket exposed | Remote/compromised app controls host containers | Do not mount/expose daemon; strong IAM/audit |
| Host-network container | Listener opens directly on host address | Do not treat `-p` as a boundary; verify mode |
| Rootless/Desktop forwarder | Traffic path differs from Linux iptables | Inspect platform-specific forwarding/firewall |
| Reverse proxy misrouting | Public Host/path/SNI hits private admin/backend | Route allowlist, app auth, default deny |
| Credentials in logs | Secrets/DB passwords leaked via diagnostics | Secret store, redaction, RBAC |
| Unsafe debug port | JMX/metrics/IDE service accessed | Do not publish or enforce private authentication |
| Compromised edge | Frontend reaches out-of-scope app/API | Segmentation, app authorization, monitoring |
| Overly permissive cloud SG | Host published port reachable from Internet | Layered SG + host policy + edge |
| Unreviewed Docker restart | Firewall port behavior shifts | Desired-state IaC, canary, and regression tests |
| Image update adds `EXPOSE` | `-P` publishes extra ports | Explicit ports, image policy review |
| Overly broad health probe | Debug/status details exposed externally | Minimal read-only health and private monitoring |

**Never conclude from a network diagram alone that a system has been exploited.** Threat modeling identifies **reachable paths and impact**; technical evidence is then required to classify exposure vs compromise.

## 14. Do Not Equate Port Publishing with Service Authentication

### 14.1. A Reachable Port Does Not Mean Authorized

Suppose `host:8443` is published to an API container. A successful TCP handshake proves only that the network path and listener accept basic connections. The API still requires:

- TLS server certificate and hostname verification.
- User/workload authentication (OIDC, mTLS, session, or appropriate API token).
- Authorization by route, resource, and action.
- Rate limiting, input validation, and auditing.
- Resource-level access/secret least privilege.
- WAF/IDS/IPS where applicable.

**Docker `-p` does not provide HTTPS**, enforce RBAC, or protect admin APIs. Host binding only defines the network entry point.

### 14.2. A Reverse Proxy Is a Better Boundary Than Multiple Individual Publishes

Instead of:

```text
Host :8080 -> frontend
Host :8081 -> api
Host :5432 -> db
Host :9000 -> admin
```

A stronger design is typically:

```text
Host :443 -> TLS reverse proxy
             |- /app -> app service on bridge
             |- /api -> API with dedicated auth and policy
             \- admin: not routed publicly
DB: internal network_data only, unpublished
Metrics: dedicated endpoint for private collector
```

Users see only the **approved entry point**; backends are not published directly. Still, the reverse proxy must properly enforce `Host`/`:authority`, SNI, headers, TLS, and API auth, and avoid providing a default route to admin endpoints.

## 15. Observing What Is Currently Published

### 15.1. Read-Only Docker Commands

In a Docker Engine environment **that you are authorized to manage**:

```bash
# List containers and Docker-published port mappings.
docker ps --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"

# View port mappings for a container.
docker port web-lab

# View network details; output may contain IPs/metadata.
docker network inspect lab_front

# View network mode and port bindings (without reading secrets).
docker inspect --format='{{.HostConfig.NetworkMode}} {{json .HostConfig.PortBindings}}' web-lab

# On a Linux lab host: observe listening TCP/UDP sockets.
ss -lnt
ss -lnu
```

These commands are for **inventory** and require neither network scanning nor firewall changes. `docker inspect` output may contain sensitive metadata; do not share raw output publicly.

### 15.2. Reading `docker ps` Correctly

Example:

```text
CONTAINER  PORTS
web       127.0.0.1:8080->80/tcp
api       8080/tcp
db        5432/tcp
```

Meaning:

- `web` has a host published port on IPv4 loopback.
- `api` and `db` display container ports only, **with no host mapping shown in the example**.
- The absence of `-p` does not mean other containers on the same network cannot call `api:8080` or `db:5432`.
- Docker's port list can show multiple host address families/mappings; read **every line**, not just the first.

### 15.3. Non-Destructive Firewall and Route Inspection

On an authorized Linux host, depending on the active backend:

```bash
# Read-only; requires appropriate viewing privileges.
ip route
ip -6 route

# iptables backend if present; do not modify rules.
sudo iptables -S
sudo iptables -t nat -S

# nftables backend if present; do not modify rules.
sudo nft list ruleset
```

**Never flush/disable Docker netfilter rules or toggle `ip_forward` carelessly** just to "check whether NAT works." Host firewall policies must be tested with proper authorization and change control.

### 15.4. Additional Information Sources

- Cloud SG/NSG and public IP inventory of the VM host.
- Compose/Kubernetes manifests or deployment templates.
- Linux listening sockets, bridge interfaces, and network namespaces.
- Reverse proxy listener/Host/SNI/route configurations.
- Flow logs, firewall counters, application access logs.
- Monitoring or IaC drift alerts.
- Audited SSH tunnels/port forwards and host management gateways.

**Configuration inventory reflects intent**, not final evidence that a port is actually reachable or unreachable from the Internet.

## 16. Controlled Lab: Creating a Bridge and Publishing to `localhost`

This lab is intended solely for a **machine/VM/container host you own or are authorized to operate**, never production. `docker run` commands may pull images from a registry if not cached locally; in environments without Internet access, use pre-approved internal images.

### 16.1. Objectives and Prerequisites

Objectives:

- Create a dedicated user-defined bridge.
- Run a web container with no published port.
- Confirm another container **on the same bridge** can reach the web container by name.
- Run a second container publishing its port only on **host IPv4 loopback**.
- Compare **container-to-container** paths with **host-to-container** paths.
- Clean up only lab resources without deleting anything from other environments.

Prerequisites:

- Docker Engine/CLI and granted Docker permissions.
- The names `lab_bridge_ns`, `web_private_lab`, and `web_local_lab` are not already in use.
- Host port `18080` is free and not published by another tool.
- Images `nginx:alpine` and `python:3.12-alpine` are approved in the lab environment.
- All tests target only **loopback or container endpoints you created**.

### 16.2. Step A — Create the Network

```bash
docker network create --driver bridge lab_bridge_ns

# Inspect the network you created without manually altering the firewall.
docker network inspect lab_bridge_ns
```

Observe the network driver, Docker-assigned subnet/gateway, container list, and options; do not treat that subnet as a standard CIDR for every host.

### 16.3. Step B — Run a Web Container Without Publishing a Host Port

```bash
docker run -d --name web_private_lab \
  --network lab_bridge_ns \
  nginx:alpine

# The Ports column may still show the image's 80/tcp; this does not mean a host bind.
docker ps --filter "name=web_private_lab" \
  --format "table {{.Names}}\t{{.Ports}}"
```

Goal: the web container runs and listens on its port internally. It has **no requested host mapping**.

Test from another container on the same bridge:

```bash
# Request only the lab web container via Docker embedded DNS.
docker run --rm --network lab_bridge_ns \
  python:3.12-alpine \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://web_private_lab:80", timeout=3).status)'
```

Expect HTTP status **200** if the Nginx container is healthy and internal DNS works. This **proves container-to-container access occurs even without port publishing**. If an image is missing or the network errors, do not treat a timeout as proof of isolation.

### 16.4. Step C — Publish Another Web Container on Host Loopback

```bash
docker run -d --name web_local_lab \
  --network lab_bridge_ns \
  --publish 127.0.0.1:18080:80/tcp \
  nginx:alpine

docker port web_local_lab

curl --noproxy '*' --connect-timeout 3 --max-time 6 \
  --head http://127.0.0.1:18080/
```

Expectations:

- `docker port` shows `127.0.0.1:18080->80/tcp` or equivalent notation.
- `curl` on the **host machine** to IPv4 loopback receives an HTTP response from the new container.
- A successful `curl` does not prove the app has authentication; default Nginx in the lab serves a static page.

### 16.5. Step D — Safe Negative Test

If you have a **second authorized VM on the lab network**, have it probe **only the single target `IP:18080`** on the host's LAN interface—do not run a port scanner or probe other machines.

Test goal: sources outside the host **cannot use a loopback-bound mapping**, unless another Docker, routing, or proxy configuration opens an unintended path. Conclusions must rely on **healthy listener verification from `localhost`** plus path/host firewall evidence, not a timeout alone.

**Never use an arbitrary Internet machine for testing.** If no second lab VM is available, mark the negative test as **NOT TESTED** rather than inferring "no inbound path exists" just because the port mapping displays `127.0.0.1`.

### 16.6. Step E — Clean Up Only Lab Resources

```bash
# Remove only the two containers you created; never run against names matching
# production containers. Do not use docker system prune.
docker rm -f web_private_lab web_local_lab

# Remove the lab network once no containers remain attached.
docker network rm lab_bridge_ns
```

If any name collides with pre-existing resources, **do not run deletion commands**; re-check inventory first. Using the Docker CLI may require high daemon privileges; never grant arbitrary Docker privileges to untrusted users just to run a lab.

## 17. Compose Lab: Keeping Backend/Database Unpublished

### 17.1. Segmented Compose Template

A multi-tier layout can be declared as:

```yaml
# compose.lab.yaml - model for an isolated lab machine
services:
  edge:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18081:80"
    networks:
      - front

  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
    expose:
      - "8080"
    networks:
      - front
      - data

  db-demo:
    image: nginx:alpine
    expose:
      - "80"
    networks:
      - data

networks:
  front:
    driver: bridge
  data:
    driver: bridge
    internal: true
```

**`db-demo` is merely an HTTP server symbolizing a data-tier workload**, not a real database. That avoids needing database credentials in the lab exercise.

Checkpoints:

- Only `edge` defines `ports`; host loopback maps to edge's container port.
- `api` and `db-demo` have only `expose`/listeners, with no host publish.
- `edge` and `api` share `front`.
- `api` and `db-demo` share `data`.
- `edge` does not join `data`, so it has no direct connection to `db-demo` **via the model's network attachments**, absent other routes.
- `api` is a **multi-homed workload**; it is where application-layer security for data access is required.
- `edge` does not automatically reverse-proxy to `api` simply by sharing a network; Nginx still needs an approved upstream configuration.

### 17.2. Review Before Running

```bash
# Inside the lab directory where compose.lab.yaml was created:
docker compose -f ./compose.lab.yaml config
```

`config` displays the resolved Compose configuration; **it does not prove containers are running or network policies are enforced**.

If you choose to run it in the lab, manage lifecycle strictly within that **lab Compose project**; never run commands that remove production volumes or other projects.

### 17.3. Why `expose` Is Not a Firewall

If `api` listens on TCP/9000 in addition to TCP/8080 while Compose declares only:

```yaml
expose:
  - "8080"
```

`edge` on the same `front` bridge can still attempt to connect to `api:9000` if that port is open and no policy blocks it. **`expose` is descriptive and creates no rule blocking other ports**.

To restrict at the application or process level, you must:

- Minimize active listeners.
- Keep untrusted services off shared networks when unnecessary.
- Enforce appropriate network-layer policies (firewall/CNI/eBPF/sidecar per platform).
- Enforce authentication and authorization directly in the API.
- Prevent containers from arbitrarily modifying network attachments via the Docker daemon.

## 18. Offline Model: Distinguishing Shared Bridge, Publishing, and Firewalls

The Python lab below **opens no sockets and makes no system changes**. All state is simulated in memory.

### 18.1. Simplified Conventions

- Two containers on the same bridge can communicate on any listening port in the model.
- Across different bridges without matching routes/publishing, the model denies access.
- External sources can reach only published host endpoints allowed by the firewall.
- Loopback-bound IPv4 mappings allow local lab clients but deny remote sources.
- An unpublished container can still accept connections from same-bridge peers.
- The model **does not simulate** iptables/nftables, direct routing, gateway modes, IPv6, NAT hairpinning, or rootless forwarding.

### 18.2. In-Memory Policy Python Script

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Container:
    name: str
    networks: frozenset
    listeners: frozenset

@dataclass(frozen=True)
class Publish:
    host_ip: str
    host_port: int
    container_name: str
    container_port: int
    firewall_allows_remote: bool = False

containers = {
    "edge": Container("edge", frozenset({"front"}), frozenset({80})),
    "api": Container(
        "api", frozenset({"front", "data"}), frozenset({8080, 9000})
    ),
    "db": Container("db", frozenset({"data"}), frozenset({5432})),
}

published = [
    Publish("127.0.0.1", 18080, "edge", 80, False),
    Publish("0.0.0.0", 18443, "edge", 80, True),
]

def peer_request(src_name, dst_name, dst_port):
    source = containers[src_name]
    destination = containers[dst_name]

    if dst_port not in destination.listeners:
        return "DENY_NO_LISTENER"

    shared = source.networks & destination.networks
    if not shared:
        return "DENY_NO_SHARED_BRIDGE"

    return "ALLOW_SAME_BRIDGE"

def host_request(remote, host_ip, host_port):
    for mapping in published:
        if mapping.host_port != host_port:
            continue

        # Models IPv4 host binding only:
        binding_matches = (
            mapping.host_ip == host_ip
            or (mapping.host_ip == "0.0.0.0"
                and host_ip in {"127.0.0.1", "192.0.2.10"})
        )
        if not binding_matches:
            continue

        if remote and mapping.host_ip == "127.0.0.1":
            return "DENY_LOOPBACK_ONLY"

        if remote and not mapping.firewall_allows_remote:
            return "DENY_HOST_FIREWALL"

        target = containers[mapping.container_name]
        if mapping.container_port not in target.listeners:
            return "DENY_NO_LISTENER"

        return "ALLOW_PUBLISHED"

    return "DENY_NO_PUBLISH"

cases = [
    (peer_request("edge", "api", 8080), "ALLOW_SAME_BRIDGE"),
    (peer_request("api", "db", 5432), "ALLOW_SAME_BRIDGE"),
    (peer_request("edge", "db", 5432), "DENY_NO_SHARED_BRIDGE"),
    (peer_request("edge", "api", 9000), "ALLOW_SAME_BRIDGE"),
    (peer_request("api", "edge", 1234), "DENY_NO_LISTENER"),
    (host_request(False, "127.0.0.1", 18080), "ALLOW_PUBLISHED"),
    (host_request(True, "127.0.0.1", 18080), "DENY_LOOPBACK_ONLY"),
    (host_request(True, "192.0.2.10", 18443), "ALLOW_PUBLISHED"),
    (host_request(True, "192.0.2.10", 5432), "DENY_NO_PUBLISH"),
]

for observed, expected in cases:
    assert observed == expected, (observed, expected)
    print(observed)
```

Expected output: **all 9 assertions pass**, including:

- `edge → api:8080` is allowed because they share a bridge.
- `edge → api:9000` is also allowed **even though 9000 was not listed in `expose`**: this is the key point.
- `edge → db:5432` is denied in the model because they share no network.
- Local host can use the `127.0.0.1:18080` mapping.
- Remote sources are rejected by the loopback-only mapping.
- Remote sources can reach host `192.0.2.10:18443` due to the wildcard mapping and the model's host-firewall allow flag.
- No DB publish → no host-to-DB path in the model.

### 18.3. What the Lab Does Not Prove

The model uses **manually asserted assumptions**:

- `remote` and `host_ip` are simulated inputs, not verified real sources.
- `firewall_allows_remote` is a boolean, not real netfilter rules or cloud SGs.
- Same-bridge containers are assumed to talk without additional policies.
- Different-bridge containers are assumed to lack external routes.
- Docker Engine may use direct routing, NAT/forwarding, or other bridge driver modes.
- A compromised container could gain privileges to create paths not modeled here.
- IPv6/UDP/TLS, multi-NIC setups, network policies, and session tracking are omitted.

**Python assertions cannot serve as proof of production reachability.** They merely reinforce mental models before inspecting real routes, firewalls, process listeners, and PEPs.

### 18.4. Extension Exercises

1. Add a `monitoring` network and restrict the metrics listener to the collector only.
2. Simulate `-P` auto-publishing every port declared in image metadata, including a debug port.
3. Add an IPv6 mapping `[::1]:18444` and a negative test via the host's global IPv6 address.
4. Add a direct-routing configuration so remote hosts reach container IPs directly; analyze why `DENY_NO_PUBLISH` no longer suffices.
5. Add a user-defined firewall rule between two containers on the same bridge.
6. Simulate `api` binding only `127.0.0.1` inside its namespace and verify peer requests fail.
7. Add host network mode: an app listener on the host becomes reachable without any `Publish` record.
8. Add an `edge` reverse proxy authenticating users for `/api`; network allow does not guarantee app allow.
9. Add routed gateway mode and describe the differing NAT path.
10. Add tracking for port mappings overridden by another deployment template.
11. Add a cloud SG policy denying 18443 and observe that a host wildcard bind no longer grants Internet access.
12. Add `"owner"` and `"expiry"` to temporary published ports to detect long-lived exceptions.

## 19. Testing Reachability: Always Include Positive and Negative Cases

### 19.1. Source and Destination Matrix

A test plan should include at least:

| Source | Destination | Expected Behavior |
|---|---|---|
| Local host | Published `127.0.0.1:18080` | Allow |
| Host LAN IP | `host-LAN-IP:18080` of loopback mapping | Deny in tested topology/mode |
| Remote lab VM | `host-LAN-IP:18080` | Deny, with route/firewall evidence |
| Remote lab VM | Approved public port | Allow if host/cloud policy permits |
| Same-bridge container | `web_private_lab:80` | Allow |
| Different-bridge container | `web_private_lab:80` | Deny absent another path |
| Host | Direct container IP | Depends on Docker host/routing; record actual result |
| Remote lab VM | Direct container IP | Deny unless direct routing is approved |
| Remote IPv6 | Host IPv6:published port | Per separate IPv6 policy |
| Guest/BYOD zone | Admin/DB published port | Deny |
| Edge container | API container | Allow on exact port |
| API container | Database container | Allow on exact port and DB auth |
| Edge container | Database on different bridge | Deny per network attachment |
| Untrusted container on same bridge | Debug port | Reachable without extra control — remediate |
| Docker daemon API | Unauthorized user | Deny in OS/API IAM |
| Cloud public client | Public LB→proxy port 443 | Allow per TLS/app policy |
| Cloud public client | Container debug port | Deny |
| Monitoring | Private metrics endpoint | Allow read-only |

### 19.2. Negative Tests Must Not Rely Solely on Timeouts

If a request to `host-LAN-IP:18080` times out, possible reasons include:

- No route exists or the host is down.
- Cloud firewall dropped it.
- No host listener exists.
- Network ACL or endpoint firewall blocked it.
- The service/app hung.
- The port mapping binds `localhost` only — **just one hypothesis**.
- TLS/HTTP protocol mismatch or wrong IP address.

Stronger evidence requires: **a concurrent passing local positive test**, verified host IP, confirmed listener/mapping, PEP logs proving remote-source denial, and documented routing/network mode.

### 19.3. Test Every Address Family and Protocol

Do not test IPv4 TCP alone. When services involve UDP, IPv6, or HTTP/3, test:

- Public/private host IPv4.
- Host IPv6 loopback/global/ULA when present.
- TCP and UDP separately.
- HTTP/1.1, HTTP/2, HTTP/3 if supported by ingress.
- Valid and invalid SNI/Host/`:authority` to confirm no routing to admin.
- Host network and user-defined bridge if the image supports both.
- Rootless/desktop/native Docker Engine behavior across environments.

## 20. Detecting Container Port Exposure via Telemetry

### 20.1. Observation Sources

| Source | Useful Information | Limitations |
|---|---|---|
| **Docker `ps`/`port`/`inspect`** | Host port, host IP bind, mode, container networks | Does not prove external reachability |
| **Docker `network inspect`** | Networks, subnets, gateways, container attachments | Does not guarantee external routing state |
| **Linux `ss`** | Processes/listening sockets in observed namespace | Host sockets alone miss all DNAT mappings |
| **Netfilter/host firewall** | NAT/filter rules, counters, chain/hook | Depends on engine/backend/rootless/Desktop |
| **Cloud SG/NSG** | Inbound rules to VMs/LBs and NICs | Does not reflect app auth or Docker mappings |
| **Reverse proxy logs** | HTTP Host/path, origin, upstream, 4xx/5xx | Direct container routes can bypass proxy |
| **Flow logs/NDR** | Remote source/destination/port, allow/deny when logged | Subject to sampling/aggregation and NAT correlation |
| **Application logs** | User/session/request, auth outcome | Does not prove port serves only one network |
| **CI/IaC repository** | Intended `ports`/network/bridge configuration | Runtime drift may differ |
| **Docker daemon/host OS audit** | Who created containers, published ports, or joined networks | Depends on logging and identity attribution |

### 20.2. Events Worth Alerting On

- New published port on host **`0.0.0.0` or `::`** outside allowlists.
- DB, Redis, admin, debug, or monitoring ports published on host LAN/public IPs.
- Container switched from `bridge` to `host` mode.
- A new container attached to a bridge containing DB/management workloads without a change record.
- Unexpected sources hitting host published ports or direct container prefixes.
- IPv6 listeners appearing without matching IPv4 policy.
- Cloud SG opening a new port without an approved change.
- Docker socket mounted into a public-facing app container.
- Docker daemon/network restart causing observed rules to drift from baseline.
- Host firewall rule drift or missing logging.
- Container image update adding `EXPOSE` while pipeline still uses `-P`.
- Port mapping to an internal admin endpoint on a default reverse-proxy vhost.

### 20.3. Illustrative Event JSON

```json
{
  "event_type": "container.network.published_port_review",
  "observed_at": "2026-11-28T10:00:00Z",
  "environment": "training-lab",
  "host_id": "docker-host-lab-01",
  "container_id": "container-lab-007",
  "container_name": "db-demo",
  "network_mode": "bridge",
  "host_binding": "0.0.0.0:15432",
  "container_target": "5432/tcp",
  "expected_external_access": false,
  "classification": "unexpected_publish_configuration",
  "external_reachability_confirmed": false,
  "evidence": ["docker-port", "declared-policy"],
  "owner": "platform-lab",
  "next_step": "check host/cloud firewall and remove unnecessary mapping via reviewed change"
}
```

This data is completely simulated. **`external_reachability_confirmed=false` here means confirmation evidence has not been gathered yet**, not that unreachability is proven. Events for "published unexpectedly" and "accessed by unknown client" must be classified distinctly.

### 20.4. Protecting Sensitive Information in Logs

Docker inspect and Compose outputs can expose network names, environment variables, and secret-related configurations. Never copy raw outputs into public tickets.

- Redact passwords, tokens, and registry credentials.
- Restrict read access to audit logs of admin workloads.
- Tag owner, environment, ticket, and container/pod ID rather than storing secrets.
- Synchronize UTC timestamps and preserve both host and container network context.
- Log for security purposes with clear retention policies.

## 21. Troubleshooting: Why Is It Unreachable Even After Publishing?

### 21.1. Layer 1 — Is the Application Actually Listening Inside the Container?

Check:

- Is the process running and listening on the **exact container port**?
- Does the app bind `127.0.0.1` or `0.0.0.0` inside the container?
- Did the protocol change from TCP to UDP or vice versa?
- Is the container crashing/restarting or failing readiness?
- Is TLS or app middleware rejecting requests despite TCP succeeding?

Common mistake: Docker publishes `8080:8080` while the app actually listens on `3000`, or binds only container loopback.

### 21.2. Layer 2 — Is the Port Mapping Correct?

Check:

```bash
docker port CONTAINER_NAME
docker ps --filter "name=CONTAINER_NAME" \
  --format "table {{.Names}}\t{{.Ports}}"
```

With Docker Compose, inspect `ports` **on the actually deployed service**; another override or profile may change mappings. A container running an older image might not match the new manifest.

### 21.3. Layer 3 — Host-Side Address and Firewall

- `127.0.0.1` targets local IPv4 only.
- `0.0.0.0` usually binds applicable host IPv4 addresses depending on mode.
- `::` and IPv6 require separate verification.
- The host firewall must cover the Docker forwarding/NAT path.
- The Docker Engine firewall backend may differ from traditional iptables.
- Cloud SG/NSGs, upstream ACLs, and router NAT can block traffic.
- Multi-NIC setups, default routes, and publishing to specific host IPs can behave differently.
- Rootless/desktop port forwarding may require specific configuration.

### 21.4. Layer 4 — DNS, HTTP, TLS, and Reverse Proxy

If TCP connects but HTTP returns an error:

| Symptom | What to Inspect |
|---|---|
| HTTP 404 | Virtual host, path, upstream route |
| HTTP 401/403 | Authentication, authorization, gateway/WAF policy |
| HTTP 502/503/504 | Backend health, timeout, DNS, upstream TLS |
| TLS certificate mismatch | SNI, hostname SAN, wrong listener/cert |
| Connection reset | App crash, firewall state, proxy timeout |
| DNS lookup failure | Embedded DNS, network attachment, resolver config |
| Name resolves but TCP fails | Listener, port, route, bridge policy |
| IPv4 works, IPv6 fails | IPv6 publish, route, firewall, listener |
| Host works, peer fails | App bind, attached network/DNS service alias |
| Peer works, external fails | Publish binding, host/cloud firewall |

**Never open ports to the Internet just to fix an HTTP 404 or a mismatched TLS certificate.** Those belong to the application/PKI layer.

### 21.5. Layer 5 — OS Privileges and Special Container Networking

- Rootless processes have different bind/forward permissions.
- Host networking bypasses the bridge publishing model.
- Desktop VMs introduce a forwarding layer.
- `internal` networks and multi-network interfaces affect egress.
- Host firewalls and Docker nftables/iptables backends can drift.
- Kubernetes/Podman/nerdctl have distinct networking implementations; do not apply Docker CLI docs verbatim.

## 22. Dangerous Operational Mistakes

### 22.1. "Fixing It with `--privileged` or `--network host`"

Granting `--privileged` or switching to `--network host` merely to resolve port mapping usually **removes key security boundaries** without fixing the root cause.

Instead check:

1. App bind address.
2. Container network attachment.
3. Host publish syntax.
4. Host firewall, cloud SG, and routes.
5. DNS/TLS/application layer.
6. Product/version-specific packet forwarding.

Use host mode only with a **clear requirement, risk assessment, and compensating controls**; do not treat host mode as a "faster bridge that is always better."

### 22.2. "Opening `0.0.0.0/0` in the Cloud Firewall to Test and Forgetting to Close It"

This is a frequent exposure vector. If testing a published host port, allow only designated lab test sources with an owner, expiration, and audit. Verify rule removal afterward.

### 22.3. "Disabling Docker iptables So UFW Controls Everything"

Disabling or altering Docker-managed firewall rules can break NAT, bridge isolation, and published-port semantics, and introduce unexpected direct routing. Only do this if you fully understand the engine/firewall backend and have a tested replacement configuration.

### 22.4. "One Giant Network for the Whole Compose Stack"

Putting frontend, database, admin, and monitoring on one shared bridge expands the lateral movement surface. Separate by **trust zone**, never placing untrusted containers on the same bridge as DB/secret-access workloads.

### 22.5. "No `ports` Means Nobody Can Reach the Container"

False, because same-bridge peers, host routes, direct routing, cloud/overlay networks, or runtime management can still create paths. Analyze the actual **source zone and data path**.

## 23. Hardening Workflow for Development, Staging, and Production

### 23.1. Laptop Development

- Publish with **`127.0.0.1:HOST:CONTAINER`** when only local browsers/tools need access.
- Do not publish DB/cache/admin ports if `docker exec` or a network-local client works.
- Avoid `-P` on images with unnecessary exposed ports.
- Audit port mappings whenever Compose profiles change.
- Never mount the Docker daemon socket into apps handling untrusted requests.
- Create per-project networks to prevent cross-project communication.
- Never put production secrets into lab containers; inspect logs/volumes before sharing.

### 23.2. Staging

- Use **networks and IAM isolated from production**.
- Publish only ports required for testing from approved tester IP ranges/zones.
- Route external access through a **TLS reverse proxy** with access control.
- Maintain exposure logging/monitoring and an owner for every host port.
- Run negative path tests from guest/remote labs and over IPv6.
- Add pipeline checks for `ports`/`network_mode`/`privileged`/socket mounts.
- Never "borrow" an allow-all production cloud SG to make staging connections easier.

### 23.3. Production

- Allow ingress only at edge/approved gateways; backends and databases **have no public host publishing**.
- Design Docker networks by tiers and workload trust boundaries.
- Apply host/cloud firewalls by exact source IP/network role, IPv4/IPv6, and packet path.
- Route admin access through bastion/PAM/VPN/ZTNA or private channels.
- Protect data with TLS/mTLS and app authorization rather than port isolation alone.
- Harden Docker Engine and the daemon API with IAM and change auditing.
- Maintain IaC/Compose version control, config reviews, and an expected-published-ports inventory.
- Run acceptance tests after restarts, upgrades, failovers, and image updates.
- Use appropriate orchestration/network policies when multi-host or microsegmentation is needed.

## 24. Runbook When an Exposed Container Port Is Discovered

### Phase A — Verify and Scope

1. Record **host, container ID/name, engine/platform, network mode, bind IP, published port, container port, and protocol**.
2. Identify the service behind it: public app, internal API, database, admin, debug, or monitoring.
3. Read Docker inventory and Compose/IaC to verify whether an approved deploy/change ticket exists.
4. Check host/cloud firewalls, public/private IPs, IPv6, NAT/LBs, direct container routing, and VPN/overlay networks.
5. Use **targeted, authorized probes** from relevant source zones; do not scan out of scope.
6. Correlate access/flow logs and app auth; distinguish "published," "reachable," "unauthorized access," and "compromise."
7. Determine workload/data criticality, owner, and operational availability impact.

### Phase B — Controlled Containment

8. When publishing is unneeded, remove the mapping via a **reviewed deployment process** rather than arbitrarily blocking internal app traffic.
9. When needed only for local admin, bind host loopback and enforce authentication; check non-host paths.
10. For genuine public apps, restrict sources at cloud/host firewalls and enforce TLS/edge controls.
11. If the Docker socket/API is exposed, treat it as a **control-plane incident**, not merely a web port mistake.
12. If a DB/cache/secret service became reachable, inspect credentials, access logs, and potentially exposed data.
13. If compromise evidence exists, engage incident response, isolate workloads, and revoke secrets/tokens per runbook.
14. Do not shut down Docker daemons across production hosts en masse without assessing impact and recovery plans.
15. Do not close only a public LB rule while overlooking IPv6, direct routes, secondary NICs, or alternate paths.

### Phase C — Post-Remediation Verification

16. **Positive test:** legitimate services remain accessible through the intended ingress with working app auth/TLS.
17. **Negative test:** Internet/guest/unauthorized sources cannot reach unapproved ports, admin interfaces, or APIs.
18. Verify **container-to-container** traffic on the bridge matches policy and the DB remains accessible from the API.
19. Inspect **observed Docker port maps, host/cloud firewalls, routes, and logs** after deploy/restart.
20. Verify **IPv4/IPv6**, gateway modes, and rootless/Desktop paths if used.
21. Synchronize Compose/IaC templates, pipeline guardrails, and inventory.
22. Document timeline, exposure, access evidence, credential revocations, root cause, and follow-up checks.

**Closing a host published port can disrupt legitimate customer access.** Every containment action should account for ownership, impact, change/incident coordination, and rollback, unless emergency action is required under pre-approved authority.

## 25. Security Assessment Checklist for Container Bridge Networking

- [ ] Identified **Docker Engine/platform/version, rootless/rootful/Desktop, and firewall backend**.
- [ ] Inventoried container network modes, interfaces, bridge names, attached networks, and IPv4/IPv6.
- [ ] Distinguished container network namespaces from the host namespace and each side's loopback.
- [ ] Understood veth/bridge/router paths and host→container paths under the active NAT/gateway mode.
- [ ] Inventoried all `-p`/`-P`/Compose `ports`, `HOST_IP`, `HOST_PORT`, `CONTAINER_PORT`, and protocols.
- [ ] Not treating Dockerfile `EXPOSE` or Compose `expose` as firewalls or host publishing.
- [ ] Avoiding `-P` unless explicitly needed, especially on images with debug/admin `EXPOSE`.
- [ ] Services used only locally on the host have explicit loopback binds per policy.
- [ ] Public services expose published ports only at approved edges behind TLS/app gateways.
- [ ] Databases/caches/admin/metrics have no public host publish unless approved.
- [ ] Networks separated per trust zone rather than putting all projects/containers on one shared bridge.
- [ ] Checked container-to-container access even where no host port is published.
- [ ] Checked multi-network containers capable of bridging between security zones.
- [ ] Docker daemon socket/API is not mounted into or exposed to untrusted workloads.
- [ ] Host firewall rules apply to the actual Docker packet path rather than assuming INPUT/UFW suffices.
- [ ] Understood `DOCKER-USER` for iptables backends; applied appropriate controls for nftables/rootless/Desktop.
- [ ] Reviewed cloud SG/NSGs/firewalls and network routes alongside Docker host mappings.
- [ ] Dual-stack verified `0.0.0.0`/`::`, loopback, global IPv6, container IPv6, and gateway modes.
- [ ] Not using host networking or privileged mode to fix port errors without a security review.
- [ ] Service-to-service communication uses private bridges/internal DNS, with app auth/mTLS where needed.
- [ ] Reverse proxy does not route default/unknown Host/SNI values to unintended admin/backend targets.
- [ ] Egress policies and paths to host/metadata/secret services evaluated per engine.
- [ ] Container service listeners bind the proper container interface and protocol.
- [ ] Negative tests from remote/guest zones do not rely solely on timeouts; positive-path and PEP evidence included.
- [ ] Configuration changes flow through Compose/IaC to prevent runtime drift.
- [ ] Logs/metrics capture container owner, published endpoints, NAT/routing, and UTC timestamps.
- [ ] Alerts trigger on wildcard interface publishing or new Docker socket mounts.
- [ ] Tested HA/DR, Engine upgrades, Docker restarts, and image updates that add exposed ports.
- [ ] Runbook exists to close unneeded mappings while preserving application availability.
- [ ] Scheduled periodic reviews of exceptions, owners, and removal of public debug ports.
- [ ] Practiced only in authorized labs; never probed out-of-scope infrastructure.

## 26. Review Questions and Answers

**Q1 — `EXPOSE`.** A Dockerfile has `EXPOSE 8080`. When running the container without `-p`, does the host automatically open TCP/8080 to the Internet?

**Answer:** **No**, not merely from `EXPOSE`. It is metadata; a suitable publish/route mechanism is needed. However, other containers on the same bridge can reach port 8080 if the app listens and policies allow.

**Q2 — Compose.** Does `expose: ["5432"]` prevent a same-bridge peer from trying TCP/5433?

**Answer:** **No**. `expose` is not a firewall. If the process listens on 5433 and no blocking policy exists, a same-bridge peer can still connect.

**Q3 — Default publish.** `-p 8080:80` works when accessing `localhost`. Does that prove only the local host can access it?

**Answer:** No. Default host binding can be wildcard/all interfaces. Inspect `docker port`, host/cloud firewalls, and run tests from an authorized remote source.

**Q4 — Loopback.** Is `-p 127.0.0.1:8080:80` equivalent to user authentication?

**Answer:** No. It limits the host-side IPv4 bind per configuration, but local processes, reverse proxies/port-forwards, or certain edge cases can still reach it; the application must authenticate callers itself.

**Q5 — Container `localhost`.** An app binds `127.0.0.1:8080` inside the container, and the host publishes `8080:8080`. Why can connections from the host fail?

**Answer:** Packets are forwarded to the container's bridge IP; a process listening only on container-namespace loopback does not receive packets on that interface. Bind the container interface or wildcard when external/peer access is genuinely needed.

**Q6 — Same bridge.** Two containers share a user-defined bridge; container A publishes no ports. Can container B call A by service name?

**Answer:** Usually **yes** if Docker embedded DNS and listeners/policies permit. Host publishing is unnecessary for peer traffic on the network.

**Q7 — Two networks.** API attaches to `front` and `data`. Frontend attaches only to `front`. Database attaches only to `data`. If API is compromised, is the database automatically safe because of the two bridges?

**Answer:** No. API has a network path to the DB by design. DB authorization, TLS/mTLS where appropriate, runtime hardening, and monitoring are still required.

**Q8 — DNAT.** Which packet fields does `-p 8080:80` in bridge NAT mode alter?

**Answer:** Typically the **destination** address/port (DNAT) from the host published endpoint to `container IP:80`. Exact NAT/userland-proxy details vary by engine and mode.

**Q9 — SNAT.** When a bridge container calls the Internet, does the external server necessarily see the container's private IP?

**Answer:** No. In NAT/MASQUERADE mode, the source is typically the host/NAT address; gateway mode/direct routing may differ.

**Q10 — UFW.** The host denies a port in INPUT/UFW, yet a Docker published service remains reachable. What must be checked?

**Answer:** Published traffic can traverse the DNAT/FORWARD path and Docker-managed rules. Inspect the firewall backend, chain/hook ordering, cloud firewall, and logs before altering rules.

**Q11 — `DOCKER-USER`.** Do all Docker platforms use the iptables `DOCKER-USER` chain to filter traffic?

**Answer:** No. That hook belongs to the iptables backend on compatible Linux Engine setups; nftables, rootless, and Desktop environments have different paths and control points.

**Q12 — IPv6.** Only IPv4 rules were reviewed for a service, while the host has an IPv6 listener. Can you confirm the port is not public?

**Answer:** No. Inspect IPv6 host bindings, cloud/host firewalls, routing, and gateway mode.

**Q13 — Host mode.** Does `--network host` combined with `-p 8080:80` perform bridge-style NAT publishing?

**Answer:** Not in the bridge sense. In host mode, the application uses the host network namespace on supported platforms, and Docker publish flags usually lose their bridge meaning; check listeners directly.

**Q14 — Docker Desktop.** `docker0` does not appear on a macOS/Windows host. Does that prove containers are not using bridge networking?

**Answer:** No. Linux containers generally run inside a VM and host forwarding differs from native Linux Engine.

**Q15 — Private DB.** A database is unpublished, yet another container shares the same bridge with it. Can that container open a TCP connection to the database?

**Answer:** Potentially yes, if the DB listens and no blocking policy exists. Not publishing only removes host mapping; it does not create per-container ACLs.

**Q16 — Docker daemon.** What is the impact of mounting the Docker socket into a web container?

**Answer:** It can provide a path to highly sensitive **daemon/host control privileges**, not just an application port. Avoid mounting it into untrusted workloads; use a least-privilege broker/CI mechanism.

**Q17 — UDP.** Does publishing `53:53/udp` automatically publish TCP/53?

**Answer:** No. UDP and TCP are separate protocols; assess service needs, port mappings, and policies for each protocol individually.

**Q18 — Gateway mode.** A container has an IP directly routable from an external network. Can you conclude no one can access it simply because `-p` was not used?

**Answer:** No. Direct routing/gateway mode can expose paths to the container IP; inspect network mode, routes, firewalls, and policies.

**Q19 — Health check.** After hardening published ports, the reverse proxy returns 503. Does this prove the firewall works properly?

**Answer:** No. The backend/upstream might be unreachable, DNS broken, or the app stopped. Verify legitimate traffic and negative access separately.

**Q20 — Port mapping evidence.** `docker ps` shows `0.0.0.0:15432->5432/tcp` for a database. Is it definitely reachable from the Internet?

**Answer:** Not necessarily; a cloud SG, host firewall, NAT, or route might block it. Still, the configuration is an **exposure risk** requiring review and containment per policy. Distinguish broad configuration from confirmed reachability evidence.

**Q21 — Publish-all.** Why can `-P` be riskier than specifying `-p`?

**Answer:** It can publish multiple `EXPOSE`-declared ports to dynamically chosen host ports, including debug/admin ports if present in image metadata; use an explicit allowlist and verify mappings.

**Q22 — Authentication.** An HTTP request passes through a published port and returns 200. Does that prove the user was authenticated?

**Answer:** No. TCP/HTTP success differs from authentication/authorization. Inspect TLS, user/session/role checks, and application data handling.

**Q23 — Cloud firewall.** Docker publishes port 8443 while the cloud SG denies 8443; is the app guaranteed to be unreachable?

**Answer:** No. Internal clients, container peers, or host loopback may still access it over other paths. The cloud SG may block Internet sources on that data path without governing every path on the bridge.

**Q24 — Negative test.** Does a remote TCP timeout alone prove a Docker loopback bind is unreachable remotely?

**Answer:** Not yet. You need a positive test of a healthy listener, route/firewall evidence, exact source/host addresses, and engine mode; timeouts have many causes.

## 27. References

- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): bridges, user-defined networks, gateway modes, and network behavior.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): distinguishing published host ports from expose metadata.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host binding, port mappings, and gateway/direct routing per version.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): Docker firewall rules, iptables/nftables, and control points.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): privilege boundaries and operational considerations for rootless setups.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): securing the daemon, host, and container runtime.
- [Docker Docs — Docker Compose file reference](https://docs.docker.com/reference/compose-file/): `ports`, `expose`, `networks`, and current Compose attributes.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service name resolution and default vs user-defined networks.
- [Linux Kernel Docs — Network namespaces](https://docs.kernel.org/networking/net_namespace.html): isolating devices, routes, and sockets in network namespaces.
- [Linux Kernel Docs — Netfilter](https://www.kernel.org/doc/html/latest/networking/netfilter.html): kernel packet filtering and NAT mechanisms.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): NetworkPolicy ingress/egress semantics and CNI dependency.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, LoadBalancer, and pod entry paths.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): network, runtime, host, and container risks.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): no implicit trust from network location; resource-specific access.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policy design and segmentation.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293): TCP and connection concepts.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP and differences from TCP.
- [RFC 8200 — Internet Protocol, Version 6](https://www.rfc-editor.org/rfc/rfc8200): IPv6 addressing and packet handling.
- **Official documentation for your deployed Docker Engine/Compose, container runtime, Linux distribution, cloud firewall, and CNI versions:** cross-check actual behavior because Docker bridges, packet forwarding, gateway modes, and port publishing vary across platforms.

**Takeaway:** **A bridge network gives containers a virtual network and connectivity with peers attached to the same network; port publishing creates an inbound path from a host endpoint to a container port per engine mechanics.** `EXPOSE` and Compose `expose` are not firewalls; `-p` does not authenticate users; container `127.0.0.1` and host `127.0.0.1` are separate loopbacks. Security requires **publishing only truly needed ports, binding exact host interfaces, segmenting container networks, controlling the Docker daemon and host/cloud firewalls, verifying IPv4/IPv6/gateway modes, enforcing TLS/app auth, and testing both allowed and prohibited paths**.
