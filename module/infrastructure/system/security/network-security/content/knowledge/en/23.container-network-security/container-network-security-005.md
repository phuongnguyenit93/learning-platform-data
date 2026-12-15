# Docker Network Modes and Selection Risks: Designing Secure Container Networks

Within the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, choosing a **Docker network mode** determines whether a container gets its own network namespace or shares networking with the host or another container, which virtual network it attaches to, which endpoints it can exchange traffic with, and where Internet and control flows travel. This is an **architectural and security decision**, not merely a setting to make an application "pingable" or expose a port conveniently.

Docker offers common networking options such as **bridge, host, none, and container network namespaces**, as well as specialized drivers/scenarios including **macvlan, ipvlan, and overlay**. These terms are not strictly interchangeable: the **network mode** in a container run command specifies how the container joins a network namespace or network; the **network driver** governs how a Docker network is implemented. For instance, **bridge** is both a driver and a familiar connection mode, whereas **`container:ID`** is a mode that shares another container's network namespace rather than an independent network driver.

A poor choice can expose a database to the Internet via port publishing, allow a **host-network** container to see more host services than expected, put two application groups on an unnecessary shared broadcast domain, or leave inter-node traffic unprotected against assumptions. Other choices can create firewall bypasses, break DNS service discovery, blind monitoring tools, or block connectivity across Docker Desktop and rootless environments.

**Learning Objectives:**

- Distinguish **network namespaces, Docker bridges, veth pairs, the host stack, NAT, routing, Docker DNS, and port publishing**.
- Choose the appropriate option among **default bridge / user-defined bridge, host, none, container, macvlan, ipvlan, and overlay** based on trust boundaries.
- Know whether **container ↔ container, host ↔ container, Internet ↔ container, and container ↔ Internet** share or differ in policy.
- Identify risks including **lateral movement, exposed ports, Docker daemon/socket access, network escape/bypass, IPv6, DNS, overlay trust, and route/firewall drift**.
- Design **Docker Compose networks**, connectivity permissions, and firewall/egress policies without abusing network modes in place of authorization.
- Verify configurations using **`docker inspect`, `network inspect`, port lists, host firewall/flow logs, route inspection, and positive/negative tests** in authorized environments.

## 1. The Container Network Model: Which Layer Is Isolated?

On standard Linux Docker Engine, containers use **Linux network namespaces** for an isolated view of network interfaces, routing tables, socket bindings, and partial network state. The system may use **virtual Ethernet pairs (veth)** connecting the namespace to a host bridge while applying NAT, filtering, and Linux networking functions. Exact implementation varies by **network driver, OS, rootless vs rootful, Docker Desktop, and version**.

~~~mermaid
flowchart LR
    U["External client outside Docker host"] --> H["Host NIC and host firewall"]
    H --> N["DNAT / published port or proxy"]
    N --> B["Docker bridge / virtual fabric"]
    B --> V1["veth -> Container APP namespace"]
    B --> V2["veth -> Container DB namespace"]
    V1 --> S1["APP listening socket"]
    V2 --> S2["DB listening socket"]
    B -. "routing/NAT/forward filtering" .-> F["Host network controls"]
~~~

The diagram illustrates a **common Linux bridge network**, without implying every flow traverses the same NAT/proxy process. In **host mode**, the container shares the host's network namespace and does not go through a separate veth bridge under this model. On **Docker Desktop**, Docker Engine typically runs behind a VM layer, changing the host/container path.

### 1.1. A Network Namespace Is Not a Complete Sandbox

A network namespace isolates how a container views and controls interfaces and sockets per configuration. It **does not isolate**:

1. Host directories bind-mounted into the container.
2. Docker APIs/sockets or cloud credentials supplied to the workload.
3. The kernel shared between the container and the Linux host.
4. Linux capabilities, privileged mode, device mounts, and seccomp/LSM policies.
5. Applications reachable along permitted routes and firewall rules.
6. Data flowing through DNS, HTTP proxies, mounted secrets, and external services.

A container on the **`none`** network can still exfiltrate data by **writing to a host-mounted path, calling a mounted host socket, or using non-network capabilities** if those privileges exist. Never use **network isolation** as complete evidence of **workload isolation**.

### 1.2. Four Questions to Answer Before Selecting a Mode

- **Ingress:** who may connect from outside the host? Do you need a public endpoint, an internal reverse proxy, or same-host access only?
- **East–west:** which containers/services may this container talk to? What network identity or authentication is used?
- **Egress:** does the container need DNS, the Internet, registries, object storage, or internal databases only?
- **Control plane:** who can launch containers, create networks, switch network modes, publish ports, or alter rules? Those privileges can bypass any data-plane boundary.

## 2. Quick Comparison of Network Options

| Mode / Driver | Container Network Space | Strengths | Risks to Evaluate | Best Suited When |
| --- | --- | --- | --- | --- |
| **Default `bridge`** | Isolated namespace attached to Engine's default bridge | Easy to start; supports multiple containers on one host | Shared default network, less flexible discovery/isolation, shared-environment risk | Short-lived labs, controlled simple workloads |
| **User-defined `bridge`** | Isolated namespace on a user-created bridge | Name-based DNS, grouped networks, dynamic attach/detach | Containers on the **same network** can talk directly per policy; no per-port deny by default | Preferred default for multi-container apps on a single host |
| **`host`** | Shares network namespace with the host | Fewer virtualization layers; simplifies specialized workloads | Reduced network isolation, port collisions, service binding exposure, harder telemetry attribution | Specific approved agents/appliances requiring host networking |
| **`none`** | Isolated namespace with no normal network connectivity configured; retains loopback | No normal IP path to other networks | Does not replace host mount/daemon protections; unsuitable for networked services | Offline batch jobs, isolated processing |
| **`container:<id>`** | Shares another container's network namespace | Sidecar shares `localhost` and IP stack | Sidecar can access peer's internal listeners; cannot isolate per-container routes/ports | Co-trusted sidecars sharing a lifecycle |
| **`macvlan`** | Isolated namespace; container appears directly on L2 LAN per driver | Dedicated MAC/IP on physical network | Bypasses bridge NAT/host firewall assumptions; L2 exposure, switch/VLAN, MAC limits | Legacy apps/appliances requiring direct L2 LAN presence |
| **`ipvlan`** | Isolated namespace; uses ipvlan L2/L3 model | Reduces multiple-MAC demands; supports L3 routing by design | Complex routing/parent interface/host reachability; differs from bridge policies | Tightly managed L2/L3 networks needing dedicated IPs |
| **`overlay`** | Isolated namespace spanning multiple Docker hosts | Multi-node service-to-service and Swarm networking | Underlay ports, inter-node trust, encryption not automatic, routing mesh exposure | Multi-node/Swarm services with clear lifecycles |

**No mode makes an application "automatically secure."** Architects must verify routing, firewalls, identity, TLS/mTLS, Docker control-plane permissions, and observability tailored to each mode.

### 2.1. Mode Is Not Driver

Examples:

~~~text
docker run --network bridge ...        # Joins default 'bridge' network
docker run --network app_net ...       # Joins user-defined Docker network
docker run --network host ...          # Shares network with host (if supported)
docker run --network none ...          # No standard network configured
docker run --network container:api ... # Shares namespace of container api
~~~

A Docker network is created with **`--driver bridge`**, **`--driver macvlan`**, **`--driver ipvlan`**, or **`--driver overlay`** depending on the setup. When passing **`--network app_net`**, the container's mode is joining that network; `app_net`'s driver dictates the underlying data plane.

Commands in this article are **illustrative** and must only be run in authorized lab environments; most images and resource names are placeholders.

## 3. Bridge Networking: Foundation for Multiple Containers on One Host

### 3.1. What Is the Default Bridge?

On standard Linux Docker Engine, the default **`bridge`** network is pre-created; containers launched without a network flag often attach to it depending on daemon settings. Each container typically receives its own network namespace, a veth interface, an IP from the Docker-managed subnet, and an appropriate default route.

**Containers on the same bridge** can communicate per network/daemon policy, yet **automatic container-name resolution** on the default bridge does not behave like user-defined bridges. Legacy mechanisms like `--link` have drawbacks and should not replace modern service discovery.

~~~text
Docker host
  |
  +-- default bridge
        |
        +-- container-A: 172.x.y.a
        +-- container-B: 172.x.y.b

Container-A ↔ Container-B:
  Can communicate by IP on the same bridge per config/policy.
  Container names do not automatically get user-defined-bridge DNS discovery.
~~~

### 3.2. How Is a User-Defined Bridge Different?

Create a bridge dedicated to one application:

~~~bash
# Run only in an approved lab.
docker network create --driver bridge demo_app

# Inspect after creation; never run ad hoc on production outside change control.
docker network inspect demo_app
~~~

**User-defined bridges** commonly provide:

- **Service/container-name resolution** via Docker embedded DNS scoped to the network.
- Separation of workloads into **multiple bridge networks** with controlled membership.
- Dynamic attach/detach of containers to networks where supported.
- Custom IPAM/subnet, gateway, and driver options within supported bounds.
- No need to publish host ports for **two containers on the same user-defined bridge** to communicate.

Example:

~~~mermaid
flowchart LR
    P["reverse-proxy"] -->|app_net| A["api"]
    A -->|data_net| D["database"]
    P -. "Not on data_net" .- D
    P -. "public/host ports only when allowed" .-> H["Host ingress"]
~~~

