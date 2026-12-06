# LoadBalancer Services and Load Balancer Integration Requirements

## Lesson Objectives

A Kubernetes application may run reliably behind a `ClusterIP` Service yet still be **unreachable from networks outside the cluster**. Switching the Service to `type: LoadBalancer` is the standard way to request a network-level entry point from infrastructure, but **changing the Service type does not automatically create a physical or cloud load balancer**. Kubernetes requires an integrated component to allocate addresses and configure listeners, backends, health checks, and traffic paths.

This lesson belongs to the **Services and DNS** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling under the principles of **desired state, safe deployment, and safe operations**.

After this lesson, you will be able to:

1. Distinguish `ClusterIP`, `NodePort`, `LoadBalancer` Services, `Ingress`/`Gateway`, and infrastructure load balancers.
2. Explain how the Kubernetes Service controller, cloud-controller-manager (CCM), load balancer controller, and kube-proxy/eBPF dataplane work together.
3. Trace two common data paths: **external LB → NodePort → Service dataplane → Pod** and **external LB → backend directly where supported by providers**.
4. Understand `EXTERNAL-IP <pending>`, `status.loadBalancer.ingress`, and why a Service can have a ClusterIP while lacking an external entry point.
5. Read key fields: `type`, `ports`, `nodePort`, `allocateLoadBalancerNodePorts`, `loadBalancerClass`, `externalTrafficPolicy`, `healthCheckNodePort`, `loadBalancerSourceRanges`, and IP families.
6. Distinguish **LB address**, **Service ClusterIP**, **Node IP**, **Pod IP**, **public DNS**, and internal DNS names.
7. Explain endpoint selection, SNAT/DNAT, client source IP preservation, and the effects of `externalTrafficPolicy: Cluster` vs. `Local`.
8. Understand additional requirements for cloud, bare-metal, and local clusters such as kind.
9. Diagnose LB provisioning, DNS, firewall, health check, Service selector, EndpointSlice, and backend application issues layer by layer.
10. Practice on kind **without installing an LB controller**, observe expected Pending state, and verify internal forwarding—plus conditionally test external access only if an admin-managed LB infrastructure exists.

**Safety Scope:** Examples use only dummy HTTP apps in lab clusters. Never create `LoadBalancer` Services carelessly on production clusters or live cloud accounts just to experiment: doing so can **expose an endpoint publicly, incur costs, allocate IPs, and alter firewalls/routing**. This lesson does not require installing MetalLB, replacing CNI, disabling kube-proxy, editing iptables, or opening firewalls on active infrastructure.

## 1. Why Is ClusterIP Insufficient for External Clients?

Suppose an e-commerce system runs Deployment `orders-api` with three Pods:

```text
orders-api Deployment
  ├── Pod A  10.244.1.11:8080
  ├── Pod B  10.244.2.25:8080
  └── Pod C  10.244.3.19:8080

ClusterIP Service
  orders-api.shop.svc.cluster.local
  10.96.20.30:80 -> PodIP:8080
```

Addresses are illustrative only; do not use them as real IPs. A client Pod inside the cluster can call `http://orders-api.shop.svc.cluster.local/` and kube-proxy or an equivalent Service dataplane forwards traffic to backends.

However, a customer's browser on the Internet cannot automatically:

- Resolve the internal DNS name `orders-api.shop.svc.cluster.local`.
- Route packets to internal **Service CIDR** or **Pod CIDR** ranges.
- Pass through Node/cloud/VPC firewalls.
- Know which Nodes or Pods are currently alive and Ready.

You need a **routed, protected, and monitored network entry point** at the cluster boundary. A `LoadBalancer` Service expresses that requirement through the Kubernetes API, while realization depends on underlying infrastructure.

### 1.1. Three Easily Confused Addresses

| Address | Illustrative Example | Who Manages It? | Which Clients Typically Use It? |
|---|---|---|---|
| Pod IP | `10.244.2.25` | CNI / cluster Pod networking | Pods or components with routes to the Pod network |
| Service ClusterIP | `10.96.20.30` | Kubernetes Service allocation and dataplane | In-cluster clients |
| LoadBalancer ingress address | `203.0.113.25` or provider-assigned hostname | LB controller/provider and external network | Clients with a route to the LB entry point |

`203.0.113.25` belongs to a range **reserved for documentation examples**, not a real endpoint. A LoadBalancer ingress address may be an **IP or hostname**, IPv4/IPv6, public or private depending on configuration.

### 1.2. LoadBalancer Is Not Necessarily Public

A `LoadBalancer` Service can be provisioned as:

- **Public/internet-facing LB:** receives Internet traffic if networks, firewalls, ACLs, and policies allow.
- **Internal/private LB:** routable only from a VPC/VNet, VPN, corporate network, or private interconnect.
- **On-prem/VIP:** address advertised on the physical/bare-metal network via ARP/NDP, BGP, or another solution.
- **Class-specific LB:** handled by a particular controller matching `loadBalancerClass`.

Therefore, `kubectl get svc` displaying an `EXTERNAL-IP` does not imply that address is **publicly reachable from everywhere**. The column name is merely how `kubectl` prints the LoadBalancer ingress address, not a promise of Internet connectivity.

### 1.3. LoadBalancer vs. Ingress and Gateway

| Resource / Mechanism | Problem Solved | Typical Layer |
|---|---|---|
| `ClusterIP` | Stable internal entry point | L4 Service |
| `NodePort` | Receives on Node IPs and a port from configured range | L4 Service |
| `LoadBalancer` | Requests an external LB or integrated network entry point | Usually L4; providers may add features |
| `Ingress` | HTTP/HTTPS routing by host/path via an Ingress controller | L7 |
| `Gateway API` | Extensible gateway/route model, depending on controller support | L4/L7 depending on route type and implementation |
| External LB appliance / cloud LB | Listeners, frontends, backends, health checks, routing | Product-dependent: L4 or L7 |

**Ingress and Gateway do not work from declaring objects alone**: they also require a corresponding controller. An Ingress controller is often exposed outside the cluster **via a LoadBalancer Service**, which is a common architectural pattern rather than a universal requirement for every product.

## 2. Control Architecture and Data Path of a LoadBalancer Service

When you apply a `type: LoadBalancer` Service, two separate sets of work happen:

**Control plane:** captures desired state and drives infrastructure to provision an LB entry point.  
**Data plane:** actually forwards each connection or packet from clients to backend Pods.

```mermaid
flowchart TD
    U["Operator / GitOps"] -->|"apply Service type LoadBalancer"| API["Kubernetes API server"]
    API --> S["Service object and status"]
    API --> EP["EndpointSlice controller<br/>per selector, Pod readiness"]
    S --> CTRL["Cloud / LB controller<br/>watches Services"]
    CTRL -->|"Provision / reconcile"| LB["Cloud / on-prem LB<br/>frontend, listener, backend"]
    CTRL -->|"Update status.loadBalancer.ingress"| S
    EP --> DP["Service dataplane<br/>kube-proxy or eBPF"]
    S --> DP
    Client["External client"] --> LB
    LB -->|"NodePort or direct path<br/>provider-dependent"| DP
    DP --> P["Ready backend Pod"]
```

**This diagram is a logical model**, not a strict packet hop requirement. A provider may forward directly to Pod IPs, use target groups pointing to Nodes, use direct server return (DSR), or run a dedicated gateway/dataplane. Direct-to-Pod models may bypass traditional kube-proxy/Service VIP hops.

### 2.1. API Server: Storing spec and status

A Service separates two parts:

- `spec`: user/controller declares **desired state** such as `type: LoadBalancer`, ports, selector, traffic policies, and class.
- `status`: the appropriate controller updates the **provisioned LB address** and ingress entries.

You normally do not set `status.loadBalancer` manually in `kubectl apply` manifests. It is controller-reported status after provisioning.

### 2.2. Service/EndpointSlice Controller: Determining Logical Backends

For selector-based Services, a Kubernetes controller creates/updates EndpointSlices linked via the `kubernetes.io/service-name` label. EndpointSlices reflect backend addresses, ports, and conditions like `ready`, `serving`, and `terminating` as appropriate.

If the selector matches no Pods or Pods are not Ready, EndpointSlices have no eligible backends **even after the LoadBalancer receives an IP**.

### 2.3. Load Balancer Controller: Turning Requests into Infrastructure Resources

An integration component detects Services requesting an LB and, depending on the product:

1. Checks type, class, annotations, permissions, and quotas.
2. Selects network/subnet, internal/public scheme, and IP family.
3. Allocates an IP or hostname/VIP and creates frontend listeners for port/protocol.
4. Configures backends as Nodes, Pod IPs, target groups, or gateways.
5. Sets up health checks and balancing policies per provider.
6. Configures or references firewall/security group/LB rules per policy.
7. Writes the resulting address into `status.loadBalancer.ingress`.
8. Reconciles when the Service, Pods, or Nodes change, or when the resource is deleted.

Exact steps vary by **installed controller and LB type**. The Kubernetes API does not mandate a single design or feature set across all providers.

### 2.4. kube-proxy/eBPF: Forwarding from Service/NodePort to Pods When Needed

In LB setups targeting Nodes via NodePort, kube-proxy or an alternative dataplane on Nodes forwards traffic to a backend Pod chosen according to EndpointSlices, traffic policy, and protocol.

In direct-to-Pod IP setups, the external LB selects Pod backends directly in collaboration with controller discovery; **do not assume kube-proxy is always in the external data path**.

kube-proxy and the LB controller have distinct responsibilities:

| Component | Typical Responsibility |
|---|---|
| LB controller / CCM | Provisions external LB, frontend/backend, health checks, updates status |
| kube-proxy or replacement | Implements Kubernetes Service forwarding on Nodes where topology requires |
| CoreDNS | Resolves internal Service names |
| CNI | Pod-to-Pod connectivity, Pod network setup, and product-specific features |
| Application / Pod | Listens on right port, authenticates, reports readiness, processes requests |

## 3. Lifecycle of a LoadBalancer Service

### 3.1. Minimal Manifest

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-public
  namespace: shop
spec:
  type: LoadBalancer
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

This is an **illustrative manifest**—do not apply it to a cluster with Internet-facing LBs without checking security and billing. Field roles:

| Field | Role |
|---|---|
| `type: LoadBalancer` | Requests external ingress provisioning from a matching LB controller |
| `selector: app=orders-api` | Identifies logical backends if the Service uses a selector |
| `ports[].port: 80` | Service/frontend port (implementation-dependent) |
| `ports[].targetPort: 8080` | Port on backend Pods |
| `ports[].protocol: TCP` | Traffic protocol |
| `metadata.namespace` | Service and selector-matched Pods must share the same namespace |

In common implementations, Kubernetes allocates `spec.clusterIP` and typically allocates a `nodePort` for the LoadBalancer Service port, even if `nodePort` is omitted in the manifest.

### 3.2. State Immediately After Apply

Before the cluster finishes provisioning:

```text
NAME            TYPE           CLUSTER-IP    EXTERNAL-IP   PORT(S)
orders-public   LoadBalancer   10.96.20.30   <pending>     80:3xxxx/TCP
```

This is an example, not guaranteed output on every cluster. The Service object **exists** and ClusterIP works internally, while `EXTERNAL-IP <pending>` indicates no controller has published an ingress address yet.

On a cluster **without an LB controller**, this state persists indefinitely; waiting longer or restarting kube-proxy will not create a load balancer.

### 3.3. Once the Controller Provisions Successfully

Example after the provider provisions an LB:

```yaml
status:
  loadBalancer:
    ingress:
      - ip: 203.0.113.25
```

Or a hostname:

```yaml
status:
  loadBalancer:
    ingress:
      - hostname: lb-orders.example.invalid
```

Both snippets are **illustrative status excerpts**, not spec fields to apply. The address may be public or private depending on config. In some Kubernetes API versions, ingress entries include attributes describing how the IP is handled (such as `ipMode`); do not depend on optional fields without checking your target cluster.

### 3.4. Deleting the Service Can Delete Infrastructure Resources

When a Service is deleted, the controller typically deprovisions the LB resources it manages. However:

- **Finalizers** may exist to ensure cleanup completes.
- Cloud resource deletion may be asynchronous or fail due to IAM, quotas, or network dependencies.
- Static IPs, DNS records, firewall rules, or manually created resources may have separate lifecycles.
- Shared LBs serving multiple objects follow specialized cleanup semantics.

**Never run `kubectl delete service` to "try getting a new IP" in production** without understanding downtime, address changes, cost, and cleanup consequences.

## 4. Two Important LoadBalancer Forwarding Architectures

### 4.1. Model A: LB → NodePort → Pod

A common architecture:

```mermaid
flowchart LR
    C["External client"] -->|"80/TCP"| LB["External LB<br/>203.0.113.25:80"]
    LB -->|"NodeIP:NodePort<br/>e.g. 30080"| N["Node with Service dataplane"]
    N -->|"DNAT / backend selection<br/>per policy"| P["PodIP:8080"]
    ES["EndpointSlice"] -.-> N
```

In this model:

1. The provider gives an IP or hostname to clients.
2. The LB listener receives connections on port 80.
3. The LB forwards to a Node IP and the Service's NodePort.
4. The Service dataplane on the Node selects an eligible backend.
5. Packets reach the Pod IP and `targetPort` over the Pod network.

**NodePort does not create an external LB.** It is merely an entry port on Nodes; a separate controller must provision the LB, target pool, and network path when `LoadBalancer` is requested.

### 4.2. Model B: LB → Pod Directly or Dedicated Dataplane

Some cloud/network controllers configure the LB or target group to forward directly to Pod IPs or an alternative endpoint:

```mermaid
flowchart LR
    C["External client"] --> LB["Provider LB"]
    API["Kubernetes API<br/>EndpointSlice / Pod state"] -.-> CT["LB controller"]
    CT -.-> LB
    LB -->|"backend PodIP:targetPort<br/>or native mechanism"| P["Backend Pod"]
```

This model **may not require NodePorts** if the provider and network support direct backend reachability, routing, health checks, and policies.

Never infer from `allocateLoadBalancerNodePorts: false` that you **automatically** have a direct-to-Pod LB; that setting merely asks Kubernetes not to allocate new NodePorts for compatible LoadBalancers. The provider itself must still support NodePort-free forwarding.

### 4.3. Comparing the Two Architectures

| Aspect | NodePort Targets | Direct Pod/IP or Native Targets |
|---|---|---|
| Typical LB backend target | `NodeIP:nodePort` | `PodIP:targetPort` or provider-specific target |
| NodePort needed? | Normally yes | Possibly no |
| Service dataplane on Node | Plays an explicit forwarding role | May partially bypass Service VIP/NodePort |
| Backend health | LB may health-check Nodes; dataplane picks Pods | LB/controller may track Pod/backend health directly |
| Client source IP | Depends on LB SNAT, `externalTrafficPolicy`, and dataplane | Depends on provider, routing, SNAT/DSR |
| Constraints / prerequisites | NodePort range, firewalls, Node health | Pod IP routability, controller integration, CNI/network |

This classification is **by data path**, not an exclusive pair of formal standards. Real clusters may combine multiple proxy/overlay layers or use direct server return.

## 5. Integration Requirements for Cloud, On-Premises, and Local Clusters

### 5.1. Cloud-Controller-Manager and Provider Controllers

In cloud environments, creating an LB typically requires **cloud integration**, which may include:

- `cloud-controller-manager` (CCM) with supported Service controller logic.
- A dedicated controller, such as a provider's network/load balancer controller.
- IAM/service account permissions allowing the controller to manage cloud LB, IP, listener, target, and health check APIs.
- Subnets/VPC/VNets, routes, security groups/firewalls, and public/private address pools.
- Configured tags/labels/annotations, resource quotas, and availability zones.

A Service with valid YAML can still sit at `EXTERNAL-IP <pending>` if the controller lacks cloud API permissions. Kubernetes API accepted the desire; **infrastructure could not realize it yet**.

Do not assume every cloud provider uses the exact same controller: some use CCM, others require add-on controllers, and clusters may offer multiple LB classes for public vs. private or different LB tiers.

### 5.2. On-Premises or Bare-Metal

On bare-metal, Kubernetes has no built-in cloud LB IP provider. For `LoadBalancer` Services to work, the platform needs an address allocation and physical network integration solution, such as:

- **MetalLB** deployed and configured with an approved address pool and L2 or BGP advertisement.
- Another LB controller/appliance interacting with physical switches/routers or hardware load balancers.
- A CNI/dataplane offering built-in LB IPAM and VIP advertisement if supported.
- The bare-metal cluster vendor's infrastructure solution.

With L2 advertisement, you must understand subnets/VLANs, ARP/NDP, and VIP presence on the network. With BGP, you need router peers, ASNs, route policies, and failover design. **You cannot pick an arbitrary IP and expect the external network to route to it.**

For instance, if an address pool hands out `192.0.2.25` while LAN routers have no route to that address, the Service may display an ingress IP yet external clients still fail to connect. `192.0.2.0/24` here is for illustration only.

### 5.3. Kind, Minikube, and Learning Environments

A default **kind** cluster does not automatically include an external LB controller. You can create a `type: LoadBalancer` Service, see `ClusterIP` and `NodePort` allocated, and observe **`EXTERNAL-IP <pending>`** as a completely expected outcome.

Tools or add-ons such as **cloud-provider-kind**, local environment tunnels, or properly configured MetalLB can supply an LB implementation. However:

- Check the **version, host network type, and official documentation** of your chosen solution.
- Never install two controllers competing for the same Service without configuring class selection.
- Never run privileged host networking/route scripts without understanding impacts on your workstation or corporate VPN.
- Addresses advertised on a local Docker network may be **unreachable from devices outside the host machine**.

The lab later in this lesson intentionally **does not require an LB add-on**: `Pending` is used to teach the boundary between the Kubernetes Service API and infrastructure. An optional section covers testing if your cluster already provides an LB controller.

### 5.4. Four Dependencies That Must All Work Together

| Requirement | What Is Needed? | Common Failure |
|---|---|---|
| Kubernetes control plane | Working Service API and EndpointSlice controller | Wrong selector, zero Ready backends |
| LB controller | Matching controller for class with sufficient permissions/API access | Fails to allocate IP, IAM deny, controller not watching Service |
| Network and security | Routed address, firewall open for right sources/ports, valid health check | EXTERNAL-IP exists yet connections time out |
| Backend / app | Ready Pods, listening on right `targetPort`/protocol, not blocked by policy | Infrastructure LB healthy yet HTTP 503/timeout |

**Having an IP does not prove routing exists. Having routing does not prove backends are healthy. Healthy backends do not prove the LB is permitted to accept external traffic.** Verify each layer independently.

## 6. Key Fields in a LoadBalancer Spec

### 6.1. type, ports, targetPort, and protocol

Example:

```yaml
spec:
  type: LoadBalancer
  selector:
    app: inventory-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: web
```

If Pods declare:

```yaml
ports:
  - name: web
    containerPort: 8080
```

then Service port 80 forwards to Pod port 8080. **Named `targetPort` must match the backend port name** validly. NodePort, LB listener, and Pod target port can be **three different port numbers**.

Never assume `containerPort` opens firewalls or starts a server; the application must actually listen on that port.

### 6.2. nodePort and Default NodePort Allocation

In many clusters, a `type: LoadBalancer` Service receives a NodePort under Service semantics unless disabled:

```yaml
spec:
  type: LoadBalancer
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
      # nodePort auto-allocated if needed
```

When viewing:

```text
PORT(S): 80:31234/TCP
```

this is an **illustrative display format**: Service port 80, nodePort 31234. The default NodePort range is commonly **30000–32767**, though administrators may change it; never hardcode range assumptions into runbooks for all clusters.

If set manually:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    nodePort: 30080
```

ensure 30080 lies inside the cluster's range, is unused, and is permitted by the provider. Some organizations forbid manual `nodePort` choices; auto-allocation is usually simpler.

### 6.3. allocateLoadBalancerNodePorts

For providers supporting **NodePort-free** data paths, consider:

```yaml
spec:
  type: LoadBalancer
  allocateLoadBalancerNodePorts: false
```

Important caveats:

- Use only when the LB implementation truly **does not need NodePorts** to reach backends.
- Setting `false` does not install a controller, create Pod routing, or guarantee IP allocation.
- If the Service previously had a NodePort allocated, changing this field to `false` **does not automatically free** existing `nodePort` values; follow a safe removal procedure after checking provider behavior to avoid outages.
- Do not toggle this in production just to "reduce open ports" without confirming LB architecture.

### 6.4. loadBalancerClass: Selecting the Assigned Implementation

In clusters with multiple LB implementations:

```yaml
spec:
  type: LoadBalancer
  loadBalancerClass: example.com/internal-lb
```

lets a Service specify the **class managed by a compatible controller**. The value here is a placeholder, **not a built-in class**.

Operational rules:

- When omitted, the cluster's default implementation may handle the Service.
- When set, a controller configured for that class must exist; the default controller must not claim Services belonging to another class.
- Setting a class does not create a cloud account, LB pool, or IAM permissions.
- Once set, the API imposes update restrictions on changing class; treat class selection as an upfront architectural decision rather than something to patch back and forth.

Specifying a nonexistent class is a classic reason a Service stays `<pending>` even when the cluster's default LB controller works fine.

### 6.5. loadBalancerIP and Static IP Requirements

Older documentation shows:

```yaml
spec:
  loadBalancerIP: 192.0.2.50
```

`spec.loadBalancerIP` **is deprecated** and was never implemented consistently across providers. Do not rely on it for new static IP designs. Most providers use annotations, dedicated address resources, IP pools, or specialized LB controller mechanisms.

When a static VIP or partner allowlist is needed, determine:

1. Who owns the address and reservation lifecycle?
2. Which controller binds the pre-allocated address?
3. Is it public or private, and which IP families?
4. When deleting/recreating the Service, is the address preserved?
5. What are the DNS TTL, failover, and quota/cost implications?

Never copy a static IP from an example into production or someone else's address pool.

### 6.6. loadBalancerSourceRanges

To restrict client source IPs at the LB layer as **supported by the provider**:

```yaml
spec:
  type: LoadBalancer
  loadBalancerSourceRanges:
    - 198.51.100.0/24
