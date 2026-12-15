# Container-to-Container Communication: Traffic Flows, Segmentation, and Container Network Security

An e-commerce application consists of the containers `frontend`, `orders-api`, `payment-worker`, and `database`. They run on a single Docker host or across multiple Kubernetes nodes. The application needs `frontend` to call `orders-api`, `orders-api` to access the database, and `payment-worker` to call an approved payment service. However, if every container can connect to every other container, a vulnerability in `frontend` can become a stepping stone to probe the database, metadata service, or administrative APIs outside its responsibilities.

**Container-to-container communication** is the exchange of data between processes running in different containers through mechanisms such as TCP/UDP sockets, loopback, virtual Ethernet (veth), bridges, routing, overlay networks, service discovery, and proxies. How packets travel from source to destination depends on **whether the containers share a network namespace**, whether they run on the same host or different hosts, Docker/Compose vs Kubernetes, the CNI plugin, and the policies being enforced.

Within the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson connects knowledge of segmentation, firewalls, VPNs, IDS/IPS, DNS, connection authentication, cloud networking, and intrusion monitoring to **east–west** communication between workloads. The goal is not to block all communication, but to **permit strictly necessary flows and verify authorization at both the network and application layers**.

After completing this lesson, you will be able to:

1. Explain **Linux network namespaces**, veth pairs, bridges, routing, port publishing, and the differences between communicating via `localhost`, Pod IP, Service IP, and hostname.
2. Distinguish **Docker default bridge, user-defined bridge, and Compose networks** from **Kubernetes Pod/Service/CNI** networking.
3. Trace a container → container request on the same node and across nodes, including DNS, NAT, conntrack, overlay/encapsulation, and policy enforcement.
4. Design **default-deny ingress/egress**, then open strictly required applications and ports using **Kubernetes NetworkPolicy** within the scope supported by the CNI.
5. Recognize the limitations of standard NetworkPolicy: primarily L3/L4, additive policies, does not automatically encrypt or authenticate users, and does not replace a service mesh/mTLS.
6. Protect container ↔ database, container ↔ internal service, and container ↔ external service communication using firewalls, TLS/mTLS, workload identity, and DNS/egress policies.
7. Detect boundary-bypass paths such as `hostNetwork`, `hostPort`, NodePort, privileged containers, public services, metadata services, and overlay misconfigurations.
8. Diagnose failures in DNS, sockets, Service endpoints, routing, NetworkPolicy, CNI, TLS, and application authorization without disabling firewalls to test.
9. Build a lab to test **allowed flows** and **mandatory denied flows**, observe telemetry, and establish an incident response runbook.

> **Example scope:** The names `frontend`, `orders-api`, `database`, IP addresses, and images in examples are illustrative documentation. YAML/CLI examples may need adjusted namespaces, labels, images, ports, and policies to run in an authorized cluster. Never apply policy-changing tests or overly broad networks to production without review, canary rollout, and a rollback plan.

## 1. Why Is Container-to-Container Communication a Security Boundary?

A container system may consist of hundreds of microservices and sidecars. Container counts shift continuously due to autoscaling, rolling deployments, rescheduling, or short-lived jobs. IP addresses, ports, and DNS records can change on every deployment, while applications still need to communicate with the right services.

```mermaid
flowchart LR
    U["Client"] --> I["Ingress / API Gateway"]
    I --> F["Frontend Pod / Container"]
    F -->|"HTTPS/HTTP API"| A["Orders API"]
    A -->|"DB protocol"| D["Database"]
    A -->|"Async message"| Q["Queue"]
    W["Payment worker"] --> Q
    W -->|"Approved HTTPS"| P["Payment provider"]
    X["Compromised frontend"] -. "Must DENY" .-> D
    X -. "Must DENY" .-> W
```

If `frontend` is compromised, an attacker can attempt to use it as a **trusted internal starting point inside the container network**. In an unsegmented model, that container may have routes to the DB, queue, or node management interfaces despite having no business need for them.

### 1.1. Questions to Distinguish

| Question | Responsible Layer | Common Misconception |
|---|---|---|
| Do two processes share a network namespace? | Linux runtime/Pod configuration | Two containers always equal two isolated network boundaries by default |
| Which interface/bridge/overlay does the packet traverse? | CNI/Docker network/kernel routing | All containers pass through a single central firewall |
| What address does `orders-api` resolve to? | DNS/service discovery | Successful DNS resolution means traffic is allowed |
| Is the source allowed to call destination TCP/8080? | Network policy/firewall/SG | A Service existing means every source may access it |
| Does the target server have the right identity? | TLS/mTLS/certificate verification | Private IP means the service is trustworthy |
| Is the user/service permitted to call this API? | IAM/OAuth/app authorization | NetworkPolicy allow means the request is authorized |
| Why was communication rejected? | Policy, route, listener, TLS, application | A TCP timeout is always a firewall error |

### 1.2. Two Axes to Observe

- **North–south traffic:** traffic entering or leaving the workload environment, such as Internet → ingress → frontend or API → external payment service.
- **East–west traffic:** traffic between workloads/services, whether in the same cluster, across namespaces, across subnets, or across hybrid networks.

Network segmentation must control **both**. Protecting only Internet ingress with a WAF while leaving all east–west flows open still leaves attackers numerous lateral movement paths once a single service is compromised.

### 1.3. Zero Trust Model at the Workload Level

For an internal connection to be considered valid, it should pass multiple independent checks:

```text
Source workload identity
    + valid network reachability
    + permitted by L3/L4 policy
    + TLS/mTLS peer verification if required
    + authentication/authorization at the application
    + audit logging and anomaly detection
```

**NetworkPolicy does not establish user identity and does not encrypt payloads.** Conversely, mTLS does not stop a service holding a valid certificate from calling the wrong API or accessing data outside its role. Both sets of controls must complement each other.

## 2. Linux Network Namespaces: The Foundation of Container Networking

A **network namespace (netns)** isolates a set of Linux networking resources including network interfaces, IPv4/IPv6 addresses, route tables, sockets, appropriately scoped network firewall state, and port bindings. Each namespace can have its own loopback interface.

### 2.1. Containers and Processes

A container is fundamentally a group of processes managed using namespaces, cgroups, and other runtime mechanisms. **Not every container always has its own network namespace**:

- Two independent containers in a standard Docker bridge have separate netns.
- A container can use `--network host` and share the host's network namespace.
- Docker allows a container to join another container's network namespace in supported modes.
- **Containers inside the same Kubernetes Pod typically share a single network namespace and the same Pod IP**.

Therefore, **container boundaries**, **Pod boundaries**, and **host boundaries** are not identical.

### 2.2. Veth Pairs and Linux Bridges

A common model on the same host:

```mermaid
flowchart LR
    subgraph C1["Container A netns"]
        A["eth0: 172.20.0.2"]
    end
    subgraph H["Linux host"]
        V1["veth peer A"] --- B["Bridge br-app"]
        V2["veth peer B"] --- B
    end
    subgraph C2["Container B netns"]
        D["eth0: 172.20.0.3"]
    end
    A --- V1
    V2 --- D
```

When container A opens TCP to B, the Linux kernel uses routing, ARP/neighbor discovery, veths, bridges, or appropriate forwarding mechanisms. On standard bridge networks, packets do not need to leave the physical host.

**This is one sample path, not every packet in every CNI passing through a Linux bridge.** Some CNIs use L3 routing, eBPF datapaths, macvlan/ipvlan, OVS, or hardware offload.

### 2.3. Loopback `127.0.0.1` and `::1`

For two containers in **two separate network namespaces**, A's `127.0.0.1` points to **A itself**, not B. Calling B requires a service name/address or a shared networking mechanism.

In a Kubernetes Pod containing `app` and `sidecar`, they typically share the Pod netns and can communicate via `localhost`:

```text
Pod IP = 10.244.1.17

app container:
  listens on 127.0.0.1:8080

sidecar container (same Pod):
  connects to 127.0.0.1:8080
```

**Warning:** Containers in the same Pod share the TCP/UDP port space: two processes cannot bind the same address:port under the same socket conditions. Never treat `localhost` as a network security boundary between a sidecar and an app.

### 2.4. Port Binding and IP Binding

An application listening on `127.0.0.1:8080` accepts only connections matching loopback inside its netns. Listening on `0.0.0.0:8080` means listening on appropriate local IPv4 addresses and **does not automatically grant Internet/public exposure**. Routing, network policies, host firewalls, port publishing, and LBs still govern external reachability.

Example:

```text
App binds 127.0.0.1:8080:
  Same netns via loopback → can connect
  Other Pod/container via Pod IP → normally cannot reach this listener

App binds 0.0.0.0:8080:
  Pod IP:8080 → reachable if CNI/network policy permits
  Internet → only if a public path and corresponding policy exist
```

Do not use `0.0.0.0` binding as the sole indicator of public exposure. Conversely, when a container has a public port mapping, test whether forwarded traffic actually reaches the listener inside the container netns.

## 3. Docker Networking: Bridges, DNS, and Port Publishing

Docker provides multiple network drivers/modes, with **bridge networking** common on a single host. Understand how **user-defined networks** differ from Docker's **default bridge network**.

### 3.1. Default Bridge vs User-Defined Bridge

| Characteristic | Docker Default `bridge` | User-Defined Bridge |
|---|---|---|
| Network namespace isolation | Each container normally gets its own netns | Same |
| Intra-network connectivity | Available per semantics/daemon config | Available per network configuration |
| Container-name DNS | Lacks the same automatic name resolution as user-defined bridges | Docker embedded DNS/service-name resolution supported |
| Membership management | Affected by default network behavior | `docker network connect/disconnect`, Compose networks |
| Service-based segmentation | Easy to mix unrelated containers | Multiple bridge networks can separate flows |
| Network security | Does not replace app auth/TLS | Also does not replace app auth/TLS or host firewalls |

A container on the same user-defined bridge can connect to **bound, reachable application ports** of another container without publishing ports to the host. Port publishing primarily creates a **host/external → container** path.

### 3.2. Safe Experiment: Container Names and Internal Ports

On an authorized Docker lab host:

```bash
# Create a dedicated user-defined bridge for the lab.
docker network create lab-app-net

# Run a test web container attached only to this network.
docker run -d --name lab-web \
  --network lab-app-net \
  nginx:alpine

# A temporary client on the same bridge can call the container by name.
docker run --rm --network lab-app-net \
  curlimages/curl:8.11.1 \
  -I --max-time 5 http://lab-web:80/
```

Image tags are illustrative only; run only after verifying image sources, digests, and your organization's supply-chain policies. These commands create containers/networks in a lab and may pull images from registries; **never run on production hosts**.

Here `lab-web` is a Docker DNS name for a member of the relevant network, **not a cryptographically verified identity**. Another container on the same network must still be constrained by segmentation, application auth, or service-level controls.

### 3.3. Port Publishing Is Not Internal Communication

```bash
# Example binding to host loopback purely for host testing.
docker run -d --name lab-web-local \
  --network lab-app-net \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Meaning: Docker configures a host port mapping from `127.0.0.1:18080` to container port `80` per host/daemon capabilities. This differs from another container calling `http://lab-web-local:80` within the same network.

Using `-p 8080:80` without specifying a host IP can bind/publish the port across multiple host interfaces per Docker daemon and IP-family settings, creating unexpected exposure. Inspect with `docker ps`, `docker port`, `ss`, and host firewall checks.

**Do not rely solely on a host firewall rule to assume Docker port publishing is blocked** if Docker installs NAT/forwarding rules with different precedence. Check the packet path and active rules for your exact version and environment.

### 3.4. A Container on Two Different Bridge Networks

