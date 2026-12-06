# Node, Pod, and Service Addressing Model and Communication Flows

> **Chapter: Cluster Networking.** This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practice deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and safe operating principles. This topic explains **Node IP, Pod IP, and Service IP** types, the difference between a destination address and the actual backend receiving packets, and the traffic paths **within a Pod, between nodes, through a Service, from outside, and out of the cluster**.

## Learning Objectives

After this lesson, you can:

1. Distinguish **node addresses**, **Pod addresses**, **Service ClusterIPs**, and DNS names; know which components own, allocate, and update them.
2. Explain why containers in the same Pod share a network namespace/IP/port space and communicate via `localhost`, while two different Pods use Pod IPs or Services.
3. Describe the **Pod → Pod** flow on the same node and between two nodes, the role of **CNI**, underlay/overlay networks, routing, and connectivity conditions.
4. Describe the **Pod → Service → EndpointSlice → backend Pod** flow, distinguishing `port`, `targetPort`, `containerPort`, and readiness state.
5. Describe **external client → NodePort/LoadBalancer/Ingress/Gateway → backend** and **Pod → Internet/external service** flows, including NAT where applicable.
6. Read misbehavior symptoms in Service DNS, kube-proxy/dataplane, EndpointSlice, NetworkPolicy, and applications binding only `127.0.0.1`.
7. Practice deploying Deployments/Services and inspecting them with `kubectl` without changing cluster network infrastructure or interfering with production nodes.

## 1. Basic Network Model: Three Address Layers and One DNS Name

Kubernetes abstracts networking so applications do not need to know which node a Pod runs on. In a typical cluster, you encounter:

- **Node IP:** the address of a worker/control-plane machine on the infrastructure network; a node may have an `InternalIP`, `ExternalIP`, or multiple interfaces.
- **Pod IP:** the network address dedicated to a specific Pod; regular containers in the Pod share that address.
- **Service IP (ClusterIP):** a relatively stable virtual address for a Service; the dataplane maps requests to **one of the backend endpoints**.
- **Service DNS name:** a name resolved through cluster DNS, such as `web.net-lab.svc.cluster.local`, which typically returns the ClusterIP for a regular ClusterIP Service.

**Key takeaway:** Node IP is the address of the **machine**, Pod IP is the address of the **workload instance**, and ClusterIP is the **logical service** address. Do not use these address types interchangeably.

```mermaid
flowchart LR
    A["Client Pod<br/>Pod IP: 10.244.1.10"] -->|"DNS: web.net-lab.svc"| DNS["CoreDNS / cluster DNS"]
    DNS -->|"ClusterIP: 10.96.20.50"| A
    A -->|"TCP to 10.96.20.50:8080"| S["Service web:8080<br/>Virtual ClusterIP"]
    S -->|"Dataplane selects endpoint"| E["EndpointSlice<br/>PodIP:80"]
    E --> B["Pod web-1<br/>10.244.1.21:80"]
    E --> C["Pod web-2<br/>10.244.2.31:80"]
    N1["Node worker-1<br/>192.168.10.11"] --- A
    N1 --- B
    N2["Node worker-2<br/>192.168.10.12"] --- C
```

**All IPs in the diagram are hypothetical examples** and not output from a real cluster. The diagram uses the notation “Service → EndpointSlice → Pod” to describe **backend selection logic**; **an EndpointSlice is a control data object, not a machine/proxy that packets must pass through**. The dataplane on the node or eBPF handles packet forwarding based on synchronized endpoint information.

### 1.1 Address Identification Table

| Property | Node IP | Pod IP | Service ClusterIP |
|---|---|---|---|
| Represents | A node or node interface. | A Pod and its network namespace. | A logical Service. |
| Where to inspect | `Node.status.addresses`. | `Pod.status.podIP/podIPs`. | `Service.spec.clusterIP/clusterIPs`. |
| Who decides it | Infrastructure/node cloud/provider; kubelet updates status. | Network/CNI component allocates and configures per cluster architecture. | Kubernetes API/control plane allocates from the configured Service CIDR. |
| Changes when a Pod is replaced? | Usually unrelated to Pod lifecycle, though nodes can change IP. | **Can change** when a new Pod is created; do not treat Pod IP as a durable identity. | Usually retained during the Service lifecycle; **not** guaranteed to stay after deleting/recreating the Service. |
| Associated ports | Host process ports, kubelet, NodePort... | Process ports inside the Pod network namespace. | `Service.spec.ports[].port` mapped to `targetPort`. |
| When clients should use it | When targeting infrastructure/nodes or NodePort in an appropriate model. | When needing to reach a **specific Pod instance** and networking permits. | When targeting a logical backend through a Service. |

### 1.2 An IP Does Not Imply a Working Endpoint

The existence of an IP address does not guarantee the application is ready. A Pod can have a `podIP` while its container is still starting or its readiness probe has not passed. A Service can have a ClusterIP even with **no Ready backends**. A node can have an IP while being `NotReady` or subject to network policies.

To confirm traffic flow, check the **process listener**, Service selector labels, readiness/EndpointSlice, dataplane, DNS, NetworkPolicy, and **an actual test request**.

## 2. Network Namespace: What Do Containers in the Same Pod Share?

For a regular Pod **not using `hostNetwork`**, all application containers in the Pod share the same **network namespace**. This includes:

- **One set of interfaces/IPs** for the Pod (or both IPv4/IPv6 in a dual-stack cluster).
- **One TCP/UDP port space** for the Pod; two containers cannot simultaneously bind the same address/port/protocol in a conflicting manner.
- **Loopback `127.0.0.1`** (and `::1` if IPv6 is enabled): container A can call a process in container B of the **same Pod** over loopback.
- The same routing table for the network namespace; a Pod may have additional network interfaces/mechanisms if supported by the platform.

For example, a Pod has container `app` listening on `127.0.0.1:9000` and container `sidecar` in the same Pod. The sidecar can call `http://127.0.0.1:9000`. However, another Pod calling `http://<PodIP>:9000` may **fail to connect**, because the process only binds loopback instead of the Pod interface IP.

