# Role of `kube-proxy` or Alternative Dataplanes in Service Forwarding

## Lesson Objectives

When a Pod calls `http://orders-api:8080` in Kubernetes, `orders-api` is typically resolved by DNS to a **Service ClusterIP**. Yet that address does not necessarily sit on a physical network card, and no HTTP process named `Service` is listening to forward requests itself. What turns a connection to a Service address into a connection to a ready **backend Pod**?

In many clusters, that is the role of **`kube-proxy`**, a component that watches Services and EndpointSlices and configures the Node's dataplane. In other clusters, **an alternative dataplane** (such as an eBPF-based system) performs the equivalent function without running `kube-proxy` or relying on the same iptables/IPVS/nftables rule sets.

This lesson focuses on the **actual packet path and each component's responsibility**, rather than treating a Service as "a mysterious load balancer."

After this lesson, you can:

1. Describe the differences between a **Service API object**, **Service VIP/ClusterIP**, **EndpointSlice**, **`kube-proxy`**, and **Pod IP**.
2. Diagram and explain the `client Pod → DNS → ClusterIP:port → backend Pod IP:targetPort` path.
3. Understand that `kube-proxy` normally **programs rules in the kernel** for forwarding; it does not necessarily handle every packet in userspace.
4. Distinguish common dataplane mechanisms: **iptables**, **IPVS**, **nftables**, and **eBPF-based replacements**, along with comparison caveats.
5. Explain **DNAT**, **SNAT/masquerade** cases, **conntrack**, stability of an established TCP connection, and connection distribution across backends.
6. Compare how `ClusterIP`, `NodePort`, `LoadBalancer`, `ExternalName`, and **headless** Services participate in the dataplane.
7. Understand how readiness, EndpointSlice conditions, `externalTrafficPolicy`, `internalTrafficPolicy`, and session affinity affect backend selection.
8. Separate the responsibilities of **CNI/Pod networking**, **CoreDNS**, **Ingress/Gateway**, **cloud load balancers**, **`kube-proxy`**, and NetworkPolicy.
9. Diagnose Service failures layer by layer without confusing DNS, app readiness, selectors, network policies, or dataplane issues.
10. Practice on **kind** with two backends: create Services, inspect EndpointSlices, call via DNS name and ClusterIP, alter a selector to observe missing backends, recover, and clean up safely.

**Module context:** This lesson belongs to the *Cluster Networking* chapter of the Kubernetes orchestration module covering Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. Examples emphasize **desired state**: API objects declare what should be achieved, while controllers and Node dataplanes continuously reconcile to realize it.

**Scope limits:** This lesson does not ask you to swap a running cluster's dataplane, disable `kube-proxy`, edit iptables, or install eBPF plugins. Those actions can break all Service traffic. The lab uses only dedicated resources inside a `kind` cluster you own.

## 1. Why Does a Service Need a Forwarding Mechanism?

Consider a Deployment with three Pods:

```text
Service orders-api
  DNS: orders-api.shop.svc.cluster.local
  ClusterIP: 10.96.45.20 (example)
  port: 8080

Pod orders-abc    IP: 10.244.1.17:8080
Pod orders-def    IP: 10.244.2.31:8080
Pod orders-ghi    IP: 10.244.3.25:8080
```

Pod IPs can change when replicas are replaced or rescheduled. Meanwhile, clients want to call **one stable address**. A Service provides that logical interface.

However, ClusterIP `10.96.45.20` is only a virtual address within the cluster's Service network range. When a Pod sends a TCP SYN to `10.96.45.20:8080`, the networking layer must:

- Recognize the destination as a cluster-managed Service.
- Know which eligible backends the Service currently has.
- Select a backend per dataplane mechanisms/configuration.
- Forward packets to the backend Pod IP and target port.
- Ensure return flows are handled consistently so the client sees a coherent connection.
- Adapt when new Pods become Ready, old Pods turn NotReady, or EndpointSlices change.

**The Service API does not forward packets by itself.** The Service-implementing component and kernel/network dataplane must work together.

### 1.1. Separate Three Concepts: Identity, Discovery, Forwarding

| Layer | Typical Components | Question Answered |
|---|---|---|
| Logical identity | Service object, namespace, ports | "What is this application's Service name?" |
| Discovery | CoreDNS, Service/EndpointSlice | "What address does `orders-api` resolve to?" |
| Forwarding | `kube-proxy` or alternative dataplane, kernel, CNI | "Which backend receives packets sent to the Service address?" |

CoreDNS is not a TCP proxy for normal Services. `kube-proxy` is also **not a DNS server** resolving `orders-api` for clients. These two stages sit sequentially yet can fail independently.

### 1.2. Example with a Known IP Address

Suppose a Pod calls `10.96.45.20:8080` directly and the app responds. That proves the Service dataplane path works **even if DNS queries are broken**. Conversely, DNS returning the right ClusterIP does not prove the Service has endpoints, the app is Ready, or packets can reach backends.

Therefore, an effective diagnostic step is **separating the DNS problem from the Service VIP problem** before guessing at faults.

## 2. Kubernetes Objects Participating in the Path

### 2.1. Service: Interface and Access Policies

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

The API server assigns the Service a `spec.clusterIP` (except types/configs without ClusterIP) and stores fields like selector, ports, protocol, `sessionAffinity`, and traffic policies.

Read carefully:

- `metadata.name` plus namespace forms the Service DNS name.
- `spec.selector` selects backend Pods by labels when the Service has a selector.
- `ports[].port` is the port clients call on the Service.
- `ports[].targetPort` is the port on backends; it can be a number or a **container port name** like `http`.
- `protocol` is commonly TCP or UDP; some clusters/ecosystems also support SCTP when enabled.

**`port` and `targetPort` are not always identical.** The dataplane must forward to the exact destination port resolved via EndpointSlice.

### 2.2. Pod: The Actual Backend Handling Requests

A Pod has:

```yaml
metadata:
  labels:
    app: orders-api
spec:
  containers:
    - name: api
      image: example.invalid/orders:1.0
      ports:
        - name: http
          containerPort: 8080
```

This is an illustrative snippet with a placeholder image. Service config selects Pods by label, yet **labels do not prove a process opened the port**. Readiness probes signal to controllers whether the Pod is ready to serve.

### 2.3. EndpointSlice: Target Set and Endpoint Conditions

For a Service with a selector, a controller typically creates/updates **EndpointSlices** with backend addresses, ports, and conditions. Illustrative snippet:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-api-example
  namespace: shop
  labels:
    kubernetes.io/service-name: orders-api
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses: ["10.244.1.17"]
    conditions:
      ready: true
    targetRef:
      kind: Pod
      name: orders-abc
  - addresses: ["10.244.2.31"]
    conditions:
      ready: true
    targetRef:
      kind: Pod
      name: orders-def
```

**Do not manually apply this sample EndpointSlice for a Service that has a selector.** In practice, controller-created EndpointSlices include extra labels/metadata and update automatically. To change backends for a selector-based Service, update the workload/selector/Pod readiness instead of fighting the EndpointSlice controller.

EndpointSlices can describe `ready`, `serving`, and `terminating` conditions; how the dataplane selects endpoints depends on Service rules, endpoint state, and implementation. `ready=true` normally marks an endpoint eligible for traffic, subject to exceptions like `publishNotReadyAddresses` and terminating-endpoint handling.

### 2.4. `kube-proxy`: Implementing Services on the Node

In common architectures, **`kube-proxy`** watches Services and EndpointSlices via the Kubernetes API and **programs the Node's dataplane** to build Service forwarding paths.

`kube-proxy` typically runs as a DaemonSet on eligible Nodes. Depending on its mode, it configures kernel tables/rules/virtual services; **most data packets do not pass through the userspace `kube-proxy` process**. The process manages configuration, while the kernel handles packets per that configuration.

A cluster can replace `kube-proxy` with another dataplane. In that case, **not seeing a `kube-proxy` DaemonSet does not prove Services are broken**; check which implementation handles Service routing in that cluster.

### 2.5. CNI: Building Pod-to-Pod Connectivity

A **CNI plugin** in Kubernetes allocates/configures Pod networking per the cluster's networking ecosystem, such as Pod addresses, routes, interfaces, and underlying mechanisms.

`kube-proxy` or the Service dataplane requires working **Pod IP → Pod IP** connectivity so packets reaching a chosen backend arrive at the destination. However, **`kube-proxy` is not CNI**, and **CNI does not always replace `kube-proxy`**. Some CNI products also implement the Service dataplane, while others provide only Pod networking or NetworkPolicy and still rely on `kube-proxy`.

## 3. Basic Path: Client Calls ClusterIP

Consider a client Pod calling `http://orders-api.shop.svc.cluster.local:8080`.

```mermaid
flowchart LR
    C["Client Pod<br/>10.244.1.50"] -->|"1. DNS query"| DNS["CoreDNS"]
    DNS -->|"2. Service ClusterIP<br/>10.96.45.20"| C
    C -->|"3. TCP to 10.96.45.20:8080"| DP["Node Service dataplane<br/>kube-proxy rules or eBPF"]
    ES["EndpointSlice<br/>ready backend Pod IP:port"] -.->|"Watches and programs"| DP
    DP -->|"4. Select endpoint,<br/>forward packet"| B["Backend Pod<br/>10.244.2.31:8080"]
    B -->|"5. Response via network"| DP
    DP -->|"6. Connection restored<br/>per flow/NAT state"| C
```

**Note:** Arrows passing through the dataplane box represent a **logical model**. They do not mean packets always enter the `kube-proxy` process, or that return packets always traverse the exact same process. Different implementations may use NAT, direct routing, socket load balancing, DSR, or other processing paths.

### 3.1. Step 1 — DNS Resolves the Service Name

For a standard `ClusterIP` Service, cluster DNS typically returns ClusterIP addresses matching the Service's IP families:

```text
orders-api.shop.svc.cluster.local
    A    10.96.45.20   # illustrative only
```

Inside namespace `shop`, the client can use the short name `orders-api` via search domains in `/etc/resolv.conf`. Actual names and cluster domains can vary; **`cluster.local` is not mandatory in every cluster**.

At this stage, the DNS server **does not necessarily pick a backend Pod**. It provides the Service address. If the Service has a ClusterIP, subsequent packets are handled by the Service dataplane.

### 3.2. Step 2 — Packets Head to the VIP

The client opens a TCP connection from its source IP/port to `10.96.45.20:8080`. On the egress/ingress path hooked by the implementation, dataplane rules match the destination tuple to the Service and locate current backends.

A ClusterIP is normally not an IP bound directly onto a standard NIC like a host address; it is a virtual address recognized cluster-wide by the dataplane implementation.

### 3.3. Step 3 — Select a Backend

Suppose the EndpointSlice has two Ready endpoints:

```text
10.244.1.17:8080
10.244.2.31:8080
```

The dataplane picks one backend based on rules, mode, traffic policies, and implementation algorithms. For a given connection, the choice might be `10.244.2.31:8080`.