```text
frontend bridge:  frontend, api-gateway
backend bridge:   api-gateway, orders-api, database
```

An `api-gateway` container attached to both networks can act as an intermediary. However, belonging to two networks **does not mean Docker automatically turns it into an L3 router**; traffic passes via an application proxy, or if IP forwarding/privileges are configured appropriately, unintended paths can arise.

**Bridge network separation reduces reachability**, but root/admin on the host, privileged runtime settings, or a gateway container can alter that assumption. Protect the Docker daemon socket and host privileges.

### 3.5. Docker Compose: Explicit Frontend/Backend Separation

```yaml
# compose.yml - illustrative architecture; build real images before running.
services:
  web:
    image: registry.example.test/demo-web:1.0.0
    networks:
      - frontend
    ports:
      - "127.0.0.1:8080:8080"

  api:
    image: registry.example.test/demo-api:1.0.0
    networks:
      - frontend
      - backend
    environment:
      DATABASE_HOST: database

  database:
    image: registry.example.test/demo-db:1.0.0
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

`backend` sets `internal: true` to restrict external connectivity per Docker/Compose semantics. **It is not proof against every exfiltration path or a compromised dual-homed/host container**; verify actual routing, DNS, policies, and application proxies. The images are placeholders; the example does not deploy a complete database or protect credentials.

In this example:

- `web` and `api` can communicate on the `frontend` network if the app listens on the right port.
- `api` and `database` share `backend`.
- `web` **has no automatic direct path** to the `database` name/IP simply from being in the same Compose project; check network memberships and any host/external paths.
- If the `api` app is compromised, an attacker can exploit the permissions `api` already holds toward the DB. Database authentication and least privilege are still required, not just bridge isolation.

### 3.6. Docker `host`, `none`, `overlay`, `macvlan`/`ipvlan`

| Network Mode/Driver | Characteristics | Risks to Evaluate |
|---|---|---|
| `bridge` | Connects containers on the same host via bridge/routing | Port publishing, overly broad shared networks |
| `host` | Container uses the host's network namespace | Reduces network isolation; can bind host ports and reach host services |
| `none` | No standard external network interfaces set up by Docker; usually retains loopback | Does not block IPC channels, shared volumes, or host privileges |
| Overlay | Connects workloads across multiple nodes where supported by the platform | Underlay reachability, encapsulation, encryption, and control plane |
| `macvlan`/`ipvlan` | Containers get specialized L2/L3 configs on the underlay | Can expose direct LAN reachability outside bridge/NAT assumptions |

Never adopt `host` networking merely to "fix DNS" without evaluating the loss of isolation. Switching network modes often changes **trust boundaries, port management, firewall policies, and observability**.

## 4. Kubernetes Network Model: The Pod Is the Basic Addressable Unit

Kubernetes normally assumes each **Pod has its own IP address**, containers in the same Pod share a network namespace, and Pods can communicate over the CNI-provided network. **Service IP/DNS** adds a more stable name and entry point than ephemeral Pod IPs.

### 4.1. Containers in the Same Pod

```mermaid
flowchart LR
    subgraph POD["Pod orders-api — 10.244.1.17"]
        APP["App container<br/>127.0.0.1:8080"]
        SIDE["Sidecar proxy<br/>127.0.0.1:15001"]
        APP <-->|"loopback / same netns"| SIDE
    end
    CLI["Other Pod"] -->|"10.244.1.17:8080 if permitted"| APP
```

**Important:** Standard NetworkPolicy selects **Pods** by labels, not individual containers inside a Pod. It is not the right tool for enforcing L3/L4 allow/deny between `app` and `sidecar` sharing the same network namespace and loopback. When strong isolation between two workloads is required, place them in **separate Pods** and apply appropriate policies.

### 4.2. Same-Node Pod-to-Pod

```text
Pod A netns
  | veth
Host / node datapath (bridge, L3, OVS, or eBPF)
  | veth
Pod B netns
```

There is not necessarily NAT between two Pod IPs. The CNI determines routing, address allocation, and where network policy is enforced. Packets may traverse a Linux bridge or be forwarded by another mechanism depending on the plugin; do not expect to see every packet in `iptables` on every node.

### 4.3. Cross-Node Pod-to-Pod

```mermaid
flowchart LR
    subgraph N1["Node 1"]
        A["Pod A<br/>10.244.1.10"]
        C1["CNI dataplane"]
        A --> C1
    end
    subgraph N2["Node 2"]
        C2["CNI dataplane"]
        B["Pod B<br/>10.244.2.20"]
        C2 --> B
    end
    C1 -->|"routed / overlay tunnel / cloud-native path"| C2
```

Implementations may use:

- Direct routing of Pod CIDRs over the underlay/cloud network.
- VXLAN/Geneve or other overlay encapsulation between nodes.
- eBPF datapaths for routing and service load balancing.
- Cloud-native IP allocation tying Pod IPs directly to VPC/VNet addressing and routing.

**Encapsulation does not mean encryption.** VXLAN transports L2/L3 frames over an underlay without encrypting payloads. If your threat model requires confidentiality between nodes or workloads, evaluate WireGuard/IPsec underlay/overlay encryption, TLS/mTLS, or equivalent product features.

### 4.4. Pod IPs Are Ephemeral

Pods are replaced during rolling updates or rescheduling, resulting in new IPs. Never hardcode Pod IPs into applications. Use:

- **Kubernetes Service + DNS name** for selector-backed Pod groups.
- StatefulSet/headless Services when per-replica hostnames/identities are required.
- Appropriate service discovery/controllers when endpoints are external or selectorless.
- Workload identity and TLS server names to verify targets.

An IP is a routing address, **not proof that an application is connecting to a trusted workload**.

## 5. Kubernetes Services, EndpointSlices, and DNS: Stable Names, Dynamic Backends

A Service gives a set of Pods a **logical access point**, typically a DNS name and ClusterIP. Actual endpoints shift as Pods are added, removed, crash, or scale.

### 5.1. Pod IP, ClusterIP, DNS Name

Example:

```text
Namespace: commerce

Service name: orders-api
DNS (typical): orders-api.commerce.svc.cluster.local
Service ClusterIP: 10.96.40.10
Service port: 80
Target port: 8080

Ready endpoints:
  Pod orders-a: 10.244.1.17:8080
  Pod orders-b: 10.244.2.18:8080
```

In a typical setup, the source Pod calls `orders-api.commerce.svc.cluster.local:80` so the Kubernetes service datapath selects a healthy backend. IPs are illustrative only; pod CIDRs, service CIDRs, and the cluster DNS domain are **configured per cluster** and are not always `cluster.local`.

### 5.2. Path of a Request

```mermaid
sequenceDiagram
    participant A as Frontend Pod
    participant DNS as Cluster DNS
    participant S as Service datapath
    participant B as Orders Pod
    A->>DNS: Resolve orders-api.commerce.svc.cluster.local
    DNS-->>A: Service address (depends on service type)
    A->>S: TCP connection to Service VIP:80
    S->>B: Route/translate toward selected endpoint:8080
    B-->>A: Application response through datapath
```

This diagram is **conceptual**; there is not necessarily a standalone "Service datapath" process sitting in the middle. Depending on the environment, kube-proxy may use iptables/IPVS/nftables for that version, or a CNI/eBPF datapath may perform service forwarding. Do not assume every flow undergoes DNAT at the exact same point in the stack.

### 5.3. EndpointSlice and Readiness

Kubernetes EndpointSlices provide endpoint metadata for Services. States such as ready, terminating, or serving (depending on features) help controllers and dataplanes handle Pod changes.

A Pod may be:

- Not ready yet because startup or readiness probes have not passed.
- **Terminating**, and removed from selection for new traffic per policy.
- Moved to a new node/IP upon rescheduling, updating EndpointSlices.

**Successful Service DNS resolution does not guarantee healthy endpoints exist.** When a Service lacks eligible endpoints, clients may encounter timeouts, connection refused, or proxy errors depending on datapath and client.

### 5.4. Service Types and Exposure

| Service Type/Mechanism | Typical Purpose | What Must Be Checked |
|---|---|---|
| `ClusterIP` | Service address for in-cluster access per network model | Does not mean all workloads are authorized; policies still needed |
| `Headless` (`clusterIP: None`) | DNS can publish Pod endpoints directly | Client chooses endpoint; review readiness/TTL/caching |
| `NodePort` | Exposes service on a node port where supported | Node firewall, external routes, source-IP handling, access restrictions |
| `LoadBalancer` | Cloud/cluster controller provisions an LB per config | Public vs internal type, SG/firewall, IP families, annotations |
| `ExternalName` | DNS alias to an external name | DNS resolution and network egress still needed; no proxying or TLS verification |
| Ingress/Gateway API | HTTP/TLS ingress routing at the appropriate layer | Controller-specific exposure, TLS, WAF, and app authorization |

**ClusterIP is not a firewall policy.** If a Pod can route to the Service VIP and is not blocked by NetworkPolicy or another firewall, it can send requests regardless of namespace name. Conversely, traffic arriving via `NodePort` or `LoadBalancer` introduces different NAT/SNAT paths and policy enforcement points.

### 5.5. DNS Scope and Service Identity

In many clusters, Pods in the same namespace can use the short name `orders-api`, whereas cross-namespace callers use `orders-api.commerce` or the FQDN. However, DNS search paths, `ndots`, host aliases, and custom DNS policies can alter behavior.

**A DNS name is not a cryptographic identity.** If an app calls `https://orders-api.commerce.svc.cluster.local`, it must still verify the certificate/server identity or use appropriate service identity/mTLS. If the app uses plain HTTP, NetworkPolicy does not encrypt the payload.

## 6. CNI Plugins and Datapaths: Where Are Policies Enforced?

**Container Network Interface (CNI)** is the specification/mechanism for configuring container/pod sandbox networking; each implementation sets up IPs, veths, routes, overlays, network policies, and other components according to its capabilities.

### 6.1. Layers Along the Packet Path

```text
Application socket
    ↓
Pod/container network namespace
    ↓
Virtual interface / veth / selected CNI datapath
    ↓
Node networking and policy enforcement
    ↓
Direct route OR overlay tunnel OR cloud fabric
    ↓
Destination node/network namespace
    ↓
Destination process socket
```

No single path is mandated across all clusters. With an eBPF dataplane, some steps are handled differently or bypass the Linux iptables chains operators expect to inspect. With cloud VPC-native CNIs, Pod IPs may appear directly in VPC addressing; with overlays, the underlay may see only **node IPs** and encapsulated payloads.

### 6.2. NetworkPolicy API vs CNI Enforcement

Kubernetes provides the `NetworkPolicy` API object. However, **a cluster CNI/plugin or network must actually enforce NetworkPolicy**; otherwise, YAML creation succeeds without blocking traffic as expected.

Distinguish:

- **NetworkPolicy accepted by API server:** syntactically valid manifest.
- **CNI supports enforcement:** dataplane implements that rule type and traffic scope.
- **Policy is actively effective:** endpoints are selected by labels/namespaces and packet paths traverse the enforcement point.
- **Security objective verified:** denied traffic genuinely fails to reach the target across all relevant paths.

For example, Kubernetes can store policy objects even when a minimal CNI does not support policy enforcement; `kubectl get networkpolicies` will still list the YAML. **Never mark segmentation complete simply because the API resource exists.**

### 6.3. eBPF, iptables, IPVS, and Flow Tracing

Implementations may use:

- Netfilter/iptables or nftables for filtering, NAT, and Service IP load balancing.
- IPVS for certain service load-balancing models.
- eBPF maps/programs for policy, routing, load balancing, and flow telemetry.
- OVS/virtual switches or cloud security controls depending on the networking model.

