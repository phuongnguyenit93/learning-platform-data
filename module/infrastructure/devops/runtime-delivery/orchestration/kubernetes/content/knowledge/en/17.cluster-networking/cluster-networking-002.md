# Pod Connectivity Requirements and the Role of CNI Plugins

When a Deployment scales from one Pod to multiple Pods, those Pods may be placed on different nodes. For a backend Pod on node A to reach a database-proxy Pod on node B, the cluster needs a **consistent addressing and transport model**, regardless of the container runtime or underlying network infrastructure. Kubernetes defines connectivity requirements at the **Pod networking model** level; what implements this connectivity is typically a **Container Network Interface (CNI) plugin** together with the appropriate routing, IPAM, and dataplane mechanisms.

The tricky part is that not every "cannot call a service" problem is caused by CNI. A Pod may already have an IP and ping/call directly over the network normally, yet calling `service-name` still fails due to DNS, Service selectors, or the Service dataplane. Conversely, DNS may return the right IP while the Pod lacks a route to another node. This lesson helps distinguish each layer so you can design, deploy, and troubleshoot Kubernetes according to **desired state**, avoiding edits to the wrong component.

This lesson belongs to the **Cluster Networking** chapter, in the Kubernetes orchestration module covering Pods/Deployments and Services through networking, storage, scheduling, RBAC, autoscaling, and safe operations.

**After this lesson, you can:**

- State the connectivity requirements for **container–container in the same Pod**, **Pod–Pod on the same node**, **Pod–Pod across nodes**, **Pod–Service**, and exceptions such as `hostNetwork`.
- Explain how Pod IPs, network namespaces, virtual interfaces, IPAM, routes, overlay/underlay, MTU, and NAT relate.
- Describe the **kubelet → CRI runtime → CNI plugin** flow when creating/deleting a Pod sandbox and distinguish CNI's scope from `kube-proxy`/Service, CoreDNS, and Ingress/Gateway API.
- Understand **CNI NetworkPolicy enforcement** and why a NetworkPolicy YAML alone does not guarantee packets are blocked.
- Practice tracing Pod IP → direct Pod traffic → Service DNS → EndpointSlice using a test namespace without requiring root access on nodes.
- Diagnose `FailedCreatePodSandBox`, `NetworkPluginNotReady`, missing Pod IPs, missing routes, IPAM exhaustion, MTU mismatches, and errors occurring solely at the Service/DNS layer.

> **Boundary to remember:** Kubernetes describes **how Pod networking must behave**; CNI is an **interface and plugin ecosystem** for container runtimes to set up Pod networking. CNI is not a single product, nor does it provide DNS, LoadBalancer, ingress, policy, or network encryption by default.

## 1. What Does the Kubernetes Network Model Require?

For Pods using standard cluster networking, Kubernetes expects the following properties:

1. **Every Pod has its own IP address** on the cluster network (IPv4, IPv6, or both depending on configuration). Containers in the **same Pod share a network namespace** and typically share the same Pod IP.
2. **Pods can communicate with each other via Pod IP**, even across different nodes, over the network paths provided by the cluster; applications do not have to manage port mappings between Pod A and Pod B themselves.
3. **Pods on the same node and across nodes** must be able to communicate directly under the Pod networking model without requiring NAT translation between Pod addresses into host ports. This **does not forbid NAT on all cluster flows**: Service VIPs typically use destination translation/packet steering, and outbound cluster egress may use SNAT.
4. **Nodes and kubelet** must be able to communicate with Pods as required for operational functions. Host networking, firewalls, and network policies must account for traffic serving probes, monitoring, and system components.

These requirements describe **transport and addressing**, not a guarantee that **every port of every application is open**. If an application only listens on `127.0.0.1` inside a Pod, other Pods cannot connect to that listener via Pod IP. If NetworkPolicy, firewalls, or mTLS are present, connections may be **intentionally** denied.

### 1.1. Connection Paths to Distinguish

| Connection Path | Commonly Used Address | Key Components | Where to Look When Failing |
| --- | --- | --- | --- |
| Container A → Container B in the **same Pod** | `localhost:<port>` | Shared network namespace, application socket | Whether process listens on the right port, port conflicts in the Pod |
| Pod A → Pod B **same node** | `PodIP_B:<port>` | Pod interface, host networking/bridge/route, policies | CNI setup, routes, local forwarding, app listener |
| Pod A → Pod B **cross-node** | `PodIP_B:<port>` | IPAM, inter-node routes or overlay/underlay, firewalls/MTU | Node-to-node reachability, encapsulation, routing, policies |
| Pod → Service ClusterIP | `ServiceIP:<port>` | Service API, EndpointSlice, Service dataplane (proxy/eBPF/…) | Selectors, endpoints, `targetPort`, dataplane; underlying Pod network |
| Pod → Service DNS | `service.namespace.svc` | DNS Service/CoreDNS, resolver, Service dataplane | DNS name/search path, CoreDNS, upstream, network policy |
| External client → app | LoadBalancer/Gateway/Ingress/NodePort per architecture | External routing, LB/Gateway controller, Service, Pod network | Firewall/cloud LB, routes, controllers, Service, endpoints |

**A Pod IP is not a long-term workload address.** A new Pod may receive a different IP after the old Pod is deleted; container restarts within the same Pod typically preserve the Pod IP, though the network sandbox can be rebuilt during failures. For stable workload discovery, use **Service + DNS** or an appropriate discovery mechanism instead of hard-coding Pod IPs in application config.

### 1.2. One Pod Has One Shared Network Namespace

~~~mermaid
flowchart LR
    subgraph POD["Pod web-0: shared network namespace"]
       APP["Container app: listen 8080"]
       SIDE["Sidecar: calls localhost:8080"]
       ETH["Pod eth0: Pod IP"]
       APP <--> SIDE
       APP --- ETH
    end
    ETH --> VETH["Veth/host-side interface per CNI"]
    VETH --> HOST["Host networking / route / bridge"]
    HOST --> OTHER["Other Pods on same or different nodes"]
~~~

Two containers in the same Pod can use `127.0.0.1` to call each other because they share a network namespace. They also share the **port space**: if two processes attempt to bind the same incompatible address/port/protocol, a conflict occurs. Each regular Pod has its own network namespace, so two different Pods can still use port 8080 without host port collisions.

**Note:** network namespaces, veth pairs, and many dataplane mechanisms here are described for Linux. Windows nodes and other runtime/network implementations have technically equivalent connectivity constructs but do not necessarily use exact Linux veth/iptables mechanisms.

