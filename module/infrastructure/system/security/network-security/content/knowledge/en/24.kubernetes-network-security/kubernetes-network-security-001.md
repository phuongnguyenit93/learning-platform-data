# Pod Networking and the One-IP-per-Pod Principle in Kubernetes

One of the foundational ideas of **Kubernetes networking** is: **each Pod has its own network identity, typically a dedicated IP address on the cluster Pod network**. Application containers inside **the same Pod** typically **share the network namespace, IP address, routing table, and TCP/UDP ports**; they can communicate with each other over **localhost**. Meanwhile, two different Pods are treated as two distinct network endpoints, even when they run on the same node.

This principle allows containerized applications to be treated as network endpoints that can connect using a familiar IP model, without requiring a port of every container to be mapped to a different port on the host. However, this **does not mean a Pod IP is always fixed, that every Pod IP is reachable from external networks, or that Pods are isolated securely by default**. Operating it properly requires understanding **CNI, IPAM, routing/overlay/underlay, Service, DNS, NAT, NetworkPolicy, TLS/mTLS, hostNetwork, and traffic observability**.

This lesson is part of the **Kubernetes Network Security** chapter in the **SECURITY_NETWORK_SECURITY** module. In the context of network defense spanning segmentation, firewalls, VPN, IDS/IPS, DNS, connection authentication, and cloud network security, the Pod network is **the network connectivity unit closest to the application**. It forms the foundation for designing secure east–west networking, limiting lateral movement, controlling egress, and distinguishing **network reachability** from **workload identity/authorization**.

> **Scope:** The IP addresses, Service names, manifests, and commands in this lesson are used for examples or **authorized lab clusters**. Do not apply default-deny NetworkPolicies to production without a tested allowlist and recovery path. Some behaviors depend on the CNI, cloud provider, Kubernetes version, and network dataplane; distinguish the **intended Kubernetes model** from **specific implementation capabilities**.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why a **Pod** is the unit of IP addressing and network namespace, rather than each container having a separate IP by default.
2. Distinguish **Pod IP, container port, host IP, Node IP, Service ClusterIP, external IP, and DNS name**.
3. Describe how **kubelet / container runtime / CNI plugin / IPAM** coordinate to create network interfaces, assign addresses, set up routes, and clean up state across the Pod lifecycle.
4. Analyze connectivity for **container↔container in the same Pod**, **Pod↔Pod on the same node**, **Pod↔Pod across nodes**, **Pod↔Service**, and **Pod↔Internet/on-prem**.
5. State exceptions and limitations: **hostNetwork, dual-stack IPv4/IPv6, multiple network interfaces, sidecar/service mesh, Pod sandbox recreation**, as well as CNI differences.
6. Explain the role of **Service, EndpointSlice, CoreDNS, kube-proxy or alternative dataplanes**, and why applications should not hardcode Pod IPs.
7. Design basic **default-deny NetworkPolicy, allow ingress, allow DNS/API egress**, and understand selectors, traffic direction, additive policy union, and what NetworkPolicy does not protect.
8. Identify risks such as **lateral movement, cross-namespace access, hostNetwork/privileged workloads, metadata/credential exposure, DNS, and egress bypass**.
9. Safely experiment using **kubectl, multi-container lab Pods, Services, and NetworkPolicies**, comparing results before and after policy enforcement.
10. Diagnose issues such as **Pod not receiving an IP, Pod-to-Pod timeout, Service DNS working but connection failing, port conflicts, MTU/overlay issues, and policies blocking DNS**.

## 2. The Kubernetes Networking Model: The Pod Is the Endpoint

### 2.1. Mindset Before and After Container Orchestration

On a typical Linux machine, multiple processes can share the host's **network namespace**. They see the same network interfaces, routes, and port space; for example, one process listening on TCP/8080 prevents another process in the same namespace from simultaneously listening on **the same address/protocol/port tuple** without an appropriate socket-sharing mechanism.

A container runtime can create a separate network namespace for a container. Kubernetes adds an abstraction: **a Pod consists of one or more containers sharing the same network namespace under the standard Pod model**. Kubernetes does not promise "each container is an independent network host"; the **Pod** is the primary unit of connectivity.

| Object | Addressing and Connectivity | Lifecycle / Meaning |
| --- | --- | --- |
| **Node** | Has a Node IP and network interfaces provisioned by infrastructure | VM/bare metal running kubelet and workloads |
| **Standard Pod** | Has one Pod IP per active IP family on the primary Pod network | Recreation/rescheduling may assign a different IP |
| **Container A in Pod P** | Uses Pod P's network namespace and Pod IP | Does not have a separate IP distinct from P by default |
| **Container B in the same Pod P** | Shares IP/localhost/ports with A | Can call A via 127.0.0.1 if A listens appropriately |
| **Pod Q different from Pod P** | Has a different Pod IP in the cluster under the default model | Calls P via P's Pod IP/Service, not via Q's 127.0.0.1 |
| **Service (ClusterIP)** | A virtual IP / service name more stable than Pods | Routes traffic to EndpointSlices/backends that may change |
| **Ingress/Gateway/LoadBalancer** | Entry point from external clients depending on type and product | May terminate TLS / route to Service/Pod |

**An IP address is only a network address, not an authorized identity.** A Pod being assigned an IP does not automatically grant it permission to call every other Pod; permissions should be controlled through policy and service identity.

### 2.2. Four Core Assumptions of the Pod Networking Model

The common Kubernetes model aims for:

1. **Each Pod has a unique IP within the cluster Pod network** while it is active (or one IP per family if dual-stack).
2. **Containers within the same Pod share a network namespace and can communicate via localhost**.
3. **Pods can communicate directly with each other using Pod IPs** according to CNI/dataplane capabilities, without requiring each application to manage host-port mapping.
4. **Node and Pod networking** must provide the necessary paths for kubelet/services to operate as designed.

These statements represent the **target model**; they do not guarantee every Pod-to-Pod packet will succeed if **NetworkPolicy, firewalls, routes, CNI/overlay, security groups, or the application** block it. They also have exceptions such as **hostNetwork** and multihoming solutions.

Common misconception: "Pods communicate directly without NAT" generally describes the **end-to-end Pod IP model within the cluster**; on the actual path, **Service VIPs may use DNAT/load balancing**, and **egress traffic leaving the cluster may undergo SNAT/masquerade**. Do not take a logical principle to assert that every packet on every path always preserves its IP at every hop.

### 2.3. Diagram of Pod, Containers, and Network Namespace

~~~mermaid
flowchart TB
  subgraph N["Node 1 — Node IP 192.0.2.10 (illustrative)"]
    subgraph P["Pod P — Pod IP 10.244.1.12"]
      NA["Container app\nTCP/8080"]
      NS["Container sidecar\nTCP/15000"]
      NET["Single network namespace\neth0, lo, routes, sockets"]
      NA --- NET
      NS --- NET
    end
    subgraph Q["Pod Q — Pod IP 10.244.1.13"]
      QB["Container client"]
      NQ["Different network namespace\neth0, lo"]
      QB --- NQ
    end
  end
  NS <-->|"127.0.0.1:8080"| NA
  QB -->|"10.244.1.12:8080\nif policy allows"| NA
~~~

In the diagram, **the sidecar calls the app via 127.0.0.1:8080** because they are in the same Pod; **the client in Pod Q cannot use its own 127.0.0.1** to call P's app. Q must call **P's Pod IP or Service DNS/ClusterIP** and satisfy the corresponding network policy.

### 2.4. How Precisely Should "One IP per Pod" Be Understood?

This statement should be understood as **each standard Pod has a primary IP identifier on the default Pod network**, rather than "in every physical case there is strictly only one address":

- **Dual-stack Pods** can have **one IPv4 and one IPv6** address on the primary Pod network.
- **Multiple interfaces / Multus / SR-IOV or secondary network attachments** may assign additional IPs depending on CNI capabilities.
- **hostNetwork: true** places the Pod into the node's network namespace; it **does not have an isolated Pod IP** under the normal model and can use the Node IP.
- Some environments are IPv6-only or IPv4-only; do not assume every Pod has an IPv4 address.
- A Pod IP can change when the Pod is replaced; even if a runtime recreates a sandbox, IP should not be treated as a durable identity.

**The conceptual goal** is to avoid forcing developers to manage every container as a separate machine. **The important lifecycle and policy unit** is the Pod/workload, not a static IP hardcoded in application code.

## 3. Network Namespace: Why Do Containers in the Same Pod Share an IP?

### 3.1. Network Namespaces in Linux

A network namespace isolates operating system networking resources, such as:

- **Network interfaces** such as loopback and veth inside the namespace.
- **IP addresses**, routing tables, policy routes.
- **Socket/port namespace** for TCP, UDP, and supported protocols.
- **Part of the network stack state** such as namespace-scoped firewall/routing state depending on the implementation.

Kubernetes uses the container runtime and underlying network stack so that containers belonging to the same Pod can **share a network namespace**. Each container still maintains its own filesystem/process/security context depending on configuration; "shared network namespace" **does not mean all Linux namespaces are shared**.

### 3.2. Container A Calling Container B via Localhost

Suppose a Pod has:

- Container **api** listening on TCP/8080.
- Container **log-agent** needing to query a health endpoint on api.

Because they share a network namespace, log-agent can send:

~~~text
http://127.0.0.1:8080/health
~~~

No Service or DNS is needed between two containers **in the same Pod**. However, if api binds **only to 127.0.0.1**, connections from **another Pod** via eth0/Pod IP will not reach that listener. To receive inter-Pod traffic, api must bind to **the Pod interface address or 0.0.0.0/::** according to the IP family and security policy.

**Binding to 0.0.0.0 does not equate to public Internet exposure.** It means the application listens on the appropriate IPv4 interfaces of the namespace; actual reachability still depends on Service, CNI, routes, NetworkPolicy, NodePort/Ingress, and firewalls.

### 3.3. Ports Belong to the Pod, Not Individually to Each Container

Two containers in the same Pod normally cannot both bind **0.0.0.0:8080/TCP** in the same network namespace:

~~~text
Pod P:
  Container api-a  -> 0.0.0.0:8080/TCP    OK
  Container api-b  -> 0.0.0.0:8080/TCP    PORT CONFLICT

Pod Q:
  Container api-c  -> 0.0.0.0:8080/TCP    OK
  (Pod Q has a different network namespace from Pod P)
~~~

This is one reason **port planning** is needed for app containers, sidecars, metrics exporters, and service mesh proxies colocated in the same Pod.

Declaring **containerPort: 8080** in a Pod manifest is **metadata**; it does not force a process to listen, does not automatically create a Service, and is not a firewall allow rule. Conversely, a process can still listen on a port not declared in containerPort; this does not allow bypassing network policy rules.

### 3.4. Bind Address and Connectivity Scope

| Listener | Same-Pod container calls localhost? | Another Pod can connect via Pod IP? |
| --- | --- | --- |
| 127.0.0.1:8080 | Yes, if app is ready | No via standard IPv4 Pod IP |
| 0.0.0.0:8080 | Yes | Possible if CNI/NetworkPolicy/routes allow |
| PodIP:8080 | Usually not via 127.0.0.1 if bound only to PodIP | Possible if traffic to that Pod IP is allowed |
| [::1]:8080 | Yes via IPv6 loopback | No via IPv6 Pod address |
| [::]:8080 | Depends on IPv6 listener and OS socket options | Possible via IPv6 Pod IP when network allows |

Dual-stack IPv6 socket behavior can depend on **IPV6_V6ONLY**, the framework/runtime, and host configuration. Do not assume binding `[::]` is always equivalent to binding both IPv4 and IPv6.

### 3.5. Sidecars, Init Containers, and Ephemeral Containers

The sidecar pattern (proxies, log collectors, metrics agents) can typically use **localhost** to talk to the main application. A service mesh sidecar may apply **iptables/eBPF redirects** inside the Pod's network namespace to route traffic through the proxy, though the exact behavior and which traffic is captured depend on implementation, annotations, and policy.

**Init containers** can run before the main containers in the same Pod context as configured; **ephemeral containers** can be added for debugging according to capabilities and permissions. They should not be treated as independent IPs if they share the same Pod networking context.

A compromised container in a Pod can connect to **localhost-only ports** of another container in the same Pod. Therefore:

- Do not treat **localhost inside a Pod** as a security boundary between two containers.
- Do not place workloads with vastly different trust levels in the same Pod merely for sidecar convenience.
- An admin API bound only to 127.0.0.1 can still be called by **another container in the same Pod**.
- Control Pod creation, debugging, and ephemeral containers via RBAC and admission.
- Apply appropriate process, container, and host hardening because a network namespace is only **one** form of isolation.

### 3.6. "Pause" / Pod Sandbox and the CNI Lifecycle

In many Linux runtimes, a **Pod sandbox** (often backed by an infrastructure/pause container or equivalent mechanism) holds shared resources such as the network namespace. Kubelet instructs the runtime to create the Pod sandbox, the runtime invokes CNI as designed to configure networking, and only then are business containers started.

Do not treat implementation details of the **pause container** as a universal API contract across all runtimes and OSes. The consistent concept is that **Kubernetes manages networking at the Pod sandbox level** under the standard Pod model, and CNI is the networking integration layer that enforces it.

When a Pod is deleted or recreated, its namespace and interfaces may be cleaned up and its IP returned to the pool or reassigned by IPAM. **Do not store Pod IPs as immutable identities** in long-lived firewall allowlists or application tokens/sessions.

## 4. Easily Confused Addresses in a Cluster

### 4.1. Pod IP vs. Node IP, Service IP, and External IP

~~~mermaid
flowchart LR
  INTERNET["External client"] --> LB["LoadBalancer / Ingress / Gateway\nexternal address"]
  LB --> SVC["Service: orders-api\nClusterIP 10.96.12.34:443"]
  SVC --> P1["Pod 1\n10.244.1.12:8080"]
  SVC --> P2["Pod 2\n10.244.2.21:8080"]
  N1["Node 1\n192.0.2.10"] --- P1
  N2["Node 2\n192.0.2.11"] --- P2
~~~

In the diagram:

- **Node IP** is the address of the machine running kubelet/runtime and belongs to the infrastructure network.
- **Pod IP** is the Pod's endpoint address within the Pod network.
- **Service ClusterIP** is a **virtual IP** assigned to the Service so clients have a stable logical access point.
- **External IP/LoadBalancer address** is the cluster entry address/route for clients depending on the Service/gateway type.
- **DNS name** lets clients call the Service by name rather than hardcoding Pod IPs.

The illustrative IPs belong to **different hypothetical ranges** and do not reflect the default CIDRs of every Kubernetes distribution. A cluster may use different IP ranges, and **headless Services (`clusterIP: None`)** have no ClusterIP.

### 4.2. Addressing Rules by Path

| Path | Address Typically Used by Client | Who Determines the Backend? |
| --- | --- | --- |
| Container A → B in the same Pod | 127.0.0.1 or ::1 and port | OS socket listener in the same network namespace |
| Pod A → Pod B directly | B's Pod IP + port | CNI route/dataplane to Pod B |
| Pod A → Kubernetes Service | Service DNS/ClusterIP + service port | Service dataplane (kube-proxy/eBPF or equivalent) |
| External client → application | Domain/Ingress/Gateway/LB endpoint | External LB + ingress/gateway controller/dataplane |
| Pod → cloud managed service | DNS/IP of the service endpoint | Routes, egress gateway/private endpoint/service networking |
| Pod → Internet | Public hostname/IP | Node/CNI/cloud NAT/egress policy depending on design |

Do not confuse **containerPort, targetPort, service port, nodePort, and external listener**. They can have different port numbers and distinct roles.

### 4.3. Is a Pod IP a "Public IP"?

No. Pod IPs typically reside in **private cluster address space** or cloud VPC subnets, but fundamentally they are **routable addresses within the network design**. A Pod IP may be:

- Reachable only internally within the cluster via an overlay.
- Reachable from other VMs in the same VPC in a VPC-native model, depending on routes/firewalls.
- Reachable over peering/VPN if routes and policies are configured.
- Not directly reachable from the Internet even if the Pod has an active listener.

**A private IP does not guarantee protection against unauthorized access.** With VPC peering or an exposed node/hostNetwork service, resources outside the cluster may have a path in; verify routes, security groups, CNI, and application authentication.

### 4.4. Pod IP in API Status

Kubernetes can report:

~~~yaml
# Example status output, not a manifest to apply.
status:
  podIP: 10.244.1.12
  podIPs:
    - ip: 10.244.1.12
~~~

In **dual-stack** mode, the `podIPs` list can contain both IPv4 and IPv6 addresses; `podIP` is the primary address per API behavior. Do not treat the absence of `podIP` in status on a `Pending`/`ContainerCreating` Pod as proof that an IP was assigned and DNS is broken—inspect **the scheduler, sandbox/CNI events, and node readiness**.

### 4.5. Pod IP and DNS Names

Applications should typically call **Service DNS** such as:

~~~text
orders-api.app.svc.cluster.local
~~~

Instead of writing:

~~~text
10.244.1.12
~~~

Because Pod IPs can change during rollouts, autoscaling, evictions, or rescheduling. A DNS service name combined with Service/EndpointSlice/dataplane hides changing backends. However, **DNS resolution and a Service virtual IP do not automatically guarantee that backends are healthy or authorized**—readiness, policy, TLS, and application authorization are still required.

## 5. CNI and IPAM: How Does a Pod Get an Address?

### 5.1. CNI Is a Network Integration Layer, Not a Single Protocol

**Container Network Interface (CNI)** is a specification/plugin interface used by many container runtimes to configure networking for sandboxes. In Kubernetes on Linux, kubelet orchestrates the Pod through the **container runtime**, and the runtime/network components invoke the appropriate CNI plugin to provision interfaces, assign addresses, and configure routes as designed.

Kubernetes does not require every cluster to use the same network dataplane. Deployment models include:

- **Overlay networking** using encapsulation such as VXLAN/Geneve or equivalent mechanisms depending on the CNI.
- **Routed/underlay networking** with Pod CIDR routes across nodes or routers.
- **VPC-native / cloud IP assignment**, where Pods receive addresses from cloud IP space/subnets as configured by the CNI.
- **eBPF-based dataplanes** for forwarding, Service load balancing, or policy enforcement when supported by the plugin.
- **Multiple interfaces / secondary networks** for specialized workloads.

A single CNI may combine multiple techniques. **The plugin name alone does not prove that an overlay is encrypted or that all NetworkPolicy features are implemented**; inspect the actual mode and options.

### 5.2. IPAM Manages Pod Addresses

**IP Address Management (IPAM)** decides which address is allocated to a Pod, from which range, how collisions are avoided, and how addresses are reclaimed. Address sources can include:

- **Node-local Pod CIDR** assigned to a node in certain architectures.
- Pools managed by a CNI/IPAM plugin within the cluster.
- Addresses belonging to a cloud VPC subnet, attached via interfaces/secondary IPs.
- Dedicated IPv6 ranges for dual-stack or IPv6-only clusters.
- Secondary addresses for additional network attachments.

Do not assume every node has its own Pod CIDR in every CNI. In some cloud-native configurations, Pod IPs come from **subnet IP pools / ENIs / secondary addresses** rather than a `/24` or `/26` block in the node's `PodCIDR` field.

### 5.3. Conceptual Pod Network Setup Sequence

~~~mermaid
sequenceDiagram
  participant API as API Server
  participant S as Scheduler
  participant K as Kubelet on node
  participant R as Container runtime
  participant C as CNI/IPAM
  participant P as Pod sandbox
  API->>S: Pod needs scheduling
  S-->>API: Select suitable node
  K->>API: Watch Pod assigned to node
  K->>R: Create Pod sandbox
  R->>C: Set up network for sandbox
  C->>C: Allocate IP, interface/routes,\nplugin policies
  C-->>R: Network configuration result
  R-->>K: Sandbox ready
  K->>R: Start containers in Pod
  K-->>API: Update Pod status/Pod IP
~~~

**Exact ordering and actual API calls** vary by runtime, Kubernetes version, and CNI; the diagram is a mental model. It does not mean the scheduler directly assigns Pod IPs or that the CNI decides all Kubernetes policies on its own.

### 5.4. Veth Pair, Bridge, and the eth0 Interface

In a common Linux CNI:

1. A **veth pair** connects the Pod's network namespace to the host or dataplane.
2. One end of the veth appears as **eth0** inside the Pod; the other end may be attached to a bridge or routed via the host.
3. The Pod is assigned an IP and routes toward a gateway or interface per CNI design.
4. The host/dataplane forwards traffic between the Pod network, Node network, and external networks.

~~~text
Pod network namespace
  lo: 127.0.0.1
  eth0: 10.244.1.12
    |
  veth peer / CNI dataplane
    |
  Node routing, bridge, eBPF, overlay, or cloud network
    |
  Other Pods / Nodes / Services / External endpoints
~~~

This is **not the mandatory architecture for every CNI**: SR-IOV, direct interface attachment, Windows/HNS networking, or other modes may not use veth/bridge exactly as shown.

### 5.5. Conditions Required for IP Assignment to Succeed

A Pod can remain in `Pending`/`ContainerCreating` if:

- The scheduler has not selected a node due to CPU/memory/taints/affinity.
- The node is `NotReady` or kubelet/container runtime is unhealthy.
- The CNI plugin/agent is not ready or its configuration is invalid.
- The IP pool, subnet, or ENI capacity is exhausted.
- IPAM state is out of sync or an address conflict occurred.
- Overlay tunnel or routing dependencies are not ready.
- Cloud IAM permissions required to attach interfaces/addresses are missing.
- Pod sandbox creation fails due to a network setup timeout.

**Missing Pod IPs** must be investigated using Pod events, node/CNI logs, and IPAM metrics. Do not rush to modify CoreDNS if the sandbox does not yet have networking.

### 5.6. IP Address Lifecycle and Rollouts

A Pod recreated after a deployment rollout, rescheduling, or eviction is typically a **different Pod object** and may receive a **different Pod IP**. A Pod restarting a container inside it may keep its IP if the sandbox remains intact, but application contracts must not assume the IP will never change under any circumstance.

Consequences:

- **Do not hardcode Pod IPs** in long-lived client configurations.
- Use **Service/DNS or service discovery** with proper retry/backoff logic.
- Filter security using **Pod/namespace identity selectors** when supported by the CNI, instead of allowlisting volatile Pod IPs.
- Monitor **EndpointSlices and readiness** as Pods are replaced.
- Verify **session draining** for WebSocket/gRPC/long-running connections.
- If Pod IPs are written to a cache or service registry, ensure appropriate TTL/invalidation.

**`replica count = 3`** does not mean three Pods always run on three separate nodes or three availability zones. Scheduling topology, affinities, and capacity determine placement, and networking must work whether Pods land on the same node or different nodes.

## 6. Same-Node and Cross-Node Pod-to-Pod Communication

### 6.1. Communication Between Two Pods on the Same Node

Suppose:

~~~text
Node-1: 192.0.2.10
  Pod frontend: 10.244.1.12
  Pod backend:  10.244.1.13

frontend → backend TCP/8080
~~~

If CNI, routes, and NetworkPolicy allow it, frontend can connect to **10.244.1.13:8080**. Packets may traverse a bridge, veth, Linux routes, virtual switch, or eBPF dataplane depending on the plugin. Even on the same node, **the two Pods have separate network namespaces and different Pod IPs**.

Do not confuse this with containers in the same Pod:

| Scenario | Call localhost? | Call Pod IP? |
| --- | --- | --- |
| Container A → Container B in same Pod | **Yes**, if listener matches | Possible via the Pod's own IP depending on listener/route |
| Pod A → Pod B on same node | **No**, localhost belongs to Pod A | **Yes**, if route/policy allows |
| Pod A → Pod B on different node | **No** | **Yes**, via inter-node network dataplane |

### 6.2. Cross-Node Pod-to-Pod Requires Routing

~~~mermaid
flowchart LR
  subgraph N1["Node 1 — 192.0.2.10"]
    P1["Frontend Pod\n10.244.1.12"]
    D1["CNI dataplane 1"]
    P1 --> D1
  end
  subgraph N2["Node 2 — 192.0.2.11"]
    D2["CNI dataplane 2"]
    P2["Backend Pod\n10.244.2.21"]
    D2 --> P2
  end
  D1 <-->|"Routed underlay\nor overlay tunnel"| D2
~~~

Network traffic between nodes does **not** have to pass through the API server or kubelet. Those belong to management/control plane; the **data plane** is handled by the CNI/network stack according to routing and policy.

If Node 1 only knows Node 2's Node IP and has no way to forward packets to **10.244.2.21**, Pod-to-Pod connectivity will fail. The overlay or routed dataplane must provide **a path to the Pod CIDR/Pod IP** and an appropriate return path.

### 6.3. Overlay: VXLAN/Geneve and Encapsulation

In overlay mode, traffic between Pod network namespaces can be **encapsulated inside packets carrying Node IPs**:

~~~text
Inner packet:
  Source Pod IP:      10.244.1.12
  Destination Pod IP: 10.244.2.21
  Application port:   TCP/8080

Outer tunnel packet (illustrative):
  Source Node IP:      192.0.2.10
  Destination Node IP: 192.0.2.11
  Transport:           UDP tunnel port per plugin
~~~

An overlay allows underlying infrastructure to only need routes **between Node IPs**, without necessarily knowing every Pod CIDR. However:

- Encapsulation adds header overhead, which can reduce the effective MTU.
- A **VXLAN/Geneve tunnel does not inherently encrypt data for confidentiality**; an appropriate encryption mechanism such as WireGuard/IPsec/mTLS is required based on the threat model and CNI capabilities.
- Firewalls/security groups between nodes must allow the tunnel control/data ports specific to the product.
- Some IDS/IPS appliances only see **outer traffic** and cannot automatically inspect inner Pod IPs or plaintext HTTP without decryption/decapsulation capability.
- Tunnel routing can hide Pod IPs from network devices outside the nodes; logs/telemetry must be collected from the CNI/nodes to observe inner flows.

**Do not indiscriminately open all node-to-node UDP traffic** assuming CNI always uses one fixed port; verify the actual CNI version/mode and required port list for the cluster.

### 6.4. Underlay / Routed Pod Network

In routed mode, the network knows how to forward **Pod IPs / Pod CIDRs** across nodes or routers without necessarily encapsulating every packet. With some cloud-native CNIs, Pod IPs come directly from VPC subnets/secondary IPs:

- Node/cloud routing ensures Pod IPs are reachable according to the topology.
- IP allocation is constrained by subnet capacity, secondary address/ENI quotas, or cloud networking limits.
- Cloud SGs/NACLs/firewalls may apply at the node, interface, or Pod scope depending on features; do not assume every Pod automatically has its own SG.
- The Pod network may be reachable from VPC peers or on-prem if cloud routes/ACLs permit.

**Routed does not mean every Pod is exposed to the Internet**, nor does it mean NAT will never occur for egress traffic. Evaluate each destination and the full security policy chain.

### 6.5. DNS and NAT Can Obscure the Path

An application calls:

~~~text
http://backend.api.svc.cluster.local:8080
~~~

The client first queries DNS and may receive a Service IP; the dataplane then selects a backend Pod IP. With iptables/IPVS/eBPF implementations, **DNAT, connection tracking, or load-balancing rules** may be involved rather than a direct connection targeting a single static Pod IP.

When debugging:

1. Separate **DNS resolution** from **TCP/UDP reachability**.
2. Check whether **Service / EndpointSlice / backends** are ready.
3. Inspect Pod IP, Service IP, and Node IP along the actual path.
4. Check the client's egress NetworkPolicy and the backend's ingress NetworkPolicy.
5. Check DNS, Service dataplane, or cross-node routes if a direct Pod IP test behaves differently from a Service test.

### 6.6. MTU, MSS, and Packet Fragmentation

An overlay tunnel can cause a "small ping succeeds, large gRPC/HTTPS response hangs" symptom if path MTU is misconfigured. When troubleshooting, inspect:

- Pod interface MTU versus node underlay MTU.
- Tunnel overhead: VXLAN/Geneve, and IPsec/WireGuard if enabled.
- Path MTU Discovery, **ICMP Fragmentation Needed / Packet Too Big**.
- TCP MSS and retransmissions.
- QUIC/UDP packet sizes if the application uses HTTP/3 or custom UDP.
- CNI configuration, node NIC/offload settings, and cloud network MTU policies.

**Blocking all ICMP/ICMPv6 can break MTU discovery or diagnostics.** Do not treat a successful small ping as complete proof that all payload sizes and ports are permitted.

### 6.7. Inter-Node Traffic Is Not Encrypted by Default

If the CNI uses an unencrypted overlay, two Pods can have full IP connectivity while application data remains unencrypted despite riding over the overlay. Protective layers include:

- **TLS/mTLS** between services (when peer identity and encryption are required).
- CNI/host encryption when supported by the plugin.
- Cloud network encryption controls where available, though scope and guarantees must be verified.
- NetworkPolicy/SG/NSG/segmentation to minimize reachable peers.
- EDR/IDS/IPS/flow monitoring positioned at effective observation points.

Transport encryption protects content against certain forms of eavesdropping, **but it does not replace application authorization or network segmentation**.

## 7. Service, EndpointSlice, and CoreDNS: Why Applications Should Not Hardcode Pod IPs

### 7.1. Service Provides a Stable Addressing Layer

A Deployment can replace Pods during rolling updates, node failures, scaling, or evictions. A **ClusterIP Service** provides a logical name and address instead of requiring clients to track individual Pod IPs.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Suppose the Service ClusterIP is **10.96.12.34**. A client calls:

~~~text
http://orders-api.app.svc.cluster.local:80
~~~

The dataplane can forward traffic to:

~~~text
Pod backend 10.244.1.12:8080
Pod backend 10.244.2.21:8080
Pod backend 10.244.3.18:8080
~~~

The addresses and names in the example are hypothetical; a real cluster allocates Service IPs per its configuration. **A Service does not automatically create a container listener.** The process inside the Pod must listen on the matching `targetPort`, and Pod/network policies must allow the traffic.

### 7.2. EndpointSlice and Backend Readiness

Kubernetes uses the **EndpointSlice API** to represent sets of endpoints and their serving conditions for a Service, updating across the Pod lifecycle. Key points:

- **The Service selector** identifies target Pods by labels when the Service uses a selector.
- **EndpointSlices** store endpoint addresses and metadata used by the dataplane and discovery.
- **Readiness** affects whether an endpoint is selected for traffic depending on Service, controller, and dataplane behavior.
- When a Pod disappears, endpoints must update; existing connections may require timeouts or draining.
- A Service can also have no selector and have endpoints attached by a corresponding management mechanism; do not assume every EndpointSlice originates from a Deployment.

**The existence of a Service does not prove it has healthy backends.** Check the endpoint list, container listeners, readiness, and policies before concluding that "Service networking is broken."

### 7.3. kube-proxy and Alternative Dataplanes

Depending on the cluster, traffic to a ClusterIP can be handled by:

- **kube-proxy with iptables or other supported modes**.
- **IPVS** in systems configured for its lifecycle.
- **eBPF-based Service load balancing** or a dataplane that partially or completely replaces kube-proxy.
- Other platform-specific mechanisms for Windows or specialized environments.

Do not tell everyone to "inspect the iptables NAT chain" as the sole diagnostic step: a cluster with an eBPF kube-proxy replacement may not represent Service forwarding in classic iptables rules.

### 7.4. Service IPs Usually Do Not Exist on a Physical Interface

A ClusterIP is typically a **virtual IP in the data plane**, not an address held by a real Pod on `eth0`. The dataplane intercepts packets destined for the Service IP and **selects a backend endpoint** per its semantics. This explains why:

- You cannot always find the Service IP in Pod or Node interface address listings.
- **Pinging a Service ClusterIP** is usually not a reliable health check, as the Service protocol/implementation may not handle ICMP as expected.
- Proper testing should target the **TCP/UDP port and application protocol**, such as an HTTPS health endpoint with authorization when required.

### 7.5. Headless Services Have No ClusterIP

A Service declared as:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
  namespace: app
spec:
  clusterIP: None
  selector:
    app: database-peer
  ports:
    - name: db
      port: 5432
~~~

A Headless Service does not use a ClusterIP VIP; DNS/service discovery can resolve to **endpoint addresses** per controller semantics, especially with StatefulSets. However, **Pod IPs still do not become durable identities**; stable Pod/StatefulSet DNS names and underlying endpoints can still change over the lifecycle. For databases, consistency and membership must be managed by the application/protocol, not solely by headless DNS.

### 7.6. DNS Service Names and Namespace Scope

