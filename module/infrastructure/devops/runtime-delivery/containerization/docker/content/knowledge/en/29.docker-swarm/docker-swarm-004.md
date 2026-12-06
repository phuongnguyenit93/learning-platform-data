# Overlay Networking and Inter-Node Communication

An application has two containers: an API placed on machine `swarm-a`, and a worker placed on machine `swarm-b`. Both containers have their own IP addresses, yet those addresses reside in separate network namespaces. Can the API call the worker by service name? When a task is replaced and scheduled onto another node, must clients update IP addresses? If a container's port is published only on one node, why can requests sent to another node still reach the service? And if Swarm reports nodes as `Ready` yet two tasks cannot talk, is the fault in control ports, VXLAN, DNS, or firewalls?

Docker Swarm uses an **overlay network** to connect tasks/containers across multiple Docker Engine nodes in the same Swarm. An overlay creates a logical network atop the physical (*underlay*) network, combining Linux networking primitives, Swarm membership state, DNS-based service discovery, and a VXLAN data path. It solves **inter-node communication**, without replacing host network design, firewalls, encryption, load balancing, or application authorization.

This lesson belongs to the **Docker Swarm** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Within the scope of Docker Engine architecture, containers, networking, volumes, Dockerfile/BuildKit, Compose, and safe operations, the focus is on **inter-node packet paths, internal service discovery, ingress routing mesh, network segmentation, and evidence-based troubleshooting**.

After this lesson, learners will be able to:

1. Explain the relationship between the **underlay network**, **overlay network**, **VXLAN**, **Swarm control plane**, and **service discovery**.
2. Identify critical inter-node ports: `2377/TCP`, `7946/TCP+UDP`, `4789/UDP` by default, plus additional requirements for encrypted overlays.
3. Distinguish **VIP**, **DNS round-robin**, `tasks.<service>`, **ingress routing mesh**, and `mode=host` publishing.
4. Create a dedicated overlay for services, inspect task placement, and verify connectivity from a container on one node to a container on another.
5. Understand the scope of `--attachable`, overlay encryption, MTU, multi-NIC hosts, and subnet overlap risks.
6. Diagnose failures layer by layer instead of guessing firewall or daemon changes.

## 1. The problem overlay networking solves

On standalone Docker Engines, a bridge network on host A does not extend automatically to host B:

```text
Host A                                Host B
+------------------------+            +------------------------+
| bridge network         |            | bridge network         |
| container api          |            | container worker       |
| 172.x.x.x              |            | 172.y.y.y              |
+------------------------+            +------------------------+
              \                           /
                 underlay IP network
```

A container on host A cannot simply assume that `172.y.y.y` inside host B's bridge is directly routable. Docker bridge networks normally serve **local communication on one Engine**. Exposing host ports, adding manual static routes, or running reverse proxies can bridge individual flows, yet becomes hard to maintain as tasks move across nodes continuously.

A Swarm overlay provides a unified logical network:

```mermaid
flowchart LR
    A["Node swarm-a"] --> U["Underlay: IP connectivity between hosts"]
    B["Node swarm-b"] --> U
    C["Node swarm-c"] --> U
    API["API task on swarm-a"] --> O["Overlay app-net: logical IP/subnet"]
    WORK["Worker task on swarm-b"] --> O
    DB["Other task on swarm-c"] --> O
    O -->|"VXLAN over underlay"| U
```

**Core path:** a task sends packets to an overlay IP; the runtime/network stack uses endpoint metadata and encapsulation to transport frames across the underlay to the target node; the target node decapsulates and delivers packets to the destination task on the overlay.

From the application's perspective, communication can be as simple as:

```text
http://worker:8080
```

because Docker provides DNS/service discovery for services attached to the shared network.

**Do not misunderstand:** overlays do not let containers on unrelated networks talk automatically. They require a **shared eligible network, functioning underlay connectivity, and no blocking policies**.

## 2. Distinguishing the network plane and the application plane

An active Swarm carries multiple network flows:

| Flow | Components | Purpose |
| --- | --- | --- |
| **Control plane** | Swarm managers, workers, Docker Engine | Cluster join, state management, task scheduling, service/network admin |
| **Gossip/network discovery** | Swarm nodes | Exchanging membership and endpoint/network state |
| **Overlay data plane** | Linux network stack, VXLAN endpoints | Carrying packets between containers across nodes |
| **Service discovery** | Docker embedded DNS, VIP/DNSRR | Resolving service names to reachable endpoints |
| **Ingress routing mesh** | Published ports, ingress network/load balancing | Routing external traffic into published services across nodes |
| **Application plane** | HTTP, gRPC, database protocols, message queues | Business traffic requiring auth/TLS/retries |

A node reporting itself present in the cluster reflects only **part of the control-plane status**. It does not verify VXLAN/UDP data paths, app TCP listeners, or DNS resolution.

```mermaid
flowchart TD
    S["API service calls backend name"] --> DNS["Embedded DNS / service discovery"]
    DNS --> VIP["VIP or task endpoint IP"]
    VIP --> NET["Overlay logical network"]
    NET --> VX["VXLAN / data plane over underlay"]
    VX --> DEST["Backend task on another node"]
    DEST --> APP["Listening application port"]
```

Symptoms and checks vary by failing layer. For example, a service name resolving cleanly followed by a TCP timeout points to the **data plane or listener**, not necessarily DNS.

## 3. Managers, workers, tasks, and service endpoints

Key Swarm objects:

- **Manager node:** maintains cluster state, manages services, exposes administrative APIs, and schedules tasks.
- **Worker node:** accepts assigned tasks and executes them via the container runtime.
- **Service:** declares image, replica count, networks, ports, placement, and update policies.
- **Task:** a unit scheduled by Swarm onto a node; the task lifecycle is distinct.
- **Container:** the runtime process executing the task.
- **Overlay network:** the logical network services/tasks attach to.
- **Endpoint:** where a service/task is reached on the network via VIP or DNSRR.

Example:

```text
Service: api
Desired replicas: 3

Task 1 → Node swarm-a → container api.1...
Task 2 → Node swarm-b → container api.2...
Task 3 → Node swarm-c → container api.3...
```

When Task 2 fails, Swarm can create a **new task** on the same or a different node, and the new task's IP can change. Clients should connect via **service name**, DNSRR with proper endpoint refresh, or a managed load balancer—never hardcode individual task IPs.

**Key point:** overlays provide connectivity between tasks, while the **Swarm scheduler decides where tasks run**. Replicas are not forced across distinct nodes without explicit placement/availability design.

## 4. Prerequisites before creating an overlay

Overlay networking will not work merely by passing `-d overlay` on two independent Engines. Nodes must belong to the **same Swarm**, have underlay IP connectivity, and support the network driver/runtime.

Baseline checklist:

1. Docker Engines run compatible versions/runtimes per operational policy.
2. Nodes have **stable IPs** and bidirectional reachability over the underlay network.
3. Firewalls/security groups allow **exact required protocols and ports between trusted nodes**.
4. Overlay subnets do not collide with critical host, VPN, cloud, or client networks.
5. Docker Engine has privileges to manage network interfaces and VXLAN.
6. MTU/fragmentation accounts for the underlay and encapsulation overhead.
7. Swarm managers maintain quorum, and join tokens/certificates are managed securely.
8. DNS/services are queried **from a container on the same network**, not inferred from a laptop's host DNS.

**Never join unmanaged or unowned machines into an experimental Swarm.** `swarm init`/`join`, firewall changes, or daemon network edits can disrupt other workloads.

## 5. Inter-node ports and protocols to control

For Linux Docker Swarm with the default data-path configuration, required flows typically include:

| Protocol/port | Role | Nodes needing connectivity |
| --- | --- | --- |
| `2377/TCP` | Swarm management/control plane | Workers/managers to managers per topology |
| `7946/TCP` | Network discovery/communication | Between Swarm nodes |
| `7946/UDP` | Network discovery/gossip | Between Swarm nodes |
| `4789/UDP` | Default VXLAN overlay data traffic | Between nodes communicating over overlays |
| IP protocol **50 (ESP)** | IPsec payload for encrypted overlays where supported | Between nodes participating in encrypted overlays |
| Service published ports | Application ingress traffic | Per `mode=ingress` or `mode=host` and firewall policy |