```mermaid
flowchart TB
    subgraph P["Pod A — shared network namespace"]
        APP["Container app<br/>listen 127.0.0.1:9000"]
        SIDE["Container sidecar"]
        LO["Loopback 127.0.0.1"]
        IP["Pod IP: 10.244.1.10"]
        SIDE --> LO --> APP
    end
    EXT["Pod B or Service client"] -->|"Calls 10.244.1.10:9000"| IP
    IP -. "Does not reach socket bound only to localhost" .-> APP
```

### 2.1 Binding `0.0.0.0` vs. Binding `127.0.0.1`

| Application bind | Calling `127.0.0.1:8080` in the same Pod | Another Pod calling `<PodIP>:8080` |
|---|---|---|
| `127.0.0.1:8080` | Usually works if the process is running. | Usually **fails**, because the listener is only on loopback. |
| `0.0.0.0:8080` | Usually works. | Works if networking and policy allow, as the listener accepts on all IPv4 interfaces. |
| `<PodIP>:8080` | Does not necessarily accept connections to `127.0.0.1`. | Works via that Pod IP. |

This is the first check when `kubectl exec ... curl localhost` succeeds but a Service cannot reach the Pod: **the bug is not always in the Service**.

### 2.2 `containerPort` Is Metadata, Not a Listener Opener

In YAML:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

This declaration **does not make the process automatically listen on TCP/8080**. The application must open the actual socket; a Service can also use a numeric `targetPort` even if the container does not declare `containerPort`. Declaring a named port makes Service/probe configuration clearer and validates the name.

### 2.3 The `hostNetwork: true` Exception

A Pod with `spec.hostNetwork: true` uses the **node's network namespace** instead of a separate Pod network namespace as usual. This can cause the Pod's displayed IP to match the Node IP and cause port collisions with host processes or other `hostNetwork` Pods.

Use it only when a node-level component genuinely requires it (such as certain infrastructure agents), because:

- Sharing the port space with the node increases conflicts and blast radius.
- NetworkPolicy/CNI rules may behave differently or cannot provide the same isolation guarantees as regular Pods.
- Security, Pod Security, DNS policy, and host permissions must be evaluated.
- Do **not** enable `hostNetwork` as a "quick fix" for web application Service/DNS issues.

If a `hostNetwork` Pod needs to resolve cluster DNS names, `dnsPolicy: ClusterFirstWithHostNet` may be required depending on configuration; do not assume the default `ClusterFirst` works properly in every environment.

## 3. Pod IP, Pod CIDR, and CNI: Conditions for Inter-Node Pod Communication

### 3.1 Kubernetes Pod-to-Pod Network Model

In typical Kubernetes networking, Pods have their own IP addresses within the cluster scope. The **Pod networking model** requires that:

1. Pods on the same node can communicate with other Pods via Pod IP addresses according to network/policy conditions.
2. Pods on **different nodes** can communicate directly via Pod IP addresses **without NAT translating the Pod address to a Node IP** on standard Pod-to-Pod paths.
3. Agents on a node (such as kubelet) can communicate with Pods on that node according to the cluster networking model.

Saying "no NAT between Pods" describes the **fundamental addressing model**; it does not forbid the dataplane from using encapsulation, forwarding, or NAT on **other** paths such as Services or outbound Internet traffic. Nor does it mean NetworkPolicy allows all traffic by default in every cluster: policies or firewalls can still block it.

### 3.2 What Is CNI Responsible For?

Kubernetes does not natively implement every Pod networking step. A **CNI plugin / network implementation** is used to configure networking when a Pod is created, such as:

- Allocating/configuring the Pod IP and interface inside the Pod network namespace.
- Connecting the Pod interface to the node's network path.
- Supporting packet delivery to Pods on other nodes via **native routing**, **overlay encapsulation** (VXLAN/Geneve...), eBPF mechanisms, or cloud VPC integration depending on the plugin.
- Some plugins also provide **NetworkPolicy** enforcement or replace the Service dataplane; not all CNIs share the same feature set.

Common implementations include Cilium, Calico, Flannel, and various cloud provider CNIs, though **exact behavior must be verified on the cluster in use**. Do not assume every cluster uses VXLAN, `kube-proxy`, or the same Pod CIDR.

### 3.3 Pod CIDR and Service CIDR Are Different

| Range | Typical Object | Notes |
|---|---|---|
| **Pod CIDR / Pod IP range** | Pod addresses. | May be split per node or allocated from CNI/IPAM; some cloud models assign IPs directly from the VPC. |
| **Service CIDR / ClusterIP range** | Virtual Service addresses. | Usually not addresses assigned to any physical NIC. |
| **Node subnet** | InternalIP or node interfaces. | Used for underlay, management, and node communication; may share VPC routing logic depending on design. |

**Hypothetical example, not a real configuration:** Node subnet `192.168.10.0/24`, Pod CIDR `10.244.0.0/16`, Service CIDR `10.96.0.0/12`. Chosen ranges must avoid overlapping with on-prem/VPC/VPN networks or networks that client Pods need to reach. Overlapping ranges can cause routes to external networks to be "blackholed" into the cluster.

### 3.4 Two Pod-to-Pod Paths

**On the same node:** Pod A sends packets from `PodIP_A` to `PodIP_B`. CNI virtual interfaces/bridges/eBPF dataplane deliver the packet to Pod B's network namespace on the node; there is no need to go through a NodePort/Service if the client calls the Pod IP directly.

**Across nodes:** Pod A on node X sends to Pod B on node Y. The CNI/underlay system must have routes or encapsulation to transport the packet between nodes, then deliver it into Pod B's network namespace. Node IPs may be used at the **underlay transport layer**, while applications inside the Pods still see Pod source/destination addresses under the non-NAT Pod-to-Pod model.

```mermaid
flowchart LR
    subgraph N1["Node X — 192.168.10.11"]
      PA["Pod A<br/>10.244.1.10"]
      C1["CNI / routing node X"]
      PA --> C1
    end
    subgraph N2["Node Y — 192.168.10.12"]
      C2["CNI / routing node Y"]
      PB["Pod B<br/>10.244.2.20"]
      C2 --> PB
    end
    C1 -->|"Underlay route or overlay tunnel"| C2
```

**Do not conclude from the diagram** that every Pod-to-Pod packet "goes through kube-proxy". **Direct Pod IP** calls and **Service ClusterIP** calls serve different roles; `kube-proxy` or the Service dataplane mainly handles service-address mapping.

