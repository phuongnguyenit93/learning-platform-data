# Container-to-Host Communication

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Container Network Security  
> **Topic:** How a container or Pod connects to the **host/node**, how the host connects to containers, differences across Docker, Podman, Kubernetes, and network namespace modes, and how to govern **reachability, identity, authorization, firewalls, network policies, and telemetry** without creating segmentation-bypass paths.

## Learning Objectives

After completing this lesson, readers will be able to:

1. Distinguish **container → host** from **host → container**, **container → container**, **Pod → node**, and **Pod → Service**.
2. Explain the roles of Linux **network namespaces, veth, bridges, routing, NAT/conntrack, loopback, and the host gateway**.
3. Understand Docker modes (`bridge`, `host`, `none`), user-defined networks, rootless mode, and differences on Docker Desktop.
4. Analyze how a Kubernetes Pod connects to nodes, Services, and control-plane components; distinguish `hostNetwork`, `hostPort`, `NodePort`, and `ClusterIP`.
5. Apply network segmentation, firewalls, CNI policies, host firewalls, and workload identity to restrict access to host services.
6. Defend against SSRF, unintentionally exposed administrative services, metadata abuse, over-reliance on source IP, and lateral movement.
7. Diagnose failures across routing, DNS, socket binding, TLS, policies, NAT, and telemetry; build controlled positive/negative labs and tests.

## 1. Why Is Container-to-Host Communication a Security Topic?

A container is not a virtual machine with a completely independent network layer. In many deployments, a container has its own **network namespace**, connected to the host via a **virtual Ethernet pair (veth)**, Linux bridge, CNI datapath, or equivalent mechanism. Traffic originating from the container is still processed by the **host environment's network stack/kernel and network policies**.

Legitimate service needs include:

- A container calling a host-based monitoring agent to push metrics.
- A Pod connecting to a node-local DNS cache or log collector under explicit policy.
- A development tool in a container reaching a mock database running on the developer's workstation.
- A containerized app using a host service through an internal gateway with mTLS.

Yet that same connectivity can introduce risks:

- A compromised container attempts to call a **host admin API** or management daemon.
- An SSRF vulnerability causes a container to call host services that external Internet users cannot reach directly.
- A container has a network route to a private host service lacking authentication because it is "internal only."
- An operator enables `hostNetwork` or binds a listener to `0.0.0.0` to "fix connectivity," inadvertently widening the attack surface.

**Core property:** Being able to connect to the host **does not mean** a container has escaped its sandbox or obtained host root privileges; however, it creates a **network attack path** to high-privilege assets. Evaluate reachability, service authentication, and host privileges separately.

## 2. Key Terminology and Traffic Directions

| Concept | Meaning | Common Misconception |
|---|---|---|
| **Host/node** | Physical machine or VM running the container runtime or Kubernetes node | Not identical to the Kubernetes control plane |
| **Container IP** | Address inside the container network namespace / Pod network | Can change upon restart or recreation |
| **Host IP** | IP on a host interface (LAN, bridge, private VPC, etc.) | Not necessarily the container's default gateway |
| **Network namespace** | Isolated network space: interfaces, IPs, routes, ports, loopback | Does not isolate the Linux kernel or all host resources |
| **veth pair** | Virtual interface pair linking a namespace to a bridge/datapath | Not a firewall |
| **Bridge gateway** | Host-side bridge IP acting as next hop for containers | Not the same IP on every machine |
| **Published port** | Mechanism forwarding traffic from host into a container | Does not grant the container access to all host services |
| **`hostNetwork`** | Workload uses the host's network namespace | Not just "adding a route"—it removes part of network isolation |
| **NetworkPolicy** | Kubernetes Pod ingress/egress policy when supported by CNI | Not a general host firewall |
| **CNI** | System/plugin creating and managing Pod network connectivity | Different CNIs handle node-bound traffic differently |
| **NAT/conntrack** | Address translation and flow state tracking along the datapath | NAT does not replace authentication |
| **mTLS** | Mutual TLS authentication via certificates/identities | An authenticated channel does not automatically grant all app permissions |

### Three Paths to Distinguish

**Container → host:** a process inside the container actively opens a socket to an address/service handled by the host.

**Host → container:** a process outside the container namespace opens a connection into the container, via container IP, published port, or overlay/bridge depending on topology.

**Container → Internet/other service:** traffic routed through gateways/overlays that may traverse the host kernel without **being served by a host service**.

Traffic "passing through the host kernel" is not necessarily a **connection to the host**: the host may simply be forwarding packets to another network.

## 3. Linux Network Namespaces and What `localhost` Means

Each network namespace can have its own **loopback interface, IP addresses, routing table, sockets, and port-binding scope**.

### Typical Linux Bridge Diagram

```mermaid
flowchart LR
    subgraph CT["Container network namespace"]
      PROC["App process"]
      LO["lo: 127.0.0.1"]
      ETH["eth0: 172.18.0.2/16"]
      PROC --> ETH
      PROC -. "localhost inside container" .-> LO
    end
    VETH["veth pair"]
    BR["Host bridge / gateway: 172.18.0.1"]
    HOST["Host network namespace"]
    HSVC["Host service bound to reachable IP/port"]
    EXT["External network"]
    ETH <--> VETH <--> BR
    BR --> HOST
    HOST --> HSVC
    HOST --> EXT
```

**Addresses are illustrative examples, not universal Docker defaults across all systems.** Docker supports multiple bridge types, subnets, and gateways; Kubernetes CNIs may use direct routing or eBPF instead of traditional bridges.

### `localhost` Is Always Contextual

- Container with its own namespace: `127.0.0.1` and `::1` point to **that container's namespace**, not the host by default.
- Kubernetes: containers **in the same Pod** normally share a **network namespace**, so they can call one another on `localhost:<port>`.
- Standard Pod to a different Pod: never use `localhost` to call another Pod.
- Container/Pod with `hostNetwork`: `localhost` points to the **host network namespace**, posing risk if sensitive host services bind loopback without authentication.

**Never replace connection troubleshooting with the assumption that "`localhost` = physical host."** First identify **which namespace** the process runs in.

## 4. Container → Host Path with Bridge Networking

In a model using a separate container network namespace and bridge:

1. The app inside the container opens a TCP connection to a **host destination IP**.
2. The kernel performs a route lookup in the container's network namespace.
3. Packets pass through `eth0`, the veth pair, and the Linux bridge/CNI datapath.
4. If the destination IP belongs to the host, packets are delivered to **host local input/sockets** per system rules.
5. Host firewall, routing/NAT, and socket binding determine whether the connection succeeds.
6. The host service authenticates and authorizes the request once received.

```mermaid
sequenceDiagram
    autonumber
    participant C as Container app
    participant K as Namespace routing/veth
    participant F as Host firewall/datapath
    participant S as Host service
    C->>K: Connect host-reachable IP:port
    K->>F: Packet via veth/bridge
    alt Destination and policy allowed
      F->>S: Deliver to listening socket
      S-->>C: Application response via return route
    else Denied/no listener
      F-->>C: Drop/reject or network timeout
    end
    Note over C,S: Network reachability does not imply application authorization
```

**Two independent capabilities to test:**

- **Reachability:** do routing, firewalls, and NAT permit connecting to the IP/port?
- **Service authorization:** after reaching the port, are TLS/server identity and credentials accepted?

A host service listening on `127.0.0.1:9000` normally **does not directly receive** connections sent to the bridge gateway `172.18.0.1:9000`. To serve containers, bind a **specifically authorized interface/endpoint**—do not widen the bind to `0.0.0.0` without evaluating who else can reach it.

## 5. Host Service Bind Address Determines the Exposure Surface

