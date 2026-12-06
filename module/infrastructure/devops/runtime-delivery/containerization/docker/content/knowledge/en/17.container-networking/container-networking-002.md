# Network Drivers and the Scope of bridge, host, none, and overlay

## 1. Context and Lesson Objectives

When deploying applications with Docker, a container being “running” does not mean it is “reachable.” An API may listen on port 8080 inside a container yet remain unreachable to users; two containers may sit on the same machine yet fail to resolve each other's names; or services running on two different Docker hosts cannot communicate via a local bridge network. In these situations, you need to identify the **network driver**, network namespace, address/port, DNS, and network scope before modifying application code.

Docker supports several networking models; four drivers commonly encountered when learning Docker Engine and deploying services are:

- **bridge:** a private network for containers on **a single Docker Engine**, typically via a Linux bridge and forwarding/NAT rules where applicable.
- **host:** the container shares the **host's network namespace** in supported environments, reducing network isolation and eliminating bridge-style port publishing.
- **none:** the container has a network namespace but **is not configured by Docker with standard network connectivity**, leaving primarily loopback.
- **overlay:** a logical network that can connect containers/services **across multiple Docker hosts**, typically nodes in a **Docker Swarm**.

This lesson belongs to the **Container Networking** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. The module's goal is to master Docker Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, Compose, and deployment operations/security. Choosing a network driver is therefore not just a `docker run` flag; it directly affects service discovery, access control, resources, scalability, and troubleshooting.

After completing this lesson, you will be able to:

1. Explain network namespaces, endpoints, Docker networks, and how a container connects to one or more networks.
2. Choose among **bridge, host, none, and overlay** based on single-host vs. multi-host scope and isolation requirements.
3. Distinguish container IP addresses, host addresses, internal DNS, and published ports.
4. Use a user-defined bridge so containers communicate by name without publishing internal ports.
5. Understand the limitations of host networking, how it differs from `-p`, and the risk of port conflicts.
6. Use `none` when an application needs no network connectivity, while recognizing the security limits of this choice.
7. Understand the prerequisites of overlay/Swarm, service discovery, routing mesh, and inter-node ports.
8. Build safe labs, inspect configurations with `docker network inspect`, and diagnose connectivity errors systematically.

## 2. Foundation: Containers Do Not Have a Single “Docker Network”

### 2.1 Network Namespace and Endpoint

On Linux, a **network namespace** isolates objects such as network interfaces, routing tables, IP addresses, and listening TCP/UDP ports. Containers run with their own network namespace in standard isolated network modes, whereas `host` mode can share the host's namespace.

When a container connects to a Docker network, the Engine/driver creates a **network endpoint** and configures connectivity according to that network type's mechanism. With bridge, the conceptual model is typically a virtual Ethernet (`veth`) pair linking the container namespace to a bridge on the host; with overlay, cross-host traffic also requires overlay encapsulation and routing.

```mermaid
flowchart LR
    CLIENT["External client"] -->|"Host IP : published port"| HOST["Docker host"]
    HOST -->|"NAT / proxy per config"| BR["User-defined bridge"]
    BR -->|"veth / endpoint"| API["Container API : 8080"]
    BR -->|"veth / endpoint"| DB["Container DB : 5432"]
    API -->|"Service DNS name + private port"| DB
    HOST --> ENGINE["Docker Engine managing network"]
```

This diagram illustrates a bridge case on Linux. Not every platform, rootless setup, or Desktop environment uses the exact same datapath, bridge device, firewall backend, or proxy mechanism. What matters is recognizing the **logical path**, rather than hardcoding interface names or iptables chains from examples into your design.

### 2.2 Four Concepts Frequently Confused

| Concept | Meaning | Example |
| --- | --- | --- |
| **Network driver** | Connectivity mechanism and scope of a Docker network | `bridge`, `host`, `none`, `overlay` |
| **Network** | A set of connectivity/routing managed by the Engine | `project_backend`, `team_app_net` |
| **Container endpoint** | A container's attachment point on a selected network | Container's IP/route inside the bridge |
| **Published port** | Access mapping from the host to a container port in supported modes | `-p 127.0.0.1:18080:80` |

Do not treat `EXPOSE 8080` in a Dockerfile as a command that opens a port to the Internet. `EXPOSE` mainly declares expected ports in metadata; publishing ports belongs to container/service creation configuration, such as `docker run -p` or `ports:` in Compose.

### 2.3 Whose “localhost” Is It?

The address `127.0.0.1` / `localhost` always refers to the **loopback of the network namespace in which the process is running**:

- Inside a bridge container: `127.0.0.1` is **that container**, not the host, and not the neighboring database container.
- Across two separate bridge containers: each container has its own loopback.
- In host mode on Linux: the process uses the host network namespace, so `127.0.0.1` reaches the host namespace.
- With overlay: containers on different hosts still have separate loopbacks; calling `localhost` will not reach a service on another node.

Diagnostic principle: for container A to call container B, use **B's DNS/service name or appropriate address on the shared network**, not `localhost` out of habit.

## 3. Comparison Matrix of the Four Drivers

| Criterion | bridge | host | none | overlay |
| --- | --- | --- | --- | --- |
| Primary scope | Single Docker Engine/host | Host network namespace | Single container isolated from standard networking | Multiple Docker Engines in Swarm |
| Network namespace | Usually separate per container | Shares host namespace when supported | Separate, with no standard network endpoint | Separate, connected to a virtual network across hosts |
| Container IP | Usually has an IP in the bridge subnet | No separate bridge IP in host mode | No IP from a network driver; primarily loopback | Has an IP in the overlay network, depending on config |
| Communication with other containers | Over a shared network; user-defined bridge provides name DNS | Via host ports/addresses; no bridge DNS by default | No standard IP communication path | Over the overlay network and service discovery |
| External access | Usually via `-p` / publish, or intentional routing | Process binds host ports directly | Receives no external IP traffic through this driver | Services can publish via Swarm; depends on ingress/host mode |
| NAT / port mapping | Commonly present per Linux bridge config | `-p` has no bridge-style effect | None | Overlay transports between nodes; service publishing is a separate mechanism |
| Isolation level | Network-scoped isolation, but does not replace a full firewall | Reduced network isolation due to sharing the host stack | No standard IP networking, though other measures are still needed | Logical network separation between services/nodes |
| Special prerequisites | Available on standard Docker Engine | OS/backend dependent; limitations on Desktop/rootless | Very simple; available on standard Engines | Swarm and appropriate node connectivity; driver/network constraints apply |
| Primary use case | Web/API/DB on the same host; Compose | Workloads tightly coupled to the host network stack, monitoring, or specific performance needs | Offline batch jobs, file processing without networking | Services/tasks spanning multiple nodes in Swarm |