This is usually **flow/connection-level balancing**, not an HTTP reverse proxy inspecting URLs, cookies, headers, or request bodies. One HTTP keep-alive connection can send many requests to the **same backend**, even when the Service has multiple endpoints.

### 3.4. Step 4 — Connect to the Pod IP

The dataplane redirects/routes packets to the selected Pod IP. CNI and inter-node routing ensure the backend IP is reachable.

If the backend sits on another node, packets traverse the inter-node network. If both Pods sit on the same node, the path can remain completely local to the node. Node placement, overlay/underlay, VXLAN, BGP, routing, or eBPF depend on CNI/cluster design.

### 3.5. Step 5 — Response and Connection State

With common NAT mechanisms, the kernel uses **connection tracking (conntrack)** or equivalent flow state so return packets look consistent with the connection the client opened.

The client believes it is talking to the Service VIP, while the real endpoint is a Pod. Switching endpoints mid-stream for an established TCP connection breaks the connection; **EndpointSlice updates do not migrate an existing TCP session to a new Pod**.

## 4. What Does `kube-proxy` Do, and What Does It Not Do?

### 4.1. Service Control Loop on the Node

Normally, `kube-proxy`:

1. Connects to the API server with appropriate permissions.
2. Watches Services, EndpointSlices, and required state.
3. Computes desired Service forwarding rules on the Node.
4. Configures/updates the kernel dataplane according to the selected proxy mode.
5. Stays synchronized as Services are created/deleted, ports change, or backends become Ready/NotReady.

This is a **reconciliation loop** between the Kubernetes API and each Node's network configuration. Any lag creates a non-instantaneous convergence window.

### 4.2. `kube-proxy` Is Not an HTTP Proxy

Do not confuse `kube-proxy` with nginx/Envoy:

| Property | `kube-proxy` / Typical L4 Service Dataplane | HTTP Reverse Proxy / Ingress / Gateway |
|---|---|---|
| Inspects HTTP Host/path/headers to route | Not a default function | Can be supported depending on product |
| Forwards by Service IP, protocol, port | Yes | Can handle frontend/backend per design |
| Watches EndpointSlice/Service | Yes, or via integrated controller | Depends on implementation |
| Terminates TLS, handles cookies, HTTP auth | Not `kube-proxy`'s job | Can be supported |
| Typical processing level | L3/L4, kernel/flow | L4/L7 and typically dedicated proxy processes |

A Service can pass TCP to an HTTPS-enabled backend, yet **an L4 Service does not decrypt TLS** to read HTTP headers. If you need host/path routing, use Ingress/Gateway or a suitable proxy/application.

### 4.3. `kube-proxy` Does Not Replace Application Health Checks

`kube-proxy` does not perform `HTTP GET /health` against every backend itself to judge application health. It consumes Service/EndpointSlice data; Kubernetes readiness probes, Pod conditions, and related controllers supply the signals for which backends are eligible.

An application **returning 500 while its readiness remains true** can still be selected as an endpoint. That is a readiness/application design fault, not a `kube-proxy` bug.

### 4.4. `kube-proxy` Does Not Provide Every Networking Feature

`kube-proxy` does not by itself:

- Allocate Pod IPs or set up full Pod-to-Pod connectivity.
- Answer Service DNS records for clients.
- Enforce full NetworkPolicies if CNI lacks enforcement.
- Provision public cloud load balancers or public DNS names.
- Determine application ServiceAccounts/RBAC or user authentication.
- Ensure database replica sync, leader state, or application ability to process requests.

Therefore, when a Service fails, restarting `kube-proxy` should not be the default first step.

## 5. `iptables`, `IPVS`, and `nftables` Dataplanes

`kube-proxy` can program Linux networking using different modes depending on Kubernetes version, OS, and cluster configuration. Do not assume every cluster has identical rule chains or processing behavior.

### 5.1. `iptables` Mode

In **`iptables`** mode, `kube-proxy` watches Services/EndpointSlices and creates kernel netfilter rules to match Service traffic and redirect to endpoints.

Simplified model:

```text
Packet to ClusterIP:port
  -> Service branch rules
  -> pick an eligible endpoint
  -> DNAT to PodIP:targetPort
  -> route over Pod network
```

Common details:

- Rules are created and updated as Services/backends change.
- Actual packets are processed in the kernel per those rules; packets do not bounce through the `kube-proxy` process.
- TCP/UDP flows use appropriate NAT/conntrack mechanics.
- Internal chain names, rule generation, and backend selection details are implementation internals—**do not build operational tools hard-coded to them**.

Pros: relies on standard, widely used Linux mechanisms. Potential large-scale drawbacks can involve rule counts, sync time with many endpoints, and rule management overhead depending on design/version. Still, **you cannot conclude `iptables` mode is always slower than every other mode** without measuring specific workloads.

### 5.2. `IPVS` Mode

**IP Virtual Server (IPVS)** is a Linux kernel L4 load-balancing capability. In Kubernetes versions/configs supporting it, `kube-proxy` can use IPVS to represent **virtual services and real servers/backends**, paired with NodePort/masquerade and related mechanisms.

Model:

```text
Service VIP:port
  -> IPVS virtual service
      -> backend Pod A
      -> backend Pod B
      -> backend Pod C
```

Do not treat IPVS as a "completely rewritten `kube-proxy`": it still integrates with kernel routing/netfilter and must align with cluster CNI, protocols, and Service semantics.

**Support, recommendations, and lifecycle for IPVS mode can change across Kubernetes versions.** When working on real clusters, check version and vendor documentation; never switch proxy modes just because you heard IPVS is fast.

### 5.3. `nftables` Mode

**`nftables`** is the modern packet filtering/NAT infrastructure on Linux. Supported Kubernetes versions and environments can run `kube-proxy` in `nftables` mode, using a `kube-proxy`-managed ruleset instead of legacy `iptables` chain layouts.

Key points to understand:

- Logical purpose remains realizing Service VIP/port to eligible endpoints.
- Rule syntax and data structures **differ from `iptables`**; grepping for `KUBE-SVC-*` chains misses an active `nftables` dataplane.
- Behavior regarding localhost NodePort, firewalls, masquerading, conntrack, kernel requirements, and flags can differ across modes/versions.
- Never switch production from `iptables` to `nftables` without evaluating CNI, firewall, security policy compatibility, and testing traffic.

In short, **`kube-proxy` may still be running without using the `iptables` rules you are used to seeing**.

### 5.4. Conceptual Comparison Table

| Criterion | `iptables` | `IPVS` | `nftables` |
|---|---|---|---|
| Primary kernel tech | Netfilter iptables | IPVS virtual services, paired mechanisms | nftables/netfilter |
| What does `kube-proxy` do? | Create/update rules | Create/update virtual services and backends | Create/update nftables ruleset |
| Forward every packet in `kube-proxy` userspace? | **No**, mainly kernel | **No**, mainly kernel | **No**, mainly kernel |
| Observing config | Appropriate iptables/netfilter tools | Appropriate IPVS/netfilter tools | Appropriate nftables tools |
| Availability | Depends on cluster/version | Depends on cluster/version | Depends on cluster/version |
| What to verify | Service semantics, rule sync, NAT | Support lifecycle, algorithms, kernel/IPVS setup | Kernel/support, firewalls, mode-specific differences |

**There is no single best mode for every cluster.** Benchmarks require identical workloads, Service/EndpointSlice counts, kernel/CNI, and traffic profiles; in this lesson, prioritize understanding dataplane responsibilities.

### 5.5. Why Checking `iptables` Is Insufficient on Every Cluster

Suppose an engineer runs:

```text
iptables -t nat ...
```

and finds no Kubernetes rules. There are **at least three** possibilities:

1. The cluster uses another `kube-proxy` mode, such as `nftables`.
2. The cluster uses an alternative dataplane such as eBPF.
3. The engineer is inspecting the wrong Node, network namespace, lacks read permissions, or backends are not programmed as expected.

Do not jump to "the Service doesn't exist." First determine the cluster's **actual dataplane**, Service status, and EndpointSlices, then pick the right inspection tool.

Inspecting kernel rules, conntrack tables, or eBPF maps on a Node typically requires high system privileges and can expose operational data. Basic labs do not need this; in production, work through platform teams and approved runbooks.

## 6. DNAT, SNAT, Conntrack, and Connection Stability

### 6.1. DNAT: Rewriting Destination from Service VIP to Backend

**Destination NAT (DNAT)** rewrites destination fields so packets head to a backend Pod. Illustrating a TCP connection:

```text
Client initiates connection:
  src = 10.244.1.50:52314
  dst = 10.96.45.20:8080        (Service VIP)

After backend selection and DNAT (common model):
  src = 10.244.1.50:52314
  dst = 10.244.2.31:8080        (backend Pod)
```

Addresses/ports are examples only. In some alternative dataplanes, backend selection occurs at socket hooks or via other mechanisms rather than a literal netfilter DNAT step.

### 6.2. SNAT: When Is the Source Also Rewritten?

**Source NAT (SNAT)** alters source IP/port when needed for topology, policy, or implementation. For instance, external traffic entering via NodePort/LoadBalancer may be masqueraded so return paths stay symmetric; configurations also exist to preserve client source IP.

There is no universal rule that "every Service packet is SNATted." It depends on:

- Whether the client is inside or outside the cluster.
- `externalTrafficPolicy`/`internalTrafficPolicy`.
- `kube-proxy` mode or alternative dataplane.
- CNI, routes, masquerade policy, network topology, and source-IP preservation goals.
- Whether another proxy/LoadBalancer sits in front of the Service.

If backends see a Node or proxy IP instead of the real client IP, inspect the **entire forwarding chain**, not just Service fields.

### 6.3. Conntrack: Binding Outbound and Return Flows

In traditional NAT dataplanes, **connection tracking** remembers connection mappings. Within the same TCP session, subsequent and return packets are translated consistently with the chosen mapping.

Example:

```text
Flow 1: client:52314 -> Service:8080 -> backend Pod B
Flow 2: client:52315 -> Service:8080 -> backend Pod A

Flow 1 stays pinned to backend B until connection close/timeout per mechanism.
```

This explains why:

- Sending 100 HTTP requests over **one keep-alive connection** will not distribute them evenly across three Pods.
- Updating EndpointSlices does not move existing connections to another backend.
- A dead backend Pod can break old connections until the client reconnects/retries.
- Conntrack tables or equivalent flow tables can become bottlenecks under massive connection counts.

Do not assume every eBPF dataplane implements conntrack identically to netfilter. Some maintain their own **flow tables/maps**; connection lifecycle still requires monitoring.

### 6.4. Service "Load Balancing" Does Not Mean Even Per-Request Splitting

Actual distribution depends on algorithms, source IP/session affinity, new connection rate, HTTP keep-alive, persistent gRPC channels, endpoint locality, and plugin policies.

