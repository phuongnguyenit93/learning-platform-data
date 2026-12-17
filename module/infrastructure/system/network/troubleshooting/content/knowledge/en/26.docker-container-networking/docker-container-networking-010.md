# Distinguishing Bridge, Host, and Overlay Networks by Active Environment

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **Docker `bridge`, `host`, and `overlay` network drivers** by deployment environment: Docker Engine on Linux, Docker Desktop/WSL 2, Docker Compose, and multi-node Docker Swarm.
- Trace accurate packet paths across **container namespace → veth/bridge → host routing/NAT → NIC/VPN/firewall → destination**, or the host-network model without a separate network namespace, or overlay encapsulation across the underlay.
- Explain differences between the **default bridge** and a **user-defined bridge**: Docker embedded DNS, container-name/service-name discovery, network isolation, outbound NAT, and port publishing.
- Explain **host networking** on Linux Docker Engine, the limits of `-p`/`--publish` in host mode, and how host networking differs on Docker Desktop.
- Distinguish **overlay service-to-service** in Docker Swarm from **ingress routing mesh**, `mode=host` published ports, and containers running solely on Compose/local bridges.
- Collect accurate evidence—**source/destination IP:port, container ID, node, driver/scope, interface, routes, DNS, port mappings, NAT, firewalls, packet captures, and timestamps**—before altering configurations.
- Use controlled probes to identify DNS, bind/listener, container–host route/NAT, MTU, VLAN/VPN, overlay/underlay UDP, firewall/Swarm membership, and TLS/HTTP application errors.
- Write a report structured into **observed, hypotheses, not proven, next test, owner, and rollback**, avoiding saying “overlay is broken” just because a request timed out.

This lesson belongs to the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a diagnostic process moving from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP using measurement tools, packet captures, and logs to isolate root causes instead of altering configs by guesswork.

> **Scope:** Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and hostname `api.example.test` are documentation data. Container, stack, and network names in examples are hypothetical. Inspect only authorized hosts/clusters. Commands like `docker run`, creating networks, editing firewalls, changing MTU, altering Swarm membership, or generating test traffic can mutate systems; examples of such actions illustrate mechanisms and require a lab/approval—**they are not default steps in production**.

## 1. First Identify What the “Active Environment” Is

### 1.1. Same Network Term, Very Different Packet Paths

~~~text
A. Docker Engine on Linux (bridge)
Container netns -> eth0 -> veth -> Linux bridge -> host routing/NAT -> uplink
            |                          |
         172.18.0.2             172.18.0.1 (example)

B. Docker Engine on Linux (host)
App container -> uses host's network namespace -> host routing -> uplink
                 (no separate container eth0 created by Docker for host mode)

C. Multi-node Docker Swarm (overlay)
Container A -> overlay endpoint -> VXLAN/underlay between nodes -> Container B
                  |                   UDP transport                  |

D. Docker Desktop on Windows/macOS
Linux container -> Linux VM/WSL2 backend -> Desktop forwarding/NAT
                    -> Windows/macOS host -> physical/VPN network
~~~

In A, `172.18.0.2` is an IP **inside the container**; remote servers may see the host's IP after SNAT. In B, the container process on **native Linux Docker Engine** shares the host network namespace and competes directly for ports with host processes. In C, overlay IPs differ from node underlay IPs; VXLAN carries packets between nodes. In D, Docker's Linux bridge usually sits **inside the Linux VM/WSL backend**, not as an Ethernet bridge directly reachable from the Windows LAN.

### 1.2. Quick Orientation Table

| Criterion | Bridge (Linux Engine) | Host (native Linux Engine) | Overlay (Docker Swarm) |
| --- | --- | --- | --- |
| Typical scope | Single Docker Engine host | Shares host network namespace | Multiple Docker Swarm nodes |
| Container has own IP? | Yes, on bridge subnet | No independent IP from host driver | Yes, endpoint IP on overlay network |
| Traffic forwarding | veth/bridge, Linux routing/NAT | Host's Linux network stack/routes | Overlay endpoint, encapsulated/routed via underlay |
| Container/service-name DNS | User-defined bridge has Docker embedded DNS | Uses host-mode/app DNS stack/config | Swarm service discovery on shared network |
| Port publishing from container | Usually uses `-p` for external host access | `-p` ignored/meaningless; app listens directly on host port | Swarm service can publish `ingress` or `host` mode |
| Host/guest isolation | Separate container network namespace | Shares network namespace with host | Each task/endpoint sits in its stack and overlay context |
| Common failure signs | DNS/service name, port mapping, SNAT, host firewall, bind | Port conflicts, listener bind, host firewall/routes | Node-to-node UDP/VXLAN, MTU, membership, service VIP/ingress |
| Must NOT infer | Bridge IP is reachable from any LAN machine | Docker Desktop host mode mirrors native Linux netns | An overlay works automatically between Docker hosts not in a Swarm |

**Important:** This table describes **Linux Docker Engine and Docker Swarm**. Docker Desktop offers host networking on supported versions with specific opt-ins and limits, without necessarily exposing network interfaces or L2 like native Linux Engine. A Kubernetes CNI overlay (Flannel/Calico VXLAN, etc.) **is not the same as** the Docker Swarm overlay driver despite sharing the term “overlay.”

### 1.3. Three Concepts to Keep Separate

- **Network driver:** `bridge`, `host`, `overlay`, or others like `none`, `macvlan`, `ipvlan`. The driver defines how container endpoints connect to the network.
- **Network scope:** `local` or `swarm` depending on driver and network object. A standard user-defined bridge exists **on one Engine**, whereas Swarm overlay spans nodes.
- **Orchestrator/runtime context:** `docker run`, Docker Compose, Docker Swarm service, Docker Desktop/WSL2, or Kubernetes. “Using Docker” does not imply Swarm overlay is active.

Every incident must record **driver + scope + deployment + OS/backend**, never just the word “network.”

## 2. Diagnostic Rule: Start from Exact Source and Target, Not Network Names

### 2.1. Diagram of Measurement Points

~~~text
External client
     |
     | TCP A to hostIP:publishedPort
     v
[Host NIC / firewall / NAT]
     |
     | Forwarded to containerIP:containerPort
     v
[Container eth0 -> app listener]

Possible elements:
- External proxy/LB ahead of host
- Docker Desktop VM and host-side forwarding
- Direct bridge container-to-container (no publish)
- Swarm ingress routing mesh
- Overlay VXLAN across other nodes
~~~

When a user reports “container cannot be reached,” record accurately:

1. **Source:** container A, Docker host, LAN machine, WSL, another Swarm node, or Internet?
2. **Destination:** service name, container IP, host IP, VIP, domain, gateway, or LB?
3. **Protocol/port:** TCP/443, TCP/8080, UDP/53, UDP/4789, gRPC/HTTP2?
4. **Path:** same bridge, different bridge, host publish, overlay peer, ingress published port, or VPN?
5. **Timing:** at task creation, during DNS resolution, or at timeout? Any recent deploy/restart/network creation?

Never use a single `ping` from the host to conclude Docker DNS, NAT, TLS, and Swarm service discovery all work.

### 2.2. Separate Failure Layers

| Layer | Question | Minimum data |
| --- | --- | --- |
| Runtime/orchestrator | Do container, task, and network exist/attach? | `docker ps`, `docker inspect`, `docker service ps` if Swarm |
| DNS | Does the name resolve? Which server returned which IP? | `getent hosts`/`resolv.conf`/Docker DNS/service VIP |
| IP/route | Which source, destination, gateway, and interface? | `ip addr`, `ip route get` in exact netns; host routes |
| L2/virtual forwarding | Are veth/bridge/vSwitch wired properly? | Host link/bridge, `network inspect`, counters |
| NAT/publish/firewall | Where is the port published, and which direction is permitted? | `docker port`, host firewall/NAT policy, cloud ACL |
| TCP/UDP | Where do SYN and replies travel? | `ss`, TCP test, PCAP at right measurement points |
| TLS/HTTP/gRPC | Certificates, SNI, status, application endpoint? | `curl`, logs, traces, upstream responses |

Example: container DNS returns the right service IP yet SYN drops between Swarm nodes—that is a **data plane** issue, not Docker DNS. TCP connecting to a published port and returning HTTP 404 proves L7 was reached, not “bridge is broken.”

## 3. Bridge: Local Network of One Docker Engine

### 3.1. Default Bridge vs. User-Defined Bridge

Docker Engine on Linux typically provides a default bridge (usually `bridge`, often `docker0` on Linux) and supports creating multiple **user-defined bridge networks**.

| Property | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Scope | Local host | Local host |
| Container attachment when no network specified | Usually Engine's default bridge | Container must be attached to that network |
| Container-name DNS | Does not provide the same automatic name resolution as user-defined bridges; legacy mechanisms may exist | Embedded DNS typically supports container names, aliases, Compose service names on the same network |
| Segmentation | Many containers share one default bridge | Create multiple networks to isolate workload groups |
| Access between two containers on same network | By address/port and active policies | By IP or name/alias, subject to service listener |
| To containers on another network | Needs routing, publish/proxy, or designed shared network | Does not automatically see other networks just by sharing a host |

**Never use `docker0` to represent every user-defined bridge.** User-defined bridges on Linux often use interfaces like `br-<network-id>`. Exact host interface names, subnets, gateways, and Docker firewall management depend on Engine/driver and platform.

### 3.2. Container-to-Container Path on the Same Bridge

~~~text
Container web                            Container api
eth0 172.18.0.5                          eth0 172.18.0.6
       |                                        ^
       v                                        |
      veth --- Linux bridge (br-...) --- veth --
       \_________ same user bridge ___________/