**ESP is IP protocol number 50, not “TCP port 50” or “UDP port 50.”** Opening TCP/UDP port 50 does not permit IPsec ESP.

### Open narrowly, never to everyone

- Allow inter-node traffic strictly from **trusted cluster node addresses**.
- Never expose `2377`, `7946`, or `4789` to the public Internet or all sources.
- Apply dedicated security policies to published service ports—whether serving public clients or only an internal load balancer.
- Cloud security groups, host firewalls, network ACLs, and physical appliances must all agree.
- Never treat a successful TCP port check as proof that UDP VXLAN packets pass through.

**Version note:** the default VXLAN data-path port can be customized at Swarm initialization with flags such as `--data-path-port` on supported Engines; if customized, do not assume every node uses `4789/UDP`.

## 6. How does the VXLAN data flow travel?

Overlays use **VXLAN** to encapsulate logical network frames inside underlay packets.

Conceptual model:

```text
Task A: 10.20.0.3/24          Task B: 10.20.0.7/24
Node A: 192.0.2.11            Node B: 192.0.2.12

A sends packet to 10.20.0.7
     ↓
Node A encapsulates overlay frame into UDP/VXLAN
     ↓
Underlay: 192.0.2.11 → 192.0.2.12, default UDP 4789
     ↓
Node B decapsulates VXLAN
     ↓
Task B receives packet at 10.20.0.7
```

These addresses are purely conceptual examples, **not IPs of a real Swarm**. Never use `192.0.2.0/24` as a production network.

VXLAN adds header overhead compared to raw IP packets. If the underlay MTU is constrained or traffic crosses VPNs, firewalls, cloud tunnels, or specialized links, **packet fragmentation, PMTUD blackholes, and timeouts on large payloads** can occur.

### What VXLAN does not do automatically

- Does not authenticate HTTP requests.
- Does not encrypt all overlay payloads by default.
- Does not provide database consistency.
- Does not guarantee the destination task has a listening port open.
- Cannot bypass firewalls dropping UDP data-path traffic.
- Does not replace switching/routing reliability of the physical network.

## 7. `--advertise-addr`, `--listen-addr`, and `--data-path-addr`

In Swarm, these address flags serve distinct roles:

| Flag | Purpose | Key consideration |
| --- | --- | --- |
| `--advertise-addr` | Address announced to peers to reach this node's Swarm control plane | Stable IP/DNS reachable by other nodes |
| `--listen-addr` | Address/port where the node listens for Swarm management connections | Need not match the data-network IP |
| `--data-path-addr` | Address/interface used for inter-node overlay data traffic | Useful when dedicating a separate NIC for data |
| `--data-path-port` | UDP port for overlay data traffic (usually 4789 default) | Must be consistent and supported cluster-wide |

On a single-NIC VM, control and data traffic typically share one interface. On a dual-NIC host:

```text
eth0 / 10.77.0.11   ← management/control
eth1 / 10.78.0.11   ← overlay data traffic
```

An initialization option **for an authorized lab only**:

```bash
docker swarm init \
  --advertise-addr 10.77.0.11 \
  --data-path-addr 10.78.0.11
```

Underlay connectivity must join the data NICs across all nodes; picking a `--data-path-addr` **unreachable from peer nodes** breaks overlay traffic even while the control plane stays up.

### Typical mistakes

- Using an IP present only on an admin laptop, not on the Docker host.
- Using DHCP addresses that change across reboots.
- Allowing TCP 2377 between management interfaces while blocking UDP 4789 between data interfaces.
- Choosing a data interface with no route to peer nodes.
- Picking an overlay subnet overlapping management or VPN IP ranges.

**Never change NIC or daemon network settings on a production cluster without mapping, a maintenance window, and a rollback plan.**

## 8. Three commonly confused networks: `ingress`, `docker_gwbridge`, and custom overlays

On a Linux Swarm node, you may see:

| Network | Nature | Role |
| --- | --- | --- |
| `ingress` | Special Swarm-managed overlay | Routing mesh for services published via `mode=ingress` |
| `docker_gwbridge` | Local bridge network on each node, not a shared overlay | Connects overlay endpoints to the host/external network |
| Admin-created `app-net` | Custom overlay network | Scoped service-to-service application traffic |
| Default `bridge` | Local bridge on Docker Engine | Standalone containers on one host; no multi-host span |
| `host` | Network mode using the host namespace per platform | Not a Swarm overlay network |
| `none` | Network isolation | Loopback-only / no external network interface configured |

The `ingress` network **is not a good default for all internal application traffic**. Create dedicated overlay networks matching service groups and trust boundaries.

**Never delete or recreate `ingress` or `docker_gwbridge` casually on an active Swarm.** They are infrastructure networks supporting published ports and other services.

## 9. Creating a dedicated overlay network for services

Once Swarm is active, on a **manager node**:

```bash
docker network create \
  --driver overlay \
  app-net
```

Then inspect:

```bash
docker network ls
docker network inspect app-net
```

An admin-created overlay has **swarm scope** and can be used by services across nodes. Typically, the network is realized/instantiated on worker nodes on demand when local endpoints need it, so local network lists can differ by node.

### Why create the network on a manager?

Overlay network administration is a Swarm-level operation requiring the manager API. Workers run tasks attached to declared overlays, rather than creating cluster-scoped networks arbitrarily like managers.

### A network alone contains no services

Merely creating `app-net` **does not make containers talk**. Attach services to the network:

```bash
docker service create \
  --name api \
  --network app-net \
  --replicas 2 \
  example/api:1.0
```

`example/api:1.0` is an image placeholder, not a verified artifact built in this lesson. In practice, choose an image published to a registry that **every eligible node** can pull, preferably pinned by digest and verified for platform compatibility.

## 10. `--attachable`: allowing standalone containers into an overlay

An overlay created for Swarm services **does not by default** allow arbitrary standalone containers to attach. If a `docker run` container must join a Swarm network, create an attachable network:

```bash
docker network create \
  --driver overlay \
  --attachable \
  debug-net
```

On a node with proper authorization, you can run:

```bash
docker run --rm \
  --network debug-net \
  alpine:3.21 \
  sh -c 'echo "attached for permitted diagnostics"'
```

### Security trade-off

`--attachable` widens who can join the network: anyone with Docker API privileges on a node can launch a standalone container onto that overlay subject to runtime rules. This is convenient for debugging, yet weakens strict isolation.

| Choice | When appropriate |
| --- | --- |
| Non-attachable overlay | Managed Swarm services only |
| Attachable overlay | Controlled diagnostics/sidecars where standalone membership is genuinely required |
| Dedicated debug network | Avoid exposing sensitive data networks |
| Time-boxed debug service | Auditable and removable after investigation |

**Do not enable `--attachable` on every production overlay just to run `docker exec`.** `docker exec` into a running task container does not require an attachable network; it runs a new process directly inside that container.

## 11. Service discovery: why never store task IPs?

Swarm tasks have dynamic lifecycles. When a task is replaced, its node and overlay IP can change. Docker provides internal service discovery across attached networks.

For example, an API calls a backend by **service name**:

```text
http://backend:8080
```

When both services share an overlay, internal DNS returns either a VIP or a list of task IPs depending on endpoint mode.

### Embedded DNS

Containers typically use a Docker-provided DNS resolver—in many Linux network configurations, `127.0.0.11`. This is a **resolver inside the container network namespace**, not the host's public DNS server.

Verify from a container on the relevant network:

```bash
cat /etc/resolv.conf
```

```bash
nslookup backend
```

`nslookup` depends on the image shipping that tool. Distroless images may omit shells and diagnostic utilities; do not bloat production images with full debug toolkits just to test DNS.

### Conditions for service resolution

- Client resides on a network able to see the service.
- Target service/tasks have endpoints on that matching network.
- Embedded DNS and endpoint state have converged.
- Service name matches scope; within stacks, names may carry a stack prefix.
- Application DNS caching handles task IP changes cleanly.

**Never infer Swarm internal DNS works just because `nslookup backend` succeeded on the host:** host DNS and Docker embedded DNS are completely separate.

## 12. VIP mode: one address representing a service

By default, Swarm services generally use **VIP** (*Virtual IP*) endpoint mode on overlay networks.

