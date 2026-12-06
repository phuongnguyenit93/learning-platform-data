# Traffic Distribution via the Routing Mesh and Port Publishing

## 1. The problem: clients connecting to a node without an app container still get a response

Suppose a Docker Swarm has three machines:

- `node-a`: manager, currently running one task of service `web`.
- `node-b`: worker, running a second task of `web`.
- `node-c`: worker, running **no tasks** of `web`.

Service `web` runs an HTTP application on **port 80 inside the task container**, while **publishing Swarm port 18085** for clients outside the cluster. With **ingress routing mesh** mode, a connection sent to `node-c:18085` can still be routed by Swarm to the task on `node-a` or `node-b`, provided networking, firewalls, and the service itself are healthy.

This differs significantly from the mental model “only the host running the container opens the port.” Swarm provides a service orchestration layer: **a published port belongs to the service and can be accepted across swarm nodes**, rather than behaving like a single container's `docker run -p`.

Conversely, if published with **mode=host**, the ingress routing mesh is bypassed for that port; clients must connect to **a node actually running a listening task** or sit behind an external load balancer that tracks which nodes hold tasks.

This lesson belongs to the **Docker Swarm** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, tying together Docker Engine, images/containers, overlay networking, Dockerfile, BuildKit, Compose, resources, supply-chain security, and operational deployment workflows.

After this lesson, you will be able to:

1. Distinguish **target port**, **published port**, **protocol**, and **publish mode**.
2. Trace connection paths through the **routing mesh**, ingress overlay, and Swarm's transport-layer load balancing.
3. Explain why a node not running a task can still accept requests on a published port.
4. Compare `mode=ingress` and `mode=host`: listening scope, task scheduling, load balancing, failover, and bottlenecks.
5. Separate **internal service VIP/DNS discovery** from the **external routing mesh**.
6. Write `docker service create --publish ...` commands and long-syntax `ports` declarations in Docker Stack files.
7. Identify management/overlay ports required between nodes vs. published ports opened for clients.
8. Combine the Swarm routing mesh with an external load balancer when production requires health control, TLS, hostnames, or managed ingress.
9. Practice ingress and host publishing on a **dedicated lab Swarm**, leaving production clusters untouched.
10. Diagnose timeouts, closed ports, non-running tasks, node join failures, broken ingress overlays, or protocol mismatches.

**Core message:** `EXPOSE` in a Dockerfile **does not** publish ports; `--publish`/`ports` in Swarm **creates** the external endpoint. Task distribution heavily constrains **host mode**, whereas in **ingress mode**, nodes across the swarm can accept traffic on the published port.

## 2. From container port to service published port

### 2.1 Four terms frequently mixed up

| Term | Example | Meaning |
| --- | --- | --- |
| **Process listen port** | HTTP process `0.0.0.0:80` inside the container | Port the application actually listens on |
| **Target port** | `target=80` | Port **inside the service task** Swarm forwards traffic to |
| **Published port** | `published=18085` | Port exposed on the node/cluster side per publish mode |
| **Protocol** | `protocol=tcp` or `udp` | Transport protocol; must match the application |

A service also has a **publish mode**:

- `mode=ingress`: uses the routing mesh; this is the default when publishing service ports normally.
- `mode=host`: binds directly on nodes hosting a task, bypassing the routing mesh for that port.

Never call both target and published ports “the container's port” as if they were one thing. When debugging, know **which node port the client hits** and **which port the app listens on inside the task**.

### 2.2 Dockerfile `EXPOSE` does not open a host port

```dockerfile
FROM nginx:stable-alpine
EXPOSE 80
```

`EXPOSE 80` is **metadata** documenting the image's intended port; it creates no host endpoint and changes no firewall rules.

A Swarm service running an image with `EXPOSE 80` but **without** `--publish` can serve other services over a shared network, yet does not become an external HTTP endpoint outside the cluster.

Conversely, an image **omitting `EXPOSE`** can still be published by Swarm on the proper port if the application actually listens there and the service is configured accordingly.

### 2.3 Listening on `127.0.0.1` is also a problem

A server binding only `127.0.0.1:80` **inside the container** generally cannot accept connections arriving at the container/task IP from outside its network namespace, even when the service publishes the port.

To accept traffic via overlay or ingress, the application normally binds an address reachable from the container network, such as `0.0.0.0:80` inside the container, while restricting **external access** via network policies, firewalls, TLS/auth, or proxies. Binding `0.0.0.0` inside a container **does not** automatically publish the port onto the host.

### 2.4 Where does a published port live?

In Swarm, when a service publishes `18085:80` in ingress mode, publishing logic belongs to the **service endpoint**. Depending on Docker Engine and kernel mechanisms, ingress network rules route node-incoming traffic into the routing mesh and onto tasks.

Do not inspect the host namespace for a user-space nginx process showing `LISTEN 0.0.0.0:18085` and wrongly conclude Swarm isn't listening: the routing mesh uses **packet forwarding/NAT/IPVS**, rather than necessarily holding a conventional host user-space socket.

With host mode, published ports tie more directly to nodes placing tasks; still inspect kernel/network stack state on the right host per Engine behavior.

## 3. Routing mesh: the path of a connection

### 3.1 Three-node Swarm diagram

```mermaid
flowchart LR
    C["External client"] -->|"TCP node-c:18085"| N3["node-c: published 18085\nno web task"]
    N3 --> MESH["Swarm ingress routing mesh\nIPVS + ingress overlay"]
    MESH --> T1["web task 1\nnode-a, target 80"]
    MESH --> T2["web task 2\nnode-b, target 80"]
    T1 --> R["HTTP response to client"]
    T2 --> R
```

In this example:

- The client does not need to know which node runs which task.
- `node-c` serves as an entry point even though it runs no `web` task.
- Swarm forwards traffic to an eligible task capable of accepting connections.
- If a task is replaced or rescheduled, the service endpoint continues representing the service's task set.

This diagram shows the **logical model**; exact paths, IPs, and iptables/IPVS rules vary by Engine, OS, kernel, overlay implementation, and network mode.

### 3.2 Distinct roles of each component

**Ingress network:** Swarm creates a special overlay network normally named `ingress` to support routing mesh traffic for published ports. This is distinct from user-defined application overlay networks.

**Routing mesh:** the layer steering connections hitting a published port on one node to a service task, even if the task runs on another node.

**IPVS and networking rules:** Docker Swarm uses Linux forwarding and load-balancing mechanisms, typically including IPVS and supporting network rules. You never manually edit IPVS/iptables to publish a service; Docker Engine orchestrates them. Manual edits while the daemon runs can break traffic flows.

**Task:** unit of work created by the Swarm scheduler for a service. A 3-replica service may have 3 tasks running across 1–3 nodes depending on constraints, capacity, availability, and cluster health.

**VIP (Virtual IP):** by default, a service receives a VIP on an overlay network so internal clients reach a stable endpoint by service name. VIPs for **internal service discovery** and the routing mesh for **externally published ports** serve the same service yet are not the exact same mechanism.

### 3.3 Step-by-step data flow

1. User sends HTTP/TCP traffic to `node-c:18085`.
2. `node-c`'s firewall/network allows the published port, and Swarm ingress handling accepts the packets.
3. The routing mesh selects a path to an eligible `web` task.
4. If the task runs on another node, packets cross the overlay data path between nodes.
5. Traffic reaches `target=80` inside the task container's network namespace.
6. The application handles the request and returns the response back along the connection/NAT path to the client.

This creates two independent requirements: **client → node** must be open, and **inter-node Swarm networking** must pass ingress overlay traffic. A service can report `2/2` replicas yet still time out for clients if the overlay or firewall blocks traffic.

### 3.4 What does “load balancing” mean here?

The routing mesh provides **transport/network-layer connection distribution** to service tasks. It is not a full HTTP reverse proxy:

- Does not inspect `Host` headers to route between websites.
- Does not manage TLS certificates or terminate HTTPS.
- Does not perform JWT authentication, cookie-based sticky sessions, path routing, or WAF checks.
- Does not guarantee each HTTP request goes to a different task; one TCP connection carries many HTTP requests.
- Does not guarantee exact 50/50 HTTP request splits, especially with keep-alive, long-lived connections, and varied client behavior.

When you need distribution **by HTTP request, path, hostname, TLS, or session affinity**, place a Layer-7 reverse proxy or load balancer in front or inside the cluster per design.

### 3.5 What happens when a task disappears?