web -> api:8080:
  Docker embedded DNS resolves "api" -> container address
  TCP 172.18.0.5:ephemeral -> 172.18.0.6:8080
  No host port publishing needed for web to call api on the same network.
~~~

IPs and interfaces are illustrative. Both containers must share the **same network** (or an appropriate routed topology), and the service must listen on an address reachable by peers. If API binds only `127.0.0.1:8080` **inside container `api`**, container `web` normally cannot call `172.18.0.6:8080`; changing network drivers will not fix a wrong listener bind.

### 3.3. Service Names in Docker Compose

A Compose project usually creates a default user-defined bridge like `<project>_default`; services attached to the same network can resolve **service names** via Docker embedded DNS, e.g. `api`.

~~~yaml
# Illustrative Compose description, not a production deploy command.
services:
  web:
    image: example/web:lab
    networks: [appnet]
  api:
    image: example/api:lab
    networks: [appnet]
    expose:
      - "8080"

networks:
  appnet: {}
~~~

Here `web` calls `http://api:8080` over `appnet` if `api` actually listens on TCP/8080. `expose` documents/declares the port in configuration; **it does not substitute for a host-published port**. When two services sit in two different Compose projects/networks, sharing the name `api` does not imply cross-network DNS connectivity. Check actual network attachments, aliases, and project scope.

Never run `docker compose up` to test connectivity in production without permission: it can create or alter containers, networks, and volumes.

### 3.4. Docker Embedded DNS Typically Appears at `127.0.0.11`

Inside a container on a Docker user-defined network, `/etc/resolv.conf` commonly shows:

~~~text
nameserver 127.0.0.11
options ndots:0
~~~

`127.0.0.11` is Docker's embedded DNS endpoint **inside the container network namespace**, not public DNS and not the host loopback address. Docker DNS resolves network-scoped names/aliases and forwards external queries to upstream resolvers per Engine config.

**Avoid two false inferences:**

1. Seeing `nameserver 127.0.0.11` **does not** prove every service name across every bridge resolves; DNS is network-scoped.
2. Docker DNS resolving a name to an IP **does not** prove the TCP port is listening or routes/firewalls allow reaching that IP.

Default bridge, host mode, custom `resolv.conf`, Docker Desktop, and runtime versions can behave differently. Always read the actual resolver inside the **target container**.

### 3.5. Outbound Path: Usually Host Routing and Masquerade

~~~text
Container: 172.18.0.5:43210
    |
  veth / bridge
    |
 Host routing + NAT (if Docker/network policy uses it)
    |
Host uplink: 192.0.2.47:translated-port
    |
Internet server: 203.0.113.20:443
~~~

Containers can reach the Internet via host **SNAT/masquerade**, so remote servers see only the host/uplink IP. If a corporate VPN blocks forwarded traffic, the host may reach the target while the container **cannot**. A Docker bridge does not automatically bypass VPN/host/cloud firewall policies.

Docker Engine can use iptables/nftables backends, bridge gateway modes, direct routing, or firewall policies depending on version. Therefore never treat “SNAT always exists” as invariant: inspect network driver options and actual host routing/NAT.

### 3.6. Port Publishing Differs from Container Listening

Conceptual mapping example:

~~~text
Client: 198.51.100.15:50000
        |
        v
Host:   192.0.2.47:18080  (published)
        |
      NAT/proxy/forwarding per platform
        |
        v
Container api: 172.18.0.6:8080 (target)
~~~

In Docker bridge mode, `-p 18080:8080` normally means **host port 18080** forwards to **container port 8080**. `-p 127.0.0.1:18080:8080` normally binds the published port to host loopback where supported. `-p 0.0.0.0:18080:8080` can expose the port across host interfaces; check firewalls and exposure risk.

Do not confuse:

- `EXPOSE 8080` in Dockerfile or Compose `expose`: metadata/declaration; does not auto-publish outside the Docker host.
- App process `listen 8080`: an actual listener is required.
- `ports: "18080:8080"` in Compose: published mapping configuration.
- Docker network connectivity: other containers **on the same network** normally call `api:8080` directly without host port 18080.
- **Host firewall/cloud security rules**: can still block LAN clients even when the port is published.

Port publishing can be implemented via NAT or userland forwarding depending on platform/config; never assert one implementation before checking Engine version/backend.

### 3.7. Host Calling Container vs. Container Calling Host Are Opposite Directions

| Source → destination | Right mental model |
| --- | --- |
| Container A → Container B on same user bridge | Call B's name/IP + **container port**; no `-p` needed. |
| Linux host → Container B | Can hit container bridge IP directly on native Linux or via published host port per design. |
| LAN peer → Container B | Usually uses **host IP:published port**; private container IPs are not routed from LAN by default. |
| Container B → Linux host | Can use configured host gateway address/alias; `127.0.0.1` is always **container** loopback, not host. |
| Windows host → Docker Desktop Linux container | Usually uses **published port/host forwarding**; do not assume Windows routes directly to Linux bridge IP. |
| Container → external FQDN | Resolver + host route/NAT/VPN/firewall or proxy, distinct from container-to-container. |

On Docker Desktop, `host.docker.internal` is commonly supported for containers to reach the host. On Linux Docker Engine, this alias **is not present by default on every version/config**; an authorized setting such as `--add-host host.docker.internal:host-gateway` may be configured by design. Never edit `/etc/hosts` or production `docker run` flags just to test before identifying the real host-gateway.

## 4. Host Driver: Host Network Namespace on Native Linux

### 4.1. Host Mode Path

~~~text
Linux host:
  eth0: 192.0.2.47
  default gateway: 192.0.2.1
  host loopback: 127.0.0.1

Container running --network host:
  process uses host's network namespace
  TCP/8080 listener competes directly for host TCP/8080
  source addresses/routes/ports follow host stack
  no Docker bridge/NAT for that host-mode path
~~~

Key point: **host networking removes container network namespace isolation**, with no independent container IP as in bridge mode. The container still retains other namespaces/cgroups and does not automatically become “full host root”; security depends on runtime privileges, mounts, capabilities, and policy.

### 4.2. No Port Publishing in Host Mode

With Linux Docker Engine host networking, `-p`/`--publish` **does not create a new mapping** (Docker may warn that published ports are ignored). If the app listens on `0.0.0.0:8080` in the host netns, it uses **host port 8080**, not “host port 18080 mapped to container 8080.”

~~~text
Bridge:
  host 18080 -> container 8080  (port publish)

Host mode:
  app listens :8080 -> host :8080 directly
  no host 18080 -> container 8080 mapping via -p
~~~

**Port conflict:** If another host process or another host-mode container already listens on TCP/8080 on the same local address, the new app may report `EADDRINUSE`/bind failure. Inspect `ss -ltnp` on the Linux host and container logs rather than blaming DNS/MTU.

### 4.3. Loopback in Host Mode

In native Linux Docker Engine host mode, the container process shares the host network namespace, so `127.0.0.1` inside the process is **host** loopback at the network layer. This differs from `bridge`, where container `127.0.0.1` is container loopback.

However, **do not apply this Linux fact to Docker Desktop on Windows/macOS**: host networking on Docker Desktop, where supported, operates through Desktop's backend, has limits at TCP/UDP connectivity, and does not give containers full direct access to every host interface/L2 as on native Linux. Opt-in conditions and compatibility vary by Desktop version. Check docs/versions and measure on the actual system before applying native Linux expectations.

### 4.4. Trade-Offs of Host Networking

**Potential benefits:** removes bridge/NAT hops, easier correlation with host sockets/routes for certain workloads, fewer mapping mistakes. **Trade-offs:** reduces network isolation, consumes host ports, makes running multiple instances on the same port difficult, and directly impacts host firewall exposure and policy.

Never “fix” bridge networking by switching all services to host mode: doing so invites port collisions and unintended service exposure. Weigh security, deployment model, load balancing, and rollback.

### 4.5. Compose Host Network Is Not a DNS Fix Tool

A Compose service can set `network_mode: host` on supported platforms. When it does, it leaves the user-defined bridge DNS model and will no longer resolve `api` via Docker embedded DNS like a bridge service. If the app relies on internal `http://api:8080`, switching one service to host mode can **break service-name discovery** or alter expected namespace sharing. Never change `network_mode` without reviewing target addresses, DNS, firewalls, and port collisions.

## 5. Docker Desktop: Bridge and Host Include a VM/WSL Layer

### 5.1. Docker Desktop Is Not Native Linux Docker Engine on Windows/macOS

~~~text
Windows/macOS CLI
      |
Docker Desktop backend
      |
Linux VM / WSL 2 environment
      |
Docker Engine bridge / container netns
      |
Desktop networking, port forwarding, NAT
      |
Windows/macOS physical adapter / VPN / firewall
~~~

Docker Desktop's Linux Docker Engine usually runs **inside a Linux VM/WSL2 backend**, so Docker bridge IPs are not necessarily directly routable from the Windows/macOS host like native Linux. Host access to containers normally uses **published ports**; do not ping `172.18.0.6` from Windows and declare the container lacks networking.

On Windows, also distinguish **Linux containers** from **Windows containers**: network drivers and host/overlay support cannot be assumed identical. This lesson focuses on Docker Engine's Linux container model; for Windows containers/HNS, verify that specific driver and backend.

### 5.2. VPN and Docker Desktop Have Two Routing Layers

A Windows host may reach internal resources over corporate VPN while a Desktop Linux container times out due to:

- Container DNS missing VPN split DNS/NRPT.
- Linux VM/WSL backend having different routes/DNS from the Windows host.
- VPN client disallowing NAT/forwarded packets from guests.
- Different proxy/`NO_PROXY` settings across CLI, daemon, container, and application.
- Windows/Hyper-V/endpoint-security firewalls blocking VM-originated flows.
- Lower MTU from tunnel/NAT overhead.

Never set Docker DNS to a public resolver if internal names require split DNS. If Docker CLI runs on Windows targeting a remote daemon, `docker network inspect` reflects the **daemon host**, not routes/adapters on the Windows laptop running the CLI.

### 5.3. Host Networking on Desktop Must Be Verified

Some Docker Desktop versions support host networking for Linux containers when explicitly enabled and subject to Desktop limits. Key diagnostic reminders:

- Do not assume it lets containers see/change IPs of all physical adapters or arbitrary L2 protocols.
- It may operate via L4/TCP/UDP and backend forwarding, unlike a native Linux network namespace.
- `-p` does not turn into a bridge NAT mapping when host mode is chosen.
- IPv4/IPv6, Enhanced Container Isolation, rootless, or Windows-container compatibility vary by version/config.
- Always **test the actual TCP/UDP flow** and record Desktop/Engine version, backend, and host OS.

Never turn on host networking as a quick fix for port-mapping issues; it alters the threat model and may still fail VPN/DNS policies.

## 6. Overlay in Docker Swarm: Logical Network Across Multiple Nodes

### 6.1. Distinguish Underlay from Overlay

~~~text
Node A (underlay 192.0.2.11)         Node B (underlay 192.0.2.12)
  Service task A                       Service task B
  overlay IP: 10.0.2.10                overlay IP: 10.0.2.20
        |                                     ^
        v                                     |
  Overlay endpoint                       Overlay endpoint
        |                                     ^
  VXLAN encapsulation --- underlay IP network --->
             usually UDP 4789 (default Swarm data path)
~~~

**Underlay** is the real IP network between Docker nodes (LAN/cloud/VPN): it must have routes and permit required traffic. **Overlay** builds a logical network allowing tasks on different nodes to communicate by overlay IP/service discovery without exposing underlay IPs directly to applications.

Do not conflate:

- Docker `overlay` driver in **Swarm**.
- Kubernetes VXLAN bridge/CNI overlays.
- VPN overlay networks (WireGuard, Tailscale, enterprise) called overlays broadly.
- The `ingress` overlay serving published-port routing mesh vs. user-defined service-to-service overlays.

### 6.2. Docker Swarm Service-to-Service Overlay

A Swarm service attached to a shared user-defined overlay network can call another service by name via Docker service discovery, typically using a virtual IP (VIP) or DNS round-robin (DNSRR) depending on endpoint mode.

~~~text
Service front (task on Node A)
   |
   | lookup "api" on app-overlay
   v
Docker DNS service discovery
   |
   +-- VIP (default for many Swarm services)
   |       |
   |       +-- L4 load distribution to api tasks
   |
   +-- DNSRR if service configured endpoint-mode dnsrr
           |
           +-- name resolves to matching task IPs
~~~

Do not claim “task B isn't returned by DNS” when the service name resolves to a **VIP instead of container/task IPs**; that can be proper behavior for its endpoint mode. When a task dies/restarts, task IPs can change; service names/VIPs stay stable as designed.

### 6.3. Overlay Does Not Automatically Link Two Standalone Docker Hosts

Two Linux Docker Engines not in the same Swarm that each create a network named `app-overlay` **do not share an overlay**. Docker Engine's overlay driver normally requires Swarm mode and Swarm-managed networks/endpoints. Standalone containers joining a Swarm overlay require the network to be **`attachable`** under suitable conditions; unrelated hosts cannot join automatically.

With Docker Compose on a **single host**, the `bridge` driver is usually appropriate. Docker Compose does not deploy cross-host overlays by itself; `docker compose up` does not launch a Swarm scheduler and overlay. Swarm services are deployed and managed via Swarm mechanisms.

### 6.4. Overlay Control Plane and Data Plane

In standard Docker Engine Swarm setups, separate port groups by role:

| Default port/protocol | Common role | Notes |
| --- | --- | --- |
| TCP 2377 | Swarm cluster management/control (especially to managers) | Never open to public Internet; restrict strictly to trusted nodes/managers. |
| TCP/UDP 7946 | Node discovery/gossip communication between Swarm nodes | Membership traffic differs from app data. |
| UDP 4789 | VXLAN overlay data path between nodes | Subject to firewalls/NAT/MTU/underlay; data-path port can be customized. |

These are **common defaults**, not universal across every deployment. Security groups, host firewalls, VPNs, and routing must match **actual underlay addresses and ports configured for the cluster**. Opening UDP 4789 to the entire Internet is a security risk; allow only authorized node peers.

### 6.5. A Healthy Swarm Does Not Prove the Overlay Data Plane Is Healthy

Common scenarios:

- `docker node ls` shows nodes `Ready`, yet VXLAN UDP between nodes A and B is dropped by a firewall.
- Manager/control ports work and gossip membership succeeds, yet app packets hit a PMTU black hole.
- Task A and task B on the same node communicate fine; when the scheduler places B on another node, TCP times out.
- DNS returns the right VIP, yet backend tasks aren't listening on the right port.
- Service is published on the host, and ingress routing mesh requests behave differently from internal overlay requests.

Therefore compare **same-node vs. cross-node** and separate internal service-to-service traffic from ingress published ports.

### 6.6. Overlay Encryption and Overhead

A Docker overlay can be created with dataplane encryption on supported platforms; verify OS/version support and mechanics. Encryption increases CPU/overhead and shrinks usable MTU; never assume a 1500-byte Ethernet underlay carries full 1500-byte inner overlay TCP payloads.

When the underlay also traverses VPN/encapsulation (IPsec, WireGuard, GRE, VLAN stacking), check **Path MTU**, inner/outer headers, ICMP fragmentation-needed/Packet Too Big, and retransmissions. Never raise Docker overlay MTU arbitrarily to test; adjustments require an owner, measurements, and rollout/rollback.

## 7. Overlay Service Network Differs from Swarm Ingress Routing Mesh

### 7.1. Two Paths to a Swarm Service

~~~text
(1) Service-to-service inside overlay "app-overlay"

    Front task on Node A -- overlay/VIP/DNS --> API task on Node B
             |                                    ^
             +------ logical overlay dataplane ---+

(2) External client calling published port

    Client --> Node A:publishedPort (Node A may hold no task)
                         |
                    ingress routing mesh
                         |
                 API task on Node B
~~~

Both rely on Swarm networking, yet **origin, published port, VIP/endpoint, and network** differ. A successful `front → api:8080` call inside the overlay is not equivalent to testing `client → nodeA:18080` via ingress.

### 7.2. Ingress Publishing

Swarm routing mesh, by default for standard published ports, allows any Swarm node to accept the published port and forward to a task running on another node. Consequently:

- **A node without a task** can still accept `nodeIP:publishedPort` when ingress routing mesh is configured and working.
- TCP connections arriving at one node may be forwarded to a backend task on another node; the backend will not necessarily see the original client source IP as in a direct connection.
- A multi-replica Swarm service can load-balance via VIP/ingress, while internal service discovery uses the overlay and endpoint mode.
- Never conclude “Node A answered, so task A runs on Node A” solely from a published port.

Check `docker service ps` for task placement, `docker service inspect` for published-port mode, and `docker network inspect` to distinguish the `ingress` network from application overlays.

### 7.3. Publish `mode=host` Differs from Docker `host` Network Driver

A Swarm service can **publish a port with `mode=host`**. That is a **service port publishing mode**; it does not mean the task uses Docker `--network host`.

~~~text
Swarm publish mode=ingress:
  Client -> Node A:18080 -> routing mesh -> task on Node B (if healthy)

Swarm publish mode=host:
  Client -> Node B:18080 -> task published directly on Node B
  Node A without a matching task will normally not listen on that port.

Docker Engine container --network host (native Linux):
  App listens directly inside host network namespace.
  No Docker bridge port-mapping used.
~~~

When publishing `mode=host` on a fixed port with multiple replicas per node, **port scheduling/conflict constraints** apply; never switch blindly to `ingress` mode just to dodge conflicts when routing mesh, source IP preservation, or client affinity has specific requirements.

### 7.4. Never Infer Publishing from Dockerfile `EXPOSE`

Across Docker Swarm/Compose/Engine, `EXPOSE 8080` is solely metadata—it does not configure inbound routers, ingress, or host ports. Always inspect **service ports/publish specs**, task listeners, and actual firewalls.

## 8. Procedure to Identify the Right Network Before Diagnosing

### 8.1. Confirm Which Docker Daemon the CLI Is Talking To

~~~bash
docker version
docker context show
docker info --format '{{.ServerVersion}} {{.OperatingSystem}} swarm={{.Swarm.LocalNodeState}}'
~~~

Notes:

- `docker context` can target a **remote daemon**. Your CLI laptop's adapters are not necessarily the adapters of the host running containers.
- `docker version` prints Client and Server separately; networking behavior lives in the **server backend**, not just the CLI version.
- `Swarm.LocalNodeState=inactive` (where supported) indicates this daemon is not running Swarm, so do not expect Swarm overlays.
- If `docker info` hits permission denied or daemon unreachable, that is a telemetry-access blocker; **it does not** prove containers lost networking.

Never paste daemon/context configs containing credentials or internal endpoints into public tickets.

### 8.2. List Networks, Drivers, and Scopes