### 3.5 Pod IP Is Not a Long-Lived Stable Name

Pods created by a Deployment can be replaced during rollouts, node drains, or rescheduling. A new Pod gets a new UID, name, and IP. Therefore, other applications should not hard-code a ReplicaSet Pod's `PodIP:port` to call a multi-replica service. Use **Service DNS/ClusterIP** to abstract away backend changes.

There are cases that intentionally need individual Pod addresses, such as StatefulSets, distributed systems, or per-instance scraping; in those cases use a **headless Service** and appropriate stable identification mechanisms rather than assuming a Pod IP is durable.

## 4. Service as a Logical Address: Selector, EndpointSlice, and Dataplane

A Service typically solves the question: **"How does a client reach an application when Pods can be created, deleted, and change IPs?"** A standard `ClusterIP` Service has:

- **`metadata.name/namespace`:** service identity, affecting its DNS name.
- **`spec.selector`:** selects backend Pods **in the same namespace** by labels.
- **`spec.ports[].port`:** the port clients use when accessing the Service.
- **`spec.ports[].targetPort`:** the final port on the Pod (number or container port name).
- **`spec.clusterIP`:** the allocated virtual Service address.
- **EndpointSlice:** a resource typically updated by controllers to describe backend addresses/ports and readiness conditions.

### 4.1 Port Mapping Example

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: net-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

With a backend Pod declaring:

```yaml
ports:
  - name: http
    containerPort: 80
    protocol: TCP
```

The client calls `web.net-lab.svc:8080`; the dataplane forwards to **PodIP:80** of an eligible backend. `containerPort: 80` only declares the port name for Kubernetes and tools; **the web process must actually listen on port 80**.

| Field | Example Value | Where Does It Apply? |
|---|---|---|
| `Service.spec.ports[].port` | 8080 | Client sends to `ServiceIP:8080` or `DNS:8080`. |
| `Service.spec.ports[].targetPort` | `http` | Kubernetes looks up the matching named port on the backend Pod, here port 80. |
| `containerPort` | 80 | Pod metadata used to map named targetPorts and probes. |
| `NodePort` (if present) | e.g., 30080 | Access port on the Node IP within permitted network scope. |
| Actual bound application port | TCP/80 | The final destination socket actually receiving requests. |

A Service can declare multiple ports or protocols; use port names to avoid confusion. `targetPort` can be a direct number, such as `80`; that **does not require** the Pod to declare `containerPort`, though the application must still listen on it properly.

### 4.2 EndpointSlice Stores Backend Addresses, Not a Proxy

For a Service with a selector, the EndpointSlice controller watches matching Pods to create/update EndpointSlices. A Service can have **multiple EndpointSlices**, so inspect all of them.

Common fields:

| EndpointSlice Field | Meaning |
|---|---|
| `metadata.labels["kubernetes.io/service-name"]` | Links the EndpointSlice to the Service name. |
| `addressType` | IPv4/IPv6 or supported address type. |
| `ports[].port` | Pod endpoint port for the corresponding Service port. |
| `endpoints[].addresses` | One or more backend addresses per the API. |
| `endpoints[].targetRef` | Usually references the backend Pod. |
| `endpoints[].conditions.ready` | Ready endpoint per controller semantics; special exceptions exist. |
| `endpoints[].conditions.serving/terminating` | Indicates continued serving capability and terminating state. |

For a standard Service, **Pod Ready** is the primary signal for a backend to be selected for new connections. However:

- A `Running` Pod is **not necessarily Ready**.
- A non-Ready Pod may still appear in an EndpointSlice with `ready: false`.
- A terminating endpoint may remain in the slice, usually with `ready: false`; `serving` can provide an additional signal for serving during drain.
- A Service with `publishNotReadyAddresses: true` is an **exception**: `ready: true` is no longer strict proof that the Pod has passed readiness; this feature is often used for certain peer discovery systems.
- A **selectorless** Service may have EndpointSlices created separately by a controller or administrator; do not infer it via automatic Pod selectors.

### 4.3 How Does the Dataplane Forward Packets?

When a client sends a TCP SYN to `ClusterIP:port`, the **cluster's Service-handling component** forwards it to a backend endpoint. Depending on the environment:

- `kube-proxy` uses kernel mechanisms like iptables/nftables (and in older/corresponding deployments, IPVS may be seen);
- An eBPF CNI/dataplane may replace or coexist with `kube-proxy`;
- Managed Kubernetes providers may integrate their own mechanisms for Services and load balancing.

Conceptually, backend selection for a Service usually happens at the **flow/connection** level, not necessarily picking a different Pod per HTTP request. **Keep-alive/HTTP2 connections** may continue using the same backend, and `kube-proxy` is not an **HTTP reverse proxy**. Do not expect a Service to perform TLS termination, HTTP retries, circuit breaking, cookie-based sticky sessions, or URL-based routing on its own: these require Ingress/Gateway/service mesh/proxies if deployed.

Equal 50/50 load balancing across two Pods is not guaranteed. Results depend on dataplane algorithms, connection reuse, topology, `sessionAffinity`, and endpoint readiness.

## 5. In-Cluster DNS: From Service Name to Destination Address

In a typical cluster, **CoreDNS** (or an equivalent DNS service) provides names for Services. The full name usually follows the form:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Example:

```text
web.net-lab.svc.cluster.local
```

**`cluster.local` is only a common cluster domain**, not mandatory; a cluster can use a different domain. Pods are usually configured with `dnsPolicy: ClusterFirst` and an `/etc/resolv.conf` containing search domains to allow shortened names.

| Where Is the Client? | Name to Call Service `web` in Namespace `net-lab` | Notes |
|---|---|---|
| Pod in the same namespace `net-lab` | `web` or FQDN. | Search domains resolve the short name. |
| Pod in namespace `other-lab` | `web.net-lab` or FQDN. | `web` alone may look up Service `web` in the **current namespace**, not `net-lab`. |
| Machine outside the cluster | FQDN `*.svc.cluster.local` usually **does not resolve/connect automatically**. | Requires appropriate exposure/DNS routing. |

**Do not confuse:** a DNS name can resolve to an IP while connections to that IP still fail due to missing Ready endpoints, NetworkPolicy, dataplane issues, or the app not listening on the right port. DNS resolves **name → address**; it does not fix ports or network permissions.