If a replicated service loses a task, Swarm tries to maintain desired state by scheduling a replacement task within cluster capacity. The routing mesh directs new connections to healthy tasks as service state updates.

However:

- **Already open connections to the dead task** can drop; Swarm cannot safely replay in-flight business requests.
- When zero ready tasks remain, the published port may still exist at the service/node layer with no healthy backend to answer.
- A task showing `running` does not prove the app is business-ready.
- Client/app retry/backoff and idempotency must be designed separately.

Never describe the routing mesh as “zero lost requests guaranteed.”

## 4. Publishing service ports via CLI

### 4.1 Long syntax: readable and unambiguous

On an authorized Swarm manager, for example:

```bash
docker service create \
  --name example-web \
  --replicas 2 \
  --publish published=18085,target=80,protocol=tcp,mode=ingress \
  nginx:stable-alpine
```

This is an illustrative example; run only after verifying cluster, port, and service name are free. Result: Swarm attempts to run two tasks from the image and publishes TCP port `18085` via ingress to port `80` on tasks.

`--publish` fields:

```text
published=18085      port clients connect to on the node
target=80            app port inside the task container
protocol=tcp         TCP; udp may be used if the service supports it
mode=ingress         uses the routing mesh
```

### 4.2 Short syntax and defaults

Docker Swarm supports short publish forms in common cases, such as:

```bash
docker service create \
  --name example-short \
  --publish 18089:80 \
  nginx:stable-alpine
```

The basic form is `published:target`. For production, prefer the **long syntax** so protocol and mode are explicit in code reviews and never confused with `docker run` or standalone Compose host-IP bindings.

Defaults when publishing a service port are typically **TCP and ingress mode** if omitted. Never assume a UDP service works just because a target port is listed.

### 4.3 Publishing UDP

A service accepting UDP must declare the protocol explicitly:

```bash
docker service create \
  --name example-udp \
  --publish published=15353,target=5353,protocol=udp,mode=ingress \
  <approved-udp-server-image>
```

`<approved-udp-server-image>` is a placeholder; do not run verbatim. Docker's routing mesh supports the selected protocol; the app **must genuinely listen on UDP** at the target port. TCP and UDP differ in connection and state semantics, so test real protocol traffic, timeouts, and workloads.

### 4.4 Publishing multiple ports on one service

Example for a service exposing both an HTTP API and a protected control endpoint:

```bash
docker service create \
  --name example-multi-port \
  --publish published=18090,target=8080,protocol=tcp,mode=ingress \
  --publish published=18443,target=8443,protocol=tcp,mode=ingress \
  <approved-api-image>
```

Each `--publish` defines one mapping. Manage published ports carefully to avoid colliding with other services or host workloads. **Never publish unauthenticated/unencrypted admin ports**, even though the CLI permits it.

### 4.5 No need to publish ports for service-to-service traffic

Two Swarm services sharing a user-defined overlay network can talk using service names and **internal target ports** without exposing every port externally.

Architecture example:

```text
Internet
  -> published 443 on edge proxy
     -> overlay network: orders-api:8080
     -> overlay network: database:5432
```

In this design, the API and database **do not publish** their ports across Swarm nodes. Only the edge proxy is exposed via ingress per architecture. Proper network segmentation, credentials, and TLS are still needed—not merely omitting `--publish`.

## 5. Docker Stack and the `ports` field

### 5.1 Local Compose and Swarm stack are not identical

Standalone Docker Compose uses `docker compose up` to manage containers under the Compose model. Docker Swarm uses `docker service create` or `docker stack deploy` to declare scheduler-managed services/tasks.

Several common Compose options are unsupported or behave differently under `docker stack deploy` (for example, `build` is not built by stack deploy, and modern Compose features may be ignored by the legacy stack parser). **Never copy a local Compose file and assume every field works identically in Swarm.**

### 5.2 Long-syntax ingress configuration

Example `stack.yml`:

```yaml
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    deploy:
      replicas: 2
    ports:
      - target: 80
        published: 18087
        protocol: tcp
        mode: ingress
```

Commands on a manager:

```bash
docker stack deploy -c stack.yml demo-stack
docker stack services demo-stack
docker stack ps demo-stack
```

The resulting service carries the stack prefix, e.g. `demo-stack_web`. Routing mesh behavior matches CLI service publishing once image, tasks, and network are ready.

**In multi-node production**, every node must be able to pull the image from an authorized registry; never rely on an image cached locally on the manager. Use approved image digests built for target platforms.

### 5.3 Short syntax and why to prefer long syntax

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "18087:80"
```

Short syntax generally maps to TCP ingress in Swarm, yet hides `mode` and looks identical to standalone Compose. For routing mesh clarity, use long syntax because it:

- Clearly separates `target` and `published`.
- Explicitly states `protocol`.
- Explicitly states `mode: ingress` or `mode: host`.
- Simplifies diffs and reviews when network exposure changes.

### 5.4 `deploy.replicas` and published ports scale independently

A service can scale from `replicas: 2` to `replicas: 5` while its published port **remains 18087** in ingress mode. That is a major advantage of the routing mesh: published ports do not multiply per task.

Do not assume five replicas require five distinct host ports. That constraint only arises with **host mode + a fixed published port** when the scheduler attempts to place multiple tasks on one node.

### 5.5 Publishing port 443 does not automatically provide HTTPS

If YAML publishes `18443:443`, it simply forwards TCP from node port 18443 to task port 443. Swarm ingress **does not issue certificates or terminate TLS**. Backend apps, reverse proxies, or load balancers must handle TLS and certificates per design.

Nor can Stack `ports` perform host/path-based routing across multiple services sharing port 443. Use a properly configured reverse proxy or ingress controller.

## 6. Ingress mode vs. host mode: two very different models

### 6.1 Quick comparison

| Property | `mode=ingress` | `mode=host` |
| --- | --- | --- |
| Routing mesh | **Yes** | **No** for that published port |
| Can a node without a task accept published-port traffic? | **Yes**, if node/network are healthy | **No**; without a task listening, no backend port binds there |
| Public port attached to | Cluster-wide service endpoint | Task scheduled on that node |
| Must callers know which nodes host tasks? | Not necessarily | Yes, or via external LB/service discovery |
| Fixed published port with multiple tasks on one node | Works via routing mesh | Conflicts because only one listener can bind a node/port/protocol |
| Can path cross the ingress overlay? | Yes | Bypasses routing mesh for that port |
| Why choose it | Simple ingress, consistent port on every node | Direct node entry, LB tracks exact backends, avoids extra hop |
| Built-in health/L7 routing | Incomplete | No; requires external LB/app logic |
| Behavior on node without task | Accepts and forwards | Does not serve the service on that host port |

### 6.2 Ingress mode at multi-replica scale

```mermaid
flowchart TD
    LB["Client / External LB"] --> N1["Node A :18085"]
    LB --> N2["Node B :18085"]
    LB --> N3["Node C :18085 (no task)"]
    N1 --> MESH["Routing mesh / ingress"]
    N2 --> MESH
    N3 --> MESH
    MESH --> A["web task A"]
    MESH --> B["web task B"]
```

Externally, an LB can target any healthy node without tracking exact task placement, provided cluster ingress works and backends exist. Still use real health checks on nodes, because a node accepting the published port when **zero healthy backends remain** will still fail requests.

### 6.3 Host mode at multi-replica scale

```mermaid
flowchart TD
    LB["Client / External LB"] -->|"node-a:18086"| N1["Node A has web task"]
    LB -->|"node-b:18086"| N2["Node B has web task"]
    LB -.->|"Skip node-c if no task"| N3["Node C has no web task"]
    N1 --> T1["web task A, target 80"]
    N2 --> T2["web task B, target 80"]
```

Host mode does not forward connections from node C to tasks on A/B. External clients or LBs must target only nodes currently hosting tasks, or the service must run on every served node.

### 6.4 Host mode with a `global` service

Swarm has two common scheduling modes:

- **Replicated:** attempts to run N total tasks across the cluster.
- **Global:** attempts to run one task per eligible node per placement policy.

When publishing a **fixed host port** on every serving node, a global service is often the cleanest pattern (such as an edge proxy or node-local collector).

Illustrative example:

```bash
docker service create \
  --name example-edge-global \
  --mode global \
  --publish published=18086,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

**Warning:** this global service deploys across **multiple nodes** and opens the port on each one, not just your local terminal host. Run only in an approved lab Swarm or cluster after checking port conflicts and firewalls.