```

`198.51.100.0/24` is a documentation range, not an authorized CIDR for your organization.

**Never treat this field as an absolute firewall in every cluster.** Enforcement, IPv4/IPv6 support, rule programming, and interaction with NodePort or direct-to-Pod paths depend on the provider/dataplane. Combine it with firewalls/security groups, NetworkPolicies, and layered authn/authz.

Sources outside the listed ranges are intended to be blocked on the LB path; always **verify from both permitted and blocked source IPs** in staging before relying on it for sensitive services.

### 6.7. Provider Annotations

Providers commonly use **custom annotations** to choose:

- Internet-facing vs. internal scheme.
- LB type/network tier, shared vs. dedicated.
- Subnets, security groups/firewalls, address pools.
- Idle timeouts, health-check protocol/port/path.
- TCP/UDP/TLS protocol, Node vs. Pod target type.
- IP reservations, cross-zone behavior, and tags.

**There is no universal set of annotations across providers.** An annotation valid on one cloud may be silently ignored on another. Some controllers use CRDs, Ingress, or Gateway API instead of annotations for advanced settings. Consult docs **for your exact controller and cluster version**; do not extrapolate from other providers' examples.

### 6.8. IP Families: IPv4, IPv6, and Dual-Stack

A Service can configure `ipFamilyPolicy` and `ipFamilies` on supporting clusters:

```yaml
spec:
  ipFamilyPolicy: PreferDualStack
```

This snippet is illustrative only, not a promise that every cloud LB supports public IPv6. Verify:

- Dual-stack is enabled on the cluster.
- Service CIDRs and Pod networks support those IP families.
- The LB controller provisions IPv4 and/or IPv6 ingress addresses as requested.
- Firewalls, health checks, DNS A/AAAA, and client connectivity work.
- EndpointSlice `addressType` and backend reachability match.

Never assume a Service with two ClusterIPs automatically gets two public external LB addresses.

## 7. externalTrafficPolicy: Cluster and Local

`externalTrafficPolicy` strongly affects **inbound external traffic** paths under Kubernetes Service semantics. The two standard values are `Cluster` and `Local`.

### 7.1. Cluster: Can Forward to Backends on Other Nodes

```yaml
spec:
  type: LoadBalancer
  externalTrafficPolicy: Cluster
```

In common NodePort-based implementations, when the LB sends traffic to Node A, Node A can forward it to an eligible endpoint **on Node B or C**. This widens the usable backend pool regardless of whether the receiving node hosts a local Pod.

However, cross-node forwarding and masquerading can change the **source IP seen by the backend**. If preserving client source IP is required, measure it on your exact architecture rather than inferring from Service YAML alone.

### 7.2. Local: Selects Only Local Backends on the Receiving Node

```yaml
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
```

In NodePort-based models, external traffic arriving at Node A is forwarded only to eligible endpoints **local to Node A**. If no local endpoints exist, that node cannot serve traffic normally under `Local` scope.

Common benefits:

- Eliminates cross-node forwarding hops on the external data path.
- Better preserves client source IP when the external LB does not SNAT.
- With proper health checks, lets the LB exclude nodes without local endpoints.

Risks:

- An LB with misconfigured health checks may still send traffic to a node lacking local endpoints.
- Replicas placed on only a few nodes create hot spots or traffic skew.
- Pod rescheduling changes which nodes host local backends.
- `Local` policy **does not instruct the scheduler to spread Pods across all nodes**.

### 7.3. Illustrative Diagram

```mermaid
flowchart TB
    C["Client"] --> LB["External LB"]
    LB --> NA["Node A<br/>no backend Pod"]
    LB --> NB["Node B<br/>has Pod B"]
    NB --> PB["Pod B"]
    NA -.->|"Cluster: can forward cross-node"| PB
    NA -.->|"Local: does not pick remote Pod"| X["No local backend"]
```

The two dashed arrows from Node A depict **two distinct configuration scenarios**. Do not read the diagram as a single packet taking both paths at once.

### 7.4. Comparison

| Question | Cluster | Local |
|---|---|---|
| Can a node with no local Pod receive and forward traffic? | Usually yes, if eligible endpoints exist cluster-wide | Normally has no eligible backend for that traffic |
| Can traffic cross nodes? | Yes | Does not pick remote endpoints per `Local` |
| Preserves client source IP to Pod? | Architecture/NAT-dependent; often lost | More likely, though upstream LB may still SNAT |
| Requires LB health checks for local endpoints? | Less dependent on local placement | **Critical** when targeting Nodes |
| Requires watching placement and backend readiness? | Yes | Even more critical |

**`Local` is not a scheduling directive.** If every node needs a backend, consider a DaemonSet or proper distribution strategy (when app architecture permits) rather than expecting the Service to create replicas.

### 7.5. internalTrafficPolicy Covers a Different Scope

`internalTrafficPolicy` governs endpoint selection for **internal Service traffic** where supported:

```yaml
spec:
  internalTrafficPolicy: Cluster
```

or `Local` to require same-node backends for internal callers. Do not confuse it with `externalTrafficPolicy`; a Service can combine both policies. Setting `Local` internally can prevent clients on nodes without local endpoints from receiving responses even when Ready endpoints exist elsewhere.

## 8. LB Health Checks vs. Pod Readiness Probes

A reliable load-balanced system must know **which targets can accept requests**. Kubernetes involves multiple distinct health layers:

| Layer | Mechanism | What Is Checked? |
|---|---|---|
| Application | Readiness probe or readiness gates | Can the Pod serve traffic? |
| Kubernetes discovery | EndpointSlice `ready`/`serving`/`terminating` | Is the endpoint eligible per Kubernetes state? |
| External LB | Provider TCP/HTTP/HTTPS/custom health check | Node, Pod, proxy, or target group configured by provider |
| Node status | Node Ready, taints, controller conditions | Is the Node healthy at the cluster level? |
| Business observability | SLOs / latency / error rate / transaction checks | Are real requests actually succeeding? |

**These signals are not identical.** An LB may consider a Node healthy while the backend Pod app is NotReady, or a Pod may be Ready while an external API dependency is failing.

### 8.1. healthCheckNodePort

With `type: LoadBalancer` and `externalTrafficPolicy: Local`, Kubernetes supports **`healthCheckNodePort`** in compatible setups so an external LB can check which Nodes can accept local traffic.

Illustrative spec/status excerpt after API server allocation:

```yaml
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
  healthCheckNodePort: 31081
```

The number is illustrative only. This field is restricted by type and policy; never set it arbitrarily on other Services. How the provider probes the Node—protocol, path, source IP, and whether it uses that port—depends on the implementation.

**Distinction:** `healthCheckNodePort` evaluates a Node as an LB target in compatible designs; it **does not replace the app's readiness probe** and does not verify downstream databases or dependencies.

### 8.2. Convergence Sequence When a Pod Changes State

Suppose Pod A is Ready and then receives a termination request:

```text
Pod lifecycle / readiness
    ↓
EndpointSlice controller updates conditions/backends
    ↓
kube-proxy or replacement dataplane syncs Service state
    ↓
LB controller / target health updates as needed
    ↓
New connections select from the updated backend set
```

**Asynchronous delay** can occur at every step. Consequently:

- A newly Ready Pod is not guaranteed to be instantly marked healthy by the external LB.
- A Terminating Pod is not guaranteed to have zero remaining connections or instantly migrate them.
- Existing TCP connections are never transparently moved when a backend is deleted.
- Liveness probes must not be tuned too aggressively as a traffic-cutting tool, which triggers restart storms.

### 8.3. Graceful Shutdown During Pod Replacement

Applications should coordinate:

1. Stop accepting new work or fail readiness at the right time.
2. Handle SIGTERM with an appropriate `terminationGracePeriodSeconds`.
3. Drain keep-alive, HTTP/2, gRPC, or WebSocket connections per app behavior.
4. Allow EndpointSlices, dataplane, and external LB health checks to converge before shutting down the listener where required.
5. Implement safe client retries, timeouts, and idempotency keys for side-effecting operations.

No single Kubernetes flag guarantees **zero dropped requests**. Always test end-to-end from external clients through the LB to backends.

### 8.4. Health Checks Are Not a Security Policy

LBs may originate health checks from specific source ranges. Firewalls and NetworkPolicies should permit those sources appropriately, **never opening the entire Internet** just to make health checks pass.

If backends authenticate all URLs, design a safe health endpoint that exposes no sensitive data while still reflecting true serving capability. A static HTTP `200` does not verify business functionality.

## 9. Load Balancing, NAT, Source IP Preservation, and Long-Lived Connections

### 9.1. At What Layer Does the LB Operate?

An external LB can operate at layer 4 (TCP/UDP) or layer 7 (HTTP/HTTPS) depending on product and configuration, while standard Kubernetes Service forwarding is **layer 4 / flow-based**.

For example, with a TCP load balancer:

```text
Client connection
  -> LB frontend IP:443
  -> LB selects target NodeIP:NodePort
  -> Service dataplane selects backend Pod
  -> TCP flow persists for connection lifetime
```

This model can involve **two layers of load balancing** (LB choosing a Node, Service dataplane choosing a Pod). Never assume a simple LB rule splits requests evenly per Pod on a single Node.

### 9.2. DNAT

In typical NAT-based dataplanes, packets destined for `NodePort` or `ClusterIP` are rewritten to `PodIP:targetPort` via **DNAT** or an equivalent forwarding step.

```text
Initial destination: LB or NodeIP:30080
Destination after Service forwarding (example):
                     10.244.2.25:8080
```

Not every provider performs these exact DNAT steps; direct-to-Pod and eBPF socket load balancing follow different paths.

### 9.3. SNAT and True Client Address

**SNAT/masquerade** can happen at the external LB, Node, Service dataplane, or edge NAT device. Which IP the backend sees depends on **every layer**.

`externalTrafficPolicy: Local` generally preserves the source IP when Nodes receive traffic directly and the LB leaves the source intact. However, if the external LB **acts as an HTTP reverse proxy or SNATing TCP proxy**, the backend still sees the LB's IP.

In L7 applications, `X-Forwarded-For` or PROXY protocol can convey client IPs **only when both LB and backend support and agree on them**. Never trust client-supplied forwarding headers blindly; accept forwarded metadata only from **configured trusted proxies** to prevent IP spoofing and rate-limit bypasses.

### 9.4. Conntrack/Flow State and Changing Backends

In traditional NAT dataplanes, **conntrack** maintains connection mappings. Alternative implementations keep equivalent flow state tables.

A new HTTP request on a new TCP connection may land on a different backend. However, an HTTP keep-alive connection or long-lived gRPC channel can keep talking to the **same backend** across thousands of requests.

During a Deployment rollout:

- EndpointSlices shift toward new backends.
- Existing connections remain pinned to old backends until closed, timed out, or errored.
- The LB may enforce its own idle timeout, drain timeout, or stickiness.
- Clients need proper reconnect and retry handling.

Do not expect HTTP requests to alternate Pods when testing over a single reused TCP connection.

### 9.5. Session Affinity and Load Distribution

A Service can set `sessionAffinity: ClientIP` to keep connections from the same client IP directed to one backend within a time window. The external LB may also have its own affinity/stickiness settings.

**Two layers of affinity** can skew traffic distribution heavily. Do not use "Pod A received more requests" as standalone proof that the LB controller is broken.

To balance per HTTP request, path, or header, use Ingress/Gateway, a reverse proxy, or client-side load balancing instead of expecting an L4 Service to parse HTTP/gRPC frames.

## 10. Internal DNS, Public DNS, and TLS in LoadBalancer Design

A Service can involve **two completely separate DNS names**:

1. Internal Service name, e.g., `orders-public.shop.svc.cluster.local`.
2. Public or enterprise-managed domain name, e.g., `api.shop.example`.

Kubernetes does not automatically keep these two aliases synchronized.

### 10.1. Kubernetes DNS for Services

For a ClusterIP-backed Service in namespace `shop`, internal DNS typically looks like:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

On many clusters the domain is `cluster.local`, though it can differ. CoreDNS serves records from Service state; records normally resolve to **ClusterIP**, not to the public LoadBalancer address.

Thus, from an internal Pod:

```text
orders-public.shop.svc.cluster.local
  -> 10.96.20.30      (illustrative ClusterIP)
