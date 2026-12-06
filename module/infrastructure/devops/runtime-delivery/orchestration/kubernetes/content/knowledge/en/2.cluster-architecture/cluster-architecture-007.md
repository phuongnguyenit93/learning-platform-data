# kube-proxy or Alternatives in the Service Traffic Flow

> **Scope:** This lesson belongs to the **Cluster Architecture** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Its goal is to explain how Kubernetes routes traffic to workloads via Services, from the desired-state model in the API down to packet-processing rules on nodes. This knowledge underpins deploying, updating, monitoring, and troubleshooting Services, Pod networking, scheduling, access control, and safe cluster operations.

## Learning Objectives

After this lesson, you can:

- Explain why a **Service** requires an **execution dataplane** on nodes; clearly distinguish the roles of kube-proxy, CoreDNS, EndpointSlice, CNI, and external load balancers.
- Describe the path of a request to **ClusterIP**, **NodePort**, and **LoadBalancer**, as well as the differences of **headless Services** and **ExternalName**.
- Understand the basic mechanics of **kube-proxy** in common modes (iptables, IPVS, nftables depending on version) and **eBPF-based alternatives**.
- Know how traffic is directed to a **Pod endpoint**, plus the roles of readiness, connection tracking, NAT, and traffic policies.
- Practice inspecting from DNS, Service selectors, EndpointSlices, Pods, and nodes down to the dataplane; isolate root causes when a Service is unreachable.
- Recognize wrong assumptions that trigger outages when replacing kube-proxy or scaling clusters.

## 1. The problem: Pods change, yet clients need a stable access point

Pods are the execution units for workloads in Kubernetes. A Deployment can create new Pods during scaling, rolling updates, or replacing failed Pods. **Pod names, IPs, and nodes can change.** If an application calls individual Pod IPs directly and hardcodes that list, it would have to track every change itself.

**Service** solves the logical access address problem: a client sends requests to a Service's DNS name or address, while the cluster maintains a set of **endpoints** representing backend Pods eligible to receive traffic. For example:

~~~text
Client Pod: 10.244.2.15
      |
      | DNS: api.demo.svc.cluster.local → 10.96.18.20
      v
Service api (ClusterIP: 10.96.18.20:80)
      |
      | Service dataplane selects an endpoint
      +------> Pod api-abc: 10.244.1.10:8080 (node A)
      |
      +------> Pod api-def: 10.244.3.11:8080 (node B)
~~~

**All IP addresses above are illustrative only.** Actual addresses depend on Service/Pod CIDRs, CNI, and cluster configuration.

In most clusters, a ClusterIP address is a **virtual address serving the Service mechanism**, with no "Service container" listening on it. A component must install rules or packet-processing programs to **translate the Service address to an actual endpoint**. This is where **kube-proxy** or an **alternative dataplane** participates.

### One summary to avoid confusion

- **Service**: an API object representing a logical access point and backend selection rules.
- **EndpointSlice**: an API object describing real endpoints and their readiness/serving conditions.
- **kube-proxy / Service dataplane**: the component implementing how **packets** reach an endpoint for a Service.
- **CNI and Pod networking**: enables Pods to communicate across nodes; the same product may provide both CNI and the Service dataplane.
- **CoreDNS**: resolves Service **names**; does not directly choose backends or forward individual HTTP requests.

## 2. Control plane and dataplane architecture in a Service request

Kubernetes separates **desired declaration** from **packet manipulation**. In the case of a Service:

1. An operator creates a Service, e.g., `api`, with `selector: app: api` and `port: 80`.
2. Deployment/ReplicaSet manages the API Pods; Pods obtain IPs and readiness status.
3. The **EndpointSlice controller** watches Services with selectors and matching Pods to update EndpointSlices (containing addresses, ports, endpoint conditions, and topology hints when present).
4. **CoreDNS** answers DNS queries for Services based on Kubernetes resources.
5. **kube-proxy**, or a replacement Service agent from the CNI/dataplane, watches Services and EndpointSlices via the API server and programs packet forwarding paths on nodes.
6. A client opens a connection to the Service IP/port; the **dataplane along the path** selects a backend per policy and forwards packets to the Pod's IP/port.
7. Pod networking transports traffic locally or across nodes; responses return to the client according to network routing and NAT/connection tracking mechanisms.

~~~mermaid
flowchart LR
    subgraph Desired["API and control loops"]
      S["Service: api:80"] --> E["EndpointSlice: PodIP:8080, conditions"]
      P["Pod and readiness"] --> E
    end
    DNS["CoreDNS"] -. "Look up Service" .-> S
    E -. "Watch via API" .-> DP["kube-proxy or Service dataplane"]
    S -. "Watch via API" .-> DP
    CL["Client Pod"] -->|"1. Query DNS"| DNS
    DNS -->|"2. Return ClusterIP"| CL
    CL -->|"3. Connect to ClusterIP:80"| DP
    DP -->|"4. Select backend/rewrite destination"| BE["Backend PodIP:8080"]
~~~

The diagram depicts **logical responsibilities**. With kube-proxy in iptables/nftables/IPVS modes, **packets normally do not pass through a userspace kube-proxy reverse-proxy process**. kube-proxy **configures the kernel dataplane**, and the kernel processes packets using the programmed rules. With eBPF, programs attach to appropriate kernel or socket hooks; exact paths vary by implementation.