For example, a client opening a **single gRPC channel** to a Service VIP may talk mostly to one backend for a long time. If per-request balancing or L7 policies are required, evaluate an appropriate proxy/service mesh/client-side load balancing instead of expecting an L4 Service to parse individual RPCs.

### 6.5. When an Endpoint Transitions to NotReady

For a regular selector-based Service:

1. Readiness probe or Pod condition changes.
2. The EndpointSlice controller reflects the corresponding condition.
3. `kube-proxy` or dataplane watches the update.
4. **New** connections should stop being routed to the ineligible endpoint in normal cases per Service policy.

However:

- Updates are **asynchronous**.
- Existing connections may remain alive or drop depending on app/transport.
- If the Service uses `publishNotReadyAddresses` or special terminating-endpoint rules, endpoint publication/selection can differ from simple expectations.

Hence, readiness and graceful shutdown must be designed together. Readiness probes alone do not guarantee zero dropped requests in all scenarios.

## 7. How Does Each Service Type Use the Dataplane?

### 7.1. ClusterIP: Internal Service

```yaml
spec:
  type: ClusterIP
  selector:
    app: demo
  ports:
    - port: 8080
      targetPort: 8080
```

The Service normally gets a ClusterIP; in-cluster clients send to `VIP:port`. The dataplane determines endpoint selection and forwarding. **ClusterIP is not an address guaranteed to be directly reachable from the Internet.**

Clusters have different Service CIDRs and routing; never copy example VIPs as constants in application code.

### 7.2. NodePort: Node Address and Exposed Port

```yaml
spec:
  type: NodePort
  selector:
    app: demo
  ports:
    - port: 8080
      targetPort: 8080
      nodePort: 30080
```

Use this Service snippet only if the cluster permits `nodePort: 30080`. NodePort adds an entry point via **Node IP:nodePort**, and the dataplane forwards to eligible backends.

Caveats:

- Default NodePort range is commonly configured around **30000–32767**, though configurable, and `30080` may be taken or disallowed.
- Which Node IPs accept traffic depends on `nodePortAddresses`, firewalls, routing, `kube-proxy`/dataplane, and cluster policies.
- NodePort does not automatically set up public DNS, cloud firewalls, TLS termination, or Internet access.
- `externalTrafficPolicy` can restrict endpoint selection on the receiving Node.

Do not expose production NodePorts just to test a lesson; network exposure surfaces and org policies require review.

### 7.3. LoadBalancer: Adding an External Balancing Layer

```yaml
spec:
  type: LoadBalancer
  selector:
    app: demo
  ports:
    - port: 443
      targetPort: 8443
```

In many environments, a `LoadBalancer` Service triggers a controller/cloud provider or on-prem LB system to provision an **external traffic entry point**, forwarding traffic into the cluster via NodePort, direct-to-Pod, or another provider mechanism.

**The Node Service dataplane and external load balancer are two potentially separate components.** Some environments support `allocateLoadBalancerNodePorts: false` for designs skipping NodePorts; do not assume every LoadBalancer must use NodePort.

Without a properly deployed load balancer controller, `EXTERNAL-IP` stays `<pending>`. That **does not prove internal ClusterIP is broken**.

### 7.4. ExternalName: Primarily DNS Mapping

```yaml
apiVersion: v1
kind: Service
metadata:
  name: vendor-api
  namespace: shop
spec:
  type: ExternalName
  externalName: api.example.invalid
```

With `ExternalName`, the Service acts as a DNS alias (typically returning an appropriate CNAME), **without creating a standard ClusterIP/EndpointSlice backend for `kube-proxy` to forward**. Clients resolve the target name and connect along the corresponding network path.

Watch out for HTTP Host/TLS SNI: calling `vendor-api.shop.svc` when the destination's certificate is only valid for `api.vendor.example` can fail TLS because **a DNS alias does not rewrite the host header or SNI in the connection**.

### 7.5. Headless Service: No Standard Service VIP

```yaml
spec:
  clusterIP: None
  selector:
    app: stateful-demo
  ports:
    - port: 7000
      targetPort: 7000
```

For a **headless Service** with a selector, DNS normally publishes eligible backend endpoint IPs instead of returning a virtual ClusterIP for Service dataplane NAT/balancing. Clients pick endpoints directly; StatefulSets rely on this to provide stable per-Pod ordinal DNS.

Never say a headless Service "has no Service" or "`kube-proxy` is broken because ClusterIP is None." A headless Service is still an API object managing identity/discovery; it simply **bypasses standard Service VIP load balancing**.

### 7.6. Selectorless Service

A Service can **omit a selector**, e.g., pointing to an external backend or endpoints managed by another controller. Kubernetes does not infer Pods from a selector; you or a controller must supply matching EndpointSlices carrying the Service name label.

**A selectorless Service is not ignored by `kube-proxy`.** If valid endpoints exist and the dataplane supports it, the VIP still forwards traffic. Without an EndpointSlice, there are no backends to pick. Manually creating EndpointSlices requires permissions and strict address/port rules; never do it in production without a runbook.

### 7.7. Summary Table

| Service Type | Common Access Point | `kube-proxy`/Service Dataplane VIP | Additional Components Needed |
|---|---|---|---|
| ClusterIP | `ClusterIP:port`, internal DNS | Usually **yes** | Backends/EndpointSlice and Pod networking |
| NodePort | `NodeIP:nodePort` and ClusterIP | Usually **yes** | Routing/firewalls/node access |
| LoadBalancer | External LB address, per provider | Usually includes internal Service routing; exceptions exist per implementation | LB controller/provider and external networking |
| ExternalName | DNS alias to another name | **No** standard ClusterIP VIP routing | DNS resolution and path to destination |
| Headless | Endpoint/Pod IP DNS | **No** ClusterIP-style balancing VIP | Endpoint discovery and client target selection |

This is the general model; specifics depend on the deployed cluster and dataplane.

## 8. Traffic Policies and Endpoint Selection

When reading a Service, policy fields can substantially change the eligible endpoint set or how the dataplane picks backends.

### 8.1. `externalTrafficPolicy: Cluster`

For a `NodePort` or `LoadBalancer` Service with:

```yaml
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
```

This is an illustrative snippet. `Cluster` policy normally lets a Node receiving external traffic forward to eligible backends on **other Nodes**. This widens backend selection yet can rewrite the client source IP seen by the app due to masquerade/NAT in several implementations.

### 8.2. `externalTrafficPolicy: Local`

```yaml
spec:
  type: NodePort
  externalTrafficPolicy: Local
```

With `Local`, external traffic arriving at a Node is typically forwarded only to **local endpoints on that exact Node** per policy. If the Node has no eligible local backend, requests arriving at that Node may fail to be served.

This is commonly used to **preserve client source IP** in supported implementations, yet requires external load balancer coordination / health checks to avoid sending traffic to Nodes without local endpoints.

| `externalTrafficPolicy` | Typical Eligible Endpoint Scope | Consequence |
|---|---|---|
| `Cluster` | Eligible endpoints cluster-wide | Can forward cross-Node; source IP may be SNATted |
| `Local` | Local endpoints on receiving Node | Better preserves client source IP; Nodes without local endpoints may not serve |

Do not interpret `Local` as "Pods are only scheduled on traffic-receiving Nodes": the scheduler still places Pods per PodSpec. Traffic policy **neither moves Pods nor spawns extra Pods** to guarantee local backends on every Node.

### 8.3. `healthCheckNodePort` for LoadBalancer

In `LoadBalancer` configurations using `externalTrafficPolicy: Local`, a **health check NodePort** may exist so external LBs/controllers detect which Nodes host local endpoints. How the LB uses it and port allocation rules depend on the implementation.

Do not open firewalls for every NodePort assuming "only `healthCheckNodePort` matters." Verify health check paths, source CIDRs, and actual provider health rules.

### 8.4. `internalTrafficPolicy: Cluster` or `Local`

Internal Services can specify:

```yaml
spec:
  internalTrafficPolicy: Local
```

With `Local`, internal traffic applies a policy selecting local backends on the Node where the client runs per supported semantics. If no eligible local endpoint exists, **traffic may fail rather than automatically falling back to remote endpoints**.

This helps certain node-local caches/daemons running on every Node, yet is risky for Services with few unevenly placed replicas. With `Cluster` (common default), backends can be chosen cluster-wide subject to other conditions.

### 8.5. Traffic Locality and Topology Hints

EndpointSlices can carry topology/zone info and hints for preferring closer endpoints. Some Kubernetes versions also include Service fields for **traffic distribution**, e.g., preferring topologically close endpoints when suitable.

Features, algorithms, and support vary by version and dataplane. Distinguish:

- **Hard restriction:** forbidden from picking out-of-scope endpoints, like `Local` in applicable contexts.
- **Preference locality:** prefer closer endpoints if eligible, not an absolute guarantee on path or placement.
- **Readiness:** endpoints eligible to receive traffic per Pod/controller status.

Do not rely on "keeping Services close to clients" as a substitute for latency SLOs or fixing misplaced PVCs/Pods. Measure end-to-end.

### 8.6. `sessionAffinity: ClientIP`

Services support:

```yaml
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
```

With supporting mechanisms, new connections from the same client IP can be preferred/pinned to the same backend within the affinity window. However:

- Affinity is based on the **client IP seen by the dataplane**, not HTTP cookies or user IDs.
- If many users share a proxy/NAT IP, they share the same affinity key.
- When a backend is deleted, becomes NotReady, or implementation state resets, routing can shift.
- It does not replace session storage or protect against state loss when a Pod is replaced.

If user logins/sessions must survive failovers, store session state in an appropriate layer rather than relying solely on a single Pod.

### 8.7. Readiness, Terminating Endpoints, and Graceful Shutdown

When a Pod is deleted, Kubernetes can mark its endpoint `terminating`, adjust `ready`/`serving`, and dataplanes consume those signals. The goal is stopping new connections to departing backends while supporting draining under certain policies.

Some mechanisms—especially `Local` traffic policies when local endpoints are terminating—may consider `serving`/`terminating` endpoints to reduce disruption. **Do not assume every version/dataplane shares identical failover behavior.**

Reliable graceful shutdown requires coordinating:

1. Application catches `SIGTERM` and stops accepting new work.
2. Readiness transitions per design.
3. EndpointSlice/dataplane converges.
4. In-flight requests finish or cancel cleanly.
5. `terminationGracePeriodSeconds` and `preStop` are tuned appropriately.
6. Clients perform safe retries / idempotency as needed.

**No single Service field guarantees zero dropped requests.**

### 8.8. `publishNotReadyAddresses`

A Service can configure:

```yaml
spec:
  publishNotReadyAddresses: true
```

This is a special case commonly tied to stateful workload discovery: unready backends may still need publication so peers can bootstrap. It alters endpoint semantics and can expose clients to backends **not yet ready to serve**.

Never enable it to "fix a Service with no endpoints" without understanding readiness causes. Normal user-facing Services should route traffic only to healthy backends.

## 9. Alternative Dataplanes to `kube-proxy`: eBPF and Other Architectures