From the `app` namespace, a Pod can use the short name **orders-api** to reach a Service in the same namespace. From another namespace, a name like **orders-api.app.svc.cluster.local** may be required; the actual cluster domain suffix might not be `cluster.local`.

DNS lookup results depend on **namespace/search domains, DNS policies, and actual CoreDNS configuration**. A Pod can configure `dnsPolicy`/`dnsConfig` or `hostNetwork`, altering how resolution works.

**DNS is a service network dependency**: a default-deny egress policy missing DNS allowances can cause applications to fail hostname lookups even when direct Pod IP traffic works. Conversely, working DNS does not prove the application is permitted by network policy or TLS.

### 7.7. Do Not Use a Service as a Security Boundary

A Service selector, ClusterIP, or internal DNS name **is not a firewall**. A Pod can attempt to connect **directly to a backend Pod IP** without going through the Service name if routes and policies allow it. Therefore:

- Use **NetworkPolicy** to restrict traffic to backend Pods by source, destination, and port.
- Enforce **TLS/mTLS, workload identity, and authorization** at the service/gateway.
- If API rate limiting or WAF is required, place it at an **L7 proxy/gateway that traffic actually traverses**; direct Pod-to-Pod traffic can bypass the gateway if unrestricted.
- Do not treat namespaces and Service names as an automatic ACL.

### 7.8. LoadBalancer, NodePort, Ingress, and Gateway

External entry paths can look like:

~~~mermaid
flowchart LR
  C["External client"] --> LB["Cloud LB / NodePort\nTCP or UDP"]
  LB --> ING["Ingress / Gateway proxy\nif deployed"]
  ING --> SVC["Service / EndpointSlice"]
  SVC --> A["Pod A"]
  SVC --> B["Pod B"]
~~~

In practice, a **LoadBalancer Service can route traffic directly to Pods or nodes** depending on configuration, without always having an Ingress/Gateway in between. The diagram illustrates a case with an L7 proxy. To secure it:

1. Identify the **TLS termination point** and the client IP source after NAT/proxying.
2. Restrict **exposure** of LoadBalancer, NodePort, Ingress, and Gateway resources.
3. Do not trust `X-Forwarded-For` or `Forwarded` headers from unauthenticated clients.
4. NetworkPolicy must allow traffic arriving from the actual source identity/IP seen by the dataplane; NAT can cause the IP at the policy enforcement point to differ from expectations.
5. Backends must retain API authentication rather than relying solely on requests arriving via ingress.

**`containerPort` does not expose a service to the Internet**; external exposure occurs when there is a listener, network routes, and a Service/Ingress/LB/firewall configuration permitting it.

## 8. Pod IP, NAT, Egress, and Networks Outside the Cluster

### 8.1. Pods Reaching the Internet Usually Do Not Preserve Their Source Pod IP

For example, Pod IP **10.244.1.12** calls an external HTTPS service. The path may be:

~~~text
Pod 10.244.1.12
   |
Node / CNI egress
   | SNAT/masquerade depending on configuration
Node/Cloud NAT source IP
   |
Internet destination TCP/443
~~~

The address seen by the external server may be the **Node IP, NAT gateway public IP, or egress gateway IP**, rather than the Pod IP. In routed/VPC-native cloud networking, the Pod IP may be preserved on certain private-network paths.

To diagnose egress, distinguish:

- **Original Pod source identity/IP**.
- **IP at the NetworkPolicy enforcement point**.
- **IP after SNAT/NAT**.
- **Destination IP after DNS/service routing**.
- **IP actually observed by the external service**.

**Do not rely on a NAT gateway's public IP to distinguish individual Pods** when multiple Pods share an egress IP; logs must include workload identity, NAT translation, and timestamps.

### 8.2. NetworkPolicy Controls Pod Egress, Not Cloud IAM

If a Pod is allowed to connect over TCP/443 to a cloud service, it still needs valid **application/cloud IAM credentials** to read data. Conversely, a Pod holding overly broad IAM permissions poses a significant risk if egress network policy is overly permissive.

Defense in depth:

- NetworkPolicy blocks unnecessary destinations.
- Cloud security groups, VPC routes, private endpoints, and egress firewalls control traffic outside the cluster.
- IAM/workload identity verifies principal/resource actions.
- TLS/mTLS verifies the server or peer.
- API/DLP/audit logs detect anomalous data movement.

### 8.3. Metadata Services and Workload Credentials

On many cloud platforms, VMs/nodes provide **instance metadata or credentials** via an internal infrastructure address or endpoint; the exact mechanism varies by provider.

If a Pod can reach an unrestricted metadata/credential endpoint, a compromised workload may attempt to obtain node or service account permissions depending on existing protections. Appropriate controls include:

1. Use **workload identity** and credential scoping instead of assigning a broad node role to all Pods.
2. Configure **metadata access restrictions / IMDS controls** per cloud provider guidance.
3. Restrict Pod capabilities, host access, and egress appropriately.
4. Do not rely on a NetworkPolicy targeting a specific metadata IP as the sole control, since **host/network path exceptions and cloud mechanisms** can differ.
5. Monitor token/credential issuance and cloud IAM audit logs.

Do not hardcode a generic metadata IP for all providers or assume all CNIs apply egress policy identically to host/metadata traffic.

### 8.4. Cross-VPC Peering or On-Prem: Is the Pod IP Directly Reachable?

Suppose Kubernetes nodes are in VPC-A and an on-prem database is in another network over VPN/peering. A Pod calls the database by private IP. Traffic path:

~~~mermaid
flowchart LR
  P["Pod IP\n10.244.1.12"] --> CNI["CNI/Node dataplane"]
  CNI --> N["VPC routes / Egress NAT\nif any"]
  N --> H["VPC Peering / VPN / Transit"]
  H --> DB["On-prem database"]
~~~

In overlay mode, on-prem networks may **only need routes to the node/NAT IP** because the Pod source is SNATed, or they may need Pod CIDR routes if the design preserves source IPs. In VPC-native mode, Pod IPs may belong to a VPC subnet and be routed under cloud network conditions.

Mandatory checks:

- Is the **source IP at the database/firewall** the Pod IP, node IP, or NAT IP?
- Are the forward route from Pod to destination and the **return route** correct?
- Do NetworkPolicy, SG/NSG, and transit firewalls allow the exact source, destination, and port?
- Do Pod/Service CIDRs **overlap** with on-prem or peered networks?
- Are TLS certificate/SAN/mTLS identity and database authorization configured properly?
- Does IPv6 have equivalent paths and policies?

**ClusterIP Service IPs are not necessarily directly routable from on-prem.** Exposing a service to external networks requires a supported solution such as a private ingress/LB, Gateway, or service attachment per architecture, rather than simply adding a route to the Service CIDR.

### 8.5. Egress Gateways, DNS Filtering, and Preventing Unauthorized Data Exfiltration

Some architectures route outbound traffic through an **egress gateway/firewall**. This helps centralize TLS policy, logging, destination allowlists, and network segmentation, but:

- Traffic must actually be **routed/proxied through the gateway** per CNI/service mesh design.
- If a Pod has an alternate direct NAT/Internet path, the egress gateway can be bypassed.
- DNS filtering only sees queries passing through managed resolvers; DoH/DoT can alter visibility.
- Policies based on SaaS destination IPs can be brittle if addresses change frequently.
- Endpoints for cloud private services or internal metadata may follow specialized paths.

**Standard NetworkPolicy typically describes L3/L4 peers and ports**, and does not natively maintain a DNS-tracked FQDN allowlist; FQDN egress policy is an extension feature of certain CNIs/gateways and must be verified.

## 9. Exceptions and Advanced Modes: hostNetwork, Dual-Stack, and Multiple Interfaces

### 9.1. hostNetwork — Pod Uses the Node's Network

A Pod declaring:

~~~yaml
spec:
  hostNetwork: true
~~~

Typically uses **the host/node network namespace** instead of an isolated Pod network namespace. Consequences:

- The Pod can see the node's interfaces and routes, and its reported Pod IP may be the Node IP.
- **Host ports** and Pod processes can conflict with other processes listening on the same address/port on the node.
- Network isolation between that Pod and the host is lower than for a standard Pod.
- NetworkPolicy behavior with `hostNetwork` often **varies by CNI**; do not assume a standard NetworkPolicy isolates a `hostNetwork` Pod the same way as a Pod with its own interface.
- DNS resolution may also require specific configuration such as an appropriate `dnsPolicy` for cluster DNS.

**`hostNetwork` is not a default "fix for CNI issues."** It expands a Pod's network access and is generally reserved for network/system components with explicit justification, controlled via admission/RBAC, Pod Security Standards, and node firewalls.

### 9.2. HostPort and NodePort Are Not the Same as Pod IP

**`hostPort`** is a container port field mapping a port on the node to the Pod, depending on runtime/CNI and scheduling support; broad use can cause **port collisions between Pods on the same node** or increase host exposure. **`NodePort`** is a Service type exposing a port on node addresses depending on the implementation.

Key differences:

| Attribute | hostPort | NodePort Service |
| --- | --- | --- |
| Configuration level | Pod/container | Service |
| Exposure unit | Node port mapping tied to Pod | Node port forwarding to Service backends |
| Risks | Port collisions, host exposure, scheduling constraints | Opens ingress on multiple nodes/addresses depending on config |
| Is it a Pod address? | No | No |

Do not use `hostPort`/`hostNetwork` in place of Service/Ingress/Gateway when the goal is simply to expose a standard HTTP API and safer options exist.

### 9.3. Dual-Stack and Pod IPs

An IPv4/IPv6 dual-stack cluster can assign a Pod **one IPv4 and one IPv6** address on the primary network. Depending on configuration, a Service can have one or two IP families.

~~~yaml
# Example status of a dual-stack Pod.
status:
  podIP: 10.244.1.12
  podIPs:
    - ip: 10.244.1.12
    - ip: "fd00:10:244::12"
~~~

This does not contradict **the model of one Pod as one network endpoint**: it is simply one endpoint with multiple address families. Check:

- CNI/IPAM and IPv4/IPv6 Node/Pod CIDRs.
- Service `ipFamilies`/`ipFamilyPolicy` per capabilities and design.
- DNS **A and AAAA** records.
- NetworkPolicy **`ipBlock`** and IPv6 firewalls when using CIDR filtering.
- Application IPv4/IPv6 binding and hostname resolution.
- External/egress routing and paths that could bypass policy for one address family.

Do not assume every Kubernetes cluster supports dual-stack merely because the node OS has IPv6 enabled.

### 9.4. Multiple Network Interfaces (Multus/SR-IOV or Equivalent Plugins)

Specialized workloads may attach a **secondary interface/network** for storage, telecom/NFV, high-performance networking, or traffic segmentation:

~~~text
Pod network namespace:
  lo
  eth0 -> Default Pod network IP
  net1 -> Secondary network IP
  net2 -> Another attached network (if supported)
~~~

Consequences:

- Multiple IPs inside **the same Pod network namespace**, breaking an overly literal reading of "one Pod has strictly one address."
- Standard Kubernetes **NetworkPolicy may only be enforced by the primary CNI/implementation on certain interfaces**; secondary networks require their own protection mechanisms per plugin.
- Routing and policy routing with multiple gateways and return paths must be managed carefully.
- Do not allow Pods to arbitrarily attach to management or data-plane networks without approval.
- Cloud/host firewalls, NIC/SR-IOV VF permissions, device plugins, and RBAC/admission all help define the boundary.

**Do not assume a secondary interface is protected by policies applied to `eth0`.** Measure and test against the actual interface and CNI deployment.

### 9.5. Windows Containers and CNI/Platform Differences

Kubernetes can run Windows nodes/Pods where supported by version and environment. Mechanisms such as Windows HNS, overlays, and network policy semantics can differ from Linux veth/iptables. The Linux examples using `iproute2`, network namespaces, or `iptables` in this lesson **do not apply verbatim to Windows Pods**.

In Windows environments:

- Verify which modes the CNI and Windows network dataplane support.
- Use Windows-appropriate tools to inspect IPs, routes, and network endpoints.
- Verify NetworkPolicy feature coverage, `hostNetwork`-like behavior, and DNS.
- Do not run Linux commands inside a Windows container and conclude Pod networking is broken.

### 9.6. Pod IP and Multi-Cluster Networking

Two independent clusters can both use the Pod CIDR **10.244.0.0/16**, because Pod IP uniqueness is typically **scoped to a cluster/network domain**, not automatically enterprise-wide. When connecting two clusters via peering, VPN, or multi-cluster service mesh, CIDR overlap can cause:

- Ambiguous routes and IP collisions.
- DNS service name conflicts.
- Difficulty establishing direct Pod-to-Pod connectivity.
- NAT/service gateway translation making source attribution harder.
- The need for dedicated global service identity and discovery design.

Choose **multi-cluster Service/Gateway, service mesh federation, non-overlapping IPAM, translation, or endpoint exposure** based on supported technology. **Do not assume two Pods in different clusters can communicate automatically just because both have Pod IPs.**

## 10. NetworkPolicy: From Pods with IPs to Pods with Restricted Connectivity

### 10.1. Why Pod IPs Alone Are Not Enough Protection

In a cluster without Pod-level network isolation policies, Pods **can generally attempt to communicate with one another** over the cluster network if CNI/routing and other controls do not prevent it. While this connectivity is convenient for microservices, it also means:

- A compromised application Pod can try to connect to other **Pods/backends**.
- Two namespaces do not provide network isolation by default simply because they have different names.
- Pod/Service addresses may be discoverable via DNS or the Kubernetes API depending on permissions.
- An administrative service "hidden" behind an internal Service name is not unreachable via its Pod IP.
- Enabling HTTPS ingress at the edge alone does not prevent **east–west direct Pod access** inside the cluster.

**Kubernetes NetworkPolicy** is a resource declaring **L3/L4 network isolation** intent for selected Pods within a namespace. Enforcement must be supported by the **CNI/network policy implementation**. Having NetworkPolicy objects without a CNI that enforces them does not mean the system is isolated.

### 10.2. Which Dimensions Does NetworkPolicy Affect?

Each policy specifies:

- **`podSelector`:** selects **target Pods of the policy within the NetworkPolicy's own namespace**.
- **`policyTypes`:** the `Ingress` and/or `Egress` directions governed by the policy.
- **`ingress`:** allowed sources and ports **entering the selected Pods**.
- **`egress`:** allowed destinations and ports **leaving the selected Pods**.

For example, an API Pod can be **ingress-isolated** without being **egress-isolated**. In that case, ingress to the API must match an allow rule, while egress follows its existing state/other policies and is not automatically blocked merely by having an ingress policy.

### 10.3. Policies Are Additive Allowlists, Without Arbitrary Explicit Deny

In standard Kubernetes **NetworkPolicy**:

1. If a Pod is not selected by any policy isolating **ingress**, ingress is generally **not restricted by standard NetworkPolicy**.
2. If a Pod is selected by a policy with type **Ingress**, ingress is allowed only according to **the union of ingress rules** across all policies selecting that Pod.
3. The same applies to **Egress** when a Pod is selected by at least one policy isolating egress.
4. A Pod-to-Pod flow requires **the source Pod's egress** and **the destination Pod's ingress** to both allow it when those directions are isolated, in addition to other controls.
5. Standard NetworkPolicy typically only contains **allow rules**; adding a broad allow policy can reopen traffic that operators assumed was "denied" by another policy.

~~~mermaid
flowchart LR
  F["Frontend Pod\nnamespace web"] --> E["Source egress policy\nallow TCP/8080"]
  E --> C["CNI routing/dataplane"]
  C --> I["Destination ingress policy\nallow frontend Pods"]
  I --> B["Backend Pod\nnamespace app"]
  X["Unknown Pod"] -. "Does not match ingress allow" .-> I
~~~

The diagram illustrates policy targeting **the actual Pod endpoints**. Neither Service DNS, namespace name, nor Pod IP inherently grants a network permission. If a CNI implementation offers policy extensions, its extended semantics must be reviewed separately.

### 10.4. Namespaces Are Not Firewalls by Default

Namespaces organize Kubernetes objects, quotas, RBAC, and the scoping of many resources. However:

~~~text
namespace web:
  Pod frontend 10.244.1.10

namespace app:
  Pod backend  10.244.2.10

Without enforced NetworkPolicy or other controls:
  web/frontend -> app/backend may be reachable by Pod IP.
~~~