| Host Service Bind | Normal Meaning | Can a Container in Another Namespace Call It? |
|---|---|---|
| `127.0.0.1:9000` | Host IPv4 loopback | Normally **no** directly via bridge IP |
| `[::1]:9000` | Host IPv6 loopback | Normally **no** via other node IPv6 addresses |
| `172.18.0.1:9000` | Example host bridge IP | Possible when routing, firewall, and namespace align |
| `10.10.0.5:9000` | Example host private/LAN IP | Possible when reachable and firewall allows |
| `0.0.0.0:9000` | All IPv4 addresses accepted on the host | Can **expose to LAN/public** unless blocked by firewall |
| `[::]:9000` | IPv6 wildcard on host | Verify OS/socket dual-stack vs v6-only semantics |

### Design Principles

- A service intended solely for host administration should remain bound to loopback or a filesystem-permissioned **Unix domain socket** where suitable.
- If containers **genuinely need** a host service, define a **specific host-side interface/port** and firewall by source/identity.
- Never treat `0.0.0.0` as a security solution; it widens listener exposure.
- With TLS/mTLS, certificates must list expected hostnames/identities in SANs—**never disable hostname verification** just because a bridge gateway IP is used.
- With multiple containers, do not rely on dynamic IP alone as the principal; enforce authentication and workload identity.

### Common Mistake

A developer runs a service on `127.0.0.1:8080` on the host, and a container attempts to call `host.docker.internal:8080`. DNS may resolve, yet the service **is not listening on the host gateway address**. This is a binding/firewall issue, not a broken `host.docker.internal` name.

## 6. Docker Bridges and User-Defined Bridges

Docker Engine on Linux can use the default bridge or **user-defined bridge networks**. On user-defined bridges, Docker generally provides DNS/service discovery for container names/aliases on that network, whereas **reaching the host** is a separate matter.

### Paths to the Host

- **Host bridge gateway IP:** typically the host-side IP of the bridge network, though it should not be hardcoded.
- **Host private/LAN IP:** may be reachable per routing and firewalls; rarely the least-privilege option.
- **Engine-provided host alias:** such as `host.docker.internal` when appropriately configured.
- **Unix domain socket bind mount:** not TCP/IP and carries a different permission model; never assume it is inherently safe.

### Docker Security Review

| Configuration | Risk |
|---|---|
| Container on a bridge shared across all workloads | Lateral movement without segmentation and app auth |
| Docker Engine socket mounted into container | Very high control-plane privilege; can equate to host admin control, not a normal API |
| Container with `--network host` | Loses network namespace isolation and widens reachability |
| Container granted extra capabilities/`privileged` to "fix networking" | Increases power to alter network stacks/host |
| Unrestricted port publishing | Container service can become externally reachable |
| Host service wildcard binding | Containers or other peers may call unintended host services |

**Key takeaway:** The Docker socket is a **sensitive management interface** and should never be mounted into an untrusted app just so it can ask "which containers are running?" If observation is required, build a **least-privilege broker/API** rather than granting broad engine control.

## 7. Docker Desktop, Linux `host-gateway`, and Host Aliases

Docker Desktop and Linux Docker Engine behave differently.

### Docker Desktop

Names like `host.docker.internal` are typically provided by Docker Desktop so containers can reach an internal address representing the host in supported versions/modes. In many Desktop setups, traffic passes through a **VM/network virtualization layer** rather than a simple native Linux bridge.

### Docker Engine on Linux

Modern versions support mapping **`host-gateway`** via `--add-host` or Compose `extra_hosts`. This is a **host-alias configuration mechanism**, not a DNS name guaranteed to exist in every container automatically.

Illustrative example:

```bash
# Test only on an authorized lab/host with a Docker Engine supporting host-gateway.
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  --network bridge \
  alpine:3.20 \
  sh -c 'getent hosts host.docker.internal || cat /etc/hosts'
```

**Note:** This verifies **name mapping** only—it does not prove a host service is listening or permitted by the firewall. Minimal distros/images may lack `getent`; `/etc/hosts` reflects the runtime-injected mapping.

### Compose

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "cat /etc/hosts && sleep 30"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
    networks:
      - appnet
networks:
  appnet:
    driver: bridge
```

**Do not use this container mapping to bypass host service protections.** A host-gateway alias is not authentication and grants no default privileges. The specific gateway IP also varies by bridge network, engine settings, and VM topology.

## 8. Docker Network Modes and Their Differences

| Network Mode | Characteristics | Container ↔ Host Implications |
|---|---|---|
| `bridge` | Isolated namespace, veth/bridge/routing | Reaches host via reachable address and policy |
| **User-defined bridge** | Isolated namespace, network-scoped discovery | Can route to host; configure gateway/ACLs carefully |
| `host` | Shares host network namespace on supported platforms | Host `localhost`/port scope; higher risk |
| `none` | Network namespace with minimal/no interfaces beyond loopback | No normal outbound path through Docker networks |
| `macvlan` | Container receives its own L2 interface per config | Host↔container **often cannot talk directly** under standard macvlan rules |
| `ipvlan` | IP allocation/forwarding differs from macvlan/bridge | Host reachability depends on mode, routing, and policy |
| Overlay/multi-host | Network spanning multiple hosts | Node host access and service discovery depend on overlay implementation |
| Rootless network | User-mode networking or equivalent backend | Host reachability and source-IP semantics can differ from rootful bridge |

### Exercise Caution with Host Mode

On Linux Docker Engine, `--network host` places the container in the **host network namespace**, removing its isolated bridge container IP. Port-publishing flags like `-p` lose their bridge meaning and may be ignored or trigger warnings. Recent Docker Desktop releases offer host networking under specific conditions/limitations; **never mechanically apply Linux kernel assumptions to Desktop**.

**Never choose `--network host` just to fix an unresolvable hostname.** Fix endpoints, DNS, bridge routing, firewalls, and service bindings while preserving network isolation.

## 9. Rootless Docker/Podman and Desktop Environment Differences

Rootless runtimes often use **user-mode networking** (such as `slirp4netns`, `pasta`, or version-dependent backends), unlike rootful Docker bridges. Podman and Docker also expose host aliases/host access differently.

### Points to Verify

- Is the actual runtime Docker Desktop, rootful Docker Engine, rootless Docker Engine, or Podman?
- Are bridge interfaces/gateways created on the host or inside a VM/userspace stack?
- Do host aliases like `host.docker.internal` or `host.containers.internal` exist in that environment?
- Is host loopback exposed through that user-mode networking backend or blocked?
- Does the container see the real source IP of the host/peer, or is it rewritten by NAT/proxies?
- Which firewall governs user-mode traffic? Do host iptables/nftables inspect the same flow?
- Do port publishing and netns modes behave differently from rootful setups?

**Never equate rootless with automatic SSRF or host-access protection.** Rootless reduces certain container runtime privileges, yet still requires accurate **network reachability rules, workload identity, secrets management, and egress controls**.

## 10. Host → Container: Published Ports and the Reverse Direction

A frequent misconception is using `-p 8080:80` to "let the container call the host." That flag normally **publishes container port 80 to host port 8080**, which primarily serves **host/external client → container** traffic.

### Example

```bash
# Expose web container strictly to host loopback in a lab.
docker run --rm -d \
  --name web-lab \
  -p 127.0.0.1:18080:80 \
  nginx:stable-alpine

# Host can test via localhost; remove container when finished.
curl --fail http://127.0.0.1:18080/
docker rm -f web-lab
```

**Important:** Binding `127.0.0.1` on the host side limits exposure per configuration, but always verify runtime version, routing, and live network firewalls. Never assume a port published on `0.0.0.0` is "only for the Docker host."

### Directional Differences

| Direction | Example | Primary Controls |
|---|---|---|
| Host → container | Host calls published port | Port publishing/NAT/userland proxy, firewall |
| Container → host | Container calls node agent | Host IP/gateway, host firewall, host service auth |
| Container A → B on same network | A calls B by service name | Docker network DNS, service policies |
| Pod → K8s Service | Pod calls ClusterIP/DNS name | CNI, kube-proxy/eBPF, NetworkPolicy |
| Internet → Pod | LB/Ingress/NodePort to Pod | Cloud firewall, Service, CNI ingress policy |

**Bidirectional reachability must be checked separately:** an inbound rule on a host service does not automatically cover return paths across differing firewall state or routing.

## 11. Kubernetes: Pod Networks Differ from Default Docker Bridges

Kubernetes manages Pod networking via CNIs. In a normal Pod, containers share **a single network namespace** and **Pod IP**; if a Pod is scheduled onto another node, its IP, routes, and datapath can change.

```mermaid
flowchart LR
    subgraph NODE["Kubernetes node / host"]
      P["Pod network namespace"]
      A["Container A"]
      B["Sidecar B"]
      V["CNI dataplane / veth or equivalent"]
      H["Node service / host IP"]
      A <-->|"localhost in same Pod"| B
      A --> P --> V
      V --> H
    end
    K["Other Pod / Service"]
    V --> K