```

Whereas Internet clients use externally managed DNS:

```text
api.shop.example
  -> 203.0.113.25     (illustrative LB ingress IP)
```

or a record pointing to the provider-assigned hostname.

### 10.2. Public DNS Is Not Automatically Created with a LoadBalancer

Kubernetes updates `status.loadBalancer.ingress` when provisioning succeeds, yet it **does not automatically create records in corporate or public DNS zones**. Public DNS usually requires:

- Controlled manual DNS management.
- Organizational GitOps/IaC.
- A controller such as ExternalDNS if installed and configured for the target resources and provider.
- Zone ownership, approval, TTL, and cleanup policies.

If ExternalDNS is used, it needs scoped credentials/permissions to the DNS provider and strict owner/zone filters. **Never install a DNS controller with blanket write permissions to all production DNS zones** just for a demo.

### 10.3. Public IPs Can Change When an LB Is Recreated

Unless the LB address is reserved:

- Deleting and recreating the Service or LB can change its IP or hostname.
- DNS caches/TTLs may keep clients hitting the old address temporarily.
- Partner firewall allowlists may not reflect the new IP yet.
- Switching between private and public LBs may require different hostnames and routes.

For systems requiring stable endpoints, manage **IP/hostname reservations** per provider capabilities and plan DNS cutovers with observability.

### 10.4. TLS Termination Can Happen at Many Layers

```text
Model A: TCP passthrough
  Client TLS --> L4 LB --> Pod TLS listener

Model B: TLS termination at LB
  Client TLS --> LB decrypts --> HTTP/TCP to backend

Model C: TLS termination at Gateway/Ingress
  Client TLS --> External LB --> Gateway/Ingress --> Service backend

Model D: Re-encryption
  Client TLS --> LB/Gateway decrypts --> fresh TLS to backend
```

**`type: LoadBalancer` itself defines no universal TLS termination standard.** Certificate options, TLS listeners, and backend protocols depend on the LB controller/provider or downstream Ingress/Gateway.

If the LB terminates TLS:

- Certificates must match domain names via SANs.
- Private keys must be managed via proper secret managers with rotation.
- Backend protocols and ports must be compatible.
- Protect the LB → backend hop if traversing untrusted networks.
- Enforce trusted proxy chains for client IP / forwarded headers; never trust self-declared headers.

With TLS passthrough, backend apps must handle TLS/SNI, certificates, and policies directly; the L4 LB cannot inspect HTTP Host or paths like an L7 reverse proxy.

### 10.5. NetworkPolicy and Firewalls Are Different Layers

A LoadBalancer Service having a public IP **does not turn NetworkPolicy into a perimeter firewall**. Real environments often combine:

```text
Internet
  -> Cloud firewall / WAF / DDoS layer
  -> LB listener / target group
  -> Node firewall / host routing
  -> CNI NetworkPolicy
  -> Pod TLS / auth / application
```

Not every layer exists in every cluster. Identify **exactly which layer enforces which policy** and test real traffic.

NetworkPolicy may evaluate before or after certain NAT steps depending on the CNI/dataplane, changing observed source/destination IPs. Never copy a generic NetworkPolicy and assume the entire LB path is locked down.

### 10.6. Having a LoadBalancer Service Does Not Mean Unconditional Internet Exposure

A private LB can receive an internal IP range. Conversely, a public LB creates a reachable endpoint that still demands firewalls, auth, and TLS.

Check:

- Actual public/private scheme per provider.
- Approved source CIDRs and LB listeners.
- Security groups / VPC firewalls / on-prem network controls.
- TLS/SNI, certificates, authn/authz, rate limiting, and audit.
- Whether LB health checks are permitted to reach targets.
- Whether logs protect PII/tokens from unauthorized exposure.

In production, **a single line `type: LoadBalancer` can significantly expand exposure and cost**.

## 11. Illustrative Manifests for an Application and LoadBalancer

Example `catalog-api` app listening on HTTP port 8080, with a Service requesting an LB on port 80.

### 11.1. Backend Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog
  labels:
    app.kubernetes.io/name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example.invalid/catalog-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

**Not yet runnable:** `example.invalid` and `/ready` are placeholders that a real app must provide. The goal is seeing the chain Deployment labels → EndpointSlice → Service target.

### 11.2. Corresponding LoadBalancer Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-public
  namespace: catalog
  labels:
    app.kubernetes.io/name: catalog-api
spec:
  type: LoadBalancer
  selector:
    app: catalog-api
  externalTrafficPolicy: Cluster
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

When applied, the EndpointSlice controller matches `app=catalog-api`, while the LB controller watches `type: LoadBalancer` to provision infrastructure. Those two tasks **do not substitute for each other**.

If Pods are `Ready=0/1` because `/ready` does not exist, the LB may still receive an IP while having zero eligible backends. If no LB controller exists, Pods may be `Ready=3/3` and ClusterIP may work while `EXTERNAL-IP` stays `<pending>`.

### 11.3. Settings to Review Before Production

| Item | Review Question |
|---|---|
| DNS | Who creates/maintains public records? What are TTL and cutover plans? |
| LB class | Which controller handles this Service? Is a provider-specific class needed? |
| Network | Public or private LB? Correct VPC/subnet, IP range, and firewalls? |
| Security | Where is TLS terminated? Auth/WAF/rate limits/NetworkPolicy? |
| Source IP | Must client IP be preserved? Verified `externalTrafficPolicy`/proxy headers? |
| Backend | EndpointSlice/port/readiness/graceful shutdown verified? |
| Operations | LB health checks, metrics, audit, rollback, cost/quotas? |
| Capacity | Enough replicas and Node capacity for rollouts and peak traffic? |
| IP | Static IP, dual-stack, or partner allowlist requirements? |

Never use `kubectl expose deployment --type=LoadBalancer` as a shortcut to bypass review; on clusters with provider support, it can immediately expose resources to the network.

## 12. kind Lab: LoadBalancer Service Without Provider Integration

This lab demonstrates the exact boundary **Kubernetes Service vs. external LB** without installing cluster-wide networking software.

Goals:

1. Create an isolated kind cluster and lab namespace.
2. Run a two-Pod HTTP Deployment returning backend hostnames.
3. Create **two Services with the same selector**: one `ClusterIP` and one `LoadBalancer`.
4. Inspect Service VIPs, ports, NodePort (if allocated), EndpointSlices, and ingress status.
5. Call both Services via DNS and ClusterIP from a client Pod.
6. Recognize `EXTERNAL-IP <pending>` as an expected outcome without an LB controller.
7. Test external LoadBalancer access **only if a controller is already provided and the address is truly reachable**.
8. Clean up strictly within owned scope without touching kube-proxy, CNI, or firewalls.

### 12.1. Prerequisites and Scope

Your workstation needs:

- `kubectl` and `kind` installed.
- A container engine supported by kind.
- Enough CPU/RAM for a kind cluster and at least two backend Pods.
- Network access to pull `busybox:1.36`.
- Permission to create/delete **your own local cluster**—never use a production kubeconfig.

Lab names:

```text
Kind cluster:    lb-integration-lab
Kubectl context: kind-lb-integration-lab
Namespace:       lb-integration-lab
Deployment:      demo-backend
ClusterIP Svc:   demo-internal
LoadBalancer:    demo-loadbalancer
Client Pod:      lb-client
```

**Do not install MetalLB or `cloud-provider-kind` onto another cluster just to escape Pending.** The experiment does not depend on those add-ons and requires no Internet ingress.

### 12.2. Tool and Cluster Preflight

```bash
kubectl version --client
kind version
kind get clusters
```

If a cluster named `lb-integration-lab` already exists and is not yours, **do not delete or modify it**. Pick a new name and update all corresponding contexts and manifests.

Only when the name is unused and permitted:

```bash
kind create cluster --name lb-integration-lab

kubectl config get-contexts
kubectl --context kind-lb-integration-lab cluster-info
kubectl --context kind-lb-integration-lab get nodes -o wide
```

A default kind cluster may have only a single control-plane Node, which is sufficient to observe internal Service behavior. Testing HA or cross-node routing requires a separate multi-worker cluster design outside the minimal scope of this lab.

### 12.3. Create Namespace

```bash
kubectl --context kind-lb-integration-lab \
  get namespace lb-integration-lab
```

If that returns `NotFound` on your own cluster:

```bash
kubectl --context kind-lb-integration-lab \
  create namespace lb-integration-lab
```

If the namespace already exists and contains another team's resources, choose another name and update manifests and **all commands**; never delete a namespace to "start fresh."

### 12.4. Manifest for Deployment and Two Services

Save to a local file `lb-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-backend
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-integration-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lb-demo
  template:
    metadata:
      labels:
        app: lb-demo
        app.kubernetes.io/name: lb-integration-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              hostname > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-internal
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-integration-demo
spec:
  type: ClusterIP
  selector:
    app: lb-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: demo-loadbalancer
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-integration-demo
spec:
  type: LoadBalancer
  selector:
    app: lb-demo
  externalTrafficPolicy: Cluster
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Both Services select Pods using `app=lb-demo` and forward to port named `http` on backends (8080). Responses return the Pod hostname; there is no database, Secret, or real external connection.

Safety features of the lab:

- No arbitrary app images; BusyBox is purely for learning.
- Disables auto-mounting ServiceAccount tokens since the server needs no Kubernetes API access.
- Low resource requests avoid Pending due to capacity limits.
- Does not require a public LoadBalancer; if your cluster unexpectedly has an LB controller, **verify exposure** before continuing.

### 12.5. Dry-Run and Check Before Apply

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply --dry-run=server -f lb-demo.yaml -o name

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  diff -f lb-demo.yaml
```

`kubectl diff` may exit with **code 1** when differences exist. Server-side dry-run checks API validation and admission, but **does not provision an LB, allocate an external IP, or test networking**.

Only after verifying context and manifest:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply -f lb-demo.yaml

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  rollout status deployment/demo-backend --timeout=180s

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get deployments,pods,services -o wide
```

If the Deployment is not Ready, check Events before diagnosing Services. `ImagePullBackOff`, process crashes, or failed readiness can leave EndpointSlices without healthy backends even though the Service API objects exist.

### 12.6. Inspect Both ClusterIP and EXTERNAL-IP

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-internal demo-loadbalancer -o wide

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  describe svc demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer -o yaml
```

Example output in kind **without an LB controller**:

```text
NAME                TYPE           CLUSTER-IP    EXTERNAL-IP   PORT(S)
demo-internal       ClusterIP      10.96.10.10   <none>        80/TCP
demo-loadbalancer   LoadBalancer   10.96.10.20   <pending>     80:31234/TCP
```

**IPs and ports are illustrative only.** Use your cluster's real values. If your cluster has an LB add-on/controller, you may get an ingress IP. `<none>` on ClusterIP means it needs no external address, whereas `<pending>` on LoadBalancer reflects no external ingress yet.

An allocated ClusterIP with Ready backends while LoadBalancer remains Pending is **completely expected** when LB integration is absent.

### 12.7. Inspect Key Fields Directly with JSONPath

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{.metadata.name}{"\n"}{.spec.type}{"\n"}{.spec.clusterIP}{"\n"}'

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{range .spec.ports[*]}{.port}{" => "}{.targetPort}{" nodePort="}{.nodePort}{"\n"}{end}'

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{range .status.loadBalancer.ingress[*]}{.ip}{" "}{.hostname}{"\n"}{end}'
```