```mermaid
flowchart LR
    CLIENT["Client on app-net"] --> DNS["DNS: backend → VIP"]
    DNS --> VIP["Service VIP"]
    VIP --> T1["Task 1 on node A"]
    VIP --> T2["Task 2 on node B"]
    VIP --> T3["Task 3 on node C"]
```

Conceptually:

1. The client resolves the service name.
2. DNS returns **a VIP** for the service on that network.
3. Swarm/Linux internal load balancing distributes traffic across healthy task endpoints.
4. When a task is replaced, the VIP persists across the service/network lifecycle while backend task IPs change.

Inspect with:

```bash
docker service inspect backend --format \
  'mode={{.Spec.EndpointSpec.Mode}} virtualIPs={{json .Endpoint.VirtualIPs}}'
```

**A VIP is not an application-layer TCP proxy with deep healthchecks.** It does not automatically provide request idempotency, circuit breaking, mTLS, retries, or application session affinity.

### Long-lived connections

If a client holds a long-lived TCP/gRPC connection to task A, Swarm cannot seamlessly migrate that **already established socket** to task B without dropping when task A dies. Applications need timeouts, reconnects, retries, and proper state management.

## 13. DNS round-robin: returning task addresses instead of a VIP

Swarm provides endpoint mode `dnsrr`:

```bash
docker service create \
  --name backend-dnsrr \
  --endpoint-mode dnsrr \
  --network app-net \
  --replicas 2 \
  example/backend:1.0
```

In this mode, DNS queries return a list of **task IPs** instead of a single VIP, letting the client or external load balancer distribute connections.

| Criterion | VIP | DNSRR |
| --- | --- | --- |
| Typical DNS result | One virtual IP | List of task IPs |
| Where load balancing occurs | Service-level internal LB mechanism | Client/LB picks an address from DNS records |
| Effect when task IP changes | Client continues hitting VIP | Client must refresh DNS and handle stale IPs |
| Long-lived connections | Still require reconnect/retry | Still require reconnect/retry |
| Best suited for | Most simple service-to-service traffic | Clients/LBs with their own endpoint discovery |
| Caveat | Not app-aware L7 balancing | DNS cache/TTL and stale task lists need care |

### DNSRR and ingress published ports

In Swarm, **do not combine `dnsrr` endpoint mode with `ingress` publish mode as a supported configuration**; Docker documents explicit restrictions against using `dnsrr` together with `mode=ingress`. When external traffic must reach a DNSRR service, design an **external load balancer** or consider `mode=host` per use case, and verify on your target Engine version.

Never flip a production service's endpoint mode casually just to watch DNS change: switching modes can trigger service updates/recreation and disrupt live connections.

### `tasks.<service>` queries

On many Swarm versions, querying:

```bash
nslookup tasks.backend
```

returns individual task addresses rather than only the VIP. This helps inspect live endpoints directly, though it is not a reason to hardcode task IP lists in applications.

## 14. Ingress routing mesh: published ports across multiple nodes

Another requirement is **clients outside the Swarm** accessing an HTTP service.

When publishing a service port with `mode=ingress`, Swarm uses the routing mesh. Functionally, clients can connect to the **published port on any Swarm node**, even if that node **does not host a task** of the service; packets route over the ingress infrastructure to a running task.

Example:

```bash
docker service create \
  --name web \
  --network app-net \
  --replicas 2 \
  --publish published=18080,target=80,protocol=tcp,mode=ingress \
  nginx:alpine
```

```mermaid
flowchart TD
    C["External client"] --> A["Node A :18080"]
    C --> B["Node B :18080"]
    A --> IN["Swarm ingress routing mesh"]
    B --> IN
    IN --> T1["Task web.1 on node A"]
    IN --> T2["Task web.2 on node C"]
```

**Do not confuse:** ingress publishing brings **external traffic into a service**, whereas custom overlays like `app-net` carry **internal service-to-service flows**. A service can attach to both `app-net` and the `ingress` network serving its published port.

### The routing mesh is not a full HTTP load balancer

- Does not manage TLS certificates or L7 HTTP routing by path/Host header.
- Does not provide WAF, authentication, or rate limiting.
- Does not guarantee application affinity.
- Ingress-published ports can be exposed on **many nodes**, not solely nodes running tasks.
- Traffic takes extra network hops when arriving at a node that does not run the target task.
- The source IP seen by the task may differ from the real client IP depending on ingress/NAT/proxy paths.

For production traffic, place an appropriate L7 external LB/reverse proxy with TLS, readiness, and health monitoring in front, even when Swarm ingress provides the routing mesh.

## 15. Publishing with `mode=host`: only nodes running tasks expose the port

Another option:

```bash
docker service create \
  --name web-host \
  --network app-net \
  --replicas 1 \
  --publish published=18081,target=80,protocol=tcp,mode=host \
  nginx:alpine
```

With **host publish mode**, the published port binds directly on the node **running the task**, without using the ingress routing mesh to accept traffic across all nodes.

| Aspect | `mode=ingress` | `mode=host` |
| --- | --- | --- |
| Receiving nodes | Many Swarm nodes can accept the published port | Only nodes running a service task |
| Forwarding path | Uses ingress routing mesh | Bypasses ingress routing mesh for that port |
| External LB | Can target any Swarm node with port open | Must track exactly which nodes host tasks |
| Source IP / network hops | May traverse NAT/forwarding across nodes | Can reduce hops, though stack verification still needed |
| Scaling multiple tasks with fixed port | Routing mesh handles service mapping | **Port conflicts occur** if multiple tasks land on one node |
| Use case | Simple mesh-wide port exposure | External LB managing explicit backends, strict path control |

**Port collision warning:** with `mode=host` and a fixed published port, not every scale/placement plan fits on one node. Plan one-task-per-node constraints, dynamic published ports, or an appropriate load-balancer topology.

### Ingress vs. host publishing does not change internal DNS

Even when exposing external traffic via `mode=host`, a service can remain attached to overlay `app-net` and be called by other services via internal DNS. The two mechanisms solve different problems.

## 16. Communication patterns in Swarm: summary table

| Caller → destination | Recommended path | Publish port needed? |
| --- | --- | --- |
| API task → backend service on same overlay | Service name, VIP/DNSRR, overlay | **No** |
| Task on node A → task on node B on same overlay | VXLAN data plane over underlay | **No** |
| External client → HTTP service via ingress mesh | Published port `mode=ingress` | **Yes** |
| External client/LB → task in host mode | Published port on exact task node | **Yes** |
| App → external database on another network | Egress via gateway/routing/network policy | Depends on DB; not Swarm service publish |
| Node admin → manager API | Docker CLI/API and Swarm control plane | Unrelated to app publishing |
| Standalone debug container → attachable overlay | Intentional network attachment | Not needed for internal debugging |
| Manager → worker for scheduling | Control plane, TLS/Swarm protocols | Unrelated to HTTP service ports |

**A service does not need a published port to be called by another service on the same overlay.** Publish ports only when **callers sit outside internal overlay access** or architecture explicitly demands it.

## 17. Overlays provide boundaries, not a full network policy

If the API and database share `private-db` while the frontend sits on `public-web`, you can restrict network membership:

```text
Frontend ── public-web ── API
                          │
                          └── private-db ── Database
```

Because the frontend is not attached to `private-db`, it has no default route over that overlay to the database—a useful segmentation layer.

Yet remain cautious:

- Any service **attached** to an overlay can normally reach endpoints on that network unless blocked by host firewalls, LSMs, or app policies.
- Because the API bridges both networks, a compromised API becomes a pivot point.
- Network segmentation never replaces database authentication and authorization.
- Never treat an overlay name as a secret or an authentication control.
- Anyone with Docker Engine/Swarm admin rights can create or alter network attachments.
- Never skip database passwords or TLS simply because the DB port isn't published.

**Least privilege:** attach services strictly to needed networks, publish only externally required ports, and enforce application-layer auth and TLS.

## 18. Overlay encryption: `--opt encrypted`

While the Swarm control plane uses Swarm certificates and mutual TLS, **overlay data traffic is not necessarily encrypted by default**. On supported Linux Engines, you can create an encrypted overlay:

```bash
docker network create \
  --driver overlay \
  --opt encrypted \
  secure-backend
```