```

**Pod → node IP** is a path requiring dedicated threat modeling. A Pod IP may route to the node IP without any Service. That does not mean Pods should have permission to access kubelet, the container runtime, monitoring agents, or administrative services.

### ClusterIP vs Node IP

- **ClusterIP:** virtual IP of a Kubernetes Service forwarded to endpoints by the datapath per policy.
- **Node IP:** IP of the machine hosting kubelet, CNI, and host services.
- **Pod IP:** address belonging to the Pod's network namespace.
- **External/LoadBalancer IP:** endpoint exposed by cloud/LB per design.
- **Loopback:** scoped to the active network namespace.

If a Pod calls `kubernetes.default.svc`, traffic typically follows the **Kubernetes Service/API server path**, not directly "host `localhost`." Separate **service authorization/RBAC** from mere routing reachability.

## 12. `hostNetwork`: Sharing the Node's Network Namespace

Kubernetes `hostNetwork: true` places the Pod into the **host network namespace** as implemented by the platform. Consequences:

- The Pod sees host-side network interfaces and shares the host port space.
- `localhost` inside the Pod refers to services running on the node.
- Port collisions occur if multiple processes bind the same node port.
- Assumptions regarding Pod IP, DNS, and network isolation change.
- Policies scoped to Pod IP/namespace may **not cover `hostNetwork` traffic as expected** depending on the CNI.
- Sensitive workloads such as node agents occasionally require host networking, but privileges must be tightly restricted.

### Illustrating a Risky PodSpec

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostnet-demo
  namespace: lab-only
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
```

**Shown solely to recognize the configuration in a lab**; never deploy blindly to production. Do not grant `hostNetwork` to arbitrary Pods just because they "need to call a host API"; provide the service over a scoped route enforcing mTLS and authorization instead.

### `hostNetwork` Is Not `hostPID` or `hostPath`

Using the host network namespace **does not automatically** share the PID namespace, filesystem, or Docker socket, but it removes one isolation layer and combines dangerously with **`privileged`, `hostPID`, `hostPath`, or broad Linux capabilities**. Evaluate a Pod's total privilege footprint rather than one field in isolation.

## 13. `hostPort`, `NodePort`, and `hostNetwork`: Three Different Mechanisms

| Attribute | Role | Risks / Caveats |
|---|---|---|
| **`hostPort`** | Maps a node port to a Pod's container port per CNI/implementation | Creates node-facing exposure and scheduling/port collisions |
| **`NodePort`** | Exposes a Kubernetes Service on a port across nodes | Firewall and node-address scope decide which sources can reach it |
| **`hostNetwork`** | Runs the Pod inside the host network namespace | Can bind host ports directly and reach node `localhost` |
| **`ClusterIP`** | Virtual Service IP inside the cluster | Does not limit callers unless NP/auth is enforced |
| **`LoadBalancer`** | Cloud/LB service exposing a Service | Requires cloud firewall, source restrictions, and auth |
| **Ingress/Gateway API** | HTTP/TLS routing into workloads | Does not automatically block NodePort or direct Pod/service paths |

**`hostPort` and `NodePort` primarily govern inbound paths to a workload from the host/network.** They do not grant special permissions for the Pod to call host services, though some datapaths/routers create new routes and listeners. Do not confuse them with container outbound capabilities.

### Checks to Run

- Is NodePort reachable via public node IPs?
- Do IPv6 and all node addresses share the same firewall restrictions?
- Does NodePort bypass the intended Ingress/WAF/auth gateway?
- Does a sidecar/agent's `hostPort` expose a control endpoint?
- Do node/host firewall policies protect against traffic entering Pods?
- Can direct Pod IP reachability bypass the intended L7 gateway?

## 14. DNS: Host Aliases, Service DNS, and Split-Horizon

In container-to-host communication, at least three resolution mechanisms exist:

1. **Container runtime host aliases:** mappings injected into `/etc/hosts` or internal DNS, such as `host.docker.internal`.
2. **Kubernetes Service DNS:** names like `my-service.namespace.svc.cluster.local`, pointing to Services or endpoints per cluster mechanism.
3. **Enterprise/internal DNS:** FQDNs for authorized host agents or management services, such as `node-metrics.internal.example.test`.

### Rules

- Never hardcode bridge gateway IPs, as networks can change when containers or networks are recreated.
- Never treat `host.docker.internal` as a universal Kubernetes DNS standard.
- Inspect `/etc/hosts`, DNS resolvers, search domains, IPv4/IPv6 records, and resolved connection targets.
- A resolving DNS name does not prove routing, firewalls, or certificates are valid.
- When using TLS, certificate SANs must match the **expected service hostname**; never disable verification because bridge IPs shift.
- Never let a user-controlled URL fetcher choose arbitrary node/service DNS names unless strictly needed.
- Account for DNS rebinding, CNAME chains, and special internal names in SSRF threat modeling.

## 15. Host Firewall: `INPUT`, `FORWARD`, `OUTPUT`, and CNI Datapaths

To understand why a host accepts or drops traffic, know the packet's destination and where rules execute.

### Linux Concepts

- **`INPUT` (local delivery):** packets delivered to a socket on the host along the typical netfilter path.
- **`FORWARD`:** packets forwarded by the host to another interface or network.
- **`OUTPUT`:** packets originating from a process **inside the host network namespace**.
- **`PREROUTING`/`POSTROUTING`:** hooks where NAT and pre/post-routing processing can occur.
- **Bridge filtering/eBPF/CNI:** portions of policy decisions may execute outside traditional iptables paths.

**Caution:** This is an explanatory model; actual execution depends on iptables/nftables, bridge netfilter, conntrack, Docker rules, CNI, eBPF hooks, `hostNetwork`, and specific packet paths. **Never assume all container → host packets traverse the exact same chain/hook.**

### Diagnostic Questions

- Is the packet destination a **local host address** or another network being forwarded?
- Do source or destination addresses change via DNAT/SNAT/masquerading?
- Is the policy evaluated **pre-NAT or post-NAT**?
- In which chain are Docker/CNI rules inserted—before or after host rules?
- Does IPv6 traffic traverse an equivalent ruleset?
- Does a stateful firewall maintain matching conntrack entries and return paths?
- Does the host firewall permit Pod/container IP ranges to the host agent port?

### Avoid Dangerous Operations

Never disable the host firewall, flush iptables/nftables, or alter Docker network isolation just to "test why ping isn't working." In production, rule edits require tickets, backups, rollback plans, and impact assessment across all workloads.

## 16. NAT, Conntrack, Hairpinning, and Asymmetry

A container may observe different source/destination addresses at each hop. Environments often apply NAT to outbound Internet traffic, published ports, or connections to a host address forwarded to another container.

### Notable Scenarios