**Creating `Prod` and `Dev` namespaces does not automatically block TCP between them.** To enforce segmentation by namespace, deploy NetworkPolicy or CNI/security controls with appropriate mechanisms, then test from the actual namespaces.

### 10.5. Default-Deny Ingress

The policy below **selects all Pods in namespace `app`** and establishes ingress isolation without declaring any allowed sources:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

**Critical condition:** the active CNI must support and enforce NetworkPolicy. Once applied and active, Pods in `app` will **receive no ingress permitted by NetworkPolicy** unless **another policy adds an ingress allow rule**. Traffic from one Pod to another in the same namespace is not automatically allowed just for sharing a namespace.

There is no need to add an empty ingress rule to "deny"; leaving `ingress` omitted creates an empty allowlist for the `Ingress` direction under this policy's semantics.

### 10.6. Default-Deny Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: app
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

This policy isolates egress for all Pods in namespace `app`, except outbound flows allowed by other policies. It can cause applications to **lose DNS, fail API calls, fail to fetch secrets/configs over the network, or lose reachability to observability collectors**.

**During production rollouts, apply the policy after preparing necessary allowlists and a recovery path.** Avoid abruptly applying default-deny to system namespaces without prior assessment, as DNS, CNI, or controllers may break if their required paths are blocked.

### 10.7. Default-Deny Ingress + Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Default policies can be applied via platform/security GitOps to **application namespaces** once the CNI is verified. However, **corresponding allowlists must be designed at the same time**; otherwise Pod readiness, service discovery, and production traffic can be disrupted.

### 10.8. Allow Ingress from Selected Frontend

Suppose:

- Namespace **web** has label **access-tier: frontend**.
- Frontend Pods have label **app: storefront**.
- Namespace **app** contains backend Pods with label **app: orders-api**.
- Backend listens on TCP/8080.

Policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-tier: frontend
          podSelector:
            matchLabels:
              app: storefront
      ports:
        - protocol: TCP
          port: 8080
~~~

A single item in the **`from`** list containing both `namespaceSelector` and `podSelector` means **both must be satisfied simultaneously**: Pods with `app=storefront` **inside namespaces with `access-tier=frontend`**. It does **not** mean `namespaceSelector` OR `podSelector`.

**Do not grant untrusted groups permission to arbitrarily label namespaces or Pods used in privileged selectors.** RBAC/admission policies and label ownership are part of protecting NetworkPolicy.

### 10.9. YAML Structure Mistake That Turns AND into OR

Compare the two snippets:

~~~yaml
# MATCHES INTENT: Pod app=storefront INSIDE namespace with access-tier=frontend
from:
  - namespaceSelector:
      matchLabels:
        access-tier: frontend
    podSelector:
      matchLabels:
        app: storefront
~~~

~~~yaml
# DIFFERENT: Two items in from => OR.
# 1) ANY Pod in the frontend namespace, OR
# 2) Pod app=storefront in the SAME namespace as the NetworkPolicy.
from:
  - namespaceSelector:
      matchLabels:
        access-tier: frontend
  - podSelector:
      matchLabels:
        app: storefront
~~~

Simply changing **indentation / list-item hyphens** turns the policy into something **far broader than intended**. This is why YAML review must be paired with negative tests, rather than only checking that a manifest applies cleanly.

### 10.10. Allow Egress from Frontend to Backend

Suppose an **egress** NetworkPolicy resides in namespace `web`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-to-orders
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: storefront
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: app
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
~~~

In many modern Kubernetes versions, the namespace label **`kubernetes.io/metadata.name`** is automatically managed. Before relying on it as a selector, **verify that the label actually exists and is supported by the CNI** in your cluster. You can substitute a **governed namespace label** if appropriate.

This policy allows **egress from storefront** to selected `orders-api` Pods in namespace `app` on TCP/8080. If the backend is under ingress isolation, **the backend's ingress policy must also permit** the corresponding source. If frontend uses **Service port 80 → targetPort 8080**, NetworkPolicy should be designed and tested against **the actual packet path after Service translation**; NAT handling and evaluation order can differ by CNI.

### 10.11. Controlled DNS Allow

When a namespace has default-deny egress, Pods still need DNS. Example allowing DNS to CoreDNS Pods with matching labels:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns-egress
  namespace: app
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Portability warning:** CoreDNS labels, namespace, NodeLocal DNSCache, DNS proxy/redirects, and the CNI policy enforcement point **are not identical across all clusters**. Verify actual DNS Pods/endpoints, node-local DNS addresses, and real behavior. A syntactically valid YAML policy selecting the wrong DNS endpoints can cause every app to time out on name lookups.

Opening only **DNS TCP/UDP 53** is a common example and is insufficient if applications intentionally use DNS over TLS/HTTPS; that case requires its own security architecture. Do not open TCP/443 egress to the entire Internet merely to "fix DNS errors" before identifying the required destination.

### 10.12. ipBlock CIDR and Limitations

NetworkPolicy can use **`ipBlock`** for ranges, including **`except`**, structured as:

~~~yaml
# Illustrates part of an Egress rule, not a complete policy.
egress:
  - to:
      - ipBlock:
          cidr: 198.51.100.0/24
          except:
            - 198.51.100.128/25
    ports:
      - protocol: TCP
        port: 443
~~~

The CIDR above belongs to the documentation TEST-NET range. For real traffic, explicitly specify permitted egress destinations. `ipBlock` is generally suitable for **external/static IP ranges**, but should not be relied upon to represent **dynamic Pod identities**; use `podSelector`/`namespaceSelector` where appropriate.

In particular, **whether NAT occurs before or after NetworkPolicy enforcement** is not uniformly guaranteed by the standard Kubernetes API across all CNIs and cloud services. With NodePort/LoadBalancer/Service and egress SNAT, the packet address at the enforcement point may differ from what you expect. **Test actual traffic with your active CNI** before signing off on an `ipBlock` allow/deny on a path.

### 10.13. NetworkPolicy Is Not an L7 Firewall

Standard NetworkPolicy typically expresses **Pod/namespace/IP peers and protocol/port**, and does not natively understand:

- HTTP paths, JWT claims, URL hosts, gRPC methods, SQL queries, GraphQL operations.
- User identity, OAuth scopes, or service business permissions.
- DNS-tracked FQDN wildcard egress as a standard API feature.
- TLS certificate validation or mTLS identity.
- Uniform default-deny constraints over **host/node network traffic** across all CNIs.

Some CNIs provide **extended network policies (L7, FQDN, host, global/cluster policies)**; those are product-specific features and must be studied using the documentation for the actual plugin and version. Do not attribute these extension capabilities to standard NetworkPolicy objects everywhere.

### 10.14. State Table When Multiple Policies Select the Same Pod

| Policies Selecting Backend Pod | Ingress State | Meaning |
| --- | --- | --- |
| No Ingress NetworkPolicy selects Pod | Not ingress-isolated by standard NetworkPolicy | Traffic can reach Pod if other layers permit |
| One default-deny ingress | Ingress-isolated, empty allowlist | No ingress allowed by standard policy |
| Default-deny + allow storefront TCP/8080 | Ingress-isolated, allows storefront 8080 | Union semantics; old deny does not "override" allow |
| Add allow-all TCP/8080 from any source | Ingress-isolated but broadened | A broad allow rule can defeat least privilege |
| Ingress allow valid, source egress default-deny lacks allow | Path still blocked | Must check **both directions** |

**There is no "last policy wins" based on YAML apply order** in the standard additive NetworkPolicy model. Allow rules combine via union; one overly broad policy can undo the isolation of an entire namespace.

## 11. Security Boundaries You Must Understand Outside NetworkPolicy

### 11.1. Loopback and Containers in the Same Pod

NetworkPolicy operates on **the Pod as the unit**; it does not isolate HTTP calls between two containers **sharing localhost / the network namespace**. If a log-collector sidecar can call an admin API bound only to `127.0.0.1` in the main container, NetworkPolicy does not create a separate ACL between those two containers.

Controls:

- Only place containers with an **approved trust relationship** inside the same Pod.
- Enforce application authentication/authorization even on sensitive localhost APIs where needed.
- Restrict Linux capabilities, `runAsNonRoot`, seccomp, filesystem permissions, and container runtime privileges.
- Do not grant untrusted users permission to attach ephemeral debug containers to sensitive Pods.
- Audit sidecar injection/upgrades and components permitted to read Pod traffic.

### 11.2. hostNetwork and Node-Level Traffic

Traffic between a Pod and **the node itself**, as well as Pods using **`hostNetwork`**, has cases not governed by standard Kubernetes NetworkPolicy in the same way as Pod-to-Pod traffic. A CNI may support **host policies** or separate node firewall rules; verify specifically.

Specifically:

- A privileged/`hostNetwork` Pod may access host services on node loopback/interfaces.
- Kubelet, API server, and control-plane services have specialized network paths requiring protection via RBAC, node firewalls, admission, and cloud SGs.
- Pod Security Admission/Standards can help restrict `hostNetwork`/privileged capabilities by profile, but namespace enforcement and exceptions must be verified.
- Do not build a security boundary solely on a namespace NetworkPolicy while the node/host network plane remains open.

### 11.3. Pod Labels Are Not Secret Identities

NetworkPolicy selects Pods using **labels**. Labels are organizational metadata; they carry **no cryptographic signature** proving a workload is trusted. If a principal has permission to modify labels or create Pods with privileged labels, it can make a workload **match an authorized selector**.

Therefore:

- Restrict permissions to **create/patch Pod/Deployment/Namespace labels** for untrusted groups.
- Use admission policies to govern **privileged labels / namespace tenancy**.
- Combine NetworkPolicy with **mTLS workload identity and API permissions**.
- Monitor label and selector changes alongside network policy drift.

**Relying on source Pod labels is only one part of network segmentation**; it does not replace L7 workload authentication.

### 11.4. Node Firewalls, VPC Routes, and Cross-Cluster Paths

Even if NetworkPolicy blocks a Pod→Pod flow at the CNI layer, another Pod may communicate via:

- NodePort/LoadBalancer/Ingress exposed outside the cluster.
- A `hostNetwork` agent/service or host process.
- Private cloud VPC peering/VPN targeting Pod IPs or Node IPs.
- An external proxy/gateway routing to another backend.
- Secondary interfaces outside the policy scope.

These paths must be **inventoried and blocked via route analysis, SG/NSG, firewalls, and gateway policies** when unauthorized. NetworkPolicy does not automatically isolate the entire underlying network infrastructure.

### 11.5. NetworkPolicy with DNS/FQDN and Data Exfiltration

If Pod egress is only blocked on TCP/5432 to an external database but still allowed on **all TCP/443 to the Internet**, an adversary inside the Pod can attempt to exfiltrate data over HTTPS to another endpoint (if remaining layers permit).

Defenses:

- Restrict egress to **approved destinations, services, and ports**.
- Use gateways, firewalls, or FQDN policy extensions when appropriate, while evaluating DNS TTL, IP rotation, encrypted DNS, and proxy bypass.
- Use IAM, DLP, and application-level monitoring to govern data and permissions.
- Do not turn default-deny into allow-all TCP/443 simply because one dependency is hard to trace.
- Monitor **DNS queries, egress flows, workload identities, and service request logs** for investigation.

### 11.6. TLS and NetworkPolicy Serve Different Goals

| Control | Protection Goal | Does Not Guarantee |
| --- | --- | --- |
| **NetworkPolicy** | Restricts Pod peers/ports at CNI-supported enforcement points | Encryption, user identity, L7 authorization |
| **TLS/mTLS** | Encrypts and authenticates TLS peers per cert/policy | That the Pod only talks to an approved IP/port list |
| **Service mesh authorization** | Workload identity / L7 or product-specific policy | All traffic if mesh bypass exists |
| **Kubernetes RBAC** | Permissions to call the Kubernetes API | Application TCP network traffic by default |
| **Pod Security / admission** | Reduces container/host/network capabilities | Network reachability isolation between Pods without policy |
| **Cloud firewall/SG** | Controls network paths at VPC/node/interface | User business authorization |
| **WAF/API gateway** | HTTP request policy, throttling, validation | Blocking direct Pod IP bypass outside the gateway if unrestricted |

The layers complement one another. **One IP per Pod** provides network addressing, not an automated identity verification or complete least-privilege mechanism.

## 12. Hands-On Lab: Two Containers Sharing an IP, Two Pods with Different IPs

### 12.1. Objectives and Safety Conditions

Goal is to verify four behaviors:

1. Two containers in the same Pod share one **Pod IP and localhost**.
2. Two different Pods have **different network namespaces / Pod IPs**, even when scheduled on the same node.
3. **Service DNS/ClusterIP** routes to the backend Pod without requiring clients to hardcode the Pod IP.
4. **NetworkPolicy ingress** can block one source Pod while allowing another source Pod to the same destination/port, whereas localhost inside a Pod is not separated by that policy.

Prerequisites:

- An **authorized Kubernetes lab/sandbox**, where a namespace can be created/deleted per procedure.
- Kubernetes API credentials scoped only to necessary permissions within the lab namespace.
- **A CNI that supports and enforces Kubernetes NetworkPolicy**, if verifying the deny step.
- Approved and available container images; examples use public images for illustration, while production should pin digests and scan per policy.
- Do not deploy into `kube-system` or production; do not enable default-deny in production for an exercise.

### 12.2. Manifest Creating Namespace, Two-Container Pod, Service, and Test Clients

The following resources are strictly for lab use. Do not run them without verifying image sources, admission policies, and permitted namespaces.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: podnet-lab
  labels:
    training: pod-network
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-ip-demo
  namespace: podnet-lab
  labels:
    app: demo
spec:
  containers:
    - name: app
      image: python:3.12-alpine
      command:
        - python
        - -u
        - -m
        - http.server
        - "8080"
        - --bind
        - 0.0.0.0
      ports:
        - containerPort: 8080
          name: http
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
    - name: probe
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Service
metadata:
  name: shared-ip-demo
  namespace: podnet-lab
spec:
  type: ClusterIP
  selector:
    app: demo
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: external-client
  namespace: podnet-lab
  labels:
    role: client
spec:
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-client
  namespace: podnet-lab
  labels:
    role: untrusted
spec:
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
~~~

**Not a production manifest:** lacks resource requests/limits, readiness/startup probes, image digests, namespace quotas, restricted image registries, centralized logging, or cleanup orchestration. Some admission policies may block these images/manifests; follow your lab cluster policies rather than disabling admission to run an example.

### 12.3. Inspect Assigned Addresses and Namespaces

After saving the manifest in a **lab environment** and deploying within granted permissions, inspect:

~~~bash
kubectl get pods -n podnet-lab -o wide
kubectl get pod shared-ip-demo -n podnet-lab -o yaml
kubectl get svc shared-ip-demo -n podnet-lab -o wide
kubectl get endpointslices -n podnet-lab \
  -l kubernetes.io/service-name=shared-ip-demo
~~~

Expected observations:

- **`shared-ip-demo`** is **one Pod**, even though it contains two containers (`app` and `probe`).
- The Pod has **one primary Pod IP** in an IPv4-only cluster, or a list of IPs per supported family.
- **`external-client`** and **`untrusted-client`** are two independent Pods, typically with distinct IPs.
- Service **`shared-ip-demo`** has a **ClusterIP** distinct from the Pod IP; the EndpointSlice points to the matching backend Pod.

Two Pods do not necessarily land on two separate nodes. If you need to test cross-node paths, obtain separate **scheduling permissions and topology** approval; do not add node affinities/taints or drain nodes in production.

### 12.4. Test Localhost Inside the Same Pod

From the `probe` container, call the `app` server over localhost:

~~~bash
kubectl exec -n podnet-lab shared-ip-demo -c probe -- \
  wget -qO- http://127.0.0.1:8080/
~~~

Expected: an HTTP response from **`python.http.server`** in the `app` container. Even though the client runs in the **separate `probe` container**, no Service or traffic leaving the Pod network is needed.

If the command fails:

- Check that the Pod is `Running` and the `app` container is `Ready`/running.
- Check `app` logs: did it bind `0.0.0.0:8080` successfully?
- Verify the image/test tooling includes `wget`.
- If strict/read-only admission policies apply, check whether the container exited.

NetworkPolicy **should not be relied upon to isolate localhost communication between containers in the same Pod**.

### 12.5. Test from Another Pod via Service DNS

~~~bash
kubectl exec -n podnet-lab external-client -- \
  wget -qO- http://shared-ip-demo:80/