### 6.5 Host mode with a replicated service and a fixed port

Suppose:

```bash
docker service create \
  --name example-host-replicated \
  --replicas 3 \
  --publish published=18086,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

With three eligible nodes and the port free, the scheduler can place one task per node. On a single node, once the first task binds the fixed port, remaining tasks **cannot schedule** due to port collision.

Do not call this a random Swarm bug; it is a placement constraint to design around. Options:

- Use **ingress mode** to allow multiple tasks per node behind one published port.
- Use **global mode** for one task per eligible node sharing the same host port.
- Use **dynamic published ports** (omitting fixed `published`) if your LB/app supports dynamic port discovery, noting ports will vary across nodes.
- Design node labels, placement constraints, and an external LB aware of task-hosting nodes.

### 6.6 When to pick which mode?

**Choose ingress mode** when you want one consistent published port across nodes, the service is stateless (or handles state externally), and routing-mesh convenience matches operational needs.

**Choose host mode** when external traffic must hit only nodes actually hosting tasks, an external LB/service discovery manages backends, or topology/latency requirements demand direct host paths. Host mode is not automatically more secure; it **shifts backend discovery and update tracking to the layer in front**.

**Never decide solely on assumed throughput.** Benchmark with realistic workloads, connection patterns, encryption, network MTUs, platforms, and node counts.

## 7. VIP, DNSRR, and routing mesh: three concepts to keep separate

### 7.1 Service discovery inside overlay networks

Swarm supports internal service discovery on user-defined overlay networks. Two endpoint modes are common:

- **VIP (default):** the service name resolves to a single virtual IP; Swarm distributes connections to that VIP across tasks.
- **DNS round-robin (DNSRR):** the service name resolves to multiple task IPs, leaving clients/LBs to select endpoints per DNS and client policy.

Architecture example:

```text
orders-api -> postgres-service:5432
frontend -> orders-api:8080
```

Inside the overlay, clients call service names without publishing DB/API ports on hosts. Requirement: services share the proper network with valid connectivity policies.

### 7.2 VIP and routing mesh are not synonymous

| Scenario | Endpoint mode / path |
| --- | --- |
| Container A calls `http://orders-api:8080` over overlay | Internal service discovery, usually via VIP |
| Internet client hits `node-b:18085` published ingress | Published port → routing mesh → task target port |
| External LB hits `node-a:18086` in host mode | Directly to node hosting task, **bypassing routing mesh** |
| Internal client uses DNSRR | DNS returns task IPs; client/LB selects and refreshes |

One service can have both an **internal VIP** and an **ingress published port**. They serve distinct access paths.

### 7.3 Key limitation: DNSRR and ingress publishing

In Docker Swarm, **`endpoint-mode dnsrr` cannot be combined directly with published port `mode=ingress`** under supported endpoint semantics. When choosing DNSRR, typically place an external load balancer in front or use `mode=host` publishing as appropriate.

Example **never expected to deploy validly**:

```bash
# Illustrates an incompatible configuration; DO NOT run as a lab.
docker service create \
  --name invalid-combination \
  --endpoint-mode dnsrr \
  --publish published=18085,target=80,mode=ingress \
  nginx:stable-alpine
```

Do not confuse **Swarm's internal DNSRR discovery** with an external DNS record listing node IPs. They operate at different layers with different health, TTL, and connection behavior.

### 7.4 DNSRR does not replace health-aware load balancing

DNS relies on TTLs and caching. Clients can hold stale task IPs after tasks stop/recreate; backend selection and retries remain the client's or LB's responsibility.

If using DNSRR, ensure:

- Clients/LBs refresh DNS records with appropriate TTL handling.
- Active health checks evict dead endpoints.
- Connection retries are bounded, with idempotency for writes.
- Availability holds during scaling and rolling updates.
- Internal Swarm DNS is never exposed blindly to the Internet as public authoritative DNS.

## 8. Where does an external load balancer sit?

### 8.1 Model A: LB in front of the ingress routing mesh

```mermaid
flowchart LR
    USER["Internet"] --> LB["External LB / edge proxy\nTLS, auth, health checks"]
    LB --> A["Swarm node A:published 18085"]
    LB --> B["Swarm node B:published 18085"]
    LB --> C["Swarm node C:published 18085"]
    A --> MESH["Swarm routing mesh"]
    B --> MESH
    C --> MESH
    MESH --> TASKS["Service tasks"]
```

Advantages:

- The LB can point at multiple Swarm nodes without constantly tracking task moves.
- The service exposes one stable port across nodes.
- The LB handles TLS termination, host/path routing, rate limiting, access logs, or WAF per design.

Limitations:

- Traffic crosses **two balancing tiers**: external LB and ingress routing mesh.
- Requests arriving on taskless nodes take an **extra forwarding hop**.
- End-to-end health checks are needed; a node can be reachable while its ingress overlay or backend fails.
- Watch **client IP** handling, `X-Forwarded-For`/PROXY protocol, TLS, and trust boundaries; routing/NAT can mask original client IPs depending on architecture.

### 8.2 Model B: LB targeting nodes with host-published tasks

```mermaid
flowchart LR
    USER["Internet"] --> LB["External LB\nbackend discovery + health"]
    LB --> A["node-a:18086 (task)"]
    LB --> B["node-b:18086 (task)"]
    LB -.->|"Exclude from pool"| C["node-c:18086 (no task)"]
```

Advantages:

- Bypasses the Swarm ingress routing mesh for host-published ports.
- Allows direct traffic paths to task-hosting nodes, fitting specific latency or network designs.

Limitations:

- The LB must know **exactly which nodes hold tasks** and their ports.
- Backend pools must update whenever services scale, reschedule, or nodes drain/fail.
- Fixed ports with replicated tasks constrain placement.
- Requires health checking and connection draining at the LB.

### 8.3 What determines which model to choose?

Consider:

- Node count and task rescheduling frequency.
- Availability needs, connection draining, and HTTP keep-alive behavior.
- TLS termination, mutual TLS, and client identity requirements.
- L7 HTTP routing by hostname, path, or session.
- Automation capability for updating LB backend pools.
- Network trust, firewalls, and cross-node traffic limits.
- Measured real-world performance.
- Auditing, trace IDs, observability, and compliance needs.

Neither “ingress is always better” nor “host is always faster” holds universally; measure and operate against real requirements.

## 9. Firewalls, overlays, and infrastructure ports that must work

### 9.1 Client paths and inter-node paths differ

An ingress service published on TCP `18085` needs two connectivity groups:

**Client → node:** TCP port `18085` must be open from allowed clients/edge LBs to designated ingress nodes.

**Node ↔ node inside Swarm:** management/gossip/overlay ports must be allowed **within the trusted Swarm network**, never opened broadly to the Internet.

Typical ports for a Linux Swarm cluster:

| Port | Protocol | Typical purpose | Scope |
| --- | --- | --- | --- |
| `2377` | TCP | Swarm manager control plane / join | Nodes ↔ managers per allowed topology |
| `7946` | TCP and UDP | Node discovery and gossip | Between Swarm nodes |
| `4789` | UDP | VXLAN overlay data path, cross-node ingress | Between Swarm nodes |
| `18085` (example) | TCP | Published app endpoint | Client/LB → permitted nodes |
| `18086` (example) | TCP | Host-published app port | Client/LB → nodes **with tasks** |
| Other app ports | TCP/UDP | Per service spec | Strictly minimal scope |

Infrastructure ports above reflect **standard Swarm defaults**, while published ports are chosen per service. Environments with VPNs/underlays, overlay encryption, or custom flags require checking those exact settings.

### 9.2 Why must port `4789/udp` never be exposed publicly?

VXLAN carries container overlay traffic across hosts. Exposing the VXLAN data path to untrusted public networks widens the attack surface, invites traffic spoofing/injection, and breaks network isolation.

Keep inter-node ports **inside controlled networks** using firewalls/security groups, private networks/VPNs, and supported encryption aligned with your threat model.

**Ingress overlay does not mean all packets are end-to-end encrypted.** App TLS, VPN/IPsec/tunnels, or overlay encryption must be evaluated independently. Enabling Swarm mode alone does not protect sensitive payloads across arbitrary underlays.

### 9.3 Ingress published ports are not Compose loopback-only ports

Standalone Compose allows syntax like:

```yaml
# Standalone Compose example, not Swarm ingress publishing:
ports:
  - "127.0.0.1:18085:80"
```