Where operators look for drop logs/counters, active connections, and policy IDs differs accordingly. `iptables -L` **is insufficient verification** on clusters using eBPF or flow offload. Rely on the CNI's official tooling and **positive/negative traffic test** results.

### 6.4. Standard NetworkPolicy Does Not Cover Every Feature

Advanced CNIs may add L7 policies (HTTP methods/paths), FQDN-based egress, DNS policies, cluster-wide policies, or host endpoint policies via **custom CRDs**. Those features are not automatically present when using only standard Kubernetes `networking.k8s.io/v1` NetworkPolicy.

When portable policies are needed, stick to **standard L3/L4** fields and document non-standard requirements clearly. Do not import one CNI's CRD YAML into a cluster running a different CNI and expect enforcement.

## 7. Kubernetes NetworkPolicy: Selecting Pods and Traffic Directions

NetworkPolicy is a key tool for restricting connections between Pods by selectors, IP blocks, protocols, and ports within its defined scope.

### 7.1. Three Main Components

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-example
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Interpretation:

1. `metadata.namespace` sets the **namespace of the policy and of the Pods selected by `spec.podSelector`**.
2. `spec.podSelector` selects **destination Pods** labeled `app=orders-api`.
3. `policyTypes: [Ingress]` causes selected Pods to **become isolated for ingress** governed by applicable NetworkPolicies.
4. `ingress[].from[].podSelector` **without `namespaceSelector`** selects only Pods in the **same namespace** `commerce` labeled `app=frontend`.
5. `ports` allows only TCP port `8080`.

This does **not** mean the app authenticates users, backend TLS is enabled, or frontend cannot call other destinations. To restrict outbound traffic from frontend, write an **egress policy selecting frontend**.

### 7.2. Default Allow When No Matching Policy Selects a Pod

Under standard Kubernetes NetworkPolicy, a Pod is **not isolated** for ingress/egress unless at least one NetworkPolicy selects it and declares that direction; traffic remains allowed **at the NetworkPolicy layer**, though external routing/firewalls may still block it.

Once a NetworkPolicy selects a Pod to isolate ingress, traffic to that Pod is allowed only if **at least one applicable NetworkPolicy** has an ingress rule permitting that flow, alongside controls outside NetworkPolicy scope.

**Do not infer from "creating any NetworkPolicy" that all Pods in the namespace are default-denied.** Always check `podSelector`, `policyTypes`, and actual directions.

### 7.3. NetworkPolicies Are Additive

Suppose two policies select `orders-api`:

```text
Policy A: allow frontend → orders-api TCP/8080
Policy B: allow monitoring → orders-api TCP/9090
```

The logical result is the **union of allowed traffic**, not the later policy overwriting the earlier one. Standard Kubernetes NetworkPolicy **has no high-precedence deny rules** like ordered ACLs; narrowing permissions requires editing or removing overly broad allow rules and designing proper isolation.

### 7.4. Ingress and Egress Are Evaluated Independently at Both Ends

If a source Pod is egress-isolated and a destination Pod is ingress-isolated, a flow must:

1. Be permitted by the **source's egress policy**.
2. Be permitted by the **destination's ingress policy**.
3. Have functioning DNS, routing, Service forwarding, CNI datapath, and listener.

One-sided permission does not override a denial on the other side. Return traffic for an established allowed connection is normally permitted via connection tracking in the datapath, though handling of specific traffic types, ICMP, and host/node traffic varies by CNI.

### 7.5. Policy Reasoning Table

| Source Egress Isolation | Destination Ingress Isolation | Condition |
|---|---|---|
| No | No | Not blocked by standard NetworkPolicy on either side; may still be blocked elsewhere |
| Yes | No | Requires source egress allow |
| No | Yes | Requires destination ingress allow |
| Yes | Yes | Requires **both egress allow and ingress allow** |

A policy applied to a Pod **does not automatically apply to other Pods**, VMs, or managed databases. For external destinations, source egress policies and external firewalls/service auth must be verified independently.

## 8. Default-Deny NetworkPolicy Followed by Required Allows

**Deny by default** shrinks the lateral movement surface, but only works if the CNI supports it and legitimate exceptions for DNS, monitoring, identity, service mesh, and controller health checks are designed properly.

### 8.1. Default-Deny Ingress/Egress for a Namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

`podSelector: {}` selects **all Pods in the `commerce` namespace**. With no `ingress`/`egress` allow rules, Pods are isolated in both directions under the NetworkPolicy model.

**Never apply this directly to production without preparing required allowances.** DNS, monitoring, telemetry, service mesh control planes, external identity/registry APIs, or health checks can break. Node/host/loopback traffic also has Kubernetes/CNI-specific exceptions and scopes; do not claim `default-deny-all` blocks every path unconditionally.

### 8.2. Allow Frontend → Orders API Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Because default-deny selects **both frontend and orders**, this rule allows only **`orders-api` ingress**; it **does not yet allow `frontend` egress**. To complete the flow, create a matching egress allow rule.

### 8.3. Allow Frontend Egress to Orders API

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

Combining both manifests permits **frontend Pod → orders-api Pod:8080** within the same namespace when Pods carry matching labels and the CNI enforces policies.

**Note on Services:** frontend commonly calls a Service port such as `orders-api:80`, which the datapath translates to target Pod port `8080`. At the stage where NetworkPolicy is evaluated, destination IP and port **may be evaluated before or after Service NAT depending on the CNI/implementation**, especially with `ipBlock`. Do not assume a policy with `port: 8080` behaves identically on Service VIP port 80 across every datapath. Use verifiable Service/target ports, align ports where feasible to avoid confusion, and **test the live flow** on your active CNI.

### 8.4. Cross-Namespace Selection Example

Suppose a metrics collector in namespace `observability` needs to scrape orders API over TCP/9090.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-metrics-from-observability
  namespace: commerce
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
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: collector
      ports:
        - protocol: TCP
          port: 9090
```

`namespaceSelector` and `podSelector` appear **in the same list item under `from`**, expressing **collector Pods inside the observability namespace** (AND). Writing them as **two separate list items** creates a union (OR): all Pods in the selected namespace **or** matching Pods in the policy's own namespace, which is broader than intended.

`kubernetes.io/metadata.name` is an automatic namespace label on supported Kubernetes versions; still verify your cluster's labels and **who has permission to modify namespace/pod labels**.

### 8.5. Caution with `ipBlock`

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 10.20.30.0/24
    ports:
      - protocol: TCP
        port: 5432
```

`ipBlock` uses CIDR/IP prefixes, suitable for certain external destinations or static IP ranges. **Do not rely on volatile Pod IPs or an entire Pod CIDR by default**, because pod addressing/routing, NAT, and CNI semantics vary.

In some implementations, NetworkPolicy enforcement for `ipBlock` occurs before or after destination NAT, particularly involving Service IPs, NodePorts, or egress gateways. Test from the actual source Pod to the real destination rather than guessing from CIDRs in manifests alone.

## 9. DNS Egress and Cross-Namespace Service Access

One of the most frequent issues after enabling default-deny is that applications suddenly report **failing to resolve Service names**, even when policies to business ports look right.

### 9.1. DNS Requests Are Network Traffic Too

A Pod must contact a DNS resolver to look up `orders-api.commerce.svc.cluster.local`. In Kubernetes, CoreDNS or an equivalent resolver normally serves cluster DNS; some setups use **NodeLocal DNSCache**, a DNS proxy, or a custom resolver.

```text
Frontend Pod
   ├── UDP/TCP 53 → DNS server (may be CoreDNS or a node-local proxy)
   └── TCP/8080   → Orders Pod (after resolution)
```

When a Pod is egress-isolated, you must grant access to the **cluster's actual DNS target** on the proper protocol/port. Never assume DNS always resides in `kube-system`, carries `k8s-app=kube-dns`, or goes directly to a ClusterIP rather than a link-local node-local DNS listener.

### 9.2. Illustrative DNS Policy (Do Not Apply Without Verifying Labels)

In a lab cluster where CoreDNS Pods live in `kube-system` with label `k8s-app: kube-dns`, a policy might look like:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-dns
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: frontend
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
```

**Verify:**

- Are the DNS server's namespace and Pod labels actually accurate?
- Does the CNI match Pod selectors properly when egress targets the `kube-dns` **Service IP** and undergoes DNAT?
- Does DNS go through a **node-local daemon** instead of CoreDNS Pods?
- Are different ports/protocols used (DNS-over-TLS or a custom resolver)?
- Are DNS caching, retries, or fallback resolvers outside policy occurring?

If queries go to a DNS IP not belonging to the selected Pods, this policy **will not permit** queries as expected. Adjust target/scope only after observing live traffic; avoid temporarily opening UDP/TCP 53 to the entire Internet.

### 9.3. Cross-Namespace Service Access

Suppose frontend is in namespace `web` and `orders-api` is in `commerce`. An inbound rule for `orders-api` allowing only Pods in `web` labeled `app=frontend`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-web
  namespace: commerce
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
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

If `web` Pods are also egress-isolated, a matching egress allow policy is needed **in namespace `web`** selecting frontend and targeting the orders Pod/namespace. A policy in namespace `commerce` **cannot grant egress permissions to source Pods in `web`**.

### 9.4. Namespace Isolation Differs from Tenant Isolation

`Namespace` is useful for administrative grouping and selector scoping. However:

- Namespaces **do not block traffic** between Pods automatically.
- NetworkPolicies must select the exact Pods, namespaces, and traffic directions.
- Anyone with permissions to modify labels, NetworkPolicies, or Pod specs inside a namespace can alter match conditions.
- Overly privileged workloads or node-level access can bypass normal policy assumptions.
- Multi-tenant clusters with strict security requirements also need RBAC, Pod Security, admission policies, node isolation, and potentially separate clusters.

## 10. Container → Database, Queue, and External Service Communication

Microservices rarely call only in-cluster Services; they also reach **databases, queues, object storage, cloud APIs, or partner services**. Controlling these flows is part of inter-workload security even when the target is not a Kubernetes container.

### 10.1. Sample Flows

```mermaid
flowchart LR
    F["Frontend Pod"] -->|"TCP/8080"| A["Orders Pod"]
    A -->|"TCP/5432 + TLS"| D["Managed PostgreSQL"]
    A -->|"TCP/5671 + TLS"| Q["Message Broker"]
    A -->|"HTTPS/443 via egress policy"| P["Partner API"]
    F -. "DENY" .-> D
    F -. "DENY" .-> Q