Do not pick a driver simply by guessing “which one is faster.” The choice depends on **required connectivity, infrastructure scope, threat model, complexity, and platform support**.

### 3.1 Practical Decision Tree

```mermaid
flowchart TD
    A["Does the workload need IP connectivity?"] -->|"No"| NONE["none (when networking is truly unnecessary)"]
    A -->|"Yes"| B{"Are components across multiple Docker hosts?"}
    B -->|"Yes, using Swarm"| O["overlay"]
    B -->|"No, single host"| C{"Need direct access to the host network stack?"}
    C -->|"Yes, privileges/ports evaluated"| H["host"]
    C -->|"No"| BR["User-defined bridge"]
    B -->|"Yes, not using Swarm"| OTHER["Look at CNI / networking of the other orchestrator; do not assume Docker overlay works automatically"]
```

Without special requirements, a **user-defined bridge** is usually the right starting choice for most Docker applications running on a single host.

## 4. Bridge Driver: The Practical Default on One Docker Engine

### 4.1 How Bridge Works

On Linux Docker Engine, the bridge driver creates a local bridge network so containers can connect through dedicated endpoints. Containers on the same user-defined bridge can typically communicate over each other's internal ports, while outbound traffic leaving the host can be NAT/masqueraded per configuration.

```bash
docker network ls
docker network create --driver bridge app-net-002
docker network inspect app-net-002
```

`docker network create` requires permission to create objects on the Engine; run it on a test Engine with an unused name. The Docker bridge driver has **local scope** and does not automatically extend to containers on another Engine merely because both hosts share a physical subnet.

### 4.2 Default Bridge vs. User-Defined Bridge

Docker Engine typically comes with a pre-created network named `bridge`. This is the **default bridge** (legacy) and differs in usability from a **user-defined bridge** that you create yourself.

| Capability | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Selection at runtime | Default in some `docker run` setups when `--network` is omitted | Selected via `--network app-net-002` |
| Container-name DNS resolution | No automatic service-name DNS like user-defined bridge; legacy alternatives have limitations | Resolves container names/aliases via embedded DNS |
| Grouping by application | Unspecified containers may all share the default bridge | Separates networks per project/workload |
| Customizing subnet/bridge options | Mostly daemon-level configuration for the default bridge | Dedicated network with custom IPAM/options |
| Connect/disconnect while running | More constrained in the default model | Typically supports `docker network connect/disconnect` depending on context |

**Recommendation:** if an application has an API and a database on the same host, create a **user-defined bridge** or use the default network created by Compose. Thanks to service-name DNS, the API does not need to hardcode container IPs that can change after recreation.

### 4.3 Container-to-Container Without Publishing Ports

Suppose containers `api` and `db` are on the same user-defined bridge. The API can reach `db:5432` by name when the database is actually listening on that port. You **do not need to publish the database port to the host** just so the API can connect.

```text
API container --(bridge DNS: db -> container IP)--> DB container:5432
                  No -p 5432:5432 needed
```

The `-p` flag creates access through the host for actors outside the container network; it is not a prerequisite for two containers on the same bridge to talk. An application running across separate networks needs a shared network, a valid gateway/router, or a specifically configured communication path.

### 4.4 Port Publishing and NAT

Example allowing users on the **Docker host** to reach a container's HTTP port:

```bash
docker run -d --name web-bridge-002 \
  --network app-net-002 \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Meaning: maps `127.0.0.1:18080` on the **host** to port `80` in the container using the supported publishing mechanism. The mapping is only useful if the container actually has an HTTP listener on port 80.

- `-p 18080:80` omits a host IP; by default it may bind broadly on the host depending on Docker/network settings, requiring evaluation of firewall/IPv4/IPv6 rules.
- `-p 127.0.0.1:18080:80` aims to restrict access to the host loopback in supported environments; still verify Engine version behavior, Docker Desktop/remote Engine behavior, and actual firewall rules.
- If Docker CLI connects to a remote Engine, `127.0.0.1` is evaluated on the daemon host, **not the machine running the CLI**.
- Bridge networks support NAT/routing per configuration; do not assume every access path goes through an identical iptables rule.

**Security:** published ports can expose services unintentionally. Publish only ports needed by users or gateways, apply appropriate host IPs/firewalls, and enforce application-layer authentication.

### 4.5 DNS in a User-Defined Bridge

Docker embeds a DNS resolver for containers on user-defined networks as supported by the Engine. Containers can resolve one another by **container name**, **network alias**, or Compose service name.

Example:

```bash
docker network create --driver bridge lab-bridge-002

docker run -d --name web-lab-002 \
  --network lab-bridge-002 nginx:alpine

docker run --rm --network lab-bridge-002 \
  busybox:1.36 nslookup web-lab-002
```

The last command runs BusyBox in **another container** to look up DNS for `web-lab-002`. The returned IP belongs to that network and is not an immutable address to store in application configuration. Names may only resolve from containers attached to the matching network.

Successful DNS resolution **does not prove TCP/HTTP works**: you must still verify the listener, network/firewall, port, and application health.

### 4.6 Internal Mode and Bridge Segmentation

You can create a bridge dedicated to internal communication:

```bash
docker network create --driver bridge --internal backend-internal-002
```

`--internal` aims to restrict outbound connectivity from that network per driver/Engine semantics; it does not replace a complete firewall/zero-trust policy. If a container is simultaneously attached to an internal network and another network with external routing, the container can still use paths provided by the other network.

To isolate a database from the outside, typically combine **not publishing the DB port**, attaching only required backend services to the network, granting least-privilege credentials, and enforcing firewall/host access policies.

### 4.7 Limitations and Trade-offs of Bridge

- Covers only containers attached to a local network of the **same Docker Engine**.
- Container IPs can change on recreation; do not hardcode them when service-name DNS is available.
- Publishing ports requires evaluating firewalls and host port conflicts.
- Virtual networking/NAT introduces some overhead depending on workload, though you cannot conclude host mode is always better for every application.
- Do not treat “different Docker network” as an absolute security guarantee: privileged containers, published ports, or compromised services can still create unintended paths.
- Routing to other subnets, IPv6, rootless mode, or Docker Desktop can differ from rootful Linux defaults; verify actual deployment conditions.

## 5. Host Driver: Sharing the Host's Network Stack

### 5.1 What Does Host Networking Mean?

In Linux environments supporting `host` networking, the container uses the **host's network namespace** instead of a separate network namespace attached to a bridge. Processes inside the container therefore see the host's interfaces, addresses, and ports within their privilege and process permissions. The container is not assigned a separate bridge IP for conventional publishing.

```mermaid
flowchart LR
    USER["Client"] --> NIC["Host IP and network stack"]
    NIC --> P1["Host application: :9000"]
    NIC --> P2["Process in --network host container: :8080"]
    NIC --> D["Other services on host"]