| Scenario | Symptom | Analysis Direction |
|---|---|---|
| Container calls host's own public IP | May traverse DNAT/hairpin or another path | Inspect service/published port, routing, NAT path |
| Host sees unexpected source IP | SNAT/masquerade/proxy rewrote source | Check conntrack and app trusted-proxy policies |
| Request arrives, response lost | Asymmetric routing or firewall state | Inspect return route, conntrack/NAT |
| DNS works, TCP times out | Firewall drop, missing listener, wrong iface | Check bind, route, firewall, policy |
| TCP connects, HTTPS cert mismatch | Used an IP/alias missing from SAN | Use proper hostname and trusted CA |
| One Pod works, another fails | Node/CNI policy/NetworkPolicy, placement | Compare node location, selectors, datapath |
| Failure occurs only on IPv6 | AAAA routing/policy differs from IPv4 | Check dual-stack and host IPv6 listeners |

**Ping does not prove HTTP/TLS works**, and ICMP may be blocked by policy even when TCP is permitted. Verify using the **actual protocol, port, hostname, and authentication method** within authorized bounds.

## 17. Threat Modeling Host Services

Not all host services carry equal risk.

| Host Service/Asset | Risk If Container Can Connect | Controls |
|---|---|---|
| Container runtime management API/socket | High privilege to manage containers/images/mounts | Do not expose TCP broadly; socket ACLs; least-privilege proxy |
| Kubelet/management interface | Node/Pod management API, typically sensitive | Network restrictions, authentication/authorization, auditing |
| Node-local metadata/identity | May expose node/workload info or credentials per implementation | Block when unneeded, role scoping, metadata protections |
| Host SSH/admin endpoint | Enables brute force/lateral movement if unprotected | Bastion/management zone, IAM/MFA, firewall |
| Metrics/monitoring agent | Can leak topology, processes, or secrets if misconfigured | Authn, limited endpoints, no debug leakage |
| DNS/cache proxy | Abuse for unauthorized queries or policy bypass | Query scoping, workload identity, rate limits |
| Node-local image registry | Image leakage or distribution of untrusted artifacts | Authentication, TLS, image policies |
| Host-based database/cache | Data read/modification outside app boundaries | TLS, authz, narrow bind, firewall |
| Debug/tracing endpoint | Can run sensitive actions or leak data | Disable in production, admin-only routes |
| Host-local log collector | Flooding/poisoning or injecting sensitive entries | Authenticated ingest, quotas, safe parsing |

**An "internal-only" port rarely has built-in authorization.** Legacy services often relied on loopback trust, while enabling host networking or binding a bridge IP silently expanded the set of callers.

## 18. Host API/Metadata and Differences Between Node and Cloud

Distinguish clearly:

- **Node service:** process running on the VM/bare-metal host, possibly bound to a private/loopback IP.
- **Kubernetes API server:** control-plane endpoint; not present by default on every worker node.
- **Kubelet:** node agent exposing configured endpoints governed by RBAC/auth policies.
- **Container runtime:** local management interface/Unix socket or daemon network API.
- **Cloud instance metadata:** provider-specific endpoint, often over link-local or dedicated mechanisms rather than an ordinary host TCP service.
- **Pod identity service:** sidecar/agent/token projection/service-account workflow varying by cloud/CNI.

In threat modeling, a URL fetcher vulnerable to SSRF may attempt to call **host-private/service metadata** if routes and policies allow. Mitigate at egress, workload IAM, host firewalls, and target-service authentication. Never target production metadata addresses in labs; use mock endpoints on a test network.

### Lesson on Trust Boundaries

**Network location is not identity.** A container connecting from a bridge IP to the host does not automatically earn rights to call admin APIs; the host must verify **workload/service identity and resource authorization**, never trusting "same host" as "trusted."

## 19. STRIDE Threat Modeling for Container-to-Host

| STRIDE Category | Scenario | Protection |
|---|---|---|
| **Spoofing** | App impersonates a legitimate agent via bridge IP or header | mTLS/workload identity; do not trust source IP alone |
| **Tampering** | Privileged container alters DNS/proxy target or policy config | Least privilege, admission, signed configs, audit |
| **Repudiation** | Unclear which Pod/container called a host endpoint | Per-workload logs, flow metadata, request IDs |
| **Information Disclosure** | Host metrics/metadata/debug APIs leak secrets | Network isolation, authz, redaction, secret scoping |
| **Denial of Service** | Container floods host service/conntrack/agent | Rate limits, quotas, host firewall, resource budgets |
| **Elevation of Privilege** | Container accesses Docker socket/kubelet management and abuses API | Disable exposure, strong authz, drop broad capabilities |

### Sample Threat Statement

> A public-facing PDF renderer runs in a container with network reachability to the host bridge IP. The host runs a debug API trusting any request from the internal network. If the renderer accepts user-supplied content containing external URLs and fetches them automatically, SSRF could cause it to call the host debug API unintentionally. Mitigate with an isolated network/egress policy for the renderer, host firewalling, authentication on the debug API, and disabling unnecessary external resource fetching.

**Do not equate SSRF with container escape.** SSRF can trigger requests to host APIs; whether that escalates to host compromise depends on API permissions and subsequent controls.

## 20. Kubernetes NetworkPolicy: Limits on Pod-to-Node Egress

A standard NetworkPolicy selects Pods via `podSelector` and specifies permitted ingress/egress by **pod/namespace selectors, IP blocks, and ports**. While valuable for curbing lateral movement and egress, it **does not automatically filter all Pod → node host service flows the same way as Pod → Pod flows**.

### Default-Deny Egress Template

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-default-deny-egress
  namespace: applications
spec:
  podSelector:
    matchLabels:
      app: untrusted-renderer
  policyTypes:
    - Egress
  egress: []
```

**Important warning:** NetworkPolicy is **additive**: any other policy selecting the same Pod can add egress permissions. Reading a single `default-deny` file does not confirm effective isolation. Furthermore, many CNIs apply **separate mechanisms or exceptions** to node/host traffic and `hostNetwork`. Always test on your **exact CNI** rather than claiming this manifest blocks all host endpoints.

### Template Allowing Only One In-Cluster Service

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: renderer-to-approved-api
  namespace: applications
spec:
  podSelector:
    matchLabels:
      app: untrusted-renderer
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              access-zone: shared-services
          podSelector:
            matchLabels:
              app: approved-content-api
      ports:
        - protocol: TCP
          port: 443
```

This permits egress only to **destination Pods** matching the selectors under NetworkPolicy semantics—**not** a broad rule for the node host or DNS. If the Pod needs DNS, add a dedicated rule targeting the approved DNS endpoint or route resolution through a proxy. With Service IPs and NAT, verify your CNI's exact semantics rather than assuming all service traffic matches identically from the manifest alone.

### Known Limitations

- Standard Kubernetes NetworkPolicy is not L7 HTTP authorization and does not verify TLS certificates.
- At which layer host traffic is handled depends on the CNI, eBPF/iptables, routing, and endpoint type.
- Some CNIs provide **host firewall/node policies** or extended policies to protect node endpoints.
- Host-network Pods usually require **admission restrictions + host firewalls** alongside Pod NetworkPolicy.
- Never assume NetworkPolicy restricts `kubectl exec`, secret access, or cloud IAM; those belong to RBAC, admission, and runtime boundaries.
- Whenever switching CNIs or upgrading versions, re-run **Pod → node**, **node → Pod**, **Pod → Pod**, and `hostNetwork` Pod tests.

## 21. Zone-Based Host Firewalls and Network Policies

To protect host services, apply a **zone model**:

- **Management zone:** kubelet/engine/admin/SSH, reachable only from authenticated bastions/admin networks.
- **Node services zone:** DNS cache, metrics/log collectors required by designated Pods.
- **Application zone:** business-logic Pods/containers.
- **Untrusted rendering/fetching zone:** workloads processing user-supplied content or URLs.
- **Data zone:** databases, caches, message brokers, and sensitive stores.

### Example Reachability Matrix