With **Swarm ingress**, ports publish across nodes via the routing mesh rather than defaulting to loopback-only host bindings like `docker run -p 127.0.0.1:...` or standalone Compose. Restrict client access via **firewalls, security groups, external LBs, or private networks**, not by assuming loopback strings in Compose syntax bind only localhost.

### 9.4 Multi-homed nodes and advertise addresses

Multi-NIC hosts (private/public) fail if Swarm's advertise or data-path address picks an interface unreachable by peers. When setting up labs, verify:

- **Control-plane advertise address** reachable by all nodes.
- **Data-path address** routing overlay packets across the intended underlay.
- Firewall, VXLAN MTU, and routing rules.
- Manager DNS/IP for joins.

Never re-init or force-leave a production cluster just to change a published port. Swarm cluster network changes require dedicated runbooks.

### 9.5 MTU and encapsulation

VXLAN overlays add header overhead, reducing effective MTU. If underlay/VPN/encapsulation paths mishandle MTU, symptoms include:

- TCP connections to the published port open, yet large requests/responses hang.
- Small HTTP endpoints succeed while file uploads fail.
- Cross-node traffic fails while node-local tasks succeed.
- Fragmentation or PMTU blackholes under strict firewalls.

Diagnose across host/underlay/overlay MTUs with permitted packet captures and monitoring; **never alter ingress MTU directly in production** without a rollback plan.

## 10. How scaling, rescheduling, and rolling updates affect ports

### 10.1 Ingress mode when scaling replicas up

An ingress service with `published=18085`, `target=80`:

```bash
docker service scale example-web=3
```

Port `18085` remains the single published service port; extra replicas add backend capacity, **not three external ports**.

Inspect `docker service ps` and `docker service ls` to confirm **desired replicas** match **running replicas**. Image pull errors, tight constraints, or missing node resources prevent scaling from adding real capacity.

### 10.2 Host mode when scaling replicas up

With `mode=host,published=18086` on a replicated service, each task on the same node requires that same host port, creating a **port scheduling constraint**. The scheduler leaves tasks pending if too few free nodes/ports exist.

If multiple tasks per node are needed:

- Switch to ingress mode, or
- Use dynamic host published ports discovered by your LB, or
- Run a node-local proxy owning the single host port and routing internally to backend containers.

Never force host mode to share TCP port 18086 across multiple tasks on one node while ignoring scheduling warnings.

### 10.3 Swarm manager quorum and published ports

Swarm managers need quorum for administrative changes, service updates, and scheduling. When quorum is lost, the control plane cannot apply desired-state changes, though the existing data plane can keep serving traffic under intact conditions.

**Do not confuse “cannot deploy updates due to quorum loss” with “routing mesh immediately drops every active connection.”** Check control plane and data plane separately, along with task/node health, overlay connectivity, and incident duration.

### 10.4 Nodes without tasks can still act as ingress endpoints

Overlooking this causes two operational mistakes:

1. Opening firewall rules for the published port only on nodes currently hosting tasks: when an LB hits another Swarm node, requests fail.
2. Assuming a taskless node is “idle”: it still participates in the routing mesh as an entry point.

Conversely, **host mode** requires LBs to track nodes running tasks, so opening the port on taskless nodes does not turn them into backends.

### 10.5 Rolling updates and open connections

Swarm supports update policies in service specs:

```yaml
deploy:
  update_config:
    parallelism: 1
    delay: 5s
    order: start-first
  rollback_config:
    parallelism: 1
    order: stop-first
```

This illustrates rollout policy, not a zero-downtime guarantee. With host mode + fixed port, **`start-first`** can collide on the host port because old and new tasks overlap on the same node. Choose an appropriate strategy, such as `stop-first` or a proxy/port architecture.

In ingress mode, multiple tasks can share the published port, making rollouts more flexible; readiness, capacity, and app/LB connection draining still remain necessary.

### 10.6 Healthchecks and task readiness

Dockerfile/Swarm service healthchecks evaluate process/container conditions. Still:

- A task can be `running` before dependencies finish loading.
- HTTP `/health` might return 200 while the DB dependency fails.
- An unhealthy container restarts/replaces, dropping open connections.
- Routing mesh does not replace L7 app health routing and graceful shutdown.
- External LBs should probe meaningful endpoints with sensible timeouts.

To avoid “first request to a starting task fails,” align startup readiness, liveness, rolling updates, and LB health checks with application behavior.

## 11. Commands to inspect Swarm before touching networking

### 11.1 Check whether Swarm is active

On the target Docker Engine:

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
docker info --format '{{.Name}}'
```

`active` means the Engine is in a Swarm, not that it has manager privileges. `docker node ls` and `docker service ls` normally require an authorized manager.

### 11.2 List services and tasks

On a manager:

```bash
docker node ls
docker service ls
docker service ps <verified-service-name>
docker service inspect --pretty <verified-service-name>
```

If no tasks are running, don't stare solely at published ports. Check:

- Replica counts, desired vs. actual.
- Errors in `docker service ps --no-trunc`.
- Placement constraints, node availability, and drain state.
- Image pull/auth or architecture mismatch.
- Resource reservations/limits and overlay networks.
- Task restarts and healthchecks.

### 11.3 Inspect published port configuration

```bash
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  <verified-service-name>
```

Output shows objects containing `Protocol`, `TargetPort`, `PublishedPort`, and `PublishMode` per API/Engine version.

**This shows the endpoint configuration stored by Swarm**, not proof that live client traffic reaches tasks. Verify networking, firewalls, processes, and runtimes independently.

### 11.4 Inspect networks

```bash
docker network ls
docker network inspect ingress
```

The Swarm `ingress` overlay underpins the ingress routing mesh. Network/container entries in `docker network inspect` reflect the queried node's local view; never assume every node displays identical remote task listings.

### 11.5 Test from a client, not only inside containers

For a published HTTP service:

```bash
curl -i --connect-timeout 3 \
  http://<reachable-node-ip>:18085/
```

Use a real reachable **lab node IP**. Running `curl` from manager localhost tests only one local path and can miss external firewalls or cross-node overlays. To verify a multi-node routing mesh, test from a client against **multiple node IPs**, including taskless nodes, within an authorized lab.

### 11.6 Logs depend on service, task, and driver

```bash
docker service ps --no-trunc <verified-service-name>
docker service logs --tail 50 <verified-service-name>
```

`docker service logs` depends on supported logging drivers (commonly `json-file` and `journald` in supported setups); not every logging driver or plugin supports retrieving logs via this command. For unsupported drivers, query the configured logging backend directly.

Never post raw logs containing tokens, request headers, or personal data to public issues. Never run `docker system prune` to “clear logs” before identifying root cause.

## 12. Lab A — Ingress routing mesh on a dedicated single-node Swarm

**Goal:** observe a two-replica service sharing **one published port** on the host, inspect service endpoints/tasks, and execute an HTTP request.

**Limitation:** a **single-node** Swarm cannot demonstrate a taskless node forwarding traffic; that requires the multi-node lab in Section 14. Lab A clarifies the difference between service published ports and container ports without provisioning multiple VMs.

**Prerequisites:** Linux Docker Engine supporting Swarm mode; CLI authorized on a **dedicated lab Engine**; ability to pull `nginx:stable-alpine`; free TCP port `18085` **open only inside the test environment**; `curl` on the client. If the Engine belongs to a production/shared Swarm, **never run init or create services arbitrarily**.

### 12.1 Preflight

```bash
docker context show
docker version
docker info --format '{{.Swarm.LocalNodeState}}'
docker info --format '{{.Name}}'
```

If the lab Engine is not yet in a Swarm, on an **authorized lab host**, initialize with the reachable IP of the advertise interface:

```bash
docker swarm init --advertise-addr <lab-manager-ip>
```

`<lab-manager-ip>` is a placeholder. On single-interface hosts the Engine can auto-select an address, yet **never run `swarm init` on hosts running other workloads without a plan**.

If Swarm is already `active` on a **dedicated lab Swarm you manage**, you may reuse it; if ownership is unclear, stop the lab. Never run `docker swarm leave --force` to reset a cluster that may hold state or quorum.

### 12.2 Confirm name and port availability

```bash
docker node ls
docker service ls
```

Verify `swarm-ingress-lab-005` does not exist and TCP port `18085` is unused. **Never delete an existing service of the same name if you do not own it.** On shared environments, request a dedicated port/cluster from an admin.

### 12.3 Create a service in ingress mode

```bash
docker service create \
  --name swarm-ingress-lab-005 \
  --replicas 2 \
  --publish published=18085,target=80,protocol=tcp,mode=ingress \
  nginx:stable-alpine