Some clusters use networking solutions offering **`kube-proxy` replacement** or implementing Service forwarding via an integrated dataplane.

### 9.1. What Does eBPF Mean Here?

**eBPF** lets verified programs run inside the Linux kernel at appropriate hooks (such as network or socket hooks), paired with eBPF maps. Depending on the product, the dataplane can:

- Watch Services and EndpointSlices via a controller/agent.
- Program maps holding VIPs/ports, backends, and policies.
- Pick backends on the socket path or packet path.
- Perform load balancing/NAT/forwarding directly in-kernel or with other network layers.
- Supply additional flow metrics, policies, and tracing per feature set.

**eBPF does not automatically mean "faster in every situation"**; performance, compatibility, and observability depend on kernel, NIC, CNI, connection profiles, algorithms, and specific settings.

### 9.2. Equivalent Responsibility Diagram

```mermaid
flowchart TB
    API["Kubernetes API<br/>Service + EndpointSlice"] --> KP["kube-proxy controller"]
    API --> EB["eBPF/alternative dataplane agent"]
    KP --> K1["Kernel: iptables / IPVS / nftables"]
    EB --> K2["Kernel: BPF programs/maps<br/>or alternative dataplane"]
    CL["Client Pod: Service VIP"] --> K1
    CL --> K2
    K1 --> P["Backend Pod IP:port"]
    K2 --> P
```

The diagram shows **two alternative implementation paths**, not a recommendation to run both simultaneously on the same Service uncontrolled. Real clusters may combine components or split scopes; know which implementation is active.

### 9.3. Differences to Understand

| Aspect | Traditional `kube-proxy` | Alternative Dataplane, e.g., eBPF |
|---|---|---|
| Source of truth | Service/EndpointSlice in Kubernetes API | Usually also reads from Kubernetes API |
| Controller/agent job | Programs kernel rules/virtual services | Programs BPF maps/programs or equivalent routing state |
| Packet path | Linux netfilter/IPVS/nftables per mode | Hook/socket/packet path per implementation |
| Service API | Kubernetes Service remains standard interface | Can preserve Kubernetes Service semantics |
| Debugging tools | `kube-proxy` logs/config, kernel rules, conntrack | Agent health, BPF maps, flow monitors, policy tracing, kernel |
| Compatibility risks | Kernel/modules/modes/CNI/firewalls | Kernel/BPF features, agent modes, host networking, firewalls, DSR/NAT |

Do not assume every alternative dataplane supports **100% of every `kube-proxy` edge case** across all versions. Check the compatibility matrix for protocols, dual-stack, NodePort, LoadBalancer, `sessionAffinity`, `externalTrafficPolicy`, topology locality, and host-network traffic.

### 9.4. Cilium Is an Example, Not the Only Standard

A frequently cited solution is **Cilium** configured for eBPF Service load balancing / `kube-proxy` replacement. Actual capabilities depend on the **version and mode** of Cilium, CNI, kernel, and installation.

Never say "having Cilium means `kube-proxy` is definitely disabled." Cilium can be deployed alongside `kube-proxy` in some modes or replace Service functions depending on configuration. Check live settings and platform docs to see which path your cluster uses.

### 9.5. NAT vs. DSR and Preserving Source IP

Some dataplanes offer **Direct Server Return (DSR)** or alternative forwarding so backends return responses along an optimal path, potentially avoiding certain SNAT forms in supported setups. However:

- DSR imposes requirements on network topology, checksums, routing, and kernels/NICs.
- Not all Service traffic traverses DSR.
- Seeing client source IP at backends depends on the entire path, including external LBs/Ingress.
- Never flip SNAT/DSR modes in production without testing asymmetric traffic, firewalls, and observability.

### 9.6. Why Missing `kube-proxy` Pods Is Not Proof of Failure

An incident might report:

```text
kubectl -n kube-system get daemonsets
=> no kube-proxy found
```

The accurate conclusion is: **the Service dataplane implementation has not been identified yet**. Check:

1. Which component does the cluster provider or deployment docs say handles Service routing?
2. Is there an eBPF replacement CNI/agent and is it healthy?
3. Can clients call **direct Pod IPs**?
4. Can clients call **Service VIPs**?
5. Does the EndpointSlice have Ready backends?
6. What are NetworkPolicies/firewalls/routes and Service policies?

Never spontaneously install `kube-proxy` onto an eBPF-replacement cluster. Two implementations programming Service paths concurrently create unpredictable interactions.

### 9.7. Changing Dataplanes Is Not a Minor Change

Service dataplane migrations can impact **the entire cluster** and all workloads:

- Existing NAT/conntrack rules and live connections.
- NodePort/LoadBalancer, source IP preservation, and firewalls.
- DNS Service, `hostNetwork` Pods, and intra/inter-Node traffic.
- NetworkPolicy, observability, logging, and security reviews.
- Kernel versions, BPF features, Node OS/arch, and eBPF program limits.
- Rollback capability if Pod-to-Pod works while Service VIPs fail.

A migration therefore requires **staging, canary Nodes/pools if supported, protocol matrix tests, and a recovery plan**; never run `kube-proxy` removal commands from study notes on a production cluster.

## 10. CNI, DNS, Dataplane, and NetworkPolicy Roles — Do Not Merge Them

A successful request usually needs multiple layers working together:

```text
Client application
    |
    v
Cluster DNS: orders-api -> ClusterIP
    |
    v
Service dataplane: ClusterIP -> PodIP:targetPort
    |
    v
CNI / routing: deliver packet to backend Node/Pod
    |
    v
NetworkPolicy / firewall: packet allowed or denied
    |
    v
Backend app: port open, readiness true, valid response
```

NetworkPolicy may be enforced at different hooks, and NAT/policy evaluation order varies across CNIs/dataplanes. **Do not assume NetworkPolicy always sees the same pre-NAT or post-NAT source/destination IPs on every cluster.**

### 10.1. When Pod IP Works Yet Service VIP Fails

Suspect:

- Service has no EndpointSlice/Ready backends.
- Wrong Service `port`/`targetPort`.
- `kube-proxy`/dataplane has not programmed/synced the Service.
- `internalTrafficPolicy: Local` leaves the client Node with no local endpoint.
- NetworkPolicy/firewalls apply differently to Service/NAT paths.
- Conntrack/flow state or kernel path issue.

**CNI is not necessarily broken across the board**, since direct Pod-to-Pod works.

### 10.2. When DNS Fails Yet Calling ClusterIP Directly Succeeds

That suggests Service forwarding works; inspect:

- CoreDNS Pods/Service/health if permitted.
- Client Pod's `dnsPolicy`/`/etc/resolv.conf`.
- Correct namespace and FQDN spelling.
- NetworkPolicy to DNS, UDP/TCP 53, and recursive upstreams.
- DNS caching or custom cluster domains.

Do not reset `kube-proxy` for an `nslookup` failure once you have proven the VIP works directly.

### 10.3. When Both Pod IP and ClusterIP Fail

Check:

- Is the backend process actually listening on `0.0.0.0:<port>` or only `127.0.0.1` inside the Pod?
- Is the Pod Ready/Running or crashing?
- Does the request use the right protocol/TLS/SNI?
- Pod IP routing, CNI, Node firewalls, and NetworkPolicy.
- Do other cross-node paths work?

Service routing cannot turn a backend that is not listening on a port into a working service.

### 10.4. When EndpointSlice Is Empty Though Pods Are Ready

Compare selectors and labels:

```yaml
# Service
selector:
  app: orders-api

# Pod
metadata:
  labels:
    app: orders-v2
```

They **do not match**, so the EndpointSlice controller excludes those Pods from the Service. Fixing labels/selectors **in the deployment pipeline** is the right path; editing iptables rules will not resolve a desired-state mismatch.

## 11. Lab on `kind`: Tracing a Service VIP to Multiple Backend Pods

This lab uses a **dedicated** `kind` cluster, three simple HTTP backend Pods, one `ClusterIP` Service, and a client Pod to test DNS/VIP. A second Service with an intentionally mismatched selector demonstrates **"Service object exists without backends."**

Objectives:

- Clearly distinguish Service `port: 80` from container `targetPort: http` (port 8080).
- Observe ClusterIP as a **Service address**, distinct from Pod IPs.
- Read EndpointSlices and match addresses against Ready Pods.
- Call the Service via DNS name and ClusterIP from the same client Pod.
- Observe multiple new connections hitting different backends, **without assuming even distribution**.
- See how a mismatched selector leaves a Service without endpoints to forward to.
- Understand why `kubectl port-forward` can bypass part of the Service dataplane and is not a VIP test.
- Clean up owned resources cleanly without touching `kube-proxy` or firewalls.

**Important:** commands here are strictly for **your own `kind` cluster**. Never edit Service selectors, delete Deployments, or scale to 0 on production clusters.

### 11.1. Machine Prerequisites and Access

Required:

1. `kubectl`, `kind`, and a compatible container engine to create local clusters.
2. Ability to pull `busybox:1.36` inside Nodes.
3. Permissions to create/delete your own cluster, Namespace, Deployment, Service, and client Pod.
4. A terminal supporting Bash/POSIX syntax used in examples; in PowerShell, adjust shell variable syntax.
5. Sufficient resources for one control-plane and two `kind` workers.

Root access on Nodes or running `iptables -F`/`ipvsadm -C`/swapping CNI is not needed. Kernel-table mutation commands can break cluster networking and **are not part of this lab**.

### 11.2. Create the `kind` Lab Cluster

Check first:

```bash
kubectl version --client
kind version
kind get clusters
```

If `service-routing-lab` is unused and you are permitted to create it:

Create a **local** config file `kind-routing.yaml` (not part of repo metadata):

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

```bash
kind create cluster --name service-routing-lab --config kind-routing.yaml

kubectl config get-contexts
kubectl --context kind-service-routing-lab cluster-info
kubectl --context kind-service-routing-lab get nodes -o wide
```

If a cluster with that name already exists and you are unsure of ownership, **do not delete or overwrite it**; choose another cluster name and update all contexts/names accordingly.

### 11.3. Create a Dedicated Namespace

Check:

```bash
kubectl --context kind-service-routing-lab \
  get namespace service-routing-lab
```

Only if it returns `NotFound` as expected on your own cluster:

```bash
kubectl --context kind-service-routing-lab \
  create namespace service-routing-lab
```

If the Namespace already holds workloads that are not yours, pick another namespace and update all manifests/commands consistently; never run `kubectl delete namespace` to clear a conflict.

### 11.4. Backend and Service Manifest