```

A standard policy can specify an **exact destination IP range, protocol, and port** when the target is external to the cluster. However, **standard NetworkPolicy has no FQDN selector** and does not verify TLS certificates or database permissions.

### 10.2. Changing Database Addresses

Managed databases often have hostnames whose IPs change during failover, maintenance, or private endpoint updates. An egress `ipBlock` pinned to a single IP can:

- Break service connectivity when the DB fails over to another IP.
- Force operators to open a wider CIDR than necessary.
- Be bypassed if the DB exposes a public endpoint or unexpected route.

Consider cloud firewall/service endpoint controls, CNIs with **FQDN policies** if supported, egress proxies, or private endpoints per architecture. Regardless of method, always enforce **TLS server identity** and managed database authentication.

### 10.3. Source IP Is Not User/Service Identity

When traffic traverses kube-proxy, a NAT gateway, or an egress gateway, the database may see the node or NAT IP rather than the Pod IP. When multiple Pods share a source IP, IP-based DB firewalls are only one layer and **cannot distinguish individual workloads**.

Combine:

- NetworkPolicy/SGs/firewalls restricting network paths.
- Appropriate workload identities, managed identities, or service accounts.
- TLS/mTLS certificates or access tokens.
- Database roles restricted to minimum required SQL privileges.
- Audit events tying application, service identity, and request ID together.

### 10.4. Egress via an HTTP Proxy

A Pod can route outbound calls through an HTTP CONNECT proxy or egress gateway:

```text
Orders Pod → Egress Proxy → Approved Partner API
```

A proxy provides visibility and destination/hostname enforcement within the TLS/HTTP scope it handles. However:

- Pods must have **no direct bypass path** to the Internet when policy mandates the proxy.
- The proxy must authenticate the source or enforce reliable workload policies.
- If TLS terminates at the proxy, clearly document trust boundaries and handling of secrets/data.
- DNS, HTTPS SNI, HTTP CONNECT, and IPv6 require consistent policies.
- A proxy does not replace partner-side OAuth/API authorization.

## 11. mTLS and Service Identity in Pod-to-Pod Communication

Kubernetes NetworkPolicy primarily determines **who can open a connection at the network layer**. For sensitive data, systems also need **TLS/mTLS** between services to protect payload confidentiality and verify peer identity.

### 11.1. One-Way TLS vs mTLS

| Mechanism | Who Presents a Certificate | Goal | Limitations |
|---|---|---|---|
| HTTPS/TLS | Server presents certificate; client verifies | Encrypt channel and authenticate destination | Does not authenticate the calling service by default |
| mTLS | Both sides present certificates | Authenticates both caller and callee via PKI | Does not grant per-API permissions automatically |
| NetworkPolicy | Selects allowed source/destination/protocol/port | Reduces reachability and lateral movement | Does not encrypt or validate user/app payloads |
| OAuth/OIDC/API auth | App/IdP verifies tokens or sessions | User/service authorization | Does not replace network firewalls or peer transport security |

**mTLS does not fix missing business authorization.** If `frontend` holds a valid certificate yet is unauthorized to call `POST /admin/delete-all`, the application or policy layer must reject it even though the TLS handshake succeeded.

### 11.2. Certificate Identity Must Bind to the Workload

A workload identity certificate may use SANs or URI/SPIFFE IDs depending on the PKI and platform. Requirements:

1. Issue certificates/keys from a trusted authority with managed lifecycles and rotation.
2. Bind identity to the **workload**, not merely an ephemeral IP or hostname.
3. Servers validate client certificates against expected issuer/identity; clients validate server certificates against expected name/identity.
4. Authorization maps caller identity to permitted operations.
5. Support rapid revocation or short expiration when a workload/secret is compromised.

A Pod named `orders-api` or labeled `app=orders-api` is not inherently an unforgeable identity. Controllers, admission policies, and RBAC governing Pod creation and label assignment determine how trustworthy identity bindings are.

### 11.3. Service Mesh and Sidecar/Ambient Datapaths

```mermaid
flowchart LR
    subgraph PA["Pod A"]
        A["App A"] --> XA["Local mesh proxy A"]
    end
    subgraph PB["Pod B"]
        XB["Local mesh proxy B"] --> B["App B"]
    end
    XA <-->|"mTLS workload-to-workload"| XB
```

In some service meshes, the app speaks **plaintext to its local proxy**, and the proxy speaks **mTLS to the destination proxy**. This protects proxy-to-proxy traffic on the wire, but **is not end-to-end TLS terminated directly by the applications**.

Verify:

- Is mesh mTLS in **strict** or permissive mode per actual configuration?
- Which workloads are **excluded or not injected** into the mesh and can take non-mesh paths?
- Can traffic bypass the proxy via direct ports, host networking, or direct Pod IP?
- Do service authorization policies map cleanly to service accounts/workload identities?
- How are CAs and keys issued, rotated, and protected?
- Do gRPC/HTTP2/WebSocket and long-lived streams behave properly with sidecar interception?

**Do not assume "sidecars exist" equals "mTLS is enforced cluster-wide."** Verify per path, endpoint, and policy.

### 11.4. Encryption in Transit and Overlays

VXLAN/Geneve encapsulation is not encryption. If an attacker or intermediary can observe the underlay, plain HTTP payloads inside the tunnel are exposed. Options include:

- Application-level TLS/mTLS.
- Service mesh mTLS between workload proxies.
- CNI/node-to-node encryption via IPsec or WireGuard when supported and configured.

Each option has a **different trust boundary**. Node-level encryption protects traffic between nodes, but does not authenticate users/apps and does not remove plaintext on a node before encryption.

## 12. Host Networking, Privileged Containers, and Policy Bypass Paths

Standard NetworkPolicy targets **Pods on the pod network**. Traffic involving the host/node, `hostNetwork`, `hostPort`, kernel datapaths, or privileged workloads may fall outside the same enforcement guarantees.

### 12.1. `hostNetwork: true`

A Pod with:

```yaml
spec:
  hostNetwork: true
```

typically uses the **node's network namespace** instead of an isolated Pod namespace. This helps certain daemon/network agents, but changes:

- Which interfaces, IPs, and ports the container sees and can bind.
- Whether standard NetworkPolicy applies, depending on the CNI.
- How traffic is logged and observed on the host.
- Attack blast radius if the process holds unsafe privileges.

Never use host networking to work around DNS or service-discovery issues while ignoring trust boundary impacts. For DaemonSets/agents requiring host networking, apply workload hardening, RBAC, node security, and appropriate host firewalls/policies.

### 12.2. `hostPort`, NodePort, and Load Balancers

`hostPort` maps a container port to a node port per runtime/CNI support. `NodePort` opens a Kubernetes Service port across nodes where configured. LoadBalancers/Ingress/Gateways can add public entry paths.

A Pod governed by network policies is not guaranteed to be unreachable across **all paths** through `NodePort`, `hostPort`, or provider-specific load balancers. CNI policy evaluation order and SNAT can alter source addresses. Test from external clients and from Pods with varying privileges.

### 12.3. Docker Socket, Privileged Mode, and `CAP_NET_ADMIN`

A container with a mounted Docker socket or elevated Linux capabilities such as `CAP_NET_ADMIN` within an applicable scope can alter network settings beyond normal app privileges or control the runtime/host depending on configuration.

Mitigations:

- Never mount the Docker daemon socket into app containers unnecessarily.
- Avoid `--privileged` and grant minimal capabilities.
- Use non-root users, read-only root filesystems, and seccomp/AppArmor/SELinux per platform.
- Restrict host mounts, host PID/IPC, and cloud IAM credentials.
- Maintain runtime/kernel/CNI patching and image signing/scanning.
- Grant permissions to modify Kubernetes NetworkPolicies or Pod labels only to authorized identities.

**NetworkPolicy does not isolate workloads from a compromised host root/kernel or Docker daemon.** If trust boundaries between tenants are strictly incompatible, separate node pools or clusters.

### 12.4. Metadata Services and SSRF

A Pod allowed outbound access to cloud VM metadata addresses faces **SSRF and instance credential exposure risks**, depending on the cloud/Kubernetes/identity setup. Protect using:

- Workload identity and least-privilege cloud roles instead of overly broad node roles.
- Provider-supported metadata service access controls for the cloud/node/container setup.
- Egress restrictions in CNI/host/cloud firewalls where feasible.
- In-app SSRF defenses (URL allowlists, DNS/redirect validation).
- Auditing cloud APIs when a workload unexpectedly exercises unusual permissions.

Never assume a default-deny egress NetworkPolicy blocks the host metadata IP across every CNI or host-networking setup. **Test the actual path** in an authorized environment.

## 13. Multi-Cluster, Cross-Node, and Cloud Networking Communication

In practice, services do not talk solely to Pods in one cluster; they may call another cluster, managed databases, or on-premises systems. The **Pod network** sits inside a broader VPC/VNet, hybrid routing, and trust-boundary architecture.

### 13.1. Path Types

| Scenario | Typical Packet Path | Security Considerations |
|---|---|---|
| Pod A → Pod B, same node | veth/CNI node datapath → veth | Local policy enforcement, loopback/host rules |
| Pod A → Pod B, cross-node | CNI → routed underlay/overlay → CNI | Node routing, overlay/underlay encryption, network policy |
| Pod → Service ClusterIP | DNS/VIP → Service datapath → endpoint | Service NAT, source/dest IP, policy matching |
| Pod → managed DB private endpoint | CNI → VPC/VNet routes/private endpoint | Cloud SG/NSG/firewall, TLS, IAM/DB auth |
| Pod → Internet | CNI → node/NAT/egress gateway/proxy | Egress filtering, DNS, SNAT, audit |
| Pod → other cluster | Gateway, VPC peering/transit, mesh gateway, or VPN | CIDR overlap, routing, mTLS, authorization |
| Pod → on-premises | Cloud VPC/VNet → VPN/interconnect | BGP/prefixes, return path, firewalls, encryption |

**Two clusters with overlapping Pod CIDRs** cannot natively route directly to each other's Pod IPs. Rather than opening broad routes, use application gateways, Service exports, or a cross-cluster service mesh with proper identity, DNS, and routing.

### 13.2. Overlay Tunnels Do Not Guarantee Security

A VXLAN tunnel carries packets between node A and node B, but beneath encapsulation lie:

- Underlay IP routes and firewall rules for node-to-node transport.
- Tunnel identifiers/overlay metadata.
- Reduced MTU due to encapsulation overhead.
- NetworkPolicy enforcement before or after encapsulation depending on the CNI.
- Optional encryption depending on configuration.

MTU mismatches can let TCP handshakes succeed while large requests or gRPC streams stall. Never use "small ping succeeded" to conclude the entire application transport path is healthy.

### 13.3. VPC/VNet Security Groups Complement NetworkPolicy

Cloud networking spans multiple layers:

```mermaid
flowchart LR
    A["Pod in node A"] --> NA["CNI / NetworkPolicy"]
    NA --> C["Cloud VPC/VNet routing + SG/NSG"]
    C --> NB["CNI / NetworkPolicy"]
    NB --> B["Pod in node B"]
    B --> S["Application authorization"]
```

A cloud-native Pod CNI may provide Pod/ENI-level security controls per service; other CNIs apply security groups only at the node level. Do not infer Pod-to-Pod isolation from a node-level SG. Conversely, in-cluster NetworkPolicy does not replace cloud firewalls for public LoadBalancers or private DBs.

### 13.4. Multi-Cluster Identity

If service A in cluster `prod-east` calls service B in `prod-west`, both should verify:

- Workload identity carries clear trust-domain/cluster scope.
- TLS/mTLS certificates and issuers are trusted under cross-cluster PKI.
- API call permissions, tenant/scope, and resource identity.
- Ingress/egress gateways enforce network policies.
- DNS/service discovery does not misroute traffic to the wrong cluster.
- Flow/request logs capture source cluster, namespace, service account, and request ID.

Hostnames or Pod IPs can collide across environments; never rely on them as strong security identities.

## 14. Threat Modeling: How Can a Compromised Container Move Laterally?

Once a web application is compromised, an attacker typically attempts service discovery, lateral movement, credential theft, sensitive data access, or cloud API calls via service accounts.

### 14.1. Assets and Trust Boundaries

| Asset | Risk Vector | Core Defenses |
|---|---|---|
| Service DNS/IP/ports | Internal discovery and connecting to unrelated APIs | NetworkPolicy and service-level authorization |
| Databases/data stores | TCP connectivity allowed with overly broad DB roles | Ingress/egress segmentation, TLS, DB credentials |
| Queues/message brokers | Unauthorized publish/subscribe | Broker ACLs, mTLS, application auth, network policy |
| Cloud metadata/identity | SSRF or node/service credentials | Workload identity, metadata controls, IAM |
| Kubernetes API | Service account token with admin privileges | RBAC least privilege, projected tokens, audit |
| Node/runtime | Privileged mounts, `hostNetwork`/`hostPID`/Docker socket | Pod/host hardening, runtime security |
| NetworkPolicy/labels | Modifying labels or policies for wider access | RBAC/admission, policy-as-code, audit |
| Logs/telemetry | Inability to attribute true source due to NAT/ephemeral Pods | Workload identity + flow/context correlation |
| Cross-cluster gateways | Overly broad routing or trust domain | AuthN/AuthZ, mTLS, firewalls, DNS/route policies |

### 14.2. Blast Radius Diagram

```mermaid
flowchart TB
    V["Compromised Frontend Pod"] --> A{"NetworkPolicy + CNI enforcement?"}
    A -- No --> B["Can probe reachable Pods/services"]
    A -- Yes --> C["Only allowed network flows"]
    B --> D["Lateral movement / DB / management exposure"]
    C --> E{"Strong app/service authorization?"}
    E -- No --> F["Abuse APIs within reachable scope"]
    E -- Yes --> G["Operations and data strictly bounded"]
    V --> H{"Broad host privileges / cloud IAM?"}
    H -- Yes --> I["Can bypass Pod network boundary"]
    H -- No --> J["Impact reduced if OS/runtime maintains isolation"]