**A two-branch network diagram does not prove `reverse-proxy` can never affect `database`:** the proxy can send requests to API that query the DB; API could act as an application-layer proxy; the host has routes/privileges; and workloads could be attached to another network. This is **connectivity separation**, not a substitute for application access control.

### 3.3. Behavior When Containers Share a Bridge

A common mistake is believing only containers with **`ports:` or `EXPOSE`** accept traffic from other containers. In standard Docker bridge networking, **a process listening on an appropriate address inside the container** is reachable by containers on the **same network** without publishing a host port; firewalls or custom restrictions can still alter this.

~~~text
Container DB:
  Process listens on 0.0.0.0:5432 inside its namespace
  No host -p or ports declared

Container APP on same bridge:
  Can connect to DB:5432 per network reachability/policy.

Client outside Docker host:
  Does NOT receive a host published port 5432 from this alone.
~~~

**Omitting port publishing** reduces external exposure from outside the host in common setups, but **does not create a per-port firewall between containers sharing a bridge**.

### 3.4. Limits of Bridge Separation

Two distinct user-defined bridge networks are normally isolated by Docker; containers attached solely to one cannot talk directly to containers attached solely to the other by default. However:

- A **multi-homed** container attached to both networks can reach services on both.
- A privileged host network actor or the Docker daemon can route or connect across namespace boundaries.
- Docker **published ports** or proxy/service ingress can expose paths between zones via host endpoints.
- Workloads with **`NET_ADMIN`, `privileged`, the Docker socket, or host networking** invalidate standard threat-model assumptions.
- Daemon settings, inter-container communication flags, and the Docker firewall backend affect behavior.

Therefore, user-defined bridges are a **useful segmentation layer**, not equivalent to a VPC with independent network firewalls or per-application mandatory access control.

## 4. Host Network Mode: Reduced Isolation, Expanded Host Surface

**`--network host`** attaches the container to the **host network namespace** on supported platforms. The container no longer receives its own namespace for interfaces, routing tables, or socket bindings as in default bridge mode.

~~~mermaid
flowchart LR
    H["Host IP stack / TCP-UDP ports"] --> P["Host process"]
    H --> C["Process in host-network container"]
    C -. "No separate container bridge/veth" .-> H
    P -. "Port contention / shared network namespace" .-> C
~~~

### 4.1. Security Consequences

1. **Loss of separate network namespace boundary:** the container sees host interfaces, routes, and socket contexts directly; exact capabilities to alter them still depend on Linux capabilities, user privileges, and host controls.
2. **Port collisions:** two processes cannot bind the exact same address/protocol/port without explicit socket-sharing options.
3. **Changed loopback scope:** `localhost` inside a **host-mode** container is the host network namespace's loopback, not an isolated container loopback.
4. **Different port-publishing semantics:** depending on Docker/OS, **`-p`/`--publish` flags are ignored** or lose bridge meaning because no separate DNAT mapping layer exists.
5. **Host service exposure:** container processes can reach host services bound to applicable addresses—including services assumed to be host-local only.
6. **Observability and attribution:** IP/port logs struggle to distinguish workload traffic from host traffic without process/cgroup/identity telemetry.

Do not claim every host-mode container **automatically gains rights to edit firewalls or sniff all packets**; those depend on capabilities, privileges, OS, and other controls. Still, **losing network isolation** is a major trust-boundary shift.

### 4.2. When Might It Be Appropriate?

Certain **host-level monitoring agents, performance-sensitive services, or workloads needing direct access to specialized host networking stacks** may choose host mode. Before approving it, ask:

- Can it use a **user-defined bridge + narrow published ports** instead?
- Does the agent genuinely require the **host network namespace**, or only an authorized socket/metrics endpoint?
- Does the container process run as a **non-root user**, drop unneeded capabilities, and apply seccomp/AppArmor/SELinux?
- Do host firewalls and cloud security groups control **actual bound ports**?
- Are there host services bound to **`127.0.0.1`** expecting not to be reachable by containers?
- Do **Docker Desktop/rootless** environments in use support host networking with the expected semantics?

**Docker Desktop host networking has different capabilities and limits than Linux Engine**, depending on platform/version/settings. Never copy a host-mode command from a Linux server to macOS/Windows assuming it sees all host interfaces or L2 identically to native Linux.

### 4.3. Never Use Host Mode to Work Around DNS Errors

If a bridge container fails to resolve an API name, the cause may be **DNS config, proxies, resolvers, firewalls, or default routes**. Switching to host mode to "make it work" hides the bug and expands network privileges. Diagnose DNS and paths before changing trust boundaries.

## 5. `none` Network Mode: Cutting Normal IP Paths

**`--network none`** creates a container without configuring connectivity to any standard Docker network. On Docker Linux, the namespace still retains a **loopback interface**, with no default veth/bridge/host routes as in bridge mode.

~~~text
docker run --rm --network none alpine:3.20 ip addr

Conceptual expectation:
  - Loopback (lo) exists inside the namespace.
  - No normal network interface/route to a bridge or the Internet.
~~~

This command is a **lab example** requiring an approved image containing the `ip` utility. Not every minimal image includes `ip`.

### 5.1. Use Cases

- Batch jobs processing data already present inside containers/volumes that **need no network**.
- Parsers/converters handling untrusted files where eliminating communication channels is desired.
- Testing network-stack isolation or verifying offline program behavior.

### 5.2. Limitations of `none`

**`none` is not an air gap** if the workload still holds:

- **Bind-mounted host directories**, allowing data writes readable or synced by other processes.
- **Host-mounted Unix domain sockets**, such as the Docker socket or privileged service sockets.
- **Privileged/device access**, kernel interfaces, or permissions to create/switch network namespaces.
- **Logging/output channels**, job orchestration, and artifact uploads executed by the host/control plane.
- Network attachments added later by an authorized actor if the lifecycle/daemon allows.

For stronger isolation, pair with **read-only filesystems, rootless/non-root UIDs, capability dropping, seccomp/LSMs, no Docker socket mounts, minimal volumes, secret minimization**, and controlled output channels.

## 6. Container Network Namespace Sharing: `--network container:<target>`

**`--network container:<target>`** places a container into **another container's network namespace**. Processes share IP addresses, interfaces, routing tables, and the TCP/UDP port namespace as supported by Docker/Linux.

~~~mermaid
flowchart LR
    N["Shared network namespace"] --> A["Container app process :8080"]
    N --> S["Container sidecar process :15000"]
    N --> L["127.0.0.1 shared loopback"]
    A --> L
    S --> L
~~~

This pattern is useful for **sidecar proxies, diagnostic agents, or lifecycle-coupled components**, but:

- **`localhost` is no longer private between app and sidecar.** Services bound solely to `127.0.0.1` in the shared namespace can be called by the peer if app policy permits.
- **Port bind collisions** can occur between app and sidecar in the shared namespace.
- The joining container typically cannot set **independent port mappings, DNS, MAC/IP, or network flags**; Docker enforces specific restrictions.
- If an untrusted sidecar is compromised, it can reach the app's local services in the shared namespace within process permissions.
- Namespace lifecycle transitions must be managed; terminating the target container impacts networking and diagnostics.

**Sharing a network namespace does not share filesystems, PID namespaces, or user namespaces** unless separately configured. Even so, **trust between sidecar and app must be high**, especially when the sidecar holds credentials or intercepts traffic.

## 7. Macvlan: Placing Containers Directly on an L2 Broadcast Domain

**`macvlan`** attaches containers directly to a physical/virtual Layer 2 network by design, typically giving each container **its own MAC address** and an IP on the parent interface's LAN/VLAN.

~~~mermaid
flowchart LR
    SW["Physical/virtual switch + VLAN"] --> H["Docker host parent NIC"]
    H --> M["macvlan network"]
    M --> C1["Container A: dedicated MAC/IP on LAN"]
    M --> C2["Container B: dedicated MAC/IP on LAN"]
    SW --> X["LAN peers / network firewall"]
~~~

### 7.1. Differences from Bridge NAT

- Containers can **appear as distinct network devices** to LAN peers, depending on switch and virtualization settings.
- Flows generally **do not use bridge-style host port publishing/NAT**, since containers join the LAN with their own IPs.
- **Firewall/NAT rules written for Docker bridges may not govern macvlan traffic** the same way.
- Network security must be enforced at **switches/VLANs, routers/firewalls, container hosts/endpoints**, and workload policies.
- **Promiscuous mode, MAC learning, and port-security** adjustments may be required; not all cloud providers or vSwitches allow multiple MACs.

### 7.2. Host-to-Macvlan Limitation

A well-known Linux macvlan property: **the host parent interface cannot communicate directly with macvlan child endpoints over the simple physical link**. Operators may need a **host macvlan subinterface with appropriate routing** or another design if the host must manage the containers. Solutions depend on macvlan mode and parent interface setup.

Never assume that because a container has a LAN IP, the host and host workloads can automatically ping or reach that IP.

### 7.3. Security Risks

1. **Bypasses private-bridge assumptions:** endpoints become direct LAN assets; non-Docker hosts can discover or reach them per VLAN ACLs.
2. **MAC/VLAN exposure:** can violate switch port-security, MAC table limits, and L2 policies.
3. **No NAT boundary:** services listening on macvlan IPs may be directly reachable without **`docker -p`**.
4. **Cloud/VM incompatibility:** hypervisors or cloud providers often block multiple MACs on one virtual NIC.
5. **Monitoring blind spots:** an IDS placed only on a Docker bridge will not see macvlan flows.

### 7.4. When to Choose It