```

Meaning:

- Scheduler creates two nginx tasks per replicas.
- One published port `18085/tcp` attaches to the service.
- Each nginx task listens on `80/tcp` inside its container.
- The ingress routing mesh handles incoming connections on the published port.
- One host can run **two tasks** without each task binding a separate host port 18085.

Image tags here are for lab use only; production requires tested, vulnerability-scanned image digests per policy.

### 12.4 Wait for running tasks and inspect endpoints

```bash
docker service ls
docker service ps --no-trunc swarm-ingress-lab-005

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  swarm-ingress-lab-005
```

Wait until replicas reach `2/2` (assuming sufficient resources and image pull). Conceptual port fields expected:

```text
Protocol=tcp
TargetPort=80
PublishedPort=18085
PublishMode=ingress
```

This is not literal JSON output of a specific Engine version; read the actual structure returned.

### 12.5 Test a request from the lab host

```bash
curl -i --connect-timeout 3 http://127.0.0.1:18085/
```

Once nginx is ready and networking is intact, expect HTTP 200 with the default nginx page. **One HTTP 200 does not prove requests load-balance evenly across both tasks**, since default nginx serves identical content. Use `docker service ps` to confirm active task count; measuring distribution requires instrumenting backends with task identities across multiple connections.

### 12.6 Scale and verify the published port stays unchanged

```bash
docker service scale swarm-ingress-lab-005=3
docker service ps swarm-ingress-lab-005
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  swarm-ingress-lab-005
curl -i http://127.0.0.1:18085/
```

On a capable one-node lab, the service scales to three nginx tasks while **`PublishedPort` stays `18085`**. This illustrates that the routing mesh shares a single service-level port instead of assigning a unique host port per task.

If replicas stay below `3/3`, inspect errors, image pulls, and placement/resource limits rather than raising limits recklessly.

### 12.7 Clean up only the lab service

```bash
docker service rm swarm-ingress-lab-005
docker service ls
```

Removing the named service tells Swarm to stop/remove its tasks per lifecycle. Wait for completion before reusing the port. **Never run `docker swarm leave --force` as automatic cleanup**: it alters cluster membership and can break other workloads. Decommission a lab Swarm only if you manage it personally under a separate cleanup workflow.

## 13. Lab B — Comparing host publishing with ingress using a separate service

**Goal:** create a `mode=host` service to observe differences in node/task mapping and ports. Use **lab Swarm only**, choosing fresh port `18086` to avoid overlapping the ingress service.

### 13.1 Create a single-replica host-mode service

```bash
docker service create \
  --name swarm-host-lab-005 \
  --replicas 1 \
  --publish published=18086,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

On a single-node lab Swarm, the task runs on the sole node and host port `18086` accepts connections from permitted clients.

### 13.2 Inspect task and published endpoint

```bash
docker service ps --no-trunc swarm-host-lab-005
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  swarm-host-lab-005

curl -i --connect-timeout 3 http://127.0.0.1:18086/
```

Verify attributes:

```text
PublishMode=host
TargetPort=80
PublishedPort=18086
```

Here, connections to the host port bypass the service's ingress routing mesh.

### 13.3 What happens if you scale replicas up on one node?

**Conceptual observation only:** on a single node, two tasks cannot both bind fixed host port `18086/tcp`. Scaling to two in a **single-node lab cluster** leaves the second task pending/rejected for lack of an eligible node with that port free.

You do not need to intentionally break a service to understand this; examine placement diagrams, or test on a multi-node lab Swarm running two replicas across two nodes with free ports.

### 13.4 Cleanup

```bash
docker service rm swarm-host-lab-005
```

Delete **only the lab service**. Never run `docker service rm` on production names or clusters owned by others. If port `18086` remains busy, inspect other processes/services before acting.

### 13.5 Comparing both labs

| Attribute | Lab A ingress | Lab B host |
| --- | --- | --- |
| Initial service replicas | 2 | 1 |
| Published port | `18085` | `18086` |
| Target port | `80` | `80` |
| Publish mode | `ingress` | `host` |
| Can multiple tasks on one node share the fixed port? | Yes via routing mesh | No via direct fixed host port binding |
| Can a taskless node accept the service port? | Yes in multi-node Swarm if ingress works | No |
| Built-in L7 HTTP routing/TLS? | No | No |
| Requires external client + node verification? | Yes | Yes |

## 14. Lab C — Docker Stack and multi-node routing mesh test (optional)

**Goal:** on a **separately managed Swarm of two or three Linux nodes**, deploy a Stack containing an ingress-port service and a host-port service, and verify that a node without an ingress task still answers requests. **Never practice join/drain on production.**

### 14.1 Multi-node lab prerequisites

- Lab cluster with managers/workers, private networking, and permission for service/stack operations.
- Control traffic to managers (`TCP 2377`) and node-to-node `TCP/UDP 7946` and `UDP 4789` configured securely per deployment docs.
- Nodes can reach each other over proper advertise/data-path IPs.
- `nginx:stable-alpine` pullable on **every node**.
- Ports `18087/tcp` and `18088/tcp` free, with security groups allowing only lab clients.
- At least one node free of `ingress_web` tasks if verifying “taskless node” forwarding.
- Steps create cluster services; confirm `mesh-stack-lab-005` is unused.

Never commit Swarm join tokens to Git, chat, or public logs. Tokens are cluster credentials; protect and rotate per policy. This lesson **never asks you to repurpose production machines for a lab cluster**.

### 14.2 Swarm stack file

Create `stack.yml` in a dedicated lab folder:

```yaml
version: "3.8"

services:
  ingress_web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18087
        protocol: tcp
        mode: ingress
    deploy:
      replicas: 2
      update_config:
        parallelism: 1
        delay: 5s
        order: start-first
      restart_policy:
        condition: on-failure
    networks:
      - app_net

  host_web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18088
        protocol: tcp
        mode: host
    deploy:
      mode: global
      placement:
        constraints:
          - node.platform.os == linux
      restart_policy:
        condition: on-failure
    networks:
      - app_net

networks:
  app_net:
    driver: overlay
```

Meaning:

- `ingress_web` runs **two replicas** cluster-wide, yet `18087/tcp` can be accepted across nodes via the routing mesh.
- `host_web` runs **one task per eligible Linux node**, binding `18088/tcp` **directly on nodes hosting tasks**.
- `app_net` is a user-defined overlay for service-to-service traffic; it **does not replace the `ingress` network** Swarm uses for ingress publishing.
- No volumes, secrets, or databases; the lab creates no persistent data.
- `version: "3.8"` targets Stack/legacy Compose V3 syntax supported by `docker stack deploy`. Newer `docker compose` versions may warn that `version` is obsolete; that does not mean the Stack parser supports all modern Compose features.

### 14.3 Deploy and inspect tasks across nodes

On the lab Swarm manager:

```bash
docker stack deploy -c stack.yml mesh-stack-lab-005

docker stack services mesh-stack-lab-005
docker stack ps mesh-stack-lab-005

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  mesh-stack-lab-005_ingress_web

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  mesh-stack-lab-005_host_web
```

Wait for tasks to converge as expected. If host ports are occupied, host-mode tasks fail to start. If ingress overlay traffic is blocked, tasks may show running while cross-node clients fail intermittently.

### 14.4 Test a node without an `ingress_web` task

On the manager:

```bash
docker service ps mesh-stack-lab-005_ingress_web
docker node ls
```

Identify an **online cluster node not hosting an `ingress_web` task**. With two replicas across three nodes, an empty node is likely but **not guaranteed**: the scheduler could co-locate both tasks or pick nodes per policy. If none is taskless, never drain or alter live cluster placement solely to stage this test.

From a client inside the permitted lab network:

```bash
curl -i --connect-timeout 3 \
  http://<node-without-ingress-task-ip>:18087/
```

With a healthy routing mesh and firewalls, the request **returns HTTP 200** from an nginx task on another node. This is the core takeaway: a published ingress port accepts traffic on a node **not hosting a backend task**.

To test host mode, pick a node lacking a `host_web` task if placement creates one. Here, `host_web` is **global across eligible Linux nodes**, so healthy Linux nodes run a task; testing a taskless node in host mode requires a **1-replica replicated host-mode service** or a dedicated placement constraint rather than a global service.

### 14.5 Measure from multiple points instead of guessing