```

This diagram does not claim an attacker always succeeds when one control is missing. It highlights **paths requiring verification** and why network policy must combine with workload identity, app authorization, and host security.

### 14.3. Specific Attack Scenarios

| Scenario | Why It Is Possible | Mitigations |
|---|---|---|
| Frontend calls DB directly | Pods unisolated or DB allows whole Pod CIDR | Default-deny, allow API→DB only, DB roles and TLS |
| Compromised sidecar calls app `localhost` | Containers in same Pod share netns | Reduce intra-Pod trust, add local app auth, split Pods if isolation needed |
| Abuse of broad ServiceAccount token | App Pod holds excessive Kubernetes API permissions | RBAC, disable auto-mount when unneeded, token lifecycle |
| Egress to C2/unknown domain | Unrestricted egress or NAT route | Egress policy/proxy, DNS logs, monitoring |
| Accessing node metadata service | SSRF or host access | IMDS restrictions, workload identity, egress controls |
| Service spoofing via DNS/routing | App uses HTTP or skips TLS hostname verify | TLS/mTLS, strict SAN/issuer checks, service identity |
| Unattributed cross-node traffic | Overlay hides Pod IPs from underlay vantage point | CNI flow telemetry + node/Pod identity correlation |
| Abusing `hostPort`/NodePort | Opens external listeners outside ingress | Service exposure review, cloud firewall, RBAC |
| Creating overly broad allow policy | Excessive CI/CD or namespace admin permissions | Admission/OPA/Kyverno checks, GitOps review |
| Bypassing deny via label spoofing | User permitted to create/edit Pod labels | RBAC and policies on protected namespaces/identities |

### 14.4. Modeling Scenario

Suppose `frontend` only needs `orders-api:8080`, yet telemetry records a connection from `frontend` to `db:5432`.

**Evidence to collect:** Pod UID/namespace/labels, timestamp, source/destination IP/port, Service NAT mapping, CNI policy verdict, process/container runtime events, and DB logs. Possible causes include:

- A legacy feature missing from architecture diagrams.
- A compromised container or unexpected code execution.
- A co-located sidecar/agent in the same netns initiating the connection.
- A flow log attributing a recycled Pod IP to the wrong workload.

Never draw conclusions solely from **current IPs** or a NetFlow record lacking timestamps and identity.

## 15. Observability: Tying Network Flows to Pods, Services, and Processes

Container IPs churn and packets can be NATed or encapsulated. Container network security requires **context-aware flow visibility**.

### 15.1. Useful Data Sources

| Source | What It Observes | Limitations |
|---|---|---|
| CNI flow logs/telemetry | Pod/namespace, source/dest, policy verdicts, L3/L4 or L7 if supported | Features/retention/sampling depend on CNI |
| Kubernetes API events | Pod lifecycle, labels, Service/EndpointSlice updates, NetworkPolicy changes | Not packet logs; limited event retention |
| Node networking | `ip`, `ss`, routes, conntrack, iptables/nft/eBPF metrics | May require host access; datapaths vary |
| DNS logs | Service names/domain queries and resolver decisions | DNS caching, DoH, and NodeLocal paths create blind spots |
| Service mesh telemetry | Caller/callee identities, mTLS status, HTTP/gRPC metadata | Misses non-mesh flows; lacks raw payloads |
| Application logs | API identity, request ID, authorization, business actions | Misses routing/packet drops before the app |
| Cloud flow logs | Node/ENI/Pod network metadata where supported | NAT/encapsulation can hide container identity |
| Runtime/EDR | Process sockets, exec, capabilities, suspicious network behavior | Agent scope and privacy/overhead require evaluation |

### 15.2. Correlation via Pod UID and Timestamp

Example:

```text
2026-11-28T08:00:00Z  Pod frontend-abc, UID A, IP 10.244.1.10
2026-11-28T08:30:00Z  Pod frontend-abc deleted
2026-11-28T08:31:00Z  Pod report-job-xyz, UID B, IP 10.244.1.10
```

**The same Pod IP can be reused.** A flow at 08:05 must map to UID A, not B. Retain historical IP allocations, Pod UIDs, node names, labels, and timestamps rather than relying on a current `kubectl get pods -o wide` snapshot.

### 15.3. Logical Flow Record Schema

```json
{
  "timestamp": "2026-11-28T08:05:00Z",
  "source_namespace": "commerce",
  "source_pod_uid": "pod-uid-example-a",
  "source_container": "frontend",
  "destination_namespace": "commerce",
  "destination_service": "orders-api",
  "protocol": "TCP",
  "destination_port": 8080,
  "verdict": "FORWARDED",
  "policy_id": "policy-example",
  "request_id": "req-example-001"
}
```

This is an **illustrative schema**. Do not assume every CNI natively populates all fields—especially `source_container` when Pod containers share a netns or HTTP-layer `request_id` when only L3 flow logging exists. Container/process attribution often requires pairing with runtime/EDR tracing.

### 15.4. Operational SLIs and Alerts

- Rate of denied network flows between services **expected to communicate**.
- Count of unexpected connections from frontend to DB/management/metadata.
- DNS errors and resolver latency.
- TCP connect errors, retransmits, resets, and conntrack pressure.
- CNI agent health and per-node policy enforcement status.
- Service endpoint counts, readiness, and 502/503/504 rates.
- mTLS handshake, certificate expiry, and authorization failures.
- Cross-node packet loss/latency, overlay MTU issues, and tunnel health.
- Changes to NetworkPolicies, namespace labels, privileged Pods, and NodePort/LoadBalancer exposure.
- Count of workloads lacking an owner/policy or using overly broad allow-all policies.

Distinguish **intended policy denials** from incidents: an unauthorized probe being blocked shows the control is working, not necessarily a breach. However, abnormal spikes in denials, new sources, or new destinations can indicate scanning, app regressions, or attacker activity.

### 15.5. Data Minimization

DNS names, service identities, source namespaces, process metadata, and packet captures can reveal sensitive information. Design log retention, RBAC, encryption, redaction of tokens/headers/PII, and audit exports accordingly.

**Never log `Authorization` headers, session cookies, private keys, or full application payloads** just to prove a NetworkPolicy blocked traffic; use necessary metadata and request IDs instead.

## 16. Systematic Troubleshooting: DNS → Route → Policy → TLS → App

When frontend reports "cannot call orders-api," do not immediately delete NetworkPolicies. Find the **first failing step** and check state across each layer.

```mermaid
flowchart TD
    A["Frontend cannot call Orders API"] --> B{"Pods and Service endpoints ready?"}
    B -- No --> C["Pod status, readiness, EndpointSlices/labels"]
    B -- Yes --> D{"DNS resolves Service name?"}
    D -- No --> E["resolv.conf, CoreDNS/NodeLocal DNS, DNS egress"]
    D -- Yes --> F{"Valid route/CNI datapath to endpoint?"}
    F -- No --> G["Pod IP, node routes, overlay, cloud SG/firewall"]
    F -- Yes --> H{"Ingress + Egress policies allow?"}
    H -- No --> I["CNI policy verdict, selectors, namespace, protocol/port"]
    H -- Yes --> J{"TCP/TLS handshake succeeds?"}
    J -- No --> K["Listener, SNI/SAN, mTLS, conntrack, MTU"]
    J -- Yes --> L{"Application authorization and response valid?"}
    L -- No --> M["Token, service identity, app logs, request ID"]
    L -- Yes --> N["Inspect latency, intermittent errors, retries, and SLOs"]
```

### 16.1. Read-Only Kubernetes Commands

```bash
# Run only with an authorized kubeconfig/context/namespace.
kubectl config current-context
kubectl get pods -n commerce -o wide
kubectl get svc -n commerce
kubectl get endpointslices -n commerce
kubectl get networkpolicies -n commerce

# Verify labels, ports, selectors, and status of each object.
kubectl describe pod <frontend-pod> -n commerce
kubectl describe service orders-api -n commerce
kubectl describe networkpolicy default-deny-all -n commerce

# View recent namespace events; events usually do not contain traffic logs.
kubectl get events -n commerce --sort-by=.lastTimestamp
```

`<frontend-pod>` is a placeholder to replace with the actual lab Pod name. `get`/`describe` commands **inspect declared/observed state**; they do not prove the CNI enforces policies or traffic follows the expected route. Check Pod labels alongside Service and NetworkPolicy selectors.

### 16.2. Testing Networking from an Authorized Source Pod

If the container already includes the tools:

```bash
# Test DNS from frontend's network namespace.
kubectl exec -n commerce <frontend-pod> -- \
  nslookup orders-api.commerce.svc.cluster.local

# Test HTTP from source; adjust command to match image/app and actual port.
kubectl exec -n commerce <frontend-pod> -- \
  wget -S -O - -T 5 http://orders-api.commerce.svc.cluster.local:80/ready
```

Not all application images include `nslookup`/`wget`; **never install tools into production containers** without change control and impact review. You may use an organization-approved diagnostic Pod or ephemeral debug container, keeping in mind that **policies select by labels and namespace**; a debug Pod with different labels from frontend does not represent frontend's network permissions.

When testing from a debug Pod, record its **source identity, namespace, labels, and IP** to avoid drawing false conclusions about the real workload's policies.

### 16.3. Inspecting a Network Namespace When Authorized

In a Linux/container lab with the appropriate tools:

```bash
# Inspect interfaces, addresses, routes, and sockets.
ip -br address
ip route
ip -6 route
ss -ltn

# Active resolver inside the namespace.
cat /etc/resolv.conf
```

A container may lack permissions or tools to inspect full host/CNI state. On nodes, use the CNI's official diagnostic tooling once authorized; **never manually inject iptables rules or flush eBPF maps** for a "quick test" in production.

### 16.4. Checking Actual Endpoints and Service Ports

Example Service:

```yaml
spec:
  selector:
    app: orders-api
  ports:
    - port: 80
      targetPort: 8080