Consequently, kube-proxy can be temporarily down while already programmed rules **continue handling existing or previously synced connections**; however, new endpoints, new Pods, or new Services **may fail to synchronize**. Therefore, an old request succeeding is not enough to prove the Service dataplane is healthy.

## 3. What is kube-proxy and what does it not do?

**kube-proxy** is a Kubernetes network agent usually running on nodes, often deployed as a **DaemonSet** in the `kube-system` namespace. It watches information from the API server and maintains corresponding Service forwarding rules on each node. Exact behavior varies by OS, version, and configuration.

### 3.1. Core responsibilities

| Task | How kube-proxy handles it |
| --- | --- |
| Detect new, updated, or deleted Services | Watches the Service API |
| Know which backends can receive traffic | Watches EndpointSlices and endpoint conditions |
| Implement ClusterIP | Programs rules selecting and translating to backends |
| Implement NodePort | Programs handling for traffic arriving on configured node ports |
| Support data path for some LoadBalancer Services | Handles NodePort/Service traffic per cluster implementation and policies |
| Apply endpoint selection policies | Honors relevant fields like traffic policies and session affinity when supported |
| Sync when backends change | Updates dataplane rules or lookup tables |

### 3.2. Tasks outside kube-proxy's scope

- **Does not build images, create Pods, run containers, or schedule Pods:** those belong to CI, controllers, the scheduler, kubelet, and the runtime.
- **Does not allocate Pod IPs or build cross-node Pod networks:** that belongs to the networking/CNI platform and infrastructure.
- **Is not a DNS server:** CoreDNS typically resolves Service names.
- **Does not decide whether a Pod is Ready:** readiness is determined by kubelet/Pod status and reflected in EndpointSlices.
- **Does not directly provision cloud Load Balancers:** usually handled by `cloud-controller-manager` or another provider/integration controller.
- **Is not an HTTP reverse proxy/Ingress controller:** Services operate primarily at **L4** (addresses, ports, TCP/UDP/SCTP where supported), and do not natively interpret URLs, host headers, cookies, TLS termination, or path-based routing.
- **Is not a full firewall mechanism:** NetworkPolicy takes effect only when the network solution enforces it; RBAC controls Kubernetes API operations, not Pod-to-Pod packet flows.

**Note:** Not every cluster runs a `kube-proxy` Pod. Some CNI solutions implement **kube-proxy replacement** via eBPF or another mechanism. A missing `kube-proxy` DaemonSet **only signals you should verify the architecture**, and does not by itself prove the cluster is broken.

## 4. Tracing a ClusterIP request end-to-end

Suppose you have:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

To avoid confusion:

| Value | Meaning |
| --- | --- |
| `catalog.demo.svc.cluster.local` | DNS name of the Service in namespace `demo`, assuming default cluster domain `cluster.local` |
| `spec.clusterIP` | Logical address assigned to the Service; dynamically allocated by the cluster unless specified |
| `spec.ports[].port: 80` | Port clients send traffic to on the Service |
| `spec.ports[].targetPort: 8080` | Port on the backend endpoint/container that the Service forwards to |
| `spec.selector.app: catalog` | Selects matching Pods for a selector-based Service |
| Pod IPs `10.244.1.10` and `10.244.3.11` | Backend addresses that can change across Pod lifecycles |

### Step 1 — Discover the destination via DNS

A container in namespace `demo` runs:

~~~bash
nslookup catalog
~~~

In standard cluster DNS setups, CoreDNS resolves the Service name `catalog` to the Service's **ClusterIP**; within the same namespace, the short name is normally resolved using search domains configured in the Pod. DNS returns the **Service address**, not a list of Pod IPs for a regular ClusterIP Service.

If connecting directly to a literal ClusterIP succeeds, DNS is no longer involved in that request path. Thus **DNS failures** and **Service dataplane failures** must be investigated separately.

### Step 2 — Client sends packets to Service IP:port

The client opens a TCP connection to `ClusterIP:80`. Packets originate in the client Pod's network namespace and enter the node networking path. In kube-proxy iptables mode, kernel NAT chains can intercept traffic destined for the Service along the packet path and rewrite the destination.

Illustrative forwarding logic:

~~~text
Before (client intends to call Service):
  src = 10.244.2.15:43120
  dst = 10.96.18.20:80

Service dataplane selects backend B, applies DNAT-like translation:
  src = 10.244.2.15:43120
  dst = 10.244.3.11:8080

Packet travels to backend Pod B over Pod networking.
~~~

This model is **illustrative**. The source address may undergo **SNAT/masquerade** depending on configuration and traffic type; some eBPF implementations optimize at the socket layer or apply different translation strategies, so captured packets may look different.

### Step 3 — Endpoint selection and connection consistency

The dataplane uses eligible endpoints per conditions and policies; it does not necessarily round-robin per HTTP request. For TCP, an established connection typically sticks to the same backend via **connection tracking (conntrack)** or an equivalent mechanism. Multiple HTTP requests reusing one TCP connection can land on **one Pod**, rather than distributing evenly.

For UDP, systems can also maintain flow mappings for a period. Endpoint selection algorithms, session distribution, packet handling, and behavior when an endpoint disappears depend on the specific dataplane mode and configuration.

### Step 4 — Return packets to the client

The backend Pod sends a response. The network stack and NAT/conntrack state perform the reverse translations for the connection so the client sees replies coming from the destination it dialed. In certain configurations, return traffic may traverse another node or take an optimized path. Do not assume **packets must always pass through a kube-proxy Pod**.