~~~bash
docker network ls
docker network ls --filter driver=bridge
docker network ls --filter driver=overlay
~~~

Hypothetical example:

~~~text
NETWORK ID   NAME             DRIVER     SCOPE
c9d3...      bridge           bridge     local
a08f...      app_default      bridge     local
9b67...      host             host       local
4f12...      ingress          overlay    swarm
92dd...      app-overlay      overlay    swarm
~~~

Not every Engine shows all five rows: non-Swarm daemons lack `ingress`/`overlay` objects; Docker Desktop/Windows backends have different drivers/objects. Matching **names** on two Docker daemons do not make them one connected network.

### 8.3. Inspect Network Metadata for the Assigned Network

~~~bash
docker network inspect app_default
docker network inspect --format '{{.Name}} driver={{.Driver}} scope={{.Scope}} internal={{.Internal}} attachable={{.Attachable}} ingress={{.Ingress}}' app_default
~~~

Key fields to inspect:

| Field | Question |
| --- | --- |
| `Driver` | `bridge`, `host`, `overlay`, or another driver? |
| `Scope` | `local` or `swarm` network? |
| `IPAM.Config` | Which subnet/gateway is allocated; does it collide with host/VPN subnets? |
| `Internal` | Is external connectivity restricted by config? |
| `Attachable` | Can standalone containers attach to overlay (when Swarm is active)? |
| `Ingress` | Is the network used for Swarm ingress routing mesh? |
| `Containers`/endpoints | Which container IDs, IPs, and attachments appear? |
| `Options` | Bridge name, MTU/gateway options, driver-specific fields (if present). |

`docker network inspect` can reveal internal topology/IPs; restrict output to the authorized network and scope. Never treat `Network Internal: true` as “network broken”: it may be intentional egress isolation.

### 8.4. Which Network Is the Container Attached To?

~~~bash
docker ps --format 'table {{.Names}}\t{{.ID}}\t{{.Status}}\t{{.Ports}}'
docker inspect --format '{{.Name}} netmode={{.HostConfig.NetworkMode}}' api
docker inspect --format '{{json .NetworkSettings.Networks}}' api
docker port api
~~~

`api` is an illustrative container name/ID; substitute an authorized container. `NetworkSettings.Networks` lists networks, IPs, and aliases; `HostConfig.NetworkMode` distinguishes `host`, `bridge`, network name, or special modes. For Swarm tasks, also run `docker service inspect`/`docker service ps` rather than inspecting only one container.

`docker port api` prints published port mappings when applicable. An empty mapping **does not** mean container-to-container on the same bridge cannot communicate; and host mode does not use bridge-style port publishing.

### 8.5. Compose Service vs. Container Name

~~~bash
docker compose ps
docker compose config --services
~~~

`docker compose config --services` lists service names without dumping full configs that may contain secrets. Compose project names/network aliases can differ across deploys, working directories, or project flags. A container named `api-1` does not automatically carry that DNS alias on another network; check actual attachments and DNS on the shared network.

### 8.6. Swarm Metadata and Task Placement

On a Swarm-enabled daemon with appropriate permissions:

~~~bash
docker node ls
docker service ls
docker service ps api
docker service inspect api
docker network inspect app-overlay
~~~

Notes:

- `docker node ls` and some service commands require Swarm manager access.
- `docker service ps api` shows tasks/nodes/states; it does not describe packet paths directly.
- `docker service inspect api` reveals endpoint mode, network attachments, and service published ports.
- Tasks can reschedule and change IPs; record timestamps and live task IDs during measurement.
- Never deploy/redeploy a service just to force a task onto another node without approval.

## 9. Observing Reality Inside the Container: IP, DNS, Route, and Listener

### 9.1. Running Read-Only Tools Inside an Authorized Container

If the image/container has a shell/matching tools and you have permission:

~~~bash
docker exec api sh -c 'ip -br addr; ip route; cat /etc/resolv.conf'
docker exec api sh -c 'getent hosts db || true'
docker exec api sh -c 'ss -ltn || true'
~~~

`docker exec` spawns **a new process inside the container** even for read-only commands; it may be unsuitable for locked-down/distroless/production containers, and not every image has `sh`, `ip`, `getent`, or `ss`. Never install packages into a running container or restart it just to gain diagnostic tools. When tools are absent, rely on inspect metadata, logs/counters, or approved host-side observation tools.

In `host` network mode, `ip addr`/`ip route` inside a Linux container reflect the host netns; never see host `eth0` and conclude the container is “on bridge.”

### 9.2. Do Not Misuse `localhost`

~~~text
Container bridge:
  127.0.0.1:8080 -> that container itself.
  api:8080       -> container/service on shared Docker network.

Docker Linux host mode:
  127.0.0.1:8080 -> host network namespace.

Docker Desktop:
  host localhost forwarding/published ports depend on backend.
  Never claim every container can reach the host at 127.0.0.1.

Swarm:
  api:8080 may resolve VIP/tasks inside overlay.
  NodeIP:publishedPort may traverse ingress/host publish.
~~~

If container A calls `http://localhost:5432` when the database lives in container B on a bridge, A is calling **A itself**, not B. Fix the hostname/DNS/network attachment rather than reflexively switching bridge to host mode.

### 9.3. Separating DNS Failures from TCP Failures

Using the **right container/distro**, authorized hostname, and port:

~~~text
Test A: what IP does "api" resolve to?
Test B: is there a route to the returned IP?
Test C: does TCP connect to IP:8080 succeed?
Test D: do HTTP/gRPC return expected status, hostname, and protocol?
~~~

Example when `curl` exists inside the container:

~~~bash
docker exec web sh -c 'getent hosts api'
docker exec web sh -c 'curl -sS --connect-timeout 3 --max-time 8 http://api:8080/health'
~~~

If hostname `api` fails to resolve, check shared network, aliases, and Docker DNS. If it resolves yet gets `connection refused`, prioritize listener/port/process or firewall reject. If it times out, inspect routing/firewall/overlay/return path rather than naming root cause from timeout alone.

If HTTP returns 404/403, packets already reached an HTTP endpoint in that test; read app routing/auth logs rather than editing DNS when DNS resolved properly. For gRPC, check TCP/TLS/HTTP2 and `grpc-status` in trailers when present, not just HTTP status.

### 9.4. Network Namespace and Service Ports

In bridge mode, a container typically has interface `eth0` and a default route via the bridge gateway. On the same bridge, peer traffic travels directly across the bridge rather than through host published ports. The app inside the container must listen on an appropriate address:

~~~text
Listen 127.0.0.1:8080:
  Container itself can call localhost.
  Other containers calling containerIP:8080 may get refused/timeout.

Listen 0.0.0.0:8080:
  App listens on all IPv4 interfaces in container netns.
  Docker network/firewall/policy can still block peers/host/LAN.
~~~

An IPv6-only `[::]:8080` listener may or may not accept IPv4 depending on socket options; test directly. Never switch bind to `0.0.0.0` while forgetting authentication, security groups, or public published-port exposure.

## 10. Bridge Path: Observing veth, Routes, NAT, and Host Firewalls

### 10.1. On a Native Linux Docker Host

When authorized on the Linux host with read permissions:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -br link
ip route
ip -s link
bridge link
ss -ltn
~~~

Record:

- Which real uplink interface (`eth0`/`ens...`), its state, and IP?
- Do `docker0` and `br-...` bridge interfaces exist?
- Which veth peers connect to the corresponding bridge?
- Does the host have a route to the container subnet (e.g. `172.18.0.0/16`)?
- Does `docker inspect` confirm the container attaches to the right network?
- How is the host port listening/forwarding?

**Never guess `br-...` IDs by eye** when a host carries multiple bridges; use `network inspect`/driver options and interface mappings. Some engines use the nftables backend or other models; if `iptables -t nat` lacks familiar chains, never assume Docker isn't NATing.

### 10.2. Port Mappings and Policy

~~~bash
docker port api
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Then inspect host firewall/NAT using the system's tools and permissions:

~~~bash
# Read-only commands; do not modify rules:
sudo iptables -t nat -S
sudo iptables -S
sudo nft list ruleset
~~~

These commands can print large rulesets and sensitive details; select relevant excerpts for the investigation. Docker networking, host firewalls, nftables, `iptables-legacy`, and cloud security groups have version-dependent ordering/semantics. Never add `ACCEPT`/`DOCKER-USER` rules or delete NAT chains before proving root cause.

**Security risk:** A published port bound to `0.0.0.0` can be reachable externally per Docker/firewall rules even if the host firewall UI looks restrictive. Test from an **authorized external source** and inspect host/cloud policies rather than relying solely on local listener lists.

### 10.3. Container → Host Gateway

A bridge container calling `127.0.0.1` loops back to **the container**, not the host. A host service needs:

- A bind IP reachable by containers (e.g. bridge gateway/host interface), if design permits.
- Matching routes and firewall rules for the container subnet source.
- If using alias `host.docker.internal`, verify it is supported/configured in that environment.
- Do not call the host via public/VPN IPs if policies block hairpin/self-connect.

Conversely, a host calling the container bridge IP works on native Linux yet from another Windows/macOS machine normally requires a published host port; Docker Desktop uses a VM backend lacking the same L3 routing as a Linux host.

### 10.4. Docker Subnet Overlapping VPN/LAN

Example:

~~~text
Docker bridge subnet: 172.20.0.0/16
Corporate VPN route:  172.20.0.0/16
Internal destination: 172.20.8.10
~~~