Create local file `service-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-demo
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-routing-demo
  template:
    metadata:
      labels:
        app: service-routing-demo
        app.kubernetes.io/name: service-routing-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: http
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
            initialDelaySeconds: 1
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
  name: demo-svc
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-demo
spec:
  type: ClusterIP
  selector:
    app: service-routing-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: demo-empty
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-demo
spec:
  type: ClusterIP
  selector:
    app: intentionally-missing
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

The manifest defines three object roles:

| Object | Role | Expected Outcome |
|---|---|---|
| `Deployment/backend-demo` | Creates three Pods running BusyBox HTTP server | Each Pod returns its own hostname on `GET /` |
| `Service/demo-svc` | Selects Pods labeled `app=service-routing-demo` | Has ClusterIP and Ready endpoints |
| `Service/demo-empty` | Selects label `app=intentionally-missing` absent on Pods | Has ClusterIP yet **no matching backends** |

Notice `Service.spec.ports[0].port=80`, while containers listen on 8080. `targetPort: http` resolves from the container port named `http`. Renaming the container port without updating the Service breaks EndpointSlice/forwarding expectations.

The HTTP server returns only the Pod's hostname so you can observe which backend handled a request. It is **not a production app**: no TLS, auth, storage, persistence, or full hardening. Use only in a lab namespace.

### 11.5. Dry-Run, Diff, and Apply

Before modifying the cluster:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply --dry-run=server -f service-demo.yaml -o name

kubectl --context kind-service-routing-lab -n service-routing-lab \
  diff -f service-demo.yaml
```

`kubectl diff` may return exit code 1 to report differences, which is not an error. Only after confirming the context and file belong to the lab:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply -f service-demo.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  rollout status deployment/backend-demo --timeout=180s

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get deployment,pods,services -o wide
```

Expect three `1/1 Ready` Pods. If rollout times out, read Pod Events before testing the Service: image pulls, Node pressure, readiness probes, or container crashes can all prevent EndpointSlice from gaining Ready backends.

### 11.6. Identify ClusterIP and Backend IPs

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc -o wide

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.clusterIP}{"\t"}{.spec.ports[0].port}{"\t"}{.spec.ports[0].targetPort}{"\n"}'

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get pods -l app=service-routing-demo -o wide
```

Record in a table:

| Value | Obtained From |
|---|---|
| Service VIP | `Service.spec.clusterIP` |
| Service port | `80` |
| Backend Pod 1 IP | `Pod.status.podIP` |
| Backend Pod 2 IP | `Pod.status.podIP` |
| Backend Pod 3 IP | `Pod.status.podIP` |
| Backend port | `8080` via name `http` |

**The VIP is never expected to match any Pod IP** on a standard ClusterIP Service. If the ClusterIP column shows `None`, check whether you accidentally read a headless Service.

### 11.7. Read EndpointSlice

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc -o yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-empty -o yaml
```

For `demo-svc`, expect addresses and endpoint conditions matching the Ready Pods. For `demo-empty`, there are typically **no backend EndpointSlices** because the selector matches nothing; how controllers represent empty sets can vary, so do not assume an empty EndpointSlice object must exist.

Inspect the Service selectors again:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-empty \
  -o jsonpath='{.spec.selector}{"\n"}'
```

**Initial diagnosis:** Having a Service and ClusterIP does not prove backends exist to forward to. EndpointSlice is key evidence for verifying the target set against desired state.

### 11.8. Create a Client Pod to Test Connectivity

Client uses BusyBox. Save `net-client.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  namespace: service-routing-lab
  labels:
    app.kubernetes.io/name: service-routing-client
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

Apply after dry-run:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply --dry-run=server -f net-client.yaml -o name

kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply -f net-client.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  wait --for=condition=Ready pod/net-client --timeout=120s
```

If the client Pod is not Ready, check `kubectl describe pod net-client` and Events instead of immediately blaming DNS or the Service dataplane.

### 11.9. Test Service Name DNS

From the client:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- cat /etc/resolv.conf

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- nslookup demo-svc

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- nslookup demo-svc.service-routing-lab.svc.cluster.local
```

Expect DNS to return `demo-svc`'s ClusterIP. If `cluster.local` differs in your cluster config, use the actual search domain from `resolv.conf`. If DNS fails, do not yet conclude the VIP dataplane failed—the next step tests by IP directly.

### 11.10. Call the Service by Name

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-svc/

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-svc.service-routing-lab.svc.cluster.local/
```

Expect the response to be the hostname of **one backend Pod**. This is HTTP to Service port 80; backend servers listen on port 8080. If it succeeds, DNS, VIP dataplane, Pod routing, and the app all work along **this test path**.

Send multiple independent connections:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- sh -c \
  'for i in 1 2 3 4 5 6 7 8 9 10 11 12; do wget -qO- http://demo-svc/; done'
```

You may see hostnames from several different Pods. However, **you are not guaranteed to see all three Pods in 12 requests**. Algorithms, session affinity, connection reuse, policies, and Node conditions all affect distribution. This lab demonstrates Service backend selection, not uniform statistical balancing.

### 11.11. Call ClusterIP Directly to Separate DNS from Forwarding

First read the VIP:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get service demo-svc \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Suppose the output is `10.96.12.34` (example only). Replace with the **actual value returned by your cluster**:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://10.96.12.34/
```

If calling by IP works while `demo-svc` fails to resolve, inspect the **DNS path**. If both name and VIP fail while Pod IP succeeds, inspect Service/EndpointSlice/dataplane.

Never hard-code sample VIPs into application manifests; Service ClusterIPs vary per cluster and can change if Services are deleted and recreated.

### 11.12. Call a Backend Pod IP Directly

Read an actual Pod IP:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  get pods -l app=service-routing-demo -o wide
```

Suppose one Pod has IP `10.244.1.7`; test (substituting the real IP):

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://10.244.1.7:8080/
```

This test **bypasses the Service VIP**, checking Pod-to-Pod connectivity and backend HTTP. If Pod IP works while Service VIP fails, you have strong evidence to focus on Service selectors, EndpointSlices, policies, and dataplane.

Do not conclude "all of CNI definitely works" from one Pod pair; paths across other Nodes or other NetworkPolicies may still fail.

### 11.13. Service with Wrong Selector: DNS May Still Resolve

Test:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- nslookup demo-empty

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -T 3 -qO- http://demo-empty/
```

For `demo-empty`, DNS can still return **its VIP** because the Service object exists. Yet selector `app=intentionally-missing` matches no backends, so HTTP **is expected to fail**. How it fails (connection refused, timeout, or another message) depends on the dataplane and network.

**Do not try to hack `kube-proxy` or iptables to make `demo-empty` succeed.** This is an accurate demonstration of "Service has an IP yet zero endpoints."

### 11.14. Fix the Wrong Selector to Restore Backends

On your **dedicated lab**, you can fix `demo-empty` by **updating the source manifest** selector:

```yaml
spec:
  selector:
    app: service-routing-demo
```

Remember the Service object keeps the name `demo-empty`. If editing `service-demo.yaml` directly, change only **`demo-empty`'s selector**, leaving Deployment and `demo-svc` untouched.

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply --dry-run=server -f service-demo.yaml -o name

kubectl --context kind-service-routing-lab -n service-routing-lab \
  diff -f service-demo.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  apply -f service-demo.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices -l kubernetes.io/service-name=demo-empty

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-empty/
```

Once the selector is fixed and EndpointSlice gains Ready backends, requests succeed. This exemplifies **updating desired state at the Service API**, letting controllers/dataplane converge automatically instead of editing kernel rules manually.

**Note:** after fixing the selector, `demo-empty` is no longer "empty." During cleanup, still delete using the lab's exact object/manifest names; never use this exercise to change production Service selectors outside change control.

### 11.15. Inspect Active `kube-proxy` or Dataplane (Read-Only)

In many default `kind` setups, `kube-proxy` runs as a DaemonSet. Always **verify**, never guess:

```bash
kubectl --context kind-service-routing-lab -n kube-system \
  get daemonsets

kubectl --context kind-service-routing-lab -n kube-system \
  get pods -o wide

kubectl --context kind-service-routing-lab -n kube-system \
  get configmaps
```

If `DaemonSet/kube-proxy` exists and your account can read logs:

```bash
kubectl --context kind-service-routing-lab -n kube-system \
  logs daemonset/kube-proxy --tail=80
```

`logs daemonset/kube-proxy` may pick just one DaemonSet Pod; it is **not an aggregation across all Nodes**. To inspect a specific Node, check the `kube-proxy` Pod scheduled onto that Node. Some clusters lack a `kube-proxy` DaemonSet because they run a replacement; in that case inspect the replacement agent's health/status per vendor docs.

There is no need to edit the `kube-proxy` ConfigMap, switch modes, delete the DaemonSet, or swap network plugins in this lab. **Testing traffic through the Service suffices to verify forwarding from the user perspective.**

### 11.16. Observing When a Deployment Has Zero Endpoints

**Optional experiment, lab only:** scale the Deployment to 0 to see the Service remain while backend Pods vanish:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  scale deployment/backend-demo --replicas=0

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get deployment,pods,services -o wide

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Once Pods terminate and EndpointSlices converge, `demo-svc` still holds a ClusterIP yet **has no ready backends**. Client requests fail or time out depending on dataplane:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -T 3 -qO- http://demo-svc/
```

Recover immediately after observing:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  scale deployment/backend-demo --replicas=3

kubectl --context kind-service-routing-lab -n service-routing-lab \
  rollout status deployment/backend-demo --timeout=180s

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-svc

kubectl --context kind-service-routing-lab -n service-routing-lab \
  exec net-client -- wget -qO- http://demo-svc/
```

**Lesson:** `kube-proxy`/dataplane may be completely healthy and the VIP still exists while endpoints are empty; the app simply has no backends to serve requests. Never scale production to 0 to test this hypothesis.

### 11.17. Why `port-forward` Is Insufficient to Conclude VIP Works

People often test a Service with:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  port-forward service/demo-svc 18080:80
```

Depending on the chosen target and how `kubectl`/API server/kubelet implement it, **`port-forward` can tunnel to a chosen Pod without fully exercising the Node's Service VIP path**. If `port-forward` succeeds while clients calling the ClusterIP fail, never conclude the Service dataplane is healthy.

In this lab, **`wget http://demo-svc/` from Pod `net-client`** and **`wget http://<ClusterIP>/` from that same Pod** test paths far closer to real Service forwarding.

Similarly, calling a Pod IP directly or calling through an external Ingress traverses different layers; each test yields evidence for **its own data path**.

### 11.18. Safe Cleanup

Before deleting:

```bash
kubectl --context kind-service-routing-lab cluster-info

kubectl --context kind-service-routing-lab -n service-routing-lab \
  get deployments,services,pods
```

Only when all resources belong to **your lab**:

```bash
kubectl --context kind-service-routing-lab -n service-routing-lab \
  delete -f net-client.yaml

kubectl --context kind-service-routing-lab -n service-routing-lab \
  delete -f service-demo.yaml

# Delete Namespace only if certain no one else's resources/data exist.
kubectl --context kind-service-routing-lab \
  delete namespace service-routing-lab

# Delete entire kind cluster; run ONLY if this cluster is purely your personal lab.
kind delete cluster --name service-routing-lab
```