### Step 5 — When Pods change

If a Pod becomes unready, is deleted, or gets a new IP:

1. Pod status changes.
2. EndpointSlice updates (for controller-managed selector Services).
3. The Service dataplane syncs the updated endpoints.
4. **New connections** select from the updated eligible endpoints.

**Already open connections** are not guaranteed to seamlessly migrate to another Pod while preserving TCP sessions and in-memory app state. When a Pod terminates or an endpoint is removed, existing connections may be closed/reset or continue briefly depending on configuration, app behavior, termination grace period, and the dataplane.

## 5. EndpointSlice: the backend source the dataplane needs

Kubernetes typically represents Service backends via **EndpointSlice** objects in the Service's namespace. One Service can have **multiple EndpointSlices** to scale large endpoint sets. An EndpointSlice stores information such as:

- **`addresses`:** endpoint IPs.
- **`ports`:** matching ports and protocols.
- **`conditions.ready`:** whether the endpoint can serve normal traffic.
- **`conditions.serving` and `terminating`:** finer representation of serving ability and terminating state where supported.
- **`nodeName`, `zone`, hints/topology:** metadata supporting topology-aware routing when configured.

Abbreviated **illustrative** example, not a manifest you need to author manually for testing normal Services:

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-example
  namespace: demo
  labels:
    kubernetes.io/service-name: catalog
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses: ["10.244.1.10"]
    conditions:
      ready: true
    nodeName: node-a
  - addresses: ["10.244.3.11"]
    conditions:
      ready: true
    nodeName: node-b
~~~

**Important note:** `kubectl get endpointslices` is an observation tool. For regular selector-based Services, **do not manually edit EndpointSlices** to "patch" an incident without understanding their managing controller; manual edits may be overwritten by the controller or create inconsistent state.

### 5.1. Are endpoints always Pods?

No. A Service can **omit a selector** and pair with EndpointSlices managed by an operator or another controller—for example, pointing to backends outside cluster Pods when appropriate. Most internal Services learners encounter select Pods via selectors, yet that is not the sole pattern.

### 5.2. Are endpoints a static list?

No. EndpointSlices represent **observed state that changes**. When Pods turn Ready/NotReady, roll out, scale, or reschedule, the endpoint list updates. Dataplane components watch the API to update rules; because synchronization takes finite time, a distributed system exhibits **eventual consistency**. A failed request at the exact instant a Pod is replaced does not automatically prove the Service API is broken.

### 5.3. Ready, terminating, and exceptions

Normally an unready endpoint should not be chosen for regular traffic. For **terminating** endpoints, eligibility and usage have additional nuances, especially under `Local` traffic policies or connection draining. Furthermore, Services with `publishNotReadyAddresses: true`—used in certain stateful discovery patterns—alter how endpoints are exposed/marked. Therefore, never assert categorically that "as long as a Pod is Running, kube-proxy always sends traffic to it."

## 6. Which mechanisms does kube-proxy use to implement Services?

Service semantics at the API layer are largely consistent, while dataplane implementation depends on **platform, Kubernetes version, kernel, and configuration**. Below are the main approaches to recognize, focusing on Linux environments.

### 6.1. iptables mode

This is widely deployed across many clusters. kube-proxy updates **iptables** rules, notably in the NAT table, to match Service-bound traffic and rewrite destinations to backends. The kernel handles packet forwarding.

~~~text
Pod sends TCP to ClusterIP:80
      |
      v
Kernel netfilter / iptables rules
      |
      +-- match Service → select endpoint
      |
      +-- DNAT to PodIP:8080
      |
      v
CNI / cross-node routing → Backend Pod
~~~

Characteristics:

- Control logic installs rules; packet forwarding executes inside the kernel.
- Growth in Service/endpoint count can increase rule count and update overhead at large scale.
- Traffic distribution relies on rules/conntrack; do not assume strict per-request round-robin.
- A ClusterIP address not appearing in `ip addr` does not mean the Service does not exist, because in this mode virtual IPs are commonly handled via NAT/rules.

### 6.2. IPVS mode

IPVS (IP Virtual Server) is a Linux kernel load-balancing facility supported by kube-proxy in clusters configured for IPVS mode. It maintains **virtual services** and backend **real servers**, which kube-proxy synchronizes. This is a **version/compatibility-sensitive** option: check documentation and support for your exact Kubernetes release before selecting or maintaining IPVS, rather than assuming every version recommends it.

Inspection in IPVS environments:

~~~bash
# Useful only if the node actually uses IPVS and ipvsadm is installed
sudo ipvsadm -Ln
~~~

Do not use that command as a universal test across all clusters: under iptables, nftables, or eBPF, an empty IPVS table is completely **normal**.

### 6.3. nftables mode

On supported Kubernetes versions and Linux environments, kube-proxy can use **nftables** to program rules into modern netfilter. Minimum kernel requirements, feature support, and upgrade paths depend on the specific Kubernetes release and distribution. Verify the actual **`mode`** and platform compatibility rather than arbitrarily switching modes assuming every mechanism can be hot-swapped.

~~~bash
# Use only when you have node access and know the node uses nftables
sudo nft list ruleset
~~~

Do not rely on fixed internal chain names shown in external docs; internal rule structures are not a stable application contract.

### 6.4. Conceptual comparison table