Docker's overlay encryption on supported platforms uses IPsec for inter-node VXLAN traffic, requiring **IP protocol 50/ESP** and compatible network paths.

```mermaid
flowchart LR
    A["Task A"] --> NA["Node A VXLAN + IPsec"]
    NA -->|"Underlay, ESP protected data"| NB["Node B VXLAN + IPsec"]
    NB --> B["Task B"]
```

### Limitations of encrypted overlays

1. Adds **CPU and packet-size overhead**, affecting throughput, latency, and MTU.
2. Protects only traffic traversing **that encrypted overlay** per supported mechanism; traffic on other networks is not automatically encrypted.
3. Does not replace application-level TLS/mTLS and does not protect against a compromised node.
4. Does not protect logs, caches, volumes, or registry data.
5. Some platforms—especially Windows containers—have limits or lack support for equivalent overlay encryption; **never enable blindly on mixed-OS clusters**.
6. Firewalls must allow ESP through; certain gateways/NAT appliances handle IPsec poorly.
7. Seeing the flag in network options is not cryptographic proof packets traverse properly; verify on authorized nodes and paths.

### When should you enable it?

Consider it when inter-node traffic crosses infrastructure that is not fully trusted or defense-in-depth requires it. Even then, **application-layer TLS remains essential** for end-to-end service identity verification and policy compliance.

## 19. Swarm control-plane TLS vs. application TLS/mTLS

Swarm manages node certificates and authentication for the control plane. It does not automatically convert plain HTTP inside overlays into HTTPS.

| Layer | What it protects | What it does NOT protect automatically |
| --- | --- | --- |
| Swarm node identity/control-plane TLS | Node management and control-plane exchanges per Swarm | Plaintext HTTP app traffic inside ordinary overlays |
| Encrypted overlay/IPsec | Overlay data between nodes on that network | App traffic outside overlay; endpoints on compromised nodes |
| App TLS/mTLS | Encryption/authentication between configured services | Container filesystems and leaked secrets |
| App authn/authz | Who can call an API or read a DB | UDP VXLAN underlay availability |
| Firewalls/network ACLs | Allowed nodes/ports/protocols over underlay | Application-layer HTTP payload validation |

### Join tokens and node trust

A Swarm join token is **sensitive information**. Never put tokens into public documentation, tickets, or CI logs. Joining a host to Swarm is not harmless: the new node becomes cluster infrastructure capable of receiving tasks according to its role and policy.

Never mount the Docker socket or hand manager credentials to an app just so it can discover service DNS.

## 20. MTU and large payloads: failures affecting only certain requests

VXLAN encapsulation and encryption add header overhead. With a 1500-byte underlay MTU, the **effective payload MTU of the overlay is smaller than 1500**.

Example:

```text
Underlay Ethernet/IP path MTU: 1500 (assumed)
Outer IP + UDP + VXLAN headers: extra overhead
Encrypted overlay: further overhead
Overlay effective MTU: lower than underlay
```

No **single fixed number applies across all platforms**, because IPv4/IPv6, VLANs, VPNs, ESP, NIC offloads, and drivers vary.

### Signs of MTU mismatch

- Small HTTP healthchecks pass while large responses or uploads hang.
- DNS resolves and TCP handshake succeeds, yet TLS handshake or bulk transfer stalls.
- Node A↔B works while A↔C fails due to a different underlay path.
- Retransmissions spike or `fragmentation needed`/PMTUD issues occur.
- `docker service ps` shows no obvious error; tasks remain `Running`.

### How to diagnose

1. Identify the **underlay** interface and route between source and destination nodes.
2. Check MTUs of host interfaces, VPNs, cloud networks, and security appliances.
3. Inspect overlay interface MTUs with supported tooling.
4. Test controlled payload sizes without flooding production networks.
5. Check ICMP/PMTUD and whether firewalls drop required messages.
6. If using encrypted overlays, factor in ESP overhead.
7. Adjust MTU via official driver/Engine configuration **only after testing and preparing a rollback plan**.

**Never disable entire firewalls or change MTUs arbitrarily** just because one large HTTP test timed out.

## 21. Subnet conflicts and overlay addressing

Overlay networks allocate their own IP address spaces. When picking a subnet:

```bash
docker network create \
  --driver overlay \
  --subnet 10.92.10.0/24 \
  app-net
```

Verify the subnet **does not conflict** with:

- Docker host subnets or management VLANs.
- VPN ranges reaching databases or partners.
- Cloud VPC/VNet or transit routing CIDRs.
- Other networks in the same Swarm per policy.
- Routes advertised from on-premises environments.

`10.92.10.0/24` is only an example private subnet; pick ranges from your organization's IPAM.

### Default address pools

Docker Swarm allows configuring overlay allocation pools (per Engine features/version), typically specified during **Swarm initialization**. Changing default pools after a cluster is running is not a trivial runtime tweak; migration or recreation per supported docs may be required.

**Never run `docker swarm leave --force` or re-init a production cluster to change subnets.** Plan network/service migration and evaluate data/state first.

### Why subnet conflicts cause baffling bugs

Tasks may send traffic toward an IP whose kernel route prefers the overlay instead of a VPN—or vice versa. DNS resolves properly, yet packets leave the wrong interface or vanish at NAT/routing layers. Always inspect **route tables and network overlaps**, not just DNS.

## 22. Service DNS names and task placement changes

When a service scales or a task dies:

```text
Task web.1 on node A → fails
Swarm schedules replacement web.1... on node C
New task may receive a different overlay IP
Service name/VIP remains the client's access point
```

Convergence takes time. During transitions, clients may experience:

- Old TCP connections closed/reset.
- Cached DNS task IPs becoming stale.
- Fewer healthy replicas temporarily.
- App not yet ready despite container being `Running`.
- Application load balancer not yet refreshing backend lists.

### What should the application layer do?

- Configure connection timeouts, backoff retries, and retry budgets.
- Ensure retried operations are **idempotent** or use idempotency keys.
- Implement readiness/health checks so unready warming tasks avoid traffic where architecture supports it.
- Never cache task IPs indefinitely.
- Never store sessions exclusively in one task's memory when clients can hit other tasks.
- Avoid direct task IPs for routine service discovery without compelling reason.

**Overlays route between nodes, yet never keep an in-flight request alive across task replacement.**

## 23. Local Docker Compose vs. Swarm stack networking

A `compose.yaml` can declare networks, yet these two commands drive different deployment models:

```bash
docker compose up -d
```

```bash
docker stack deploy -c stack.yaml mystack
```

`docker compose up` creates **Compose project containers** on the selected Docker Engine and does not turn them into multi-node Swarm service tasks. `docker stack deploy` submits service/network definitions to the Swarm stack model; support for modern Compose specification fields can differ from the modern Compose plugin.

### Example stack with an explicit overlay

```yaml
services:
  frontend:
    image: nginx:alpine
    networks:
      - app-net
    deploy:
      replicas: 2

  backend:
    image: nginx:alpine
    networks:
      - app-net
    deploy:
      replicas: 2

networks:
  app-net:
    driver: overlay
```

This is an illustrative model; both services use Nginx to focus on networking. In real stacks, `frontend` calls `backend` via service name or stack-scoped DNS.

Deploy from a manager:

```bash
docker stack deploy -c stack.yaml mystack
```

Observe:

```bash
docker stack services mystack
docker stack ps mystack
```

### Pitfalls to avoid

- Never assume `build:` is executed automatically by Swarm stack like `docker compose up --build`.
- Images must be pullable by every node eligible to run tasks.
- Local Compose `depends_on` **does not enforce orchestration readiness** for Swarm services.
- Many Compose fields have different semantics or are ignored by `stack deploy`; verify against your Engine version and live state.
- Never attach a host bind mount present only on the manager assuming workers have that file.
- Stack network names are typically prefixed by stack name, not always the bare string `app-net`.

## 24. Networking and storage are separate problems

A Swarm task rescheduled from node A to B can still communicate over the overlay via service DNS, yet **a local named volume on A does not move automatically to B**.

```text
Node A                         Node B
Old task + local volume A -->  New task + ? volume B
       │                               │
       └──── overlay network ──────────┘
```

Overlays handle only network communication. They do not:

- Replicate database files.
- Copy upload directories across hosts.
- Provide shared POSIX filesystem semantics.
- Snapshot or back up state between nodes.
- Provide distributed locking or transactions.

Stateful services require external databases/managed storage, multi-node volume drivers, or tested replication mechanisms. Never pass `--replicas 2` on a local-volume database assuming data HA.

## 25. Two-VM lab: preparing an isolated Swarm environment

This lab proves that **a container on one node can call a service via DNS/VIP over an overlay** and **an ingress published port accepts traffic on a node not running the task**.

### Safety prerequisites

1. Two fresh, isolated Linux VMs you are authorized to administer, with zero production workloads.
2. Illustrative hostnames `swarm-a` (manager) and `swarm-b` (worker); configure DNS/hostnames accurately or adjust constraints to real names.
3. Dedicated lab private underlay IPs: `10.77.0.11` (A), `10.77.0.12` (B) — **illustrative values only**. Replace with real private IPs in your lab.
4. Both VMs have **bidirectional** underlay reachability over `2377/TCP` to manager, `7946/TCP+UDP`, and `4789/UDP` across host/network firewalls.
5. Both VMs run Linux Docker Engine supporting Swarm and can pull `nginx:alpine` and `alpine:3.21`.
6. You have terminal and Docker CLI access on **both VMs**, not just one ambiguous remote context.
7. Ports `18080/TCP` and `18081/TCP` are free and open **only inside the lab underlay**, never to the Internet.
8. Names `swlab-overlay`, `swlab-web`, `swlab-client`, `swlab-dnsrr`, and `swlab-host` do not collide with existing workloads.
9. The Swarm is created **strictly for this lab**; never join a production cluster, restart unrelated daemons/kernels, or modify system subnets.
10. Keep join tokens and daemon credentials private; never paste them into chat, Git, or CI logs.

**If two authorized nodes are unavailable, stop at the design sections.** Multi-node overlays cannot be verified authentically on one host with two containers on a bridge network.

## 26. Lab step 1: create the Swarm and confirm both nodes

On manager VM A, only after confirming it is a dedicated test machine:

```bash
docker swarm init --advertise-addr 10.77.0.11
```

Replace the address with **VM A's real IP** reachable from VM B. `swarm init` prints a join command containing a token; **never post tokens into public logs**.

On the manager, retrieve join instructions only when genuinely needed:

```bash
docker swarm join-token worker
```

**This command prints a secret token.** View only in a protected terminal; if leaked, rotate per cluster policy.

On worker VM B, replace the placeholder with the token received securely:

```bash
docker swarm join \
  --token <WORKER_JOIN_TOKEN> \
  10.77.0.11:2377
```

`<WORKER_JOIN_TOKEN>` is a placeholder, not a real token. Literal `< >` characters in shells cause redirection or syntax errors; **replace the entire placeholder including angle brackets** with the real token string.

On the manager:

```bash
docker node ls
```

Expect two nodes—manager and worker—in `Ready` status and `Active` availability.

### Why two nodes are not manager HA

This lab has **a single manager**; if the manager is lost, the control plane cannot manage services normally. This is a networking lab, **not a production HA Swarm topology**. Production needs manager counts/quorum and failure domains per approved architecture.

## 27. Lab step 2: create an overlay and pin a service to node A

On manager A only:

```bash
docker network create \
  --driver overlay \
  swlab-overlay
```

Inspect:

```bash
docker network inspect swlab-overlay
```

Create an Nginx service constrained to hostname `swarm-a`:

```bash
docker service create \
  --name swlab-web \
  --network swlab-overlay \
  --constraint 'node.hostname==swarm-a' \
  --replicas 1 \
  --publish published=18080,target=80,protocol=tcp,mode=ingress \
  nginx:alpine
```

**Why the constraint?** Without it, the scheduler might put both web and client on the same VM. Because this lesson demonstrates **cross-node communication**, placement constraints are used strictly for the lab.

Check:

```bash
docker service ls
docker service ps --no-trunc swlab-web
```

Proceed only once `swlab-web` is `Running` on `swarm-a`. If `Rejected`/`Pending`, inspect `docker service ps --no-trunc`, image pull status, exact hostname, and node availability instead of opening every firewall blindly.

### Note on image platform

`nginx:alpine` must match node A's architecture. If nodes A and B differ in CPU architecture, use compatible multi-platform registry artifacts or pin per platform; overlays cannot fix missing image platforms.

## 28. Lab step 3: place a client on worker B and test DNS

On manager A, create a client service running **on node `swarm-b`**:

```bash
docker service create \
  --name swlab-client \
  --network swlab-overlay \
  --constraint 'node.hostname==swarm-b' \
  --replicas 1 \
  alpine:3.21 \
  sh -c 'while :; do sleep 3600; done'
```

Observe:

```bash
docker service ps --no-trunc swlab-client
```

Proceed only once `swlab-client` is running on `swarm-b`.

### Locate the task container on VM B

Run **directly on VM B or via a Docker context pointing to Engine B**:

```bash
docker ps \
  --filter label=com.docker.swarm.service.name=swlab-client \
  --format '{{.ID}} {{.Names}}'
```

Replace `CLIENT_TASK_CONTAINER_ID` with the real ID from above; never copy the placeholder:

```bash
docker exec CLIENT_TASK_CONTAINER_ID \
  sh -c 'cat /etc/resolv.conf; nslookup swlab-web'
```

In standard Alpine images, `nslookup` is provided by BusyBox. If an image lacks diagnostic tools, use an approved debug environment rather than modifying production images.

### Test HTTP from client B to web A

```bash
docker exec CLIENT_TASK_CONTAINER_ID \
  sh -c 'wget -qO- http://swlab-web/ | head -n 3'
```

Expect Nginx's default HTML snippet. That proves:

1. The client task attached to `swlab-overlay`.
2. Docker internal DNS resolved service name `swlab-web`.
3. The network path from `swarm-b` over underlay/VXLAN to the task on `swarm-a` carried HTTP traffic.
4. Nginx is listening on port 80.

**Port 80 does not need to be published for internal clients to call `http://swlab-web/`.** Published port `18080` serves the ingress test in the next step.

## 29. Lab step 4: verify VIP and task endpoints

On manager A:

```bash
docker service inspect swlab-web --format \
  'mode={{.Spec.EndpointSpec.Mode}} virtualIPs={{json .Endpoint.VirtualIPs}}'
```

In standard setups, `swlab-web` uses endpoint mode `vip`. `VirtualIPs` may include entries for multiple attached networks; match network IDs before assuming which IP belongs to `swlab-overlay`.

Inspect service networks:

```bash
docker service inspect swlab-web --format \
  '{{json .Spec.TaskTemplate.Networks}}'
```

Inspect the overlay:

```bash
docker network inspect swlab-overlay
```

### Why isn't the container IP identical to the service VIP?

A task container gets an overlay IP, while the service also gets a VIP representing its task endpoints. Clients resolving the service name typically receive the VIP rather than a specific task IP.

During scaling or redeployment:

- The VIP persists across the service endpoint lifecycle.
- Individual task addresses can change.
- Internal DNS/load balancing updates endpoints.
- Existing TCP connections to a replaced old task can still drop.

Never hardcode a task IP from `docker inspect` into application configs as a durable production endpoint.

## 30. Lab step 5: routing mesh via a node not running Nginx

Service `swlab-web` publishes `18080` in `mode=ingress`. The Nginx task is pinned to VM A, yet the ingress routing mesh can accept connections on VM B if networking and firewalls permit.

From **VM A**:

```bash
curl --fail --show-error --max-time 3 \
  http://10.77.0.11:18080/
```

From **VM B**:

```bash
curl --fail --show-error --max-time 3 \
  http://10.77.0.12:18080/
```

Substitute your VMs' real private IPs. Both requests should return Nginx's default HTML if the ingress mesh works.

Key takeaway:

```text
Client → VM B :18080
             ↓
      Swarm ingress mesh
             ↓
      VM A : task swlab-web :80
```

VM B **does not need a local `swlab-web` task** to accept published port `18080` in ingress mode, though VM B must belong to the Swarm with healthy networking/ports and firewall rules allowing ingress/data paths.

### If VM A succeeds yet VM B fails