```

Verify:

1. Do Pod labels match the selector?
2. Does EndpointSlice list Ready Pod IPs?
3. Does the app actually listen on `Pod IP:8080`, or only `127.0.0.1:8080`?
4. Does NetworkPolicy match the right source/destination Pods and effective port on the CNI?
5. If TLS/mTLS is used, do certificate names and endpoint protocols align?

**HTTP 503 from an application** differs from **missing endpoints** and from **policy drops**. Use correlated logs from the relevant components to distinguish them.

### 16.5. Packet Capture and Conntrack

When genuinely needed and authorized, packet capture in a node/pod namespace helps distinguish:

- Do DNS queries leave the source and receive responses?
- Does TCP SYN reach the destination netns?
- Are there ICMP errors, TCP resets, retransmits, or MTU blackholes?
- Is traffic rejected/dropped before or after NAT or overlay encapsulation?
- Do TLS alerts indicate peer mismatch or unsupported handshake parameters?

However:

- Underlay captures may show only **node IPs and VXLAN/UDP tunnels**, hiding Pod IPs when encapsulated.
- Pod-namespace captures can reveal plaintext HTTP containing sensitive data if unencrypted.
- Flow offload/eBPF can make a single interface or iptables capture incomplete.
- `conntrack -L` requires privileges and exposes many sensitive connections; scope output carefully.

Never run unauthorized network scans or floods to "prove" a deny rule; use bounded connection tests against an operator-owned test endpoint.

## 17. Common Failure Scenarios

### Scenario A — Two Containers in One Pod Communicate Over `localhost`, but Other Pods Cannot Reach It

**Context:** Sidecar proxy calls the app at `127.0.0.1:8080` successfully; another service Pod times out calling `orders-api:80`.

**Hypothesis:** The app binds only loopback inside the shared Pod netns, so it never accepts connections arriving on the Pod IP. Alternatively, the Service selector is wrong, NetworkPolicy blocks it, or the Pod is unready.

**Verification:** Run `ss -ltn` in the Pod netns, inspect Pod IP, EndpointSlice, and Service `targetPort`. If other Pods need access, bind the app to the proper address in the netns while enforcing NetworkPolicy and authorization.

**Lesson:** Loopback inside one Pod is an internal path, **not equivalent to Pod-IP reachability**.

### Scenario B — Enabling Default-Deny Breaks DNS Across Microservices

**Context:** Pods begin reporting `NXDOMAIN` or timeouts resolving `orders-api`.

**Hypothesis:** Egress to the resolver is blocked; or CoreDNS is unhealthy, a private name is wrong, or DNS cache is stale.

**Verification:** Inspect `resolv.conf`, Pod DNS queries, CNI policy verdicts, and CoreDNS/NodeLocal DNS targets and labels. Distinguish **`NXDOMAIN`** (DNS responded that the name does not exist) from **timeout** (no response arrived) because their causes differ.

**Remediation:** Allow DNS egress to the exact targets/ports or fix wrong service names/zones; never open DNS unconditionally to all public resolvers.

### Scenario C — Ingress NetworkPolicy Allows Traffic, yet Frontend Still Times Out

**Context:** `orders-api`'s policy allows ingress from frontend, while frontend is egress-isolated.

**Cause:** Only **destination ingress** was opened; source egress remains denied.

**Remediation:** Inspect both directions, DNS, Service NAT, and target ports. Add the minimal source egress allow rule if authorized. Never delete the entire default-deny policy.

### Scenario D — Direct Pod IP Works, but Service ClusterIP Fails

**Context:** Calling the Pod IP returns `200`; calling the Service DNS/VIP fails.

**Hypothesis:** Broken Service selector/EndpointSlice, unhealthy kube-proxy/eBPF service datapath, wrong port mapping, or policy evaluating differently under DNAT.

**Verification:** Check DNS resolution, `kubectl get svc/endpointslices`, Service `port` vs `targetPort`, and CNI service flow telemetry. Do not treat "Pod IP works" as proof the Service is healthy.

### Scenario E — Service mTLS Handshake Fails After Deployment

**Context:** Network connectivity succeeds, but TLS reports certificate mismatch or missing client certificate.

**Hypothesis:** The new workload identity lacks the proper SAN/issuer, the sidecar is unready, the cert expired, the trust bundle is stale, or permissive/strict policies mismatch.

**Remediation:** Distinguish **network allow** from **peer identity** errors. Check certificate chain/SAN/trust domain, mesh policies, and app authorization; never disable certificate validation.

### Scenario F — HTTP/2/gRPC Works Inside a Pod, Fails Across Nodes

**Context:** Small TCP connections succeed, while long-lived gRPC streams or large responses hang.

**Hypothesis:** Overlay MTU/PMTU issue, gRPC proxy protocol mismatch, timeouts, flow control, or inter-node packet loss.

**Verification:** Inspect path MTU/fragmentation, CNI tunnel health, HTTP/2 ALPN, proxy timeouts, and flow logs. Do not lower MTU on all nodes or disable encryption without measurements and rollback.

### Scenario G — Docker Container Publishes a Port Unintentionally

**Context:** An internal-only app shows `0.0.0.0:8080->8080/tcp` in `docker ps`.

**Risk:** Host IPs/interfaces may accept connections on the published port per daemon/firewall/routing settings, regardless of which bridge network the container uses.

**Remediation:** Audit Compose `ports`, bind loopback for local-only dev, configure host firewalls and service authentication, isolate container networks, and remove unnecessary publishing.

### Scenario H — CNI Reports Deny, yet Users Still Connect via NodePort

**Context:** Negative test from another Pod is blocked, while an external client going through NodePort/LoadBalancer reaches the app.

**Hypothesis:** Alternate ingress paths have different SNAT, policy enforcement scopes, or host/node paths. Another Service or external proxy may also allow it.

**Remediation:** Test each exposure path from its real source, inspect host firewalls, cloud SG/NSGs, CNI node policies, listeners, and app auth. Never conclude from **one** negative test that all paths are blocked.

### Scenario I — Cross-Cluster Caller Uses Same Service Name and Gets Denied

**Context:** Clusters A and B both have namespace `commerce` and service `orders-api`, yet cross-cluster calls receive `403`.

**Hypothesis:** Authorization policy rightly rejects callers from a different trust domain, or cross-cluster identity/DNS mapping is misconfigured.

**Investigation:** Check service identities, mTLS trust bundles, namespace/workload mappings, gateway routing, and app logs. Never open wildcard cross-cluster identities to "fix" an unverified DNS issue.

### Scenario J — Policy Matches Port, yet New Pods Fail or Lose Isolation

**Context:** Old Deployment had label `app=orders-api`, new Deployment uses `app=orders-v2`; NetworkPolicy ingress selects only `orders-api`.

**Cause:** Selector mismatch means new Pods are no longer selected by the policy or recognized under the expected identity. If no namespace-wide default deny exists, new Pods can accidentally **lose ingress isolation**, which is even more dangerous than being blocked.

**Remediation:** Version policies and labels alongside deployments, maintain namespace-wide default deny, validate selectors, and run negative tests—not just health checks.

### Scenario K — Compromised Sidecar Affects App in the Same Pod

**Context:** A sidecar can call `127.0.0.1` on the app, reaching localhost metrics or admin endpoints assumed to be "local only."

**Cause:** Containers in the same Pod share a network namespace; loopback is not a security boundary between them.

**Remediation:** Assess sidecar trustworthiness, protect local admin interfaces, require app authorization, minimize capabilities/volumes/secrets, and split workloads into separate Pods if network isolation is required.

### Scenario L — Container Calls the Internet Despite Namespace Egress Deny

**Context:** A container runs with host networking or alongside a gateway with broad egress, placing its traffic outside the expected scope.

**Hypothesis:** `hostNetwork`, host firewall rules, NodePort/eBPF handling, sidecar/gateway forwarding, or an unenforced CNI policy.

**Verification:** Inspect Pod spec, runtime privileges, CNI health, underlay routes, host-level filtering, and egress proxy bypasses. Never treat a stored Kubernetes NetworkPolicy object as proof of enforcement.

## 18. Safe Lab: Building and Verifying a Flow Matrix

### 18.1. Model

The lab should use a **dedicated namespace in an authorized cluster** with no real customer data:

```text
namespace: commerce-lab

Pod frontend      label app=frontend     listens test HTTP
Pod orders-api    label app=orders-api   listens TCP/8080
Pod database      label app=database     listens TCP/5432 (mock service)
Pod rogue-test    label app=untrusted    connectivity client only
DNS cluster       actual environment resolver

Expected flows:
  frontend  → orders-api:8080        ALLOW
  orders-api→ database:5432          ALLOW
  frontend  → database:5432          DENY
  rogue-test→ orders-api:8080        DENY
  rogue-test→ database:5432          DENY
```

**The mock DB should be just a test TCP listener** with dummy data, never a real database or payment API. Keep connection probes limited with simple logging; never run reckless port scans.

### 18.2. Paired Source/Destination Policy Manifests

Example policies in `commerce-lab` (assuming all Pods are in the same namespace and the CNI enforces standard NetworkPolicy):

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-deny-all
  namespace: commerce-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-orders
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-ingress-frontend
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-egress-database
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-database-ingress-orders
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

**This is a sample policy set**; it does not create Pods/Services and **does not allow DNS egress**. You can test with authorized Pod IPs in the lab to isolate L3/L4 flows from DNS, or add a DNS policy matching your real resolver per Section 9. **Never apply this set unmodified to production**, where it could block DNS, telemetry, probes, or out-of-scope control paths.

### 18.3. Testing from the Actual Source Pod

Once mock Pods exist and CNI NetworkPolicy support is confirmed:

```bash
# Read-only inventory and policy inspection.
kubectl get pods -n commerce-lab --show-labels -o wide
kubectl get networkpolicies -n commerce-lab
kubectl describe networkpolicy lab-deny-all -n commerce-lab

# Connectivity tests must run from real Pods carrying the target labels.
# Commands below are illustrative; netcat may not be installed.
kubectl exec -n commerce-lab <frontend-pod> -- \
  nc -vz -w 3 <orders-pod-ip> 8080

kubectl exec -n commerce-lab <frontend-pod> -- \
  nc -vz -w 3 <database-pod-ip> 5432

kubectl exec -n commerce-lab <orders-pod> -- \
  nc -vz -w 3 <database-pod-ip> 5432
```

Replace `<...>` placeholders; `nc` varies in syntax and exit codes across versions. A test Pod without matching labels/source identity **does not represent the governed workload**. Restrict tests strictly to lab targets and ports.

**Note:** A NetworkPolicy denial usually manifests as a timeout, though some dataplanes send an explicit reject. Never rely on `nc`'s exit code alone to assume NetworkPolicy blocked it; verify with CNI policy verdicts or enforcement evidence.

### 18.4. Test Matrix and Evidence

| Test ID | Action | Expected Result |
|---|---|---|
| **CC-01** | Frontend → Orders Pod TCP/8080 | ALLOW |
| **CC-02** | Orders → Database Pod TCP/5432 | ALLOW |
| **CC-03** | Frontend → Database TCP/5432 | DENY |
| **CC-04** | Untrusted → Orders TCP/8080 | DENY |
| **CC-05** | Untrusted → Database TCP/5432 | DENY |
| **CC-06** | Orders → unrelated Pod TCP/8080 | DENY |
| **CC-07** | DNS from frontend with DNS rule applied | ALLOW to approved resolver |
| **CC-08** | DNS after removing DNS rule in lab | DENY/timeout per policy |
| **CC-09** | Same-Pod app ↔ sidecar over `localhost` | ALLOW if app listens; demonstrates shared netns |
| **CC-10** | Frontend → Orders Service VIP | ALLOW if Service/datapath/port mapping is right |
| **CC-11** | Frontend → Orders via wrong namespace/service name | Does not resolve or fails appropriately |
| **CC-12** | Pod label modified in lab | Policy selection updates or guardrail catches it |
| **CC-13** | Frontend → unapproved public external IP | DENY by egress policy |
| **CC-14** | Pod HTTPS → approved partner mock | TLS validates server + network ALLOW |
| **CC-15** | mTLS client with wrong certificate → service | TLS/auth rejects despite network allow |
| **CC-16** | Node/Pod restarts and changes IP | Policies still match workload labels; no hardcoded IPs |
| **CC-17** | External client → NodePort or LB test endpoint | Only exposed paths accessible; no bypass |
| **CC-18** | Egress to cloud metadata service in mock environment | DENY per verified host/CNI policy |
| **CC-19** | Cross-node Pod flow with CNI overlay enabled | ALLOW works with telemetry/policy verdict |
| **CC-20** | NetworkPolicy API object exists without enforcement (isolated emulator) | Detects **policy-not-enforced**; never marked PASS |

Cases `CC-17`–`CC-20` depend on lab features and node/CNI administrative access. If an environment lacks support, mark **NOT RUN/INCONCLUSIVE** rather than disrupting production.

### 18.5. Sample Verification Record

```text
Test ID: CC-03 - Frontend must not reach Database
Environment: approved isolated lab
Source:
  namespace: commerce-lab
  pod_uid: <verified-uid>
  pod_labels: app=frontend