Suitable for **network appliance labs, legacy apps requiring native L2 LAN presence, and certain broadcast/discovery services** once driver constraints and network rights are clear. Never use macvlan merely to avoid configuring a reverse proxy or DNS.

## 8. Ipvlan: Separating IPs Under L2/L3 Models

**`ipvlan`** lets containers share the parent interface's characteristics while receiving distinct IP addresses under **L2 mode** or **L3 mode**.

| Mode | Conceptual Model | Administrative Considerations |
| --- | --- | --- |
| **IPvlan L2** | Container IPs share the L2 segment per driver orchestration, typically sharing the parent MAC under Linux semantics | IPAM, switch/ARP/ND, VLANs, and reachability |
| **IPvlan L3** | Container subnets are routed through the parent/host, reducing broadcast dependency by design | Upstream router routes, return paths, router/firewall policies |

**IPvlan L3 does not automatically advertise routes to container prefixes upstream.** Without a valid return route or next hop, asymmetric one-way traffic drops even when container IPs and routes look right.

### 8.1. Risks to Check

- **Overlapping IP ranges** with host/LAN/VPNs or VPCs causing routing ambiguity.
- **Host/bridge firewalls not sitting on the packet path** as originally diagrammed.
- **IP address ownership, L2 isolation, and neighbor discovery** differing from bridge/macvlan.
- Verify **host–container reachability** rather than relying on bridge expectations.
- Understand constraints of **Linux Docker Engine, host kernel, vSwitch, and cloud provider** before deployment.
- Switching drivers **never protects applications** against authentication bypass or secret leaks.

### 8.2. Macvlan vs Ipvlan: Choose Based on Real Infrastructure

Macvlan is often selected when **an independent container MAC** is required on a LAN; ipvlan helps when **upstream networks forbid multiple MACs** or when L3 routing fits the topology. Actual security and viability depend on **switch topology, cloud policies, IPAM, ACLs, Linux kernel, and application behavior**.

Before committing, test **real deployment on your switch/vSwitch**, inspecting ARP/ND, upstream routes, and firewall visibility. Never treat a successful command on a Docker Desktop laptop as proof a driver works in a production cluster.

## 9. Overlay Networking: Connecting Multiple Docker Hosts

An **overlay network** in the Docker ecosystem is commonly paired with **Swarm mode** to connect containers/services across multiple nodes over an underlay IP network using encapsulation and endpoint orchestration.

~~~mermaid
flowchart LR
    subgraph A["Docker node A"]
        C1["Service A / overlay endpoint"]
        N1["Overlay driver"]
        C1 --> N1
    end
    subgraph B["Docker node B"]
        N2["Overlay driver"]
        C2["Service B / overlay endpoint"]
        N2 --> C2
    end
    N1 <-->|Encapsulated traffic over underlay| N2
    N1 -. "Host/underlay ACL" .-> F["Network controls"]
    N2 -. "Host/underlay ACL" .-> F
~~~

### 9.1. Overlays Do Not Automatically Encrypt

Encapsulation transports overlay packets across a physical network; **it does not guarantee data confidentiality or integrity**. In compatible Docker Swarm environments, overlay networks support **data-plane encryption via an appropriate driver option**, yet:

- You must **explicitly enable, verify, and test** the encryption option.
- Check compatibility, performance, and OS constraints; never assume uniform support across Linux and Windows nodes.
- **Cluster control-plane security** and **data-plane overlay encryption** are distinct scopes.
- Application-layer **service-to-service mTLS** may still be required for identity and access control.
- Underlay firewalls must still restrict **node-to-node control/data ports** per deployment topology.

Never run a cluster overlay over an untrusted network merely because you see the word "overlay."

### 9.2. Swarm Ingress Routing Mesh Is Not Overlay Service Isolation

In Docker Swarm, **published service ports** can use the **routing mesh/ingress** depending on publish mode. That accepts the port across multiple cluster nodes and routes it to an eligible task—**not solely the node running the container**.

When reviewing, separate:

- **Overlay network membership:** which tasks/services may talk internally.
- **Published service ports:** which nodes/IPs listen for ingress and accept external connections.
- **Host firewalls/security groups:** which nodes accept traffic from the Internet or other subnets.
- **Service authentication:** who is authorized to invoke APIs once connected.

Checking only the IP of the node running a task can miss **other cluster nodes exposing the ingress port**.

### 9.3. Overlays and Multi-Tenant Segmentation

A single overlay shared across multiple application groups creates broad **east–west reachability**. You should:

1. Separate network membership by trust boundaries and application need.
2. Enforce **service-to-service identity/mTLS** and role-based authorization.
3. Restrict permissions to **join/attach networks**, deploy services, and publish ports.
4. Monitor **overlay endpoint inventories, service discovery, inter-node flows, and node membership**.
5. Evaluate **MTU/encapsulation overhead, packet fragmentation, latency, and failover**.

An overlay is a multi-host connectivity mechanism; **it does not include a built-in policy engine like Kubernetes NetworkPolicy**. Do not conflate Kubernetes policy semantics with Docker Swarm unless an equivalent policy implementation exists.

## 10. Port Publishing, `EXPOSE`, Bind Addresses, and Internet Exposure

**Dockerfile `EXPOSE`** is **metadata/documentation** indicating ports an application expects to use; it **does not automatically publish container ports to the Docker host or Internet**.

In Docker bridge networking:

~~~bash
# Lab example: host port 8080 forwards to container port 80.
docker run --rm --name web-lab \
  --network demo_app \
  --publish 8080:80 \
  nginx:stable-alpine
~~~

When host bind IP is omitted, Docker may publish the port across **multiple or all host interfaces**, including IPv4/IPv6 depending on environment and daemon settings. Always inspect **actual bound listening ports**, never assuming `localhost`-only exposure.

### 10.1. Examples of Publish Forms

| Example | Typical Meaning | Security Checks |
| --- | --- | --- |
| **`-p 8080:80`** | Host port 8080 to container port 80 on default host bind addresses | Can expose broadly; check host IP, IPv4/IPv6, and firewall |
| **`-p 127.0.0.1:8080:80`** | Constrains host-side publish to IPv4 loopback per config | For local agents/reverse proxies; test remote reachability and Docker version |
| **`-p 10.1.2.3:8080:80`** | Publishes on a specific host IP | Does the IP exist? Does SG/firewall block out-of-scope sources? |
| **`-p 8443:443`** | Host port 8443 points to TLS service in container | Verify TLS identity/cert chain, trusted reverse proxy, and auth |
| **`--publish-all` or `-P`** | Publishes all exposed ports to dynamically allocated host ports per Docker semantics | Can inadvertently expose multiple services; inventory ports |
| **No `-p`** | No host port mapping created by this parameter | Communication on same Docker network or other routes may still exist |

**Version caution:** Certain older Docker Engine versions had cases where localhost-bound published ports could be reached from hosts on the same L2 segment under specific conditions; never treat **`127.0.0.1` binding** as your sole protection without testing on your target host and version. Host firewalls and network boundaries remain necessary.

### 10.2. Listening on `127.0.0.1` Inside the Container Differs from Host `127.0.0.1`

In **bridge mode**, if an app binds only **`127.0.0.1`** inside its container network namespace, it does **not listen on the container interface address** targeted by Docker port mappings or peer containers. That often causes publishing to fail.

Conversely, binding **`0.0.0.0`** inside a container allows same-network peers to reach it. Yet **`0.0.0.0` inside a container does not create a host published port** without `-p`, and **`0.0.0.0`** is a wildcard bind concept rather than a specific server IP to connect to.

### 10.3. Published Ports Can Bypass Naive Host Firewall Assumptions

Docker manages NAT and filtering rules in **`iptables`/`nftables`** or equivalent backends. On some Linux configurations, published-port traffic passes through Docker chains ahead of host firewall rules operators expect to block it, causing tools like **UFW** to behave differently than assumed.

Mitigations:

- Inspect the **active firewall backend and live ruleset** on the Docker Engine host.
- Enforce rules in **cloud security groups, upstream firewalls, or the proper host filtering hook**.
- Never delete Docker-managed rules arbitrarily, as doing so can break networking or expose alternate paths.
- On compatible iptables backends, **`DOCKER-USER`** is useful for filtering before bridge forwarding; **never assume this chain works identically across all versions or nftables backends**.
- When writing pre-DNAT IP/port rules, remember downstream chains may see **already-DNATed addresses/ports**; matching the original destination may require conntrack/firewall-specific features.
- Validate via **authorized external reachability tests**, not just reading firewall text configs.

## 11. DNS, Service Discovery, and Identity Confusion Risks

### 11.1. Docker Embedded DNS

On supported **user-defined Docker networks**, Docker provides **service/container-name resolution**, typically exposing an internal resolver at **`127.0.0.11`** from the container's perspective. This resolver forwards non-Docker queries to upstream DNS per Engine policy.

~~~text
Network: app_net

proxy  ---> resolves "api" ---> current container/service IP
api    ---> resolves "db"  ---> database endpoint on joined network

Do not publish a host port merely to call api by service name.
~~~

**A DNS name is not proof of authentication.** If a workload can join the network and register a colliding or misleading alias, or if DNS is altered, clients can connect to the wrong endpoint. Require TLS/mTLS, service authorization, restricted network membership, and orchestration controls.

### 11.2. Default Bridge vs User-Defined Bridge