Do not immediately blame “broken overlay DNS.” This test exercises **published port + ingress mesh**, unlike `wget http://swlab-web/` from the overlay client task. Triage:

- Is VM B's host firewall/security group blocking TCP 18080?
- Is ingress VXLAN UDP 4789 blocked between nodes?
- Is the Swarm ingress network or published port unhealthy?
- Did the client call the wrong VM B IP/interface?
- Are different NAT/router policies active on VM B?

Compare against Step 3's internal DNS/HTTP test to isolate the layer.

## 31. Lab step 6: compare with host publish mode

On manager A, create a second service **pinned to A** publishing in host mode:

```bash
docker service create \
  --name swlab-host \
  --network swlab-overlay \
  --constraint 'node.hostname==swarm-a' \
  --replicas 1 \
  --publish published=18081,target=80,protocol=tcp,mode=host \
  nginx:alpine
```

Verify task placement:

```bash
docker service ps --no-trunc swlab-host
```

From VM A:

```bash
curl --fail --show-error --max-time 3 \
  http://10.77.0.11:18081/
```

From VM B:

```bash
curl --max-time 3 \
  http://10.77.0.12:18081/
```

In a normal lab setup, port `18081` is published **only on node A holding the task**, so querying B **has no service listener or routing mesh** and fails. This is an **intentional negative test**; the exact error depends on host firewalls and routing.

### Expected comparison

| Target address | `swlab-web` ingress :18080 | `swlab-host` host :18081 |
| --- | --- | --- |
| VM A (hosts Nginx task) | Succeeds | Succeeds |
| VM B (no Nginx task) | Succeeds via ingress mesh | Not published on B |

Never test against Internet-facing ports of production hosts; confine lab tests to private underlay networks.

## 32. Lab step 7: DNSRR and task IP lists

On manager A, create a separate service **without publishing ingress ports**:

```bash
docker service create \
  --name swlab-dnsrr \
  --network swlab-overlay \
  --endpoint-mode dnsrr \
  --replicas 2 \
  nginx:alpine
```

Wait for both tasks to run:

```bash
docker service ps --no-trunc swlab-dnsrr
```

From the client task on VM B:

```bash
docker exec CLIENT_TASK_CONTAINER_ID \
  sh -c 'nslookup swlab-dnsrr; nslookup tasks.swlab-dnsrr'
```

In `dnsrr` endpoint mode, the service name returns **task IPs**. The exact count returned depends on task state, resolver caching, and convergence. Never hardcode returned addresses into app config.

### When to use DNSRR?

- An external/internal LB expects raw backend task endpoint lists.
- Applications implement client-side discovery with DNS refresh and retries.
- Workloads intentionally avoid a service VIP per evaluated architecture.

**Never use DNSRR as a “fix” for broken DNS.** If overlay/gossip traffic is blocked, both VIP and DNSRR suffer from stale or missing endpoint information.

## 33. Lab step 8: inspecting network/task state without mutating the system

On manager A:

```bash
docker network inspect swlab-overlay
docker service inspect swlab-client
docker service inspect swlab-web
docker service ps --no-trunc swlab-web
docker service ps --no-trunc swlab-client
```

On VM B:

```bash
docker network ls
docker ps \
  --filter label=com.docker.swarm.service.name=swlab-client
```

An overlay created on a manager may appear/instantiate on a worker only once that worker has an attached task/endpoint; `docker network ls/inspect` can differ by node and timing. **Never assume a network vanished just because a worker without local endpoints omits it.**

### Inspect container networking from the right node

On VM B after substituting the real container ID:

```bash
docker inspect CLIENT_TASK_CONTAINER_ID --format \
  '{{json .NetworkSettings.Networks}}'
```

Cross-check the overlay name/network ID and container endpoint. Do not rely on a single top-level `IPAddress` field if a container attaches to multiple networks; match addresses to the **exact network**.

### Run DNS checks from the right place

- Host `nslookup swlab-web`: queries host DNS, typically fails to resolve.
- Container `swlab-client` on `swlab-overlay`: queries Docker embedded DNS, resolves cleanly.
- Container not attached to the overlay: has no scope/access to discover services on that network.
- Service task removed/recreated: old container ID is no longer valid for `docker exec`.

## 34. Lab step 9: cleaning up only the lab's services and overlay

From the manager of the **isolated lab Swarm** only:

```bash
docker service rm \
  swlab-dnsrr \
  swlab-host \
  swlab-web \
  swlab-client
```

Wait for tasks to detach from the network, then verify:

```bash
docker service ls
docker network inspect swlab-overlay
```

Once no lab endpoints remain:

```bash
docker network rm swlab-overlay
```

If Docker reports the network is still in use, wait a few seconds because task removal is asynchronous. **Never delete system networks or prune the entire Engine to force cleanup.** Verify active containers/services before retrying.

### Should you run `docker swarm leave --force`?

**Not as a default cleanup step for this lesson.** `docker swarm leave --force` on a manager can break Swarm state and affect other services. Tear down the cluster only if both VMs are **disposable lab machines authorized for complete Swarm teardown with zero other workloads**. Clean up per the VM owner's procedures; never copy teardown commands into production.

## 35. Optional lab: testing an encrypted overlay without breaking existing config

If your organization wants to evaluate encryption and you have **Linux lab VMs, ESP firewall rules, and Engine support**, create a separate overlay:

```bash
docker network create \
  --driver overlay \
  --opt encrypted \
  swlab-encrypted
```

Inspect:

```bash
docker network inspect swlab-encrypted
```

Deploy test services onto this network only after verifying support, MTU, and ESP paths between VMs. Never migrate database or production tasks onto an encrypted overlay merely to experiment.

### Useful measurements

- DNS/service connectivity across the encrypted overlay.
- Latency and throughput under representative workloads.
- CPU usage and packet loss.
- MTU/PMTUD behavior with small and large payloads.
- Firewall logs and IP protocol 50 (ESP) reachability.
- Task failover and restart behavior.

**Never share packet captures containing real business payloads publicly.** Perform encryption verification in a lab with synthetic data and access-controlled captures.

Remove the encrypted network once no endpoints remain and authorized:

```bash
docker network rm swlab-encrypted
```

## 36. Four failure classes to separate before changing anything

| Class | Symptoms | Clues to check |
| --- | --- | --- |
| **Cluster membership/control plane** | Worker won't join, node `Down`, service tasks `Pending` | `2377/TCP`, manager health/quorum, join token, advertise address |
| **Service discovery/DNS** | `nslookup service` fails, unknown host, wrong network | Shared overlay membership, service name, DNS mode, endpoint state |
| **Overlay data plane** | DNS resolves yet cross-node TCP times out; same-node tasks work | `7946/TCP+UDP`, VXLAN `4789/UDP`, ESP, routing/MTU |
| **Ingress/publish layer** | Internal service works yet external port fails; single node fails | Publish mode, ingress network, host firewall/LB, TCP/UDP port |
| **Application layer** | HTTP 503, auth/TLS failures, process not listening | App logs/health, bind address, port, dependencies, resource limits |
| **Storage/placement** | Task starts on new node with empty data or failed mount | Local volume/bind mount, driver, placement constraints |

This table has six rows because the last two classes are frequently **misdiagnosed as overlay issues** and must be separated.

**Investigation rule:** progress from **node membership → service placement → DNS → data path → ingress → application**, guided by actual symptoms rather than wandering blindly.

## 37. Runbook when nodes are `Ready` yet service-to-service traffic times out

Suppose:

```text
docker node ls            → both nodes Ready
docker service ps          → tasks Running
nslookup swlab-web         → returns IP/VIP
wget http://swlab-web/     → times out
```

Troubleshooting order:

1. Identify **which node** hosts the source task and which hosts the destination task.
2. Test the service over HTTP from a task on the **same node** (if available) to verify the app listener works.
3. Verify underlay IP connectivity and routing between the nodes' chosen interfaces.
4. Confirm UDP `4789` (or custom data-path port) is not blocked by host firewalls or cloud ACLs.
5. Confirm `7946/TCP+UDP` is open so discovery updates endpoint state.
6. If using an encrypted overlay, verify **IP protocol 50/ESP**.
7. Check MTU and nested VPN/cloud encapsulation if large payloads stall.
8. Verify overlay subnets do not overlap routes or VPNs.
9. Read Docker daemon, containerd, and network logs plus task health.
10. Change only one network/firewall control at a time after collecting evidence and preparing rollback.