`kind delete cluster` destroys the **entire `kind` cluster** of that name, not just a namespace. On a shared cluster, never run cluster or namespace deletions. This lesson requires neither deleting/editing the `kube-proxy` DaemonSet, CNI, nor kernel rules.

## 12. Layered Service Diagnostic Workflow

Instead of immediately asking "is `kube-proxy` broken?", start from **symptoms** and run simple, least-privileged, low-risk tests.

### 12.1. Decision Tree

```mermaid
flowchart TD
    A["Client cannot call Service"] --> B["Right context, namespace,<br/>Service name, and port?"]
    B --> C{"Does DNS resolve?"}
    C -->|No| D["Check FQDN, DNS policy,<br/>CoreDNS, NetworkPolicy to DNS"]
    C -->|Yes| E{"Does Service have ClusterIP<br/>and Ready endpoints?"}
    E -->|No| F["Selector, Pod labels, readiness,<br/>EndpointSlice, targetPort"]
    E -->|Yes| G{"Does direct PodIP:port work?"}
    G -->|No| H["App listener, CNI route,<br/>NetworkPolicy, Node/firewall"]
    G -->|Yes| I{"Does Service VIP work?"}
    I -->|No| J["Service dataplane, traffic policy,<br/>conntrack/NAT, replacement health"]
    I -->|Yes| K["Check protocol, app/TLS, client pool,<br/>L7 proxy, timeouts/caching"]
```

This decision tree is an **investigative heuristic**, not a mathematical proof. A NetworkPolicy issue can surface in multiple branches; in dual-stack clusters, a fault may affect only one IP family; when client and backend sit on different Nodes, cross-node paths must also be checked.

### 12.2. Step 1 — Verify the Right Object

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe service <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o yaml
```

Check:

- Do name/namespace match what the client calls?
- Is `type` ClusterIP, NodePort, LoadBalancer, ExternalName, or headless?
- Is `clusterIP` actually allocated and in the right IP family?
- Are `ports[].port`, `targetPort`, and `protocol` accurate?
- Does the selector match Pod labels?
- Is `externalTrafficPolicy`/`internalTrafficPolicy` configured specially?
- Is `sessionAffinity: ClientIP` or an endpoint locality policy set?

Never change a Service selector just because of an error metric before confirming which workloads are involved.

### 12.3. Step 2 — EndpointSlice, Pod Labels, and Readiness

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <BACKEND_POD_NAME>
```

Cross-check:

1. Service selector vs. Pod labels.
2. Pod IP/ports vs. EndpointSlice addresses/ports.
3. Pod Ready/terminating vs. endpoint conditions.
4. Node placement, zone hints, and traffic policies.
5. If the Service has no selector, verify the controller/owner managing its EndpointSlice is valid and carries the proper Service name label.

Note that `kubectl get endpoints` uses an older API still common for quick checks, yet **EndpointSlice is the more structured source of truth** for modern Services, especially at large endpoint counts.

### 12.4. Step 3 — Test DNS and VIP Independently

From a **client Pod in the same network scope**, compare:

```text
nslookup service.namespace.svc.<cluster-domain>

GET http://service.namespace.svc.<cluster-domain>:<service-port>/

GET http://<service-clusterip>:<service-port>/

GET http://<backend-podip>:<target-port>/
```

These are template commands, **not meant to run verbatim**; substitute real hosts/IPs/ports. When using TLS hostnames, preserve SNI/Host appropriately, since calling an IP directly may not match TLS verification for a hostname.

| DNS | VIP | Pod IP | Initial Investigation Direction |
|---|---|---|---|
| Fails | Works | Works | DNS / client resolver / search domain |
| Works | Fails | Works | EndpointSlice / Service dataplane / policy |
| Works | Fails | Fails | App / CNI / NetworkPolicy / Node |
| Works | Works | Works | Higher layer such as HTTP/TLS/session or intermittent |

**Do not ignore the Node factor.** A Service call from Node A can succeed while Node B fails due to unsynced rules, endpoint locality, or different firewall paths.

### 12.5. Step 4 — Inspect the Running Dataplane

Questions:

- Is `kube-proxy` deployed properly on all required Nodes?
- Does the cluster use `iptables`, `IPVS`, `nftables`, or an eBPF replacement?
- If using a replacement, are agents on both client and backend Nodes healthy?
- Are there Service/EndpointSlice sync errors or missing API watch permissions?
- Are there mismatches with dual-stack, protocols (TCP/UDP/SCTP), NodePort, or localhost/`hostNetwork`?
- Are there signs of conntrack exhaustion, packet drops, or wrong routes/masquerade?

Reference read-only commands, if permitted:

```bash
kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get daemonsets

kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME>
```

**Never patch DaemonSets, disable `kube-proxy`, or mutate kernel rules** while gathering evidence. If inspecting conntrack/`iptables`/`nftables`/eBPF maps is needed, follow platform runbooks with authorized accounts and watch for sensitive network/key data in debug outputs.

### 12.6. Step 5 — Check NodePort/LoadBalancer and Traffic Policies

If only **external** traffic fails:

- Does the cloud/on-prem LB accept clients, pass health checks, and route to Nodes properly?
- Does the LB forward to NodePort, Pod IP, or a gateway?
- Do Node firewalls/security groups allow the port and source CIDR?
- With `externalTrafficPolicy: Local`, does the Node receiving traffic host a Ready local endpoint?
- Was source IP SNATted by an intermediate layer before the backend?
- Are there dual-stack/public DNS, TLS termination, or Ingress/Gateway issues?

Do not conclude internal Service VIPs are broken just because `EXTERNAL-IP=<pending>` or NodePort is blocked from your workstation. That points to LB provisioning or firewalls **outside the cluster dataplane**.

### 12.7. Step 6 — Check Intermittent / Long-Lived Connections

If new requests succeed while long-lived gRPC connections reset:

- Did a backend Pod just roll out or terminate?
- Do connection pools/clients retry properly?
- Did readiness flip before shutdown?
- Do existing flow/NAT entries still point to a dead Pod?
- Does the client hold stale DNS caches or keep-alives to an old endpoint?
- Does an external LB/Ingress impose idle timeouts or session affinity?

This differs from **"Service has no backends."** Often shutdown/retry tuning is needed rather than editing `iptables`.

## 13. Common Failure Table and Remediation Direction

| Symptom | Layer to Inspect | Evidence to Collect | What Not to Do Immediately |
|---|---|---|---|
| `nslookup service` returns NXDOMAIN | DNS/name/namespace | FQDN, CoreDNS, `resolv.conf`, Service existence | Restart `kube-proxy` |
| DNS returns ClusterIP yet HTTP times out | Endpoints/dataplane/app | Service ports, EndpointSlice, test VIP and Pod IP | Change cluster DNS |
| Service lacks EndpointSlice backends | Selector/readiness | Service selector, Pod labels/conditions | Flush iptables rules |
| EndpointSlice has backends yet app gives `Connection refused` | App port/`targetPort` | Pod IP:port, container listener, EndpointSlice ports | Blindly scale Deployment |
| Pod IP works, VIP fails | Dataplane/policy | VIP, traffic policies, agent sync, Node path | Conclude CNI is totally broken |
| One Node reaches VIP, another Node fails | Node-local dataplane/CNI/policy | Client Pods per Node, agent status, routes/firewalls | Reboot all Nodes at once |
| External NodePort times out while ClusterIP works | Node firewall/LB/external ingress | `NodeIP:nodePort`, security groups, `nodePortAddresses` | Randomly edit Pod labels |
| LoadBalancer `EXTERNAL-IP <pending>` | LB controller/provider | Service Events, LB controller status | Edit `kube-proxy` kernel rules |
| `externalTrafficPolicy: Local` and Node lacks backends | Policy/locality | Receiving Node, Pod placement, EndpointSlice conditions | Widen NodePort uncontrollably |
| `internalTrafficPolicy: Local` breaks client | Policy/locality | Is there a local endpoint on client's Node? | Hardcode readiness to always true |
| One Pod gets nearly all gRPC requests | Long-lived connection / L4 balancing | TCP connection counts, keep-alive, backend ID | Demand per-RPC rotation from L4 |
| After rollout, connections still hit old Pod | Conntrack/flow/client pool | Terminating endpoints, client reconnect, graceful shutdown | Force-delete all Pods |
| `kube-proxy` DaemonSet missing | Cluster architecture | Which dataplane replacement is running? | Install `kube-proxy` blindly |
| `iptables` lacks Kubernetes chains | Proxy mode/replacement | nftables/IPVS/eBPF config, verify Node | Conclude Services are missing |
| NetworkPolicy breaks cross-node only | CNI/network policy/topology | Source/dest IPs, Nodes, enforced policies | Delete all NetworkPolicies |
| ClusterIP works yet HTTPS reports wrong certificate | TLS/hostname/SNI | Certificate, Host/SNI, Ingress/service chain | Guess edits to `targetPort` |
| Pod `Ready` yet API returns 500 | App/readiness semantics | App logs/metrics, dependencies, readiness probe logic | Blame `kube-proxy` |
| Headless DNS returns multiple Pod IPs yet client doesn't balance | Headless/client choice | DNS response, client resolver/load balancing | Expect `kube-proxy` to balance headless |

### 13.1. Gather Evidence Instead of "Resetting Networking"

Mutating kernel state directly—clearing conntrack tables, flushing iptables, wiping BPF maps, or restarting agents broadly—**can sever active serving connections**. Those actions require an approved runbook, admin consensus, and impact assessment.

In many incidents, the cause is simply a Service selector pointing to the wrong label, a Deployment lacking readiness, or a Pod listening on the wrong port. **Fixing at the Kubernetes object/application level** is safer and more durable than patching packet rules temporarily.

### 13.2. Do Not Confuse `netstat`/Listen Sockets with Service VIPs

An engineer checks listening ports on a Node and sees no process listening on `ClusterIP:80`. With kernel NAT or eBPF dataplanes, that is **completely normal** because a Service VIP does not necessarily map to a userspace listening socket.

Verify with **requests from a client Pod to the VIP** and EndpointSlice/dataplane state, rather than relying solely on Node `netstat`.

### 13.3. Do Not Confuse Headless Service DNS and EndpointSlices

With a headless Service, the general name returns backend IPs; in some cases per-Pod names are generated from hostname/subdomain and endpoint conditions. This differs from DNS returning a single ClusterIP for a regular Service.

When connecting directly to member `db-1.db-headless`, the application usually owns selection and retries. Never assume a headless path "has `kube-proxy` balancing behind it" like a ClusterIP Service.

## 14. Operations Runbook: Controlling Service Dataplane Changes

Before editing Service traffic policies, switching dataplanes, or changing network infrastructure, define the **blast radius** and **test path**.

### 14.1. Pre-Change Checklist for Services