| Mechanism | Who programs it? | Where are packets primarily processed? | Key debugging focus |
| --- | --- | --- | --- |
| kube-proxy + **iptables** | kube-proxy | netfilter/iptables in kernel | Check rules, NAT, conntrack, and EndpointSlice sync status |
| kube-proxy + **IPVS** | kube-proxy | IPVS in kernel, plus supporting rules | Check IPVS virtual services/backends when this mode is actually active |
| kube-proxy + **nftables** | kube-proxy | netfilter/nftables in kernel | Check nftables rulesets, mode config, and version/kernel compatibility |
| **eBPF replacement** | Network solution's agent/controller | eBPF at kernel/socket hooks per implementation | Check maps/service entries, agent health, and supported traffic types |

**No single dataplane inspection command applies to every cluster.** Choose inspection tools only after confirming which mode the node uses.

## 7. kube-proxy alternatives: eBPF and other Service dataplanes

Some networking solutions implement **Service load balancing without kube-proxy**. For example, Cilium offers an eBPF-based kube-proxy replacement mode; other networking solutions offer similar capabilities depending on version and configuration. These solutions often also handle Pod networking, NetworkPolicy, and network observability.

### 7.1. General principle of eBPF replacement

The network agent watches **Services and EndpointSlices** from the Kubernetes API, builds Service → backend mappings in structures such as **eBPF maps**, and loads eBPF programs onto appropriate hooks (e.g., TC, XDP, or socket/cgroup hooks, depending on product and configuration).

~~~text
API Server: Service + EndpointSlices
               |
               | watch
               v
Network agent / eBPF controller
               |
               | update Service → backend maps
               v
eBPF dataplane on node
               |
Client → ClusterIP:80 → select PodIP:8080 → Pod network → server
~~~

Some implementations intercept connections early at socket hooks; others process packets at TC/XDP or combine hooks. This affects where DNAT, source IPs, packet captures, and performance characteristics appear. **You cannot assume a single identical packet path across every eBPF product.**

### 7.2. Benefits and criteria to evaluate

eBPF capabilities are often adopted to reduce rule-management overhead at scale, add flow-level observability, leverage integrated load balancing and policies, and under certain conditions streamline packet paths.

However, choosing kube-proxy replacement is an **architectural decision**, not merely removing a DaemonSet:

- Must be compatible with the **kernel, OS, NICs, CNI/agent versions**, and cloud/cluster specifics.
- Must verify support for **ClusterIP, NodePort, LoadBalancer, host networking, traffic policies, session affinity, IPv4/IPv6, and protocols** in use.
- Must understand how the product handles **SNAT/DSR, source IP preservation, host firewalls, NetworkPolicy, observability, and upgrades**.
- Must plan transitions strictly per the **chosen network solution's documentation** so two dataplanes never compete for control or leave forwarding paths unprogrammed.
- Never disable kube-proxy on a running cluster merely because an eBPF-capable CNI is installed; verify **which mode is actually active** and that all traffic flows are covered.

### 7.3. Identifying whether kube-proxy or a replacement is active

Initial observation steps:

~~~bash
kubectl -n kube-system get daemonsets
kubectl -n kube-system get pods -o wide
~~~

If a `kube-proxy` DaemonSet exists, check whether it is healthy and **whether the cluster actually relies on it for Service traffic**. If absent, check network installation settings and CNI agents; managed clusters vary widely. When permitted, inspect kube-proxy config or agent status:

~~~bash
# May not exist on clusters using a replacement.
kubectl -n kube-system get configmap kube-proxy -o yaml

# If Cilium is installed and your account has permission, for example:
# kubectl -n kube-system exec <cilium-pod> -c cilium-agent -- cilium-dbg status
# kubectl -n kube-system exec <cilium-pod> -c cilium-agent -- cilium-dbg service list
~~~

The `cilium-dbg` commands merely illustrate diagnostic tooling; container names, CLI binaries, and access permissions vary by installation. Do not assert "no kube-proxy means eBPF" or "having Cilium guarantees kube-proxy has been replaced."

## 8. Traffic path for each Service type

Different Service types offer a similar API experience, yet the dataplane plays distinct roles.

### 8.1. ClusterIP

- **Default** for regular Services.
- In-cluster clients call **DNS or ClusterIP:port**.
- Dataplane selects a backend from EndpointSlice and forwards traffic to Pod IP:targetPort.
- ClusterIP is generally unreachable directly from outside the cluster network without dedicated routing/access mechanisms.

~~~text
Client Pod → ClusterIP:80 → Service dataplane → Backend Pod:8080
~~~

### 8.2. NodePort