| Source | Destination | Decision | Conditions |
|---|---|---|---|
| App Pod | Approved business Service | **Narrow Allow** | TCP 443, service identity and authorization |
| Node metrics agent | Node-local collector | **Narrow Allow** | Agent principal, approved port, and audit |
| Untrusted renderer | Host admin service | **Deny** | No business need |
| Untrusted renderer | Cloud metadata | **Deny** | No right to access instance identity |
| App container | Docker socket / runtime API | **Deny** | Never grant engine control |
| Management bastion | Node admin endpoint | **Conditional Allow** | Network ACL, MFA/PAM, TLS/SSH auth |
| Guest/partner network | Host debug port | **Deny** | Blocked outside trust boundary |
| Approved ingress | App public listener | **Conditional Allow** | WAF/PEP, authn/authz, and rate limiting |

**A container's source IP is not a trustworthy identity.** IPs change, undergo NAT, or get reused when Pods recreate. L3/L4 rules shrink reachability, while sensitive host services must still authenticate principals.

### Layered Controls Implementation

1. Bind host listeners to **narrow interfaces and addresses** matching requirements.
2. Host firewalls filter source, port, protocol, and network zone across both IPv4 and IPv6.
3. CNI/Pod egress policies constrain workload outbound paths.
4. Cloud security groups/VPC firewalls and route policies block unintended paths.
5. Host services enforce **mTLS/SSH/tokens + RBAC** instead of trusting all bridge addresses.
6. Separate admin/control planes from application/data planes.
7. Audit rule changes and re-verify after failover or node replacement.

**Never apply generic nftables/iptables snippets across every cluster:** Docker/CNI may manage chains, eBPF can bypass expected hooks, and bad rules can lock out node control access. Manage via IaC and test rollout/rollback on real infrastructure.

## 22. Docker Daemon Socket: A Boundary Requiring Special Protection

The Docker daemon or container runtime exposes a **management API**, distinct from ordinary application APIs. Socket paths such as `/var/run/docker.sock` are used to control runtime containers and resources.

### Why Is Mounting the Socket Risky?

A process calling the management API can create containers or alter configurations, volumes, and capabilities depending on daemon permissions and authorization plugins. In traditional rootful setups, daemon access can **open a path to very high host privileges**.

Do not equate all runtimes/sockets: effective privileges vary by rootless/rootful mode, namespaces, authorization plugins, and daemon design. Still, **never treat the Docker socket as a harmless read-only metrics endpoint by default**.

### Recommendations

- Never mount the daemon socket into web apps, URL fetchers, document renderers, or untrusted CI jobs.
- If metadata is needed, use an intermediary agent exposing a read-only API **enforced by real permissions**.
- Separate management/control planes from application networks; never expose the runtime TCP API broadly.
- Restrict socket access with filesystem permissions, SELinux/AppArmor, or platform controls.
- Avoid broad socket group memberships and never grant `privileged` to fix network errors.
- Audit containers with sensitive `hostPath`/volume mounts, daemon API listeners, and configuration changes.

**Container-to-host consequence:** A container may lack direct host filesystem access, yet holding an adequately privileged **management interface** can yield impact far worse than a pure network application vulnerability.

## 23. Securing Host Services with TLS/mTLS and Authorization

When a container is permitted to access a host service, verify **identity in both directions**:

1. The container verifies the **authentic host service** (server certificate/hostname, CA).
2. The host service verifies the **authentic workload client** (mTLS, scoped bearer token with audience, or equivalent).

### Host API Authentication Flow

```mermaid
sequenceDiagram
    autonumber
    participant P as Approved app container
    participant FW as Node firewall / CNI
    participant H as Host API
    participant IAM as Service policy / IAM
    P->>FW: Connect host service IP:port
    FW->>H: Allowed only for approved workload path
    H-->>P: TLS server certificate
    P->>P: Verify host service CA/SAN/hostname
    P->>H: Client identity proof / scoped token
    H->>IAM: Check principal and operation
    IAM-->>H: Allow or deny
    H-->>P: Scoped response
```

### Practices

- Use a stable service FQDN with a **matching SAN certificate**, rather than "trusting" an arbitrary gateway IP.
- Never disable certificate verification to connect to `host.docker.internal` or a node IP.
- Scope host-service operations: read-only metrics must never grant container-management rights.
- Provision per-workload credentials with expiration and rotation.
- When ingress passes through a host proxy, trust identity metadata only from an **authenticated proxy**; never trust client-supplied `X-Authenticated-User` or `X-Forwarded-For`.
- Apply request quotas and input validation so one Pod cannot exhaust host service resources.

### Are Unix Domain Sockets Safer Than TCP?

Unix domain sockets avoid opening network TCP listeners and leverage host file permissions/peer credentials. However, if mounted into an untrusted container, **the container holding the socket still wields the underlying API permissions**. **Socket transport does not replace authorization.**

## 24. Controlling Container → Host Egress Against SSRF

A public-facing app may accept user-supplied URLs, hostnames, or callback settings. If the app can reach the host gateway, an SSRF bug can trick it into **sending requests to node/host services**.

### Defenses

- Block URL renderers/fetchers from connecting to **node gateways, loopback, link-local, metadata, or private management ranges** unless required.
- Validate URL parsers, redirects, and DNS rebinding for user-controlled destinations.
- Enforce egress controls at the **socket/network boundary**, not solely via pre-flight DNS checks.
- Run fetchers in low-privilege network/IAM sandboxes.
- Every host service must still enforce authentication and authorization rather than trusting source IPs.
- If a proxy broker is used, **block direct socket fallback**.
- Disable remote fetching in PDF/XML/document parsers when unnecessary.
- Monitor connection attempts to anomalous host endpoints.

### How Host Mode Amplifies Impact

In an ordinary Pod/container, `127.0.0.1` is its own namespace's loopback. When host networking is enabled, requests to `127.0.0.1` reach **host-local services**. Thus, **an SSRF bug that previously reached only a local sidecar** suddenly targets an entirely different set of endpoints upon changing network mode.

**Threat modeling must inspect the effective deployment configuration**, not just source code; runtime flags and policies change which targets a given URL can reach.

## 25. Container → Node and Cloud Instance Metadata

Cloud metadata systems are **provider-specific** and do not always run as an ordinary process inside the host VM. Yet for many workloads, metadata endpoints are reachable via link-local addresses or other internal paths.

### Distinguishing Targets

| Target | Location / Function | Policy |
|---|---|---|
| Host node metrics service | Process on the node | Approved agents only, auth, and narrow port |
| Kubernetes API server | Cluster control-plane endpoint | RBAC, workload identity, network restrictions |
| Kubelet endpoint | Node agent | Authn/authz, node firewall, audit |
| Cloud instance metadata | Provider-specific identity/config endpoint | Metadata protections, IAM least privilege, block when unneeded |
| Pod identity/token projection | Credential/service-account mechanism | Audience/role scoping, token lifecycle |
| Runtime management socket | Container engine API | Never expose to untrusted workloads |

### Defense in Depth

- Avoid assigning broad cloud node instance roles to Pods; use **workload identity** per product/cluster where available.
- Configure provider-supported metadata access controls rather than relying on a single IP rule.
- Block fetchers/renderers from reaching metadata paths at host/CNI/network boundaries.
- Disable mounting service account credentials into containers that do not need the Kubernetes API when supported.
- Validate identities/tokens on every request at target services.
- Monitor anomalous metadata access per workload.
- Maintain credential revocation/rotation workflows for compromised containers.

**Never test by querying live production metadata endpoints out of scope.** Use mock endpoints or synthetic denial tests in a lab to verify policy.

## 26. Observability: Where Are Container-to-Host Flows Visible?

A flow targeting the host may never appear in an L7 proxy or cloud firewall log if handled locally on the node. Multiple telemetry sources are needed.