## 2. From PodSpec to Pod IP: The Role of Kubelet, CRI, and CNI

Suppose the scheduler has selected a node for a Pod. Kubelet receives the PodSpec and instructs the container runtime to build the **Pod sandbox**. On clusters using containerd/CRI-O or compatible runtimes, the CRI runtime's networking component uses the CNI configuration to invoke the appropriate plugin.

~~~mermaid
sequenceDiagram
    participant U as User / Controller
    participant A as API server
    participant S as Scheduler
    participant K as Kubelet
    participant R as CRI runtime
    participant C as CNI plugin / IPAM
    participant N as Node dataplane / network
    U->>A: Create Deployment / Pod
    A-->>S: Pod needs placement on a node
    S->>A: Bind Pod to suitable node
    A-->>K: PodSpec for node
    K->>R: RunPodSandbox
    R->>C: CNI ADD: network namespace, metadata
    C->>N: Configure interface, IP, routes, policy if applicable
    C-->>R: Network result: IP/interface/routes
    R-->>K: Sandbox ready + network information
    K->>R: Create / Start containers
    K->>A: Report Pod IP / status
~~~

This diagram is a general model. Some runtimes, plugins, or network environments coordinate differently, using chained plugins or dedicated node agents; the result must still satisfy the Pod networking model.

### 2.1. Kubelet Is Not the CNI Plugin Itself

Kubelet:

- Watches Pods assigned to the node.
- Communicates with the CRI runtime to create sandboxes and containers.
- Reports the Pod IP and Pod conditions to the API server once relevant details are available.
- Manages Pod lifecycle and cleanup; it does not implement a cross-node overlay/routing system on its own.

CRI runtime:

- Implements the **Container Runtime Interface** API called by kubelet.
- Builds the sandbox and connects its network namespace to CNI per runtime configuration.
- Calls the CNI plugin or delegating component during setup/teardown and returns information to kubelet.

CNI plugin:

- Receives requests to add/remove a sandbox's network attachment.
- Sets up addresses/interfaces/routes and invokes the appropriate IPAM mechanism.
- Depending on the solution, coordinates dataplane agents, overlays, routing, policies, and other features.

**CRI and CNI are two distinct interfaces.** CRI describes kubelet–runtime communication; CNI describes part of the runtime/networking implementation interface. Do not conflate them into "kubelet directly calls every CNI binary" across all distributions.

### 2.2. CNI Operations to Know

In the CNI ecosystem, common operations include:

| Operation | Purpose | Typical Timing |
| --- | --- | --- |
| `ADD` | Set up network attachment for a container/sandbox | When the Pod sandbox is created |
| `DEL` | Clean up attachment, release IP and related state | When the Pod sandbox is torn down |
| `CHECK` | Verify attachment status when supported by plugin/spec | When runtime or diagnostics need verification |
| `VERSION` | Query supported plugin protocol versions | When runtime/tools check compatibility |

CNI also includes **IPAM** (IP Address Management), plugin chaining, and network configuration data. One plugin may handle only addressing while another handles interfaces/routes, and the actual dataplane may be managed by a background agent.

### 2.3. CNI Config and Binaries on the Node

On many Linux distributions, CNI configurations reside in a directory like `/etc/cni/net.d` and binaries in `/opt/cni/bin`. These are **common paths, not a guarantee across every cluster**. Some solutions install CNI via DaemonSet/init containers, others via node images, operators, or cloud provider integrations, using their own configurations and mechanisms.

**Do not manually edit or delete CNI config on production nodes** to "test another plugin": kubelet/runtime may fail to create new Pod sandboxes, disrupting rollouts, recovery, and node-wide networking.

### 2.4. Teardown Can Fail

When a Pod is deleted, the runtime normally calls CNI `DEL` to clean up attachments and IPAM state. If a node dies abruptly, a plugin/agent hits a bug, or API connectivity is interrupted, cleanup can be delayed and leak IPs/routes/attachments until appropriate reconciliation/garbage collection handles them.

Thus, "the Pod disappeared from the API" does not prove every IP or interface state was reclaimed immediately. IP exhaustion after node churn sometimes requires checking IPAM and plugin/node agent logs, not just counting currently remaining Pods.

## 3. What Does CNI Do, and What Does It Not Necessarily Do?

### 3.1. Core Capabilities

The networking plugin/solution must support the cluster's connectivity requirements:

- **Assign Pod addresses** or coordinate IPAM so Pods have unique IPs within the required network scope.
- **Connect the Pod network namespace** to the node network, e.g., via virtual interfaces/bridges or other techniques.
- **Install appropriate routes** so Pods can reach other Pods on the same node and across nodes.
- **Maintain the dataplane** according to the architecture, such as underlay routing, overlay encapsulation, eBPF, or cloud-native networking.
- **Clean up state** when Pods terminate, including supporting failure cleanup mechanisms.

These requirements do not mean **all CNI plugins share the same features**. Some plugins only handle basic CNI networking; NetworkPolicy, L7 observability, encryption, mesh integration, multi-network, and service routing depend on each solution.

### 3.2. Capabilities Commonly Misattributed to CNI

| Capability | Logically Responsible Component | Relationship to CNI |
| --- | --- | --- |
| Pod IP and Pod-to-Pod reachability | CNI + node/underlay network | Core foundation |
| Service ClusterIP and endpoint selection | Service/EndpointSlice controllers + Service dataplane | Requires Pod network; some CNI solutions also replace `kube-proxy` with eBPF |
| DNS service discovery | CoreDNS or installed cluster DNS | DNS queries still traverse Pod/Service networking |
| NetworkPolicy enforcement | Supporting network plugin/policy engine | NetworkPolicy YAML is not enforced if the dataplane does not enforce it |
| Ingress / Gateway API | Corresponding Ingress/Gateway controller and dataplane | Relies on underlying Service/Pod routing |
| External LoadBalancer | Cloud controller, LB controller, or appropriate infrastructure | Needs routing from LB to Service/endpoints |
| Service mesh mTLS/L7 retries | Dedicated sidecar/ambient mesh/dataplane | May integrate with CNI, but not a mandatory CNI property |
| Storage/CSI | CSI driver and storage backend | Pod networking may affect storage network, but CSI ≠ CNI |