### 5.1 ClusterIP, Headless Service, and ExternalName

- **ClusterIP Service:** DNS typically returns one or more ClusterIPs corresponding to the IP families; clients connect through the Service dataplane.
- **Headless Service** (`clusterIP: None`): no virtual ClusterIP is allocated; DNS can return **endpoint/Pod** addresses directly according to publish conditions, suitable for per-instance discovery. Clients may pick addresses themselves and must handle endpoint changes.
- **ExternalName Service:** returns a DNS CNAME to the configured external name; **does not create a Kubernetes proxy/load balancer** for that name. Do not assume `targetPort`/readiness/Pod selectors work like an internal Service.
- **Dual-stack:** Services/Pods may use IPv4, IPv6, or both depending on the cluster; check `clusterIPs`, `ipFamilies`, and `podIPs` instead of assuming a single IP.

Using a headless Service as a "trick to bypass kube-proxy and fix every error" is not recommended; it changes discovery/load-balancing semantics and client responsibilities.

## 6. Five Common Communication Flows

### 6.1 Flow A — Container ↔ Container in the Same Pod

**Example:** container `frontend` calls sidecar `auth-proxy` via `127.0.0.1:9000`.

```text
Container A in Pod X
  → 127.0.0.1:9000 (loopback of Pod X's network namespace)
  → container B in the same Pod X
```

No Service/DNS/NodePort is needed for this loopback flow. If container B is not running or binds the wrong port, the connection still fails. And if ports conflict between two containers in the same Pod, the runtime may prevent the second process from binding.

### 6.2 Flow B — Pod ↔ Pod (Same-Node/Cross-Node)

**Example:** API Pod `10.244.1.10` connects directly to cache Pod `10.244.2.20:6379`.

```text
API Pod:10.244.1.10 → CNI route/overlay/underlay → cache Pod:10.244.2.20:6379
```

Calling a Pod IP directly is useful for debugging, per-instance scraping, or systems requiring peer identity. However, if the cache Pod belongs to a Deployment, its IP can change on rollout. For standard application services, use Service `cache.namespace.svc` to avoid depending on Pod IPs.

**Typical symptom:** Pod A can call Pod B directly on the same node, but cross-node calls time out. Think of **CNI routes/tunnels, inter-node firewalls, MTU, or NetworkPolicy** rather than rushing to fix Service DNS.

### 6.3 Flow C — Pod → Service → Backend Pod

**Example:** client Pod calls `http://web.net-lab.svc:8080/`.

```text
Client Pod
  → DNS: web.net-lab.svc → ClusterIP
  → opens TCP to ClusterIP:8080
  → Service dataplane selects Ready endpoint, e.g., 10.244.2.31:80
  → CNI delivers packet to backend Pod
  → container with application listening on TCP/80
```

Along this path:

1. DNS resolves the Service name, not a ReplicaSet name.
2. The Service selector/EndpointSlice defines the **backend set**.
3. Readiness determines normally eligible endpoints.
4. The dataplane performs IP/port mapping; implementations may use DNAT or eBPF.
5. CNI ensures packet delivery to the destination Pod IP.
6. The application actually returns HTTP responses or errors according to its state.

If a backend Pod is replaced while the Service remains, clients typically keep using the same Service DNS/ClusterIP; existing connections may still be disrupted as the backend is replaced. **A Service does not guarantee zero-downtime if there is only one Pod, misconfigured readiness, or missing graceful shutdown.**

### 6.4 Flow D — External Client → In-Cluster Application

Common paths:

| Mechanism | Destination Used by External Client | Conceptual Path | Notes |
|---|---|---|---|
| **NodePort** | `NodeIP:nodePort`. | Packet enters node, Service dataplane forwards to backend Pod. | Usually in the configured NodePort range (commonly `30000–32767` by default); requires firewall/security group/routing. |
| **LoadBalancer Service** | IP/hostname of load balancer provisioned by cloud/on-prem integration. | LB → node/dataplane or Pod directly depending on provider → backend. | Kubernetes does not provision public IPs on its own without a suitable LB controller/provider. |
| **Ingress** | Hostname/URL to Ingress controller. | Edge LB/controller proxies HTTP(S) → Service/Pod. | An Ingress resource by itself does not forward traffic without a controller. |
| **Gateway API** | Listener/Route managed by Gateway controller. | Gateway dataplane → backendRef/service/endpoint as configured. | Requires Gateway controller and CRDs; inspect the corresponding TLS/HTTP or TCP layer. |
| **port-forward** | `127.0.0.1:localPort` on the machine running `kubectl`. | Local client → Kubernetes API/kubelet → selected Pod. | **Does not fully verify** DNS/ClusterIP/kube-proxy/dataplane for in-cluster clients. |

**Distinguish inbound Ingress from NetworkPolicy ingress:** "Ingress" (the API resource) is a way to provide external HTTP(S) routing; "ingress" in NetworkPolicy is the rule for **traffic entering a Pod**. The two concepts are not identical.

#### `externalTrafficPolicy` and Source Address

On NodePort/LoadBalancer Services, `externalTrafficPolicy: Cluster` (usually the default) allows distribution to backends on other nodes, but on some paths can **change the source IP** due to SNAT. With `externalTrafficPolicy: Local`, external traffic is preferred/sent only to **local node endpoints** and typically **preserves the client source IP**, but a healthy backend must exist on the receiving node; LB health checks and node selection strategy are needed.

Absolute IP preservation is not guaranteed across every upstream load balancer, proxy, or NAT. If the real client IP is needed for auditing/rate limiting, understand the entire chain LB → Ingress/Gateway → application, how `X-Forwarded-For` or Proxy Protocol is used when configured, and header trust boundaries.

### 6.5 Flow E — Pod → External Service / Internet

**Example:** API Pod calls `https://api.partner.example`. The path might be:

```text
Pod IP:10.244.1.10
  → CNI / node route
  → egress NAT gateway or cloud networking
  → Internet/VPN/private endpoint
  → partner API
```

On many clusters, Pod IPs are not publicly routable on the Internet, so outbound traffic is often **SNATted** to a Node IP or **NAT Gateway/egress gateway** IP. However, not all clusters perform NAT the same way: Pods with VPC-routable addresses, IPv6, egress gateways, or private network links may use different models.