| Source | Useful Data | Limitations |
|---|---|---|
| Container/runtime metadata | Container/Pod ID, network mode, node placement | Does not prove an actual socket connected |
| Host socket inventory | Listener address/port/process (per permissions) | Does not prove remote sources are permitted |
| Host firewall/nftables/iptables | Allow/deny, counters, hook/rule | CNI/eBPF may enforce elsewhere |
| CNI/eBPF flow visibility | Source Pod identity, destination, policy verdict | Dependent on plugin capabilities |
| VPC flow logs | Routed traffic at cloud ENI/VPC | Node-local traffic may not appear fully |
| Kubernetes events/audit | Deployment, `hostNetwork`, service config, policy updates | Does not capture individual packets |
| Host service logs | Client principal, requested operation, status | Avoid trusting forged headers; redact sensitive data |
| SIEM/IDS/NDR | Correlating sources, timestamps, denials, anomalies | TLS hides payload; placement dictates coverage |

### Suggested Log Fields

```json
{
  "timestamp": "2026-11-28T11:15:00Z",
  "node": "lab-node-01",
  "workload": {
    "namespace": "applications",
    "pod": "renderer-demo",
    "container": "worker"
  },
  "networkMode": "pod-namespace",
  "sourceIp": "10.244.3.21",
  "destinationIp": "10.10.0.12",
  "destinationPort": 9443,
  "destinationType": "node-host-service",
  "policy": "node-egress-restricted-v3",
  "decision": "deny",
  "reason": "workload-not-authorized",
  "requestId": "cth-lab-004"
}
```

Data is **simulated**. Illustrative IPs are in private ranges; do not assume every CNI uses this subnet or populates all fields.

### Operational Metrics

- Count of Pod/container → node/host connections by workload and destination.
- Count of denials hitting host management/metadata/debug endpoints.
- Host-service mTLS/auth failure rate.
- Count of workloads with `hostNetwork`, `hostPort`, `hostPath`, or privileged capabilities outside policy.
- Count of direct host-endpoint accesses from public-facing containers.
- NetworkPolicy/host firewall rule drift and config modifications.
- Latency/error rate of legitimate node services (DNS cache, metrics/collectors).
- Egress volume to external/cloud metadata after runtime/CNI changes.
- Flow-log coverage across bridge, overlay, `hostNetwork`, and IPv6.

## 27. Layered Investigation When a Container Cannot Reach a Host Service

### Verification Order

1. **Runtime/topology:** Docker Desktop, Linux Engine, rootless, Podman, or Kubernetes? Which network is the container on? Is `hostNetwork` set?
2. **Endpoint:** calling `localhost`, a host alias, gateway IP, node IP, or Service DNS? Which namespace does that address belong to?
3. **Resolution:** what do DNS/`/etc/hosts` return (A/AAAA, split DNS)?
4. **Routing:** does the container have a route to the target, and does the host have a valid return route?
5. **Socket binding:** is the host service listening on the exact IP, port, and address family?
6. **Network enforcement:** do host firewall, CNI, cloud SG, and eBPF allow it?
7. **Transport:** do TCP connect/UDP packets and conntrack/NAT work properly?
8. **TLS/identity:** do cert SAN/hostname, CA trust, and client credentials match?
9. **Application authorization:** is the principal allowed to invoke that route/method?
10. **Lifecycle:** after restarts/failovers, did gateway IP, Pod IP, certificates, or node placement change?

### Triage Table

| Symptom | Common Cause | Where to Check |
|---|---|---|
| Container calling `localhost:8080` gets refused | Calling container itself, not host | Namespace/network mode |
| Host alias fails to resolve | Desktop/Engine support differs, missing mapping | Runtime/version and hosts config |
| Alias resolves, TCP refused | Host service bound to loopback or not listening on target | Host listener address, IPv4/v6 |
| TCP timeout | Host/CNI firewall, route, or NAT drop | Flow counters, routing, policies |
| TLS hostname mismatch | Host gateway IP/alias missing from SAN | Expected hostname and certificate |
| TLS handshake OK, API 403 | Application authz denial | Client principal and resource scope |
| Pod A reaches node, Pod B fails | Differing CNI/`hostNetwork`/node placement/policy | Compare namespaces, nodes, effective policies |
| Fails only on one node | Gateway, host listener, or node firewall drift | Node comparison and config audit |
| Fails after restart | IP/gateway/container placement changed | Service discovery and ownership |
| IPv4 works, IPv6 fails | Missing v6 listener, AAAA, route, or policy | Dual-stack packet path |

### Do Not Fix Errors by Breaking Boundaries

Avoid "temporarily" using `--privileged`, `--network host`, allow-all firewalls, disabling TLS verification, or mounting the Docker socket without a security review. Those changes **alter security properties**, not just a hostname.

## 28. Safe Observation Commands on Linux/Docker

Example commands are **read-only** inspections on an authorized lab/host. Privileges vary by environment; never paste raw outputs containing addresses, asset names, or sensitive configurations into public tickets.

```bash
# View addresses/routes on a Linux host.
ip address show
ip route show
ip -6 route show

# View listening TCP sockets on the host (when authorized).
ss -ltn

# Check network mode of a specific container.
docker inspect --format '{{.HostConfig.NetworkMode}}' demo-container

# View default bridge gateway; replace network name if lab uses another.
docker network inspect bridge \
  --format '{{range .IPAM.Config}}{{.Gateway}}{{end}}'

# Inspect host-name settings from inside the container.
docker exec demo-container cat /etc/hosts
docker exec demo-container cat /etc/resolv.conf

# Inspect firewall policy overview (run only with appropriate privileges).
sudo nft list ruleset
```

**Warning:** Full `docker inspect` output can reveal sensitive env variables/metadata; use `--format` to select exact fields. `nft list ruleset` can disclose internal topology and rules; redact before sharing. Never run commands that alter or block firewalls on production hosts just to "debug."

### Kubernetes — Status Queries

```bash
# Target a namespace/pod in an authorized lab.
kubectl get pod renderer-demo -n applications \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}'

kubectl get networkpolicy -n applications

# If the image includes iproute2, read routes from the specific container.
kubectl exec -n applications renderer-demo -c worker -- ip route
```

**Do not assume `kubectl exec` permission exists in every cluster.** Scope RBAC strictly and avoid harvesting workload secrets/env vars during network debugging. Never touch host admin endpoints just to confirm a policy.

## 29. Docker Lab: Distinguishing Namespaces, Gateways, and Host Listeners

### Objectives

Distinguish:

1. Container `localhost` vs host `localhost`.
2. Host gateway alias vs real IP.
3. Socket binding on `127.0.0.1` vs a bridge-reachable IP.
4. Network firewall decisions vs application authorization.

### Controlled Setup

Use a **Linux lab machine** you manage, a harmless mock host service, no Docker daemon TCP API, and no changes to production firewalls. Never use privileged containers or host networking to accomplish the goal.

Inspection example:

```bash
# List the bridge network gateway on the lab machine.
docker network inspect bridge \
  --format '{{range .IPAM.Config}}{{.Gateway}}{{end}}'

# From a temporary container, read the engine-mapped host alias.
docker run --rm --network bridge \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 sh -c 'cat /etc/hosts'
```

### Predicted Outcomes

| Test Case | Expected Result |
|---|---|
| Container calls `127.0.0.1` with no local service | Cannot reach host service |
| Container resolves host-gateway alias | Mapping appears if engine supports it |
| Host service binds only `127.0.0.1` | Bridge connection to gateway IP normally misses the listener |
| Host service binds **specifically** to bridge gateway IP; firewall allows lab source | Connects when routing/policy align |
| Host firewall denies container subnet → host port | Connection denied despite resolving hostname |
| Host service requires auth and caller lacks credentials | TCP/TLS may connect, API denies |
| Switching to another network with a different gateway | Hardcoded IP assumptions break |

### Safe Host Mock Design

To test a successful connection, run a **mock service bound only to the host-side bridge IP** in the lab network with a firewall limited to the test container. Do not bind `0.0.0.0` on shared machines for convenience. On Docker Desktop, the VM layer can alter binding mechanics; record the exact environment and verify real state.

**Never target the Docker daemon port, kubelet admin port, or live cloud metadata in a lab.** The goal is to understand connectivity and policy, not exploit the host.

## 30. Kubernetes Lab: Testing Node Reachability and Policy Coverage