1. **Verify context, namespace, and owner** of the Service/workload.
2. Check `type`, `clusterIP`/IP families, protocol, `port`, `targetPort`, and selector.
3. Inspect EndpointSlice, readiness, Pod placement, and Node health.
4. Classify traffic: in-cluster clients, NodePort, LoadBalancer, Ingress/Gateway, cross-zone.
5. Confirm actual dataplane: `kube-proxy` mode or replacement, version, and health.
6. Evaluate NetworkPolicies, firewalls, source IP preservation, and TLS/Host/SNI.
7. Anticipate impact on active connections, client retries, session affinity, and load.
8. Prepare staging tests, canary if supported, and an appropriate rollback plan.
9. Enforce least-privilege RBAC; do not borrow `cluster-admin` for routine checks.
10. Monitor metrics/logs/traces without leaking sensitive data.

### 14.2. Go/No-Go Criteria

| Item | Safe to Proceed When | Stop When |
|---|---|---|
| Backends | EndpointSlices accurate, readiness meaningful | Real selector/`targetPort` unclear |
| Dataplane | Responsible component clearly identified | Unclear whether `kube-proxy` or replacement is active |
| CNI | Pod-to-Pod works across needed Nodes | Inter-Node networking has unanalyzed failures |
| Traffic policy | Impact on endpoint locality/source IP understood | Switching to `Local` without endpoints on traffic-receiving Nodes |
| External LB | Health checks, routes, firewalls confirmed | Unclear if LB targets NodePort or Pod IP |
| Clients | Retries/timeouts and connection drain ready | App holds long TCP sessions without reconnect logic |
| Rollback | Manifests/Helm values and dataplane recovery path ready | Only plan on migration failure is "reinstall `kube-proxy`" |
| Observability | DNS, VIP, backend, and error-rate tests ready | Relying on a single `curl` as proof |

### 14.3. Changing Selectors/Ports in a Service

On a selector-based Service, most valid changes are saved by the API server and reconciled by controllers/agents. However:

- Switching selectors can abruptly change or temporarily empty the endpoint set.
- Changing Service `port` or `targetPort` breaks clients calling the old port.
- Changing TCP/UDP protocol completely alters connection semantics.
- Certain Service fields are immutable or restricted after creation.
- GitOps may revert manual edits if the repository's desired state was not updated.

Review/diff before applying, and watch EndpointSlice/Service metrics and client connections during rollout. Never treat `kubectl apply --dry-run=server` as proof traffic will route properly; dry-run **does not schedule Pods or forward packets**.

### 14.4. Changing `externalTrafficPolicy`

Switching LoadBalancer from `Cluster` to `Local` may aim to preserve client source IPs. Before switching:

1. Identify which Nodes currently host backends.
2. Verify how LB health checks exclude Nodes lacking local endpoints.
3. Evaluate local endpoint count, traffic skew, and capacity on traffic-receiving Nodes.
4. Check firewalls, source CIDRs, and security policies.
5. Test external requests and inspect backend logs/metrics **free of secrets**.
6. Prepare a fallback policy switch if health checks/routing fall short.

Never use `externalTrafficPolicy: Local` to "rescue a Service" when backends are unready; it can **shrink** eligible endpoints from receiving Nodes' perspective.

### 14.5. Migrating from `kube-proxy` to an eBPF Replacement

This is a **cluster-platform change**, not a single-namespace operation. A production-grade plan includes:

- Compatibility matrix for Kubernetes version, Linux kernel, CNI, Node OS/arch.
- Vendor-guided procedure to disable/bypass `kube-proxy`, never ad-hoc commands.
- Testing ClusterIP, NodePort, LoadBalancer, headless, ExternalName, dual-stack, and UDP if used.
- Testing internal/externalTrafficPolicy, source IP, `sessionAffinity`, health checks, and `hostNetwork`.
- Testing NetworkPolicy, Ingress/Gateway, mesh, and observability.
- Checking active connection reconnect behavior across dataplane transition.
- **Vendor-supported** Node canary/rollout and rollback plans.
- Contingency procedures if Service VIPs fail while API server/CNI Pod IPs still work.

**Never remove `kube-proxy` before the replacement dataplane is ready to take over**, and never run two incompatible implementations side-by-side by guesswork.

### 14.6. Security and Access Control Considerations

A ClusterIP Service operates inside cluster networking, not as an ACL permitting/denying specific users. NodePort/LoadBalancer Services add external attack surfaces governed by firewalls and providers.

To protect workloads:

- Use NetworkPolicy where enforced by CNI; check both Pod ingress and egress.
- Restrict LB/NodePort access sources via firewalls/security groups.
- Use TLS/mTLS, app authn/authz, and properly managed Secrets.
- Restrict permissions to edit Services, EndpointSlices, and controllers via RBAC/admission.
- Watch selectorless Services pointing outside the cluster; verify EndpointSlice sources and ownership.
- Audit Service/NetworkPolicy changes without dumping sensitive payloads into logs/tickets.

**A healthy dataplane does not mean workloads are secure**; forwarding only directs packets according to rules.

## 15. Analytical Scenarios

### 15.1. Scenario A — DNS Right, No Endpoints

Service `inventory-api` shows:

```text
ClusterIP: 10.96.70.10
DNS query: inventory-api.shop.svc.cluster.local -> 10.96.70.10
HTTP request: connection refused
EndpointSlice: no Ready backends
Pod inventory-v2: Running, Ready
```

Investigation reveals:

```yaml
# Service:
selector:
  app: inventory

# Pod:
metadata:
  labels:
    app: inventory-v2
```

**Conclusion:** Backend selection criteria at the API layer do not match. Fixing `kube-proxy` or CoreDNS will not restore desired state. Review selector/Pod labels, fix the source manifest, and wait for EndpointSlice convergence.

### 15.2. Scenario B — Client Connects from a Node Without Local Endpoints

Service `payments` sets `internalTrafficPolicy: Local`. Backend Pods run only on Nodes A and B, while the client sits on Node C.

```text
Node A: payment Pod Ready
Node B: payment Pod Ready
Node C: client Pod, no local payment endpoint
```

Client C fails calling ClusterIP even though cluster-wide endpoints show two Ready Pods. **This can be the intended result of the `Local` policy**, not a `kube-proxy` bug.

The fix depends on intent: if local backends are required, ensure an eligible endpoint runs on Node C; if cluster-wide calls are allowed, consider switching the policy to `Cluster`. Never change policies without understanding latency or data-locality requirements.

### 15.3. Scenario C — `externalTrafficPolicy: Local` and Load Balancer

An external LB sends connections to three Nodes. Service `edge-api` has Ready Pods on only two Nodes; the third Node has no local endpoints, yet the LB still forwards traffic to it.

Result: some requests fail even though internal `ClusterIP` works.

Questions:

- Does the LB health check exclude Nodes without local endpoints?
- Which mode is the LoadBalancer/NodePort Service using?
- Does Deployment replica placement fit desired traffic topology?
- Is there a source-IP preservation requirement driving `Local`?
- Could `Cluster` meet security/observability requirements instead?

**Do not cram all Pods onto one Node just to "have a local endpoint" at the cost of high availability.**

### 15.4. Scenario D — gRPC Sticks to One Backend Too Long

A client opens one long-lived gRPC channel to `user-api`. Backend A gets almost all RPCs while B/C get very few.

The cause is likely that the L4 Service picked a backend for the **initial TCP connection**, and subsequent RPCs multiplex over that single connection. Adding Pods does not automatically rebalance individual RPCs over an existing gRPC channel.

Options depending on architecture:

- Appropriate client-side gRPC load balancing paired with service discovery.
- An L7 proxy supporting per-request routing.
- Sensible connection lifecycles/limits.
- Monitoring active connections and actual RPC counts per Pod.

**Do not treat this as proof the Service algorithm is "broken"** if the test uses a single persistent connection.

### 15.5. Scenario E — DNS Fails Yet Direct VIP Succeeds

A Pod runs `wget http://orders-api/` and fails resolution, yet `wget http://10.96.45.20:8080/` succeeds. That indicates the **Service dataplane handles VIP forwarding**; focus on DNS search domains, CoreDNS health, and DNS policy/NetworkPolicy instead of resetting `kube-proxy`.

Note that IP tests may not be equivalent if the app requires Host headers or TLS SNI. In the simple lab HTTP setup, comparing the two is straightforward.

### 15.6. Scenario F — Missing `kube-proxy` DaemonSet

A managed Kubernetes cluster has no `DaemonSet/kube-proxy` in the system namespace. An engineer proposes installing `kube-proxy` to fix unreachable Services.

Check the architecture first. If the cluster runs an eBPF replacement managing Service VIPs, installing `kube-proxy` causes conflicts. Inspect agent health, maps/routing via vendor tools, EndpointSlices, and source/target policies.

**Lacking a process named `kube-proxy` does not mean Service forwarding is missing**; another implementation may provide it.

### 15.7. Scenario G — Pod Moves Nodes and Old Connections Drop

Backend Pod `orders-abc` is rescheduled and gets a new Pod IP. EndpointSlice updates, new connections via the Service succeed, yet some older connections fail.

This matches the reality that **a Service stabilizes the name/VIP without migrating established TCP sessions to another Pod**. Client retries, graceful shutdown, readiness, and idempotent handling are needed—not just tweaking packet rules.

## 16. Self-Check Questions and Exercises

### Exercise 1 — Diagram the Packet Path

Given:

```text
Client Pod:        10.244.1.5
Service ClusterIP: 10.96.20.10
Service port:      80
Backend A:         10.244.2.11:8080
Backend B:         10.244.3.12:8080
```

Describe:

1. What does standard ClusterIP Service DNS return?
2. Which info does the dataplane use to learn about the two backends?
3. From which destination tuple to which destination tuple does DNAT translate in the common NAT model?
4. What does CNI/Pod routing do once a backend is selected?
5. Why doesn't the client need to know Pod IPs to connect to the Service?
6. If Pod A dies and Pod C replaces it, does an old TCP connection to A automatically move to C?

**Hint:** separate DNS, EndpointSlice, dataplane, Pod network, and connection state.

### Exercise 2 — Distinguish EndpointSlice Creation Conditions

Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: profile
  namespace: shop
spec:
  selector:
    app: profile
  ports:
    - name: web
      port: 80
      targetPort: http
```

Pod:

```yaml
metadata:
  labels:
    app: profile-v2
spec:
  containers:
    - name: api
      ports:
        - name: http
          containerPort: 8080