### Why TCP 2377 succeeding isn't enough

TCP `2377` handles cluster management communication. It **does not open VXLAN UDP traffic**. A firewall permitting only control-plane traffic creates a deceptive state: nodes join cleanly and tasks schedule, yet inter-node data packets drop silently.

### Why `ping` isn't enough

ICMP ping between node host IPs proves only **one kind of underlay traffic** passes; it does not confirm UDP 4789 or ESP works. Conversely, a network blocking ICMP while permitting the right UDP data path can still run overlays cleanly.

## 38. Diagnosing ingress on a node without a running task

Scenario:

```text
Task web runs on A
curl A:18080 OK
curl B:18080 FAIL
wget http://web/ from client on B OK
```

Diagnosis:

- Internal overlay works because client B reaches web on A.
- The fault likely sits in the ingress publish path, node B's firewall for the published port, the ingress network, or how traffic reaches B.
- No immediate need to alter service VIP/DNSRR.

Inspect:

```bash
docker service inspect web --format \
  '{{json .Endpoint.Ports}}'
```

```bash
docker service ps --no-trunc web
```

```bash
docker network inspect ingress
```

`docker network inspect ingress` is read-only; **never delete or recreate this special network** in active production.

### What if `mode=host` is used?

If the service publishes with `mode=host` and B runs no task, the published port **should not** accept traffic via routing mesh on B. That is **by design**, not a bug.

### What external load balancers must know

- In ingress mode, LBs can distribute across eligible Swarm nodes permitted to receive the published port and passing health checks.
- In host mode, LBs must discover and restrict upstreams strictly to **nodes running tasks**.
- Test LB healthchecks and firewalls across task reschedules.
- Never let an LB treat a Docker node simply being `Ready` as proof an HTTP endpoint is healthy.

## 39. Linux host diagnostic tools: read before editing

When authorized on a Linux Docker host:

```bash
ip address
ip route
```

```bash
ss -lnt
ss -lun
```

These are **read-only inspection commands**. Seeing a listening UDP/TCP socket in `ss` does not prove packets from peer nodes pass through network policies.

In a lab with packet-capture permission:

```bash
sudo tcpdump -ni <UNDERLAY_INTERFACE> \
  'udp port 4789 or udp port 7946 or tcp port 2377'
```

`<UNDERLAY_INTERFACE>` is a placeholder; replace with the real interface name. Packet captures can expose sensitive addresses and payloads; never capture or store production traffic without approval.

### Inspecting container DNS and routes

Inside a task container with appropriate tools:

```bash
cat /etc/resolv.conf
ip route
```

Minimal Alpine images may lack `ip` because `iproute2` is not installed. Never expect every image to ship debug packages; use an approved debug image/task on a dedicated diagnostic network when needed.

### Limits of UDP port tests

An `nc -u` check or “UDP port open” probe is far less reliable than a TCP handshake: UDP lacks a handshake forcing a reply. Correlate with **actual packet captures, counters, and HTTP/application traffic to target tasks** when troubleshooting VXLAN.

## 40. Common misconfigurations and evidence-based fixes

| Symptom | Possible cause | Check and remediation |
| --- | --- | --- |
| Worker fails to join Swarm | Wrong advertise address or 2377/TCP blocked | Join command, manager IP, firewall |
| Nodes `Ready` yet cross-node tasks can't talk | VXLAN UDP dropped | `4789/UDP`, `data-path-addr`, packet counters |
| Overlay flaps when adding a node | `7946/TCP+UDP` or gossip convergence issue | Bidirectional firewall rules, node logs |
| Service name fails to resolve | Client on wrong overlay or wrong name | `docker service inspect`, network attachments |
| Host cannot resolve service name | Confusing host DNS with embedded Docker DNS | Test DNS from inside a task container |
| Service lookup returns one VIP | Default VIP endpoint mode | `docker service inspect` |
| DNSRR returns dead task IPs | DNS caching or stale endpoint updates | Task state, cache TTL, retries |
| New task moves node and IP changes | Normal Swarm scheduling | Use service name/VIP/LB |
| Client hits old task IP | Hardcoded IP or stale DNS | Service discovery and reconnects |
| A:port OK, B:port fails | Ingress/firewall or `mode=host` | Endpoint ports, routing mesh, LB |
| Host-mode port conflict | Multiple tasks needing same host port | Placement, one-task-per-node |
| HTTPS large payloads hang | Overlay/VPN/ESP MTU or PMTUD issue | Effective MTU and packet captures |
| Encrypted overlay fails | ESP blocked or unsupported platform | IP protocol 50, Engine/OS compatibility |
| Traffic misroutes after address pool change | Subnet overlap or route conflict | IPAM, host route tables |
| Single node loses connectivity | Local firewall/NIC/route/driver fault | Compare node config and underlay paths |
| Overlay network missing on worker | No local task endpoint yet, or wrong context | Service placement, node network state |
| Task `Rejected` on image | Registry auth/platform mismatch | `service ps --no-trunc`, pull/digest |
| Task `Running` yet HTTP fails | Listener bound to localhost only or app unhealthy | App logs, bind address/port |
| DB worked on A, empty after moving to B | Local volume stayed on A | Storage design/replication |
| `docker compose up` creates no multi-node services | Using standalone Compose instead of Swarm stack | `docker stack deploy` and engine mode |
| Network segmentation fails to block compromised app | App holds valid overlay access/credentials | Authn/authz, TLS, least privilege |
| Debug container reads app after `--attachable` | Network membership widened | Dedicated debug network and role policy |
| Ingress port open on taskless node | Routing mesh working as designed | Ingress firewall or `mode=host` choice |
| Ingress port unintentionally public | Misconfigured security groups/firewalls | Restrict sources, external LB, audit |
| Extra overlay hops increase latency | VXLAN/ingress forwarding | Placement, host publish, telemetry |
| Node marked `Down` | Control-plane connectivity or host health | `2377`, membership, daemon logs |

**Never use `docker system prune`, delete `ingress`, disable entire host firewalls, or run `docker swarm leave --force` as default network troubleshooting.** These actions can damage unrelated services and data.

## 41. Monitoring overlays and inter-node communication

Sound monitoring spans at least four layers:

| Layer | Metrics / evidence |
| --- | --- |
| Swarm control | Manager quorum, node `Ready/Active`, tasks `Pending/Rejected`, service replicas |
| Network underlay | Latency/packet loss, NIC errors, routes, firewall drops, UDP VXLAN reachability |
| Overlay/service discovery | DNS lookup errors, VIP/task endpoint churn, MTU/fragmentation indicators |
| Application | HTTP/gRPC success rate, p95/p99 latency, retries, connection resets, queue lag |

### Canary traffic probes

Deploy canary services per zone/node to call backends periodically across the overlay, capturing metrics from **inside Docker networks**. External synthetic probes hitting published ports detect ingress failures.

Both probe types answer different questions:

```text
Internal probe:
  Task on node B → DNS service → overlay → task on node A

External probe:
  Client/LB → node published port → ingress/host publish → task
```

If internal probes pass while external probes fail, focus on ingress/LB/firewalls. If external access to A passes while cross-node internal probes fail, focus on overlay/VXLAN/data paths.

**Keep probes rate-limited and unprivileged**; never log real tokens or flood an already degraded cluster with diagnostic traffic.

## 42. Scalability and failure domains

Overlay networks let Swarm services **move or scale across nodes**, yet high availability depends on additional conditions:

- Enough managers maintaining quorum.
- Multiple worker nodes with spare capacity.
- Replicas genuinely spread across distinct fault domains.
- Proper external LBs or ingress setups.
- State offloaded to HA storage or replicated backends.
- Image registries reachable by every node.
- Redundant underlay networks with appropriate latency/MTU.
- Applications built for reconnects, retries, and graceful shutdowns.

### When a node fails

If node A loses power, VXLAN endpoints on A vanish and tasks on A stop. Swarm can schedule replacement tasks onto B/C if managers hold quorum and resources match placement. During convergence, clients may experience errors. **Overlays do not replay in-flight requests or duplicate task data.**

### When a network partitions