### Objectives

- Normal app Pods do not need `hostNetwork`.
- Legitimate in-cluster Services are reachable per policy.
- Node management/mock endpoints are **not** reachable from unprivileged Pods.
- CNI/policies + host firewalls protect even direct Pod IP → node paths.
- `hostNetwork` Pods, if any, are inventoried with dedicated controls.

### Test Topology

```mermaid
flowchart TD
    APP["Pod app: ordinary network"]
    AGENT["Approved node agent/mock API"]
    NODE["Host/node firewall"]
    API["Kubernetes Service business API"]
    ADMIN["Node admin endpoint"]
    POLICY["Pod egress policy + CNI node policy"]
    APP --> POLICY --> API
    APP -. "Denied" .-> NODE
    NODE --> AGENT
    NODE -. "Not public to app" .-> ADMIN
```

### Minimum Tests

| Test | What to Observe |
|---|---|
| Pod calls permitted business Service | App responds successfully, principal matches |
| Pod tries calling forbidden node mock endpoint | Denied at the designed enforcement layer |
| Pod tries calling node endpoint over IPv6 | Equivalent policy applies |
| Pod moves to another node | Host-access rules remain consistent |
| Default-deny NetworkPolicy created | CNI actually enforces rules; no additive allow-all |
| `hostNetwork` usage detected | Admission/host firewall evaluates properly |
| Authorized node agent caller | mTLS/authz allows exact action with audit log |
| CNI changed/reconfigured | Tests re-run rather than assuming coverage |

**Verify using flow/host logs.** A single TCP timeout does not prove a firewall blocked it; there may be no listener or route. Always include **controls** to distinguish conditions.

## 31. Typical Scenarios

### Case A — Docker Container Cannot Call Host API

**Observation:** An app in a container calls `http://localhost:8080` and receives connection refused. On the host, the API listens on `127.0.0.1:8080`.

**Analysis:** `localhost` in a bridge container is the container's namespace; the host service binds host loopback only. **Two independent issues:** target selection and host binding.

**Proper handling:** Determine the business requirement; expose a **narrow** host service endpoint on a bridge-reachable interface or authenticated proxy, restrict sources via firewall, use proper TLS/auth, and do not switch the container to host networking. If strictly for local development, use the runtime's official host-alias mechanism and an isolated mock service.

### Case B — Pod with NetworkPolicy Still Reaches a Node Service

**Observation:** A Pod in a namespace with default-deny egress connects to a node-local endpoint; operators assumed Kubernetes NetworkPolicy always blocks all Pod → node traffic.

**Analysis:** Check **CNI-specific node traffic handling, `hostNetwork`, policy selection, additive policies, and host/node firewall policies**. Some implementations have exceptions or separate hooks; never conclude NetworkPolicy is "broken" from the manifest name alone.

**Remediation:** Configure host firewalls/node policies in the CNI/cloud per enforcement architecture, reduce listener exposure, authenticate the node service, and re-verify with negative tests on all key nodes.

### Case C — SSRF from a Renderer to a Host Debug Service

**Observation:** A document renderer fetches remote images inside a container routed to the host gateway; the host debug API has no authentication because it is "internal only."

**Risk:** Untrusted document references can make the renderer issue unintended requests crossing application network boundaries. Logs are required before concluding actual exploitation occurred.

**Remediation:** Isolate the renderer, block node/metadata egress, disable unnecessary subresource fetching, enforce authentication on the debug API, audit job→connection logs, and add regression tests.

### Case D — `hostNetwork` Pod Suffers Port Conflict and Policy Drift

**Observation:** A new agent sets `hostNetwork: true` on a node, colliding with an existing agent's host port or inadvertently seeing node loopback endpoints. Original app policies assumed Pod IPs.

**Analysis:** The shared port space and local network boundary changed; some Pod NetworkPolicies may not apply as expected. Do not confuse this with container escape, yet review the access path immediately.

**Remediation:** Grant `hostNetwork` only when essential, pin ports/DaemonSet scheduling, enforce admission controls, drop unnecessary capabilities, apply host firewalls, and enforce mTLS between node agents.

## 32. Gherkin — Verifying Host/Container Separation

```gherkin
Feature: Container-to-host access is explicit and authorized

  Scenario: Container localhost does not silently map to host localhost
    Given a container has its own network namespace
    And a host service is bound only to the host loopback address
    When the container connects to 127.0.0.1
    Then the request stays in the container network namespace
    And it does not authenticate to the host service

  Scenario: Host service is available only through an approved path
    Given a host service listens on a lab-approved interface and port
    And a firewall permits only the trusted workload source
    When the trusted workload connects with valid credentials
    Then the host service accepts only authorized operations
    And the access is auditable

  Scenario: Host gateway mapping is not considered proof of authorization
    Given a container resolves its configured host gateway alias
    When it attempts a request without required service identity
    Then the host service denies privileged operations
    And hostname resolution alone grants no privileges

  Scenario: Untrusted workload cannot access node management
    Given a renderer Pod handles user-supplied content
    And policy denies node management and metadata destinations
    When its process attempts a connection to a mock management endpoint
    Then the network policy or host boundary denies the request
    And the denied attempt is available in telemetry

  Scenario: Network policy covers both address families
    Given a cluster supports IPv4 and IPv6
    When an untrusted Pod tries a forbidden node target over either family
    Then both connection attempts are denied by effective controls
    And no IPv6 bypass remains

  Scenario: A valid network connection still requires application authorization
    Given a Pod is allowed to connect to an approved node metrics API
    And its principal lacks permission for an administrative operation
    When the Pod requests the administrative operation
    Then the API denies it
    And the successful TCP connection does not grant admin rights

  Scenario: HostNetwork usage is gated by policy
    Given an admission policy restricts hostNetwork workloads
    When an unapproved application requests hostNetwork true
    Then the admission controller rejects the deployment
    And approved node agents use least privilege and host firewall controls

  Scenario: Egress proxy failure does not become direct host access
    Given an untrusted fetcher must use an authenticated egress proxy
    When its proxy is unavailable
    Then it cannot connect directly to node or metadata endpoints
    And the feature degrades according to the restricted failure policy

  Scenario: A policy update does not expose host management via NodePort
    Given node and cluster ingress policies deny unapproved management ports
    When a service deployment changes exposure settings
    Then policy validation detects unintended host-facing listeners
    And the change is rejected or remediated before production

  Scenario: Node migration preserves network security invariants
    Given a workload migrates from one Kubernetes node to another
    When its Pod network namespace and route are recreated
    Then approved service paths still function
    And host or metadata destinations remain restricted
```

### PASS Criteria

- Host gateway and `localhost` are understood accurately per namespace.
- Host services accept only approved sources/identities without overly broad binds.
- NetworkPolicy and **host firewall/node policies** are live-tested on the current CNI/runtime.
- `hostNetwork`/`hostPort`/`NodePort` create no unintended exposure.
- IPv4/IPv6, DNS, and return paths are verified.
- mTLS/service authorization remain valid when Pods/nodes relocate.
- Never test against live production control planes or metadata out of scope.

## 33. Availability, Failover, and Node Changes

Containers and Pods frequently recreate or move across nodes. When that happens:

- Container IP, Pod IP, and bridge gateway may change.
- Service discovery/host aliases may vary by runtime.
- A node-local agent may be missing on the new node.
- Firewall policies between node A and node B may have drifted.
- Service certificates on the new node may differ in SAN/CA.
- Metadata/egress paths from the new node may differ.
- Host ports may collide if two agents schedule together.
- Retries and session churn can overload node services.

### Resilient Design

- Avoid hardcoding node IPs/gateways for business services; prefer **Service DNS/registries or authenticated host-agent discovery**.
- For node-local access, design DaemonSets/placement by policy and honor **node affinity** when required.
- Keep host firewalls, CNI, IAM, and certificate policies uniform via IaC, and test after node replacement.
- When an agent is unavailable, fail **restricted/fail-closed** on security-critical paths rather than opening admin endpoints.
- Use timeouts, retry budgets, backoff, and circuit breakers to prevent cascading node-service overload.
- Log node identity and configuration revisions on connection failures.
- Verify IPv4/IPv6, DNS, and return paths after node migration.