```

Example on a test Linux Engine:

```bash
docker run --rm --network host \
  busybox:1.36 ip addr
```

The output reflects interfaces in the host's network namespace on supported environments. Behavior may differ on Docker Desktop, Windows, or rootless setups; do not use this command to conclude every container on every platform sees the full host network stack unmodified.

### 5.2 Why Does `-p` Lose Its Meaning?

When using host networking on Linux, `-p HOST_PORT:CONTAINER_PORT` is unnecessary because the application already uses ports in the host network namespace. Docker typically warns that port-publishing flags are ignored when a container uses the host network.

For example, if a program inside the container binds `0.0.0.0:8080`, it uses port 8080 on the host via host networking. If another process already occupies that port, the container may start and the app may fail to bind, or the container may exit depending on error handling.

**Do not confuse this:** choosing `--network host` does not automatically make an app listen on all interfaces. An app binding `127.0.0.1` still listens only on loopback; an app binding `0.0.0.0` listens more broadly. You must consider IPv4/IPv6, firewalls, and port-binding permissions.

### 5.3 When Is Host Mode Reasonable?

Some cases to consider after evaluation:

- Observability or monitoring tools that must inspect the host network stack as part of their job.
- Workloads needing direct interaction with host sockets/ports/interfaces where bridge options fall short.
- Applications with specialized requirements for performance, multicast/broadcast, or connectivity patterns, after benchmarking and accepting reduced isolation.
- Controlled system networking tasks operated in an isolated environment.

Do not choose host mode just because you “don't understand how bridge port publishing works.” For standard web APIs and databases, a user-defined bridge provides clearer operational boundaries and avoids port conflicts.

### 5.4 Security and Scope Trade-offs

- **Shared ports:** two host-mode containers cannot bind the same host IP/port simultaneously in normal usage.
- **Reduced network isolation:** container processes can see or be affected by the host network namespace; review capabilities, user, seccomp, and other constraints.
- **No bridge DNS:** the container does not automatically become a member of a user-defined bridge just by being on the same host.
- **Published ports ignored:** Compose `ports:` configurations and host networking do not behave as someone used to bridge might expect.
- **Platform support varies:** certain Docker Desktop versions support host networking via opt-in configuration; Windows containers, rootless mode, and VM-backed networking have different limitations. Do not apply one Linux Engine description to all operating systems.
- **Not equivalent to root privileges:** host networking shares **networking**, not all host privileges or the entire filesystem/process namespace.

Combine host firewalls, minimal runtime privileges, and auditing when using the host driver.

## 6. None Driver: Container Without Standard IP Networking

### 6.1 Mechanism

`none` creates a container environment that Docker does not attach to a bridge, overlay, or external network. On Linux, the container primarily has a **loopback (`lo`)** interface, no Ethernet endpoint set up by Docker, and no route to the Internet through this network driver.

```bash
docker run --rm --network none \
  busybox:1.36 ip addr
```

Typically the output will not show an `eth0`-style interface configured by Docker as seen with bridge. Distinguish **having no standard IP connectivity** from “being unable to communicate externally by any mechanism.”

### 6.2 Suitable Use Cases

- Batch jobs that only process files from an input volume and write output back to a volume.
- Test runs that do not need package downloads, external APIs, DNS, or connections to other services.
- Format conversion or computation tools operating on pre-supplied data sources.
- Tests verifying that an application **does not depend** on the network to perform its function.

Example:

```bash
docker run --rm --network none \
  busybox:1.36 sh -c 'printf "offline result\n"'
```

This command prints to stdout and needs no network. In real work, mount input volumes read-only and output volumes/directories with least privilege.

### 6.3 Limitations to Understand Properly

- An application requiring a database, DNS, HTTP API, or package registry will not work as on bridge when `--network none` is set.
- `-p` cannot “open a port” for a `none` container because the driver provides no suitable network endpoint.
- Other communication channels, such as **bind-mounted Unix sockets**, shared files, or a privileged Docker socket, can still create external interaction. Thus `none` is not an absolute security sandbox.
- Images, volumes, and secrets can still be prepared outside the container's network namespace depending on deployment mechanics; `none` neither encrypts nor erases data.
- If a workload genuinely needs an external service, choose an appropriate network driver and connectivity policy rather than forcing `none`.

**Do not rely on `none` as the sole security measure** when running untrusted code. User namespaces, rootless mode, capabilities, seccomp/AppArmor/SELinux, mount permissions, resource limits, and Docker API governance remain necessary depending on the threat model.

## 7. Overlay Driver: Logical Networking Across Multiple Docker Hosts

### 7.1 Prerequisites and Architecture

`overlay` is commonly used in **Docker Swarm**, where multiple Engines participate in a cluster. An overlay network allows service tasks on different nodes to communicate over the same logical network even though they reside on separate physical hosts.

```mermaid
flowchart LR
    subgraph H1["Docker host A / Swarm node"]
      A1["Service task A1"]
      V1["Overlay endpoint A"]
    end
    subgraph H2["Docker host B / Swarm node"]
      B1["Service task B1"]
      V2["Overlay endpoint B"]
    end
    A1 --> V1
    V1 <-->|"VXLAN / underlay network"| V2
    V2 --> B1
    M["Swarm control / service discovery"] -.-> V1
    M -.-> V2