The host may pick the **on-link Docker bridge route** instead of the VPN to the corporate host due to prefix/metric collision. Result: Windows/host or container cannot reach the corporate service even though DNS returns `172.20.8.10`.

Investigation steps:

1. Record Docker network `IPAM.Config`, host route table, and VPN routes.
2. Run `ip route get <actual-internal-ip>` on the Linux host and inside the exact container.
3. Inspect selected source IP/interface/next hop and neighbors/ARP if needed.
4. Compare with VPN connected/disconnected **only if approved**; never disable VPN policies reflexively.
5. Once subnet overlap is proven, plan an **IPAM/subnet change** with the owner. Changing network subnets can require recreating networks/containers and cause downtime—it is not a simple “live” edit.

Do not blame every VPN timeout on Docker DNS; always check route prefixes.

## 11. Swarm Overlay: Test the Underlay Before and Alongside the Data Plane

### 11.1. Control Plane Does Not Substitute for UDP Data Plane

On each involved node:

- Verify **underlay IPs/sources** of nodes and routes between them.
- Verify nodes recognize each other in cluster membership.
- Verify firewalls/security groups permit Swarm ports for the **right peers and directions** per design.
- Verify the UDP dataplane (usually `4789/udp`) actually passes the underlay, not just `2377/tcp`.
- Confirm which nodes run tasks A and B and that they share the **same overlay network ID**, not merely the same network name on two disconnected daemons.

A passing TCP test to `2377` does not prove the VXLAN UDP dataplane works. Conversely, sending UDP and getting no reply **does not automatically prove a firewall drop** if no listener/protocol response exists; use captures/counters and protocol-valid tests.

### 11.2. Same-Node vs. Cross-Node Is a Crucial Control Comparison

Suppose services `front` and `api` sit on user overlay `app-overlay`:

~~~text
Scenario A:
  front task and api task both on Node A -> PASS

Scenario B:
  front task on Node A, api task on Node B -> TIMEOUT
~~~

This pattern points toward **cross-node underlay/VXLAN/MTU/firewall**, yet is not enough to prove an overlay driver bug: the task on Node B could also not be listening, Node B's firewall may differ, disk/CPU may be saturated, or the backend service isn't ready. Inspect task IPs, endpoint mode, listeners, and node logs at the same timestamp.

### 11.3. Overlay Underlay and MTU

~~~text
Inner TCP/IP packet (container A -> container B)
    |
    +--> Overlay encapsulation (VXLAN over UDP/IP)
             |
             +--> Underlay physical/VPN IP path
                      |
                      +--> Node B decapsulation
                                |
                                +--> Inner packet to task B
~~~

Inner packet size must fit within path MTU minus encapsulation overhead. If the underlay traverses a VPN/tunnel with lower MTU, blocked inner ICMP/PMTUD lets small packets pass while large payloads stall.

Signals to observe:

- TCP connect/small health checks succeed, large responses time out.
- Retransmissions spike around a specific payload size.
- IPv4 ICMP Fragmentation Needed / ICMPv6 Packet Too Big is filtered.
- Underlay ingress/egress counters, encapsulated UDP packets failing to reach the peer node.
- Overlay encryption increasing overhead, CPU/pps bottlenecks.

Never guess a “standard” MTU for every Swarm; inspect underlay IP family, VLAN/VPN, encryption, Docker network MTU, and PMTU. Changing MTU/container networks may require a recreate rollout with testing/owner/rollback.

### 11.4. Bounded Capture Window When Authorized

When authorized with `tcpdump` on the **real Linux node**, e.g. capped at 100 packets:

~~~bash
# Underlay dataplane is usually UDP 4789; run only on authorized nodes.
sudo tcpdump -i ens160 -nn -s 128 -c 100 'udp port 4789'

# Control/gossip, if checking membership for a specific node pair.
sudo tcpdump -i ens160 -nn -s 128 -c 100 'tcp port 2377 or tcp port 7946 or udp port 7946'
~~~

Replace `ens160` with the cluster's actual underlay interface/VRF/tunnel and port; some deployments customize the data-path port. `tcpdump` requires privileges and can reveal sensitive metadata. If workloads send no traffic during the capture, seeing no VXLAN UDP is **normal**—never declare the dataplane down.

Inside a container/task on each node you can capture inner TCP if permitted; on node underlays you capture outer VXLAN. The two captures carry **different source/destination addresses and packet sizes**—never compare them mechanically using raw container IP strings.

### 11.5. Pinpointing the Failing Layer

| Observation | Hypothesis | Verification step |
| --- | --- | --- |
| Container A emits SYN to task B, Node A has no outbound VXLAN UDP | Overlay forwarding/NAT policy or wrong capture point | Task/endpoint ID, underlay interface/port, logs/capture completeness. |
| Node A sends VXLAN, Node B does not receive | Underlay firewall/VPN/route/MTU or wrong Node B capture | Node pair, outer IP/port, firewall counters/captures at each leg. |
| Node B receives VXLAN, task B sees no inner SYN | Overlay decapsulation/endpoint/container firewall or missed capture | Overlay membership/task route, node kernel/daemon logs. |
| Task B receives SYN, no SYN-ACK | Listener, guest local firewall, backlog, app process | `ss` inside task, service logs, backend packet capture. |
| SYN-ACK from B, A does not receive | Return overlay/underlay route or incomplete captures | TCP tuples/timestamps and bidirectional captures. |
| TCP PASSES, HTTP 502/504 | L7 proxy/upstream/backend | HTTP traces, gRPC status, request ID/timeout budget. |

Compare **inner** vs. **outer** IPs, encapsulation, and NAT; never blame a firewall just because UDP isn't visible on `ens160` if real traffic flows over `bond0` or another tunnel.

## 12. Host Mode: Identifying Port Conflicts, Sources, and Security

### 12.1. Observation Commands on Native Linux Host

~~~bash
ss -ltn
ss -tun
ip -br addr
ip route
docker inspect --format '{{.Name}} mode={{.HostConfig.NetworkMode}}' api
~~~

If container `api` uses host mode and reports “address already in use,” check host ports before changing networks. A host-mode container binding `0.0.0.0` listens directly across all host interfaces; check host firewalls, external ACLs, and service authentication.

### 12.2. Errors Caused by Misunderstanding `-p`

~~~text
Operator expects:
    host 18080 -> app 8080 inside host-mode container

Actual native Linux host mode:
    No bridge port mapping.
    App listens on :8080 on the host, not :18080.

Observed error:
    curl http://host:18080 -> connection refused
    curl http://host:8080  -> may succeed (if bind/policy right)
~~~

This is a **port-publication configuration error**, not a broken TCP stack. Never keep adding `-p` flags to host mode. Fix Compose/service exposure per requirements and security after approval.

### 12.3. Rootless and Other Network Drivers Must Be Checked Separately

Rootless Docker uses user namespaces and its own networking/forwarding stack (via RootlessKit/`slirp4netns` or variants), so bridge/host and port accessibility carry **caveats** compared to rootful native Docker. Never assume rootless host networking “shares the physical host netns and binds every interface.” Check engine mode and version docs before assuming source/port semantics.

## 13. Notes for Kubernetes, containerd, and Other Tools

The word **overlay** appears widely in Kubernetes CNI, SDN, and VPNs, yet Docker Swarm `docker network inspect overlay` rules do not automatically apply to pod networking:

- Kubernetes Pods usually get their own CNI IPs; Pod-to-Pod paths, `NetworkPolicy`, and Service/`ClusterIP` managed by CNI/`kube-proxy`/eBPF differ from Docker Swarm VIPs.
- A cluster may use VXLAN/encapsulation without any Swarm overlay object; inspect CNI mode, pod netns, and node routes.
- `hostNetwork: true` in Kubernetes resembles sharing the node network namespace, yet Pod/Node scheduling, DNS policies, and port conflicts require separate verification—do not treat it as the Docker `host` driver.
- If the user is actually debugging Kubernetes, never apply `docker service ps` or Swarm port 4789 blindly; verify CNI-specific underlay ports and encapsulation.

This lesson focuses on **Docker Engine/Compose/Swarm**; other technologies are mentioned solely to prevent misapplying assumptions across environments.

## 14. Step-by-Step Isolation Workflow from Symptoms to Fault Point

### Step 1 — Record the Flow Instead of Saying “Docker Lost Network”

For example: “`web` in Compose `store-a` cannot call `http://api:8080/health` at 10:20; DNS `api` returns `NXDOMAIN`,” or “Swarm `front` task on Node A times out calling `api:8080` task on Node B, while both tasks on Node A succeed.”

Record container/service names, endpoints, real IPs, protocol/port, nodes, timestamps, and deploy state. Never use `ping` to an unverified IP as the sole success criterion.

### Step 2 — Check Daemon and Network Driver

Run `docker context show`, `docker version`, `docker network ls`, and `docker network inspect <actual-network>`. Confirm local bridge, native Linux host, Swarm overlay, or Docker Desktop VM. If context targets a remote daemon, never use your laptop's routes to represent the Docker host.

### Step 3 — Verify Network Attachments

`docker inspect` or `docker service inspect` for network IDs, aliases, container/task IPs, endpoint modes, and published ports. If two services share no network, never assume Docker DNS resolves them for each other.

### Step 4 — Check Resolver from the Exact Source

Inside an authorized container/guest inspect `/etc/resolv.conf` and `getent hosts <name>`; for Swarm check VIP/tasks and endpoint mode. Distinguish `127.0.0.11` from host/VPN DNS. Confirm whether the app uses its own proxy/DNS.

### Step 5 — Check Route/Source and Listener