~~~

Expected: if no ingress/egress isolation or restricting policy is present yet, the request succeeds; DNS resolves the Service and the data plane forwards to the backend Pod.

Another test can call the **Pod IP directly** if known from `kubectl` output and permitted in the lab. If direct Pod IP succeeds while Service DNS fails, triage DNS, Service, EndpointSlice, and NAT. If Service DNS returns the right IP but TCP times out, inspect the network path, listener, and NetworkPolicy rather than immediately assuming DNS is broken.

### 12.6. Apply NetworkPolicy So Only external-client Can Reach demo

**Apply only in namespace `podnet-lab`** after the baseline test:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: limit-demo-ingress
  namespace: podnet-lab
spec:
  podSelector:
    matchLabels:
      app: demo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: client
      ports:
        - protocol: TCP
          port: 8080
~~~

The policy selects **`shared-ip-demo`** (`app=demo`) and allows ingress only from Pods with **`role=client`** in **the same namespace `podnet-lab`** to TCP/8080. Because `external-client` has `role=client` while `untrusted-client` has `role=untrusted`, expected outcomes are:

| Source | Destination | Result if CNI Policy Enforces |
| --- | --- | --- |
| `probe` container inside `shared-ip-demo` | 127.0.0.1:8080 | **Allow**, because it shares the Pod network namespace |
| `external-client` | `shared-ip-demo` Pod TCP/8080 | **Allow**, if client egress is not blocked |
| `external-client` | `shared-ip-demo` Service TCP/80 | **Allow**, after Service translation per CNI |
| `untrusted-client` | `shared-ip-demo` Pod TCP/8080 | **Deny** due to ingress isolation |
| `untrusted-client` | `shared-ip-demo` Service TCP/80 | **Deny** due to ingress isolation when traffic targets backend |

To verify the deny case, run a request from `untrusted-client`:

~~~bash
kubectl exec -n podnet-lab untrusted-client -- \
  wget -T 3 -qO- http://shared-ip-demo:80/
~~~

**Failure symptoms** may be a timeout, connection refused, a proxy response, or another result depending on the CNI/proxy; do not expect every network deny to manifest as a specific HTTP status code. If `untrusted-client` can still connect, investigate **CNI policy enforcement, policy selectors, labels, dataplane/NAT, and other allow policies**, rather than immediately assuming the YAML is wrong.

### 12.7. Testing Default-Deny Egress Must Preserve DNS

An advanced step in the sandbox is adding **egress default-deny** to the client Pods, then adding allow egress for DNS and the demo backend per Section 10. When egress default-deny is enabled without DNS permitted, the client may **fail to resolve the Service name**. If direct TCP/8080 to a Pod IP is still allowed by a policy, that contrast helps separate DNS from the data path.

Practical notes:

1. The DNS endpoint may be the **CoreDNS Service IP** or **NodeLocal DNSCache**.
2. The CNI may evaluate policies before or after Service DNAT depending on implementation.
3. A Pod running with a **custom `dnsPolicy`** may not use cluster DNS.
4. Do not open egress to the entire Internet to fix a DNS test before knowing the exact target.

### 12.8. Controlled Lab Cleanup

After completion, learners may delete **only the resources they created in namespace `podnet-lab`**, subject to lab permissions and policies. Before deleting the namespace, verify it is not shared with a class or other systems.

**Do not delete namespaces/resources in production or shared clusters that you do not own.** The goal of the lesson is the record of test results, not destroying other users' resources.

### 12.9. Comprehensive Test Matrix

| ID | Test | Expected | Evidence Type |
| --- | --- | --- | --- |
| P01 | Two containers in the same Pod | Share primary Pod IP | Pod status, network namespace/localhost |
| P02 | Probe calls app via localhost | HTTP 200 or expected response | Container request/log |
| P03 | Two different Pods on same node | Different IPs | `kubectl get pods -o wide` |
| P04 | Two Pods on different nodes (if lab allows) | Different Pod IPs, routing works | Node mapping, CNI path |
| P05 | Pod calls Service DNS | DNS resolves name, request reaches backend | CoreDNS/EndpointSlice/request |
| P06 | Pod calls backend Pod IP directly | Outcome matches policy | TCP/HTTP connectivity |
| P07 | Untrusted Pod to backend after ingress policy | Deny | NetworkPolicy/logs and negative test |
| P08 | Trusted Pod to backend after ingress policy | Allow | Positive TCP/HTTP test |
| P09 | Containers in same Pod after policy | Localhost is not separated by NetworkPolicy | Localhost test |
| P10 | App binds only 127.0.0.1 | Other Pods cannot connect via Pod IP | Listener binding evidence |
| P11 | App binds 0.0.0.0 | Reachable via Pod IP if policy allows | Listener/route/flow |
| P12 | Egress default-deny missing DNS | Service name fails to resolve | DNS query timeout/log |
| P13 | Egress DNS properly allowed | DNS recovers | Resolver logs, successful lookup |
| P14 | Backend Pod recreated | Pod IP may change; Service keeps working by name | EndpointSlice, client behavior |
| P15 | Pod network IP pool exhausted (simulated) | Sandbox CNI setup fails | Pod events/CNI/IPAM metrics |
| P16 | Overlay MTU mismatch (simulated data) | Small packets OK, large traffic fails | TCP retransmissions/PMTU |
| P17 | CNI does not enforce policy | Deny test fails even though YAML exists | CNI feature verification |
| P18 | HostNetwork Pod (simulation only) | Uses host network, different behavior | Config/node interface identity |
| P19 | Dual-stack Pod | Two Pod IP families if cluster supports | `podIPs`/DNS A/AAAA |
| P20 | External path via NAT | Peer sees egress IP different from Pod IP | NAT/cloud flow logs |
| P21 | Service IP ping fails while HTTP succeeds | Do not treat ICMP as Service health check | HTTP request/Service endpoints |
| P22 | Different AND/OR YAML selectors | Allowed peers match design | YAML review + negative tests |
| P23 | Secondary network interface | Policy coverage must be verified separately | Interface/CNI-specific evidence |
| P24 | Cross-cluster Pod IP overlap | Does not automatically connect clusters | IPAM/routing/service gateway review |

**P15–P24** are primarily analytical simulations or require a dedicated sandbox; do not attempt to exhaust IP pools, break CNI, alter MTU, or enable `hostNetwork` on a cluster serving users.

## 13. Pod Network Threat Modeling

### 13.1. What Assets Are Being Protected?

In a Kubernetes cluster running workloads with sensitive data or privileges, assets include:

- **Pod/workload identity**: ServiceAccounts, mTLS certificates, projected tokens.
- **Application data**: HTTP/gRPC payloads, database traffic, service secrets.
- **Kubernetes control plane**: API server, admission/RBAC, controllers, etcd, and credential paths.
- **Node networking**: kubelet, host network services, CNI agents, host firewalls, routes.
- **Networking control state**: NetworkPolicy, Service/EndpointSlice, ingress/gateway routes, IPAM pools, and CNI configuration.
- **Cloud infrastructure**: VPC subnets, ENIs, security groups, NAT/egress gateways, peering/VPN.
- **Observability**: CNI flow logs, DNS, network policy decisions, app audit, and cloud audit.

A Pod IP is mutable routing information; do not treat a **Pod IP** as a secret credential or high-privilege identity. Network defense must focus on **who controls routes, selectors, and identity**, not just the fact that an address was assigned.

### 13.2. Risk Matrix

| ID | Scenario | Triggering Condition | Potential Impact | Controls |
| --- | --- | --- | --- | --- |
| KPN-01 | Pod A calls Pod B unintentionally | No enforced NetworkPolicy or overly broad allow | Lateral movement when app is weak | Default-deny + allowlist + auth |
| KPN-02 | Dev Pod calls Production Pod | Namespace mistaken for a firewall | Breaks environment isolation | Namespace selectors, trust tiers, separate clusters if needed |
| KPN-03 | Container in same Pod calls local admin port | Shared localhost/network namespace | Crosses assumed container boundary | Separate Pods by trust level, app auth, runtime hardening |
| KPN-04 | CNI does not enforce policy | CNI lacks support / agent broken / missing config | Deny manifests have no effect | CNI verification, negative connectivity tests |
| KPN-05 | Namespace/Pod labels spoofed | Principal has permission to patch/create labels | Unauthorized workload matches allow selector | RBAC/admission + workload identity |
| KPN-06 | Privileged `hostNetwork` workload | Pod uses host network / high capabilities | Access to host ports/services | Pod Security, RBAC, node firewall, IAM |
| KPN-07 | Pod obtains node/cloud credentials | Metadata/credential endpoint unprotected | Cloud permissions abused | Workload identity, metadata controls, egress/host policies |
| KPN-08 | Egress HTTPS open to all Internet | Overly broad rule, compromised workload | Data exfiltration | Egress gateway/FQDN capability/identity/DLP |
| KPN-09 | Secondary network bypasses policy | Policy enforced only on primary interface | Direct path to sensitive network | Per-interface CNI/network ACL tests |
| KPN-10 | Direct Pod IP bypasses API gateway | Pods have route to backend bypassing gateway | Skips WAF/rate-limit/auth if backend is weak | NetworkPolicy, backend auth, gateway-only exposure |
| KPN-11 | Service selector modified | Principal alters labels/Service | Routes traffic to wrong Pod | Admission/RBAC, workload certs, audit |
| KPN-12 | DNS service name confusion | Private DNS, wrong namespace/search domain | Calls wrong service or loses availability | FQDN verification, strict TLS SAN, DNS audit |
| KPN-13 | Pod IP address exhaustion | Pool/subnet/cloud quota depleted | Pods cannot initialize network, outage | IPAM forecasting, quotas, subnet planning |
| KPN-14 | Overlapping Pod CIDRs across clusters | Clusters connected without planning | Route collisions or NAT ambiguity | IPAM, service gateway, routing review |
| KPN-15 | Unencrypted overlay traffic | Assuming VXLAN provides encryption | Risk of eavesdropping in transit | TLS/mTLS, CNI encryption, host trust |
| KPN-16 | Broad node tunnel ports opened | Allowing all node-to-node UDP/TCP for CNI | Expands node attack surface | Restrict to exact ports/peers required by CNI |
| KPN-17 | NAT before/after policy causes IP mismatch | `ipBlock` rule based on wrong source/dest | False allow/deny on Service/LB paths | Test CNI dataplane, observe post/pre-NAT |
| KPN-18 | IPv6 bypasses IPv4 rules | Dual-stack without IPv6 policy/firewall review | Unintended connectivity path | Dual-stack policy/AAAA/egress tests |
| KPN-19 | NodeLocal DNSCache exception | DNS traverses different node/local path | DNS outage or visibility bypass | DNS architecture review, CNI-specific rules |
| KPN-20 | Misconfigured NetworkPolicy egress deny | Blocks DNS/telemetry/control dependencies | Multi-service outage | Phased rollout, dependency map, rollback |
| KPN-21 | Service mesh sidecar bypass | Traffic not redirected through proxy | Skips mTLS/L7 policy | Mesh coverage, NetworkPolicy, app enforcement |
| KPN-22 | Unaudited egress over VPC peering/on-prem | Monitoring only public Internet gateway | Unseen data movement to private peers | Cloud flow + CNI + app logs, route inventory |
| KPN-23 | Excessive ServiceAccount/IAM permissions | Pod has network access and broad cloud token | Privilege escalation / data access | Least privilege IAM, token scope, admission |
| KPN-24 | Pod IP reuse | Long-lived IP allowlist in external firewall | Permissions granted to wrong new workload | Service identity, dynamic selectors, short-lived mappings |

### 13.3. STRIDE in the Pod Network

| STRIDE Category | Example | Protection Needed |
| --- | --- | --- |
| **Spoofing** | Workload sets allowed label, or shared IP/NAT obscures identity | RBAC/admission, mTLS/API auth |
| **Tampering** | Modifying CNI config, NetworkPolicy, Service selector, or route | GitOps approvals, RBAC, audit |
| **Repudiation** | Logs show only Pod IP without owner/service/process at timestamp | Workload metadata, event/time correlation, logs |
| **Information disclosure** | East–west plaintext, egress to unauthorized peer | TLS/mTLS, egress controls, data permissions |
| **Denial of service** | IPAM exhaustion, DNS outage, conntrack/overlay issues | Capacity, DNS HA, CNI health, failure tests |
| **Elevation of privilege** | `hostNetwork`/privileged Pod accesses node/metadata | Pod Security, node firewall, workload IAM |

### 13.4. Defense-Level Attack Tree

~~~mermaid
flowchart TD
  ROOT["Risk: Pod network becomes an unintended access path"] --> A{"Surface"}
  A --> L["Network reachability"]
  A --> H["Host / runtime access"]
  A --> C["Control-plane mutations"]
  A --> E["Egress / external access"]
  L --> LC["NetworkPolicy, source/dest allowlist,\nService identity + auth"]
  H --> HC["Pod Security, RBAC,\nnode firewall, metadata isolation"]
  C --> CC["CNI health, admission,\nIaC and audit"]
  E --> EC["Egress gateway, NAT/flow logs,\nDLP and cloud IAM"]
  LC --> V["Negative tests, monitoring\nand incident playbook"]
  HC --> V
  CC --> V
  EC --> V
~~~

The diagram illustrates **defensive layers**, not exploitation instructions. Having a Pod-to-Pod route does not prove an API was accessed without authorization; combine network evidence, identity/authorization, and application audit logs.

### 13.5. Trust Relationships Between Pod, Node, and Cluster

An organization may use Kubernetes namespaces to manage services of similar trust levels, but should not assume namespaces provide isolation equivalent to **separate clusters or cloud accounts**. Workloads from untrusted groups or with distinct compliance requirements may need:

- Dedicated clusters/node pools with appropriate IAM/node policies and network segmentation.
- Namespace quotas and admission aligned with trust tiers.
- Enforced NetworkPolicies, at minimum default-deny and explicit allows.
- CNI Global/Cluster policies where supported and reviewed.
- Workload identities, mTLS, and resource-level authorization.
- Cross-cluster/service gateways instead of direct Pod IP routing where needed.

**A compromised Pod can only perform actions permitted by its current Pod privileges**; do not automatically assume it compromises the node or control plane—threat modeling must distinguish specific **capabilities and attack conditions**.

## 14. Logging and Observability: Looking at the Right Layer of the Pod Network

### 14.1. Which Log Source Answers Which Question?

| Source | What It Shows | Does Not Prove on Its Own |
| --- | --- | --- |
| Kubernetes Pod/Node status | Pod IP, node, conditions, events | That packets actually transferred successfully |
| CNI/IPAM logs | Pod network setup, address allocation, policy failures | That HTTP/business transactions were authorized |
| CNI flow/NetworkPolicy logs | Pod IP/labels, allow/deny, ports per plugin | User identity or that app payload was read |
| CoreDNS/NodeLocal DNS logs | Queries/answers, latency, errors per deployment | That the client called the service successfully |
| Service/EndpointSlice | Backend endpoints/conditions | Healthy backend logic or authn |
| kube-proxy/eBPF dataplane telemetry | Service translation, connection/session paths | Identical schema across all CNIs |
| Node/VPC/cloud flow logs | Node/Pod/NAT/VPC traffic by capture location | Inner Pod IP if encapsulated/NATed and logs lack inner view |
| Ingress/Gateway/WAF logs | HTTP method/path/status, auth/routing and rule decisions | Direct Pod-to-Pod bypass outside the gateway |
| Service mesh logs | mTLS peer/service identity and request traces when traffic traverses mesh | All traffic if mesh bypass exists |
| Application audit logs | Principal, action, resource, outcome | Network path without correlation |
| Kubernetes/cloud audit | Who modified Pod/Service/NetworkPolicy/CNI/IAM/routes | That data transfer actually occurred |

Some CNIs lack NetworkPolicy verdict logs or require enabling an exporter/enterprise feature. **Do not invent policy verdict fields** in logs when the product does not emit them.

### 14.2. Illustrative SIEM Data

~~~json
{
  "event_id": "podnet-lab-flow-014",
  "event_time": "2026-11-28T12:00:00Z",
  "source": "synthetic-cni-flow",
  "cluster": "training-cluster",
  "namespace": "podnet-lab",
  "src": {
    "pod": "untrusted-client",
    "pod_ip": "10.244.1.31",
    "labels": {"role": "untrusted"}
  },
  "dst": {
    "pod": "shared-ip-demo",
    "pod_ip": "10.244.2.12",
    "port": 8080,
    "protocol": "TCP"
  },
  "policy": {
    "name": "limit-demo-ingress",
    "direction": "ingress",
    "decision": "deny",
    "enforcer": "cni"
  },
  "synthetic": true
}
~~~