For example, seeing a ClusterIP in `kubectl get svc` does not mean CNI picks backend Pods for the Service on its own. The Service dataplane may rely on `kube-proxy` (iptables/IPVS/nftables depending on configuration/version) or be implemented differently by the networking solution, such as via eBPF. What matters is the **logical role**, not guessing from a DaemonSet's name.

## 4. Two Data Paths: Same-Node and Cross-Node Pods

### 4.1. Same Node

On typical Linux networking, a Pod has a virtual interface inside its own network namespace; the other end may be a host-side veth attached to a bridge or handled by host routing/BPF.

~~~text
Node A
  Pod frontend: eth0 / PodIP 10.42.1.10
       │
       └─ veth / node dataplane ── veth / network attachment
                                      │
                                  Pod API: eth0 / 10.42.1.20
~~~

Two Pods communicate using Pod IP addresses and application ports. Containers do not have to publish ports to the node like Docker `-p` for other Pods to call them. Some plugins implement direct routing/eBPF instead of a traditional Linux bridge; the diagram is illustrative only.

### 4.2. Cross-Node: Overlay or Routed Underlay

~~~mermaid
flowchart LR
    PA["Pod A: 10.42.1.10"] --> NA["Node A dataplane"]
    NA --> X["Node network: overlay tunnel or underlay route"]
    X --> NB["Node B dataplane"]
    NB --> PB["Pod B: 10.42.2.20"]
~~~

The path can be:

1. **Overlay:** wraps Pod packets in VXLAN/Geneve or an equivalent protocol to transmit between node IPs, then decapsulates at the destination node.
2. **Routed/underlay:** the underlying network already knows routes to Pod CIDRs/Pod IPs, e.g., via BGP, route tables, cloud VPC integration, or a specialized dataplane.
3. **Hybrid:** combines direct routing where possible with encapsulation or tunnels for other cases.

| Characteristic | Overlay | Routed/Underlay |
| --- | --- | --- |
| Infrastructure requirements | Nodes can communicate over the required tunnel/protocol | Infrastructure needs routes to the Pod network |
| MTU | Encapsulation headers reduce effective MTU unless handled properly | Can avoid tunnel overhead, though the full path must still be accounted for |
| Diagnostics | Tunnel status, encapsulation, node-to-node firewalls | Route tables, next hops, BGP/cloud routes, security groups |
| Node changes | Plugin/agent updates tunnel/endpoint state | Updates routes/neighbors/prefixes or cloud network state |
| Performance | Depends on kernel, offloads, encapsulation | Depends on routing/underlay and implementation |

No single architecture is always faster or safer across every infrastructure. Choosing a CNI requires evaluating cloud/on-prem constraints, node/Pod scale, addressing, security, dual-stack, Windows support, performance, encryption, and observability.

### 4.3. MTU Causes Unpredictable Connection Failures

If the physical network supports an MTU of 1500 but an overlay adds headers, the Pod interface MTU may need to be smaller than 1500 or have proper Path MTU Discovery. An MTU mismatch can produce characteristic failures:

- Small DNS queries work, but large HTTP responses or large TLS handshakes hang.
- TCP connections establish, yet data transfers stall or time out.
- Large packets are dropped when ICMP "fragmentation needed" cannot reach the source.

When troubleshooting, inspect MTUs on Pod interfaces, node interfaces, tunnels, firewalls, and applications, using proper measurements/path MTU checks. Do not blindly lower MTU to a guessed value across the entire cluster.

## 5. Pod IP, IPAM, Pod CIDR, and NAT

### 5.1. IPAM Prevents Address Collisions

IPAM is the mechanism that allocates and reclaims IP addresses. Some solutions divide **IP ranges per node (PodCIDR)**; others allocate IPs directly from cloud/VPC subnets or use centralized address pools. Different allocation data and paths make debugging **IP exhaustion** different as well.

Conceptual example:

~~~text
Hypothetical cluster Pod range: 10.42.0.0/16
Node A allocated range:         10.42.1.0/24
Node B allocated range:         10.42.2.0/24
Pod A:                          10.42.1.10
Pod B:                          10.42.2.20
~~~

These IPs are examples only. In real clusters, `Node.spec.podCIDR` or `podCIDRs` may exist, but **not every CNI/IPAM uses this field as its sole source of truth**. Some clusters use VPC subnets/IPs or separate pools, so check the specific plugin's mechanism.

### 5.2. Pod CIDR and Service CIDR Serve Different Roles

| Range | Target | Role |
| --- | --- | --- |
| **Pod CIDR / Pod address pools** | Pod IPs | Actual endpoint addresses on the Pod network |
| **Service CIDR** | Virtual IPs of ClusterIP Services | Logical access point to a set of backends; not assigned to individual Pods |
| **Node subnet/IP** | Node host networking | Underlay/tunnels, kubelet, and infrastructure connectivity |
| **External egress IP** | IP seen outside the cluster | May be a node IP, NAT gateway, or egress gateway depending on policy |

Pod CIDR and Service CIDR must be planned to avoid overlaps causing routing conflicts with corporate/VPN/VPC networks and other clusters. Dual-stack networks can have both IPv4/IPv6 ranges; each cluster needs accurate addressing documentation.

### 5.3. "No NAT Between Pods" Does Not Mean "Kubernetes Never Uses NAT"

The Pod networking requirement aims for **direct Pod addressing** between Pods without emulating host-port mappings/NAT for Pod identity. However:

- Service ClusterIPs are translated to backends by the dataplane via appropriate mechanisms; DNAT or eBPF service translation can occur.
- Pods reaching the Internet/external VPC may use **SNAT/masquerade**, proxies, or egress gateways.
- `ipBlock`-based NetworkPolicies can be affected by where address translation happens along the packet path.
- Some cloud-native topologies place Pod IPs directly on the VPC network differently from overlays using node SNAT.

Therefore, when analyzing packet captures, always specify **which flow**, **which address**, and **which observation point**, rather than claiming "Kubernetes networking never uses NAT."

## 6. How Do CNI, Service, EndpointSlice, and DNS Connect?

Suppose there is a Deployment `web` with two Pods and a Service `web` selecting them:

~~~mermaid
flowchart LR
    CL["Client Pod"] --> DNS["CoreDNS: web.namespace.svc"]
    DNS -.->|"Returns ClusterIP"| CL
    CL --> VIP["Service ClusterIP:80"]
    VIP --> DATAPLANE["Service dataplane: proxy / eBPF / ..."]
    DATAPLANE --> EP["EndpointSlice: Pod IP:targetPort"]
    EP --> P1["Pod web-a"]
    EP --> P2["Pod web-b"]