Inside Linux containers run `ip route get`, `ss -ltn` if present. On Linux hosts use `ip route`, `ss`, and real network namespaces. In host mode, check ports directly on the **host** rather than expecting port mappings.

### Step 6 — Check Published Ports/NAT/Firewalls

`docker port` for mappings where applicable, `docker inspect` for host bindings, and `docker service inspect` for Swarm publish mode. Check host firewall/NAT, cloud ACLs, and app binds. A published port pointing to container port 8080 while the app listens only on `127.0.0.1` inside the container remains unreachable.

### Step 7 — Separate Same-Host from Cross-Node

If bridge: test peers on the same user-defined bridge. If overlay: compare same-node vs. cross-node; under Swarm distinguish ingress vs. service-to-service. If cross-node fails, check underlay UDP/MTU/ACLs and worker placement.

### Step 8 — Correlate DNS, TCP, TLS, and HTTP/gRPC

DNS passing proves only that the name returned an IP in that probe. TCP connect passing does not prove TLS/SNI. HTTP 502/504 can come from proxy upstreams; gRPC has its own `grpc-status`. Never let one metric explain every layer.

### Step 9 — Capture Evidence in the Right Window

Record timestamps/timezone, counter deltas, Docker/host/guest logs, TCP sockets, CPU/disk if relevant, and bounded packet captures on the exact interfaces. With overlay, compare **inner** TCP at the task against **outer** UDP on node underlay; with bridge NAT, compare pre/post-SNAT sources.

### Step 10 — Conclude with Confidence Levels

Create an **observed / hypothesis / not proven** table and design a control test to rule out alternatives. Change network/subnet/publish mode/firewall/Swarm settings only with owner, approval, baseline, and rollback. Never run `docker network prune`, restart the Docker daemon, or redeploy entire stacks by guesswork.

## 15. Scenario A — Compose `web` Cannot Resolve `api` Because of Different Bridges

**Simulated context:** `web` belongs to Compose project `store-a`, `api` belongs to project `store-b`. The two projects created separate user-defined bridges. From `web`, `getent hosts api` returns no service IP.

**Evidence-backed diagnosis:**

1. `docker network ls` shows two local bridges `store-a_default` and `store-b_default`.
2. `docker inspect` confirms `web` attaches only to network A and `api` only to network B.
3. Embedded DNS `127.0.0.11` inside `web` holds no `api` alias on a shared network.
4. Because the DNS name did not resolve, you cannot conclude TCP/8080 is blocked by a firewall.
5. If both apps must talk, design a **shared network**, appropriate aliases, security policies, and ownership—never use `--network host` just to strip isolation.

**Conclusion:** network attachment/DNS scope is the fitting cause. A user-defined bridge name on one host does not automatically create a global network across Compose projects or Swarm.

## 16. Scenario B — Container Listens on Loopback, Published Port Still Refused

**Context:** container `api` on bridge, host publishes `18080:8080`. Inside container `curl 127.0.0.1:8080` succeeds, yet from host `curl localhost:18080` fails.

**Checks:**

- `docker port api` confirms the real published mapping.
- `ss -ltn` inside the container shows `127.0.0.1:8080` instead of container IP/`0.0.0.0`.
- Other containers calling `api:8080` fail too, supporting the loopback-bind hypothesis.
- Checking host firewall/NAT is still warranted if the listener were valid, though here app bind is the clear signal.
- Never treat `EXPOSE 8080` metadata as proof the app listens on all interfaces.

**Conclusion:** listener binding fails to match peer-access requirements. Update app bind on the right network **alongside authentication/firewalls** and redeploy controllably rather than adding `-p` flags or changing drivers.

## 17. Scenario C — `--network host` Renders `-p` Ineffective

**Context:** native Linux Docker Engine container runs in host mode; app listens on `:8080`. On-call expects `-p 18080:8080` to let remote machines connect on `:18080`. Result: `:18080` refused, `:8080` has a listener.

**Analysis:**

- `docker inspect` shows network mode `host`.
- `ss -ltn` on the host shows the app listening directly on TCP/8080.
- `docker port` has no matching bridge NAT mapping.
- Another host process might occupy `:8080`, triggering bind errors if a new app uses the same port.
- Host firewalls/cloud ACLs apply directly to port `:8080`.

**Conclusion:** this is confusing **host driver vs. bridge published ports**, not broken DNS or overlay. Design listening/exposure ports properly; never use host mode just to skip debugging NAT.

## 18. Scenario D — Windows Docker Desktop Cannot Ping Bridge IP

**Context:** Linux container runs via Docker Desktop Windows/WSL 2 backend with `172.18.0.6`. `curl.exe http://localhost:18080` from Windows PASSES, yet `ping 172.18.0.6` from Windows FAILS.

**Interpretation:**

- The bridge IP exists **inside Docker's Linux backend**; Windows does not necessarily have a direct L3 route to that subnet.
- Port publishing/forwarding already allows HTTP on host localhost, which is a different path from `Windows→containerIP`.
- ICMP Echo may follow different paths or be filtered vs. TCP; ping failing does not contradict HTTP success.
- If LAN access is needed, check host bindings, Windows firewall, Docker Desktop forwarding, and security policies; localhost PASS does not imply LAN PASS.

**Conclusion:** Windows failing to ping private bridge IPs can be normal Docker Desktop behavior. Do not add manual routes to the VM bridge subnet without understanding topology and governance.

## 19. Scenario E — Docker Bridge Subnet Overlaps VPN Route

**Context:** corporate VPN requires `172.20.0.0/16`; a Docker user-defined bridge also uses `172.20.0.0/16`. Container calls to `172.20.8.10:443` time out after deploying the new setup.

**Measure:**

1. `docker network inspect` confirms real bridge subnet/IPAM.
2. Linux host `ip route get 172.20.8.10` and in-container `ip route get 172.20.8.10`.
3. VPN routes and split-tunnel policies, interface metrics, ARP/neighbor behavior.
4. DNS `172.20.8.10` may be completely right while the on-link Docker bridge route steals traffic.
5. Prepare an owner-led IPAM change plan and rollback if prefix overlap is confirmed; changing bridge subnets may require recreating containers.

**Conclusion:** **route prefix overlap** fits much better than “VPN DNS wrong” when both record and endpoint match. Never disable VPN policies or mass-edit routing tables to dodge a conflict.

## 20. Scenario F — Swarm Same-Node PASS, Cross-Node Timeout

**Context:** `front` and `api` share `app-overlay`. When the scheduler places both tasks on Node A, HTTP/8080 PASSES. When `api` sits on Node B, `front` times out.

**Layered analysis:**

- `network inspect` confirms shared overlay ID/scope and proper task attachments.
- Swarm membership stays Healthy/Ready, which does not prove VXLAN UDP flows between nodes.
- Confirm the `api` task on Node B actually listens on TCP/8080; inspect app health and CPU.
- Check Linux underlay routes, ACLs, and exact data-path port between nodes A and B; UDP 4789 is a common default yet may be customized.
- Also check MTU/encapsulation, encryption overhead, asymmetric routing, and host firewalls.
- Capture at A/B with exact UDP outer and TCP inner tuples during an authorized window.

**Conditional conclusion:** cross-node data-path failure is the strong hypothesis; **do not blame UDP 4789 specifically** without drop/capture evidence. Never open UDP 4789 to `0.0.0.0/0`.

## 21. Scenario G — Overlay Small Packets PASS, Large Responses Time Out

**Context:** health checks across a Swarm overlay PASS, yet returning large responses spikes TCP retransmissions/timeouts. The underlay crosses a VPN with lower-than-expected MTU.

**Investigation:**

1. Confirm traffic stayed on the same overlay/task/route rather than hitting another backend.
2. Measure inner packet sizes, VXLAN outer packets, and captures at source/destination.
3. Check outer path MTU, ICMP Fragmentation Needed / Packet Too Big, and policies.
4. Compare overlay encryption, VPN encapsulation, and NIC offload/capture artifacts.
5. Run bounded payload-size probes in an authorized lab; never create floods.
6. Only after isolating, consider lowering overlay/container MTU or fixing PMTUD/ICMP/underlay with the owner.

**Conclusion:** PMTU black hole is a strong candidate when a **size threshold** and matching packet evidence exist; “small health PASS, large file FAIL” alone is not enough (disk/app/backpressure can mimic that pattern).

## 22. Scenario H — Swarm Ingress Answers on a Node Without a Task

**Context:** service `api` has tasks only on Node B. Client connects to `NodeA:18080` and succeeds, leading on-call to think a task runs on Node A.

**Explanation:** if the published service port uses **ingress routing mesh**, Node A accepts the published port and forwards to the task on Node B. `docker service ps api` shows task placement; `docker service inspect api` shows published-port mode.

When switched to `mode=host` publishing in a suitable config, Node A without a task normally **does not** accept that port; that is different behavior, not broken ingress. Never flip publish modes in production casually, as doing so alters public endpoints, LBs, and traffic flows.

## 23. Scenario I — Swarm Service Name Returns VIP Instead of Task IP

**Context:** `getent hosts api` inside task `front` returns a logical IP differing from task IPs seen in inspect. On-call concludes Docker DNS is wrong.

**Analysis:**

- With `vip` endpoint mode, the service name resolves to a VIP rather than individual task IPs.
- Docker service load balancing distributes from the VIP across matching tasks.
- With `dnsrr` mode, the hostname resolves to multiple task IPs per endpoint mode.
- Always check `docker service inspect` and network/service attachments rather than comparing a single IP string.