```

Answer:

- Will the Pod be selected by the Service?
- Which port does `targetPort: http` map to **if** the Pod were selected and properly configured?
- When DNS returns ClusterIP yet the Service returns no HTTP, which objects should you inspect?
- Do you need to edit kernel rules to fix a selector mismatch?

**Guiding answer:** labels do not match, so the Pod does not become a backend; if labels matched, port name `http` maps to `8080`.

### Exercise 3 — Compare Modes

Build a three-column table comparing `iptables`, `IPVS`, and `nftables` by:

- Primary kernel data structure/mechanism.
- What `kube-proxy` watches/programs.
- Suitable inspection tools/sources during incidents.
- Why not seeing a `KUBE-SVC-*` chain is insufficient to declare the dataplane broken.

Then explain why an **eBPF replacement** still needs Service and backend data even without the same rule format.

### Exercise 4 — NAT and Source IP

An external client connects through a LoadBalancer to a NodePort, then to a backend Pod. At the backend, the observed source IP is a Node IP instead of the client IP.

List the layers that can rewrite source IP:

1. External LB or upstream proxy.
2. NodePort/Service dataplane and policies.
3. CNI/masquerade/network routing.

Why might switching to `externalTrafficPolicy: Local` help in some setups yet fail to preserve original IP if an **upstream LB already SNATted**?

### Exercise 5 — `externalTrafficPolicy: Local`

Suppose a NodePort Service uses `Local` policy:

```text
Node A: Ready backend
Node B: No backend
Node C: Ready backend
```

An external LB still sends part of its traffic to Node B. Predict the outcome; explain Node health checks and conditions for safely using `Local`. Choose thoughtfully among Pod distribution, LB health check adjustments, and policy changes—not blindly adding tolerations or editing DNS.

### Exercise 6 — `internalTrafficPolicy: Local`

A client Pod on Node D calls a Service with Ready endpoints on Nodes A/B, and no local endpoint on D. With `internalTrafficPolicy: Local`, why can requests fail even though EndpointSlice shows two Ready backends cluster-wide?

If calling a local backend is not required, what change should be evaluated? If local is mandatory for cost/latency, what must be ensured about backend placement?

### Exercise 7 — Long-Lived Connection

An app sends 50,000 RPCs over a single gRPC channel to a ClusterIP. Metrics show one Pod receives most RPCs.

- Why does this **not prove** Service load balancing is broken?
- What role does conntrack/flow state play?
- Should you expect `kube-proxy` to split every HTTP/2 stream individually?
- When should client-side LB or an L7 proxy be considered?

### Exercise 8 — Headless and ExternalName

Compare:

```yaml
# A. Headless
spec:
  clusterIP: None
  selector:
    app: db

# B. ExternalName
spec:
  type: ExternalName
  externalName: db.example.invalid
```

Answer:

- Which type uses DNS to return standard Service/Pod endpoint IPs?
- Which type mainly returns a DNS alias?
- Which type creates a Service VIP for `kube-proxy` to forward under the normal ClusterIP model?
- What must be handled carefully regarding TLS SNI/hostname with `ExternalName`?

### Exercise 9 — Both DNS and Dataplane Suspected

You observe:

```text
nslookup orders-api -> error
wget http://<ClusterIP>:8080 -> succeeds
wget http://<PodIP>:8080 -> succeeds
```

Propose at least four checks at the DNS/client layer. Should you restart `kube-proxy` right away? Why or why not?

### Exercise 10 — Service Has an IP Without Endpoints

`kubectl get svc` shows:

```text
NAME        TYPE        CLUSTER-IP
demo-empty  ClusterIP   10.96.40.22
```

`kubectl get endpointslices -l kubernetes.io/service-name=demo-empty` shows no backends. Analyze:

- Does the Service exist?
- What can DNS still return?
- Does the VIP have any backend to forward to?
- How do you diagnose selectors, Pod labels, and readiness?
- Why does this not prove `kube-proxy` is down?

### Exercise 11 — Cluster Architecture Without `kube-proxy`

A Kubernetes cluster uses eBPF-based Service forwarding and has no `kube-proxy` DaemonSet.

1. What must still be deployed for ClusterIP to function?
2. Which API objects still serve as the backend source of truth?
3. Why might `iptables` inspection show no Service rules?
4. Which product's tools should you use to inspect agents/maps/health?
5. Should you install `kube-proxy` before verifying replacement mode?

### Exercise 12 — Service VIP vs. Pod IP

A `payments` Service keeps its ClusterIP all week while backend Pods roll out three times.

Distinguish:

- Stability of **Service VIP/DNS**.
- Lifecycle of **Pod IP/UID**.
- Lifecycle of a **TCP connection**.
- Convergence time of **EndpointSlice/dataplane**.
- Why applications need idempotent retries and graceful shutdown.

### Exercise 13 — Post-Rollout Symptoms

A Deployment has three new `Ready` Pods, yet 2% of requests to the Service fail right after rollout. Error rates drop over a few minutes.

Propose hypotheses and verification steps covering:

- Client keep-alive and connections to terminating Pods.
- Pod readiness not reflecting dependency state.
- Delayed EndpointSlice/dataplane updates.
- External LB health check/caching.
- Conntrack/connection pools and timeouts.

**Avoid blaming all convergence issues on "`kube-proxy` needs a restart"** before checking evidence.

### Exercise 14 — Reviewing a Service Exposed to the Internet

A team wants to change a Service from ClusterIP to LoadBalancer for a demo. What will you require before approving?

- Environment, owner, and allowed IP scope.
- Authn/authz, TLS, and source restrictions.
- Firewalls/security groups, public DNS, LB controller/provider.
- Cost, rate limiting, observability, and rollback.
- Proof of working backend Pods/EndpointSlices/readiness.

Why does merely setting `type: LoadBalancer` not guarantee an instant working public endpoint?

### Exercise 15 — Practice from Lab Results

After completing the lab:

1. Record both Service names and their ClusterIPs.
2. List backend Pods and compare Pod IPs against EndpointSlices.
3. Query DNS for `demo-svc`.
4. Send 12 new HTTP connections and record observed backend hostnames; why don't all three Pods have to appear evenly?
5. Call `ClusterIP:80` directly, then backend `PodIP:8080`.
6. Explain why `demo-empty` has a VIP yet cannot forward yet.
7. Fix `demo-empty`'s selector in the lab manifest, apply, and verify EndpointSlice convergence.
8. Scale `backend-demo` to 0 **in the lab only**, observing the difference between Service existence and endpoint existence.
9. Scale back to 3, check readiness, and confirm requests recover.
10. Clean up the namespace/cluster only when certain it is yours.

### Exercise 16 — Designing a Troubleshooting Tree

Write a checklist of **at most 10 checks**, ordered from cheapest/least-privileged to deepest, for the scenario:

```text
Client Pod cannot reach http://inventory-api:8080
```

Your checklist must distinguish:

- DNS FQDN and `resolv.conf`.
- Service type/ports/selector.
- EndpointSlice conditions.
- Direct Pod IP and app listener.
- Direct Service VIP.
- NetworkPolicy/CNI/Node.
- `kube-proxy` vs. eBPF replacement.
- Traffic policies/conntrack.
- Required permissions for Node debugging.

Explain at which step it becomes appropriate to conclude "escalate to the dataplane team."

## 17. Myth-Busting: Common Wrong Inferences

**Wrong:** "A Service is a process listening on the ClusterIP."  
**Right:** ClusterIP is a logical address; the kernel dataplane or another implementation forwards traffic without a traditional userspace process listening on the VIP.

**Wrong:** "Every packet goes through the `kube-proxy` process."  
**Right:** `kube-proxy` normally programs kernel rules/virtual services, while the kernel handles packets.

**Wrong:** "`kube-proxy` resolves Service names."  
**Right:** cluster DNS normally handles resolution; `kube-proxy`/alternative dataplane forwards packets destined to the VIP.

**Wrong:** "Having a ClusterIP guarantees having backends."  
**Right:** EndpointSlices and eligible endpoints per Service/traffic policy are required.

**Wrong:** "Matching Pod labels means the app is listening on the port."  
**Right:** labels only satisfy selectors; readiness/ports/application execution are separate matters.

**Wrong:** "DNS returning the right VIP proves `kube-proxy` is healthy."  
**Right:** DNS and forwarding can fail independently.

**Wrong:** "No Kubernetes `iptables` chains means `kube-proxy` is broken."  
**Right:** the cluster may use `IPVS`, `nftables`, eBPF, or another setup; verify actual architecture.

**Wrong:** "No `kube-proxy` DaemonSet means the cluster lacks Service routing."  
**Right:** a dataplane replacement may be performing that function.

**Wrong:** "Services always balance every HTTP request evenly."  
**Right:** Services typically balance at L4/flow level; keep-alive and gRPC can pin to one backend.

**Wrong:** "Using `externalTrafficPolicy: Local` puts backends on every Node automatically."  
**Right:** the policy only restricts backend selection; Nodes without local endpoints may fail to serve.

**Wrong:** "Headless Services also have a VIP that `kube-proxy` load-balances."  
**Right:** headless `clusterIP: None` normally uses DNS to publish endpoint IPs directly.

**Wrong:** "`ExternalName` is a proxy to an external URL."  
**Right:** it is primarily a DNS alias; it neither terminates TLS nor rewrites Host/SNI.

**Wrong:** "When a Pod IP changes, existing Service connections move to the new Pod automatically."  
**Right:** Services preserve a stable entry point for **new** connections, while established connections hold state; clients must reconnect/retry.

**Wrong:** "Hand-editing `iptables` rules is a permanent fix for a wrong Service selector."  
**Right:** controllers reconcile API state; fix the Kubernetes object/application and verify health.

**Wrong:** "CNI always performs Service load balancing."  
**Right:** CNI/Pod networking and Service dataplanes are distinct responsibilities; some products integrate both.

## 18. Summary

A **Service** provides a stable network interface such as **ClusterIP:port**, while backend Pods can be created, deleted, and re-IP'd. Kubernetes maintains **EndpointSlices** to describe backends/conditions; cluster DNS lets clients resolve Service names; and **`kube-proxy` or an alternative dataplane** implements forwarding from the Service entry point to eligible backends.

In many clusters, `kube-proxy` acts as a **controller programming an in-kernel dataplane** via `iptables`, `IPVS`, or `nftables` depending on mode; it is **not an HTTP reverse proxy** and does not simply handle each packet in userspace. Some clusters use **eBPF-based Service load balancing** or other implementations, running without `kube-proxy` while still providing Service routing. Always **identify the actual dataplane before picking debugging tools**.

The packet path typically involves **DNS → VIP → endpoint selection → DNAT/routing/NAT state → Pod IP → response**. `externalTrafficPolicy`, `internalTrafficPolicy`, session affinity, readiness, and terminating endpoints alter eligible targets or source IP behavior. **An established TCP connection does not migrate to another backend simply because an EndpointSlice updates.**

When troubleshooting, inspect layer by layer: **name/namespace and DNS**, **Service selector/ports**, **EndpointSlice readiness**, **Pod IP/CNI/NetworkPolicy**, and only then **Service dataplane, NodePort/LoadBalancer, and conntrack**. An existing Service with zero endpoints, valid DNS with unready backends, or a gRPC channel sticking to one Pod can all be completely expected architectural behaviors—not necessarily `kube-proxy` bugs.

Safe operations begin with **desired state and real evidence**: fix manifests/selectors/Pod readiness when faults sit at the API or app layer, verify context and ownership, test data paths from clients, and avoid editing kernel rules or blindly disabling proxies. Mastering these boundaries helps deploy, monitor, and troubleshoot Kubernetes Services accurately, resiliently, and with minimal disruption.