~~~

The diagram separates two operations:

1. **Name resolution:** the client queries DNS to get the Service ClusterIP (or endpoints for headless Services). CoreDNS does not create Pod network routes itself.
2. **Packet forwarding:** the client sends to the ClusterIP; the Service dataplane selects an eligible endpoint supplied by controllers via EndpointSlice and forwards to the Pod IP. The Pod network must make the destination Pod IP reachable.

### 6.1. The Service Can Be Correct While Backends Are Wrong

If the Service selector does not match Pod labels or Pods are not Ready, the EndpointSlice may lack corresponding **ready** endpoints. Clients may resolve DNS to the right ClusterIP yet fail to reach the app. That is not necessarily a CNI Pod-IP allocation failure.

Another common error: `Service.port: 80` with `targetPort: 8080`, while the container only listens on port 80, resulting in connection refused/timeout.

### 6.2. DNS Returning a Name Does Not Mean the Network Works

Internal DNS typically provides names like:

~~~text
web
web.cni-connectivity-lab
web.cni-connectivity-lab.svc
web.cni-connectivity-lab.svc.cluster.local
~~~

The full suffix depends on the cluster DNS domain; **not every cluster uses `cluster.local`**. For clients in the same namespace, `web` is usually enough because Pods have appropriate resolver search paths; Pods using a custom `dnsPolicy` may differ.

When using `hostNetwork: true`, a Pod uses the host network namespace instead of a regular Pod namespace. It typically uses the node IP, can hit host port conflicts, and if cluster DNS is needed, `dnsPolicy: ClusterFirstWithHostNet` must be considered. Do not apply regular Pod IP assumptions to `hostNetwork` Pods.

## 7. NetworkPolicy Is a Security Capability Requiring Dataplane Enforcement

Kubernetes defines the `NetworkPolicy` API to describe allowed ingress/egress traffic for selected Pods. **The API server can accept NetworkPolicy YAML even if the networking solution does not support enforcement**. Having the resource in the API does not prove packets are being blocked.

### 7.1. Default Allow or Deny?

If no NetworkPolicy selects a Pod for a given traffic direction, that Pod is **not isolated in that direction by the NetworkPolicy API**, though other firewalls/meshes/cloud security policies may still block traffic. When a NetworkPolicy selects a Pod with `policyTypes: [Ingress]`, the Pod is isolated for ingress and only ingress connections permitted by policies are accepted (along with certain implementation-specific exceptions).

NetworkPolicies **are additive on allow rules**, with no ordered deny/allow rule precedence like a traditional firewall rule list. When evaluating a Pod A → Pod B connection:

- Egress from A must be allowed **if A is egress-isolated by a NetworkPolicy**.
- Ingress to B must be allowed **if B is ingress-isolated by a NetworkPolicy**.
- Both sides must satisfy effective policies and any relevant external security controls.

### 7.2. Example Allowing Only `app=client` Pods to `web:80`

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-only-client
  namespace: cni-connectivity-lab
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
              app: client
      ports:
        - protocol: TCP
          port: 80
~~~

This policy selects **`app=web` Pods in the lab namespace** and isolates ingress, allowing only Pods with `app=client` in the same namespace to connect on TCP port 80 (subject to plugin enforcement). It **does not isolate client egress** and does not define DNS rules. Other policies can open additional traffic because NetworkPolicies are **additive allow**.

If you later apply a `default-deny-egress` policy to the client, you must also allow DNS traffic to the DNS service and traffic to `web`. If `nslookup` starts failing right after enabling default-deny, you cannot conclude that CNI Pod-to-Pod routing is broken.

### 7.3. What NetworkPolicy Does Not Do on Its Own

- Does not allocate Pod IPs, create IP routes, or deploy CNI.
- Does not protect data when applications have auth bugs; does not replace mTLS, OAuth, or authorization.
- Does not natively support L7 features like HTTP paths/methods; the core NetworkPolicy API expresses peer/port/protocol primarily at L3/L4.
- Does not guarantee identical plugin behavior for `hostNetwork`, node-to-Pod traffic, NAT order, IPv6, or optional fields.

Therefore, verify that the **CNI implementation and organizational policies support enforcement** before relying on NetworkPolicy as a sole security boundary.

## 8. Node Conditions and Network Bootstrap Process

### 8.1. CNI Can Be a Critical DaemonSet

Many networking solutions install a **node agent DaemonSet** to configure routes, interfaces, eBPF, or iptables, alongside separate control-plane components. Agents often require host privileges, `hostNetwork`, `hostPath`, or specific capabilities. These permissions carry high risk: a faulty agent deployment can disconnect multiple nodes simultaneously.

However, **not every cluster has a DaemonSet named "cni"**. Some systems integrate into the node image, cloud networking agent, or operator with different labels. Do not delete DaemonSets in `kube-system` thinking they are minor helper Pods.

### 8.2. Unready CNI Can Block New Pods

Typical failure chain:

~~~text
Node joins the cluster
  → kubelet / CRI runtime ready
  → CNI config or node agent not ready
  → CreatePodSandbox network setup fails
  → Pod may stay Pending/ContainerCreating
  → Events: FailedCreatePodSandBox / NetworkPluginNotReady / CNI error
~~~

This differs from `ImagePullBackOff`: containers might not even begin pulling images if sandbox network setup failed at the earlier step. Actual log/event order depends on the runtime and kubelet.

### 8.3. Why Can the Control Plane Run Before CNI Is Ready?

In some bootstrap setups such as kubeadm control-plane static Pods, control-plane components can use `hostNetwork: true` and be started by kubelet from local manifests. This allows the API server and network controllers to start before normal Pod networking is fully operational.

Do not conclude in reverse that any workload can set `hostNetwork: true` to bypass CNI failures. Doing so changes network isolation, port binding, Pod IP semantics, and security posture; it is not a fix for production networking issues.

### 8.4. IPv4, IPv6, Dual-Stack, and Windows

Pod status can contain `status.podIP` and `status.podIPs`. With dual-stack, a Pod can have both IPv4/IPv6 depending on cluster, plugin, and Service configuration. Applications must **listen on the corresponding addresses**, and policies/firewalls must support the IP protocols in use.

Plugins that implement Linux networking via veth/iptables do not automatically support Windows nodes. When choosing a CNI, check the compatibility matrix for Kubernetes version, runtime, OS/node image, IP family, MTU, and NetworkPolicy rather than just recognizing a plugin name in documentation.