This is a **synthetic training schema**, not the exact log format of a specific CNI. Not every CNI identifies the exact policy name that denied a flow, especially with multiple additive policies. During production investigations, use fields actually observed along with **source name, event timestamp, collector timestamp, and Pod IP→Pod UID mapping**.

### 14.3. Point-in-Time Pod IP Attribution

A Pod IP can be reused after an old Pod is deleted. Thus, when a flow log contains:

~~~text
2026-11-28T10:00Z  10.244.1.12 -> 10.244.2.21 TCP/8080
~~~

Do not query the **current** Pod list and claim that `10.244.1.12` at `10:00Z` belonged to the Pod using that IP at `14:00Z`. Combine:

- **Pod UID, creation/deletion timestamps**, namespace, labels, and owner references at that time.
- CNI/IPAM allocation/release events.
- Node ID, Pod IP family, and interface/network attachment.
- NAT/conntrack logs if the IP was translated.
- Clock synchronization / event-time and log ingestion lag.

**Time-accurate IP mapping is essential for forensics**, especially with cluster autoscaling and high Pod churn.

### 14.4. Correlating CNI and Application Logs

Example:

~~~text
10:00:00Z  CNI: frontend Pod → orders Pod TCP/8080 allowed
10:00:01Z  Proxy: request_id=req-001 route=/orders GET, 200
10:00:01Z  App: principal=storefront scope=orders:read action allowed
~~~

Only by combining multiple sources can you establish that **the network flow was permitted, the request was processed, and the principal was authorized**. If CNI logs `allow` while the API returns `403`, this may be **defense-in-depth working properly**, not a NetworkPolicy failure.

### 14.5. Detecting Bypasses and Coverage Gaps

Check:

- Is there **`hostNetwork`**, `NodePort`/`LoadBalancer`, or secondary-interface traffic missed by CNI flow logs?
- Are there service mesh sidecar bypasses or policy-disabled namespaces?
- Are there Pods on new nodes where the CNI agent/exporter is not yet ready?
- Is DNS traffic via NodeLocal DNSCache missing from central CoreDNS logs?
- Is overlay traffic causing VPC flow logs to show only **Node IP tunnel traffic**?
- Is egress SNAT preventing the SIEM from correlating Pod identity with the NAT source IP?

**Silence in the SIEM is not proof that traffic was blocked.** Combine exporter heartbeats, policy-status checks, synthetic probes, and cross-source validation.

### 14.6. Key Metrics

| Category | Metric | Signals to Watch |
| --- | --- | --- |
| IPAM | Available addresses in pool, allocation failures | Pod networking fails to initialize, IP exhaustion |
| CNI | Plugin/agent readiness, setup latency, errors | Prolonged `ContainerCreating` |
| Pod | `PodIPs` by node/family, restarts, recreates/evictions | Pod IP churn, DNS/service endpoint changes |
| Cross-node | Packet drops, RTT, MTU/MSS, tunnel health | Failures occurring only across nodes/AZs |
| Policy | Allow/deny flows, selected endpoints, drift | Unexpected lateral paths or default deny blocks |
| DNS | CoreDNS availability, query latency, SERVFAIL/NXDOMAIN | DNS failures after egress policy |
| Service | EndpointSlice readiness, service/port connections | ClusterIP reachable but no backends |
| Egress | Egress gateway bytes, SNAT source, external destinations | Data exfiltration / egress bypass |
| Identity | mTLS failures, API authorization denials, token issues | Network works but service rejects peer |
| Coverage | Flow exporter heartbeat, missing namespaces/nodes | Visibility loss mistaken for incident drop |

### 14.7. Protecting Data in Logs

Do not log **ServiceAccount tokens, TLS private keys/session secrets, Authorization headers, credentials, or raw customer payloads** in flow logs or shared SIEMs. Pod names/labels, IPs, namespaces, and hostnames can reveal infrastructure layout; enforce **RBAC, retention, and tenant isolation** on log access.

If using packet captures or TLS keylogs in a sandbox, capture data only for **workloads you manage** and protect files per policy. In production, prefer **redacted metadata/traces** and properly scoped application audits.

## 15. Layer-by-Layer Troubleshooting of Pod Networking

### 15.1. Do Not Conclude "CNI Is Broken" from One Curl Timeout

A successful application connection through Kubernetes typically depends on:

1. The Pod is **scheduled** to a node with sufficient resources.
2. Runtime/CNI **creates the sandbox/network** and assigns an IP.
3. The application process **is listening on the right address/port**.
4. DNS **resolves the Service or hostname** when the client uses DNS.
5. Service/EndpointSlice/backend selectors **point to ready endpoints**.
6. CNI routes/dataplane **forward intra-node and cross-node traffic**.
7. NetworkPolicy/SG/firewalls **allow both source egress and destination ingress** where required.
8. TLS/mTLS authenticates the peer and **application authorization** permits the request.
9. Return traffic has a valid path, and NAT/conntrack/MTU are stable.

Failures across layers have overlapping symptoms, so **test layer by layer** rather than opening a broad policy or disabling TLS verification to work around an unexplained timeout.

### 15.2. Diagnostic Flowchart

~~~mermaid
flowchart TD
  A["Pod/Service cannot connect"] --> B{"Is Pod Running and has Pod IP?"}
  B -- "No" --> B1["Scheduling, kubelet/runtime,\nCNI/IPAM, node events"]
  B -- "Yes" --> C{"Listener on right IP:port?"}
  C -- "No" --> C1["App bind-address, process,\nport conflict, readiness"]
  C -- "Yes" --> D{"Client calls DNS/Service or Pod IP?"}
  D -- "DNS/Service" --> E{"DNS and EndpointSlice valid?"}
  E -- "No" --> E1["CoreDNS/NodeLocal DNS,\nService selector/readiness"]
  E -- "Yes" --> F["Test TCP to backend Pod IP\nwith sandbox permission"]
  D -- "Pod IP" --> F
  F --> G{"Policy, route, and cross-node path valid?"}
  G -- "No" --> G1["CNI route, 2-way NetworkPolicy,\nSG/NAT/MTU"]
  G -- "Yes" --> H{"TLS/mTLS + API authorization valid?"}
  H -- "No" --> H1["CA/SAN, principal, scopes,\nproxy/mesh identity"]
  H -- "Yes" --> I["Measure SLO, tracing, retries,\nbackend dependencies"]
~~~

Do not use a **ClusterIP ping** as the sole criterion because Services primarily define transport port translation per configuration and ICMP is not guaranteed to be handled.

### 15.3. Common Failure Matrix

| Symptom | Possible Cause | Priority Evidence |
| --- | --- | --- |
| Pod Pending, no IP | Scheduler/taints/resources, unscheduled | Pod events, scheduler status |
| Pod stuck in ContainerCreating | Sandbox/CNI setup failed, IPAM exhaustion | Pod events, node/runtime/CNI logs |
| Two containers in same Pod fail via localhost | Listener not bound, wrong port, app crash | App/probe logs, socket listeners |
| Two containers in same Pod fail to both listen on 8080 | Same network namespace / same port | Bind error, process sockets |
| Two Pods on same node cannot connect | CNI local bridge/route/policy, listener | PodIPs, policy, node dataplane |
| Same-node OK, cross-node fails | Overlay/underlay routes, tunnel firewall, MTU | CNI health, node-to-node path, drops |
| Direct Pod IP OK, Service name fails | DNS/CoreDNS/NodeLocal DNS, Service/EndpointSlice | DNS resolution, Service endpoints |
| Service IP resolves OK but no response | Service has no backends, `targetPort` mismatch, policy | EndpointSlice, app listener, CNI LB |
| Pod IP changes after deployment | Pod recreation/rescheduling | Pod UID/events/EndpointSlice |
| Pod has IP but returns HTTP 403 | API auth/authorization or WAF | Request ID, app/gateway logs |
| Pod has IP but TLS hostname error | Certificate/CA/SNI mismatch | TLS client verification logs |
| NetworkPolicy exists but does not block | CNI does not enforce, wrong selector, another allow policy | Policy inventory, CNI support, negative test |
| Default-deny egress breaks DNS | Missing DNS allow or NodeLocal DNS case | DNS query timeout, policy logs |
| Request allowed from wrong Pod | Wrong YAML OR/AND, label spoof, source NAT | Selector/effective sources, audit |
| NodePort/LB requests intermittent | Backend readiness, proxy NAT/health, multi-node path | Per-node/EndpointSlice/ingress logs |
| `hostNetwork` Pod not isolated as expected | Host network namespace / CNI exception | Pod spec, CNI host policy behavior |
| External server sees Node IP | SNAT/NAT gateway/egress proxy | Egress path/NAT/flow logs |
| IPv4 works, IPv6 times out | Different dual-stack CNI/route/AAAA/firewall | `podIPs`, Service `ipFamilies`, IPv6 routes |
| Only large requests hang | Overlay/tunnel MTU, PMTU/ICMP blocked | Retransmissions, MSS, MTU metrics |
| Observability lacks Pod source IP | Outer tunnel/VPC flow shows only Node IP | CNI flow logs, encapsulation view |
| One network attachment bypasses policy | Secondary interface bypass | Multus/SR-IOV CNI policy coverage |
| Failures after node scale-out | IPAM quota, CNI readiness / new-node SG | Per-node IP pools, CNI agent telemetry |
| Direct Pod IP curl succeeds but Gateway WAF denies | API/gateway policy working as designed | Gateway decision and direct path controls |

### 15.4. Read-Only Inspection Commands

The following commands are useful in a lab with read permissions:

~~~bash
# Pod info, Node IP, and Pod IP.
kubectl get pods -n podnet-lab -o wide
kubectl get nodes -o wide

# Events/status in the assigned application namespace.
kubectl describe pod shared-ip-demo -n podnet-lab

# Service and backends.
kubectl get svc -n podnet-lab
kubectl get endpointslices -n podnet-lab

# Inspect declared policies.
kubectl get networkpolicies -n podnet-lab -o yaml

# Extract Pod address.
kubectl get pod shared-ip-demo -n podnet-lab \
  -o jsonpath='{.status.podIP}'
~~~

**Privacy and scope note:** listing all namespaces/nodes can expose infrastructure details; run only as permitted by Kubernetes RBAC and authorization workflows. In namespace-scoped environments, stick to your assigned namespace rather than attempting to escalate access.

### 15.5. Testing from Inside a Container

If the container has networking utilities and the learner has exec permissions:

~~~bash
kubectl exec -n podnet-lab shared-ip-demo -c probe -- \
  sh -c 'hostname && cat /etc/resolv.conf'

kubectl exec -n podnet-lab shared-ip-demo -c probe -- \
  wget -T 3 -qO- http://127.0.0.1:8080/

kubectl exec -n podnet-lab external-client -- \
  wget -T 3 -qO- http://shared-ip-demo:80/
~~~

Do not assume every application container has tools like `iproute2`, `ss`, `ping`, `curl`, `getent`, or a shell: distroless images may omit them. **Do not install packages or modify production images to debug** when approved logging or RBAC-controlled ephemeral debug containers are available.

### 15.6. When CNI/IPAM Fails to Assign a Pod IP

Triage path:

1. Check **Pod events** and the reason for `Pending`/`ContainerCreating`.
2. Verify the Pod is scheduled, the **node is Ready**, and kubelet/runtime are healthy.
3. Inspect **CNI daemon health**, config version, and startup logs.
4. Check **IPAM allocation pools**, subnets, ENIs, and cloud API quotas.
5. Check Pod CIDR / Node CIDR assignments if used by the CNI.
6. Verify network attachment definitions if the Pod requests multiple interfaces.
7. Audit IAM permissions for interface/IP provisioning in cloud-native CNIs.
8. Remediate resource/IP pools or restart components only after identifying **root cause and obtaining change approval**.

**Do not arbitrarily clear IPAM state, delete CNI Pods, or restart cluster-wide networking**: this can disrupt all workloads and cause hard-to-recover IP conflicts.

### 15.7. When Service Fails While Direct Pod IP Works

This is a strong signal to investigate the **Service layer**:

- Service selector does not match Pod labels.
- EndpointSlice has no healthy endpoints.
- Service `port`/`targetPort`/protocol is misconfigured.
- DNS Service returns the wrong name/IP.
- Dataplane proxy/eBPF rules have not updated for recent changes.
- NetworkPolicy or NAT order causes Service traffic to be denied differently from direct Pod IP traffic.
- Client connections hold stale destinations after a rollout or failover.

Do not fix this by opening all network policies. **Identify the exact point of translation failure** by inspecting the Service, endpoints, dataplane, and route.

### 15.8. When NetworkPolicy Disrupts DNS

An egress default-deny rollout can cause:

~~~text
Lookup orders-api.app.svc.cluster.local => timeout
Direct TCP to known Pod IP             => success/fail depending on policy
~~~

Check:

1. Is the Pod using the **cluster DNS Service IP, a node-local cache, or another resolver**?
2. Does the policy permit **UDP and TCP 53** to the right Pods/addresses?
3. Was DNS traffic DNATed/redirected before reaching the CNI enforcement point?
4. Are CoreDNS / NodeLocal DNS Pods healthy and able to reach upstream DNS?
5. Do `namespaceSelector`/`podSelector` actually select the DNS endpoints?
6. Does another policy alter egress under additive semantics?

Adjust the allowlist only after confirming the exact path. **Do not default to opening all egress**, as that defeats exfiltration protection.

### 15.9. When Large Requests Fail While Small Requests Succeed

If large WebSocket/gRPC/HTTPS responses fail across nodes while localhost or same-node traffic works:

- Check **Pod MTU, node MTU, tunnel overhead**, and cloud path limits.
- Check firewalls for required **ICMP Packet Too Big / Fragmentation Needed** messages.
- Compare packet retransmissions, TCP MSS, eBPF drops, and overlay tunnel metrics.
- Check timeouts and connection draining at the Service, mesh, or gateway.
- Distinguish UDP/QUIC from TCP if the application uses multiple transport protocols.

A small `ping` is insufficient to verify **TCP/gRPC traffic with large payloads**.

## 16. Designing a Secure Pod Network Deployment

### 16.1. Step 1 — Choose the Network Model and IPAM Deliberately

Before creating a cluster:

- Plan **Pod CIDR, Service CIDR, Node subnets, and IPv6 strategy**; avoid overlap with VPC peering, VPN/on-prem, and other clusters.
- Select a CNI based on **feature coverage**: NetworkPolicy, dual-stack, encryption, eBPF/overlay, cloud-native IPAM, and secondary networks as needed.
- Verify **IP pool/subnet/ENI quotas** and node autoscaling plans.
- Inventory the network ports truly needed among nodes, control plane, CNI, and observability.
- Define Pod egress source IP/NAT behavior and approved external destinations.
- Assign owners for routes, cloud IAM, CNI operations, NetworkPolicy, and incident response.

**One IP per Pod** simplifies the application model, but carries an **IP capacity cost**: at thousands of Pods, IPAM and subnet sizing must be planned upfront to prevent exhaustion.

### 16.2. Step 2 — Segment Workloads by Trust

A reference architecture:

~~~mermaid
flowchart TB
  USER["External client"] --> EDGE["Ingress/Gateway/WAF\nTLS termination"]
  subgraph CL["Kubernetes cluster"]
    WEB["Namespace web\nfrontend Pods"]
    APP["Namespace app\nAPI Pods"]
    DATA["Namespace data\ndatabase/proxy Pods"]
    OPS["Namespace platform\nDNS/CNI/telemetry"]
  end
  EDGE --> WEB
  WEB -->|"HTTPS/mTLS\nallowed only"| APP
  APP -->|"DB protocol\nidentity + ACL"| DATA
  OPS -. "Operational dependencies\nstrictly scoped" .-> APP
  APP --> EGR["Controlled egress\nfirewall/gateway"]
  EGR --> EXT["Cloud service / on-prem"]
~~~

Target policy:

- Internet traffic reaches only approved **Ingress/Gateway** endpoints, never database Pods directly.
- Frontend calls only required API services, without unrestricted access to the `data` namespace.
- API calls only authorized database/queue/cache/service endpoints.
- DNS, telemetry, secrets, and cloud IAM dependencies are allowed along **explicit paths**.
- Management/node/metadata interfaces are excluded from application reachability unless required.
- Egress is controlled across private VPC peering, NAT, and the public Internet.

**Namespace-based separation does not replace cluster or account isolation** when workloads belong to radically different trust tiers. When needed, combine separate clusters, node pools, VPCs, and IAM boundaries.

### 16.3. Step 3 — Design Policies from a Flow Matrix

| Source | Destination | Port | Requirement | Network Decision |
| --- | --- | --- | --- | --- |
| Ingress controller | Frontend | TCP/8080 | Valid route via Gateway/WAF | Allow scoped |
| Frontend | API | TCP/8080/8443 | Service mTLS/API auth | Allow scoped |
| Frontend | Database | TCP/5432 | No use case | Deny |
| API | Database | TCP/5432 | Dedicated DB identity | Allow scoped |
| API | CoreDNS | UDP/TCP 53 | Service discovery | Allow scoped |
| API | Authorized cloud endpoint | TCP/443 | Valid TLS/IAM | Allow scoped |
| Untrusted namespace | API/admin | Any | Unauthorized | Deny |
| Ordinary Pod | Node metadata/admin | Sensitive ports | Not an app use case | Deny across multiple layers |
| API | Arbitrary Internet IP | TCP/443 | No egress contract | Deny except approved exceptions |
| Platform agents | CNI/DNS/control plane | Per component | Cluster operations | Allow only inventoried dependencies |

This represents **architectural intent**, not a single NetworkPolicy that covers everything: destinations involving hosts, cloud IAM, or secondary interfaces require additional controls.

### 16.4. Step 4 — Roll Out NetworkPolicy in Phases

1. Inventory **Pods, Services, EndpointSlices, workload owners, labels, and current traffic**.
2. Use flow logs/traces to identify **legitimate dependencies** including DNS, metrics, secrets, and egress.
3. Author **explicit allow policies** per application, reviewing label selectors and namespace access.
4. Verify the CNI **enforces** NetworkPolicy and confirm a rollback procedure.
5. Deploy in a **sandbox or canary namespace** with representative traffic.
6. Apply ingress default-deny, test allowed/denied flows, then proceed to egress with DNS rules when ready.
7. Test **same-node, cross-node, IPv4/IPv6, Service VIP, and direct Pod IP**.
8. Monitor errors/latency, DNS, readiness, and mTLS/API auth; record results for each path.
9. Expand rollout by workload/trust tier without falling back to allow-all on unexplained errors.
10. Periodically audit **policy drift** when labels, Services, CNI versions, or cloud subnets change.

With plugins offering **dry-run/policy audit modes**, observe traffic before enforcing if supported; standard Kubernetes NetworkPolicy has no uniform "audit-only" mechanism across all CNIs.

### 16.5. Step 5 — Enforce Identity and Data Protection Policies

- Enable TLS/mTLS for service-to-service traffic requiring confidentiality or peer verification.
- Restrict ServiceAccount permissions/RBAC and cloud workload identity.
- Disable automounting of API credentials when a workload does not need them, per approved configuration.
- Apply runtime security: **`runAsNonRoot`, drop capabilities, seccomp, read-only filesystem** where compatible with the application.
- Govern debug/ephemeral containers, `hostNetwork`, and privileged profiles.
- Use proper Kubernetes Secrets / service identity management instead of hardcoded tokens.
- Enforce API authorization by resource/action/tenant even when NetworkPolicy allows connectivity.

### 16.6. Step 6 — Prepare Fallbacks and CNI Lifecycle Controls

A CNI failure can impact the cluster more broadly than a single application. To reduce blast radius:

- Monitor **agent readiness, IPAM availability, cloud API quotas, and network policy synchronization**.
- Use GitOps/versioned configs with tested rollbacks.
- Plan Pod/Node image or CNI upgrades via **canary node pools** where feasible.
- Test node replacement, autoscaling, and cross-AZ routes.
- Ensure rollbacks do not expose data by **removing deny-all**, enabling host network bypasses, or opening egress.
- Maintain separate runbooks for **policy regressions** and **CNI/dataplane outages**; root causes and remediation steps differ.

**Changing CNIs or node networking must not be treated like a routine YAML edit during peak hours.** It can disrupt connectivity, change Pod IPs, or alter policy enforcement, and requires formal change management.

### 16.7. Step 7 — Verify and Reassess Periodically

Whenever modifying:

- Kubernetes/CNI versions, eBPF service dataplanes, or Node OS.
- Pod CIDR/Service CIDR, subnet/ENI quotas, or dual-stack strategy.
- Cloud VPC peering, VPN, private endpoints, or egress gateways.
- Namespace/Pod labels, Service selectors, or DNS components.
- Service mesh sidecar injection, mTLS CA, or authorization policies.
- Ingress/Gateway/WAF, NodePort/LoadBalancer exposure.
- NetworkPolicy objects and admission controls.

Re-run **positive and negative network tests**. "The Kubernetes API shows the policy exists" is insufficient; what matters is that **traffic is actually allowed/denied correctly** on the live CNI and network topology.

## 17. Operational Scenarios: When a Pod IP Causes Misunderstandings

### Case A — Two Containers in the Same Pod Both Want to Listen on TCP/8080

An application and a metrics sidecar are both configured to listen on TCP/8080. The app container starts first, and the sidecar fails with **address already in use**.

**Explanation:** both containers **share the Pod's network namespace and port space**. Having two container names does not allocate two IPs or two separate port spaces.

**Resolution:** change the port of one listener, or design a proxy listener forwarding to a different app port. Adding another Service IP will not solve socket contention inside the same Pod.

### Case B — Pod A Calls 127.0.0.1 Expecting a Server in Pod B

A Frontend Pod sends an HTTP request to `127.0.0.1:8080` intending to reach the Backend Pod. The request fails or hits a different process inside the Frontend Pod itself.

**Explanation:** loopback is **Pod A's local network namespace**, not a "shared cluster-local address." Update the target to the **Backend Service DNS** (or Pod IP in an authorized test) and verify NetworkPolicy/mTLS accordingly.

### Case C — Rolling Update Changes Pod IP and Clients Lose Connectivity

A Deployment replaces the backend Pod and assigns a new IP. A client that hardcoded `10.244.1.12` reports connection refused or timeouts.

**Explanation:** a Pod IP is a **lifecycle-bound endpoint address**, not a stable service identity. Use Service/EndpointSlice/DNS, readiness checks, retry/backoff, connection draining, and application session recovery. Never keep an old Pod IP allowlisted in a firewall as proof that a new Pod should still have access.

### Case D — Direct Pod IP Works, ClusterIP HTTP Fails to Reach Backend

A client connects to `10.244.2.21:8080` successfully, but calling Service DNS fails. The Service selector specifies `app=orders`, while the Backend Pod has label `app=order`.

**Explanation:** the Service selector misses the backend, so the EndpointSlice has no matching endpoints. Fix the **labels/selectors** via change control and verify the EndpointSlice; do not open cluster-wide SGs/NetworkPolicies to work around a typo.

### Case E — Default-Deny Ingress Works, but Trusted Frontend Is Also Blocked

The backend has default-deny ingress and an allow policy selecting frontend Pods via `role=client` in namespace `web`. The frontend's actual label is `role=storefront`, or the namespace label was never applied.

**Explanation:** NetworkPolicy selectors do not match the source. Inspect **Pod/namespace labels**, AND/OR structure, and CNI enforcement. Do not fix it by deleting default-deny or adding ingress allow-all; update the selector with review and negative testing.

### Case F — Policy Allows Backend Ingress, but Frontend Cannot Send

The backend NetworkPolicy allows frontend Pods on TCP/8080, yet the client has **egress default-deny** permitting only DNS.

**Explanation:** for a Pod-to-Pod flow to succeed, both **source egress** and **destination ingress** must permit it when both sides are isolated. Add an egress allow rule targeting the right Backend Pods/ports and test both Pod IP and Service paths; do not open TCP/443 to the whole Internet.

### Case G — DNS Blocked After Egress Policy

After deploying default-deny egress, applications lose the ability to call service names, while requests to cached/old IPs occasionally still work.

**Explanation:** lookups to CoreDNS/NodeLocal DNSCache may not be allowed yet. Identify the **Pod's actual DNS resolver**, policy matching labels/IP/port, and CNI NAT order; allow DNS with tight scope instead of removing egress isolation.

### Case H — Cross-Node Traffic Fails While Same-Node Succeeds

Two Pods on the same node connect fine. When the scheduler places the backend on a different node, connections fail after a recent node firewall change.

**Explanation:** the issue may stem from **CNI encapsulation/underlay routes, tunnel ports, or MTU** between nodes. Inspect CNI mode, node-to-node rules, routes, and packet drops. Do not assume the Kubernetes API server proxies packets between Pods.

### Case I — Cloud Instance Runs Out of Pod IPs Despite Abundant CPU

A node has free CPU and memory, yet new Pods get stuck in `ContainerCreating` with CNI address assignment errors.

**Explanation:** **IPAM/subnet/secondary IP/ENI quotas** can become scarce independently of CPU. Perform capacity planning, inspect subnet pool/IPAM diagnostics, and scale nodes/networking within quotas rather than deleting IP allocations or CNI state.

### Case J — hostNetwork Pod Accesses Node Admin Port

A DaemonSet granted `hostNetwork`/privileged access for metrics can see Node IPs/ports and reach an internal management network allowed by the node's security group.

**Explanation:** `hostNetwork` uses the host network, and namespace NetworkPolicy may not isolate it like a standard Pod. Audit **RBAC, admission, node firewalls, ServiceAccount IAM, and host controls**, and trim capabilities. Never enable `hostNetwork` merely to "make DNS work more easily."

### Case K — Pod IP Is NATed, External Service Only Sees Node IP

An external cloud API allowlists Pod IP `10.244.1.12`, but its logs only see the NAT gateway IP and the API rejects requests.

**Explanation:** the egress path may apply **SNAT**; external peers do not see the Pod IP. Configure egress identity/allowlists using the **NAT/egress gateway public identity**, and separately authenticate API calls with principals/tokens/certs. Never attribute a shared NAT IP to a single Pod during forensics.

### Case L — Overlay Works but Is Unencrypted

Operations assumes VXLAN/Geneve creates a tunnel so API payloads are encrypted like a VPN, and disables application-level TLS.

**Explanation:** encapsulation **does not provide encryption by default**. Verify CNI encryption options or enforce TLS/mTLS per the threat model. NetworkPolicy does not encrypt payloads, and private Node IPs do not provide cryptographic peer identity.

### Case M — NetworkPolicy Allows a Pod Label Set by Untrusted Users

An allow policy trusts Pods with `app=payment-client` in a shared namespace. Developers permitted to create Pods/labels in that namespace inadvertently or intentionally deploy a workload with the same label.

**Explanation:** labels are metadata, not cryptographic identities. Restrict permissions to apply labels/namespace selectors, separate trust domains, and enforce **mTLS/service account identity and application authorization** on the payment endpoint. Never treat an allow selector as proof of an authenticated principal.

### Case N — Secondary Interface Bypasses eth0 Policy

A Pod has `eth0` on the primary CNI and `net1` on a secondary network for an appliance; NetworkPolicy tests on `eth0` pass, yet traffic over `net1` is unblocked.

**Explanation:** enforcement scope for **secondary networks** can differ. Apply attachment-level CNI policies, host/cloud firewalls, and interface-specific tests, or isolate the workload architecturally. Never claim "NetworkPolicy is secure" before testing every interface.

### Case O — New VPC Peering Makes Pod IPs Reachable Outside the Cluster

Cloud VPC-A hosts a cluster with VPC-native Pod IPs. A newly peered VPC-B adds routes/firewalls to the Pod subnet, exposing an admin service bound only to the Pod IP outside the cluster.

**Explanation:** a private Pod IP does not mean "Kubernetes-internal only." Review **VPC routes, peering, SG/NACL, NetworkPolicy enforcement, and node/Pod network paths**. Keep management access and identity policies independent of IP reachability.

### Case P — HTTP 403 After mTLS, Team Wants to Loosen NetworkPolicy

Frontend establishes HTTPS to Backend successfully, but Backend returns `403` because the token lacks the `orders:read` scope.

**Explanation:** NetworkPolicy and TLS are working properly; **application authorization** rejected the principal. Do not open additional IPs/ports; fix the token/scope/role via the IAM workflow if the request is legitimate.

### Case Q — IPv6 Bypasses an IPv4-Only Policy Review

A dual-stack cluster has A and AAAA records. Rules only reviewed IPv4 ranges, while the application connects over IPv6.

**Explanation:** inspect **Pod/Service IPv6, NetworkPolicy `ipBlock` IPv6, cloud IPv6 firewalls, and DNS**. Do not assume IPv4 policies automatically cover IPv6, especially with family-specific CIDR allowlists.

### Case R — SIEM Attributes a Pod IP to the Wrong Application

At `10:00`, flow logs record IP `10.244.1.12` belonging to an old workload. At `11:00`, a new Pod receives that IP. A dashboard queries only the `11:00` Pod snapshot and blames the new workload for the `10:00` flow.

**Explanation:** correlate **Pod UIDs, IPAM allocation windows, and `event_time`**, rather than unconditionally joining flows against current Pod inventory. If CNI metadata lacks sufficient history, document forensic uncertainty instead of guessing identity.

## 18. Architecture and Acceptance Checklist

### 18.1. Pod Network Model and Addressing

- [ ] Each standard Pod has its own **primary network namespace/IP**; multiple containers in the same Pod share localhost/ports.
- [ ] Cluster mode (IPv4-only, IPv6-only, or dual-stack) is known; inspect `podIP`/`podIPs`.
- [ ] Node IP, Pod IP, Service ClusterIP, external LB IP, and Service DNS are clearly distinguished.
- [ ] Pod IPs are never hardcoded long-term in service configs or client allowlists.
- [ ] Pod network CIDRs and Service CIDRs do not unintentionally overlap with node, on-prem, or peered paths.
- [ ] IPAM pools/subnet/ENI quotas accommodate autoscaling, rollouts, and DR.
- [ ] CNI IP setup/teardown lifecycle has logging and error monitoring.
- [ ] `hostNetwork`, `hostPort`, and secondary interfaces undergo ownership/exception review.

### 18.2. CNI, Routing, and Dataplane

- [ ] CNI/dataplane mode is documented: overlay, routed, cloud-native IP, eBPF, or hybrid.
- [ ] Both same-node and cross-node traffic are tested across critical AZs/node pools.
- [ ] Node firewalls/cloud SGs permit only required tunnel/underlay traffic.
- [ ] Encapsulation is not mistaken for TLS/IPsec encryption.
- [ ] MTU/PMTU/ICMP and large-payload workloads are tested along the path.
- [ ] IPv6 routes and required ICMPv6 are verified.
- [ ] Egress NAT / source IP mappings to cloud/private/on-prem destinations are documented.
- [ ] Capacity, drain, and failover tests exist for CNI and node replacements.

### 18.3. Service/DNS and Exposure

- [ ] Service selectors/EndpointSlices point to healthy backends on the right `targetPort`.
- [ ] Applications bind to localhost only when strictly intended for same-Pod traffic.
- [ ] ClusterIP is understood as a virtual IP, not a fixed Pod IP.
- [ ] DNS / CoreDNS / NodeLocal DNS architecture is inventoried.
- [ ] ClusterIP ping is not used as the sole health check.
- [ ] Ingress/Gateway/LoadBalancer/NodePort exposure matches scope, with no unintended management ports exposed.
- [ ] TLS termination, client IP / trusted forwarded headers, and backend authorization are verified.
- [ ] Direct Pod IP bypass of Gateway/WAF is restricted when traffic is required to traverse the Gateway.

### 18.4. NetworkPolicy and Identity

- [ ] CNI **actually enforces NetworkPolicy**, rather than merely accepting YAML.
- [ ] Application namespaces enforce ingress/egress default-deny via a tested rollout.
- [ ] Allowed flows are tightly scoped by **Pod/namespace selectors, ports, and directions**.
- [ ] Team understands the **AND vs. OR** difference for `namespaceSelector`/`podSelector` in a rule.
- [ ] Additive allow policies are reviewed to ensure no accidental allow-all exists.
- [ ] DNS, telemetry, secrets, and essential dependencies are narrowly permitted.
- [ ] `ipBlock`/NAT/Service translation behavior is tested on the active CNI.
- [ ] `hostNetwork`, node metadata traffic, and secondary interfaces have dedicated controls.
- [ ] RBAC/admission restricts who can modify Pod/namespace labels and NetworkPolicies.
- [ ] TLS/mTLS, workload identity, and application authorization are never replaced by IPs or labels.