If no address has been allocated, the ingress JSONPath **prints nothing**. Do not mistake empty output for "IP is 0" or "kubectl failed." If NodePort is disabled by cluster/provider settings, `nodePort` may be empty or 0.

### 12.8. EndpointSlices Sharing Logical Backends

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get pods -l app=lb-demo -o wide

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices -l kubernetes.io/service-name=demo-internal

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices -l kubernetes.io/service-name=demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices -l kubernetes.io/service-name=demo-loadbalancer -o yaml
```

Expected: both Services have EndpointSlices pointing to `demo-backend` once Pods are Ready. Two Services do not share **one single EndpointSlice object**: each gets its own slices labeled by Service name.

Once EndpointSlices have Ready backends, **ClusterIP routing works independently of whether the external LB has been provisioned**.

### 12.9. Client Pod for Internal Checks

Save `lb-client.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lb-client
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Validate and apply:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply --dry-run=server -f lb-client.yaml -o name

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply -f lb-client.yaml

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  wait --for=condition=Ready pod/lb-client --timeout=120s
```

The client calls only Services inside the lab namespace. No ports are exposed to the host or Internet.

### 12.10. Internal Service DNS

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- cat /etc/resolv.conf

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- nslookup demo-internal

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- nslookup demo-loadbalancer
```

Inside the lab namespace, DNS returns each Service's **ClusterIP**. That **does not mean** DNS is returning a public LB IP, nor does it prove a cloud controller provisioned an address.

### 12.11. Calling Both Services While LB Is Pending

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- wget -qO- http://demo-internal/

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- wget -qO- http://demo-loadbalancer/
```

Expected response: a backend Pod's hostname. Even with `EXTERNAL-IP <pending>`, internal requests to `demo-loadbalancer` **succeed** because the Service still has a ClusterIP and working internal dataplane.

Send multiple new connections:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- sh -c \
  'for i in 1 2 3 4 5 6 7 8 9 10; do wget -qO- http://demo-loadbalancer/; done'
```

You may see both Pod hostnames across calls. However, **an even 5–5 split is not required**: algorithms, flow selection, endpoint state, and keep-alive affect distribution. Seeing only one backend is not proof that the LB/Service is broken.

### 12.12. Calling ClusterIP Directly

Read the real IP:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Suppose it returns `10.96.10.20`; test from the client Pod (using your actual IP):

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- wget -qO- http://10.96.10.20/
```

If calling ClusterIP succeeds while the Service DNS name fails, check **CoreDNS/resolver**, not the external LB. If both ClusterIP and name fail while backend Pods are Ready, inspect EndpointSlices, `targetPort`, Service dataplane, and NetworkPolicies.

### 12.13. Limitations of `port-forward` Testing

You can run:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  port-forward deployment/demo-backend 18080:8080
```

and hit `http://127.0.0.1:18080/` from another terminal. However, **`port-forward` tunnels to one selected Pod via the API/kubelet path**; it **does not prove the external LoadBalancer or Service VIP routing works**.

Specifically, a passing `port-forward` **never replaces** testing the LB frontend, firewalls, target groups, or health checks when a real LB exists.

### 12.14. When Should You Test an External IP/Hostname?

In kind without an LB provider, **there is no external ingress to call**, and `<pending>` is a valid learning outcome. Never guess an external IP from ClusterIP/NodePort or treat a Node IP as an external load balancer.

Only if your **owned lab/staging cluster has an approved LB controller**:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer -o wide

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  describe svc demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{range .status.loadBalancer.ingress[*]}{.ip}{" "}{.hostname}{"\n"}{end}'
```

Once an ingress address is provisioned, verify the **real network path**:

1. Is the address public or private? Does the client have a route to it?
2. Did the controller configure listener port 80/TCP?
3. Do firewalls/source ranges permit your test client?
4. Do LB targets/health checks show healthy backends?
5. Are TLS proxies, hostnames, or `Host` headers required?

Only when those conditions hold, from a machine on an **authorized network**, call the provisioned address:

```bash
# REPLACE <LB_ADDRESS> with the actual IP or hostname returned by the controller.
# Run only from an authorized lab/staging network.
curl --connect-timeout 5 --max-time 10 \
  http://<LB_ADDRESS>/
```

With TLS hostnames, **do not arbitrarily swap to an IP** if certificates, SNI, or `Host` headers are enforced. Success from your laptop does not guarantee every region or client can connect; check network zones, LB scheme, DNS, and policies.

If local kind uses an LB plugin, the provisioned address may sit on a container host network **unroutable from other machines**. That is a topology boundary, not necessarily a controller error.

### 12.15. When No Controller Exists: Collect Evidence, Do Not Guess Edits

If `EXTERNAL-IP <pending>`:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  describe service demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-loadbalancer
```

If the Service has Ready EndpointSlices and ClusterIP succeeds while ingress remains empty, that is strong evidence that **internal Service forwarding works** and you need to inspect **LB integration/provisioning**. Events may show provider, quota, or authorization messages, though without a controller no provisioning events may appear at all.

**Do not wait endlessly** or toggle `type` back and forth in a loop. To get a real LB, use an environment with a properly configured compatible controller.

### 12.16. Do Not Install LB Add-ons with Ad-Hoc Commands

Testing MetalLB or `cloud-provider-kind` deeper requires a **dedicated infrastructure lab** with:

- An approved address pool not overlapping existing subnets or used IPs.
- L2/BGP routing compatible with host and network.
- Permissions to install controllers/CRDs and manage networking.
- Version-specific installation docs, plus rollback and cleanup plans.
- A clear network model showing where VIPs are reachable.

This lesson covers integration prerequisites only and **does not issue commands to install Node add-ons or modify routers**, which could impact networks beyond the lesson. Observing `Pending` on default kind already proves the Kubernetes API **does not equate to provider LB resources**.

### 12.17. Safe Cleanup

Before deleting:

```bash
kubectl --context kind-lb-integration-lab cluster-info

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get deployments,pods,services
```

Only when the resources belong to your lab:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  delete -f lb-client.yaml

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  delete -f lb-demo.yaml
```

If the lab cluster happens to run an LB controller, deleting the Service may trigger **deprovisioning of LB resources**. Verify ownership, DNS, and allocated addresses before deleting so you do not break a shared endpoint.

Only if the namespace and cluster are **exclusively for this practice session** with no remaining data or other users:

```bash
kubectl --context kind-lb-integration-lab \
  delete namespace lb-integration-lab

# Final step: deletes the entire kind cluster, not just the Namespace.
kind delete cluster --name lb-integration-lab
```

Never run these on shared clusters. `kind delete cluster` destroys the entire named cluster and all local workloads/storage inside it.

### 12.18. Observations to Record in Your Lab Report

| Observation | Recorded Value | Appropriate Conclusion |
|---|---|---|
| Ready Pods | 2/2 or actual value | Are backends eligible by readiness? |
| EndpointSlices | Addresses/conditions list | Do selector and Pod ports match? |
| Internal ClusterIPs | Two VIP values | API allocated internal VIPs for each Service |
| NodePort | Allocated value or absent | Did the cluster allocate a NodePort for the LB? |
| EXTERNAL-IP | Pending, IP, or actual hostname | Has an LB controller published an address yet? |
| Client calls `demo-internal` | Backend hostname | Does ClusterIP Service handle HTTP? |
| Client calls `demo-loadbalancer` | Backend hostname | LB Service also provides internal path when backends/dataplane work |
| External client calls LB | Success / fail / N/A | Meaningful only when real provider and routes exist |

**Central lab takeaway:** A LoadBalancer Service existing with a ClusterIP and Ready backends **does not mean** an external load balancer exists. Conversely, **no external IP allocated does not mean the internal Service is broken**.

## 13. Troubleshooting: Distinguishing Pending, No Backend, and Network Unreachable

When external clients cannot reach a LoadBalancer Service, determine whether **the failure happens before or after LB provisioning**.

### 13.1. Decision Tree

```mermaid
flowchart TD
    A["Client cannot reach LoadBalancer Service"] --> B["Correct context / namespace / Service?"]
    B --> C{"Does status.loadBalancer.ingress<br/>have an IP/hostname?"}
    C -->|No| D["LB controller/class/IAM/quota<br/>subnet/address pool/Events"]
    C -->|Yes| E{"Is address routed, listener open,<br/>and firewall allowing client?"}
    E -->|No| F["Public/private scheme, DNS,<br/>LB frontend, network/firewall"]
    E -->|Yes| G{"Are LB targets / health checks<br/>healthy?"}
    G -->|No| H["externalTrafficPolicy Local,<br/>NodePort/direct target, health port"]
    G -->|Yes| I{"Does Service EndpointSlice<br/>have Ready backends?"}
    I -->|No| J["Selector, Pod labels, readiness,<br/>targetPort, controller"]
    I -->|Yes| K{"Can in-cluster client call<br/>ClusterIP and PodIP?"}
    K -->|No| L["CNI, Service dataplane,<br/>NetworkPolicy, app listener"]
    K -->|Yes| M["TLS/Host/SNI, source policy,<br/>conntrack, client/app timeouts"]
```

This decision tree is **directional**, not a fully automated diagnostic engine. A firewall or NetworkPolicy bug can affect multiple layers; record test outcomes alongside client location, IP family, protocol, and timestamp.

### 13.2. Step 1 — Service spec and status

Read commands:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get svc <SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe svc <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get svc <SERVICE_NAME> -o yaml
```

Inspect:

- Is `type: LoadBalancer` set?
- Is `loadBalancerClass` handled by a running controller?
- Does `status.loadBalancer.ingress` show an IP/hostname?
- Do `port`/`targetPort`/`protocol` match the application?
- Are `externalTrafficPolicy` and `healthCheckNodePort` appropriate?
- Do `loadBalancerSourceRanges` or annotations restrict connections?
- Do `ipFamilies` and public IPv4/IPv6 match requirements?

Never swap Service classes or delete/recreate an LB solely on seeing `<pending>` before reading Events and provider logs.

### 13.3. Step 2 — Check Controller and Infrastructure

If no ingress address is provisioned, inspect within authorized permissions:

- Which LB controller/CCM actually manages this Service type in the cluster?
- Is the controller healthy and watching the right namespace/class?
- Does `loadBalancerClass` match a configured controller?
- Does the controller's identity have the right cloud API/IAM permissions?
- Do subnets/zones/address pools have free IPs?
- Are LB/listener/target/health-check quotas exhausted?
- Are public/private schemes and routes declared properly?
- Do Events or controller logs report listener, target, or firewall creation errors?

If the controller lacks permissions on provider resources, app operators must not seek `cluster-admin` tokens; escalate collected evidence to the platform/cloud team managing the controller.

### 13.4. Step 3 — Ingress Exists, Yet Clients Time Out

Focus on the external path:

- Does public DNS return the right LB IP/hostname? Are caches/TTLs holding stale values?
- Is the LB address private or public? Does the client have a route to that subnet?
- Are listener port and protocol configured properly?
- Are firewalls, security groups, or source CIDRs blocking the client?
- Do LB health checks report healthy targets?
- Is the allocated NodePort reaching the right Nodes, or is target mode Pod IP?
- With `Local`, does the traffic-receiving Node host a Ready local endpoint?
- Does backend TLS/HTTP mode match LB termination and Host/SNI?

**Never assume a successfully provisioned LoadBalancer is reachable by every client.** The LB may be healthy while client paths are blocked by policies or routing.

### 13.5. Step 4 — Internal ClusterIP Also Fails