```

Overlay builds on an **underlying physical or virtual network (underlay)** that already connects the nodes. It does not replace setting up host addresses, routing, firewalls, and inter-node reachability.

A bridge network on host A and a bridge network of the same name on host B **do not automatically form an overlay**. Swarm requires a control plane/membership and the overlay driver.

### 7.2 Creating an Overlay Network in Swarm

On a **configured test Swarm manager**, you can create one:

```bash
docker info --format '{{.Swarm.LocalNodeState}}'
docker network create --driver overlay --attachable overlay-lab-002
docker network inspect overlay-lab-002
```

- `--driver overlay` selects the multi-node network type.
- `--attachable` allows standalone containers to join the overlay network in addition to service tasks, within supported scope and conditions.
- `docker network inspect` shows driver, scope, IPAM, options, and endpoints visible from that node/Engine.
- If the Engine is not in an active Swarm or the command runs on a worker node without network management rights, creating an overlay will fail.

**Do not run `docker swarm init` or `docker swarm join` on live production infrastructure just to test a command:** those operations alter the Engine's role, membership, and network control plane. Use a dedicated, authorized lab cluster.

### 7.3 Swarm Services and Standalone Containers

Overlay is typically used with **Swarm services**:

```bash
docker service create \
  --name web-overlay-002 \
  --network overlay-lab-002 \
  --replicas 2 \
  nginx:alpine
```

This requires a Swarm manager and permission to create services. `--replicas 2` only requests two tasks; Swarm may place both on the same node if constraints and resources allow. To prove overlay works **across hosts**, inspect the actual placement of each task:

```bash
docker service ps web-overlay-002
docker network inspect overlay-lab-002
```

With a cluster of at least two eligible nodes, verify that tasks are actually scheduled on different nodes before concluding a test verified cross-host traffic.

A standard container started with `docker run` can join an **attachable** overlay network per Swarm/daemon permissions and conditions; non-attachable networks are reserved for service tasks under that model.

### 7.4 Service Discovery in Swarm

Swarm provides DNS-based service discovery on compatible overlay networks. Depending on the service's endpoint mode, DNS can return the service's **virtual IP (VIP)** or records pointing to individual tasks when using **DNS round-robin (DNSRR)** mode.

| Concept | Role | Note |
| --- | --- | --- |
| **Service name** | Stable name for a group of tasks | Resolves only within the configured network/task scope |
| **VIP** | Virtual address representing the service, distributing to tasks | Not a fixed IP of a single container |
| **DNSRR** | Resolves to task addresses per service mode | Clients/load balancers must handle multiple addresses and task changes |
| **Task IP** | IP of a specific task/endpoint | Can change on reschedule/recreate |
| **Published port** | Entry point from outside the overlay to the service | Separate from internal service-to-service communication |

In internal application architectures, services on the same overlay can communicate via service name and target port **without publishing every port to the Internet**. DNS returning a valid name does not guarantee the app is ready: health/readiness checks, TCP/HTTP tests, logs, and metrics are still required.

### 7.5 Service Overlays and the Ingress Routing Mesh Are Not the Same

Docker Swarm has a special `ingress` network for the **routing mesh** when publishing service ports in ingress mode. A **user-defined overlay** connects tasks within the application network; it does not automatically expose service ports to the host.

Example publishing an HTTP service port:

```bash
docker service create \
  --name web-ingress-example \
  --replicas 2 \
  --publish published=18080,target=80 \
  nginx:alpine
```

In Swarm with routing mesh support, default ingress publishing can allow connections to the published port on eligible Swarm nodes, routing them to an active task. This differs completely from `docker run -p` on a local bridge.

If you configure `mode=host` publishing for a service, publishing has node-local behavior distinct from the routing mesh. Do not confuse **Swarm service publish `mode=host`** with a container selecting the **`host` network driver**; they both relate to ports/routing but are not the same parameter.

Executing publish commands must be controlled because they can open ports across the cluster. Use a lab cluster, check available ports, and grant only required network access.

### 7.6 Ports Between Swarm Nodes

For standard Docker Swarm/overlay deployments, review the inter-node traffic flows:

| Port / protocol | Common role | Principle |
| --- | --- | --- |
| **TCP 2377** | Swarm cluster management/control plane, especially to managers | Open only to authorized nodes/administrators |
| **TCP and UDP 7946** | Node discovery/gossip/communication | Allow among cluster nodes; do not expose to the public Internet |
| **UDP 4789** | VXLAN overlay data plane | Allow across trusted infrastructure networks; restrict sources |
| **ESP (IP protocol 50)** when overlay encryption uses the applicable IPsec mechanism | Encrypted overlay data transport as supported | Check firewall, platform, and actual encryption mechanism |

This list can change depending on `--data-path-port`, platform, and topology. Do not open all these ports publicly; configure them along **paths between trusted nodes** and check documentation for your Engine version.

If a node reaches `2377` but loses UDP `4789`, cluster membership/control plane may stay up while the **overlay data plane fails**. This is a classic example of why “Swarm shows tasks running” does not prove inter-task traffic is healthy.

### 7.7 Overlay Encryption and MTU

Overlay supports encrypting data between nodes via a driver option where supported by the platform, for example creating a network with `--opt encrypted`. Encryption adds CPU/packet overhead and has feature limitations; in particular, verify compatibility across Windows/Linux and Engine versions.

```bash
# Example only for an authorized test Swarm.
docker network create \
  --driver overlay \
  --attachable \
  --opt encrypted \
  private-overlay-lab-002
```

Do not assume every overlay automatically provides end-to-end application payload encryption. Overlay transport encryption and **application-layer TLS** protect different scopes and must be evaluated independently.

Overlay typically uses encapsulation such as VXLAN, which adds overhead and reduces the **effective MTU** compared to the underlay. Symptoms can include small packets succeeding while large requests hang or drop. Check path MTU, network configuration, and logs rather than simply increasing application timeouts.

### 7.8 When Should You Not Use Overlay?

- Only a single Docker Engine exists, and bridge suffices for the application.
- You are not running Docker Swarm and have no compatible control plane.
- Workloads require Kubernetes/CNI networking or another platform's model: Docker Swarm overlay does not replace that CNI.
- You cannot manage node firewalls, monitoring, or required resource controls.
- Network isolation or performance requirements have not been validated on overlay in the current infrastructure.

Overlay is a solution for **multi-node scope**, not a “superior version of bridge that must always be used.”

## 8. Multi-Network Containers: DNS and Routing Must Be Understood Clearly

A container can join multiple user-defined Docker networks depending on driver and configuration constraints. For example, a web service attaches to **frontend** to receive requests and **backend** to access a database, while the database sits only on backend.

```mermaid
flowchart LR
    CLIENT["Client"] --> FRONT["Published web port / frontend"]
    FRONT --> WEB["Web container"]
    WEB --> BACK["Backend bridge"]
    BACK --> DB["Database container"]