## 9. Hands-On: Pod IP and Service DNS in a Test Namespace

This lab creates a `web` Deployment with two Pods, a ClusterIP Service, and a client Pod running only BusyBox. The goal is to observe **direct Pod-to-Pod** and **Service DNS/routing** across the same set of objects without touching CNI config or node-level files.

### 9.1. Prerequisites and Scope

Required:

- `kubectl` pointing to a **test** cluster; permissions to create namespaces, Deployments, Services, and Pods.
- Working CNI; nodes able to pull Nginx and BusyBox images or use compatible mirrors.
- Namespace `cni-connectivity-lab` not blocked by network/PodSecurity policies against the examples; if admission denies them, respect the policy and adapt within an authorized environment.

No `privileged`, `hostNetwork`, node shell access, or permission to modify `kube-system` DaemonSets is needed.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace cni-connectivity-lab
~~~

### 9.2. Web + Service + Client Manifest

Save as `cni-connectivity-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: cni-connectivity-lab
  labels:
    app: web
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
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: cni-connectivity-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: cni-connectivity-lab
  labels:
    app: client
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

On some clusters with strict Pod Security Admission, the default Nginx image or this securityContext may be rejected; do not weaken organizational policies just to run a lab. Use an approved image and add a securityContext suitable for the environment.

~~~bash
kubectl apply -f cni-connectivity-lab.yaml
kubectl -n cni-connectivity-lab rollout status deployment/web --timeout=180s
kubectl -n cni-connectivity-lab wait --for=condition=Ready pod/client --timeout=180s
kubectl -n cni-connectivity-lab get deployments,services,pods -o wide
~~~

If Pods are not Ready due to registry, admission, or CNI issues, inspect `kubectl describe pod` and Events before proceeding to network tests without running Pods.

### 9.3. Observe Pod IPs and Where Pods Are Placed

~~~bash
kubectl -n cni-connectivity-lab get pods -o wide
kubectl -n cni-connectivity-lab get pods \
  -o custom-columns='NAME:.metadata.name,POD_IP:.status.podIP,NODE:.spec.nodeName,HOST_IP:.status.hostIP'

kubectl -n cni-connectivity-lab get pod client \
  -o jsonpath='{.status.podIP}{"\n"}{.status.podIPs[*].ip}{"\n"}'
~~~

Record **client PodIP**, **web PodIP**, and each Pod's node. If `client` and a `web` Pod are on the same node, you are testing intra-node networking; if on different nodes, you can verify cross-node paths as well. **Do not claim you verified cross-node connectivity if the scheduler placed the Pods on the same node.**

### 9.4. Call the Web Pod IP Directly

With Bash/Unix shell, retrieve a backend Pod's name/IP:

~~~bash
WEB_POD=$(kubectl -n cni-connectivity-lab get pods \
  -l app=web -o jsonpath='{.items[0].metadata.name}')

WEB_POD_IP=$(kubectl -n cni-connectivity-lab get pod "$WEB_POD" \
  -o jsonpath='{.status.podIP}')

echo "Backend Pod: $WEB_POD"
kubectl -n cni-connectivity-lab exec client -- \
  wget -T 5 -qO- "http://$WEB_POD_IP:80/"
~~~

Expected output is the default Nginx page content. This is a **direct Pod-to-Pod** test: the client needs neither Service DNS lookup nor ClusterIP. If the `web` Pod is on another node, the path traverses inter-node networking established by the networking solution.

When testing cross-node, at least two schedulable nodes and one backend on a different node from the client are needed. If unavailable, prepare a **lab environment** using permitted node affinity/labels; do not modify node labels, taints, or routes on shared clusters to force results.

### 9.5. Call Through Service ClusterIP and DNS

~~~bash
kubectl -n cni-connectivity-lab get service web -o wide
kubectl -n cni-connectivity-lab get endpointslices \
  -l kubernetes.io/service-name=web -o wide

kubectl -n cni-connectivity-lab exec client -- \
  nslookup web

kubectl -n cni-connectivity-lab exec client -- \
  wget -T 5 -qO- http://web:80/
~~~

At this step:

- `nslookup web` checks Service name resolution via the namespace resolver.
- `wget http://web:80/` tests the full **DNS → ClusterIP → Service dataplane → Pod endpoint** chain.
- `EndpointSlice` shows endpoint addresses and ready/serving/terminating conditions per configuration and version; the Service selector must match Pods labeled `app=web`.

Read the client's resolver configuration:

~~~bash
kubectl -n cni-connectivity-lab exec client -- \
  cat /etc/resolv.conf
~~~

If the cluster domain is not `cluster.local`, the search path reflects a different suffix. Do not hard-code `cluster.local` when testing DNS across all environments.

### 9.6. Distinguishing DNS/Service Errors from Pod IP Errors

Compare results:

| Direct Pod IP | Service ClusterIP/Name | Initial Suspect Area |
| --- | --- | --- |
| Succeeds | Succeeds | Pod networking and Service currently work for the test path |
| Succeeds | Name `web` fails to resolve | CoreDNS, resolver, DNS Service, or policy blocking DNS |
| Succeeds | DNS resolves but calling Service fails | Selector/EndpointSlice/targetPort, service dataplane, policy |
| Fails | Service also fails | Pod routes/CNI, NetworkPolicy/firewall, app listener, node |
| Fails for one Pod, succeeds for another | Service may be intermittent | Node-specific route, Pod health, endpoint readiness, or policy |

This is a **scoping heuristic**, not an absolute conclusion: NetworkPolicy may apply differently to direct Pod IP versus service-routed traffic; a Service may also pick a backend on a different node. Inspect Events, endpoints, and the actual packet path before assigning blame.

## 10. Optional Lab: Checking Whether CNI Enforces NetworkPolicy

Run only in the lab namespace. This lesson **does not require NetworkPolicy enforcement**; if the CNI does not support it, the YAML may be created successfully without blocking traffic during tests.

### 10.1. Create an Unauthorized Pod