**Conclusion:** a VIP differing from task IPs **can be right by design**. If DNS resolves yet TCP fails, check task listeners, overlay forwarding, and service endpoint health rather than editing DNS blindly.

## 24. Scenario J — Docker Desktop Host Reaches VPN, Container Cannot

**Context:** Windows host has corporate VPN, and Windows `curl.exe` to intranet PASSES; a Docker Desktop container fails to resolve FQDNs or resolves properly yet hits TCP timeouts.

**Two branches to separate:**

- **DNS fails:** inspect container DNS, `127.0.0.11`, upstream DNS, Docker Desktop/WSL backend, NRPT/split DNS, and app proxies.
- **DNS PASSES, TCP fails:** inspect `bridge NAT→Desktop VM→Windows VPN`, corporate policy toward guest-forwarded traffic, route overlap, firewalls, and return paths.

There is no basis to call it a “Docker Desktop networking bug” when the VPN client deliberately blocks forwarded guest traffic. Escalate for a security-approved solution rather than bypassing with arbitrary bridge/host modes.

## 25. Scenario K — Host-Mode Port Conflict and Service Exposure

**Context:** two containers configure `network_mode: host` on Linux, both wanting TCP/9090. The second container keeps restarting and logs `address already in use`.

**Measure:**

- `docker inspect` confirms both use host network mode.
- Host `ss -ltnp` shows one TCP/9090 listener.
- Logs show the second process failed to bind.
- Network firewalls may unintentionally allow port 9090 from LAN if the app binds `0.0.0.0`.
- There is no Docker bridge port remapping to expose container 2 on host `:19090` via `-p`.

**Conclusion:** host networking **shares the socket namespace and port space**, requiring unique ports, another driver, or a proxy per owner. Never just raise retry delays when the root cause is a port collision.

## 26. Scenario L — Reverse Proxy Returns 502 While Bridge Keeps Running

**Context:** `web` and `api` share a user-defined bridge. `getent hosts api` returns the right IP. Proxy `web` returns HTTP 502, while some other requests from `web` to `api` TCP/8080 succeed.

**Possibilities to inspect:**

- Proxy upstream config uses a different port from app listener or mismatches HTTP vs. HTTPS.
- `api` resets connections, crashes/restarts, or fails upstream TLS handshakes.
- Stale connection pools, overloaded backend processes, or tight timeout budgets.
- Container DNS after redeploy returned a new IP/task while proxy cached the old upstream IP.
- HTTP 502 is generated by the proxy; it does not automatically indicate a broken bridge dataplane.

**Probes:** correlate proxy access/error logs with API logs, `docker inspect`/container events, exact 5-tuples, TCP connects, TLS/gRPC protocols, and short packet captures if authorized. Never delete the Docker network to “fix” an unexplained 502.

## 27. Short Evidence-Based Decision Table

| Evidence at right source and timestamp | Inspect first | Must NOT infer |
| --- | --- | --- |
| `docker network ls` shows only local bridges | Local bridge/Compose | Swarm overlay is running |
| Two Compose services on different networks, name fails to resolve | Shared network/DNS alias | Firewall between two nodes |
| `nameserver 127.0.0.11` on user bridge | Docker embedded DNS | Container holds IP `127.0.0.11` on LAN |
| Service DNS PASSES, TCP refused | Listener/bind/port/reject policy | DNS is broken |
| Container loopback PASSES, peer container FAILS | Loopback bind/network attachment | Host port publish is always wrong |
| Host publishes `18080`, app listens `8080` | Mapping/NAT/firewall and app bind | App must listen on `18080` inside container |
| Linux host mode + `-p` ineffective | Host socket/port semantics | Docker bridge is missing rules |
| Docker Desktop Windows host cannot ping container IP | VM/routing backend; use published port | Container is definitely offline |
| Host VPN PASSES, container VPN FAILS | NAT/WSL/Desktop proxy, split DNS, guest policy | VPN server is definitely down |
| Bridge IPAM overlaps VPN subnet | Route overlap/IPAM | DNS A record is wrong |
| Swarm Ready, cross-node tasks time out | Underlay UDP/MTU/firewall or task B failure | Overlay data plane is definitely up |
| Same-node PASSES, cross-node FAILS | Cross-node forwarding/VXLAN | UDP 4789 is definitely blocked |
| Small responses PASS, large ones stall | MTU/PMTUD, loss, or app/storage | MTU is definitely broken |
| Node without task answers published port | Swarm ingress routing mesh | Task runs on the receiving node |
| Name returns VIP differing from task IP | VIP endpoint mode | Docker DNS is wrong |
| `Get-NetNat` shows no Docker Desktop NAT | VM/forwarding/HNS managed differently | No NAT exists |
| Service has `EXPOSE 8080` yet LAN cannot reach | Unpublished or firewall/bind | `EXPOSE` opens LAN ports automatically |
| HTTP 502/504 after TCP connect | Proxy/upstream/TLS/app/timeouts | Bridge definitely caused the fault |

## 28. Bridge/Host/Overlay Diagnostic Report Template

All values in this template are **hypothetical**, not real system logs.

~~~yaml
incident_id: NET-DOCKER-20261208-010
lesson: "Distinguishing Bridge, Host, and Overlay Networks by Active Environment"
status: investigating
incident:
  symptom: "Service front times out when api task runs on another node"
  first_seen_at: "2026-12-08T10:20:00+07:00"
  affected_scope: "app-overlay, cross-node requests; full cluster not yet verified"
  user_impact: "Some HTTPS/gRPC requests time out"
environment:
  runtime: "Docker Engine on Linux"
  docker_server_version: "retrieve from docker version"
  orchestrator: "Swarm (example)"
  docker_context: "verify actual daemon"
  node_a_underlay_ip: "192.0.2.11"
  node_b_underlay_ip: "192.0.2.12"
  desktop_backend: "not applicable in example"
  rootless: "unverified"
network:
  name: "app-overlay"
  driver: "overlay"
  scope: "swarm"
  ingress: false
  attachable: "unverified"
  mtu: "unmeasured"
  encrypted: "unverified"
  data_path_port_udp: "4789 default; verify actual config"
  node_peers: "cross-check membership"
service:
  source_service: "front"
  source_task_node: "Node A"
  target_service: "api"
  target_task_node: "Node B"
  target_container_port: 8080
  endpoint_mode: "VIP or DNSRR; verify"
  published_port: "not used in service-to-service test"
flow:
  fqdn_or_service_name: "api"
  dns_result: "record VIP/task IP"
  source_inner_ip: "retrieve from task A"
  destination_inner_ip: "retrieve from task B"
  source_outer_ip: "192.0.2.11"
  destination_outer_ip: "192.0.2.12"
  protocol: "TCP/8080 (inner), VXLAN UDP (outer)"
  app_request_id: "req-728 (illustrative)"
tests:
  same_node_service_to_service: "PASS in hypothetical scenario"
  cross_node_service_to_service: "TIMEOUT in hypothetical scenario"
  ingress_published_port: "not measured; separate path"
  dns_inside_task: "unverified"
  tcp_listener_task_b: "unverified"
  node_route_underlay: "unverified"
  udp_4789_capture_or_counters: "none yet"
  mtu_icmp_pmtud: "unverified"
observed:
  - "Timeout appears when api task moves to Node B (hypothetical pattern)"
hypotheses:
  - "Cross-node underlay UDP fails to reach target due to firewall/routing"
  - "Overlay MTU over VPN/encapsulation is constrained"
  - "Node B task listener or local firewall is failing"
not_proven:
  - "Not proven UDP 4789 is blocked at a specific firewall"
  - "Not proven overlay DNS/VIP is wrong"
  - "Capture drops or task restarts not yet ruled out"
next_actions:
  - "Review Docker network/service inspect, placement, and listeners"
  - "Compare A/B underlay routes and firewall counters on exact ports"
  - "Run bounded inner/outer captures at A/B if authorized"
  - "Inspect MTU/path and task app logs matching request ID"
changes_made: "Did not open firewalls to Internet, delete networks, or redeploy"
owner: "Docker/Swarm platform alongside network and service owners"
security:
  credentials_in_ticket: false
  raw_pcap_access: "authorized personnel only"
~~~

Real reports must log exact commands/versions, timezone-aware timestamps, nodes/interfaces, pre- and post-NAT/encapsulation 5-tuples, packet counts/drop stats, and evidence sources. Never post full `docker inspect` or process environments publicly if they expose private keys, secrets, registry credentials, or sensitive IP topology.

## 29. Practice Exercises and Guided Answers

### Exercise A — Default Bridge vs. User-Defined Bridge

**Prompt:** Two containers on a user-defined bridge call each other by name `api`, yet moving the client container to the default `bridge` makes `getent hosts api` fail. Is Docker DNS broken?

**Answer:** No. Embedded DNS/name discovery is normally scoped to user-defined networks; default bridge lacks the same automatic name resolution. Check network attachments/aliases rather than editing public resolvers.

### Exercise B — Compose `expose` Does Not Publish Ports

**Prompt:** Compose `api` sets `expose: ["8080"]`; `web` on the same network reaches `api:8080`, while a LAN machine fails to reach `host:8080`. Is there a contradiction?

**Answer:** No. `expose` does not publish host ports; local peers communicate directly over the bridge. LAN access requires approved publish/bind/firewall settings.

### Exercise C — Host Port Differs from Container Port

**Prompt:** Mapping `18080:8080`, inside container server listens on `0.0.0.0:8080`. Which port should external clients try?

**Answer:** Usually `hostIP:18080` (with matching firewall/policy). Same-bridge container peers call `api:8080`. Never force the app to switch its listener to 18080.