```

A sound segmentation model:

- Web can talk to DB on the backend network using DB's name/port.
- DB has no `ports:` exposing it directly to the host if unnecessary.
- Frontend and backend are separate networks; a service not attached to a network has no endpoint on that network.
- If web attaches to both an externally routed network and an `internal` network, do not assume none of web's traffic can leave externally.
- A multi-network container can have multiple IPs and routing paths; verify connectivity over the intended interface/network.

Example attaching an existing container to another user-defined bridge:

```bash
docker network connect backend-lab-002 some-container
docker network inspect backend-lab-002
```

This is illustrative syntax; `backend-lab-002` and `some-container` must exist and be safe to modify before running. Multi-network behavior does not apply the same way to `host` or `none`; inspect each network mode's constraints.

### 8.1 Distinguishing Docker DNS from Host System DNS

On a user-defined bridge, Docker provides embedded DNS to resolve container names/aliases while handling or forwarding external name queries per configuration. Docker DNS does not turn every external Internet service into an internal service name.

If a container resolves `db` but fails to resolve a public domain name, check:

1. Does the container have the right network and DNS configuration?
2. Is there outbound connectivity and an allowed upstream DNS server?
3. Is the network `--internal` or is a firewall blocking egress?
4. Does Docker Engine use a proxy, VPN, or custom DNS?
5. Does the application require specific DNS search domains or resolver behavior?

Avoid fixing DNS by hardcoding container IPs in application configs; those addresses can change on redeploy.

## 9. Docker Compose: Default Networks and Explicit Networks

### 9.1 Compose Normally Creates a User-Defined Bridge

With Compose on a standalone Docker Engine, a project automatically creates a default network so services can communicate by **service name**. Example:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"

  cache:
    image: redis:7-alpine
```

In the default setup, both services belong to the same project network; one container can reach the `cache` service by name on the network. **Nginx does not use Redis by default**; this illustrates network reachability and DNS, not a complete application configuration.

Distinguish:

- `ports:` on `web` allows clients on the host to access HTTP.
- `cache` does not need `ports:` for `web` or another service on the network to call port `6379`.
- Compose `depends_on`, if added, handles configured startup order/conditions rather than replacing application healthchecks and retries.
- The actual network name may be prefixed by the **Compose project name**. Check via `docker compose config` and `docker network ls` instead of hardcoding guessed names.

### 9.2 Compose with Separate Frontend/Backend Networks

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    networks:
      - frontend
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

This example shows a front service attached to two networks; cache attaches only to the internal backend. Depending on real deployment policy, add authentication, TLS, firewalls, and proper web proxy configuration. Setting backend to `internal` does not replace service-level security or protecting the Docker host.

Inspect configuration in a test project:

```bash
docker compose config
docker compose up -d
docker compose ps
docker network ls
```

`docker compose up -d` creates/starts services and networks, so run it only in an authorized project and environment; it is not mandatory for reading theory.

### 9.3 Standalone Compose Differs from Swarm Stack

A `driver: bridge` network in standalone Compose targets a single Docker Engine. For multi-host Swarm deployments, use services/stacks and `overlay` networks per Swarm's model, such as:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    deploy:
      replicas: 3
    networks:
      - shared_overlay

networks:
  shared_overlay:
    driver: overlay
```

This is an illustrative model, and the image URL is a placeholder. `docker stack deploy` requires a Swarm manager and a registry reachable by the nodes. Some Compose options do not apply identically in Stack/Swarm. **Do not assume `docker compose up` on a single Engine turns an overlay into a cross-host network.**

## 10. Lab A: Bridge, DNS, and Port Publishing

**Goal:** prove three distinct things: (1) containers on the same bridge resolve each other's names, (2) internal access needs no published port, and (3) publishing a port creates an entry point from the host.

**Prerequisites:** a test Docker Engine, permission to pull `nginx:alpine` and `busybox:1.36`, lab names not yet taken, and host port 18080 unused. When the CLI connects to a remote Engine, test HTTP from the Engine host itself or a valid reachable endpoint; **do not assume your laptop's localhost is the daemon's localhost**.

### Step 1 — Check Names to Avoid Overwriting Existing Objects

```bash
docker context show
docker network ls --filter name=lab-bridge-002
docker ps -a --filter name=web-lab-002
docker ps -a --filter name=web-published-lab-002
```

If a network/container with those names already exists, pick distinct lab names and substitute them consistently in every command. **Do not delete resources that do not belong to the lab.**

### Step 2 — Create a Bridge and an Unpublished Web Container

```bash
docker network create --driver bridge lab-bridge-002

docker run -d --name web-lab-002 \
  --network lab-bridge-002 \
  nginx:alpine
```

Container `web-lab-002` serves HTTP on the Docker network, but the command omits `-p`. Do not conclude that users outside the host can reach HTTP on a host port just because the container runs on port 80.

### Step 3 — Query DNS and HTTP from Another Container on the Same Bridge

```bash
docker run --rm --network lab-bridge-002 \
  busybox:1.36 nslookup web-lab-002

docker run --rm --network lab-bridge-002 \
  busybox:1.36 wget -qO- http://web-lab-002/
```

Expected result: `web-lab-002` resolves to an internal IP and BusyBox retrieves nginx's default HTTP page. This demonstrates **container-to-container** communication works without publishing port 80 to the host.

### Step 4 — Create a Second Container with a Published Port

```bash
docker run -d --name web-published-lab-002 \
  --network lab-bridge-002 \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

docker port web-published-lab-002
docker network inspect lab-bridge-002
```

On a suitable Linux Docker Engine host, you can test:

```bash
curl http://127.0.0.1:18080/
```

If the CLI is on another machine, running `curl` on your laptop will not automatically reach the daemon host's loopback. If the lab machine lacks `curl`, use another HTTP client; do not install `curl` into the nginx container just to test a published port.

### Step 5 — Inspect and Clean Up Lab Resources

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' web-lab-002
docker inspect --format '{{json .HostConfig.PortBindings}}' web-published-lab-002
docker rm -f web-lab-002 web-published-lab-002
docker network rm lab-bridge-002
```

Clean up only after confirming these are the exact objects you created. If other containers remain attached to the network, Docker may refuse to remove it; identify the owner first rather than forcing removal in a shared environment.

**Lab conclusion:** a user-defined bridge provides DNS for containers on the same network; port publishing is only required when you want an entry path from the host/outside the Docker network, and internal container names/IPs should not be hardcoded.

## 11. Lab B: Comparing `none` and `host` on Linux Engine

**Goal:** observe the difference between a container without a network endpoint and a container sharing the host's network namespace. This lab requires no public ports.

### Step 1 — Observe `none`

```bash
docker run --rm --network none busybox:1.36 ip addr
```