Do not expect the default bridge to resolve container names like a user-defined bridge. If an app resolves names in Compose but fails when launched with ad hoc `docker run` commands, inspect **network membership, aliases, resolvers, and DNS policies** instead of switching the container to host mode.

### 11.3. DNS Security Remains Necessary at Other Layers

- **DNS queries** flow through the Docker resolver or upstream DNS; inspect routing and egress policies.
- **DoH/DoT** may travel directly from the app; do not treat Docker DNS as the sole visibility point.
- DNS answers may include **IPv6 `AAAA`** records causing clients to choose paths uncovered by IPv4-only firewalls.
- When multiple user-defined networks share **identical aliases**, verify resolution context and results inside the exact container.
- For database/identity endpoints, enforce **TLS hostname/identity verification** instead of trusting raw IPs returned by DNS.

## 12. IPv4, IPv6, NAT, and Actual Container Paths

### 12.1. Bridge IPv4 and NAT

In common Linux Docker bridge setups, containers receive private IPv4 addresses and can use Docker-managed routing/NAT for outbound connectivity when network, daemon, and host firewalls allow.

~~~text
Container APP 172.x.0.5:54000
      |
      | outbound request
      v
Host Docker bridge -> source NAT / routing -> external service
      |
      v
Internet / internal networks

Return traffic must match flow/NAT state and host policy.
~~~

**NAT is not access control.** A container can reach undesirable destinations unless default egress is restricted. Outbound firewalls, DNS policies, service identities, and workload-level authorization are still required.

### 12.2. IPv6 Requires Independent Evaluation

Docker supports various IPv6 setups depending on daemon/network configuration, and an IPv4 rule never implies IPv6 is controlled. When dual-stack is enabled:

- Verify **IPv6 address allocation and routes** inside the namespace.
- Check **IPv6 inbound/outbound firewalls**, NAT, or active routing modes.
- Confirm whether published ports expose **IPv6 host listeners**.
- Check DNS `AAAA` records and client address selection/Happy Eyeballs behavior.
- Review security policies for **neighbor discovery, router advertisements, and external traffic** within supported scopes.

**A container without a published IPv4 port** can still have an independent IPv6 path in routed configurations; never rely on IPv4-only Docker inspection output and ignore IPv6.

### 12.3. No Internet Does Not Mean No Network

An **internal bridge network** can be configured to restrict external connectivity; containers on it can still communicate internally per policy and potentially reach certain host/network services depending on deployment settings. If a container also attaches to a **second network with egress**, it can exit via that network.

**`internal: true` is not an absolute anti-exfiltration boundary.** Review multi-homing, host mounts, mounted sockets, application proxying, and Docker administrative privileges.

## 13. Rootful, Rootless, and Docker Desktop: Same Syntax, Different Paths

### 13.1. Rootful Docker Engine on Linux

A rootful Docker daemon holds very high privileges over host networking, namespaces, and firewall rules. Anyone permitted to use the **Docker socket/API** can launch containers with arbitrary mounts, privileges, or network modes; in common setups, controlling the Docker daemon approaches **host administrative control**.

Therefore:

- Never mount **`/var/run/docker.sock`** into untrusted applications.
- Never grant unnecessary application users rights to run Docker admin commands.
- Enforce **RBAC, approvals, scoped CI credentials, and Docker API auditing** wherever feasible.
- Consider **rootless mode, user namespaces, capabilities/LSMs** as risk-reduction layers while understanding remaining limits.

### 13.2. Rootless Docker

**Rootless Docker** runs the daemon and containers inside user namespaces, lowering host privileges needed for many tasks. However, the network stack often relies on **user-mode networking** (such as `slirp4netns` or `pasta`), making behavior for **host ports, source IPs, network performance, ping, low ports, and host reachability** differ from rootful Linux.

**Rootless does not mean every network driver works identically to rootful.** Test modes and drivers on your exact version and host policy rather than copying assumptions from another setup.

### 13.3. Docker Desktop on Windows/macOS

Docker Desktop typically runs Linux containers inside a **VM/virtualization layer**, meaning:

- Bridge interfaces reside **inside the VM**, not directly as Linux bridges on the host OS.
- **Host-to-container access and port forwarding** pass through an intermediary layer.
- Host network mode requires specific versions/options and differs from native Linux across protocol layers.
- **`macvlan`/`ipvlan`** generally cannot attach directly to the host's physical NIC like native Linux Engine.
- Traceroutes, firewall rules, and inbound exposure must be inspected across **host OS + VM/Engine + upstream network**.

A security review should document **Docker Engine version, OS, rootless/rootful status, Desktop/VM architecture**, and network backend. Never assume production equivalence just because Compose YAML runs on a laptop.

## 14. Segmentation and Access Control: Network Membership Is Only the Start

Docker networks separate endpoint groups, yet **a Docker bridge network is not zero trust by default**. Two containers on the same network can reach many of each other's listeners.

### 14.1. Designing Around Business Flows

Consider a three-tier architecture:

~~~text
External client -> Reverse proxy -> API -> Database

Allowed:
  Internet -> proxy:443
  proxy -> api:8080
  api -> db:5432

Denied by design:
  Internet -> api/db
  proxy -> db direct
  db -> Internet except approved maintenance dependencies
  unrelated service -> db
~~~

**Denied** flows must be enforced through **network membership, host/cloud firewalls, application authentication/authorization, and egress policies**. Keeping the proxy off the data network cuts direct reachability, yet does not stop it from exploiting a vulnerable API to impact the DB.

### 14.2. Distinguishing Reachability from Authorization

| Capability | Meaning | Example |
| --- | --- | --- |
| **Same-network membership** | Two containers have an IP route to each other | API and DB share `data` network |
| **TCP reachability** | Can open a connection to the listening port per policy | API connects to TCP/5432 |
| **Authenticated session** | Endpoint validates a legitimate identity | PostgreSQL authenticates API's DB user |
| **Authorized operation** | Identity is allowed to perform the specific action | API user may read only designated tables |
| **Observed successful access** | Evidence confirms the application executed the action | DB audit records a successful query |

**Being able to ping a DB does not prove permission to read the DB**; conversely, **ping failing** does not prove the TCP port is blocked, because ICMP often has separate rules.

### 14.3. Multi-Homed Containers and Bypass Paths

A container attached to both **`front_net`** and **`data_net`** can reach both, and can become an **application proxy/forwarding** pivot or exfiltration channel if compromised. Mitigations:

- Never attach **proxies/sidecars** to the data network without clear business need.
- Use per-service **application credentials** with least-privilege DB permissions.
- Never grant **`NET_ADMIN`, `privileged`, or the Docker socket** to arbitrary containers.
- Constrain outbound traffic with host/cloud firewalls or a policy engine compatible with your Docker model.
- Monitor **`network connect`/`disconnect`** events and Compose/service topology changes.

**A network driver is not a replacement for mandatory per-container egress policy enforcement.** Where strict blocking is required, select and test enforcement technology at the appropriate host, overlay, or cluster layer rather than trusting network names.

## 15. Docker Compose: Three-Tier Network Partitioning

### 15.1. Architecture Example

An illustrative stack with reverse proxy, API, and database:

~~~mermaid
flowchart LR
    U["Users / test client"] -->|Host published port| P["proxy"]
    subgraph APPNET["app_net (internal bridge)"]
        P --> A["api"]
    end
    subgraph DATANET["data_net (internal bridge)"]
        A --> D["db"]
    end
    P -. "Not on data_net" .- D
    D -. "No host published port" .- H["Docker host ingress"]
~~~

### 15.2. Annotated Compose YAML on Scope

~~~yaml
# compose.yaml — educational example, NOT a production-ready stack.
# Replace placeholder images and add real app/TLS config before deploying.
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"  # Local-facing only under this config.
    networks:
      - edge_net
      - app_net
    # Production requires explicit api upstream config and TLS/WAF at ingress.

  api:
    image: registry.example.invalid/team/api:1.0
    expose:
      - "8080"                # Metadata, not a firewall rule.
    networks:
      - app_net
      - data_net
    # Do not publish API directly on the Docker host.

  db:
    image: registry.example.invalid/team/db:1.0
    networks:
      - data_net
    # Never hardcode database passwords in this file.
    # Provision secrets, volumes, health checks, and real DB auth separately.

networks:
  edge_net:
    driver: bridge

  app_net:
    driver: bridge
    internal: true

  data_net:
    driver: bridge
    internal: true
~~~

**The configuration uses placeholders** and omits database credentials, volumes, health checks, and NGINX upstream routing: it is an exercise in **reading network membership**, not a complete deployment file.

### 15.3. Analyzing Protected vs Unprotected Aspects

| Control | Intended Goal in Example | Remaining Limitations |
| --- | --- | --- |
| **`proxy: edge_net + app_net`** | Receives requests and calls API | Multi-homed proxy can pivot if compromised |
| **`api: app_net + data_net`** | API talks to proxy and DB | API can reach any valid listener on `data_net` |
| **`db: data_net`** | Excluded from `edge_net`/`app_net`; no host publish | Docker host, daemon-privileged actors, or other paths still matter |
| **`internal: true`** | Restricts external connectivity on bridges marked internal | Does not replace app auth or block egress via a multi-homed proxying member |
| **`127.0.0.1` host bind** | Narrows example ingress on the host | Verify Docker version, host firewall, and remote reachability |
| **No host mode/`privileged`** | Preserves separate network namespaces | Must still restrict daemon socket, capabilities, mounts, and IAM |