Important implications:

- External backends may see the **egress public IP**, not the Pod IP, so IP allowlists must match the actual network design.
- Egress addresses can change when nodes/routes/NAT gateways change unless designed to be static.
- Egress NetworkPolicy, firewalls, proxies, DNS, and TLS can block traffic before it reaches the backend.
- If external name resolution works but HTTPS connections time out, distinguish DNS, egress policy, route/NAT, firewall, and backend issues; do not assume CoreDNS is at fault.

## 7. NetworkPolicy: Model Reachability Does Not Mean Policy Permits It

Under the Kubernetes model, Pods can communicate with Pods without NAT inside the cluster. **NetworkPolicy** is an optional layer to restrict traffic into/out of Pods on network plugins that support enforcement.

Key points to remember:

- **If no NetworkPolicy selects a Pod**, traffic in the relevant direction is generally allowed under the Kubernetes default model; however, platform firewalls/meshes/CNI policies can still block it.
- When a Pod is selected by an `Ingress`-type NetworkPolicy, only sources/ports allowed by the **union of ingress policies** can enter the Pod; policies have additive semantics.
- Similarly for `Egress`: a Pod is isolated for egress when an egress policy selects it.
- Traffic between two Pods must satisfy **the destination Pod's ingress and the source Pod's egress** when those directions are isolated by policies.
- Standard NetworkPolicy mainly uses Pod/namespace selectors, CIDRs, and ports/protocols; it is not a default L7 firewall with URL/TLS/username rules.
- If the CNI does not support NetworkPolicy, the API may **accept the manifest without enforcing restrictions**. Always verify the dataplane.

### 7.1 Example Policy Allowing Only Test Pods to Call Web

By default, the example below selects Pods with label `app: web` in namespace `net-lab`, allowing TCP/80 ingress only **from Pods in the same namespace** labeled `role: tester`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-testers-to-web
  namespace: net-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: tester
      ports:
        - protocol: TCP
          port: 80
```

This policy is **not** required for a Service to function; it is an extension exercise on traffic control—**do not apply it to the basic lab unless you intentionally want to test traffic blocking**. It can block clients lacking the matching label. For special systems, probe paths from the node, hostNetwork, and NAT/proxies may be subject to CNI-specific enforcement behavior; measure before deploying to production.

**Do not equate Service selectors with NetworkPolicy selectors:** Service selectors identify **backends**; NetworkPolicy selectors identify **Pods to which rules apply**, and selectors in `from/to` describe allowed sources/destinations.

## 8. Hands-On Lab: Node IP, Pod IP, ClusterIP, and Traffic Paths

**Objective:** create two web replicas, a ClusterIP Service, and a tester Pod; verify traffic via DNS/Service and directly to Pod IPs. This lab does not require modifying CNI, `kube-proxy`, or firewalls. Only run on a cluster you are authorized to modify.

### 8.1 Step 1 — Check Context, Namespace, and Addresses (Read-Only)

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.addresses}{"\n"}{end}'
kubectl get namespace net-lab
kubectl get services --all-namespaces
```

Observe Node `InternalIP`/`ExternalIP`; do not assume Kubernetes "has a public IP" just because a Node has an InternalIP. On managed clusters, ExternalIP may not be published in the API.

If `net-lab` does not exist yet and creating it **in the lab** is permitted:

```bash
kubectl create namespace net-lab
```

If you do not have permission to create namespaces, use an assigned lab namespace and update `metadata.namespace` in all manifests accordingly.

### 8.2 Step 2 — Create the Deployment and Service

Save the manifest to `web-net-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: net-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 1
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: net-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

**Design rationale:** Default Nginx in the example image typically listens on port 80 on configured interfaces; the Service uses port 8080 and named targetPort `http` pointing to 80. With a different Nginx image/config, verify the listener. The image tag `nginx:1.27` is for illustration only; pin digests and use an organization-approved registry in real environments.

Validate before writing:

```bash
kubectl apply --dry-run=server -f web-net-lab.yaml
kubectl diff -f web-net-lab.yaml
```

Only after confirming the **lab** context is correct, apply:

```bash
kubectl apply -f web-net-lab.yaml
kubectl rollout status deployment/web -n net-lab --timeout=180s
kubectl get deployment web -n net-lab
kubectl get pods -n net-lab -l app=web -o wide
kubectl get service web -n net-lab -o wide
```

Server-side dry-run only validates schema/admission against the API; it **does not verify** that Pods will get IPs, pull images, or that the Service will forward traffic successfully. `kubectl diff` may return exit code 1 when expected differences exist.

### 8.3 Step 3 — Identify Pod IPs and ClusterIP

```bash
kubectl get pods -n net-lab -l app=web -o wide
kubectl get pods -n net-lab -l app=web -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.podIP}{"\t"}{.spec.nodeName}{"\n"}{end}'
kubectl get service web -n net-lab -o yaml
kubectl get endpointslices -n net-lab -l kubernetes.io/service-name=web -o yaml
```

Compare the values:

1. The two Pods may land on the **same or different nodes** depending on the scheduler; do not assume one replica per node.
2. Each regular Pod has its own Pod IP. Do not treat `containerPort` as an IP or confuse that IP with a Node IP.
3. The Service has a ClusterIP (since `type: ClusterIP`) and port 8080.
4. The EndpointSlice contains backend addresses, port 80, and `ready` state. Do **not** expect the EndpointSlice to list the ClusterIP as a backend.
5. If the EndpointSlice has no Ready endpoints despite Pods having IPs, check readiness and selectors before concluding CNI is broken.

### 8.4 Step 4 — Create a Tester Pod and Verify DNS/HTTP

Create a tester Pod with label `role: tester` only in the lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-tester
  namespace: net-lab
  labels:
    role: tester
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Save as `net-tester.yaml`, then:

```bash
kubectl apply --dry-run=server -f net-tester.yaml

# WRITE COMMAND in lab:
kubectl apply -f net-tester.yaml

kubectl get pod net-tester -n net-lab -o wide
kubectl describe pod net-tester -n net-lab
```

Proceed only once the tester Pod is Running. Use tools included in BusyBox:

```bash
# Service DNS in the same namespace:
kubectl exec -n net-lab net-tester -- nslookup web