### Exercise D — Container `127.0.0.1`

**Prompt:** Container `web` calls `127.0.0.1:5432` for a database in container `db` on the same bridge. Why is it refused?

**Answer:** `web`'s loopback points to `web` itself, not `db`. Use `db`'s name/address and the container port, and verify listener and shared network.

### Exercise E — Docker Linux Host Mode and `-p`

**Prompt:** App inside a host-mode container listens on `:8080`; operator passes `-p 18080:8080` yet `host:18080` is refused. Is Docker NAT missing a rule?

**Answer:** No. Native Linux host mode does not use bridge port publishing. The app listens directly on host `:8080`; check `ss`, firewalls, and port conflicts.

### Exercise F — Windows Desktop Bridge IP

**Prompt:** Windows `curl.exe localhost:18080` PASSES while `ping 172.18.0.6` FAILS. Conclusion?

**Answer:** Docker Desktop's Linux bridge lives inside the VM/WSL backend, so Windows does not necessarily route directly to bridge IPs. Host-published forwarding can still work; ICMP does not equal TCP.

### Exercise G — Docker `context` Points Remotely

**Prompt:** Laptop runs Docker CLI, and `docker network inspect` shows Docker subnets on another server. Can you use `route print` on the laptop to explain the container's host NAT?

**Answer:** No. Network paths belong to the **actual runtime daemon/host**; verify Docker context, server OS, host routes/firewalls, and where containers run.

### Exercise H — DNS `127.0.0.11`

**Prompt:** Container `/etc/resolv.conf` lists `nameserver 127.0.0.11`. Is this Windows host DNS loopback?

**Answer:** No. On a Docker user-defined network, this is normally Docker's embedded DNS endpoint inside the container namespace. It serves matching aliases/networks; it does not mean public host DNS is broken.

### Exercise I — Bridge Subnet Overlaps VPN

**Prompt:** Docker bridge and corporate VPN both use `172.20.0.0/16`. Internal DNS returns the right `172.20.8.10` yet the container fails to connect. What do you measure?

**Answer:** `docker network inspect` IPAM, host/guest `ip route get`, and VPN routes/metrics/next hops; suspect prefix overlap. Never edit A records or swap DNS before checking routes.

### Exercise J — Swarm Service Name Returns VIP

**Prompt:** `getent hosts api` returns `10.0.2.8`, while task API IP is `10.0.2.20`. Is DNS wrong?

**Answer:** Not yet. Swarm VIP endpoint mode normally returns a VIP and load-balances to tasks. Check `docker service inspect` endpoint mode; `dnsrr` behaves differently.

### Exercise K — Cross-Node vs. Same-Node

**Prompt:** Tasks on the same node PASS, cross-node TIMEOUT; `docker node ls` stays Ready. Is the issue definitely UDP 4789?

**Answer:** Not yet. Suspect underlay/VXLAN/MTU/firewall, yet verify task listener and service network, port config, capture counters, and return path; Swarm `Ready` does not prove a healthy overlay dataplane.

### Exercise L — VXLAN MTU

**Prompt:** Small health TCP requests PASS while large body transfers show many retransmissions over an overlay across VPN. Why inspect MTU?

**Answer:** VXLAN/VPN encapsulation adds outer overhead; large inner payloads can exceed PMTU. Check size thresholds, ICMP PTB, inner/outer captures, disk/app, and encryption overhead rather than lowering production MTU blindly.

### Exercise M — Swarm Ingress on a Node Without a Task

**Prompt:** Service API task sits on Node B, yet client calling Node A's published port PASSES. Did the scheduler run a hidden task on Node A?

**Answer:** No. Ingress routing mesh can accept published ports on Node A and forward to the task on Node B. Check `docker service ps` and published-port mode.

### Exercise N — Publish `mode=host` Differs from `host` Driver

**Prompt:** A Swarm service publishes a port with `mode=host`. Does that mean the task uses Docker's `host` network driver?

**Answer:** No. That is a Swarm service **port publishing mode**; inspect the task's network attachment separately. Nodes lacking a task normally will not listen on that published port.

### Exercise O — Host-Network Container Port Collision

**Prompt:** Two host-mode containers both attempt to bind TCP/9090 and the second reports `EADDRINUSE`. Fix DNS?

**Answer:** No. Sharing the Linux host port space causes a collision; check `ss -ltnp` and logs, and assign distinct ports or change drivers/proxies per owner. `-p` cannot remap in host mode.

### Exercise P — Docker Desktop + VPN

**Prompt:** Windows host reaches the intranet over VPN, while a Docker container resolves intranet names properly yet hits TCP timeouts. Should you set container DNS to public DNS?

**Answer:** No. DNS already returned an IP; investigate VM/WSL backend NAT, guest-forwarding VPN policies, route overlap, firewalls, proxies, and return paths. Never bypass enterprise policy.

### Exercise Q — HTTP 502 on Bridge

**Prompt:** `web` shares a bridge with `api`, DNS and TCP/8080 PASS, yet the reverse proxy intermittently returns 502. Is the bridge definitely broken?

**Answer:** No. Check proxy upstream protocol/port/TLS/timeouts, API logs/process/restarts/overload, stale connections, and request IDs. HTTP 502 is an L7 gateway/proxy response.

### Exercise R — Opening Wide Firewalls to Test Overlay

**Prompt:** Cross-node Swarm fails, and on-call proposes opening UDP 4789/7946 and TCP 2377 to the entire Internet. Reasonable?

**Answer:** No. Those ports carry severe security risks and must be permitted only between trusted Swarm nodes on exact ports/addresses per design. Gather outer packet/drop evidence, owner, approval, and rollback first.

### Exercise S — Rootless Host Network

**Prompt:** Rootless Docker host mode does not show host physical interfaces as described in rootful Linux Docker guides. Is Docker broken?

**Answer:** Not yet. Rootless networking uses its own forwarding/user-namespace stack; semantics differ. Verify rootless/Engine version, backend, and capabilities rather than forcing native rootful assumptions mechanically.

### Exercise T — Kubernetes CNI Overlay

**Prompt:** Pods on Kubernetes use VXLAN yet `docker network ls` shows no `overlay`. Can you conclude the cluster has no overlay?

**Answer:** No. Kubernetes CNI builds its own dataplane without Docker Swarm network objects. Use real CNI/pod/node telemetry rather than expecting Swarm drivers/ports.

## Post-Diagnosis Checklist

1. Have you verified the **actual Docker daemon/backend** (Linux Engine, Docker Desktop VM/WSL, remote context, or rootless)?
2. Did you confirm **Docker run/Compose/Swarm/Kubernetes** rather than just saying “Docker container”?
3. Did you record **driver (`bridge`/`host`/`overlay`), scope (`local`/`swarm`), IPAM, `Internal`/`Attachable`/`Ingress`** where applicable?
4. For bridges, did you distinguish **default bridge** from **user-defined bridge/Docker DNS `127.0.0.11`**?
5. Do services needing to communicate have the right **shared networks/aliases**, not just similar container names?
6. Did you verify **container listen address/port** and separate `EXPOSE` from `-p`/Compose `ports`?
7. Do you recognize `127.0.0.1` in a bridge container is **container loopback**, whereas native Linux host mode uses host netns?
8. Did you check that host mode **does not use bridge port mapping**, along with port conflicts and firewall exposure?
9. For Docker Desktop, did you account for **host OS/VM backend/WSL/port forwarding** before testing bridge IPs directly?
10. When VPN is involved, did you check **split DNS/NRPT, guest forwarding, IPAM overlap, host/container routes, and proxies**?
11. For overlay, did you verify **Swarm membership, network ID, task placement, VIP/DNSRR, and endpoint mode**?
12. Did you distinguish **Swarm ingress routing mesh, publish `mode=host`, and Docker `host` network driver**?
13. Did you verify **node-to-node underlay IP/route/firewall/UDP dataplane**, not merely Swarm manager/control-port health?
14. When cross-node fails, did you compare **same-node vs. cross-node**, task listeners, firewalls, and real data-path ports?
15. Did you check **MTU/PMTU, VXLAN/VPN/encryption overhead, and ICMP PTB** when large transfers fail while small packets succeed?
16. Did you distinguish **DNS, IP routes, TCP connect, TLS/SNI, and HTTP/gRPC** error classes?
17. If using PCAPs, did you capture on the right **container inner vs. node outer** interfaces and record NAT/encapsulation/timestamps/capture drops?
18. Did you avoid state-breaking commands like `docker network prune`, Docker daemon restarts, disabling firewalls/VPNs, or redeploying stacks before gathering sufficient evidence?
19. Does the report separate **observed/hypothesis/not proven**, owner, approvals, and re-verification steps?
20. Did you protect **cluster addresses, firewall policies, tokens, credentials, and raw PCAPs** with appropriate access controls?

## Takeaways

**Bridge, host, and overlay are not just three Docker network names: they change network namespaces, connectivity scope, DNS, NAT/port publishing, and measurement points.** Bridge normally serves containers on one Engine, with user-defined bridges providing service-name discovery; host mode on native Linux shares the host network stack and creates no `-p` remapping; Docker Swarm overlay connects tasks across nodes via underlay/VXLAN and can separately use ingress routing mesh. Docker Desktop, rootless, and Kubernetes carry distinct limits and models—never copy Linux Engine assumptions across blindly. When failures hit, confirm **exact source/destination, driver/scope, host and node, resolver, source IP, route/port mapping, listener, firewall, VXLAN/MTU, and TCP/TLS/HTTP**, correlating logs and packet captures on the right leg before altering any configuration.