Check the listed interfaces. On a typical Linux Engine you will mainly see `lo`, without the `eth0` address of a user-defined bridge.

Do not use the presence of `/etc/resolv.conf` as proof that DNS is reachable: a nameserver can be written on disk even when no network path exists.

### Step 2 — Observe `host` (Only When Supported by the Platform)

```bash
docker run --rm --network host busybox:1.36 ip addr
```

On a Linux Engine supporting host networking, the output reflects interfaces in the host namespace, clearly differing from `none`. With Docker Desktop's dedicated host-networking mode or rootless/Windows environments, results may vary. If the command is rejected as unsupported, **note the platform limitation** rather than enabling unnecessary privileges.

### Step 3 — Compare Publishing Behavior

In a bridge network, a container needs `-p` to create a standard host-to-container mapping. With host networking, `-p` does not apply that way because the process already uses the host network stack. With `none`, `-p` also cannot create an IP endpoint that the container does not have.

You do not need to run a host-mode container opening a real port to prove this; explaining the namespace difference and checking the Engine docs/help suffices. If you do test a host-mode HTTP server, pick an unused port and run only on a lab host.

### Step 4 — Answers

1. Why doesn't `none` let a file-processing tool download dependencies from the Internet? Because it has no standard IP connectivity.
2. Why does host mode easily cause port collisions? Because processes inside the container and processes on the host share the same namespace/ports.
3. Why does an app on bridge calling `localhost:5432` normally fail to reach a DB in another container? Because loopback belongs to its own namespace.
4. Can `none` be used to block all access to host resources? No; file/socket mounts and Docker API permissions must still be controlled.

## 12. Lab C: `overlay` on a Test Swarm

**Goal:** identify overlay networks, service tasks, and multi-host scope without making changes to production.

**Run only if you have a configured and authorized Swarm lab.** Do not run `init`/`join` on a production Engine, do not expose inter-node ports to the Internet, and do not use unapproved tags/images in a shared cluster.

### Step 1 — Check Swarm

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
docker node ls
docker network ls
```

`docker node ls` requires Swarm manager privileges; if no manager is available, stop before creating services/networks. Do not alter cluster membership just to “finish the lab.”

### Step 2 — Create an Attachable Overlay

```bash
docker network create --driver overlay --attachable overlay-lab-002
docker network inspect overlay-lab-002
```

Verify `Driver` is `overlay`, `Scope` is appropriate, and the network name does not collide with active networks. When inter-node traffic requires overlay encryption, design network encryption up front and validate platform/performance; do not toggle options hastily on a cluster serving live services.

### Step 3 — Create a Service with Two Replicas

```bash
docker service create \
  --name web-overlay-lab-002 \
  --network overlay-lab-002 \
  --replicas 2 \
  nginx:alpine

docker service ps web-overlay-lab-002
docker service inspect web-overlay-lab-002
```

Tasks may land on the same node. If the lab has multiple nodes and requires testing **cross-host** communication, verify task placement, routing/firewalls, and test from an appropriate client on the overlay. Do not claim multi-host verification solely from `Replicas: 2/2`.

### Step 4 — Test DNS in an Attachable Overlay (Optional)

```bash
docker run --rm --network overlay-lab-002 \
  busybox:1.36 nslookup web-overlay-lab-002
```

If the environment supports standalone containers on attachable overlays, DNS can resolve the service via Swarm's mechanism. Add a meaningful HTTP test if you want to verify the data plane, since DNS and running task state do not prove stable application communication.

### Step 5 — Clean Up After the Lab

```bash
docker service rm web-overlay-lab-002
docker network rm overlay-lab-002
```

If the network is still referenced or tasks are still tearing down, network removal may be refused; re-check status and **do not accidentally delete another service's network**. Do not use `docker swarm leave --force` or reset the cluster just to clean up this lab.

**Lesson learned:** overlay operates across configured nodes with valid underlay connectivity; service discovery, published ports, and cross-node reachability must each be verified separately.

## 13. Observing and Diagnosing Network Drivers via Docker CLI

### 13.1 Read-Only Inspection Commands

```bash
docker context show
docker version
docker network ls
docker network inspect lab-bridge-002
docker inspect --format '{{json .NetworkSettings.Networks}}' my-container
docker inspect --format '{{json .HostConfig.NetworkMode}}' my-container
docker port my-container
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Replace `lab-bridge-002` and `my-container` with real objects. Not every container has port mappings or bridge-style `NetworkSettings.Networks`; `host` and `none` look different.

- `docker context show` identifies the target Docker Engine.
- `docker network ls/inspect` shows existing networks, drivers, scopes, IPAM, and attached endpoints within your visibility.
- `HostConfig.NetworkMode` shows the container's network mode configuration.
- `NetworkSettings.Networks` shows endpoints on attached networks, depending on mode/type.
- `docker port` shows the container's published port bindings when present.
- `docker ps` helps cross-check ports, though it does not replace firewall/traffic tests.

### 13.2 Inspecting from Inside a Container

On images containing suitable tools:

```bash
docker exec my-container ip addr
docker exec my-container ip route
docker exec my-container cat /etc/resolv.conf
```

These commands depend on available binaries. Distroless, `scratch`, or minimal runtime images **do not include `ip`, `sh`, or `cat`**; do not conclude a container is broken simply because a debug command is missing.

You can run a separate debug container on the right network if permitted, or use host observability tools, without having to add tools to production images. Do not mount the Docker socket or run `--privileged` just to inspect a DNS name.

### 13.3 Watching Network Events

```bash
docker events --filter 'type=network'
```

Events can include network `create`, `connect`, `disconnect`, and `destroy` depending on actions taken. An event indicates the Engine recorded a change, **not proof that HTTP communication succeeds**. Correlate with container logs, network inspect, healthchecks, and metrics.

### 13.4 Four-Layer Diagnostics

1. **Right network?** Check network driver, scope, Engine context, endpoints, and aliases.
2. **Right name/IP?** Use DNS on the same network; check target and address instead of hardcoding.
3. **Right port and listener?** Is the app listening on the container port and proper bind address? Is any required port published?
4. **Right path and policy?** NAT/routing, firewall, DNS, overlay underlay, host ACLs, MTU, and other security policies.

For example, “connection refused” generally points toward no listener at the destination or an active rejection, whereas “timeout” can relate to routing, firewalling, packet loss, or an unresponsive app. Neither symptom is conclusive until real data is inspected.

## 14. Common Errors and How to Handle Them