# DNS name with namespace:
kubectl exec -n net-lab net-tester -- nslookup web.net-lab.svc.cluster.local

# HTTP through Service port 8080:
kubectl exec -n net-lab net-tester -- wget -qO- http://web:8080/

# View resolver configuration:
kubectl exec -n net-lab net-tester -- cat /etc/resolv.conf
```

If the cluster uses a domain other than `cluster.local`, the sample FQDN query may fail while `web` succeeds; check the actual search domain in `/etc/resolv.conf`. Minimal busybox images may lack certain tools depending on build; if so, use an organization-approved debug image rather than installing network packages manually in production Pods.

**Result analysis:** `nslookup web` proves DNS resolves the name; `wget http://web:8080/` tests DNS + Service dataplane + backend Pod + HTTP app along the in-cluster client path.

### 8.5 Step 5 — Compare Direct Pod IP Flow vs. Service Flow

Get an actual Pod IP from Step 3; **do not copy example IPs from the documentation**. Replace `<ip-web-pod>`:

```bash
# Call the endpoint Pod IP:80 directly, bypassing the Service VIP.
kubectl exec -n net-lab net-tester -- wget -qO- http://<ip-web-pod>:80/

# Call the Service again:
kubectl exec -n net-lab net-tester -- wget -qO- http://web:8080/
```

The two commands traverse **different logical paths**. If calling the Pod IP directly succeeds while calling the Service fails, prioritize checking Service selector, `targetPort`, EndpointSlice, `kube-proxy`/Service dataplane, and related policies. If **both fail**, check Pod readiness/listener, network policy, CNI/routes between Pods, or firewalls. If only one Pod IP fails, inspect that specific Pod and its host node.

### 8.6 Step 6 — Scoped Cleanup

Delete only the lab resources you created; do not delete shared namespaces:

```bash
kubectl delete pod net-tester -n net-lab --ignore-not-found
kubectl delete deployment web -n net-lab --ignore-not-found
kubectl delete service web -n net-lab --ignore-not-found
```

`delete` commands are **write commands**; always verify context and ownership first. Do not touch CNI/Service CIDR, NodePort firewalls, `kube-proxy` DaemonSets, or production NetworkPolicies while practicing this lesson.

## 9. Diagnostic Workflow Along the Packet Path

### 9.1 Separate "DNS Cannot Resolve" from "DNS Works but TCP Fails"

| Observation | Layer to Check First |
|---|---|
| `nslookup web` returns NXDOMAIN | Wrong namespace, Service does not exist, wrong name, incorrect search domain/cluster domain. |
| `nslookup web` times out | Pod DNS config, CoreDNS, `kube-dns` Service, network policy for UDP/TCP 53, CNI/dataplane. |
| DNS returns ClusterIP but `wget web:8080` times out | Service port, Ready endpoints, NetworkPolicy, dataplane, CNI route, or Pod app. |
| ClusterIP works but FQDN fails | DNS/service discovery is the primary suspect, not the Pod listener. |
| Direct Pod IP:80 works, ClusterIP:8080 fails | Selector, EndpointSlice, Service `targetPort`, or Service dataplane. |
| Same-node works, cross-node fails | CNI inter-node routing/tunnel, underlay firewall, MTU, network policy, node health. |
| Service works inside cluster but Internet cannot reach it | Not exposed, LB/NodePort/Ingress/Gateway controller, firewall, external DNS, or external routing. |
| Pod reaches Internet but partner does not see the allowlisted IP | SNAT/egress gateway/cloud NAT, multi-node egress; `externalTrafficPolicy` does **not** control normal egress. |

**Do not rely solely on error codes:** timeouts, connection refused, and HTTP 404/503 can originate from different layers depending on proxy, CNI, or application. Gather authorized logs/traces/packet captures to pinpoint the layer, and do not dump sensitive payloads.

### 9.2 Read Resources in Order

```bash
# Context and objects:
kubectl config current-context
kubectl get pods -n net-lab -o wide
kubectl get service -n net-lab
kubectl get endpointslices -n net-lab

# Selectors and ports:
kubectl get service web -n net-lab -o yaml
kubectl get pods -n net-lab -l app=web --show-labels
kubectl get endpointslices -n net-lab -l kubernetes.io/service-name=web -o yaml

# Pods and network policies:
kubectl describe pod -n net-lab <ten-pod>
kubectl get networkpolicy -n net-lab
kubectl get events -n net-lab --sort-by=.metadata.creationTimestamp
```

Read all three addresses at the same point in time: **Node IP**, **Pod IP**, **ClusterIP**. If a Service is rolling out and Pod IPs just changed, observations at two different times can differ; capture a consistent snapshot of metadata/state when analyzing.

### 9.3 Practical Failure Matrix

| Symptom | Common Hypothesis | Priority Evidence |
|---|---|---|
| `Service ClusterIP` exists, no backends | Selector mismatch, Pods not Ready, Service/Pods in different namespaces. | `Service.spec.selector`, `Pod.labels`, EndpointSlice conditions. |
| Pod `Running` but receiving no traffic | Readiness failed, app binds only localhost, wrong port/path. | `describe pod`, app logs, actual listener, and Pod Ready state. |
| Service `port: 8080` but app listens on 80 | Need `targetPort: 80` or named port pointing to 80. | Service ports and container listener. |
| Pod A ping/tcp to Pod B works same-node, fails cross-node | Routing/encapsulation/underlay/CNI; node/namespace policies. | Node mapping, CNI health, events, and authorized packet path. |
| Service DNS resolves but HTTP 503 | Backends may be unready, Ingress/mesh proxy error, app returning 503. | Read EndpointSlice, app/Ingress logs, HTTP response headers. |
| External NodePort access times out | Node firewall/security group, LB routing, no local endpoint with `Local` policy. | Service type/nodePort/externalTrafficPolicy, LB node health. |
| `LoadBalancer EXTERNAL-IP <pending>` | Provider/controller has not provisioned LB or missing permissions/IPs. | Service events, LB controller/provider config. |
| Headless Service returns multiple Pod IPs | Normal endpoint discovery behavior, not a ClusterIP VIP. | `Service.spec.clusterIP: None`, DNS answers/endpoint conditions. |
| `kubectl port-forward` works but Service does not | Port-forward uses a separate API/kubelet path. | Compare test from a client Pod via DNS/ClusterIP, EndpointSlice, policies. |
| Ingress applied but unreachable | Missing ingress controller, wrong class/host/TLS/routing. | `IngressClass`, controller status/logs, LB/DNS. |
| Pod cannot call Internet by name | Could be DNS, egress NetworkPolicy, NAT/route, proxy, or TLS. | Separate DNS query from TCP to known IP per security policy. |
| Same Service but requests mostly hit one Pod | Keep-alive/connection-level balancing or affinity. | Connection reuse, `sessionAffinity`, dataplane/provider. |
| Only some Pods fail after rollout | Pods changed IP, some endpoints not Ready yet, node-specific CNI/route. | Pod age, EndpointSlice, per-node health, and readiness. |