From a client Pod on an authorized network/namespace:

```text
GET http://<service-name>.<namespace>.svc.<cluster-domain>:<port>/
GET http://<service-clusterip>:<port>/
GET http://<backend-podip>:<target-port>/
```

These are **templates**, not literal runnable URLs. If DNS fails while ClusterIP works, investigate CoreDNS; if Pod IP works while ClusterIP fails, investigate Service selector/EndpointSlice/dataplane/policy; if Pod IP also fails, investigate app listener/CNI/NetworkPolicy.

Never use `port-forward` to declare an external LB healthy, because `port-forward` bypasses both the Service VIP and the LB provider.

### 13.6. EndpointSlice and Readiness State

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <BACKEND_POD_NAME>
```

Check Service selector vs. Pod labels, EndpointSlice addresses/ports vs. backends, readiness, and terminating Pods. A Service with a valid external IP **can still have zero endpoints to forward to**.

### 13.7. NetworkPolicy, Firewalls, and NAT

If Node targets are healthy yet backends time out, inspect:

- Ingress NetworkPolicies targeting backend Pods.
- Where in the CNI/kernel dataplane policies are enforced.
- What source IP the backend sees after LB/NAT.
- Node security group firewalls, Pod CIDR routes, and `targetPort`.
- Whether `hostNetwork` or direct-to-Pod mode is provider-compatible.

Never apply an "allow all" NetworkPolicy in production to test; changing policies can break security boundaries. Use narrow scoped tests, flow logs/metrics, and formal approvals.

### 13.8. Symptom and Diagnosis Matrix

| Symptom | Causes to Consider | Evidence to Collect |
|---|---|---|
| LoadBalancer `EXTERNAL-IP <pending>` for a long time | No LB controller, wrong class, IAM/quota/subnet/address pool | Service Events, controller logs, provider API status |
| ClusterIP works yet ingress is Pending | Internal Service dataplane works; LB provisioning incomplete | Client Pod calling ClusterIP, LB controller state |
| Ingress IP exists yet external network times out | Private LB, routing, firewall, listener, or target health | DNS, LB listener/health, firewalls, scheme |
| Browser reports DNS NXDOMAIN for public domain | Public DNS uncreated or misconfigured record | DNS zone, TTL, external DNS controller |
| Public DNS accurate, TCP connect refused | Listener/port/protocol/firewall, LB target routing | LB config, packet path, provider logs |
| HTTPS reports certificate mismatch | Cert mismatches hostname/SNI or TLS terminated at wrong layer | Client TLS handshake, SANs, LB/Gateway config |
| `NodePort` exists yet unreachable from laptop | Node IP unroutable from laptop, Docker bridge, firewall | Laptop location vs. Node network, network topology |
| `externalTrafficPolicy: Local` fails for some clients | LB sends to a Node without a Ready local backend | Node targets, health checks, Pod placement |
| Backend sees LB/Node source IP | SNAT at LB, Node, or proxy | LB target mode, traffic policy, trusted proxy config |
| Deployment 3/3 Ready yet LB health check fails | Wrong health-check protocol/path/port/source or missing route | LB target health reasons, NodePort/direct Pod reachability |
| Service has ingress IP yet EndpointSlice is empty | Selector/label mismatch or unready backends | Service selector, EndpointSlice, Pod conditions |
| Direct PodIP works, ClusterIP fails | Service forwarding/EndpointSlice/policy/conntrack | Client Pod tests, kube-proxy/eBPF health |
| One Node/zone fails, another works | Node-local dataplane, NodePort, firewall, route | Per-Node client/target tests, CNI/Node Events |
| LB created yet receives zero traffic | Source ranges, firewall, wrong DNS/route, listener closed | Cloud LB access logs, firewall flow logs |
| IP changed after recreating Service | No static IP reservation; controller reprovisioned | LB lifecycle, provider resource ID, DNS records |
| LB still billed after deleting Service | Failed cloud cleanup, finalizer/manual resource | Provider inventory/billing, Service finalizers, audit |
| `loadBalancerClass` set yet no controller claims it | Wrong/mismatched class | Service spec, installed controller class configs |
| `allocateLoadBalancerNodePorts: false` breaks LB-to-Pod | Controller requires NodePort or lacks direct path | Provider target type, CNI/Pod routability, Events |
| HTTP/2/gRPC hits only one backend | Long-lived connections, affinity, proxy policy | Active connections, L4 vs. L7 LB architecture |
| LoadBalancer has IPv4 yet IPv6 clients fail | Controller/Service/family/DNS AAAA unsupported | `ipFamilies`, LB ingress, DNS, IPv6 routes |
| External calls succeed yet in-cluster clients fail | Separate paths, internal ClusterIP/NetworkPolicy | Test DNS/VIP from Pod and external path |

### 13.9. Risky "Quick Fixes" to Avoid

Avoid:

- Repeatedly deleting and recreating LoadBalancer Services hoping the controller "rolls a lucky IP."
- Disabling kube-proxy or flushing all iptables/nftables/conntrack rules without proving a dataplane bug.
- Exposing NodePorts/firewalls directly to the Internet to bypass an unprovisioned LB.
- Removing `externalTrafficPolicy: Local` without checking source IP preservation requirements.
- Copying `loadBalancerClass`/annotations from an unsupported cloud provider.
- Attaching a public IP to an internal LB without security approval.
- Force-deleting finalizers/Services while the cloud controller is cleaning up without checking dependent resources.
- Using personal admin or cloud tokens to alter controller IAM outside proper workflows.

These actions can **disrupt multiple services or create network vulnerabilities**. When internal Services work while the LB stays pending, escalating to the team managing LB integration is far safer.

## 14. Production Runbook for Deploying a LoadBalancer Service

### 14.1. Step 0 — Choose the Right Exposure Model

Before applying a `type: LoadBalancer` Service, answer:

1. Is this HTTP/HTTPS, TCP stream, UDP, gRPC, or another workload?
2. Does each Service need its own LB, or should a shared Ingress/Gateway route them?
3. Is the endpoint internal-corporate only or Internet-facing?
4. Are L7 WAF, mTLS, JWT/auth, path routing, canary, or rate limiting required?
5. Must client source IP be preserved to Pods for logging/compliance?
6. Are static IPs, private links, multi-zone, or dual-stack required?
7. Which LB controller is managed and funded by the organization?

For example, for 50 HTTP microservices under one domain, provisioning **50 separate external L4 LBs** inflates cost and public entrypoints; a shared Ingress/Gateway (backed by an LB frontend) is often cleaner. Conversely, raw TCP/UDP protocols or strict isolation needs may justify dedicated LBs.

### 14.2. Step 1 — Verify Platform Readiness

| Prerequisite | Evidence |
|---|---|
| LB controller/CCM exists for this Service | Platform docs, controller status, supported class |
| Controller has proper IAM/permissions | Cloud API audit/permissions, no `AccessDenied` |
| Right subnet/address pool | Network topology and available pool capacity |
| Proper public/private routing | VPC/VNet/VLAN/BGP design, client reachability |
| Firewalls/security groups and source CIDRs | Approved rules, tested allowed/blocked sources |
| NodePort vs. direct-to-Pod chosen | LB target type, CNI, Pod routing, `allocateLoadBalancerNodePorts` |
| IP reservation / DNS prepared | Reserved address if needed, DNS zone/TTL |
| Observability and cleanup owner | Metrics, logs, cost tags, lifecycle/finalizers |

If platform prerequisites are missing, **stop before applying to production**—do not guess random annotations until the controller "starts working."

### 14.3. Step 2 — Verify the Internal Workload

Before adding a public entry point:

- Does the Deployment/StatefulSet have enough Ready replicas and resources?
- Does the backend process listen on `targetPort` with the right protocol?
- Is readiness meaningful for business availability?
- Do EndpointSlices match the selector and contain Ready backends?
- Can in-cluster clients call the ClusterIP Service successfully?
- Are NetworkPolicies, Pod routing, storage dependencies, and Node placement stable?
- Does the app handle SIGTERM, connection draining, and retries/idempotency?

If backends are unstable, creating a public LB simply **exposes a broken application publicly**.

### 14.4. Step 3 — Review Manifest and Permissions

Example **read-only preflight checks**:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment <BACKEND_DEPLOYMENT> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME>
```

If the Service does not exist yet, `get` returns `NotFound`; that is preflight data, not an excuse to skip review.

With an approved manifest:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-loadbalancer.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-loadbalancer.yaml
```

On real Services, YAML/annotations may contain internal metadata or mistakenly embedded Secrets; never paste raw outputs into public tickets without redaction. Dry-run **does not provision** an LB.

### 14.5. Step 4 — Controlled Apply

After change approval, apply to the exact namespace and context:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply -f approved-loadbalancer.yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get svc <SERVICE_NAME> -w
```

Stop watching with `Ctrl+C`. Provisioning takes time depending on the provider; **never set an arbitrarily short deadline and repeatedly delete/recreate**. When `<pending>` exceeds your organization's provisioning SLO, inspect controller logs, Events, and cloud APIs rather than just waiting.

### 14.6. Step 5 — Test External Path Before DNS Cutover

Once ingress is ready:

1. Verify the IP/hostname matches the approved public/private type.
2. Verify LB listeners and healthy target groups.
3. From a client on an **authorized network**, test TCP/TLS/HTTP with the right Host/SNI.
4. Verify a client from an **unauthorized source** is actually blocked per policy.
5. Verify full endpoint responses from the backend app, not just TCP SYN success.
6. Test failover while draining one backend **only in approved staging/canary**.
7. Monitor latency, error rates, traffic distribution, source IP, and resource usage.

Never cut over public DNS before ingress meets SLOs unless your plan includes an approved brownout/rollback strategy.

### 14.7. Step 6 — DNS and TLS

If public DNS is managed by ExternalDNS or IaC:

- Ensure records point to the exact provisioned ingress.
- Check TTL, record ownership, and static IP/hostname lifecycle.
- Separate public DNS zones from private split-horizon DNS.
- Verify certificate SANs/chain and TLS termination location.
- Monitor certificate expiration and rotation.
- Verify Host header/SNI from real clients and LB backend protocol.

When migrating DNS from an old LB to a new LB, keep the old LB running long enough to cover DNS TTL/caching and connection draining. Never delete old resources the instant a new DNS record is applied.

### 14.8. Step 7 — Observability and Cost Governance

An LB incurs hourly, data-transfer, or configuration charges on top of Node and Pod costs.

Key metrics to monitor:

- LB provision/deprovision failures and Pending duration.
- Ingress IP/hostname, controller reconcile errors, and quota usage.
- Frontend new/active connections, traffic bytes/packets, resets, and drops.
- LB healthy/unhealthy target counts and health check failures.
- HTTP status codes (if L7 LB) or application error rates (if L4).
- Backend latency, Pod readiness/rollouts, and Node pressure.
- Firewall-denied traffic and WAF/DDoS alerts if applicable.
- LB costs, VIP/NodePort/listener/target counts, and orphaned unowned IPs.

Choose metrics **actually emitted by your provider/dataplane**; Kubernetes does not standardize identical LB metric names across providers.

### 14.9. Step 8 — Rollback and Cleanup

If a newly provisioned LB fails traffic checks:

- Halt DNS/canary shifts or revert DNS per plan.
- Fix listeners, targets, security groups, or backends once root cause is confirmed.
- Revert to a compatible Service manifest revision.
- Keep the old LB alive through draining and DNS TTL windows.
- Verify IP reservations and provider resources clean up properly.