A `NodePort` Service normally also receives a ClusterIP and opens **a logical port on nodes** (from the cluster's NodePort range; commonly 30000–32767, though configurable). Clients connect via:

~~~text
Client → NodeIP:NodePort
                  |
                  v
             Service dataplane
                  |
                  v
            PodIP:targetPort
~~~

With `externalTrafficPolicy: Cluster`, a node receiving NodePort traffic can forward it to a Pod on **another node**. With `externalTrafficPolicy: Local`, external traffic is routed only to **local endpoints on the receiving node** per policy semantics; nodes lacking ready local endpoints may fail to serve that request. `Local` mode often preserves **client source IP** better in supported architectures, at the cost of requiring careful load distribution and health-check alignment.

**Do not assume every NodeIP is reachable**: firewalls, security groups, `nodePortAddresses`, node addressing, routing, and provider configuration can restrict access.

### 8.3. LoadBalancer

A `LoadBalancer` Service requires a component **external to the Service dataplane** to provision an entry point outside the cluster, if the environment provides a supporting load balancer controller/provider:

~~~text
External client
     |
     v
Provider's External LB / IP / DNS
     |
     +-- may forward to NodeIP:NodePort
     |          |
     |          v
     |     Service dataplane → Backend Pod
     |
     +-- or route directly to Pod/backend depending on provider/config
~~~

**kube-proxy does not provision cloud load balancers** and does not guarantee `EXTERNAL-IP` will appear. In local or bare-metal clusters, `LoadBalancer` Services may stay `pending` without a suitable controller. Some providers support direct-to-Pod backends or configurations bypassing NodePort, so **never claim every LoadBalancer routes through NodePort**.

### 8.4. Headless Service

A Service with `clusterIP: None` is **headless**. For selector-based headless Services, DNS typically returns endpoint/Pod addresses rather than a single virtual ClusterIP. Clients select and connect directly to resolved addresses according to how the application handles DNS and topology:

~~~text
Client ──DNS──> headless Service name
                   └─> PodIP A, PodIP B, ...

Client ──direct connection──> PodIP:port
~~~

Because there is no Service ClusterIP VIP, **kube-proxy VIP load balancing does not occur** for standard headless access. This is common for StatefulSets needing per-replica discovery. Do not mistake a headless Service for a broken ClusterIP Service.

### 8.5. ExternalName

`ExternalName` maps a Service name to an **external DNS name** (typically via a CNAME record). This type **does not create virtual-IP proxying/forwarding via kube-proxy** like ClusterIP:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: reports-external
spec:
  type: ExternalName
  externalName: reports.example.org
~~~

Clients handle DNS resolution and connect to the target name per protocol semantics. For HTTP/TLS, destination hostname, HTTP `Host` header, and SNI/certificates must align; `ExternalName` **does not automatically rewrite** Host headers or certificates.

### Quick comparison table

| Service type | Has virtual ClusterIP? | Component actually delivering traffic to backends |
| --- | --- | --- |
| **ClusterIP** | Usually yes | kube-proxy or replacement dataplane |
| **NodePort** | Usually yes | Dataplane receiving NodeIP:NodePort traffic and selecting backends |
| **LoadBalancer** | Usually yes, depending on config | External LB/controller **and** dataplane or provider's direct backend path |
| **Headless** | No (`None`) | Client connects directly to endpoints returned by DNS/discovery |
| **ExternalName** | No | DNS returns external name; client/proxy connects directly to target |

## 9. Traffic routing policies and common pitfalls

### 9.1. internalTrafficPolicy and externalTrafficPolicy

These two fields shape the endpoint subset eligible for selection by the dataplane:

| Policy | Conceptual effect |
| --- | --- |
| `internalTrafficPolicy: Cluster` | Internal traffic can reach endpoints on any node in the cluster |
| `internalTrafficPolicy: Local` | Internal traffic prefers/restricts to endpoints on the local node per policy semantics; **if no eligible local endpoint exists, traffic may be dropped** |
| `externalTrafficPolicy: Cluster` | External traffic arriving via NodePort/LoadBalancer can route to endpoints on other nodes |
| `externalTrafficPolicy: Local` | External traffic on the receiving node routes only to local endpoints, often avoiding SNAT and helping preserve source IP |

The `Local` policy helps in architectures requiring source IP preservation or fewer hops, yet **is unsuitable** if you expect every node to serve traffic when Pods only run on a subset of nodes. Design load balancer health checks and Pod placement accordingly.

### 9.2. Session affinity

A Service can set `sessionAffinity: ClientIP` to prefer routing connections from the same client IP to the same backend for an affinity timeout. It **does not make in-memory Pod sessions durable** and cannot preserve state if a backend is deleted, restarted, or the affinity window expires.

If an application needs durable login sessions or shopping carts, store state in a shared backing store or use proper stateless design. Never treat `ClientIP` affinity as a substitute for sound stateful architecture.

### 9.3. Source IP, SNAT, and conntrack

- **DNAT** rewrites the **destination IP/port** from Service to backend.
- **SNAT/masquerade** rewrites the **source IP** when needed to ensure symmetric return paths or satisfy routing constraints.
- **Conntrack** tracks flows and translations so subsequent packets of a connection are handled consistently.

When implementing IP allowlists, auditing, or log analysis, **never assume the application always sees the real client IP**. That depends on load balancers, traffic policies, L7 proxies, eBPF modes, and logging setup. Headers like `X-Forwarded-For` are trustworthy only when populated by trusted proxies and validated properly by the application.

### 9.4. Ports and protocols

`port` is the Service port; `targetPort` is the backend port, specified as a number or a named container port. `containerPort` declared on a Pod is primarily metadata useful for tooling and port references; it does not prove a process is listening. The application must actually bind the expected address and port.

Services can use TCP, UDP, and SCTP where supported by the Kubernetes version and infrastructure. Protocol mismatches or sending HTTP probes to a non-HTTP port can easily be mistaken for kube-proxy bugs.

### 9.5. Traffic topology

Options such as **traffic distribution**, topology hints, locality, and zones can affect endpoint selection. Field names and exact semantics can vary across Kubernetes versions or depend on dataplane capabilities. When optimizing cross-zone traffic, verify **your exact version, live EndpointSlices, CNI capabilities**, and measured flows rather than assuming all Services distribute randomly or uniformly.

## 10. Lab: observing real Services and endpoints

The goal of this lab is **observing outcomes**, without modifying kube-proxy configuration directly. Use a test cluster with `kubectl`, internal DNS, Pod networking, and permission to create Deployments/Services/Pods. The commands below assume permission to create the `demo` namespace; if not, use an assigned namespace and replace `demo` in manifests and commands.

### 10.1. Prepare the workload

~~~yaml
# catalog-demo.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: demo
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
~~~

In this example, the Deployment runs **two nginx Pods**, each listening on port **80**. The Service forwards port **80** to the container port **named `http`**, so `targetPort: 8080` from the earlier conceptual snippet is unnecessary here.

**`nginx:stable-alpine` is a mutable tag over time**; fine for learning labs, while production should pin tested versions or digests.

~~~bash
# Run if permitted to create namespaces in the lab cluster:
kubectl create namespace demo

# If namespace demo already exists, skip creating it.
kubectl apply -f catalog-demo.yaml

# Wait for Deployment rollout completion
kubectl -n demo rollout status deployment/catalog

# Inspect Service, Pods, nodes, and EndpointSlice
kubectl -n demo get service catalog -o wide
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o wide
~~~

Record:

1. The Service's **ClusterIP**.
2. Both **Pod IPs** and their node names.
3. Endpoint addresses/ports in the EndpointSlice (use `-o yaml` for full details).

Actual Pod IPs will likely differ from the `10.244.x.x` illustration earlier; that is expected.

### 10.2. Test DNS from a client Pod

~~~bash
# Start a temporary client Pod in namespace demo.
kubectl -n demo run netcheck --image=busybox:1.36 --restart=Never --command -- sleep 3600

# Wait for the client Pod to become Ready.
kubectl -n demo wait pod/netcheck --for=condition=Ready --timeout=120s

# Resolve name and send an HTTP request using BusyBox wget.
kubectl -n demo exec netcheck -- nslookup catalog
kubectl -n demo exec netcheck -- wget -qO- http://catalog/

# You can also query via FQDN inside the cluster:
kubectl -n demo exec netcheck -- wget -qO- http://catalog.demo.svc.cluster.local/
~~~

If DNS returns ClusterIP yet the HTTP request fails, you have narrowed out **name resolution failures**. Continue inspecting selectors, EndpointSlices, and the dataplane. If only the FQDN works while the short name fails, check client namespace, search domains, and DNS configuration.

### 10.3. Observe backend changes

~~~bash
# Inspect Pods and EndpointSlice before scaling
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml

# Scale from 2 to 3 replicas to introduce a new endpoint
kubectl -n demo scale deployment/catalog --replicas=3
kubectl -n demo rollout status deployment/catalog

# Verify EndpointSlice contains the new backend once the Pod is Ready
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

Do not rely on curling the default nginx page repeatedly to infer load-balancing algorithms; Pods running identical images return identical responses, and HTTP connections may be reused. To prove which backend served a request, use logs/metrics carrying **Pod identity**, packet tracing tools, or a test app returning its hostname.

### 10.4. Clean up the lab

~~~bash
kubectl -n demo delete pod netcheck --ignore-not-found
kubectl -n demo delete -f catalog-demo.yaml
~~~

If you **created namespace `demo` specifically and exclusively for this lab**, you may delete it after confirming no retained resources reside inside. Never delete a shared team namespace.

## 11. Diagnosing an unreachable Service layer by layer

For a failing request, investigate along **API objects → DNS → backend readiness → dataplane → Pod networking/application**, instead of immediately restarting kube-proxy.

~~~mermaid
flowchart TD
    A["Client cannot reach Service"] --> B{"Does DNS resolve properly?"}
    B -->|No| DNS["Check CoreDNS, namespace, search domains"]
    B -->|Yes| C{"Are Service ports and selector accurate?"}
    C -->|No| S["Fix Service/labels/ports"]
    C -->|Yes| D{"Does EndpointSlice have eligible endpoints?"}
    D -->|No| R["Check Pod Ready, selector, targetPort"]
    D -->|Yes| E{"Does direct PodIP:port work?"}
    E -->|No| PN["Check app listener, CNI, routing, NetworkPolicy"]
    E -->|Yes| F["Check Service dataplane, policies, and conntrack"]
~~~

### 11.1. Verify the Service itself

~~~bash
kubectl -n demo get svc catalog -o yaml
kubectl -n demo describe svc catalog
~~~

Check `spec.selector`, `ports[].port`, `targetPort`, `protocol`, `clusterIP`, and traffic policies. Services with identical names in **different namespaces** are distinct resources.

**Symptom:** DNS works, Service exists, yet endpoints are missing. **Common cause:** selector does not match Pod labels or Pods are not Ready.

### 11.2. Inspect EndpointSlice and Pods

~~~bash
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo describe pod TEN_POD
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

If EndpointSlice is empty or has no usable endpoints, do not jump to blaming kube-proxy. Inspect kubelet events, image pulls, readiness, the port the application actually listens on, and Pod labels. Certain intentionally selectorless Services expect EndpointSlices maintained by a dedicated agent.

**Pod Running does not equal Ready.** Unready endpoints are normally excluded; by default, unready Pods will not appear as normal traffic-serving endpoints.

### 11.3. Compare Pod IP access vs. Service access

From a client Pod in the same namespace, test **PodIP:targetPort** and then **ClusterIP:port**. If direct Pod IP succeeds while ClusterIP fails, check:

- Are **Service dataplane** rules/maps programmed and synchronized?
- Do Service `port` and `targetPort` align properly?
- Is `Local` traffic policy excluding all endpoints on the client's node?
- Do NetworkPolicy, host firewalls, or CNI rules behave differently between direct Pod traffic and Service traffic?
- Is kube-proxy running, or does an eBPF replacement have a bug or lack support for that traffic pattern?

If **both Pod IP and Service fail**, prioritize checking Pod network connectivity, security controls, and whether the app is actually listening on the port. If only the **DNS name** fails while ClusterIP succeeds, investigate CoreDNS and Pod resolvers.

### 11.4. Inspecting kube-proxy properly

~~~bash
# Applies only if the cluster actually deploys kube-proxy as a DaemonSet.
kubectl -n kube-system get daemonset kube-proxy
kubectl -n kube-system get pods -l k8s-app=kube-proxy -o wide

# Inspect events/restarts/logs depending on permissions and labels.
kubectl -n kube-system describe daemonset kube-proxy
kubectl -n kube-system logs daemonset/kube-proxy --tail=100
~~~

Some clusters use different labels or workload names; if the commands find nothing, **re-verify cluster naming and architecture**. Logs indicating API server access failures, Service/EndpointSlice sync errors, or rule-programming failures help narrow the root cause.

If you have node access and know the active mode:

~~~bash
# Linux iptables mode (when tools exist and mode matches)
sudo iptables-save -t nat

# Linux nftables mode (when mode matches)
sudo nft list ruleset

# Linux IPVS mode (when mode matches)
sudo ipvsadm -Ln

# Inspect conntrack (when installed)
sudo conntrack -L
~~~

These are **inspection commands** that can produce huge output and require admin privileges. Never flush node-wide conntrack tables or manually delete rules in live clusters to "try fixing" an issue; doing so can disrupt many unrelated Services.

### 11.5. With an eBPF replacement

Instead of hunting for iptables/IPVS rules everywhere, check **CNI agent health**, services programmed in service maps, health/identity/policy state, and the networking solution's logs. Seeing the right Service and endpoints in the API while they are absent in the dataplane points toward a **control plane → agent/dataplane sync failure** or mode compatibility issue.

In clusters running Cilium, for instance, `cilium-dbg status`, `cilium-dbg service list`, and flow observability can help where available and authorized. **Do not treat a Cilium command as universal across all CNIs.**

### 11.6. Easily misclassified symptoms

| Symptom | First check | Do not jump to |
| --- | --- | --- |
| `nslookup catalog` fails | DNS inside Pod, CoreDNS, namespace, Service existence | kube-proxy "isn't routing" |
| DNS returns ClusterIP, connection refused | Service port/targetPort, listening process, EndpointSlice, policies | DNS is broken |
| DNS succeeds, timeout to ClusterIP | EndpointSlice, routing/CNI, NetworkPolicy, Service dataplane | Just lacking replicas |
| Pod IP works, Service IP fails | Service selector/port, dataplane, traffic policy | Application is definitely broken |
| Service exists, no Ready endpoints | Labels/selector, readiness, Pod status | kube-proxy is definitely dead |
| NodePort works on some nodes, fails on others | `externalTrafficPolicy`, local endpoints, firewall, LB health | ClusterIP is broken cluster-wide |
| External IP stuck `pending` | Cloud LB controller / bare-metal provisioner | kube-proxy must allocate external IPs |
| Pod A gets more requests than Pod B | HTTP keep-alive, algorithm, source affinity, locality, connections | Scheduler or kube-proxy "load balances wrong" |
| Old connections reset after rollout | Graceful shutdown, endpoint draining, retries, readiness | Service will auto-migrate TCP sessions to new Pods |
| No kube-proxy DaemonSet seen | Is a replacement used? Check CNI/agent | Definitely missing a Kubernetes component |
| Newly Ready Pod gets no traffic immediately | Sync delay, EndpointSlice, dataplane, DNS cache/client behavior | All components converge instantaneously |

## 12. Real-world scenario: rolling out an API behind a Service

Suppose Deployment `payments-api` has three Ready Pods selected by Service `payments-api`. CI releases a new image:

1. **Deployment controller** creates Pods with the new image per rolling update strategy.
2. **Scheduler** places Pods on nodes; kubelet and container runtime launch containers.
3. **Readiness probe** has not passed yet, so new Pods are not treated as normal serving endpoints.
4. Once new Pods turn Ready, EndpointSlice records the new endpoints.
5. kube-proxy/eBPF agent syncs Service tables and selects new endpoints for eligible connections.
6. Old Pods enter termination; readiness/EndpointSlice updates and graceful termination minimize failed requests.
7. Service DNS/ClusterIP stays constant while **the backing Pod IPs change**.

Comparing only before and after the rollout, the Service name never changed. Yet watching EndpointSlices and the dataplane during the update reveals **desired-state orchestration** translating into **live network paths**. Convergence is not atomic across the entire cluster.

For safe rollouts:

- Use **readiness probes** reflecting true readiness to serve traffic.
- Implement **graceful shutdown**, timeouts, and bounded retries/idempotency on clients where appropriate.
- Account for **maxUnavailable/maxSurge**, Pod distribution across nodes/zones, and downstream dependency capacity.
- For stateful apps, manage schema changes, backward compatibility, and data durability.
- Monitor error rates, latency, and ready endpoints during rollouts; watching Running Pod count alone is insufficient.

## 13. Common misconceptions

**"A Service is an intermediary container."** False. Service is a **logical API object**; the dataplane typically resides in the node kernel or a replacement mechanism and does not require a dedicated Service Pod handling every packet.

**"Every packet goes through kube-proxy userspace."** False. kube-proxy normally **programs** the kernel; the kernel executes forwarding.

**"CoreDNS distributes requests across Pods."** Inaccurate for regular ClusterIP Services. DNS usually returns the ClusterIP, while the dataplane selects backends. For **headless Services**, DNS can return endpoint addresses directly.

**"Once a Pod is Ready, client connections will definitely succeed."** Not sufficient. Verify endpoints have synced, the app listens on the right port, and network policies, routing, and dataplane allow traffic.

**"One HTTP request equals one new backend selection."** Not guaranteed. TCP keep-alive, HTTP/2 multiplexing, and conntrack can send many requests over the same flow/backend.

**"Headless Services use the same kube-proxy load balancing as ClusterIP."** False. Headless Services have no ClusterIP VIP for kube-proxy to load-balance in the standard way.

**"LoadBalancer Services always traverse NodePort."** False. Paths depend on cloud provider and configuration; providers may target Pod backends directly or disable NodePort allocation where supported.

**"Disabling kube-proxy automatically switches to eBPF."** False. A replacement must be properly installed and configured, support required features, and have a safe upgrade/rollback path.

**"Session affinity preserves sessions across Pod deaths."** False. Affinity only steers traffic; it does not restore in-memory RAM state inside a Pod.

**"Kubernetes guarantees every backend receives an equal request count."** False. The dataplane selects flows/connections per supported mechanism; real traffic distribution also depends on connection reuse, policies, and load skew.

## 14. Knowledge self-check

### Question 1 — DNS or dataplane?

A client inside the cluster resolves `catalog.demo.svc.cluster.local` to `10.96.18.20`, yet `curl http://10.96.18.20` times out. Calling `PodIP:targetPort` directly from the same client succeeds. What do you inspect?

**Hint:** DNS likely did its job. Check Service port, selector, EndpointSlice/Ready status, traffic policy, Service dataplane on the node, NetworkPolicy, and conntrack/rules/maps matching the active mode.

### Question 2 — Role of kube-proxy

A `kube-proxy` Pod restarts, yet already open TCP connections continue working for a while. Does this contradict kube-proxy's role?

**Hint:** No. kube-proxy typically **programs the kernel dataplane**; existing rules and tracked connections can keep working. However, new Services/endpoints may fail to sync until the agent recovers.

### Question 3 — NodePort and Local

A NodePort Service sets `externalTrafficPolicy: Local`, with backends only on node A. Requests to NodePort on node A succeed; requests to node B fail. Could this be expected behavior?

**Hint:** Yes. `Local` routes only to local endpoints; node B has no eligible backend. Check LB health checks, Pod distribution across nodes, and whether source IP preservation is required.

### Question 4 — ClusterIP vs. headless

Two Services select the same three Pods. One has a ClusterIP, and one sets `clusterIP: None`. What is the critical difference for clients?

**Hint:** The ClusterIP Service provides a stable virtual IP and the Service dataplane selects backends; headless typically returns endpoint addresses via DNS and the client/discovery logic chooses destinations.

### Question 5 — Choosing diagnostic tools

A cluster has no `kube-proxy` DaemonSet, yet Pods can reach `ClusterIP` Services. Can you conclude a component is missing? What should you inspect?

**Hint:** No. Check the CNI architecture and kube-proxy replacement capabilities, agent health, Service/backend maps, and packet path for the actual implementation.

### Question 6 — Rollout and open connections

A Deployment replaces an old Pod with a new Pod, and EndpointSlice switches to the new endpoint. Does an open WebSocket connection to the old Pod automatically "migrate" to the new Pod?

**Hint:** There is no guarantee of seamlessly migrating TCP/WebSocket connections with full state; applications and clients must handle reconnection, graceful termination, and state recovery as needed.

## 15. Summary and operational principles

**Services define logical access points; EndpointSlices reflect backends; kube-proxy or a replacement dataplane programs actual packet paths.** CoreDNS helps clients resolve names, while CNI/infrastructure ensures Pod addresses can communicate across the network. In traditional kube-proxy architectures, the kernel forwards packets using synchronized rules/tables. In alternative architectures, eBPF or equivalent mechanisms fulfill the same role.

In day-to-day operations, always check in order:

1. **Name and address:** Does DNS resolve the right Service, and does the Service define the right ports and protocol?
2. **Backends:** Does EndpointSlice list ready addresses/ports, and does the selector match the right Pods?
3. **Data path:** Which kube-proxy mode or replacement dataplane does the cluster use? Has it synced the Service/backends?
4. **Connectivity:** Is the Pod IP reachable, is the app listening on the right port, and do NetworkPolicies/NAT/conntrack/traffic policies align?
5. **Lifecycle:** Are rollouts, rescheduling, readiness, and graceful shutdown designed to handle endpoint changes?

Mastering these five steps lets you resolve Service incidents based on evidence—avoiding confusing DNS with kube-proxy, mistaking unready apps for CNI bugs, or performing risky dataplane changes on live clusters. It also establishes a foundation for Service networking, storage, scheduling, RBAC, autoscaling, and operating Kubernetes under desired-state principles.