Test `curl` against `node-a`, `node-b`, and `node-c` on `18087`; record:

- Which node the client connected to.
- HTTP status, latency, and timeouts.
- Which node hosts each task.
- `docker service inspect` output.
- Node and overlay network state.
- Any correlation between failures and specific nodes.

Because default nginx pages are identical across tasks, **HTTP 200 does not prove exact load-balancing distribution**. Measuring per-task hit distribution requires task-identifying responses or backend logs/metrics rather than counting 200s.

### 14.6 Clean up the lab Stack

```bash
docker stack rm mesh-stack-lab-005
docker stack services mesh-stack-lab-005
```

`docker stack rm` triggers asynchronous service and network removal; immediate follow-up checks may still see lingering resources. Wait for cleanup to finish and verify project scope; **never run `docker swarm leave --force` on nodes belonging to non-disposable clusters**.

## 15. Security: the routing mesh can widen exposure surface

### 15.1 Treat published ports as public endpoints

Publishing a service via ingress exposes entry points across **multiple nodes**. Assuming an unauthenticated admin API is safe because “only one node runs the task and only it accepts traffic” is dangerous and wrong.

Before publishing:

- Define the audience: Internet, internal LB, VPN, private subnet, or host-local.
- Restrict source access with firewalls/security groups.
- Enforce TLS, authentication, and authorization on endpoints.
- Never publish databases, Docker Engine APIs, or unprotected metrics/admin dashboards.
- Apply policies to both ingress/edge proxies and application overlay networks.
- Perform port scans/attack-surface checks only within authorized scope.

### 15.2 Ingress overlay and apps have separate trust boundaries

Swarm's routing mesh provides **transport routing**, not:

- HTTP payload encryption.
- End-user identity authentication.
- Layer-7 attack protection.
- Shared session storage across replicas.
- Multi-tenant application/data isolation.
- Fine-grained network ACLs per backend.

Implement HTTPS/mTLS, auth, secrets, least privilege, rootless/non-root containers where supported, and dedicated security monitoring. Also **protect Swarm managers** and the Docker Engine API; anyone controlling the Engine holds immense power over workloads and secrets.

### 15.3 Client IPs and audit logs

When traffic traverses external LBs, NAT, or the routing mesh, applications may not see the original client IP directly on the socket. Headers like `X-Forwarded-For` are trustworthy only when:

- Reverse proxies sit at an explicit trust boundary.
- Applications **trust forwarded headers solely from trusted proxies**.
- Edge/LBs overwrite or sanitize headers instead of trusting client-supplied headers.
- Correlation/request IDs trace requests end-to-end from edge to backend.

Never base auth or rate limiting directly on unvalidated client-supplied `X-Forwarded-For` headers.

### 15.4 Manager ports vs. application ports

TCP `2377` serves the Swarm control plane—it is **not** a web app port. Unauthenticated Docker daemon API ports like `2375/tcp` are extremely dangerous and **must never be exposed publicly**. Never confuse management ports with published app ports.

`7946` and `4789` belong solely between trusted cluster nodes, never on the public Internet. Published app ports need dedicated inbound rules scoped to their intended audience.

### 15.5 Never dump Docker secrets via env/logs while debugging networks

When a service fails to connect, never dump full `docker inspect` or `printenv` outputs into public issues. Swarm secrets, service env vars, registry credentials, and internal overlay metadata can be sensitive. Extract only relevant fields such as `Endpoint.Ports`, task state, network names, error codes, and timeouts.

## 16. Common connectivity errors: verify the right layer before changing configs

| Symptom | Possible cause | First evidence to check | Remediation |
| --- | --- | --- | --- |
| Client gets `connection refused` on node published port | Port/protocol not published, daemon down, firewall REJECT | `service inspect .Endpoint.Ports`, `node ls`, firewall | Fix publish spec and inbound rules |
| Client times out on taskless node | Ingress overlay blocked, VXLAN/7946 broken, client-to-node firewall | Test per node, overlay reachability | Fix underlay/security groups; don't delete networks |
| Local `curl` works, remote `curl` times out | Host inbound firewall, cloud security group, NAT/LB | `curl` from external client network | Open published port strictly to allowed sources |
| `docker service ls` shows port yet `0/2` replicas | Image pull, placement, resource, or health failure | `docker service ps --no-trunc` | Fix scheduling/runtime first |
| `ss -ltn` does not show ingress port bound | Forwarding/NAT doesn't always appear as user-space listen socket | `service inspect` and `curl` | Don't rely on `ss` alone for ingress |
| Host mode works only on task-hosting nodes | Expected host-mode behavior | `service ps` and `mode=host` | Point LB at task nodes or use ingress |
| Host mode scale 3 on 1 node stays pending | Fixed published port collision | `service ps --no-trunc` | Use ingress, global, or multi-node/dynamic ports |
| Task listens on `127.0.0.1:80` | Process bound container loopback only | App config, test from task network | Bind container network address (`0.0.0.0`) |
| Published `protocol=udp` while app speaks TCP | Protocol mismatch | `Endpoint.Ports`, app listener | Align protocol and test with matching client |
| Wrong published port | Target and published swapped | Service inspect, container listen port | Fix spec per release plan |
| `EXPOSE 80` yet unreachable externally | No `--publish` configured | Service ports empty | Publish port if external access is needed |
| Firewall allows 18085 yet cross-node fails | UDP 4789 or TCP/UDP 7946 blocked | Inter-node network diagnostics | Fix overlay firewall/private network |
| Tasks run yet L7 returns 502 | Upstream app unready or wrong proxy target | LB logs, app health, `service ps` | Fix app readiness/proxy, not just Swarm |
| Large requests hang | Overlay/VPN MTU or PMTU blackhole | Compare payload sizes, packet captures | Tune MTU/network per runbook |
| Skewed traffic, not 50/50 | Keep-alive, long-lived connections, task capacity | Per-connection LB/task metrics | Measure real distribution; don't expect per-request split |
| Wrong client IP seen by app | LB/NAT/routing mesh altered source IP | Edge logs vs. app logs | Use trusted forwarded headers properly |
| Hostname/path routing broken | Swarm ingress is L4 only | LB config, HTTP Host/path | Add an L7 reverse proxy |
| HTTPS certificate errors | Missing TLS termination or wrong cert | Edge/backend TLS handshake | Configure certs/SNI/trust correctly |
| DNSRR service won't publish ingress | `endpoint-mode dnsrr` incompatible with `mode=ingress` | Service create error / spec | Choose VIP+ingress or DNSRR+LB/host mode |
| New node won't accept published traffic | Node join incomplete, firewall, or routing | `node ls`, overlay diagnostics | Check advertise/data-path IPs and node health |
| Manager fails to apply service update | Quorum/control-plane issue | Manager status, Raft/quorum | Restore quorum per runbook; never force-leave |
| Host-mode rolling update fails with `start-first` | Host port held by old task | Task scheduling error | Use `stop-first`, placement, or different port model |
| Stack service has no image | `stack deploy` doesn't build; worker pull failed | Task error “No such image”/auth | Push approved image digest to registry |
| `docker service logs` empty/unsupported | Logging driver doesn't support `service logs` | `LogConfig` driver | Inspect configured logging backend |
| Service hits DB via published port unstably | Using public ingress instead of internal overlay | Overlay DNS, topology | Use private overlay and service name |
| Swarm ingress healthy yet app returns 500 | App/downstream bug, not routing mesh | App logs, traces, DB metrics | Debug app; never reset ingress network |
| Port 18085 taken by another service | Published port conflict | `service ls`, endpoint inventory | Pick free port, review exposure |
| Multi-node tested on local Docker Desktop | Differs from Linux multi-node Docker Engine | Engine topology, VM networking | Test on proper Linux cluster lab |

### 16.1 Layer-by-layer diagnostics

Break “cannot connect” down into:

1. **Control plane:** does the service exist and do managers have quorum?
2. **Scheduling:** are tasks running on eligible nodes?
3. **Service endpoint:** are `TargetPort`, `PublishedPort`, `PublishMode`, and `Protocol` right?
4. **Process:** is the app listening on the right target port and interface?
5. **Node ingress:** can clients reach `node:published-port` across firewalls?
6. **Overlay:** can nodes communicate over UDP 4789 and gossip ports?
7. **Application:** are health, TLS, Host headers, auth, and dependencies sound?
8. **LB/proxy:** are backend pools, health checks, timeouts, headers, and TLS trust right?