### 18.5. Logging and Response

- [ ] Logs accurately map **Pod UID, namespace, IP, Node, labels, and `event_time`**.
- [ ] Flow, CNI, DNS, Service, Gateway, and authorization logs are correlated by observation source.
- [ ] Alerts exist for IPAM exhaustion, CNI agent failure, unexpected egress, and policy drift.
- [ ] Coverage checks exist for `hostNetwork`, NodePort, secondary interfaces, and egress NAT.
- [ ] SIEM does not store raw secrets, TLS private keys, service account tokens, or unnecessary customer payloads.
- [ ] Runbooks exist for DNS outages during default-deny rollouts and safe rollbacks without opening everything.
- [ ] Positive and negative tests are re-run after CNI, Kubernetes, cloud networking, and policy changes.

### 18.6. Summary Acceptance Criteria

| Check | Evidence | PASS When |
| --- | --- | --- |
| Shared Pod network | Two containers in same Pod, localhost test | Share one Pod IP/netns as expected |
| Pod isolation semantics | Two Pods have distinct IPs, independent localhost | Localhost cannot call another Pod |
| CNI/IPAM | Pod events, IP assignment, cross-node connectivity | No IP collisions in cluster network and routes work |
| Service abstraction | ClusterIP, DNS, EndpointSlice, port mapping | Clients reach Service even as backend Pods rotate |
| Default deny | Policy + negative test with active CNI | Untrusted sources are blocked in the right direction |
| Explicit allows | Verified source/destination labels/ports | Trusted flows work with no scope creep beyond policy |
| Egress dependencies | DNS/API/cloud endpoint tests | DNS and approved egress work; other egress is denied |
| Host/secondary paths | `hostNetwork`/extra-interface tests | No out-of-policy bypass exists |
| Identity | mTLS/API authorization logs | Network allow does not grant out-of-scope access |
| Monitoring | IPAM/CNI/flow/DNS/app logs, heartbeat | Sufficient evidence exists and coverage gaps are noted |

**Do not conclude acceptance solely from YAML or a single HTTP 200 response.** Acceptance requires proving **unauthorized paths are denied** and verifying CNI/NetworkPolicy on the live data path.

## 19. Design Exercises and Review Questions

### 19.1. Architecture Exercise: One Pod IP, Many Security Boundaries

An organization runs a Kubernetes cluster in a cloud VPC with:

~~~text
Cluster:
  Nodes: 192.0.2.10, 192.0.2.11, 192.0.2.12
  Illustrative Pod CIDR: 10.244.0.0/16
  Illustrative Service CIDR: 10.96.0.0/12

Namespaces:
  edge: Ingress/Gateway Pods
  web:  Frontend Pods
  app:  Orders/Payment API Pods
  data: Database proxy/Queue Pods
  ops:  Telemetry services

External:
  Internet clients → cloud LoadBalancer
  VPC peer → reporting API
  VPN/on-prem → enterprise database

Controls:
  Kubernetes NetworkPolicy
  Cloud firewall/security groups
  TLS/mTLS between services
  ServiceAccount/workload identity
  CNI flow logs + DNS + SIEM
~~~

Student tasks:

1. Draw **one Pod** containing two containers: `app` and `telemetry-sidecar`. Label Pod IP, localhost, port 8080, and sidecar port 15000.
2. Draw **two Pods on the same node** and **two Pods on different nodes**; describe the data path in an overlay vs. a VPC-native CNI.
3. Explain why **a Pod IP can change after a rollout** while clients continue reaching the API via Service.
4. Build a table of Pod/Service/Node/external IPs and DNS names, ensuring no address is treated as an authorization identity.
5. Design **default-deny + allow** for `edge→web`, `web→app`, `app→data`, and `app→DNS`, without allowing `web→database`.
6. Explain the rule that **source egress + destination ingress** must both permit traffic when both sides are isolated.
7. Create one negative test showing **AND-form `namespaceSelector + podSelector`** and one misstructured OR case.
8. Assess **`hostNetwork`/`hostPort`/secondary network** risks and corresponding admission/RBAC requirements.
9. Trace the **Pod→on-prem** path over cloud VPN: source IP pre/post-NAT, return route, firewall, and TLS.
10. Design monitoring that ties Pod UID to Pod IP by `event_time` to prevent misattribution after IP reuse.
11. Propose an **IPAM capacity** plan scaling from 100 to 5,000 Pods without overlapping VPC peers or other clusters.
12. Write a NetworkPolicy rollout plan including **DNS allow, identity, positive/negative tests, and rollback**.
13. Distinguish an HTTP 403 from a TCP timeout and a TLS hostname verification error.
14. Identify where to place WAF/Ingress/Gateway and how to block **direct Pod IP bypass** into sensitive APIs.
15. Build a checklist proving the CNI truly enforces policy across both IPv4/IPv6 and cross-node paths.

**Passing criteria:** accurate "one default Pod network namespace" model, no per-container IP misconception, no hardcoding Pod IPs in clients, solid grasp of Service abstraction, accurate policy selectors, and verified deny/allow behavior on the actual CNI.

### 19.2. Self-Check Questions

**Q1.** In a standard Kubernetes Pod with three containers, are there three separate Pod IPs by default?

*Hint:* No. Containers share the Pod network namespace and primary Pod IP; multi-interface/dual-stack are exceptions governed by design.

**Q2.** Why can container A call container B using `127.0.0.1`?

*Hint:* They share the network namespace and loopback within the same Pod.

**Q3.** Can Pod Q use `127.0.0.1` to call an API in Pod P?

*Hint:* No. Q's loopback belongs to Q; it needs P's Pod IP or Service name along with valid routes and policies.

**Q4.** Can two containers in the same Pod both bind `0.0.0.0:8080/TCP`?

*Hint:* Normally no, because they share the same network namespace/port space; specially engineered socket-level sharing is an exception.

**Q5.** Does `containerPort` in a manifest automatically open a listener and add a firewall allow rule?

*Hint:* No. It is metadata; a process must bind, and policy/Service/network routes still determine reachability.

**Q6.** Can an app bound only to `127.0.0.1:8080` be called by another Pod via Pod IP?

*Hint:* Not under normal IP binding; to receive traffic via Pod IP it must bind an appropriate interface/address and have policy allowance.

**Q7.** Does a Pod IP stay the same after a Deployment rolling update?

*Hint:* Not guaranteed. New Pods may receive different IPs; use Service/DNS/EndpointSlice.

**Q8.** How do CNI and IPAM differ?

*Hint:* CNI integrates network/dataplane configuration for sandboxes; IPAM handles address allocation/reclamation and may be a plugin or component of CNI.

**Q9.** Does the Kubernetes scheduler directly pick Pod IPs?

*Hint:* Not in the general model. The scheduler picks the node, and the runtime/CNI/IPAM set up networking per design.

**Q10.** Why do two Pods on the same node still have different IPs?

*Hint:* They are separate network namespaces / Pod endpoints, even though they share the Node IP.

**Q11.** Why does cross-node Pod-to-Pod traffic require an overlay or proper routing?

*Hint:* Nodes/dataplanes must know the next hop to Pod IPs/CIDRs on other nodes; the API server is not a default data-path proxy.

**Q12.** Does a VXLAN or Geneve overlay automatically encrypt payloads like TLS?

*Hint:* No. Encapsulation differs from encryption; TLS/mTLS or explicitly configured CNI encryption is required.

**Q13.** Why can a mismatched overlay MTU cause large requests to fail while small requests succeed?

*Hint:* Tunnel overhead lowers payload MTU, and PMTU/MSS/ICMP may be misconfigured or blocked.

**Q14.** How do Pod IP, ClusterIP, and Node IP differ?

*Hint:* Pod IP belongs to the Pod endpoint, Node IP belongs to the host machine, and ClusterIP is a Service virtual address pointing to backends.

**Q15.** Is something necessarily wrong if a ClusterIP does not appear on a Pod's `eth0` interface?

*Hint:* No. Service VIPs are usually implemented in the dataplane, not as a Pod interface IP.

**Q16.** Does a failed ClusterIP ping prove that the HTTP Service is down?

*Hint:* No. Test the actual TCP/UDP/HTTP port and Service backends; ICMP is not a Service health contract.

**Q17.** What problem does EndpointSlice solve?

*Hint:* Represents sets of backend endpoints and their readiness states, letting Service/discovery/dataplane update as Pods change.

**Q18.** Does a Headless Service necessarily have a ClusterIP virtual address?

*Hint:* No. With `clusterIP: None`, DNS/discovery resolves to endpoints per semantics.

**Q19.** Do different namespaces automatically create a firewall between Pods?

*Hint:* No. Enforced NetworkPolicy or other controls are required.

**Q20.** Does default-deny ingress NetworkPolicy automatically block egress?

*Hint:* No. Ingress and Egress isolation are independent based on `policyTypes` and policies selecting the Pod.

**Q21.** A source Pod has egress-deny and the destination Pod has ingress-allow: will the flow succeed?

*Hint:* No, if the source lacks egress permission to that destination/port; when both directions are isolated, both must allow.

**Q22.** Does standard NetworkPolicy have a "last deny rule wins" model?

*Hint:* No. Policies form additive allowlists; allow rules combine via union.

**Q23.** Inside a `from` rule, what does having `namespaceSelector` and `podSelector` in the same list item mean?

*Hint:* AND: the Pod must match the label and belong to a namespace that also matches the selector.

**Q24.** What does splitting `namespaceSelector` and `podSelector` into two list items mean?

*Hint:* OR: this can broaden allowed sources unintentionally.

**Q25.** If a Pod changes its label to match a NetworkPolicy, does that count as service identity authentication?

*Hint:* No. Labels are not credentials; RBAC/admission and mTLS/API authentication are needed.

**Q26.** Why can default-deny egress break DNS?

*Hint:* DNS traffic to CoreDNS/NodeLocal DNS is not in the allowlist; identify the actual resolver and permit the exact path.

**Q27.** Does a NetworkPolicy `ipBlock` always see the same IP before and after Service DNAT/SNAT?

*Hint:* Not uniformly guaranteed across all CNIs; test the real path and avoid static Pod IPs in place of workload selectors.

**Q28.** Does a `hostNetwork` Pod have its own IP completely isolated from the node like a standard Pod?

*Hint:* No. It uses the host network namespace and sees Node IPs/ports; network security behavior differs by CNI.

**Q29.** Can a dual-stack Pod have more than one IP?

*Hint:* Yes, typically one IPv4 and one IPv6 address on the primary network when supported by the cluster.

**Q30.** Is a Pod using an extra `net1` interface via Multus automatically protected by a NetworkPolicy on `eth0`?

*Hint:* Do not assume so. Enforcement must be verified on the secondary interface/plugin.

**Q31.** When a Pod sends egress traffic to the Internet, does the external API necessarily see the Pod IP as the source?

*Hint:* No. SNAT/Node IP/NAT gateway/egress gateway can change the source address.

**Q32.** Does cloud VPC peering automatically make Pod IPs reachable from the peered network?

*Hint:* Depends on VPC-native vs. overlay, routes/firewalls, NAT, and CNI; peering never grants application authorization.

**Q33.** Why is a flow log containing only a Pod IP insufficient to attribute a past workload?

*Hint:* Pod IPs are reused; Pod UID, IPAM allocation window, namespace/Node, and `event_time` are required.

**Q34.** If a Pod receives HTTP 403, should you open up NetworkPolicy?

*Hint:* Do not jump to conclusions. An HTTP response can come from WAF/API authorization after networking and TLS succeeded.

**Q35.** When NetworkPolicy YAML looks correct but traffic is not blocked, what should you check first?

*Hint:* Whether the CNI supports/enforces policy, whether selectors match, and whether another allow policy, `hostNetwork`, NAT, or secondary paths apply.

### 19.3. Simulated Event Analysis Exercise

An `app` namespace recently had policies applied. The NOC team receives these logs:

~~~text
09:00:00Z  Pod backend-a created, podIP=10.244.1.12, UID=uid-a
09:00:05Z  Service orders-api updated EndpointSlice -> backend-a
09:01:00Z  frontend (role=client) -> backend-a TCP/8080: allow
09:01:01Z  outsider (role=unknown) -> backend-a TCP/8080: deny
09:02:00Z  Pod backend-a deleted, IP 10.244.1.12 released
09:03:00Z  Pod backend-b created, podIP=10.244.1.12, UID=uid-b
09:03:05Z  Service orders-api updated EndpointSlice -> backend-b
09:04:00Z  frontend -> orders-api Service: HTTP 403 (app-level)
09:05:00Z  NodeLocal DNSCache unavailable for one node
~~~

Answer the following:

1. Why can `10.244.1.12` appear on two Pods without indicating an IPAM collision?
2. Which Pod UID owns the flow at `09:01`, and which UID owns the Pod at `09:03`?
3. Does ingress NetworkPolicy appear to have functioned properly at `09:01`? What additional evidence is needed?
4. Is the HTTP 403 at `09:04` necessarily caused by network policy?
5. What errors might clients see from the DNS outage at `09:05`, even though the backend IP is still routable?
6. If service traffic via ClusterIP fails after Pod replacement while direct Pod IP works, what should be checked?
7. How do you ensure `backend-a`'s permissions are not implicitly transferred to `backend-b` just because their IPs match?

**Guided answer:** Pod IPs can be reused **after the previous Pod's IP is released**; UID/time and workload labels/identity must be kept distinct. The allow/deny at `09:01` demonstrates partial enforcement if CNI logging is accurate, though policy selectors, source egress, and negative coverage should also be checked. HTTP 403 signals application/gateway authorization, not necessarily network policy. A DNS failure can break Service name resolution; EndpointSlice and dataplane state should also be inspected during Pod replacement.

## 20. Summary

- **The Pod is the fundamental networking unit** in standard Kubernetes. Multiple containers **in the same Pod** share a network namespace, IP address, loopback, and TCP/UDP ports; **different Pods** have separate addresses and network namespaces.
- "**One IP per Pod**" is a simplified model: dual-stack Pods can have IPv4 + IPv6, secondary networks add extra IPs, and `hostNetwork` uses the node's network. Do not treat it as an absolute rule across all configurations.
- **Pod IPs are not durable application identities**: rollouts, rescheduling, or sandbox lifecycles can change IPs; **Service DNS/ClusterIP/EndpointSlice** provide a more stable logical entry point.
- **CNI and IPAM** coordinate to create network sandboxes, assign IPs/routes, and connect Pods. Cross-node traffic may traverse **overlays, routed underlays, cloud VPC-native paths, or eBPF dataplanes** depending on the product.
- **Overlay encapsulation does not encrypt by default**, and a Pod with a private IP is not automatically unreachable from peered networks, VPNs, or the Internet depending on routing and firewalls.
- **Service, DNS, Ingress/Gateway, and NAT** handle service discovery, translation, and exposure; they **do not replace NetworkPolicy or application authorization**.
- **Standard NetworkPolicy** is an **additive allowlist** using Pod/namespace selectors and Ingress/Egress directions; it does not inherently provide ordered deny rules, L7 WAF, TLS/mTLS, or uniform host policy across all CNIs.
- **Default-deny** only works when enforced by the CNI; essential dependencies such as DNS/metrics/APIs must be narrowly permitted and both allow and deny cases tested. **Source egress + destination ingress** both matter.
- **`hostNetwork`, secondary network interfaces, NAT, dual-stack, and direct Pod IP traffic** are paths that can bypass naive policy assumptions; validate with live traffic and matching security controls.
- **Identity, mTLS, RBAC, admission, Pod Security, and cloud IAM** complement network controls; never treat a Pod IP or label as proof of authenticated identity.
- **Strong observability** requires CNI/flow, IPAM, DNS, Service/EndpointSlice, cloud routing, and application audit logs tied to **Pod UID and `event_time`** to avoid misattributing reused IPs.
- The security goal is not just assigning an IP to every Pod, but **knowing which Pod can connect to which service, on which port, over which path, with what identity and permissions**, and having proof when an unauthorized connection is denied.