Save as `untrusted-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: untrusted
  namespace: cni-connectivity-lab
  labels:
    app: untrusted
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
~~~

~~~bash
kubectl apply -f untrusted-client.yaml
kubectl -n cni-connectivity-lab wait --for=condition=Ready pod/untrusted --timeout=180s
kubectl -n cni-connectivity-lab exec untrusted -- \
  wget -T 5 -qO- http://web:80/
~~~

If the namespace has no restricting policies yet and the network is open, the `untrusted` client usually reaches `web` before creating the NetworkPolicy.

### 10.2. Create a Policy Allowing Only `client` to Reach `web`

Save the NetworkPolicy manifest from section 7.2 as `web-networkpolicy.yaml`, then:

~~~bash
kubectl apply -f web-networkpolicy.yaml
kubectl -n cni-connectivity-lab get networkpolicy
kubectl -n cni-connectivity-lab describe networkpolicy web-allow-only-client
~~~

Test both Pods:

~~~bash
# Pod app=client is allowed by policy to reach web:80.
kubectl -n cni-connectivity-lab exec client -- \
  wget -T 5 -qO- http://web:80/

# Pod app=untrusted is not in the allow list.
kubectl -n cni-connectivity-lab exec untrusted -- \
  wget -T 5 -qO- http://web:80/
~~~

If the CNI enforces ingress NetworkPolicies as expected and no other policies open access, the authorized client will succeed while `untrusted` typically times out/fails. **If `untrusted` still succeeds**, do not claim the plugin is "broken" from one test alone: another policy might be adding allow rules, the policy engine might not have converged yet, Pod labels/namespaces might differ from expectations, the connection path might not be as assumed, or the plugin might not support enforcement. Check actual policies first.

**Do not deploy default-deny or egress-blocking policies in production namespaces just to test**, as they can break DNS, monitoring traffic, application dependencies, and control-plane connectivity.

### 10.3. Clean Up the Entire Lab

~~~bash
kubectl delete namespace cni-connectivity-lab
~~~

Run this only when certain the namespace was created solely for this lesson and holds no data to keep. The command deletes all namespaced resources within it; it does not touch the CNI plugin or node configuration.

## 11. Runbook: Pod Has No Network After Scheduling

When a new Pod stays in `ContainerCreating` or `Pending` for too long, investigate along the **dependency chain**:

~~~text
Has the Pod been scheduled to a node?
  → Has the CRI built the sandbox?
    → Are CNI config/plugin/agent ready?
      → Does the Pod have an IP/interface and routes?
        → Is the node-to-node path reachable?
          → Are NetworkPolicy/firewalls blocking it?
            → Is the app listening on the right address/port?
              → Are Service/EndpointSlice and DNS correct?
~~~

Safe read-only commands:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl describe node <NODE_NAME>
kubectl get daemonsets -A
~~~

To locate networking components, check documentation for the **actual distribution/CNI** before filtering for the corresponding DaemonSet/Pod/namespace. Do not guess names like `calico-node`, `cilium`, or `flannel` if the cluster has not confirmed them.

### 11.1. Symptoms and Diagnostic Direction

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `NetworkPluginNotReady` on node | CNI not configured yet or runtime has not loaded plugin | Node conditions, kubelet/runtime Events/logs, CNI node agent status |
| `FailedCreatePodSandBox` | CNI ADD error, IPAM failure, runtime sandbox failure | Pod Events, kubelet/CRI/CNI logs, full error message |
| Pod `Pending` and `FailedScheduling` | Insufficient CPU/memory on nodes, taints/affinity/quota | Scheduler Events; **not necessarily CNI-related** |
| Pod has no `status.podIP` | Sandbox not ready, CNI/IPAM error, status not yet synced | Pod Events, runtime/network agent |
| Pod has IP but cannot reach same-node Pod | Local CNI attachment/route, policy, app only listening on localhost | Pod listener, labels/policies, node dataplane |
| Pod reaches same-node, fails cross-node | Overlay/underlay route, tunnel, firewall, MTU, cloud SG | Node-to-node network, tunnel/route state, CNI logs |
| Only large packets/TLS/file transfers hang | MTU/path MTU mismatch, firewall blocking ICMP | MTU at each layer, authorized packet capture, path MTU |
| New Pods fail only on certain nodes | CNI agent/node-specific config, exhausted IP pool, host network | Compare Ready nodes, agent logs, IPAM pools, and events |
| IPAM exhaustion | Pool/Subnet/IP allocation exhausted or slow cleanup | Plugin-specific IPAM state, subnet capacity, orphaned allocations |
| Direct Pod IP works, Service DNS fails | CoreDNS, `dnsPolicy` resolver, DNS Service, or policy | `/etc/resolv.conf`, CoreDNS logs, DNS endpoints |
| DNS returns ClusterIP but Service fails | Wrong selector, empty EndpointSlice, `targetPort`, `kube-proxy`/eBPF | `get svc/endpointslices`, Service dataplane, Ready backends |
| NetworkPolicy YAML exists but traffic is not blocked | Plugin does not enforce, another policy allows, or selector mismatch | CNI capabilities, all policies, Pod labels, and traffic path |
| Pod fails to reach Internet, Pod-to-Pod works | SNAT/egress gateway, NAT, node firewall, upstream DNS | Default route, security groups, proxy, egress policy |
| `hostNetwork` Pod runs while regular Pods fail | Host network does not need similar CNI Pod attachment | CNI setup/CRI and node agent; do not "fix" with `hostNetwork` |

### 11.2. Verify Network Allocation Before Inspecting the Application

~~~bash
# Pod addresses and node
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o custom-columns='NAME:.metadata.name,POD_IP:.status.podIP,NODE:.spec.nodeName,HOST_IP:.status.hostIP'

# Detailed conditions and Events
kubectl -n <NAMESPACE> describe pod <POD_NAME>

# Services and selected endpoints
kubectl -n <NAMESPACE> get svc
kubectl -n <NAMESPACE> get endpointslices
~~~

If `spec.nodeName` is still empty and the Pod has `FailedScheduling`, the scheduler has not bound the Pod; check requests, quotas, taints, and affinity. Only once a node is assigned and the Pod sandbox fails to start should you focus on kubelet/CRI/CNI. If a Pod IP exists and direct Pod traffic works, move to Service/DNS/app.

### 11.3. CNI Logs and Observability Permissions

Depending on the cluster, read logs of **explicitly identified** agent components:

~~~bash
kubectl -n <CNI_NAMESPACE> get pods -o wide
kubectl -n <CNI_NAMESPACE> logs pod/<CNI_POD_NAME> \
  -c <CNI_CONTAINER_NAME> --tail=200
~~~

This is a **command template with placeholders**, not default namespace/plugin names. On managed clusters, logs may need to be accessed via cloud diagnostics or node logging systems; read access to `kube-system` may be restricted. Do not request overly broad RBAC privileges casually when investigating in a shared cluster.

### 11.4. Do Not Equate Packet Drops with CNI ADD Failures

If a Pod has an IP and its container is Running while HTTP times out, CNI ADD likely succeeded. Connections can still be blocked by NetworkPolicy, host firewalls, application listeners, routing, MTU, Service dataplane, or TLS. Conversely, if the Pod cannot create its sandbox, debugging HTTP ports/Ingress is not an effective first step.

## 12. NetworkPolicy, Service, and Incident Observability

### 12.1. Distinguishing Three Hypotheses

**Hypothesis A — DNS is broken:** `nslookup web` fails; direct Pod IP may still work. Check `dnsPolicy`, `resolv.conf`, CoreDNS Service, egress NetworkPolicy to DNS, and CoreDNS Pod readiness.

**Hypothesis B — Service is broken:** `nslookup` returns ClusterIP, yet `wget web` fails while direct Pod IP succeeds. Check `selector`, `EndpointSlice`, `targetPort`, service dataplane, `kube-proxy`/eBPF, and NetworkPolicy.

**Hypothesis C — Pod network is broken:** direct Pod IP across two nodes fails; check Pod/node addresses, CNI routes/tunnels, node-to-node firewalls, IPAM, MTU, and plugin logs. First make sure the application is listening on the right Pod IP/port and policies are not blocking it.

### 12.2. Useful Metrics

| Metric / Signal | Explanation |
| --- | --- |
| Pod sandbox setup failure rate | Detects CNI ADD/IPAM/CRI errors after infrastructure changes |
| Node networking readiness | Identifies nodes unable to create Pods normally |
| IP pool utilization | Alerts on nearly exhausted subnets/pools before rollouts/HPA scale-ups |
| Node-to-node packet loss/RTT | Monitors underlay/tunnels/routes |
| DNS query errors/latency | Distinguishes name resolution from dataplane issues |
| Service Ready endpoint count | Detects selector/readiness issues leaving Services without backends |
| NetworkPolicy drop counters | Cross-references intentionally blocked traffic against routing errors |
| MTU/fragmentation/path PMTU failures | Detects issues affecting only large packets |
| CNI node agent availability | Detects issues concentrated in specific node pools or versions |
| Conntrack/flow table pressure | Diagnoses drops under high connection churn, depending on dataplane |

Specific metrics depend on the CNI plugin, kernel, node exporter, and observability stack. Do not assume all plugins expose identical metric names or dashboard layouts.

## 13. CNI Architecture Choices and Operational Risks

| Choice | Benefits | Risks to Evaluate |
| --- | --- | --- |
| Overlay tunnel | Somewhat independent of Pod CIDR routing in the underlay | MTU overhead, encapsulation firewalls, multi-layer troubleshooting |
| Routed/BGP/cloud-native Pod IP | Pod routes can integrate with existing network infrastructure | Route scale, underlay configuration, IP capacity/subnets, cloud quotas |
| eBPF dataplane | Can provide forwarding/policy/service acceleration and observability | Kernel compatibility, policy semantics, upgrade paths, very high node privileges |
| NetworkPolicy enforcement | Ingress/egress segmentation by labels and ports | Wrong selectors or missing DNS allow rules can break applications |
| In-cluster encryption | Can protect Pod-to-Pod data on applicable network segments | Key management, CPU overhead, MTU, and observability tradeoffs |
| Dual-stack | Supports IPv4/IPv6 migration | Overlapping policies, routes, app binding, DNS, and IPAM |
| Multi-network (e.g., Multus chains) | Pods can have extra interfaces/network attachments | High complexity, separate IPAM, policies/routes do not default to primary CNI behavior |

Common solutions include Calico, Cilium, Flannel, Antrea, and cloud CNIs, but **actual features depend on version, configuration, and installed components**. Do not assume features like policy, encryption, or `kube-proxy` replacement exist in every installation based solely on product name.

### 13.1. Upgrading CNI Is Riskier Than Replacing a Regular Application

CNI agents run across many nodes and typically hold high host-networking privileges. A faulty image/config/upgrade can impact **both new and running Pods**, depending on the dataplane and how agents manage state.

An upgrade runbook should include:

1. Reviewing the compatibility matrix for Kubernetes, CRI runtime, OS, kernel, node image, and CNI/CSI/networking components.
2. Backing up/recording CNI config, IP pools, policies, route modes, MTU, and cluster addressing.
3. Testing on a staging cluster or canary node pool per vendor guidance.
4. Monitoring Pod sandbox creation, node readiness, cross-node routes, Service DNS, NetworkPolicy, and egress.
5. Having a verified rollback plan, not just `kubectl rollout undo DaemonSet` when CRDs/dataplane migrations are involved.
6. Avoiding simultaneous changes to kubelet/runtime, CNI, kernel, CNI operator, and policies without a clear compatibility plan.

### 13.2. Least Privilege for Node Networking Agents

Some CNIs require `hostNetwork`, `hostPath`, capabilities, or API permissions for Nodes/Pods/NetworkPolicies. These are sensitive permissions; restrict RBAC/host access per solution docs, audit CRD and admission changes, and protect IP/flow log information from unintended access.

Do not set `privileged: true` on an application Pod just to work around a connectivity error. If a plugin needs special privileges, those belong to an infrastructure component with clear ownership.

## 14. Case Study: Adding a Node, Scaling a Deployment, and Networking Failing Only Cross-Node

**Context:** A cluster has two nodes. A web backend has two Pods both on Node A. A new Node B is added; HPA scales up replicas, causing the scheduler to place a new Pod on Node B. Service `web` intermittently times out, while old Pods on A keep working.

**Hypothetical observed evidence:**

~~~text
web-aaa  PodIP 10.42.1.10  Node A  Ready=True
web-bbb  PodIP 10.42.1.11  Node A  Ready=True
web-ccc  PodIP 10.42.2.20  Node B  Ready=True

client Node A -> web-aaa direct: OK
client Node A -> web-bbb direct: OK
client Node A -> web-ccc direct: TIMEOUT
DNS web -> ClusterIP: OK
Service web: sometimes OK, sometimes TIMEOUT depending on chosen backend
~~~

### Reasoning Process

1. DNS works; immediately "restarting CoreDNS" makes no sense.
2. The Service can route to the endpoint on B; timeouts matching direct Pod IP B point to investigating the **inter-node path**.
3. Check whether Node B has a healthy CNI node agent, whether its Pod IP is in a valid pool, and whether routes from A to B and tunnels/firewalls/MTU are clear.
4. Check ingress/egress policies on client and web; verify whether any rule depends on CIDRs/node labels that only matched A.
5. Only after identifying the root cause, fix routes/CNI config/policies at the managed source under change control.
6. Re-verify direct A→B, Service traffic across multiple backends, error rate, and latency—not just a single successful test.

**Misconception to avoid:** Service timeouts are caused by the Service selector *in every case*. A Service can select a valid endpoint while the **Pod-to-Pod network path to that endpoint is broken**. Direct Pod IP testing isolates this layer.

## 15. Self-Check Questions

**1. Do two containers in the same Pod need a Service to call each other?**  
No. They typically share a network namespace and can call via `localhost:<port>` if the app listens appropriately. A Service mainly solves discovery/routing between Pods/workloads.

**2. Do two Pods on different nodes need host port mappings to call each other?**  
Under the standard Kubernetes Pod networking model, no. The CNI/networking solution provides Pod IPs and direct transport; applications call Pod IP/port.

**3. Is a CNI plugin the same as `kube-proxy`?**  
No. CNI is the interface and plugins setting up Pod networking; the Service dataplane is a separate function. Some networking solutions integrate service routing and replace `kube-proxy`, but that is not a mandatory CNI requirement.

**4. Does kubelet invoke a CNI plugin as a container declared in every PodSpec?**  
Typically kubelet asks the CRI runtime to build the Pod sandbox; the runtime or networking integration invokes CNI per configuration. CNI is not declared inside regular PodSpecs.

**5. Why can a Pod already have an IP while `nslookup web` still fails?**  
Pod IP routing and DNS are two separate layers. Check CoreDNS, the DNS Service, the resolver, and egress NetworkPolicies to DNS.

**6. Does having a resource in `kubectl get networkpolicy` guarantee traffic is blocked?**  
No. The CNI/networking dataplane must support enforcement; furthermore, policies are additive on allows and selectors may not match the intended Pods.

**7. Why might cross-node Pod-to-Pod traffic fail only on large HTTP responses?**  
It may be due to MTU/path MTU, encapsulation, or blocked ICMP required for PMTUD; verify packet paths and logs rather than concluding from DNS.

**8. Can a Pod IP be used as a long-term database endpoint address?**  
It should not. Pods can get new IPs when replaced; use a Service, StatefulSet DNS, or an architecturally suitable discovery mechanism.

**9. Does a Pod using `hostNetwork: true` go through networking the same way as a regular Pod?**  
No. It uses the host network namespace, typically carries the node IP, and can collide on host ports. Do not use `hostNetwork` as a universal workaround when CNI breaks.

**10. Is `Node.spec.podCIDR` the sole accurate source for every CNI IPAM?**  
No. Some CNIs use node PodCIDRs, while others use separate pools/VPCs/subnets. Always inspect the deployed plugin's model.

**11. Does `FailedScheduling: Insufficient memory` mean CNI IP allocation failed?**  
No. The scheduler has not picked a node due to resource requests/constraints; Pod sandbox networking has likely not been created yet.

**12. Why can direct Pod IP succeed while calling the Service fails?**  
Service selector/`EndpointSlice`/`targetPort` may be wrong, the Service dataplane may be failing, or a policy may block the Service path. Compare DNS, VIP, and endpoints.

**13. Does an `Ingress` NetworkPolicy on Pod B block Pod B from calling outbound?**  
It does not isolate B's egress automatically. An egress policy selecting B is needed to restrict that direction.

**14. When Service DNS resolves correctly but only some requests time out, what should you check?**  
EndpointSlice backend readiness, node placement, direct Pod IP to each backend, and routes/policies for the respective nodes.

**15. Why should you not delete the CNI DaemonSet to "reset networking"?**  
It may be an essential component managing dataplane/IPAM across entire nodes; deleting it improperly causes widespread disruption. Follow an approved runbook and infrastructure permissions.

## 16. Cheat Sheet and References

| Key Fact | Signal / Tool |
| --- | --- |
| Every regular Pod has a Pod IP | `Pod.status.podIP`, `podIPs` |
| Containers in the same Pod share a network namespace | `localhost` and process ports |
| CNI setup of Pod sandbox | CRI runtime + CNI `ADD` |
| Attachment cleanup when Pod is deleted | CNI `DEL` and plugin cleanup |
| IP Address Management | Pod CIDR, pool/VPC IPAM depending on plugin |
| Cross-node connectivity | Overlay tunnel or routed underlay |
| Service virtual endpoint | `Service.spec.clusterIP` |
| Backend endpoints | `EndpointSlice` with Service name label |
| DNS service discovery | CoreDNS/cluster DNS, `/etc/resolv.conf` |
| Ingress/egress isolation | `NetworkPolicy` if enforced by plugin |
| Pod sandbox setup failure | `FailedCreatePodSandBox`, kubelet/CRI/CNI logs |
| Missing plugin readiness | `NetworkPluginNotReady`, node conditions |
| Per-node routing | `kubectl get pods -o wide`, check node IPs/routes |
| CNI agent status | `kubectl get daemonsets -A` and logs of identified plugin |
| Do not use Pod IP as stable endpoint | Service/DNS or suitable discovery |

Official documentation for verification against actual Kubernetes/runtime/CNI versions:

- [Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — components of the cluster networking model.
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Pods, Services, DNS, and traffic routing.
- [Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — how network plugins integrate with Kubernetes runtimes.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation, allow rules, and CNI enforcement dependency.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, `targetPort`, and backend selection.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint discovery and readiness.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — cluster DNS naming and `resolv.conf`.
- [CNI Specification](https://github.com/containernetworking/cni/blob/main/SPEC.md) — interface, `ADD`/`DEL`/`CHECK`, and plugin structure.
- [Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — kubelet and runtime communication.

**Conclusion:** Kubernetes networking establishes the requirement that **Pods have their own addresses and can connect across nodes** per the cluster model, while CNI/runtime handle network attachment setup, IPAM, and the appropriate dataplane. **Service, DNS, and NetworkPolicy are additional logical layers**, which may be integrated by a networking solution but must not be equated with basic CNI. When errors occur, verify in order: **scheduling → sandbox/CNI → Pod IP → inter-node path → policy → Service/EndpointSlice → DNS/application**. This layered approach helps deploy, update, monitor, and troubleshoot workloads safely, with evidence, and without disrupting shared networking components.