**Availability is never a default justification for granting `hostNetwork` or opening an allow-all node firewall.**

## 34. Common Misconceptions

**"Container `localhost` is always host `localhost`."** False when the container has its own network namespace. Notable exceptions are host network mode and specialized topologies.

**"Docker `-p` lets the container call the host."** No. Port publishing primarily handles host/external → container traffic.

**"`host.docker.internal` is a universal DNS name on all Linux/Kubernetes systems."** No. It depends on Docker Desktop/Engine, explicit mappings, Podman/runtime, and environment.

**"Having a host gateway alias means holding host admin rights."** False. An alias provides only name resolution/routing; authentication and authorization are separate.

**"Enabling `--network host` is the best fix for all Docker DNS issues."** No. It alters the network isolation boundary and widens host exposure.

**"`hostNetwork` automatically grants root filesystem/PID access."** Not automatically, though combining it with capabilities, mounts, or `privileged` escalates risk significantly.

**"Kubernetes NetworkPolicy default-deny always blocks all Pod → node packets."** Do not assume; it depends on the CNI, host traffic semantics, and other policies.

**"NetworkPolicy automatically blocks `HTTP GET /admin`."** No. Standard NetworkPolicy is primarily L3/L4; L7 gateways/service authorization are needed.

**"If TCP connects, the container is authorized to use the API."** No. mTLS/credentials and per-resource authorization are required.

**"A host service bound to `0.0.0.0` is open only to containers."** No. It typically binds all host IPv4 interfaces, potentially exposing it externally.

**"A private subnet means no path to metadata exists."** No. Link-local routes and provider-specific cloud metadata paths can still exist.

**"The Docker socket is only for listing containers."** Not by default; the management API carries very strong daemon privileges.

**"Rootless networking automatically prevents SSRF."** No. Runtime privileges differ from network permissions and destination policies.

**"NAT makes client identity trustworthy."** No. NAT merely rewrites addressing per routing state.

**"Ping succeeding proves HTTPS/mTLS works."** No. Test the exact protocol, certificate validation, and resource authorization.

**"Kubelet runs on worker nodes, so every Pod is allowed to call it."** No. Node management is a distinct trust boundary.

**"No firewall deny logs means no traffic reached the host."** No. Another datapath, sampling, or missing instrumentation may be involved.

## 35. Checklist for Implementing Secure Container-to-Host Communication

- [ ] Identified the container runtime: Docker Desktop, Linux Engine, rootless, Podman, or Kubernetes/CNI.
- [ ] Verified network modes/namespaces, Pod sharing, node placement, and bridge gateways in the real environment.
- [ ] Clearly distinguished container `localhost`, host `localhost`, Pod `localhost`, and Service DNS.
- [ ] Never enabled `hostNetwork` or `privileged` simply to fix connectivity.
- [ ] Inventoried all host service listeners, address families, ports, owners, and business purposes.
- [ ] Bound sensitive host services to loopback or Unix sockets when network access is unnecessary.
- [ ] Exposed host APIs needed by containers only on a **narrow interface and port**, avoiding broad wildcards.
- [ ] Configured host firewalls, CNI, and cloud ACLs to restrict ingress to exact sources/workloads and node zones.
- [ ] Checked IPv4/IPv6, NAT, conntrack, and return paths.
- [ ] Never exposed Docker/runtime sockets or kubelet/admin APIs to untrusted workloads.
- [ ] Prevented containers from mounting sockets/`hostPath` or holding broad capabilities unnecessarily.
- [ ] Gated Kubernetes `hostNetwork`/`hostPort`/`NodePort` with admission controls and cloud/node firewalls.
- [ ] Verified **effective** NetworkPolicy on the real CNI, including additive policies and host traffic handling.
- [ ] Blocked untrusted URL renderers/fetchers from reaching host management, metadata, and data zones.
- [ ] Isolated fetchers/egress brokers when processing user-controlled URLs.
- [ ] Enforced TLS peer identity/hostname verification on both host services and container clients.
- [ ] Required dedicated credentials and per-action authorization for service-to-host APIs rather than trusting source IP.
- [ ] Applied IAM least privilege, token audience/expiry, secret rotation, and node identity controls.
- [ ] Excluded private keys, tokens, cloud credentials, and raw sensitive env vars from logs.
- [ ] Managed DNS/host aliases deliberately without brittle hardcoded gateway/node IPs.
- [ ] Never used published ports as a security boundary or assumed host-only exposure without verification.
- [ ] Monitored runtime network-mode drift, new host listeners, and NodePort/Ingress changes.
- [ ] Correlated telemetry across app logs, host sockets/firewalls, CNI flows, and cloud IAM.
- [ ] Ran negative tests for host admin services, metadata, IPv6, direct gateway access, and `hostNetwork` abuse.
- [ ] Ran positive tests for allowed node metrics/DNS/services with authn/authz active.
- [ ] Re-ran reachability tests after CNI, runtime, kernel, node image, or cloud networking changes.
- [ ] Preserved identical security invariants during failover/migration without widening routes or weakening TLS.
- [ ] Tracked every exception with owner, purpose, scope, expiry, approval, and audit.
- [ ] Maintained a triage runbook: namespace → DNS → route → binding → firewall → TLS → authorization.

## 36. Conclusion and References

**Container-to-host communication** enables workloads in containers or Pods to connect to services handled inside the **host/node network namespace**. While valuable for monitoring, node agents, development, and explicitly authorized integrations, engineers must accurately understand **`localhost`, bridge gateways, `hostNetwork`, CNI datapaths, port publishing, NAT, and firewalls** to avoid unintended access paths.

Secure design separates **reachability** from **identity** and **authorization**. Sustainable protection relies on:

- Exposing required host services only on exact interfaces/ports and restricting sources via **host firewalls, CNI, and cloud policies**.
- Denying untrusted workloads **`hostNetwork`, runtime sockets, or unnecessary host privileges**.
- Enforcing **mTLS/service identity, per-operation authorization, network segmentation, and metadata protections**.
- Verifying IPv4/IPv6, live runtime/CNI policy enforcement, logs, and negative tests—including across restarts and failovers.
- Integrating container-to-host governance into a broader defense-in-depth strategy encompassing firewalls, IDS/IPS, VPNs, DNS, zero trust, and cloud IAM.

### Further Reading

- **NIST SP 800-190** — *Application Container Security Guide*: isolation, container runtimes, host risks.
- **NIST SP 800-207** — *Zero Trust Architecture*: identity and authorization independent of network location.
- **Linux man-pages** — `network_namespaces(7)`, `veth(4)`, `ip-netns(8)`, kernel networking/routing/firewall docs.
- **Docker documentation** — *Networking overview*, *Bridge network driver*, *Host network driver*, *Port publishing and mapping*, *Rootless mode*, *Docker Desktop networking*.
- **Podman documentation** — network modes and host/container connectivity in Podman.
- **Kubernetes documentation** — *Cluster Networking*, *Network Policies*, *Services*, *PodSpec hostNetwork*, *Pod Security Standards*.
- **IANA IPv4/IPv6 Special-Purpose Address Registries**, **RFC 1918**, **RFC 3927**, **RFC 4193** — address classification for segmentation and SSRF mitigation.
- **RFC 8446** — *TLS 1.3*, along with related PKI/TLS identity standards.
- **OWASP SSRF Prevention Cheat Sheet** and Kubernetes/cloud network hardening guides.

**Deployment note:** How host traffic is filtered depends on **kernel, runtime version, CNI, cloud provider, and effective configuration**. Verify in your live environment via logging and authorized testing rather than applying a single Linux bridge diagram blindly to all Kubernetes, Desktop, or rootless networks.