### 9.4 Do Not Confuse the API Path with the Data Path

A successful `kubectl get pod` proves **the operator machine can reach the Kubernetes API server**; it **does not prove** the Pod has network connectivity to backends or that clients can reach it via ClusterIP. Similarly:

- `kubectl logs` and `kubectl exec` operate via API/kubelet mechanisms and supporting components; they can still work when Service networking is broken.
- `kubectl port-forward` connects over a separate tunnel; its result does not replace testing from a **client Pod** to DNS/Service.
- `ping`/ICMP may be blocked or images may lack tools; applications use TCP/UDP, so test the right **protocol/port**.
- `curl 127.0.0.1` inside a Pod only tests loopback and does not guarantee the process binds the Pod IP.

## 10. Security and Safe Operations

### 10.1 Separating Networking and Permissions

- **RBAC** restricts who can read/modify Kubernetes API resources; it does **not** replace NetworkPolicy for traffic between Pods.
- **NetworkPolicy/CNI policy** restricts traffic paths by labels/IPs/ports, and does not inherently control permissions to call the Kubernetes API.
- **TLS/mTLS**, service identity verification, and application authentication must be applied at the appropriate layer; Service IP/ClusterIP **does not provide automatic TLS**.
- **Namespaces** organize resources and scope Service selectors/NetworkPolicy selectors; they **do not automatically isolate networks** without policies.
- **Node firewalls/cloud security groups** affect underlay/external traffic; a misconfigured rule can impact inter-node CNI, NodePort, or egress.

### 10.2 Do Not Hard-Code Short-Lived IPs

Store application backend endpoint configurations using **Service DNS**, rather than hard-coding static Pod IPs in code. When workloads need stable per-Pod identity, use StatefulSets/headless Services and understand per-replica DNS; note that Pod IPs can still change when a Pod is recreated even if its name is stable.

For external provider IP allowlists, manage **egress gateway/NAT IPs** per architecture instead of Pod IP lists. Example IPs in this lesson must not be copied into production network rules.

### 10.3 Testing Network Changes by Packet Direction

If you must change NetworkPolicy, Ingress/Gateway, CNI, or Services:

1. Identify valid flows: source, destination, protocol/port, DNS, and workload type.
2. Check cross-namespace impact, health probes, metrics, kubelet/node agents, and sidecars.
3. Configure via reviewed GitOps/manifests and deploy in a lab/small pool if feasible.
4. Measure actual requests and EndpointSlice state, not just API `Applied` status.
5. Prepare a rollback for policy/routing/config independent of Pod image rollback; verify packets after reverting.

Do not edit iptables/eBPF/CNI directly on nodes without a platform procedure: many systems continuously reconcile and will overwrite changes or disrupt the entire cluster.

## 11. Applied Scenarios

### Scenario A — Frontend Pod Reaches Localhost, but Service Cannot Connect

An application in a Pod responds to `curl 127.0.0.1:8080`, yet the Service forwards to `PodIP:8080` and gets connection refused. The cause may be that the process only binds `127.0.0.1`. Verify the listener, configure binding to `0.0.0.0` or the appropriate Pod IP, and retest from **another client Pod**. Do not edit `containerPort` to "open" the port.

### Scenario B — Service Has a ClusterIP, but All Backend Pods Are NotReady

Clients still resolve DNS to the ClusterIP; however, the EndpointSlice lacks Ready endpoints, or endpoints have `ready: false`. This is not a DNS failure. Diagnose readiness, startup/sidecars, selector labels, app config, and resources.

### Scenario C — Internal Pod Traffic Works Same-Node, Times Out Cross-Node

The issue likely lies in inter-node CNI routing, encapsulation, underlay firewall, MTU, or network policy. Cross-check Pod/node IPs and test the exact port/protocol. If the failure appeared after changing network overlay/VPC settings, contact the platform team; do not disable all firewalls to test.

### Scenario D — NodePort Works Only on Certain Nodes

Inspect `Service.spec.externalTrafficPolicy`, Ready local endpoints, firewalls/security groups, load balancer health checks, and the dataplane model. With `Local`, nodes without local endpoints may not handle external traffic like nodes that host backends; this may be intentional to preserve source IP rather than all nodes being broken.

### Scenario E — External Clients Cannot Resolve `web.net-lab.svc.cluster.local`

This DNS name is for in-cluster resolution under standard configuration. To allow external public/private clients access, design an approved LoadBalancer/Ingress/Gateway path or private DNS/routing path. Do not expose CoreDNS publicly just so external clients can query internal names.

### Scenario F — External Service Only Sees One NAT IP

Pods have 10.x IPs, yet the partner API sees a gateway IP. This is normal egress SNAT behavior and does not mean Pods lost their individual IPs. Use a managed egress IP/gateway for allowlisting and verify the actual path; do not use `externalTrafficPolicy` to address **outbound traffic**.

## 12. Exercises and Self-Check Questions

### 12.1 Address Identification Exercise

Given a hypothetical system:

| Component | Value |
|---|---|
| Node A InternalIP | `192.168.10.11` |
| Node B InternalIP | `192.168.10.12` |
| Pod frontend on Node A | `10.244.1.10` |
| Pod web-1 on Node A | `10.244.1.21:80` |
| Pod web-2 on Node B | `10.244.2.31:80` |
| Service web | `10.96.20.50:8080`, `targetPort: 80` |