**Network membership only reduces direct connection paths.** A client can still send legitimate requests to the proxy to exploit the API and alter the DB; defending against that requires **authentication, authorization, input validation, WAF/API controls, mTLS, and DB least privilege**.

### 15.4. Using Compose `network_mode` Properly

In Compose, **`network_mode`** selects modes like **`host`**, **`none`**, or sharing another service's namespace where supported by the platform.

~~~yaml
# INDEPENDENT snippets; do not paste verbatim into the Compose file above.
services:
  diagnostic:
    image: alpine:3.20
    network_mode: "none"

  shared_sidecar:
    image: alpine:3.20
    network_mode: "service:api"
~~~

**Do not specify both `network_mode` and `networks` on the same service** where Compose forbids the combination. With `network_mode: host`, bridge-style host port mappings **should not be used**; validation/ignore behavior varies by Docker/Compose version. With service-shared `network_mode`, remember that **`127.0.0.1` and the port namespace are shared**, no longer isolated endpoints.

### 15.5. When to Use One Network vs Multiple Networks

- Use **one dedicated user-defined bridge** for a group of microservices sharing similar trust and privileges when operational simplicity is preferred.
- Split **frontend, application, data, and management** whenever components do not need direct communication.
- Avoid creating **one giant network shared across all stacks** just for DNS convenience.
- Do not proliferate dozens of networks without owners, tests, or observability: misconfiguration complexity can outweigh benefits.
- When requirements call for **per-identity/port/egress policies** beyond Docker networks, add **host/network firewalls, service proxies, policy-capable platforms, or orchestration**.

## 16. Firewalls, Ingress, and Egress on a Linux Docker Host

### 16.1. Three Enforcement Points to Distinguish

~~~mermaid
flowchart TD
    E["External client"] --> N["Cloud SG / upstream firewall"]
    N --> H["Docker host listener / DNAT / packet filtering"]
    H --> C["Container network interface"]
    C --> A["Application listener + authorization"]
    C --> O["Outbound/egress routing"]
    O --> F["Host/cloud egress controls"]
    F --> D["External DNS/API/database"]
~~~

- **Cloud SG / upstream ACL:** filters traffic before it reaches the host; verify source CIDRs, ports, IPv4/IPv6, and network paths.
- **Docker host firewall:** shaped by Docker-managed rules, NAT/forwarding, iptables/nftables backend, daemon config, and network drivers.
- **Application/service policy:** restricts operations even after a connection reaches the listening port.

A rule stating "cloud SG allows Internet only to TCP 443" does not protect container-to-container traffic on a host bridge. Conversely, filtering inside a container does not secure unmanaged host ports.

### 16.2. `DOCKER-USER` and Its Applicability Conditions

On Linux Engine using a compatible **iptables backend**, the **`DOCKER-USER`** chain is the standard hook for filtering Docker-forwarded traffic ahead of certain Docker rules in the forward path. However:

1. **Not all traffic traverses `FORWARD`/`DOCKER-USER`:** host-local, host-originated output, loopback, or host-networking traffic can hit different hooks.
2. **DNAT may have already occurred** when packets reach the filter point; current destination may be the container IP/port rather than the original published host port.
3. With an **nftables backend**, equivalent chain placement and behavior differ.
4. The Docker daemon updates rules dynamically; editing Docker-managed chains directly without proper integration can break networking or lose rules.
5. **IPv6** requires its own address-family ruleset; IPv4 iptables rules do not govern IPv6 traffic.
6. Host mode and `macvlan`/`ipvlan` often require **policies at different hooks or upstream gateways**.

**Inspect the actual ruleset, trace the data-plane path, and use supported configuration hooks** instead of copying arbitrary iptables commands from the Internet.

### 16.3. Container Egress Needs Its Own Policy

A compromised workload can reach out to:

- Internet endpoints via Docker bridge NAT.
- Internal subnets reachable via the host/router.
- Host services or metadata/credential endpoints if topology/policy permits.
- DNS servers, HTTP proxies, object storage, databases, and third parties.

Egress design:

1. Inventory each service's **business destinations, ports/protocols, and DNS/identities**.
2. Enforce **default-deny or tight allowlists** at an enforcement point that sees the real packets.
3. Restrict access to **host management, the Docker API socket, and cloud metadata endpoints** when unneeded.
4. Plan **DNS egress**, proxy authentication, certificate verification, and IPv6 handling.
5. Verify **fail-open/fail-closed** behavior of proxies/firewalls/agents when external dependencies fail.
6. Capture telemetry and run **negative tests** proving unauthorized egress is actually dropped.

If a container connects to both an **`internal`** network and a default-egress network, never label it "no Internet access" merely because one network is internal.

## 17. Threat Model: Which Risks Arise from Choosing the Wrong Network Mode?

| Threat / Misconfiguration | Related Mode/Driver | Potential Impact | Control / Evidence |
| --- | --- | --- | --- |
| **DB exposed via published port** | `bridge` + `-p` | External callers reach DB directly if firewall permits | Port inventory, host bind IP, SG/firewall, external negative test |
| **Host `localhost` service reachable unintentionally** | `host` mode | Host-network workload calls host-local listeners | Network mode inventory, host services, capability and policy audit |
| **Lateral movement across services** | Shared bridge network | Compromised container reaches peer ports on same network | Split networks, app auth, host/network policy, east–west flow tests |
| **Multi-homed pivot** | Container on multiple networks | API/sidecar bridges across intended trust boundaries | Membership review, least privilege, egress policy |
| **Misleading `localhost` isolation** | `container:ID`/service sharing | Sidecar calls app endpoint assumed loopback-only | Shared namespace review, listener inspection, authorization |
| **False air-gap assumption** | `none` | Data still flows via host mounts, sockets, or artifacts | Mount/API audit, non-network controls, isolation tests |
| **Unintended LAN exposure** | `macvlan` | Container becomes a LAN node reachable per VLAN policy | Switch/VLAN ACLs, authorized container IP scans, network inventory |
| **Missing route/return path** | `ipvlan` L3/`macvlan` | Timeouts, asymmetric connections, tough troubleshooting | Effective routes, upstream ARP/ND, firewall logs |
| **Overlay traffic sniffed on underlay** | `overlay` without encryption | Loss of confidentiality under relevant threat models | Overlay encryption audit, wire/underlay check, mTLS |
| **Swarm ingress wider than expected** | `overlay` + published service | Port exposed across multiple cluster nodes | Swarm port publishing inventory, node SGs, external tests |
| **Untrusted container controls Docker** | Any mode if Docker API/socket mounted | Can spawn privileged/host-network containers or alter topology | API RBAC, daemon audit, no socket mounts, rootless where suitable |
| **IPv6 alternate ingress/egress** | `bridge`/`macvlan`/`host` | IPv6 path outside IPv4-only policy | IPv6 routes, host/container firewalls, AAAA/DNS tests |
| **Docker firewall drift** | `bridge` + iptables/nftables | Host firewall stops enforcing as expected | Ruleset review, post-deploy reachability/flow evidence |
| **IPAM collision** | Custom bridge/`macvlan`/`ipvlan`/overlay | Route ambiguity, VPN/CIDR overlap, outages | IPAM inventory, CIDR reviews, negative overlap tests |
| **Alias/DNS confusion** | User-defined networks | Connecting to wrong service or over-trusting names | Service identity, TLS/mTLS, restrict network joins |
| **Open metrics/admin port** | `host` or published bridge port | Debug/admin endpoints exposed | Authorized port check, bind addresses, auth, firewalls |
| **Connection resource exhaustion** | Any mode with network ingress | Exhausted sockets/RAM/CPU/conntrack | Rate/concurrency/timeouts, queue bounds, host/network monitoring |
| **Host routing/firewall tampering** | `host` network + broad capabilities | Alters host traffic handling | Drop `NET_ADMIN`/`privileged`, host security baseline, audit |

### 17.1. Proving Risk Severity Layer by Layer

A **published port** or **network route** establishes potential connectivity, not confirmed compromise. Distinguish:

1. **Potential exposure:** Docker host bound/published a port or a macvlan IP sits on the LAN.
2. **Network reachability:** an authorized test source actually reaches the listener under live ACLs/firewalls.
3. **Authentication/authorization:** which identities the application permits to use the service.
4. **Observed action:** logs confirm an operation was executed.

Never report "DB data leaked" simply from seeing TCP/5432 open; equally, **never treat an open port as harmless** simply because no successful unauthorized query was logged yet.

## 18. Case Study 1: Docker Database Exposed by Port Publishing

### 18.1. Hypothetical Context

A team deploys a database for an API on the same host. An old Compose file includes:

~~~yaml
# EXAMPLE REQUIRING REMEDIATION; not a recommended configuration.
services:
  db:
    image: postgres:16
    ports:
      - "5432:5432"
~~~

The team assumed that because the database sits on a **bridge network** with no public DNS record, the Internet cannot reach it. However, the Docker host has a **public IP** and an upstream firewall permits port 5432 from an overly broad CIDR.

### 18.2. Hypothetical Evidence

| Evidence | Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| **E1 – Compose config** | `db` publishes host port 5432 with no bind IP | Intent to open host mapping per Docker default | Does not confirm Internet reachability across all firewalls |
| **E2 – `docker port` / `inspect`** | Host binding on wildcard address | Mapping exists at Docker level | Does not prove how the app authenticates |
| **E3 – Cloud SG** | Inbound TCP/5432 allowed from broad CIDR | High potential exposure | Does not prove connections hit the DB |
| **E4 – Authorized external test** | TCP connection succeeds to `host:5432` | Network reachability confirmed | Does not prove data access |
| **E5 – DB auth audit** | Logs show failed authentication attempts | DB authentication surface is being probed | Does not prove successful login or exfiltration |
| **E6 – Firewall/flow logs** | Traffic from outside the app subnet | Unwanted connection attempts occurred | Requires assessing sources, scope, and timeline |