Destination:
  namespace: commerce-lab
  pod_labels: app=database
  tcp_port: 5432
Policy:
  lab-deny-all
  allow-frontend-egress-orders
  allow-database-ingress-orders

Expected:
  Frontend -> DB = DENY
  Orders -> DB   = ALLOW

Evidence:
  [ ] CNI policy enforcement confirmed
  [ ] Source/target IP and Pod UIDs at test time
  [ ] Policy selectors and namespace labels
  [ ] Connection result/flow verdict
  [ ] No unexpected Service/NodePort/host path bypass

Result: PASS / FAIL / INCONCLUSIVE
Reviewer: ...
Cleanup: remove only lab namespace/resources after approval.
```

A **valid DENY** result can only be concluded when the system proves it blocked traffic per policy; a misspelled DNS name or unlistening server produces false timeouts that hide unenforced policies.

## 19. Safe NetworkPolicy Rollout and Configuration Governance

Enabling default-deny across an entire namespace or cluster can break DNS, monitoring, authentication, service discovery, and business traffic. Roll out incrementally based on **observed flows + desired allow matrix**, rather than flipping deny-all and fixing errors with wildcards.

### 19.1. Deployment Workflow

1. **Inventory workloads:** namespaces, Pod labels, Services, ClusterIPs, target ports, CNI implementation, and ingress/egress paths.
2. **Draft flow matrix:** source workload → destination workload/service/protocol/port with owner and business justification.
3. **Collect baseline:** flow telemetry, DNS queries, external dependencies, metrics, and peak windows; do not rely on a few minutes of observation to catch scheduled batch jobs.
4. **Confirm CNI enforcement:** verify whether standard NetworkPolicy, host policies, eBPF, DNS/FQDN/L7 policies, and namespace selectors are supported.
5. **Write allow policies first:** minimal ingress/egress for known flows, including required DNS/telemetry/control plane.
6. **Review and stage:** validate IaC, labels, namespace scopes, health checks, rollout compatibility, and RBAC.
7. **Canary namespace/workload:** apply default-deny to a selected group; monitor SLIs, DNS errors, network denials, and mTLS failures.
8. **Negative tests:** probe paths that must DENY from the right source identity; do not check only HTTP 200.
9. **Expand gradually:** namespace by namespace / service by service, monitoring CNI/node performance and pod scheduling.
10. **Maintain controlled rollback:** versioned manifests, approvers, time limits, and scoped policy rollback without opening the whole cluster.
11. **Drift detection:** monitor NetworkPolicy changes, Pod labels, namespace labels, privileged Pods, CNI upgrades, and Service exposure.
12. **Periodic review:** retire expired exceptions and reconcile policy permissions with the live flow matrix.

### 19.2. Caution When Changing Labels

NetworkPolicy selection relies on labels, so a change such as:

```text
Old Deployment label: app=orders-api
New Deployment label: app=orders-v2

Policy podSelector:
  app=orders-api
```

can cause new Pods to **fall outside active policy selection**, leading to unintended exposure or denial. With a namespace-wide default deny, unmatched Pods get no allowances and break; without default deny, they can **become unisolated** under NetworkPolicy.

Enforce policy-as-code, admission validation, stable security-governance labels, and rollout tests. Never allow developers to change security-critical labels arbitrarily without review.

### 19.3. Policy-as-Code and Policy Modification Permissions

Resources whose write permissions must be protected:

- `NetworkPolicy` and CNI-specific policy CRDs.
- Namespace labels referenced by `namespaceSelector`.
- Pod/Deployment labels, service accounts, and host networking settings.
- Ingress/Service types, NodePort, `hostPort`, egress gateways.
- RBAC roles and cloud IAM for nodes/networking.

If a principal can both **create Pods with allowlisted labels** and **edit policies**, label-based segmentation ceases to be a strong trust boundary between independent teams. In multi-tenant setups, use admission policies, namespace ownership controls, and separate clusters/node pools when needed.

### 19.4. Distinguishing Network Readiness from Rollout Success

A Deployment reporting `Available=True` or a Pod reporting `Ready=True` does not prove:

- Service DNS resolves properly.
- Only authorized source workloads can call it.
- Pod-to-Pod traffic is encrypted and authenticated properly.
- No NodePort/`hostNetwork`/public bypass exists.
- Databases or partner APIs were not inadvertently blocked.

After rollout, run **positive and negative tests** across actual protocols and policy scopes while watching user-facing SLIs—not just green Kubernetes status conditions.

## 20. Incident Response: Suspected Lateral Movement in a Cluster

### 20.1. Detection and Scoping

An alert may show `frontend` unexpectedly opening connections to many Pod IPs/TCP ports or to a database/metadata service. Before isolating an entire namespace:

1. Verify **source Pod UID, namespace, node, labels, and container/process** at the event timestamp.
2. Inspect CNI flow verdicts, DNS/mesh telemetry, and application logs.
3. Cross-check Deployment rollouts, change tickets, or batch jobs that might explain the traffic.
4. Identify the destination service identity, DB/cloud API, and whether any data was accessed.
5. Classify the incident and responder authority before altering policies.

### 20.2. Blast-Radius Containment

Options include:

- Denying egress/inbound on the exact workload/namespace via approved policy.
- Revoking service account/cloud IAM permissions or tokens/certificates if exposure is suspected.
- Blocking connections to the threatened resource at the database/app firewall.
- Isolating the node or network path per runbook if host compromise is suspected.
- Preserving management/IR access and required telemetry channels where policy allows.

**Never run `kubectl delete namespace` or kill an entire cluster as an automatic reflex** on an unverified alert; that destroys evidence and causes widespread service disruption.

### 20.3. Investigating Identity Rather Than Pod IP Alone

```text
Flow event: 10.244.1.10 → 10.244.2.20 TCP/5432
    |
    +-- source IP allocation at event time
    +-- Pod UID and container/process
    +-- ServiceAccount / cloud workload identity
    +-- destination Pod/Service and database identity
    +-- policy verdict and configuration version
    +-- DB/app authorization and query logs