**Rolling back Service YAML does not always roll back all external LB/firewall/DNS state.** Coordinate with infrastructure IaC/runbooks and owners of cost, IPs, domains, and TLS.

Never delete a live production LoadBalancer Service solely to force controller recreation unless downtime/IP changes are accounted for with an approved recovery plan.

## 15. Operational Case Studies

### 15.1. Scenario A — kind Has a LoadBalancer Service Stuck Pending

A team uses kind:

```text
kubectl get svc
demo-loadbalancer  LoadBalancer  10.96.12.30  <pending>  80:31080/TCP

Deployment: 2/2 Ready
EndpointSlice: two Ready Pods
In-cluster client: wget http://demo-loadbalancer/ -> succeeds
```

**Explanation:** The API server created the Service and the internal dataplane forwards to Pods, yet no LB controller has provisioned an external ingress. In kind without an installed provider, `<pending>` is normal.

**Do not:** restart CoreDNS, delete kube-proxy, mass-delete Pods, or open NodePort to the Internet as an LB "workaround" without security review.

**Right action:** if merely studying Services, stop at this observation; if a real external LB is required in a lab, deploy an approved controller/provider on an isolated cluster with verified IP pools and routes.

### 15.2. Scenario B — Cloud Controller Hits IAM AccessDenied

A valid Service:

```yaml
spec:
  type: LoadBalancer
  ports:
    - port: 443
      targetPort: 8443
```

stays `EXTERNAL-IP <pending>`, and controller logs report failure creating target groups or listeners.

Check:

- The controller's IAM identity, not the application's identity.
- Exact cloud API permissions, resource scopes, and conditions.
- LB, listener, subnet, security group quotas, and IAM or org policies.
- Whether the controller watches the right class/namespace and holds required Kubernetes API permissions.

**Mistake:** granting `cluster-admin` to the app deployer. Kubernetes admin rights do not grant cloud API permissions to the controller, and excess privileges violate least privilege.

### 15.3. Scenario C — LB Address Exists, Yet Only Reachable via VPN

The Service gets an ingress IP, yet an off-network laptop cannot open it while a client inside the VPC or over VPN succeeds.

Likely reasons:

- LB is **internal/private** per annotations, class, or provider scheme.
- The address has no Internet route.
- Firewalls allow only internal sources.

Do not touch kube-proxy when the internal path works. If the endpoint must become public, change the **exposure design and security policy**, rather than simply "adding a public DNS record pointing to a private IP."

### 15.4. Scenario D — externalTrafficPolicy Local, Only Some Nodes Have Backends

A LoadBalancer targets three Nodes A/B/C. The Service uses:

```yaml
spec:
  externalTrafficPolicy: Local
```

The Deployment has Pods only on A and B. Due to a misconfigured health check, the LB still considers C healthy and sends requests to C.

Result: partial traffic failures despite two Ready Pods.

**Fix by root cause:** inspect `healthCheckNodePort`/target health, how the LB probes local backends, Pod placement, and SLOs. Fix the health check, adjust/increase replicas, or consider `Cluster` if source IP rules permit. Do not expect local backends to appear on C automatically.

### 15.5. Scenario E — Source IP for Auditing Is Wrong

An API logs client IPs from backend sockets, yet after switching to a LoadBalancer Service, it logs proxy IPs instead of client IPs.

Check:

1. Is the LB L4 passthrough or L7 termination/proxy?
2. Does the LB perform SNAT?
3. Does NodePort/Service forwarding masquerade?
4. Is `externalTrafficPolicy: Local` usable, and are health checks/placement configured?
5. If using `X-Forwarded-For` or PROXY protocol, are **trusted proxies** and backend parsing configured accurately?

**Never trust raw `X-Forwarded-For` headers directly from clients** for audit logs or rate limiting if callers can forge that header.

### 15.6. Scenario F — HTTP 503 via LoadBalancer, and ClusterIP Also Returns 503

LB targets are healthy and public DNS is accurate, yet the app returns 503. Calling ClusterIP from a client Pod also returns 503.

This points to **the application or its dependencies**, not necessarily the LB. Check:

- EndpointSlice conditions and Pod readiness.
- App logs and database/queue/cache health.
- Timeouts, circuit breakers, and resource pressure.
- Target port and TLS mode.

Do not change `loadBalancerClass` when every path to the app returns identical application errors.

### 15.7. Scenario G — 443/TCP Connects to LB, Yet TLS SNI Fails

The LB frontend accepts TCP 443, yet HTTPS clients report certificate name mismatch.

Determine where TLS terminates. If at the LB, inspect the listener's certificate and domain/SANs; if passthrough, inspect certificates/keys on the backend Pod or Gateway. If external DNS points to another LB, inspect DNS caching, host, and SNI.

**TCP connect success does not prove HTTPS requests are valid.**

### 15.8. Scenario H — No Public IP Due to Wrong loadBalancerClass

The cluster runs a default LB controller, yet a new Service specifies:

```yaml
spec:
  type: LoadBalancer
  loadBalancerClass: example.com/lb-that-does-not-exist
```

The default controller skips Services with this class, and no other controller claims it. The Service stays Pending even while hundreds of other Services receive IPs normally.

**Investigation:** ask the platform team which classes are supported and check controller config and class lifecycle. Avoid repeatedly patching classes on live Services due to update constraints.

### 15.9. Scenario I — allocateLoadBalancerNodePorts false with Node-Targeted Backends

A team sets `allocateLoadBalancerNodePorts: false` to "save ports," yet their LB controller expects `NodeIP:nodePort` targets.

This leads to provisioning or traffic failures due to missing NodePorts, even though the Service YAML is valid.

**Takeaway:** Use this flag only when the controller **genuinely supports a NodePort-free architecture**. Never copy direct-to-Pod provider settings onto a Node-targeted architecture without changing backend mode and routing.

### 15.10. Scenario J — IP Changes After GitOps Recreates the Service

A new chart/manifest deletes and recreates the LB Service. The new ingress address differs from the old one, DNS hasn't propagated yet, and partners still allowlist the old IP.

Ensure you:

- Check whether the change truly required recreating the Service.
- Verify static IP or address reservation support.
- Plan DNS/public IP lifecycle, TTLs, and cutover steps.
- Document partner IP allowlist dependencies.
- If an IP change is unavoidable, execute advance notice, overlap, and failback plans.

**Never treat an LB IP as permanent just because the Service name did not change.**

### 15.11. Scenario K — LoadBalancer Service Deleted, Yet Cloud LB Remains

The Service is gone from the Kubernetes API, yet the cloud console still shows a billed LB.

Possible causes:

- Controller cleanup failed or lacked IAM permissions.
- Finalizers were bypassed or resources were created manually outside the controller.
- External DNS, static IPs, or target groups have separate owners.
- Controller reconciliation and cloud deletion take time.

Inspect audit logs, provider resource tags/owner references, controller logs, and billing. Never randomly delete an LB merely because its name looks similar if it might serve another workload.

### 15.12. Scenario L — Dual-Stack Behaves Unexpectedly

A Service has `ipFamilyPolicy: PreferDualStack` on a dual-stack cluster, yet the external LB provisions only IPv4. IPv6 clients fail when connecting via a hostname that still has an old AAAA record.

Cross-check:

- Service IP families and actually provisioned ingress addresses.
- Whether the LB controller supports public IPv6.
- Where DNS A and AAAA records currently point.
- Firewalls, LB listeners, and IPv6 routing.
- Backend network and EndpointSlice `addressType`.

Do not assume a Service's dual-stack config **forces every provider to create both public IPv4 and public IPv6 addresses**.

## 16. Common Pitfalls to Avoid

**Wrong:** "`type: LoadBalancer` automatically creates a public IP on every Kubernetes cluster."  
**Right:** it requires LB integration/controllers and supporting networking; local kind clusters can stay Pending.

**Wrong:** "Having an `EXTERNAL-IP` means anyone on the Internet can access it."  
**Right:** the LB may be internal, blocked by firewalls, or unroutable from the client.

**Wrong:** "LoadBalancer and kube-proxy are the same component."  
**Right:** the LB controller provisions infrastructure ingress; kube-proxy or a replacement handles Service forwarding where topology requires.

**Wrong:** "No kube-proxy DaemonSet means LoadBalancer cannot run."  
**Right:** eBPF replacements or direct-to-Pod dataplanes may be active; verify the actual architecture.

**Wrong:** "If the Service has a ClusterIP and NodePort, the LB is definitely created."  
**Right:** NodePort and ClusterIP can exist while `status.loadBalancer.ingress` is still empty.

**Wrong:** "Seeing an IP in `status.loadBalancer.ingress` means the app is Ready."  
**Right:** you must check EndpointSlices, Pod readiness, target health, and real requests.

**Wrong:** "Every LB Service requires NodePorts."  
**Right:** many architectures use NodePorts, while some providers support direct-to-Pod or equivalent modes.

**Wrong:** "`allocateLoadBalancerNodePorts: false` automatically enables direct-to-Pod."  
**Right:** it only disables NodePort allocation; the LB implementation must still support direct routing.

**Wrong:** "Any `loadBalancerClass` is handled by the cluster."  
**Right:** a registered controller managing that class is required; an unknown class stays Pending.

**Wrong:** "Setting `loadBalancerIP` is the portable standard across all clouds for static IPs."  
**Right:** it is deprecated and inconsistently implemented; use your provider's IP reservation mechanism.

**Wrong:** "`externalTrafficPolicy: Local` makes Kubernetes auto-schedule Pods onto receiving Nodes."  
**Right:** it only filters endpoint selection; scheduling remains independent.

**Wrong:** "`externalTrafficPolicy: Local` always preserves real client IP even behind an L7 proxy."  
**Right:** if an upstream LB performs SNAT/proxying, backends still see the LB's IP.

**Wrong:** "LB health check OK means all business requests succeed."  
**Right:** health checks may test only a Node/port/simple path while the app itself fails.

**Wrong:** "Public DNS appears automatically once the Service gets an EXTERNAL-IP."  
**Right:** a DNS controller, IaC, or separate DNS administration is normally required.

**Wrong:** "Port-forward succeeding proves the public LB and Service VIP work."  
**Right:** port-forward uses a separate tunnel bypassing the LB and Service dataplane.

**Wrong:** "A LoadBalancer Service terminates HTTPS and routes Host/paths like Ingress."  
**Right:** TLS/L7 capabilities depend on LB controller/provider; Service type alone does not provide them.

**Wrong:** "If LoadBalancer is Pending, rebooting all Nodes is the first step."  
**Right:** check controller, class, IAM, networking, and quotas before touching the dataplane.

**Wrong:** "Deleting a Service immediately cleans up all cloud resources, IPs, and DNS."  
**Right:** cleanup can be asynchronous or fail, and DNS/IP resources may have separate owners.

**Wrong:** "NetworkPolicy replaces LB firewalls."  
**Right:** they operate at different boundaries; inspect both the network path and the application.

## 17. Questions and Practice Exercises

### 17.1. Foundational Questions