### 18.3. Proper Remediation

1. **Open an incident/change record**, inventory the DB listener, Docker mapping, and authorized sources.
2. **Restrict ingress immediately at the upstream firewall/cloud SG** per emergency policy while preserving admin access.
3. **Remove the DB's host port mapping** if the API shares a user-defined network and needs no host exposure.
4. Create narrow **`app_net`/`data_net`** networks; attach only services requiring the DB to `data_net`.
5. Enforce **DB authentication, credential rotation if suspected, TLS where appropriate, and least privilege**.
6. Run **external negative tests** against `host:5432`, **internal positive tests** for API→DB, and inspect firewall/DB logs.
7. Check for **IPv6 exposure, other Docker hosts, backup instances, and drift**.
8. If successful unauthorized authentication is found, expand investigation into data access per IR procedures.

### 18.4. Lesson

**Bridge mode does not block Internet ingress once a port is published to the host.** Combine **port inventory, host binding, upstream firewalls, and app auth**. Never label a database on an **`internal` network** as "unreachable externally" if it defines a host port mapping without verifying live behavior.

## 19. Case Study 2: Switching to Host Mode Exposes an Admin Endpoint

### 19.1. Context

An app normally runs on **`bridge`** with public ingress only through a reverse proxy. Following a performance incident, the deployment team switches the service to **`network_mode: host`** without auditing listeners. The app happens to expose a metrics/admin endpoint on **`0.0.0.0:9090`**.

### 19.2. Trust Boundary Shift

~~~text
Before change:
  Bridge container:
    APP listens on 0.0.0.0:9090 inside container namespace
    No matching host published port
    Access limited by container networks and host policy

After change:
  Container uses host network namespace:
    APP binds directly on host network addresses/port per OS behavior
    Host firewall / upstream SG alone governs ingress to 9090
~~~

If the cloud SG or host firewall inadvertently allows port 9090, or an untrusted internal network routes to the host, the endpoint becomes exposed far wider than intended.

### 19.3. Response and Prevention

1. Compare the **network mode change, container process listeners, host listening ports, and SG/firewall rules**.
2. Check whether the metrics/admin endpoint enforces **authentication, narrow binding, and avoids leaking sensitive info**.
3. Revert to a **user-defined bridge** unless host networking is strictly required.
4. If host mode is truly needed, restrict bind addresses/ports, filter ingress/egress, and drop capabilities.
5. Run authorized external/internal tests confirming the metrics endpoint is reachable only from the monitoring zone.
6. Add CI/IaC guardrails requiring security approval for **`network_mode: host`**.

**Lesson:** Never treat host mode as a default "performance trick"; measure bottlenecks first and audit every listener that **automatically binds to the host network**.

## 20. Case Study 3: Macvlan and Overlay Causing Segmentation Assumptions to Fail

### 20.1. Macvlan on an Internal VLAN

A legacy application needs a dedicated IP on the operations VLAN. A team moves it from bridge to macvlan, forgetting to update firewall diagrams: previously the port went through host publishing and host filtering, whereas now the container holds its own LAN IP.

**Likely outcome:** hosts on the VLAN can reach the container at its own IP per switch/router ACLs; host firewall rules built for Docker bridges may no longer inspect the flow as before.

Verification steps:

- Verify parent interface and VLAN ID; ensure switches support the required topology and MAC learning.
- Ensure container IP/CIDR/gateway do not overlap and belong to approved IPAM.
- **LAN-edge network ACLs/firewalls** restrict permitted sources.
- Design host ↔ macvlan connectivity explicitly if monitoring/management requires it.
- Place flow/IDS sensors appropriately—not solely on the Docker bridge.

**Do not conclude macvlan gives the container "host root privileges."** It changes **network attachment and L2 exposure**, while OS/filesystem/daemon access depend on separate controls.

### 20.2. Swarm Overlay and Data-Plane Encryption

A Swarm app runs over an overlay across two nodes. The security team assumes that because the cluster control plane uses mutual TLS, **all inter-node application traffic is encrypted**.

The risk is **conflating two distinct layers**. Verify:

1. Is the compatible overlay **encryption option** enabled?
2. Which nodes/workloads may **join the overlay** and receive workload IPs?
3. Does the underlay firewall allow only **strictly required node IPs/ports**?
4. Is **application-layer mTLS** enabled if end-to-end service authentication is needed?
5. Does Swarm ingress publish ports on **nodes outside the intended ingress tier**?
6. Do MTU/encapsulation or failover introduce packet loss or bypasses?

**Lesson:** An overlay provides multi-host connectivity; explicitly prove **encryption, membership, ingress exposure, and identity**.

## 21. Investigating Docker Networks: Non-Invasive Diagnostic Workflow

### 21.1. Capture State Before Changing Configuration

First record **Docker host, Engine/rootless/Desktop type, container ID/service, timestamp, error, and target flow**. During an active outage, prioritize **read-only Docker queries** to avoid accidentally deleting networks or breaking traffic.

~~~bash
# Run only on an authorized Docker daemon.
# List Docker networks: name, driver, and scope.
docker network ls

# List running containers including published port notation.
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'

# Check a container's network mode.
docker inspect --format '{{.HostConfig.NetworkMode}}' api-container

# Check Docker networks the container is attached to.
docker inspect --format '{{json .NetworkSettings.Networks}}' api-container

# Check host-published ports for the container.
docker port api-container

# Inspect driver, subnet, gateway, and endpoints on an authorized network.
docker network inspect app_net
~~~

**Sensitive data note:** `inspect` outputs may expose internal IPs, service names, and labels/metadata. Never dump full **`docker inspect`** output or environment/secret values into public tickets; extract only relevant fields.

### 21.2. Inspecting Inside the Container

If the image includes the necessary tools:

~~~bash
# Inspect only authorized containers, networks, and services you own.
docker exec api-container ip address
docker exec api-container ip route
docker exec api-container ss -lnt
docker exec api-container cat /etc/resolv.conf

# Test DNS and application connectivity to an authorized endpoint.
# curl/getent may be absent in minimal images.
docker exec api-container getent hosts db
docker exec api-container curl -fsS http://api:8080/health
~~~

When an image lacks a shell, `curl`, `ip`, or `ss`, use **approved debugging tooling, platform telemetry, or a test container on a lab network**; avoid installing tools or adding capabilities to production containers just to inspect.

### 21.3. Troubleshooting by Failure Symptom

| Symptom | Likely Cause Category | Priority Evidence |
| --- | --- | --- |
| **Container cannot resolve service name** | Not on same user-defined network, wrong alias, upstream DNS, service lacks endpoints | Network membership, resolver, service/aliases |
| **Resolves OK, TCP connect fails** | Listener bound to loopback, route/ACL, app down, host firewall | Listener, IP/port, flow logs, app health |
| **Peer container connects, host cannot** | Port unpublished, host route/firewall, or driver restriction | `docker port`, host bind, network driver |
| **Host connects, Internet cannot** | Loopback bind, SG/ACL, host firewall, NAT/public IP | Host listeners, external test, firewall logs |
| **Public endpoint unexpectedly reachable** | `-p` all interfaces, host mode, macvlan LAN, Swarm ingress | `docker port`, network mode, host/SG logs |
| **Container lacks Internet** | `internal`/`none`, DNS, default route, SNAT/conntrack, rootless setup | `network inspect`, route, DNS, egress logs |
| **IPv6 takes a different path than IPv4** | Dual-stack config, IPv6 publish/default route | IPv4/IPv6 listeners, routes, firewalls |
| **Macvlan host cannot ping container** | Host/macvlan namespace behavior, routing/parent interface | L2/L3 topology, host subinterface, ARP/ND |
| **IPvlan L3 one-way connectivity** | Missing upstream return route or asymmetric firewall | Bidirectional routes, counters, policies |
| **Cross-node overlay fails** | Underlay ACLs, node membership, MTU, routes, encryption option | Swarm overlay info, node health, inter-node logs |
| **High latency or packet loss** | MTU mismatch, CPU/TLS, conntrack, DNS, backend saturation | Packet/flow evidence, host metrics, app traces |
| **Traffic missing from expected host firewall** | Different route/driver, different firewall hook, missing logging | Actual forwarding path, nft/iptables ruleset |

### 21.4. Distinguishing Docker Network Errors from Application Errors

A client can establish TCP and still receive **HTTP 401/403/500**, or a database can accept TCP and reject login. That is not a broken network driver. Conversely, **`ECONNREFUSED`** can indicate either no listening app or an explicit firewall reject; **timeout** can indicate packet drops, missing routes, or an overloaded backend.

A sound workflow follows:

~~~mermaid
flowchart TD
    A["Identify source -> destination:port"] --> B["Inspect network mode and membership"]
    B --> C{"DNS / IP address valid?"}
    C -- "No" --> D["Check DNS, aliases, networks"]
    C -- "Yes" --> E{"Route and host/published-port valid?"}
    E -- "No" --> F["Check route/NAT/firewall/driver"]
    E -- "Yes" --> G{"TCP/TLS connect succeeds?"}
    G -- "No" --> H["Listeners, firewalls, MTU, packets/flows"]
    G -- "Yes" --> I["Check authentication, app policy, logs"]