Answer:

1. If Pod `frontend` calls `http://web.net-lab.svc:8080/`, which address does DNS usually return?
2. Which backend destination addresses can the dataplane select when both Pods are Ready?
3. When `web-2` is deleted and recreated with a new Pod IP, do clients using Service DNS need code changes?
4. If `frontend` calls `10.244.2.31:80` directly, does the Service selector participate in selecting the backend?
5. If Node B has its own infrastructure IP, does that mean `web-2` must listen on `192.168.10.12:80`?
6. Why does `containerPort: 80` not prove Nginx actually bound a socket?

**Hints:** (1) ClusterIP `10.96.20.50` in the hypothetical IPv4 model. (2) `10.244.1.21:80` or `10.244.2.31:80`. (3) No, if Service/EndpointSlice updates properly; existing connections may still be interrupted. (4) No, calling a Pod IP directly bypasses the Service VIP. (5) No, regular Pods have their own network namespace/IP. (6) It is only a metadata declaration.

### 12.2 Traffic Path Exercises

**Exercise A:** A client in namespace `billing` calls Service `web` in `net-lab`. Write the DNS name to use and explain why `web` alone is unlikely to reach the right Service.

**Exercise B:** From a client Pod, `nslookup web.net-lab.svc` succeeds but `wget web.net-lab.svc:8080` times out. Build a checklist from Service port → selector → EndpointSlice Ready → Pod listener → NetworkPolicy → dataplane.

**Exercise C:** A Service has `type: ClusterIP`, and a user wants to access it from their workstation. Compare `kubectl port-forward` for temporary debugging against an authorized LoadBalancer/Ingress/Gateway configuration for real serving; compare verification scope.

**Exercise D:** After enabling a default-deny egress NetworkPolicy on the `frontend` Pod, the application cannot resolve Service DNS. Which rules to DNS and Service/backend paths need to be checked? Why should unrestricted egress not be opened?

**Exercise E:** In a dual-stack cluster, a Service can have both IPv4/IPv6. Which command inspects `clusterIPs/ipFamilies` and `podIPs`? If a client only supports IPv4, what should be checked regarding DNS/Service responses?

### 12.3 Knowledge Check Questions

1. How do Node IP, Pod IP, and ClusterIP differ in lifecycle and purpose?
2. Do containers in the same Pod share a Pod IP and port namespace?
3. When can container A call container B via `127.0.0.1`?
4. Why can an app binding `127.0.0.1` make a Service unreachable?
5. Does the inter-node non-NAT Pod-to-Pod condition forbid CNI from using overlay tunnels?
6. What is CNI typically responsible for, versus what does the Service dataplane handle?
7. Is a ClusterIP an IP bound to a physical network interface of a Pod?
8. What important fields does an EndpointSlice hold for Service backend selection?
9. Is a Pod that is `Running` with `Ready=False` normally selected as a backend for new traffic?
10. Why is a Service with `publishNotReadyAddresses: true` an exception when reading `ready`?
11. Can `port`, `targetPort`, and `containerPort` be three different values?
12. What does a successful `kubectl port-forward` prove and not prove?
13. Why can the Service name `web` resolve differently in two namespaces?
14. When should a headless Service be used instead of ClusterIP?
15. What conditions prevent a NodePort/LoadBalancer Service from being reached externally?
16. How does `externalTrafficPolicy: Local` affect source IP and local endpoints?
17. Why might egress from a Pod to the Internet show a NAT gateway IP?
18. Does NetworkPolicy replace TLS/RBAC and application identity verification?
19. Why does a successful `kubectl get pods` not guarantee Pod-to-Pod traffic works?
20. Why should you not hard-code a Deployment Pod's IP into another client's configuration?

**Short answers:** (1) Node IP belongs to the machine, Pod IP belongs to the instance, ClusterIP belongs to the logical Service. (2) Yes, regular Pods share a network namespace. (3) When B listens in the same Pod namespace. (4) A loopback listener does not accept connections sent to the Pod IP. (5) No, the underlay can carry encapsulated packets. (6) CNI routes/connects Pods; the Service dataplane maps VIPs to endpoints. (7) No, ClusterIP is a virtual address. (8) Addresses, ports, ready/serving/terminating, targetRef. (9) Normally no. (10) It can publish unready endpoints with `ready=true` per Service configuration. (11) Yes; `containerPort` is metadata, `targetPort` is the backend port. (12) Tests the API/kubelet path to the Pod, not the full ClusterIP path. (13) DNS/search namespace; Services are namespaced. (14) When per-endpoint/identity discovery is needed without a VIP. (15) LB/controller/firewall/node routing/endpoints. (16) `Local` uses local backends, usually preserving client source IP while narrowing eligible receiving nodes. (17) Egress SNAT mechanism. (18) No. (19) The API path differs from the dataplane path. (20) Pods can get new IPs during rescheduling/rollouts.

## Official References

- [Kubernetes: Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — network components and cluster connectivity model.
- [Kubernetes: Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Services, DNS, Ingress/Gateway, network policies.
- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, headless, port/targetPort.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend addresses and endpoint conditions.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS names, namespaces, and Pod search domains.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — pod/namespace selectors, ingress/egress, and CNI enforcement requirements.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — order of checks for DNS, Service, Endpoints, and Pods.
- [Kubernetes: Pod Networking](https://kubernetes.io/docs/concepts/services-networking/) — Pod-to-Pod packet delivery and network plugins.

## Conclusion

Treat **Node IP** as an infrastructure address, **Pod IP** as the address of a workload instance, and **Service ClusterIP/DNS** as a logical address that decouples clients from backend churn. **CNI** builds the network paths for Pods to communicate within and across nodes; the **Service dataplane** uses EndpointSlices to forward traffic from ClusterIP/Service port to Pod IP/targetPort; **DNS** translates Service names into suitable addresses, while **readiness and NetworkPolicy** govern which endpoints are eligible to serve and which traffic is allowed. **Inbound traffic into the cluster** via NodePort/LoadBalancer/Ingress/Gateway and **outbound traffic** via routes/NAT/egress gateways are distinct paths that must be debugged at the right layer. When operating, verify **context → addresses → DNS → Service selector → EndpointSlice → listener → CNI/dataplane → policy → live request** before modifying production networking.