1. Why is a `ClusterIP` Service normally unreachable directly from the Internet?
2. What controller or integration does `type: LoadBalancer` require to obtain an ingress address?
3. How do a Kubernetes Service object and a cloud provider's LB resource differ?
4. What does `status.loadBalancer.ingress` indicate, and why don't you normally set it in an apply manifest?
5. Is `EXTERNAL-IP <pending>` always a kube-proxy failure?
6. Where do ClusterIP, NodePort, Pod IP, and LoadBalancer ingress IP sit in the architecture?
7. Why does having a NodePort not mean an external load balancer exists?
8. When might a LoadBalancer not need a NodePort?
9. What is `loadBalancerClass` used for, and what happens if no controller handles that class?
10. Why should `spec.loadBalancerIP` not be treated as a portable static IP solution?
11. Does CoreDNS automatically create public DNS records pointing to the LB?
12. Is a LoadBalancer always Internet-facing?
13. How do an L4 LoadBalancer and an HTTP Ingress/Gateway differ?
14. For a TLS application, which components can terminate TLS in different architectures?
15. Why can an LB with an assigned IP still have zero Ready backends?
16. Why does a passing external LB health check not prove business logic succeeds?
17. Does `externalTrafficPolicy: Local` automatically schedule Pods onto every Node?
18. Why can a client using a single gRPC channel send all traffic to one backend?
19. Which layers can perform SNAT so backends fail to see the original client IP?
20. Why can IP/DNS resources or cloud billing remain after deleting a Service?

### 17.2. Traffic Path Drawing Exercise

Assume:

```text
Internet Client: 198.51.100.10
LoadBalancer:    203.0.113.25:80
Node A:          10.0.1.5:31234
Node B:          10.0.1.6:31234
Pod X:           10.244.1.11:8080
Pod Y:           10.244.2.22:8080
Service:         catalog-public, port 80, targetPort 8080
```

Addresses are examples only. Draw two diagrams:

**Diagram A:** LB picks Node A, Service dataplane on Node A picks Pod Y (on another Node), with `externalTrafficPolicy: Cluster` and other conditions met.

**Diagram B:** LB picks Node B, yet Node B has no local Pod, while the Service uses `externalTrafficPolicy: Local`.

Explain which case can fail, which source IP the backend may see, and what the LB health check must evaluate.

### 17.3. Pending Reasoning Exercise

Given:

```text
Deployment/backend     Ready: 3/3
EndpointSlice/backend  Ready endpoints: 3
Service type: LoadBalancer
Service ClusterIP: 10.96.40.50
Service EXTERNAL-IP: <pending>
Pod client GET http://backend/ -> HTTP 200
```

Answer:

- Can you conclude backend apps are dead?
- Can you conclude internal Kubernetes Service VIP routing is broken?
- Which external components are missing or unfulfilled?
- How should you inspect controller, class, IAM, subnets, quotas, and Events?
- Should you create a new Pod or restart the Deployment to "make EXTERNAL-IP appear"?

**Guided answer:** Backends and internal Service routing are working; there is no evidence the LB provider has provisioned ingress. Investigate LB integration and provisioning.

### 17.4. Distinguishing NodePort and ClusterIP Exercise

A Service has:

```yaml
spec:
  type: LoadBalancer
  clusterIP: 10.96.40.50
  ports:
    - port: 80
      targetPort: 8080
      nodePort: 31234
```

Answer:

1. Which address/port do in-cluster clients call?
2. Which address/port does a Node-targeted external LB normally call?
3. Which port do backend Pods listen on?
4. If Node IPs are private inside a Docker network, can another laptop necessarily reach the NodePort?
5. If the controller supports direct-to-Pod, must NodePort stay in the data path?

### 17.5. loadBalancerClass Exercise

A cluster has two LB classes:

```text
example.com/private
example.com/public
```

These are **dummy names** for practicing logic. Define selection criteria and answer:

- If a Service omits `loadBalancerClass`, which controller can claim it?
- If a nonexistent class is specified, what is the typical symptom?
- Why verify class support **before creating a production Service**?
- Why avoid toggling class back and forth as ad-hoc debugging?

### 17.6. allocateLoadBalancerNodePorts Exercise

A Service currently uses NodePort targets. An operator changes:

```yaml
spec:
  allocateLoadBalancerNodePorts: false
```

Analyze:

1. Does this automatically switch the provider's target mode to Pod IP?
2. Are previously allocated NodePorts always freed automatically?
3. What CNI/LB controller prerequisites are needed for direct-to-Pod?
4. Why can this change drop traffic if the provider still requires NodePorts?

### 17.7. Source IP and Traffic Policy Exercise

An app must log customer IPs for fraud detection. After adopting a LoadBalancer Service, Pods see only Node IPs.

Analyze:

- What is the current `externalTrafficPolicy`?
- Does the LB proxy or SNAT?
- If testing `Local` in staging, what must change in LB health checks?
- Are PROXY protocol or forwarded headers from trusted proxies needed?
- Why must client-supplied `X-Forwarded-For` never be trusted blindly?

### 17.8. DNS and TLS Exercise

Domain `api.shop.example` points to a new LB's IP. TCP port 443 connects, yet clients report certificate mismatch.

Distinguish:

1. Which address is DNS returning?
2. Is the LB terminating TLS or passing it through?
3. If terminating at the LB, does the certificate have a SAN matching the hostname?
4. If passthrough, do the backend/Gateway have the right certificate and SNI?
5. Does `Service port: 443` automatically provision a certificate?

### 17.9. Bare-Metal Exercise

A company runs a bare-metal cluster without cloud integration. They want `type: LoadBalancer` to allocate internal VIPs from a range routed by their corporate network.

List requirements for:

- Who manages the address pool and prevents IP collisions?
- L2 (ARP/NDP) or BGP advertising the VIP? Who manages routers?
- Can MetalLB or another approved LB controller be used?
- If source IP preservation is needed, what topology/traffic policy applies?
- When a Node/router fails over, is the VIP re-advertised?
- How are cleanup and orphaned IPs detected?

**This exercise does not require running commands to install MetalLB or configure BGP directly**; the goal is designing accurate integration requirements.

### 17.10. Source Range Exercise

A Service has:

```yaml
spec:
  type: LoadBalancer
  loadBalancerSourceRanges:
    - 198.51.100.0/24
```

Explain:

- Which traffic sources does this field aim to restrict?
- Why verify whether the provider enforces it?
- What additional controls are needed for NodePort, firewalls, NetworkPolicy, and the app?
- If the LB acts as an L7 proxy, will backends necessarily see the original source IP?

### 17.11. Readiness and Health Check Exercise

A Deployment has two Pods; one Pod becomes NotReady due to a database failure, while the LB's Node health check still passes.

- Which EndpointSlice condition reflects this?
- Why can LB target health and Pod readiness diverge?
- Can new requests still reach the old backend during convergence?
- How should graceful shutdown, retries, and readiness be designed?
- Why can overly sensitive liveness probes make things worse?

### 17.12. Cost and Exposure Scope Exercise

A team proposes 40 public LoadBalancer Services, one per HTTP endpoint of the same application. Compare:

- One dedicated LB per Service.
- One Ingress/Gateway controller behind a shared LB frontend routing HTTP by host/path.

Criteria: public IP count, isolation, WAF/auth/TLS, cost, team ownership, blast radius, and observability. No single answer fits all; the choice must meet **security and operational requirements**, not merely minimize YAML objects.

### 17.13. Rollout Plan Exercise

You are migrating a public API from LB v1 to LB v2:

```text
LB v1: old IP actively serving requests
LB v2: new IP, verified in staging
Public DNS: 300-second TTL
Partners: allowlisting v1 IP
```

Propose step by step:

1. Ensure v2 has healthy backends and valid TLS.
2. Update partner IP allowlists prior to cutover.
3. Update DNS A/AAAA and account for caching/TTL.
4. Keep v1 serving during the transition window and connection draining.
5. Monitor errors, traffic ratios, and health across both LBs.
6. Delete v1 only after proving consumers have migrated.

Explain why running `kubectl delete svc v1` immediately after updating DNS can cause an outage.

### 17.14. kind Lab Follow-Up Exercise

After completing Section 12, record:

1. Do the two Services have identical or different ClusterIPs?
2. Did the LoadBalancer Service receive an allocated `nodePort`?
3. Does it have `status.loadBalancer.ingress`, or is it Pending?
4. Which backend Pods do EndpointSlices of both Services point to?
5. What did DNS queries for `demo-internal` and `demo-loadbalancer` return from the client Pod?
6. Why can you reach the LoadBalancer Service **inside the cluster** even when external ingress is absent?
7. Why does `port-forward` to the Deployment not test the external LB path?
8. If a lab cluster later gets a controller and ingress IP, how will you verify routes, firewalls, and TLS before running `curl`?
9. During cleanup, why verify the Service is not sharing someone else's LB or IP?

### 17.15. Observation-to-Cause Matching Exercise

Given three cases:

| Case | In-Cluster DNS | Calling ClusterIP | External Ingress | Calling LB Externally |
|---|---|---|---|---|
| A | OK | OK | Pending | No entry point |
| B | OK | OK | Private IP | Times out from Internet, OK over VPN |
| C | OK | Failed | Public IP | HTTP timeout |

Identify the priority investigation layer for each:

- A: provisioning controller/class/IAM/network allocation.
- B: private scheme/routing/firewall/DNS exposure expectations.
- C: EndpointSlice/Service dataplane/NetworkPolicy/app, plus LB targets.

Explain why **the same symptom—"customers cannot connect"—can stem from three completely different root causes**.

### 17.16. Security Review Exercise

A new LoadBalancer Service has:

```yaml
spec:
  type: LoadBalancer
  ports:
    - port: 80
      targetPort: 8080
```

A team wants to expose an API handling customer data. List at least 10 review questions covering public/private exposure, TLS, authentication, firewalls, source ranges, DDoS/WAF, NetworkPolicy, logging, PII, rate limiting, ownership, secret handling, audit, backup/rollout, and cost.

**Never treat the existence of a Service API object as proof that exposing it to the Internet is safe.**

## 18. Summary

A **`type: LoadBalancer` Service** expresses an API desire for a load-balanced network entry point. It **is not a load balancer generated magically out of YAML**. Realizing that desire requires a **cloud-controller-manager, load balancer controller, or bare-metal/on-prem equivalent**, along with appropriate permissions, subnets/address pools, routes, firewalls, health checks, and dataplane support.

In one common architecture, clients connect to the **LB's IP/hostname**, the LB forwards to a **NodePort**, and kube-proxy/dataplane routes onward to backend Pods. In other architectures, the LB routes **directly to Pod IPs** or uses a native dataplane. **Do not assume every LB uses NodePorts**, and never treat `allocateLoadBalancerNodePorts: false` as a switch that creates direct-to-Pod routing by itself.

In Kubernetes, `Service.spec` declares desired state, while `status.loadBalancer.ingress` reports the ingress address published by the controller. When `EXTERNAL-IP <pending>` appears, inspect the **LB controller, class, IAM/quotas, address pools, and networking** first. ClusterIP and EndpointSlices can function normally even while external infrastructure has not finished provisioning.

Fields like `externalTrafficPolicy`, `healthCheckNodePort`, `loadBalancerClass`, `loadBalancerSourceRanges`, IP families, and provider annotations meaningfully govern backend selection, source IP preservation, health checks, and exposure. Public DNS, TLS termination, Ingress/Gateway, firewalls, NetworkPolicy, and application readiness **are separate responsibilities requiring coordination**—never guaranteed simply because a Service has an IP.

For safe deployment and troubleshooting, verify in order: **API/selector → EndpointSlice/readiness → ClusterIP/dataplane → LB provisioning/target health → routes/firewalls/DNS/TLS → real requests**. Maintain runbooks for permissions, costs, IP/DNS lifecycle, canarying, rollback, and cleanup. Understanding the boundary between Kubernetes Services and external load balancers lets you expose, monitor, and troubleshoot services under the **desired state principle**, with evidence, minimal disruption, and controlled risk.