~~~

**Never switch a container to `--network host` just to skip diagnostics.** Doing so changes the trust boundary and can create a security incident without fixing the root cause.

## 22. Observability: Proving Mode and Packet Path

### 22.1. Required Metrics and Audits

| Source | Fields to Capture | Goal |
| --- | --- | --- |
| **Docker daemon events/audit** | Container create/start, network connect/disconnect, publish changes, actor | Detect drift or unauthorized network membership edits |
| **Container inventory** | Image, service, network mode, networks, IPs, published ports | Know actual connectivity surface |
| **Host firewall/NAT** | Conntrack, DNAT/SNAT mappings, policy action, IPv4/IPv6 | Distinguish published ports from live paths |
| **Cloud SG/flow logs** | Source/destination/port, allow/deny, subnet/host | Verify host exposure from external zones |
| **Service/app logs** | Request ID, auth identity, action, response | Never confuse reachability with authorized access |
| **DNS metrics** | Query target, resolver, NXDOMAIN, latency, IP answers | Spot misrouting or broken name discovery |
| **Network/host resource metrics** | PPS, BPS, drops, retransmits, CPU, FDs, conntrack | Detect DDoS, resource exhaustion, capacity issues |
| **Overlay/Swarm metrics** | Node membership, endpoint attach, health, ingress ports | Observe cross-host topology |
| **Security alerts** | New host mode, `docker.sock` mount, `privileged`, open admin ports | Catch security posture regressions |

### 22.2. Illustrative Investigation Event

~~~json
{
  "caseId": "DOCKER-NET-005",
  "timestamp": "2026-11-28T04:15:00Z",
  "dockerHost": "host-lab-01",
  "container": "api",
  "networkMode": "bridge",
  "networkNames": ["app_net", "data_net"],
  "publishedHostPorts": [],
  "expectedEgress": "approved-dependencies-only",
  "observedSource": "app-net-endpoint",
  "testDestination": "db:5432",
  "testAction": "authorized-connectivity-check",
  "result": "network-reachable",
  "applicationAuthResult": "not-asserted",
  "evidenceOwner": "Container Platform / Security"
}
~~~

This is an **educational schema**, not native Docker output. If logs capture **credentials, tokens, Docker socket URIs, secrets, internal asset IDs, or personal data**, collect only per security policy and redact before sharing.

### 22.3. Absence of Firewall Logs Does Not Prove Absence of Traffic

Depending on mode/driver, packets may **not pass through the hook/sensor** an operator expects. Seeing no conntrack entry on one interface can stem from **namespaces, overlay encapsulation, capture placement, or logging configuration**.

Combine **network mode + interface/routing + firewall hooks + flow logs + app evidence** rather than relying on a single packet capture to declare all traffic blocked.

## 23. Safe Docker Network Verification Suite

The following tests apply strictly to **explicitly authorized Docker hosts/networks**, preferably **staging or labs**. Never generate traffic floods, scan multiple subnets, or try to bypass firewalls on infrastructure you do not own. Use **read-only inspections and synthetic health checks** to avoid disrupting production.

| Test | Conditions / Action Within Authorized Scope | Expected Result |
| --- | --- | --- |
| **P1 – bridge name resolution** | Two containers on the same user-defined bridge | Resolve service name and connect to valid endpoint |
| **N1 – bridge isolation** | Container outside `data_net` probes DB private IP/port | No direct connectivity per designed policy |
| **P2 – API → DB** | API on `data_net` uses provisioned DB credentials | Connects and authenticates with exact role without host publish |
| **N2 – DB host port** | Verify DB has no host-published port; authorized external test | Unreachable via host ingress outside design |
| **N3 – unauthorized host mode** | Policy/CI check with service forbidden from host mode | Config rejected or flagged prior to deployment |
| **P3 – controlled host-mode service** | Lab agent genuinely needing host networking | Port/loopback behaves as designed; host firewall enforces |
| **N4 – `none` network** | Offline lab job on `none` tries outbound TCP beyond namespace | No normal IP routes; no daemon socket attached |
| **P4 – shared namespace** | App and intentional sidecar share loopback | Both honor ports/lifecycle; admin endpoints still enforce auth |
| **N5 – macvlan LAN exposure** | Authorized LAN peer probes macvlan IP/port | Only firewall/VLAN-permitted sources/ports succeed |
| **P5 – ipvlan L3 return** | Access endpoint with bidirectional routing | Connectivity succeeds cleanly over intended upstream path |
| **N6 – overlay encryption** | Audit overlay driver options and wire proof in lab | Never label encrypted unless data-plane encryption is configured/verified |
| **N7 – Swarm ingress** | List published ports across all authorized cluster nodes | No ingress exposed outside network policy |
| **N8 – IPv6 egress bypass** | Dual-stack test to unapproved IPv6 endpoint | Blocked by matching IPv6 policy |
| **N9 – Docker socket** | Audit volumes/mounts/privileges in Compose/IaC | Socket never mounted into unneeded workloads |
| **N10 – DNS trust** | Test network-scoped DNS alias and TLS identity verification | Discovery works; app does not trust DNS as authentication |
| **O1 – drift detection** | Change network membership in authorized test pipeline | Audit/alert captures actor plus old and new networks |
| **F1 – network failure** | Make upstream DNS/gateway unavailable in staging | App fails per policy without switching to host mode |

### 23.1. Acceptance Criteria

A Docker network selection satisfies design when:

- **Network mode and driver are explicitly documented** and verified compatible with the live Engine/OS/rootless/Desktop stack.
- **Ingress ports** have owners and sit behind approved WAF/LB/firewall boundaries, with no unintended host-published admin/DB ports.
- **Service-to-service reachability** matches business flows only, backed by authorization and TLS/mTLS where required.
- **Egress** is controlled at proper enforcement points across DNS, IPv4/IPv6, internal/external targets, and multi-homed interfaces.
- **`macvlan`/`ipvlan`/`overlay` paths** are verified on real infrastructure with valid return paths and underlay security.
- Workload operators cannot alter trust boundaries via **Docker socket, `privileged`, or host networking** without explicit authorization.
- **Positive and negative tests** prove enforcement—not just "ping failed."
- **Telemetry, ownership, versioned configs, and a rollback plan** are in place.

## 24. Roadmap for Deploying and Changing Network Modes

### 24.1. Pre-Change

1. **Inventory:** containers/services, hosts, Engine versions, Desktop/rootless status, network modes/drivers, IPAM, published ports, mounts, capabilities.
2. **Flow matrix:** users, proxies, APIs, DBs, monitoring, DNS, registries, external APIs, and management traffic.
3. **Trust boundaries:** separate public ingress, internal east–west, management plane, egress, and multi-node/overlay zones.
4. **Policy mapping:** specify which Docker network, host firewall, cloud SG, API identity, mTLS, or NVA enforces each flow.
5. **Compatibility:** verify `macvlan`/`ipvlan` host/vSwitch support, overlay node setup, Compose validation, and app listeners.
6. **Rollback:** store prior configuration, confirm restore authority, and keep out-of-band management available.

### 24.2. Execution in Staging/Canary

- Create networks with appropriate **drivers/IPAM/options** that **do not overlap** existing networks.
- Attach pilot services; verify DNS, routing, ports, and user/device authentication.
- Verify **all required flows** and **mandatory denied flows**, including host-side and Internet-side tests.
- Measure latency, throughput, MTU, CPU, packet drops, firewall/session logs, and storage/database health.
- Test restarts/updates, host reboots, or failovers within staging scope.
- Do not overlook **IPv6, Docker API access, and `privileged`/capabilities** in policy review.

### 24.3. Post-Deployment

- Reconcile **desired Compose/IaC** against live `docker network inspect` and cloud/host firewalls.
- Compare the new port inventory against approved published endpoints.
- Verify logs confirm traffic passes through WAF/ingress/egress properly; if overlay encryption is required, verify it **is active and working**.
- Record **incident/change ID, owner, effectiveness, false positives, and residual risks**.
- Configure alerts for policy-violating **host networking, new published ports, network joins, and Docker socket mounts**.

## 25. Common Misconceptions