```

If an IP was reused or SNATed, correlate via timestamps and CNI/NAT telemetry. **An allowed flow does not prove data was read**, nor does a denied flow prove an attacker stopped trying other channels.

### 20.4. Remediation and Recovery

1. Preserve Kubernetes audit logs, CNI flow logs, workload/runtime logs, and cloud IAM API events.
2. Determine compromise scope: container only, Pod, node, service account, or entire cluster/control plane?
3. Revoke/rotate affected credentials, certificates, and secrets per policy—do not just restart Pods.
4. Patch app vulnerabilities/SSRF and upgrade images/OS/runtime/CNI where needed.
5. Fix NetworkPolicy/egress controls and application authorization for the root cause.
6. Rebuild from verified images/configs and roll out via canary.
7. Re-run allow/deny tests and watch telemetry during recovery.
8. Update threat models, runbooks, detections, and team permissions.

### 20.5. When the CNI/Policy Engine Fails

A cluster may hold NetworkPolicy objects while CNI components fail, degrading enforcement or blocking traffic unexpectedly. **Fail-open vs fail-closed** behavior depends on the implementation and failure mode—there is no single cluster-wide rule across Kubernetes.

During an outage:

- Check CNI agent/controller status on each node.
- Inspect policy sync status and datapath error counters with vendor tools.
- Test mandatory DENY and mandatory ALLOW flows in an isolated/canary environment.
- Never disable NetworkPolicy validation cluster-wide for temporary recovery without risk approval.
- Ensure cluster control-plane recovery paths exist outside the broken data path.

## 21. Common Technical Misconceptions

| False Claim | Reality to Remember |
|---|---|
| "Two containers mean two separate networks." | They may share a netns (same Pod or host networking). |
| "`localhost` in Pod A calls Pod B." | Loopback is scoped to a single netns; other Pods require addresses/services. |
| "Containers in the same Pod are separated by NetworkPolicy." | Standard NetworkPolicy selects Pods, not individual containers in a shared netns. |
| "Creating one NetworkPolicy makes the network default-deny." | Only selected Pods and specified directions are isolated. |
| "One ingress allow suffices for any source." | Egress-isolated sources also require egress allow rules. |
| "Policies have priority ordering like firewall ACLs." | Standard NetworkPolicy merges allow rules additively with no ordered deny rules. |
| "Namespaces automatically block cross-namespace traffic." | Namespaces are logical scopes, not firewalls. |
| "`namespaceSelector` and `podSelector` in separate list items behave like combining them." | Separate items mean OR; inside one peer item means AND. |
| "`ClusterIP` is callable only by authorized Pods." | Does not enforce identity; depends on network policy and app auth. |
| "If DNS resolves, NetworkPolicy is fine." | DNS, routing, policy, TLS, and app auth are separate layers. |
| "NetworkPolicy automatically allows DNS." | Under egress deny, resolver traffic must be explicitly permitted. |
| "Every CNI enforces NetworkPolicy." | The Kubernetes API resource can exist while the datapath does not enforce it. |
| "VXLAN is a form of encryption." | Encapsulation does not provide confidentiality or integrity. |
| "mTLS replaces NetworkPolicy." | mTLS authenticates peers/channels, but does not limit reachable L3/L4 ports/paths. |
| "NetworkPolicy replaces API authorization." | L3/L4 connectivity differs from business-layer permissions. |
| "Service DNS is a cryptographic workload identity." | DNS/Pod IPs/labels must tie into real identity and trust policies. |
| "Host network Pods use the same policies as Pod network Pods." | Host traffic/policy enforcement scopes differ by CNI. |
| "Not publishing a Docker port makes the app completely safe." | Same-bridge peers, host access, or private routes can still reach it. |
| "Using `-p 8080:80` is always local-only." | Can bind multiple host interfaces; check host IP and firewalls. |
| "A Pod IP today identifies the same workload next week." | IPs are reused; correlate by Pod UID and timestamp. |
| "Reading iptables suffices on any CNI." | eBPF, OVS, and cloud-native datapaths differ. |
| "A test timeout proves a deny policy works." | Broken routing, DNS, listeners, or TLS also cause timeouts. |
| "A Ready Pod means all other services can call it." | Services, endpoints, DNS, policies, TLS, or authz may still fail. |
| "NetworkPolicy includes built-in FQDN allowlists." | FQDN/L7 rules are vendor extensions beyond the standard API. |
| "If DNS breaks, just delete default-deny." | Identify the real DNS source/destination and add a minimal rule. |

## 22. Review Questions and Guided Answers

### Q1. Do two containers in the same Kubernetes Pod get two different Pod IPs?

**Hint:** Normally no. They share a network namespace and the same Pod IP, communicating via `localhost` or the Pod IP on active listening ports.

### Q2. When can `127.0.0.1` in container A reach a service in container B?

**Hint:** When both share the same network namespace and B listens on the appropriate address/port, such as within the same Pod. For two independent Docker bridge containers, A's loopback does not reach B.

### Q3. Why is a user-defined Docker bridge preferred for organizing services?

**Hint:** It groups network memberships, provides embedded DNS/container-name discovery, and separates unrelated groups. However, it does not replace application auth/TLS or host security.

### Q4. Is publishing port `8080` necessary for two containers on the same user-defined bridge to communicate?

**Hint:** Normally no; internal connectivity uses container IP/name and listening port. Publishing creates host/external reachability and must be managed separately.

### Q5. Do VXLAN tunnels encrypt all payloads?

**Hint:** No. VXLAN is encapsulation. Confidentiality requires encryption such as TLS/mTLS, IPsec/WireGuard, or a properly configured encryption mechanism.

### Q6. Does an ingress NetworkPolicy selecting `orders-api` restrict where `frontend` can send traffic?

**Hint:** No. It restricts traffic entering `orders` Pods. `frontend`'s outbound traffic is governed by egress isolation/policies selecting `frontend`.

### Q7. Two NetworkPolicies select the same Pod: one allows TCP/8080 and one allows TCP/9090. What is the result?

**Hint:** The union of allowed flows per policy semantics—the later policy does not overwrite the earlier one.

### Q8. Why does placing `podSelector` and `namespaceSelector` in one `from` item differ from placing them in two `from` items?

**Hint:** Same item combines conditions (AND). Two items are alternatives (OR), which can widen permitted sources.

### Q9. After enabling default-deny egress, why do DNS queries time out?

**Hint:** UDP/TCP 53 resolver traffic has not been allowed, or actual DNS traffic routes through CoreDNS/NodeLocal differently from the policy selector. Measure the actual path.

### Q10. Which Pods does a Service ClusterIP point to?

**Hint:** The Service controller/datapath uses endpoints (such as EndpointSlices) matching the Service selector and readiness state. Pod IPs and membership change over time.

### Q11. Why does `kubectl get networkpolicies` returning results not prove traffic is blocked?

**Hint:** The API server accepts resources, but the CNI might not support or enforce them. Policy verdicts and negative tests are needed.

### Q12. Does mTLS between sidecar proxies mean app-to-app end-to-end TLS?

**Hint:** Not by default. Apps often speak plaintext to their local proxies while mTLS runs between proxies. Identify exact TLS termination points.

### Q13. Why is a label `app=orders-api` not a cryptographic workload identity?

**Hint:** Labels are mutable metadata editable by authorized principals. Strong identity requires PKI/issuers/RBAC/admission and app authorization.

### Q14. Frontend is compromised, but is only allowed TCP/8080 to Orders. Is everything completely safe?

**Hint:** No. Attackers can still abuse Orders API endpoints within the allowed flow, especially if Orders lacks authorization checks; host/IAM bypasses may also exist.

### Q15. Which security aspects change when `hostNetwork: true` is set on a Pod?

**Hint:** The Pod shares the host netns; port/interface visibility and NetworkPolicy enforcement scope change. Host firewalls, minimal privileges, and CNI behavior must be evaluated.

### Q16. Why is an `ipBlock` over a Pod CIDR usually a poor way to authenticate services?

**Hint:** Pod IPs churn and may undergo NAT; CIDRs do not distinguish workload identity or business roles, and CNI policy semantics vary. Prefer selectors and workload identities where appropriate.

### Q17. A flow log shows the IP of a deleted Pod. Can you use the current Pod list to attribute it immediately?

**Hint:** No. That IP may have been reassigned; historical UID/IP/node mappings at the exact timestamp are required.

### Q18. Why does `orders-api` reaching the DB on TCP/5432 not mean the DB must accept its queries?

**Hint:** NetworkPolicy permits network connectivity only; the DB still enforces TLS, database roles, credentials, IAM/app permissions, and auditing.

### Q19. A Pod fails to resolve a Service name, yet reaches the Pod IP directly. What should you inspect?

**Hint:** CoreDNS/NodeLocal, DNS egress, Service name/namespace, cluster domain, `resolv.conf`, and Service selectors.

### Q20. Why can probing a TCP port from a debug Pod in another namespace yield misleading results?

**Hint:** NetworkPolicy evaluates sources by Pod/namespace labels and isolation state. A debug Pod with different labels/identity does not reflect the real frontend's permissions.

### Q21. Can standard NetworkPolicy block specifically the HTTP path `/admin`?

**Hint:** Not with the standard NetworkPolicy API. Use an application/gateway/service mesh/WAF or a supported, verified CNI L7 extension.

### Q22. Is a container with access to the Docker socket and host root constrained by bridge network policy?

**Hint:** Never treat a bridge as a security boundary against a principal holding strong runtime/host privileges; secure the daemon socket, host, capabilities, and tenancy boundaries.

## 23. Checklist for Secure Container-to-Container Communication

### 23.1. Network Model and Inventory

- [ ] Mapped application-to-application flows, container/Pod IPs, network namespaces, Docker bridges, Kubernetes Services, CNI datapaths, and external dependencies.
- [ ] Distinguished **shared-Pod/netns containers** from **separate Pods**; never treated `localhost` as a security boundary within a Pod.
- [ ] Inventoried workloads, namespaces, service accounts, network labels, Pods/Services, ports, host networking, NodePorts/LoadBalancers, and public endpoints.
- [ ] Separated Docker/Compose workloads into functional networks; avoided putting all apps, DBs, and admin tools on one shared bridge.
- [ ] Kept host port publishing intentional, bound to exact interfaces, and backed by host/cloud firewalls.
- [ ] Documented the active CNI implementation, network mode (overlay/VPC-native/eBPF/bridge), and routing/encapsulation; never assumed uniform datapaths across clusters.
- [ ] Documented node-to-node/Pod-to-Pod paths and encryption scope; never confused VXLAN/Geneve with encryption.
- [ ] Evaluated IPv4/IPv6, `localhost`, Pod IPs, Service IPs, DNS, private endpoints, and cross-cluster addresses.

### 23.2. NetworkPolicy and Segmentation

- [ ] Verified the **cluster CNI enforces standard NetworkPolicy**; API resource existence alone is insufficient.
- [ ] Applied ingress/egress isolation to target Pods via selectors and `policyTypes`.
- [ ] Established default-deny baselines per namespace/workload via canary rollout alongside minimal allowlists.
- [ ] Verified source egress and destination ingress **independently**, including paths targeting Service VIPs.
- [ ] Accounted for NetworkPolicies having **additive allow rules**, with no ordered deny in the standard API.
- [ ] Written `namespaceSelector` and `podSelector` with exact AND/OR semantics and protected label-modification permissions.
- [ ] Matched ingress rules to real service ports/target ports; tested Service NAT behavior on the active CNI.
- [ ] Permitted DNS egress to actual resolvers as needed, covering UDP/TCP and NodeLocal/CoreDNS paths.
- [ ] Avoided using broad `ipBlock` rules or dynamic Pod CIDRs in place of security identity.
- [ ] Applied appropriate egress policies and private routing (where needed) for external DBs, queues, cloud APIs, and partner endpoints.
- [ ] Used dedicated L7/FQDN solutions when required rather than attributing non-standard features to Kubernetes NetworkPolicy.
- [ ] Assessed host/node traffic, `hostNetwork`, `hostPort`, NodePort, LoadBalancer, and metadata paths with separate enforcement points.

### 23.3. Authentication, Encryption, and Workload Identity

- [ ] Used TLS/mTLS for app and service-to-service connections per threat model, with verified CA/SAN/server identities.
- [ ] Defined issuers, namespace/cluster/trust-domain scopes, and PKI lifecycles for workload identities.
- [ ] Enforced application authorization, token scopes, user roles, and DB credentials independently of mTLS handshakes.
- [ ] Verified sidecar/mesh proxy policies are enforced (strict vs permissive), with bypass paths and certificate rotations tested.
- [ ] Prevented secrets/tokens from appearing in logs, extra mounts, or cluster-wide secret read grants.
- [ ] Restricted Kubernetes RBAC, Pod Security, admission policies, and IAM for creating privileged workloads or editing labels/NetworkPolicies.
- [ ] Restricted Docker sockets, `hostPath` mounts, host networking, and `CAP_NET_ADMIN`/privileged mode strictly to operational need.
- [ ] Protected SSRF/metadata service paths across multiple layers rather than relying on one NetworkPolicy.

### 23.4. Resilience, Observability, and Response

- [ ] Verified Kubernetes Pod readiness and Service EndpointSlices reflect actual traffic-ready workloads.
- [ ] Configured appropriate timeouts, retries, idempotency, and circuit breakers to prevent request storms during CNI/DNS/mTLS issues.
- [ ] Monitored source/destination **Pod UID**, namespace, node, Service, protocol/port, flow verdict, and timestamp.
- [ ] Understood CNI telemetry, overlay/NAT/conntrack limitations; never relied solely on source IP to attribute workloads.
- [ ] Monitored DNS, CNI agents, Service datapaths, HTTP 5xx, mTLS failures, packet drops, and network config changes.
- [ ] Maintained positive tests for allowed flows **and** negative tests for denied flows from exact source labels/identities.
- [ ] Tested NodePort, load balancer, egress proxy, IPv6, host networking, and private endpoint paths where present.
- [ ] Used staged deployments, versioned policies with rollback, out-of-band management, and change approvals.
- [ ] Maintained IR playbooks for compromised Pods, unexpected east–west flows, CNI failures, and service identity/key compromises.
- [ ] Protected logs/PCAPs with retention, RBAC, and privacy rules; avoided capturing unneeded full payloads or credentials.
- [ ] Defined clear lab/resource cleanup procedures so no diagnostic endpoints or test credentials remain exposed afterward.

### 23.5. Quick Decision Table

| Problem to Solve | Appropriate Control Layer | Verification Method |
|---|---|---|
| Frontend must not call DB directly | NetworkPolicy ingress/egress, DB firewall | Frontend→DB DENY; API→DB ALLOW |
| Caller service must prove identity | mTLS/workload identity | Wrong cert rejected despite TCP reachability |
| Only authorized callers may invoke `/admin` | App authorization/L7 policy | Authorized vs unauthorized callers return expected codes |
| Pod needs DNS under egress isolation | Egress rule to actual resolver | Resolve service name from source Pod |
| App unreachable outside intended ingress | Service exposure, host/cloud firewall | Negative tests on NodePort/hostIP/direct Pod paths |
| Detect lateral movement after compromise | CNI/flow logs, runtime/EDR, app audit | Correlate source Pod UID, policy verdict, app events |
| Cross-node traffic needs encryption | TLS/mTLS or supported node-level encryption | Inspect actual TLS/overlay design; test interoperability |
| Label edits must not silently open access | Default deny, RBAC/admission, GitOps tests | Review selectors; run positive/negative regressions |
| Recover when CNI agent fails | CNI runbook, HA/control-plane protection | CNI health + allow/deny tests after recovery |

**Takeaway:** Secure container-to-container communication begins with **understanding network namespace boundaries and real packet paths**, then restricting **which source Pods/containers may reach which destinations and ports**. Docker bridges, Kubernetes Services, CNI, and NetworkPolicy solve routing and segmentation within their respective scopes; **TLS/mTLS and application authorization** solve peer authentication and business permissions. A sound design proves not only that valid requests succeed, but that **unauthorized paths are denied**, even across DNS, NAT, overlays, Service VIPs, privileged workloads, and cross-node or cross-cluster connections.