A network partition can isolate nodes from managers, or break inter-node data paths while part of the control plane stays up. Distinguish:

```text
Control-plane partition ≠ overlay data-path failure
```

Both can overlap yet are distinct. Follow official Swarm procedures for split-brain/quorum recovery—never run `swarm init` to start a competing cluster on an isolated node.

## 43. Operational security for overlays in production

Network security checklist:

1. Use managed private IPs/networks for Swarm management and data paths.
2. Restrict firewalls on `2377`, `7946`, and the VXLAN port strictly to approved nodes.
3. With encrypted overlays, verify ESP/IP protocol 50 and benchmark overhead; never assume all traffic is encrypted automatically.
4. Never store or print Swarm join tokens in artifacts or CI logs.
5. Limit cluster membership and network configuration changes to authorized managers/admins.
6. Create separate overlay networks along trust boundaries rather than one giant flat network.
7. Publish only necessary ports, guarding ingress with LBs, firewalls, and TLS.
8. Keep standalone debug containers off sensitive networks unless strictly required.
9. Enforce application-level authn/authz and TLS/mTLS.
10. Never mount the Docker socket or hand daemon credentials to untrusted apps.
11. Patch Engines/kernels, enforce image digests, and control registry access.
12. Re-test data paths after every firewall, routing, VPN, NIC, MTU, or Engine change.
13. Place stateful data on dedicated storage rather than mistaking overlays for replication.
14. Maintain incident runbooks for join-token leaks, compromised nodes, and unauthorized network membership.

**Network defense is only one layer.** A legitimate process inside an overlay holding database credentials can still do anything the DB authorizes; maintain independent app and data controls.

## 44. Overlay network deployment and acceptance checklist

| Question | Required evidence |
| --- | --- |
| Are all nodes in the right Swarm? | `docker node ls`, cluster ID/context |
| Is manager quorum healthy? | Manager status and cluster operations |
| Does the underlay have bidirectional connectivity? | IP routes, firewall policy, network monitoring |
| Is control port `2377/TCP` properly restricted? | Security groups/firewalls, no public Internet access |
| Are gossip `7946/TCP` and `UDP` permitted? | Node connectivity/network evidence |
| Is VXLAN `4789/UDP` (or custom port) open? | Data-path tests/packet counters |
| Does `--data-path-addr` match the right NIC? | `swarm init/join` config and underlay reachability |
| Are overlay subnets free of conflicts? | IPAM review and route tables |
| Does MTU fit VXLAN/ESP overhead? | Packet-size/latency tests |
| Is encryption required? | `--opt encrypted`, ESP firewall, and support matrix |
| Is network membership minimal? | Service-to-network graph |
| Is `--attachable` justified? | Debug/service access policy |
| Are services attached to the intended overlays? | Service inspect and task endpoints |
| Is VIP vs. DNSRR chosen per use case? | Endpoint mode and DNS behavior |
| Do apps use service names rather than task IPs? | Config and reconnect tests |
| Are internal ports free of needless publishing? | Service inspect `.Endpoint.Ports` |
| Is ingress vs. host publishing decided? | Publish mode and external LB backend config |
| Do cross-node internal DNS probes pass? | Client task on node B calling task on A |
| Do ingress published port probes pass? | External/client probes to relevant nodes |
| Is task rescheduling tested? | Availability, retries, endpoint updates |
| Are overlay logs/metrics configured? | Network, task, and app SLO dashboards |
| Are volumes/state separated from overlays? | Storage architecture and backups |
| Does a network rollback plan exist? | Config baseline and maintenance plan |
| Can every node pull CI/registry images? | Digest/platform/registry access checks |
| Is security review signed off? | Node trust, TLS, secrets, firewalls |
| Are system networks left untouched during debugging? | Change approvals and safe diagnostics |

**Acceptance criteria:** a task on **node B actually reaches a service task on node A** over the overlay, DNS/VIP/DNSRR behave as configured, published ports follow the chosen ingress/host mode, firewalls open only required paths, and both **internal and external traffic** are measured.

## 45. Self-check questions

1. What problem does a Swarm overlay network solve compared to a local bridge network?
2. How do underlay and overlay differ in IP addressing and packet path?
3. What role does VXLAN play in carrying traffic from a task on node A to a task on node B?
4. Why does a Swarm node being `Ready` not prove the service data path works?
5. How do manager, worker, service, task, and container differ?
6. Which ports/protocols usually must be open for Swarm management, gossip, and VXLAN?
7. How does TCP 2377's role differ from UDP 4789?
8. Why must both TCP and UDP 7946 be open between nodes?
9. For encrypted overlays, what is IP protocol 50? Is it UDP port 50?
10. Why shouldn't Swarm inter-node ports be exposed to the public Internet?
11. How does `--advertise-addr` differ from `--data-path-addr`?
12. When should management NICs and data NICs be separated?
13. Why does a successful host-to-host ping not prove VXLAN works?
14. How does the `ingress` network differ from `docker_gwbridge` and custom overlays?
15. Why shouldn't you delete the `ingress` network in production to troubleshoot?
16. How does `docker network create -d overlay` differ from creating a normal bridge network?
17. Why should overlay networks be created on a Swarm manager?
18. What does `--attachable` allow, and what risks can it increase?
19. Why doesn't `docker exec` require an `--attachable` network?
20. Why shouldn't task IPs be hardcoded in a service's config?
21. At which address is Docker embedded DNS typically observed inside Linux containers?
22. Why can `nslookup backend` return different results on the host vs. inside a container?
23. How does VIP endpoint mode differ from DNSRR mode?
24. Does a service VIP prevent an active gRPC call from breaking when a task dies?
25. In which diagnostic scenario is `tasks.<service>` useful?
26. Why does DNSRR require clients or LBs to handle DNS caching and stale task IPs?
27. What limitation exists when combining DNSRR with ingress publishing?
28. How does the ingress routing mesh allow a node without a local task to accept a published port?
29. Does the routing mesh automatically supply WAF, Host/path HTTP routing, or TLS?
30. How does `mode=host` differ from `mode=ingress` regarding which nodes accept traffic?
31. Why can host-mode publishing hit port conflicts when scaling multiple tasks on one node?
32. Why does internal service-to-service traffic usually not require published ports?
33. Why does overlay segmentation not replace database authentication?
34. Which layer does `--opt encrypted` protect, and which layers does it not?
35. Why might encrypted overlays still require app-level TLS/mTLS?
36. How can an MTU mismatch break only large payloads while small requests succeed?
37. Why must overlay subnets never overlap VPC, VPN, or host routes?
38. In the lab, why use placement constraints to force cross-node traffic?
39. Which lab step proves DNS/VIP overlay connectivity from node B to node A?
40. Which lab step proves the ingress routing mesh works on a node not running Nginx?
41. Why is host-published port 18081 not expected to listen on worker B?
42. When a task resolves a service name yet HTTP times out, what should you check next?
43. Why doesn't `docker compose up` create multi-node Swarm services?
44. What limitations does `docker stack deploy` have compared to local Compose?
45. Why doesn't a local named volume carry its data along when a task reschedules to another node?
46. When a node leaves the cluster, how must DNS/VIP/task endpoints converge?
47. Which symptoms separate an ingress failure from an overlay data-path failure?
48. Why can a UDP probe with `nc -u` be unreliable?
49. During a Swarm network partition, why must you never run `swarm init` to form another cluster on a partitioned node?
50. Which metrics/probes verify overlay stability across task reschedules?

**Remember:** **Swarm overlay networks connect tasks across Docker nodes via underlay/VXLAN**, while managers and gossip propagate cluster/endpoint state. Critical paths are usually **`2377/TCP` for management, `7946/TCP+UDP` for discovery, `4789/UDP` default for VXLAN**, and **ESP/IP protocol 50** for encrypted overlays on supported platforms. **DNS/VIP/DNSRR** solve internal service discovery, whereas the **ingress routing mesh** and **`mode=host`** publishing are two distinct ways to expose services externally. Create only necessary networks, minimize network membership and published ports, protect join tokens, enforce application-layer TLS, verify MTUs/subnets, and **explicitly test connectivity from a task on node B to a service on node A**. When failures strike, separate **control plane, DNS, VXLAN data path, ingress, and application** before changing firewalls, Swarm, or storage.