| Symptom | Related driver/context | What to check |
| --- | --- | --- |
| API container runs but host cannot reach it | bridge | Which port does the app bind? Is `-p` set with the right host IP/port? Firewall/remote Engine? |
| Two containers on the same host cannot resolve each other's names | default bridge or different networks | Create a user-defined bridge, attach both, and use the right name/alias |
| API calls `localhost:5432` while DB is in another container | bridge/overlay | Use DB's DNS name on a shared network, not the API's loopback |
| Added `EXPOSE 8080` yet port is unreachable from host | bridge | `EXPOSE` does not publish; configure `-p`/Compose `ports:` and verify the app listens |
| Published port already in use | bridge/host | Find which process uses the host port; change host port or design a gateway |
| `-p` has no effect | host or none | Check network mode; host uses host ports directly, `none` has no IP endpoint |
| Host networking works on Linux but behaves differently on Desktop | host | Check version, opt-in/backend mode, and platform limits |
| `none` container cannot reach DNS/API | none | Expected behavior; use `none` only for network-free jobs or choose another driver |
| DB port exposed externally | bridge/Compose | Remove DB `ports:` if unneeded, segment networks, apply firewalls and auth |
| Containers on different hosts do not talk despite same network name | bridge | Bridge is local only; needs Swarm overlay or another networking solution |
| `docker network create -d overlay` fails | overlay | Swarm not initialized/eligible, not on manager, or insufficient permissions |
| Swarm service running but cross-node traffic times out | overlay | Check UDP 4789, TCP/UDP 7946, routing/firewalls, and MTU |
| Swarm join succeeds but overlay data plane fails | overlay | Control plane differs from data plane; check VXLAN and inter-node paths |
| Overlay has two replicas but cross-host is unproven | overlay | Check `docker service ps` and node placement; test traffic between nodes |
| `no such network` or wrong project-prefixed network name | Compose | `docker compose config`, `docker network ls`, project name, and context |
| DNS returns old IP after recreation | bridge/overlay | Check TTL/client caching, name/alias, current endpoint, and retry logic |
| Multi-network service has no Internet access | bridge/internal | Check default route, internal networks, DNS, and firewalls on each path |
| App binds `127.0.0.1` so other containers cannot reach it | bridge/overlay | Bind the appropriate address in the container and restrict access via network/policy |
| Small HTTP packets work while large uploads hang | overlay | Check MTU, encapsulation, fragmentation, proxy, and packet loss |
| Overlay throughput slower than expected | overlay/encrypted | Measure CPU, throughput, latency, MTU, encryption, and native runner/underlay |
| Distroless image lacks `ping`/`ip` | all drivers | Use a debug image or host observability instead of concluding the container lost networking |
| Port 80 open on Docker host when thought internal-only | bridge/host | Check `-p`/`ports:`, host bind IP, firewall, Docker context |
| External client cannot reach Swarm service published port | overlay/ingress | Check `--publish`, ingress/host publish mode, nodes, firewall |
| Rootless Docker behaves differently from rootful Linux lab | bridge/host | Check backend/rootless limitations; do not infer directly from rootful host behavior |

### 14.1 Four Questions Before Editing Configuration

- **Which container calls which container?** Are the name, shared network, and port all correct?
- **Internal communication or external access?** Internal traffic on bridge/overlay usually needs no publishing.
- **One Docker Engine or multiple nodes?** Bridge does not span hosts; overlay depends on Swarm/underlay.
- **Which security boundaries must stay intact?** Do not open public ports, switch to host networking, or grant `--privileged` just to work around a DNS issue.

## 15. Security, Resources, and Network Scope Control

### 15.1 Network Drivers Do Not Replace Authorization

A user-defined bridge gives better connectivity boundaries for organizing an application, but containers still require:

- Authentication and authorization in APIs and databases.
- TLS when sensitive data or transport protection is required.
- Restricted published ports and proper firewalls/ACLs.
- Unprivileged runtime users, minimal capabilities, seccomp/AppArmor/SELinux, and mount restrictions.
- Secure secrets management, without embedding passwords in images or Dockerfiles.
- Monitoring network events, DNS, traffic, and application logs.

In particular, **host networking reduces network namespace isolation**; use it only with justification and after assessing host impact. Conversely, **`none` does not block** every communication channel if sensitive sockets or system privileges are mounted.

### 15.2 Overlay Requires Protecting Both Control Plane and Data Plane

- Do not expose Swarm/overlay ports to the Internet without strict requirements and controls.
- Restrict which nodes are authorized to join and administer the Swarm.
- Evaluate data-path encryption and application-layer authentication.
- Manage MTU, CPU, and network bandwidth because encapsulation/encryption consumes resources.
- Restrict which services may join the same overlay; do not place groups with different trust levels on one flat network.
- Record node placement, network topology, and Engine versions for incident diagnostics.

### 15.3 CPU, Memory, and Port Exhaustion

The network driver affects how traffic traverses the host and network, while resource limits still belong to cgroups/host/services. A CPU-starved container can cause HTTP timeouts that look like network errors. A gateway handling tens of thousands of concurrent connections can exhaust ephemeral ports or conntrack tables, rather than simply having a “slow bridge.”

When measuring performance, separate:

| Metric | Measurement source | Why it helps |
| --- | --- | --- |
| Latency, error rate, request timeout | Application metrics/traces | Separates app failures from transport issues |
| CPU/memory | `docker stats`, host metrics | Detects resource exhaustion causing slowdowns |
| TCP retransmits/packet loss | Host/network observability | Isolates network-layer problems |
| Network bandwidth and connection count | Host/interface metrics | Evaluates bottlenecks or conntrack pressure |
| DNS query latency/failures | Resolver/app logs | Isolates name resolution issues |
| MTU/fragmentation | Authorized network diagnostics | Detects overlay/VXLAN overhead |
| Service task placement | `docker service ps` | Verifies whether traffic actually crosses nodes |

Do not assume host networking is “optimal” without benchmarking under the same workload and equivalent security policies.

## 16. Design Scenarios and Driver Selection

### 16.1 Web API + PostgreSQL on One Machine

**Usually sound approach:** a user-defined bridge or Compose default network, publishing only the web/gateway port. PostgreSQL sits only on the backend network, and the API calls the database by service name.

Avoid using `host` for both API and DB when unnecessary; it risks port collisions and reduces control over the access surface.

### 16.2 Offline Document Processing Job

**Usable approach:** `none` with input/output volumes under appropriate permissions. The job needs no DB, API, or package downloads at runtime.

Still review mount permissions and data handling, because lacking a network does not prevent reading or writing sensitive files.