Never start by deleting the whole Swarm or `ingress` network. That is a wide-blast operation requiring formal change procedures.

## 17. Runbook for investigating a non-working published port

### 17.1 Gather evidence before changing anything

On a **verified cluster manager**:

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'

docker node ls
docker service ls
docker service ps --no-trunc <verified-service-name>
docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  <verified-service-name>
```

Record service, stack, task IDs, node names, mode, target/published ports, timestamps, and observed errors. Never paste credentials, private node IPs, or raw inspect dumps into uncontrolled channels.

### 17.2 Isolate with a client × node matrix

Build a test matrix:

| Node | Hosts task? | Ingress port from client? | Host port from client? |
| --- | --- | --- | --- |
| A | Yes | Expected if backend healthy | Yes if host-mode task listens |
| B | Yes | Expected | Yes if host-mode task listens |
| C | No | **Still reachable via ingress** | **No** (no host task) |
| D | Node down | Unreachable | Unreachable |

This is the **logical expectation**; actual results depend on inbound/outbound firewalls, Swarm node state, overlays, and the app.

If A/B ingress pass while C times out, focus on **node C inbound networking or ingress overlay**, rather than blaming a “missing task” on C since ingress needs no local task.

### 17.3 Diagnosing host-mode scheduling

When `mode=host` and `docker service ps` reports pending:

- Check if the fixed published port is already taken on the node.
- How many eligible nodes exist?
- Do `deploy.placement.constraints` filter out too many nodes?
- Are nodes set to `availability=drain`?
- Is the service replicated or global?
- Is `start-first` update policy hitting a port collision?

Never flip to ingress mode just to make tasks start if an external LB depends on **direct host paths**. Changing modes alters traffic architecture and requires review.

### 17.4 Scoped changes and rollback

If changing a published port:

1. Identify clients/LBs currently using the old port.
2. Prepare firewall/security-group rules for the new port.
3. Determine whether old and new ports can run in parallel per service spec.
4. Update the service/Stack via release process; record config and owner.
5. Test from clients across all relevant nodes, not only localhost.
6. Cut over LB traffic with health checks active.
7. Close the old port only after the cutover window ends.
8. Log the change and retain rollback steps to the previous endpoint if needed.

Never use `docker service rm` or `docker swarm leave --force` to “reset a port” in production.

## 18. Performance and observability design for the routing mesh

### 18.1 Three measurement tiers

**External LB:** connection counts, HTTP requests, active backend nodes, TLS handshakes, error rates, and latency.

**Swarm networking:** published endpoint reachability, overlay traffic, packet loss/retransmissions, and host kernel/network saturation.

**Service tasks:** throughput, processing latency, CPU/RAM, app errors, and downstream dependencies.

If you only watch `docker service ls` reporting `3/3` replicas without tracking L7 errors or connection latency, you do not know whether the routing mesh serves real users well.

### 18.2 Long-lived connections and session affinity

WebSockets, gRPC streams, and HTTP keep-alive can pin one connection to one task for long durations. Scaling replicas up does not rebalance already-open connections. When a task restarts, those connections drop.

Mitigations:

- Build client reconnect/backoff and idempotency.
- Externalize session state or use L7 proxy affinity when needed.
- Eliminate reliance on per-replica in-memory sessions.
- Configure graceful shutdown, connection draining, and controlled rollouts.
- Monitor active connections per task, not just HTTP request rates.

### 18.3 Latency overhead from cross-node hops

The routing mesh can forward traffic from a receiving node to a task on another node. Latency overhead depends on topology, VXLAN framing, underlay latency, CPU/NIC capacity, and routing paths.

Never claim a fixed latency penalty for the routing mesh across all workloads. Benchmark realistically comparing:

- Ingress mode + external LB.
- Host mode + external LB targeting exact task nodes.
- Node-local vs. cross-node traffic.
- Edge vs. backend TLS termination.
- Small/large payloads, keep-alive, and streaming.

Weigh **operability and HA** alongside peak benchmark throughput.

### 18.4 Key signals to monitor

| Signal | Meaning | Action when abnormal |
| --- | --- | --- |
| Desired vs. running tasks | Real backend count | Check `service ps` and scheduling |
| Task failures/restarts | App/host/image issues | Logs, healthchecks, capacity |
| Published port connection success | Ingress/host reachability | Test node/client matrix |
| LB backend health | Node path and app health | Adjust pools, health checks |
| Request 4xx/5xx | Auth/routing/downstream app | Analyze HTTP traces |
| p95/p99 latency | Slowness at edge, overlay, or backend | Break down per tier |
| TCP retransmissions/packet loss | Network path issues | Underlay/MTU/firewall diagnostics |
| Overlay throughput | Cross-node data path | Capacity/encapsulation tuning |
| Node CPU/RAM/network | Congestion/host resource limits | Scale/rebalance per policy |
| DNS/service lookup failures | Service discovery | Check overlay/DNSRR/VIP |
| TLS errors | Certificate/terminator trust | Check TLS config |
| Node availability/manager quorum | Control plane | Swarm runbook |

### 18.5 Never treat one published port as a complete networking solution

The routing mesh exposes service ports, yet does not replace:

- Service-to-service network segmentation.
- Secrets/TLS management.
- Public DNS and certificate lifecycles.
- API gateways/ingress proxies.
- Persistent sessions/data consistency.
- Backups/database HA.
- Host patching and supply-chain security.
- Capacity planning and multi-site disaster recovery.

## 19. Common design mistakes

### 19.1 Using `docker run -p` and assuming Swarm works identically

`docker run -p 18085:80` publishes **one container on one Engine**; Swarm `docker service create --publish ...` publishes a **service endpoint** in ingress or host mode. The service orchestrator controls task placement, and the routing mesh can accept traffic on nodes without local containers.

### 19.2 Publishing every service port “for easier debugging”

Exposing DB, Redis, admin console, or metrics ports widens your attack surface. Debug over private overlays, secured jump hosts/proxies, centralized logs/metrics, and proper access controls—never publish internal services to ingress merely for laptop convenience.

### 19.3 Expecting Swarm to balance by HTTP path or cookie

Swarm ingress operates as service-level transport routing, not an HTTP gateway. Routing `/api` and `/admin` to separate services behind one public port requires an L7 proxy/gateway in front.

### 19.4 Using `mode=host` while pointing the LB at all nodes

Nodes without a host-published task do not forward to other nodes; LBs must maintain task-hosting pools or use global services/placement accordingly. This bug often stays hidden until scaling or rescheduling shifts tasks around.

### 19.5 Using `mode=ingress` while opening firewalls only on task nodes

The routing mesh lets clients hit taskless nodes **if inbound firewalls allow it**. Pointing an LB at all nodes while opening firewalls on only a subset causes intermittent failures depending on which node the LB picks.

### 19.6 Mixing DNSRR and ingress publishing in one service

This combination is unsupported under Swarm endpoint rules; choose either VIP + ingress or DNSRR + a dedicated LB/host-publishing design.

### 19.7 Ignoring fixed host ports during rolling updates

With a host-published fixed port held by an old task, `start-first` cannot place the replacement task on the same node. Choose `stop-first`, spare nodes, or decouple edge proxy ports from backend task lifecycles.

### 19.8 Testing HTTP 200 only from localhost

A localhost `curl` tests only one node and one path. In multi-node Swarm, run a test matrix from **external clients to every relevant node**, combined with task and overlay checks. One node returning 200 proves nothing about other nodes or cross-node paths.

### 19.9 Ignoring user sessions when scaling replicas

Sessions stored in one task's RAM break once traffic routes across replicas. Build stateless APIs or externalize session stores with controlled idempotency/affinity.

### 19.10 Mutating production config to experiment

`docker swarm init`, `docker swarm leave --force`, `docker node update --availability drain`, modifying the `ingress` network, or editing manager firewalls carry high blast radius. Experiment strictly in **isolated labs** or approved change windows with rollback plans.

## 20. Checklist before publishing Swarm ports

### Design

- [ ] Confirm which **target port** and interface the application listens on.
- [ ] Explicitly pick `published`, `target`, `protocol`, and `mode`.
- [ ] Verify whether the service truly needs a public endpoint or only internal overlay access.
- [ ] Choose ingress vs. host mode based on node placement, LB, latency, and availability.
- [ ] For host-mode fixed ports, factor in max tasks per node.
- [ ] For ingress mode, account for taskless nodes accepting requests.
- [ ] Decide where L7 proxying, TLS, auth, headers, and rate limiting live.
- [ ] Evaluate session/long-lived connection handling and graceful shutdown.
- [ ] Maintain a port inventory avoiding collisions and exposed admin/DB endpoints.
- [ ] Pin approved image digests/platforms rather than floating tags.

### Networking and security

- [ ] Nodes use reachable advertise and data-path IPs.
- [ ] Manager control-plane TCP 2377 is restricted to proper management networks.
- [ ] Node discovery TCP/UDP 7946 and overlay UDP 4789 are open only inside trusted underlays.
- [ ] Published app ports open solely to authorized clients/LBs.
- [ ] Never rely on standalone Compose localhost bindings to restrict Swarm ingress.
- [ ] TLS/certificates/secrets are managed cleanly at edge/backends.
- [ ] Never assume ingress overlays automatically encrypt all app data.
- [ ] Protect Docker Engine APIs and join tokens.
- [ ] Ensure monitoring/logs never expose credentials or unnecessary private topology.
- [ ] Never publish internal services just for quick debugging.

### Deployment

- [ ] Execute from the **right Swarm manager/context**.
- [ ] Stack file uses `docker stack deploy`-compatible syntax; images pushed for multi-node pulls.
- [ ] `docker service ls`/`ps` reach desired replicas, not merely service creation.
- [ ] `docker service inspect .Endpoint.Ports` confirms exact port/protocol/mode.
- [ ] External LB backend pools use health checks and track placement strategy.
- [ ] Test from clients outside the cluster against all ingress nodes.
- [ ] In host mode, include only task-hosting nodes in LB pools.
- [ ] Rehearse task/node failover and rolling updates in staging/lab.
- [ ] Measure request errors, latency, and long-lived connections.
- [ ] Maintain a rollback plan when changing published ports or publish modes.

### Troubleshooting

- [ ] Isolate control-plane, scheduling, node-port, overlay, and app failures.
- [ ] Never rely on `ss`/`netstat` alone to claim ingress publishing failed.
- [ ] Verify the app process listens on the container's target port.
- [ ] Verify inbound client firewalls and inter-node overlay paths.
- [ ] Read `docker service ps --no-trunc` for placement/image/health errors.
- [ ] Never delete/recreate the Swarm or `ingress` network before finding root cause.
- [ ] Never switch host mode to ingress quietly if LBs depend on direct paths.
- [ ] Verify application behavior and metrics after every change.
- [ ] Document endpoints, owners, sources, tests, and incident timelines.

## 21. Self-check questions

1. **What is Swarm's routing mesh for?** Forwarding connections hitting a published port on any Swarm node to a service task, even if the task runs on another node.
2. **Can a taskless node accept ingress traffic?** Yes, if node and network are healthy, the port is open, and valid backends exist.
3. **What does `target=80` specify?** The port the application inside the service task listens on.
4. **What does `published=18085` specify?** The port clients connect to on the node per publish mode.
5. **Does `EXPOSE 80` open a host port?** No; it is image metadata only.
6. **Is the default service port publish mode ingress or host?** Ingress unless configured otherwise.
7. **How do you publish UDP?** Specify `protocol=udp` and ensure the server actually listens on UDP at the target port.
8. **Does Swarm ingress terminate TLS automatically?** No; apps, proxies, or LBs handle TLS.
9. **Does the routing mesh do HTTP path routing by Host header?** No; that belongs to an L7 proxy.
10. **Does ingress mode need a separate host port per replica?** No; the service shares one published port via the routing mesh.
11. **Does host mode forward via routing mesh to tasks on other nodes?** No, not for that published port.
12. **Can host mode with a fixed published port run two tasks on the same node and port?** Not via normal binding; port collision occurs.
13. **Why do global services pair well with host-published fixed ports?** One task per eligible node avoids per-node replica port conflicts.
14. **Must clients know where tasks run under ingress mode?** Not necessarily; any reachable Swarm node works.
15. **What must clients/LBs know under host mode?** Which nodes actually host tasks and their published ports.
16. **How does an internal VIP differ from the routing mesh?** VIP handles internal overlay discovery/load balancing; routing mesh accepts external published-port traffic.
17. **What does DNSRR return?** Multiple task IPs for internal service discovery, leaving backend choice to client/LB.
18. **Can DNSRR be combined directly with `mode=ingress` published ports?** No under supported Swarm endpoint semantics.
19. **What does `docker service inspect .Endpoint.Ports` show?** Configured published/target/protocol/mode settings; not proof of working network paths.
20. **Which firewall ports are needed between Swarm nodes for overlays?** Typically TCP/UDP 7946 and UDP 4789, plus TCP 2377 for manager control plane per topology.
21. **Why never expose UDP 4789 publicly to the Internet?** It carries VXLAN overlay traffic and creates a severe attack surface.
22. **Can Swarm ingress ports always be restricted to loopback like standalone Compose?** Do not assume so; restrict access via firewalls, LBs, and networks.
23. **How does `docker service ps` help?** Shows tasks, nodes, states, and scheduling errors.
24. **If replicas show `0/3` with a published port, can HTTP succeed?** No; zero healthy backend tasks exist.
25. **Why is `curl localhost` insufficient?** It misses external clients, other nodes, and cross-node overlays.
26. **Does HTTP keep-alive rebalance every individual request?** Not necessarily; multiple requests share one TCP connection.
27. **Does the routing mesh guarantee sticky sessions?** No, not as a full L7 session affinity feature.
28. **When a task dies, do open TCP connections survive?** No; existing connections usually drop.
29. **Does `docker stack deploy` build images from Dockerfiles?** No, unlike local Compose; push images to a reachable registry first.
30. **Why can an image existing only on a manager fail on workers?** Workers must pull reachable images or local node artifacts.
31. **Does `docker service logs` work with every logging driver?** No; depends on driver support.
32. **If a host-mode service goes pending when scaling, what should you check?** Host port collisions, node availability, placement constraints, capacity.
33. **Ingress port on a taskless node times out while a task-hosting node works: what is suspect?** Firewalls or overlay/underlay paths for that taskless node, or the routing mesh path.
34. **Why shouldn't VIP/DNSRR be treated as external DNS?** They serve internal discovery, not public DNS records.
35. **Can ingress vs. host be picked solely from throughput benchmarks?** No; consider availability, LB automation, security, MTU, and operations.
36. **Does losing manager quorum kill data-plane traffic immediately?** Not necessarily; control-plane changes and active data-plane traffic must be checked separately.
37. **Why doesn't scaling up require adding published ports in ingress mode?** The service keeps one endpoint port while backend task count grows.
38. **Why is `start-first` tricky with host mode?** Overlapping old/new tasks on the same node fight for the fixed published port.
39. **How should client IPs be handled across proxies/routing mesh?** Configure logs and forwarded headers across explicit trust boundaries; never trust arbitrary client headers.
40. **What are the core prerequisites for multi-node routing mesh operation?** Running service tasks, right published/target/protocol settings, open inbound firewalls, and healthy inter-node overlay paths.
41. **What does a single-node lab prove, and what does it not?** Proves port sharing across service replicas/scaling; does not prove cross-node forwarding.
42. **Why never run `docker swarm leave --force` just to clean up a lab service?** It mutates cluster membership/quorum and endangers other workloads.
43. **When is an external L7 LB needed?** When TLS termination, host/path routing, WAF, sticky sessions, auth, health checks, or fine-grained traffic control are required.
44. **Should an internal-only service publish a port?** Normally no; use a user-defined overlay and service discovery.
45. **What is the most important takeaway?** **Ingress exposes service ports across Swarm nodes via the routing mesh; host mode serves traffic only on nodes running tasks, so placement and LBs must track them.**

**Remember:** **`target` is the app port inside the task; `published` is the client-facing port; `mode` selects the traffic path.** With **`mode=ingress`**, the routing mesh lets Swarm nodes accept requests and forward them over the ingress overlay to tasks—even on taskless nodes. With **`mode=host`**, ports bind directly on task-hosting nodes without routing-mesh forwarding, requiring careful placement, port-collision, and external-LB design. Keep **internal VIP/DNSRR** distinct from **published ingress**, restrict TCP 2377, TCP/UDP 7946, and UDP 4789 to trusted networks, open published ports strictly to intended callers, and use an L7 proxy for TLS, host/path routing, or sessions. When troubleshooting, inspect **right Engine → service/task → endpoint spec → firewalls → overlay → app** instead of wiping clusters or guessing internals.