1. **"`EXPOSE` makes a container port public."** `EXPOSE` is metadata only; host publishing and routes govern exposure.
2. **"No `-p` means no one can reach the container."** Same-network peers can call it directly; `macvlan` holds a LAN IP; the host may have routes.
3. **"A bridge is a firewall blocking all other containers."** Containers on the same bridge can reach each other's listeners per policy.
4. **"User-defined bridges give each container a verified identity."** Docker DNS names/IPs do not replace TLS/mTLS or application authorization.
5. **"Splitting networks blocks all bypass paths automatically."** Multi-homed containers, published ports, host access, and high-privilege Docker daemons create alternate paths.
6. **"Host mode only speeds things up without changing security."** It removes isolated network namespaces and changes listener/loopback semantics.
7. **"Host mode needs `-p` to publish ports."** With the host namespace, bridge-style host-port NAT mappings do not apply and `-p` is usually ignored/inapplicable.
8. **"`localhost` inside a bridge container is the host's `localhost`."** It is the container namespace's loopback.
9. **"`none` is a complete air gap."** Host mounts, sockets, privileged access, and orchestrator channels may still exist.
10. **"`--network container:...` gives a sidecar its own IP/port namespace."** It shares the target's network namespace.
11. **"`macvlan` is just like `bridge` with nicer IPs."** It changes L2 exposure and invalidates host firewall/NAT bridge assumptions.
12. **"The host can always reach a `macvlan` container via the parent NIC."** Linux `macvlan` commonly restricts direct host-to-child communication.
13. **"`ipvlan` L3 automatically advertises routes to the whole LAN."** Upstream routers require valid static/dynamic routes and next hops.
14. **"Overlays are automatically encrypted."** Encapsulation and data-plane encryption are separate properties.
15. **"Swarm service ports open only on nodes running the container."** Ingress routing mesh can expose ports across multiple cluster nodes.
16. **"One TCP connection equals one HTTP request."** HTTP/2 and HTTP/3 multiplex requests; application concurrency still needs control.
17. **"Docker networking on Linux, Windows/macOS Desktop, and rootless works identically."** VM/user-mode networking and driver support differ significantly.
18. **"Docker Engine includes a firewall, so host UFW always blocks `-p`."** Docker-managed NAT/filter chains can alter enforcement order.
19. **"`DOCKER-USER` filters every network mode."** That hook does not automatically see host mode, `macvlan`, local host traffic, or nftables backends identically to iptables.
20. **"Blocking IPv4 blocks IPv6 too."** Dual-stack requires separate routing, firewalling, and inspection.
21. **"`internal: true` stops all data exfiltration."** Multi-homing, mounts, host sockets, and proxying apps create alternate channels.
22. **"If a container has its own network, the Docker socket is harmless."** Daemon control can bypass network isolation entirely.
23. **"Being unable to ping the DB proves the DB port is blocked."** ICMP and TCP follow separate rules; test the actual service port.
24. **"A public port is definitely already exploited."** Exposure is an urgent risk; confirming data access requires auth/app log evidence.
25. **"Raising Docker privileges fixes all network errors."** It increases host compromise risk without fixing DNS or routing.
26. **"Putting all containers on one big network is simpler and therefore safe."** It enables lateral movement and blurs ownership/trust boundaries.

## 26. Practice Exercises and Hints

### Exercise 1 — `EXPOSE` and Publishing

An API Dockerfile has **`EXPOSE 8080`**, while Compose declares no **`ports`**. The API sits on a user-defined network with a proxy. Can Internet users reach the API via `host:8080` automatically? Can the proxy call `API:8080`?

**Hint:** `EXPOSE` does not publish host ports. The proxy on the same network can reach the API listener via network DNS/IP if policies allow. `Internet → host:8080` requires an explicitly configured and permitted ingress path.

### Exercise 2 — What Does Host Mode Change?

An agent runs in bridge mode with its metrics listener bound only to **`127.0.0.1:9100`** inside the container. The team switches to host mode. Which namespace does that loopback belong to now, and what must be reviewed?

**Hint:** The host network namespace. Audit host-local services, bind conflicts, host firewalls, what traffic the agent can now read/send per privileges, and metrics authentication; do not expect `-p` to act like bridge mode.

### Exercise 3 — Is `none` Enough for Untrusted Code?

A worker runs with **`--network none`** while mounting **`/var/run/docker.sock`** and a host directory containing secrets. Can it be declared "offline safe"?

**Hint:** No. The Docker socket grants daemon control, and host mounts create data access/exfiltration channels and host impact. Remove control-plane/volume exposure and apply non-network sandbox controls.

### Exercise 4 — Macvlan and Host Firewalls

An app migrates from a bridge with published TCP/8443 to `macvlan` with its own VLAN IP. The host firewall previously blocked 8443 on the Docker bridge path. Why must rules be re-evaluated?

**Hint:** Macvlan traffic uses a different L2/ACL path. Inspect switch/VLAN/router firewalls, IPAM, source/dest reachability, host–container restrictions, and sensor placement; never assume host Docker NAT rules still control the flow.

### Exercise 5 — IPvlan L3 One-Way Connectivity

A container receives an IP in its own subnet and a configured default route, can send packets to the router, yet LAN peers cannot return responses. What root causes should be checked?

**Hint:** Upstream routers lack a return route to the container CIDR via the host/parent interface, asymmetric firewall/L3 policies exist, or IP ranges overlap. Inspect **both directions**, not only container routes.

### Exercise 6 — Overlay Across Two Nodes

Two services run on separate Docker hosts sharing an overlay. Cluster managers use secure connections; is inter-node application traffic guaranteed confidential as required?

**Hint:** Not confirmed yet. Verify the overlay data-plane encryption option, underlay ACLs, OS compatibility, service-level mTLS, and ingress publish mode; control-plane protection alone is insufficient.

### Exercise 7 — Multi-Homed API and Segmentation

Proxy sits on **`front_net + app_net`**, API sits on **`app_net + data_net`**, and DB sits only on **`data_net`**. Proxy has no direct DB attachment. Does this eliminate all risk of the proxy exposing DB data?

**Hint:** No. The proxy can exploit API logic or call overly broad API endpoints, turning API into a pivot. Enforce API authentication/authorization, least-privilege DB roles, mTLS where appropriate, rate limits, WAF, logging, and container hardening.

### Exercise 8 — Unintended IPv6

A host has an IPv4 firewall blocking TCP/9090 from the Internet. A host-network container binds wildcard IPv6 on a network with IPv6 routing. Is protection sufficient?

**Hint:** Verify whether the listener is IPv4-only, IPv6-only, or dual-stack, check cloud SG/host IPv6 firewalls, `::/0` routes, DNS `AAAA` records, and run authorized external IPv6 tests.

### Exercise 9 — Threat → Control → Evidence Design

You have a **Linux Docker host, reverse proxy, API, DB, metrics agent, and an offline worker**. Create a matrix answering:

1. Which services should use **user-defined bridge, host, none, or shared container namespaces**?
2. Which network memberships and host-published ports are genuinely required?
3. Are **`macvlan`/`ipvlan`/`overlay`** needed, or do they only add complexity?
4. Which controls verify **Internet→DB denied, proxy→API allowed, API→DB allowed, DB→Internet restricted**?
5. How are the Docker daemon/socket, rootless mode, capabilities, host firewall, and IPv6 protected?
6. Which **read-only commands, host/cloud flow logs, and positive/negative tests** prove those decisions?

**Hint:** Start from **business flows and trust boundaries**, not a favorite network driver; map each flow to enforceable controls and evidence.

## 27. Pre-Deployment Network Mode Decision Checklist

| Question | Expected Evidence |
| --- | --- |
| Does the container run on Linux Engine, Docker Desktop, or rootless? | OS/Engine version, rootless status, driver support |
| Is the host namespace truly required, or does a bridge suffice? | Approved requirement, evaluated alternatives |
| Are dedicated LAN IPs/MACs or multi-host overlays required? | L2/L3/Swarm requirements, network topology |
| Which Docker networks may each service join? | Compose/IaC, `docker network inspect` |
| Do any multi-homed containers create bypass paths? | Network membership matrix and egress tests |
| Which ports are published on the host and on which bind IPs? | `docker port`, host listeners, IPv4/IPv6 mapping |
| Are any DB/admin/metrics ports outside approved zones? | External negative tests and SG/firewall evidence |
| Are DNS/service aliases and upstream resolvers valid? | Resolver state, name resolution, TLS identity |
| Which control enforces Docker bridge isolation? | Firewall/backend rules and inter-network tests |
| Do host firewall/`DOCKER-USER`/nftables target the right hook for the mode? | Ruleset, actual packet path, test results |
| Do `macvlan`/`ipvlan` have valid IPAM, VLANs/routes, and return paths? | Switch/vSwitch config and end-to-end connectivity |
| Does the overlay require encryption and mTLS? | Driver option audit, data-plane check, service identity |
| Does Swarm ingress open ports on unintended nodes? | Published service ports and node firewalls |
| Are egress restrictions and DNS/IPv6 policies enforced? | Routes, flow logs, negative tests |
| Does the container have `privileged`, `NET_ADMIN`, host mounts, or the Docker socket? | Runtime/Compose security review |
| Have failures, restarts, and drift been tested? | Staging/canary validation, monitoring, change history |
| Are an owner and rollback plan defined? | Runbook, ticket, approvals, accountable team |

## 28. Summary

**Docker network modes and their selection risks** must be understood through **actual traffic paths and trust boundaries**, not driver names alone. **User-defined bridges** are usually the right starting point for multi-container apps on a single Linux host, provided networks follow business flows and neither DNS nor membership is treated as authentication. **`host`** reduces network namespace isolation; **`none`** cuts normal IP connectivity without replacing full sandboxing; **`container:ID`** creates a shared loopback/port namespace for sidecars. **`macvlan`/`ipvlan`** place workloads directly into L2/L3 topologies, while **`overlay`** spans hosts yet demands underlay, encryption, membership, and published-port controls.

To architect **`SECURITY_NETWORK_SECURITY`** securely, combine **Docker modes/drivers, port publishing, IPv4/IPv6 routing, DNS, host/cloud firewalls, WAF/API authentication, TLS/mTLS, daemon authorization, workload hardening, and observability**. Above all, **`EXPOSE` is not publishing**, **`internal` networks are not air gaps**, **NAT is not a firewall**, and **the Docker socket can defeat network isolation entirely** if exposed to untrusted workloads.

A network mode choice is verified only when **legitimate services work along approved paths**, **unauthorized flows are blocked at the exact enforcement points**, **no unintended port/route/IPv6/overlay bypasses exist**, and **logs, runtime inspection, positive/negative tests, clear ownership, and rollback plans are ready to sustain security as the system evolves**.