### 16.3 Tool Collecting Host Network Metrics

**Approach to consider:** host networking on an authorized Linux Engine, combined with minimal capabilities/privileges and operational documentation. The tool may need to observe host interfaces or sockets, though not every metric collector strictly requires host mode.

If it only scrapes a single endpoint on the host, bridge plus a suitable host access address sometimes suffices; choose based on actual needs.

### 16.4 Multi-Replica API Across Two Swarm Nodes

**Usually sound approach:** a user-defined overlay for internal task/service communication, plus an ingress published port or external load balancer per architecture. Control UDP 4789, TCP/UDP 7946, the manager plane, DNS, and MTU.

When not using Docker Swarm, do not assume you can substitute an orchestrator's networking simply by naming a network `overlay`. Follow the actual platform's networking model.

### 16.5 Building Applications with Dockerfile/BuildKit

**Container runtime** networking and the networking used **during a build** are not the same thing. BuildKit has its own network options/rules for `RUN` steps during builds; the resulting image can later be deployed on bridge/host/none/overlay independently of how the builder fetched dependencies.

Do not embed tokens in build args or grant host networking to builds just to fix package registry access without checking proxies, secret mounts, and builder network policies. Verify which steps require network connectivity and grant only the required scope.

## 17. Pre-Production Container Networking Checklist

### Design

- [ ] Identified the exact number of Docker hosts and whether Docker Swarm is used.
- [ ] Diagrammed which services call each other and which services accept external traffic.
- [ ] Selected **bridge** for single-host applications unless special requirements apply.
- [ ] Selected **host** only when sharing the network stack is needed and shared-port/isolation risks are accepted.
- [ ] Selected **none** for jobs truly needing no networking, without treating it as a complete sandbox.
- [ ] Selected **overlay** only when Swarm/underlay infrastructure supports it and inter-node ports are protected.
- [ ] Configured DNS/service names/aliases instead of hardcoded container IPs.
- [ ] Published only necessary ports, with sensible host IPs and firewalls.
- [ ] Accounted for OS, Docker Desktop, rootless, and image platform limitations.
- [ ] Ensured images/services have proper healthchecks, logging, and metrics.

### Verification

- [ ] `docker network inspect` confirms the right driver, scope, and endpoints.
- [ ] DNS queries from the **right container/network** succeed.
- [ ] TCP/HTTP tests to the **right port and listener** succeed.
- [ ] Host-to-container access works only on expected ports.
- [ ] Confirmed network isolation: databases are not unnecessarily published.
- [ ] For overlay, verified actual task placement and cross-node traffic, not merely running tasks.
- [ ] Measured latency, packet loss, MTU, and resources as needed.
- [ ] Tested resilience when containers/tasks recreate, DNS/IPs change, or nodes fail.
- [ ] Documented configuration, rollback plan, and accepted limitations.

## 18. Self-Check Questions

1. **Within what scope is the bridge driver typically used?** Containers on the same Docker Engine/host.
2. **Why use a user-defined bridge instead of the default bridge for multi-container apps?** It provides convenient name/alias DNS and workload-level network boundaries.
3. **Do two containers on the same bridge need `-p` to call each other?** Usually no; they call internal ports via matching names/IPs on the shared network.
4. **Does `EXPOSE 8080` automatically publish HTTP to the host?** No. You need publish configuration on the container/service if you want that entry path.
5. **Why does an API container calling `localhost` not reach a DB in another container?** Because the API's loopback resides in its own network namespace.
6. **How does host networking differ from bridge regarding addresses and ports?** Processes use the host network stack; `-p` does not apply as with bridge and host port conflicts can occur.
7. **Does host networking automatically grant root/full host privileges?** No; it relates to the network namespace, though it reduces network isolation and requires reviewing runtime permissions.
8. **What network interfaces does `none` have?** Typically only loopback in its namespace, with no external IP endpoint configured by Docker.
9. **Does `none` prevent a container from accessing a mounted Unix socket?** No; separate mount/permission policies are required.
10. **Where is `overlay` primarily used?** Multi-node Docker Swarm clusters and services/tasks needing a cross-host logical network.
11. **Do two hosts with identically named bridge networks form an overlay?** No; matching names do not establish cross-host connectivity.
12. **What does `--attachable` mean on an overlay?** It lets standalone containers join the overlay network when supported by Swarm/Engine.
13. **Why might two Swarm replicas not land on two different hosts?** The scheduler can place multiple tasks on the same node depending on resources and constraints.
14. **How does Swarm `ingress` differ from an application overlay?** Ingress serves the routing mesh when publishing service ports; application overlays handle task/service communication.
15. **Which ports/protocols are commonly critical for the overlay data plane?** UDP 4789 for VXLAN, alongside cluster communication on TCP/UDP 7946 in common configurations.
16. **Is opening TCP 2377 alone enough for the overlay data plane to work?** No. You must also check the data path and node-to-node firewalls.
17. **Does overlay encryption automatically replace application TLS?** No. They protect different scopes.
18. **Why can overlay encounter MTU issues?** Encapsulation adds overhead, making the effective MTU smaller than the underlying network.
19. **What network does standalone Compose normally create?** A project-scoped user-defined network, usually using bridge on a single Engine.
20. **Can a container join multiple bridge networks?** Yes, where supported; you must understand endpoints/routes and access separation.
21. **When DNS resolves a service name properly yet HTTP still fails, what do you check?** Port/listener, endpoint, firewall/route, application health, and logs.
22. **Does Docker context matter when debugging port issues?** Yes, because published ports and host networking belong to the target Docker Engine, which may be remote.
23. **Does choosing `host` guarantee higher performance for every workload?** No; you must benchmark and weigh operational/security risks.
24. **Can a `none` container run a job that reads/writes volumes?** Yes, if appropriate mounts/permissions are provided and no network is needed.
25. **Do Docker network drivers automatically protect applications from unauthorized access?** No; you must add authentication, TLS, firewalls, policies, and runtime security.

**Takeaway:** **bridge** suits services on a single Docker Engine and provides DNS on user-defined networks; **host** shares the host network stack, trading away isolation and bridge-style port publishing; **none** removes standard IP connectivity without replacing full sandboxing; **overlay** connects services across multiple Docker hosts in Swarm and depends on control plane, data plane, DNS, and firewall/MTU alignment. Choose the driver from the **required connectivity scope**, then verify with `docker network inspect`, DNS, TCP/HTTP tests, and live observation rather than relying solely on a container's running state.
