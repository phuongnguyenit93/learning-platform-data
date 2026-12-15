# Service, ClusterIP, NodePort, and LoadBalancer

> **Chapter:** Kubernetes Network Security  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Protecting network flows in distributed systems from segmentation, firewalls, VPNs, DNS, TLS/mTLS, and IDS/IPS to cloud ingress and Kubernetes.  
> **Focus:** Understanding Service discovery, Service VIPs, backend endpoints, the three Service types **ClusterIP – NodePort – LoadBalancer**, traffic paths and source IPs, and reducing the attack surface when exposing services.

## 1. The Problem Kubernetes Service Solves

An application running on Kubernetes typically consists of multiple Pods. Pods can be recreated during rollouts, replaced when a node fails, or assigned a new IP address when rescheduled. If a client connects directly to a **Pod IP**, the client must track which Pods still exist and whenever an address changes.

**Service** provides a stable logical access point to **a set of backend endpoints**, typically Pods whose labels match a selector. Clients connect using the **Service DNS name or ClusterIP address**; the Service forwarding mechanism routes connections to a corresponding endpoint based on the Service type and cluster implementation.

An example:

- Three Pods of the `inventory` application listen on TCP 8080 and carry the label **`app: inventory`**.
- The **`inventory`** Service exposes port 80, uses selector **`app: inventory`**, and forwards to port 8080.
- Clients inside the cluster call **`http://inventory.shop.svc.cluster.local:80`** without needing to know which specific Pod receives the request.
- If a Pod is replaced, Kubernetes updates the corresponding endpoint data; the Service enforcement mechanism adjusts forwarding accordingly.

**Key takeaway:** Service solves **service discovery and connection routing to backends**, but **is not a firewall, authentication system, mTLS policy, or mechanism that guarantees backend security**. The existence of a Service does not allow anyone to bypass Kubernetes NetworkPolicy, IAM, routes, WAF, or application authorization.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **Pod IP, ClusterIP, Node IP, public/private load balancer addresses**, and port types.
2. Explain how Service uses **selectors, EndpointSlices, kube-proxy, or alternative dataplanes** to select backends.
3. Choose appropriately between **ClusterIP, NodePort, and LoadBalancer** based on access needs and the threat model.
4. Analyze the **client → load balancer/node → Service → Pod** path, source IP, and NAT.
5. Understand the role and limits of **`externalTrafficPolicy`, `internalTrafficPolicy`, `loadBalancerSourceRanges`, and `allocateLoadBalancerNodePorts`**.
6. Author sample Service and NetworkPolicy YAML while avoiding confusing namespaces or Service types with a security boundary.
7. Audit network exposure, DNS/EndpointSlice/NetworkPolicy effectiveness, and troubleshoot safely.
8. Design observability, RBAC, auditing, IaC guardrails, and incident response when a Service is unintentionally exposed publicly.

## 2. Concepts That Must Be Distinguished

| Component | Role | Risk When Misunderstood |
|---|---|---|
| **Pod IP** | Network address of a Pod assigned by the CNI | Unstable after Pod replacement; not a public service port |
| **Node IP** | Address of a Kubernetes node | NodePort can expand the reachable surface on nodes |
| **Service** | API resource abstracting endpoints and a set of ports | Does not inherently protect the application |
| **ClusterIP** | Virtual IP allocated to a Service within the cluster service CIDR | Not reachable from the Internet by default, yet not an access control |
| **NodePort** | Port allocated on nodes to forward traffic to a Service | Does not inherently require an LB; nodes and firewalls must be protected |
| **LoadBalancer** | Service type requesting an implementation that provisions an external/out-of-cluster load balancer | Public/private depends on provider and config; no WAF/TLS by default |
| **EndpointSlice** | Resource storing endpoints and related metadata used for backend distribution | A Service with no ready endpoints generally cannot serve requests as expected |
| **Selector** | Mechanism for Service to automatically bind a set of Pods via labels | Overly broad or wrong selectors can route requests to the wrong Pods |
| **kube-proxy / CNI service dataplane** | Enforces Service forwarding on nodes or via an alternative dataplane | NAT, health, and policy implementations differ |
| **NetworkPolicy** | L3/L4 policy for Pods when supported by the CNI | Does not inspect users, JWTs, URLs, or automatically protect all traffic types |
| **Ingress / Gateway API** | API/controller managing entry by host/path/protocol | Not synonymous with `Service` type `LoadBalancer` |
| **Cloud network firewall/SG/NSG** | Controls network reachability to/from nodes and LBs | Must be combined with Kubernetes policies and IAM |
| **DNS/CoreDNS** | Resolves Service names to appropriate addresses | Name resolution locates a service; it does not replace TLS identity verification |

### 2.1. Three Addresses, Three Layers of Meaning

~~~text
Client Pod:          10.244.1.19       (illustrative Pod IP)
Inventory Pod:       10.244.2.25       (Pod IP can change)
Inventory Service:   10.96.20.10       (illustrative ClusterIP)
Worker Node:         10.0.2.11         (illustrative Node IP)
Cloud LB frontend:   203.0.113.20      (documentation example address)

Client calls ClusterIP/Service DNS; dataplane selects a Pod IP.
External clients may call LB frontend or NodeIP:NodePort
if networks, firewalls, routes, and Service policies actually permit it.
~~~

The ranges above are **illustrative only** and do not reflect any real cluster. Nodes may have multiple interfaces and both IPv4/IPv6; public LBs may return a hostname instead of a static IP.

## 3. Minimal Architecture: Service, Selector, and EndpointSlice

~~~mermaid
flowchart LR
    C[Client Pod] --> DNS[Cluster DNS]
    DNS --> S[Service inventory / ClusterIP]
    S --> D[Service dataplane kube-proxy or eBPF]
    D --> P1[Pod A app=inventory]
    D --> P2[Pod B app=inventory]
    D --> P3[Pod C app=inventory]
    SEL[Service selector app=inventory] -. Watches labels .-> ES[EndpointSlice controller]
    ES -. Backend list + readiness .-> D
~~~

Conceptual flow:

1. The Service resource defines **name, type, ports, selector**, and associated traffic policies.
2. The controller creates/updates **EndpointSlices** for Pods selected by the selector, along with addresses, ports, and appropriate endpoint conditions.
3. The cluster dataplane consumes Service + EndpointSlice state and distributes connections to backends.
4. Clients call the Service via **DNS name** or ClusterIP; the actual backend Pod is selected by routing/NAT or the dataplane.
5. When a rollout or reschedule replaces a Pod, the endpoint set changes; existing connections may continue or reset depending on protocol, NAT, runtime, and connection state.

### 3.1. Service Is Not an L7 Proxy by Default

In typical TCP/UDP cases, Service operates at the transport/network layer; it **does not inspect JWTs, HTTP paths, user IDs, or tenants** to make authorization decisions. If the application needs host/path routing, TLS termination, WAF, or authorization, an **Ingress/Gateway API controller, API gateway, service mesh, or the application itself** must provide it.

### 3.2. Not Every Service Requires a Selector

A Service **without a selector** can be configured with EndpointSlices created by another manager. This is useful for specialized endpoints, but increases audit responsibility: **who is allowed to create/modify EndpointSlices, and what are the backend addresses?** Do not assume a Service only forwards to properly labeled Pods if it lacks a selector.

## 4. Distinguishing port, targetPort, and nodePort

A Service typically includes these fields:

| Field | Example | Role |
|---|---|---|
| **`spec.ports[].port`** | 80 | Port on the Service itself that clients call |
| **`spec.ports[].targetPort`** | 8080 or port name `http` | Port on the backend endpoint/Pod |
| **`spec.ports[].nodePort`** | 31080 | Node port for `NodePort` or `LoadBalancer` Services with NodePort allocation |
| **`containerPort` in Pod** | 8080 | Metadata declaring a port in the container spec; does not open firewalls |
| **`protocol`** | TCP, UDP, or SCTP if supported | Protocol forwarded to the backend |
| **`name`** | `http` | Port name used for referencing, especially on multi-port Services |
| **`appProtocol`** | `http` or protocol hint | Protocol hint for controllers/ecosystem; **does not enforce auth/TLS** |

For example, **`port: 80, targetPort: 8080`** means clients call the Service on port 80, while the backend receives traffic on port 8080.

### 4.1. targetPort Can Be a Name

~~~yaml
# Illustrative snippet in Pod template:
containers:
  - name: api
    image: registry.example.invalid/inventory:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP

# Service can reference it:
ports:
  - name: http
    port: 80
    targetPort: http
    protocol: TCP
~~~

A named port resolves only when the endpoint defines a matching port name; **listing `containerPort` does not open a container port by itself**. The actual application must listen on the right address/port, and NetworkPolicy/CNI/firewalls must permit the traffic.

### 4.2. Do Not Misread Displayed Port Numbers

When accessing **`http://NODE_IP:31080`**, 31080 is the external NodePort; **`http://SERVICE_IP:80`** is the Service port; inside the Pod, the process listens on **8080**. A NetworkPolicy rule typically needs to evaluate the **destination port at the Pod** according to CNI behavior and NAT timing, rather than targeting NodePort 31080 and assuming the backend is blocked.

## 5. ClusterIP: Internal Access by Default

**ClusterIP** is the default Service type when none is specified. Kubernetes allocates a virtual IP from the cluster's Service CIDR; access via the Service DNS name or that IP is typically intended **for use from inside the cluster**.

~~~mermaid
flowchart LR
    A[Frontend Pod / Namespace web] -->|inventory.shop.svc.cluster.local:80| S[ClusterIP Service]
    S --> P1[Inventory Pod 1 :8080]
    S --> P2[Inventory Pod 2 :8080]
    X[Internet Client] -. No default direct path .-> S
~~~

### 5.1. ClusterIP Is Not a Guaranteed Security Boundary

- **ClusterIP does not provision a public LB or NodePort just by being ClusterIP**, yet clients with special network routes, VPNs, exposed pod/service networks, nodes, or environments with custom proxies **may reach it** under certain conditions.
- **Namespaces do not automatically block connections to Services in other namespaces.** If the CNI allows it and no NetworkPolicy or other control exists, a Pod in a `test` namespace can call a Service in `production`.
- **ClusterIP does not verify caller identity.** Any reachable workload can attempt to call the endpoint; the API still needs tokens, mTLS, service authorization, and appropriate network restrictions.
- **ClusterIP can front sensitive ports** (databases, Redis, admin APIs). Never treat this Service type as an excuse to skip NetworkPolicy and auth.

### 5.2. When to Choose ClusterIP?

- Internal APIs accessed by other Pods with no need for direct external exposure.
- Databases/queues serving only authorized workloads with NetworkPolicy.
- Backends behind an Ingress controller or Gateway API, where the ingress controller reaches internal Services.
- Services that should be exposed via a single API gateway behind a cloud LB instead of provisioning a separate LB per app.

**The default choice for backends not requiring direct access outside the cluster is ClusterIP**, paired with a controlled entry point in front if business requirements demand it.

## 6. NodePort: Exposing a Service on a Node Port

**NodePort** allocates a port on nodes to reach a Service, while still typically provisioning a corresponding ClusterIP. Kubernetes uses the **30000–32767** range by default, though cluster administrators can configure a different range on the API server.

Typical path:

~~~mermaid
flowchart LR
    C[Authorized client] -->|Node IP :31080| N[Node A / NodePort]
    N --> D[Service dataplane]
    D --> P1[Pod on Node A :8080]
    D --> P2[Pod on Node B :8080]
~~~

**Do not assume NodePort automatically exposes a Service to the Internet.** A NodePort might only be reachable from a private VPC/VNet, VPN, or management network. It becomes public if nodes have public IPs, firewall/cloud security groups open the port, and a route exists. Actual exposure must be verified using **node addresses, nodePort bindings, routes, cloud ACLs, and the CNI**.

### 6.1. Why Does NodePort Require Protection?

- The port can be handled across multiple nodes depending on Service proxy configuration; **every new node can expand the set of addresses accepting traffic**.
- Service does not automatically enforce MFA, OAuth2, or mTLS.
- Node and host firewalls / security groups may allow the port from overly broad sources.
- Observability tools monitoring only Ingress may miss traffic hitting a NodePort directly.
- If users have overly broad permissions to create/modify NodePort Services, they can create backend entry paths outside the WAF/API gateway architecture.

### 6.2. NodePort Does Not Mean Backend Pods Run on Every Node

A node receiving a NodePort connection can **forward to a Pod on another node** when traffic policy allows it. Thus, **a node without a local backend Pod** can still act as an entrypoint in normal mode. With **`externalTrafficPolicy: Local`**, behavior depends on whether a local endpoint exists.

### 6.3. nodePort and Configuration Limits

Kubernetes can auto-allocate a NodePort from the configured range, or you can specify an explicit **`nodePort`** if valid and unused. Port collisions or out-of-range values cause the Service to be rejected. **`nodePortAddresses`** in kube-proxy or equivalent dataplane settings can restrict which node addresses accept NodePort traffic; exact behavior and syntax depend on the environment.

## 7. LoadBalancer: Requesting a Controller to Provision an Out-of-Cluster Entry Point

**`type: LoadBalancer`** asks an integrated controller (cloud controller manager, load balancer controller, or another implementation) to provision an **address/hostname and traffic path to backends** according to the platform.

~~~mermaid
flowchart LR
    C[Internet / VPN / Partner Client] -->|LB frontend :443 or :80| LB[Cloud / On-prem LB]
    LB -->|NodePort or direct Pod depending on provider| D[Service dataplane / Backend]
    D --> P1[Pod inventory-1]
    D --> P2[Pod inventory-2]
    K[Kubernetes Service type LoadBalancer] -. Requests controller .-> LB
    F[Cloud firewall / SG / ACL] -. Restricts sources and ports .-> LB
~~~

**A LoadBalancer Service does not automatically guarantee:**

- That it is **private/internal**: many cloud integrations provision a **public/external** LB unless internal settings are specified.
- That it includes **WAF**, API authentication, or TLS termination.
- That it has **no NodePort**: many implementations still allocate NodePorts as backends, although direct-to-Pod/IP modes exist where supported by the controller.
- That it gets a public IP immediately: local environments or clusters without a controller may remain at **`EXTERNAL-IP: pending`**.
- Identical source-IP preservation, health check, and routing behavior across cloud providers.

### 7.1. Public vs. Private LB Is a Distinct Choice

A public LB uses an Internet-routable frontend suited for intentionally public endpoints. A private/internal LB uses an address inside a VPC/VNet/on-prem network, typically for clients over private networks, VPNs, or interconnects. However, **a private LB still requires firewalls, IAM, and mTLS/app authorization**—do not assume "it's private, so anyone can call it."

**Internal LB configuration mostly relies on provider-specific annotations or controller-specific mechanisms**; there is no single portable annotation across AWS, Azure, Google Cloud, MetalLB, and every other implementation.

### 7.2. Controllers Also Mutate Cloud Resources

Creating or updating a LoadBalancer Service can trigger **cloud API mutations**: provisioning frontends, backend pools, health checks, rules, or security groups. Therefore, permissions to create **`Service` type `LoadBalancer`** inside the cluster and **the cloud controller's IAM** are part of the threat model. A Kubernetes principal allowed to create a Service may lack direct cloud IAM, yet the controller **can make cloud changes under its own identity**.

## 8. Comparison Table: ClusterIP – NodePort – LoadBalancer

| Attribute | ClusterIP | NodePort | LoadBalancer |
|---|---|---|---|
| Primary purpose | Internal logical entry point | Entry via node ports | Entry via controller-managed LB |
| Typical ClusterIP | Yes | Yes | Yes |
| NodePort | No | Yes | Usually yes; allocation can be disabled if supported |
| External frontend | Not created by this type | `NodeIP:nodePort` when reachable | LB IP/hostname if provisioned by controller |
| Internal Service DNS | Yes | Yes | Yes |
| Default Internet exposure | No | Not automatic; depends on node/network | May be public depending on provider/defaults |
| Requires cloud LB controller | No | No | Requires suitable LB implementation |
| Backend routing | Service dataplane | Service dataplane | LB + dataplane or direct Pod |
| Default TLS/WAF/AuthN | No | No | No |
| Client IP restriction | Via network/policy | Node FW/SG + policy | LB firewall/source ranges + policy |
| Primary risk | Cross-namespace lateral access | Node-level exposure / ingress bypass | Unintended public LB, cost/routes/ACLs |
| Best suited for | Internal services | On-prem/lab, backend for LB/ingress | Services needing dedicated external entrypoints |

**This is a connectivity comparison, not a security ranking.** A ClusterIP can be accessed without authorization by another Pod; a LoadBalancer can be well-secured with proper private scope, WAF, mTLS, and firewalls; a NodePort can make sense in a tightly engineered infrastructure.

## 9. Sample YAML 1 — ClusterIP Service for an Internal API

Assume namespace **`shop`** already exists and three Pods carry **`app: inventory`**, with the app listening on TCP 8080. The manifest below creates only the Service, **not the Pods**.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
  labels:
    app.kubernetes.io/name: inventory
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Expected result: a Service VIP and DNS name such as **`inventory.shop.svc.cluster.local`** (if the cluster domain is **`cluster.local`**). Proper name resolution **does not prove the backend has ready endpoints or that the app authenticates clients**.

### 9.1. What to Verify

- **`kubectl get svc -n shop inventory -o wide`**: type, ClusterIP, port, selector.
- **`kubectl get endpointslices -n shop -l kubernetes.io/service-name=inventory`**: are endpoints present?
- Do Pods actually carry **`app: inventory`**, and are Pods **`Ready`**?
- Is the container listening on 8080 and handling requests properly?
- Does NetworkPolicy allow the **exact caller namespace/pod** and backend port?

### 9.2. Selectors Must Be Narrow Enough

If staging or admin Pods in the same namespace also carry **`app: inventory`**, an overly broad selector can route requests unintentionally. Design labels with appropriate **`component`, `environment`, or `instance`** keys, and pair them with **admission policies/RBAC** protecting label modifications and Pod creation. Selectors are not a standalone authorization layer.

## 10. Sample YAML 2 — Scoped NodePort for a Lab Environment

The example below uses the same Pod selector to create a separate Service in a lab environment. Run this only on a managed cluster; **do not open ports on public firewalls for this demo**.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-nodeport
  namespace: shop
spec:
  type: NodePort
  selector:
    app: inventory
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
      nodePort: 31080
~~~

Typical flow:

~~~text
Client -> NODE_IP:31080 -> Service dataplane
       -> PodIP:8080 (Pod may reside on a different node)
~~~

If **`31080`** is already in use or outside the cluster's NodePort range, the manifest is rejected. A NodePort Service still typically gets **`ClusterIP:80`** for in-cluster Pods. **Never add a default firewall allow for `0.0.0.0/0` or `::/0` to NodePorts.**

### 10.1. Static vs. Auto-Allocated Port?

Letting Kubernetes auto-allocate a NodePort is usually simpler for automation. Fixed ports help when integrating external firewalls or LBs, but require **maintaining a port registry to prevent collisions**. The default range may be split between dynamic and static allocation depending on configuration and version; do not assume a static threshold without checking the actual API server settings.

## 11. Sample YAML 3 — LoadBalancer and Allowed Sources

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-lb
  namespace: shop
  # Add provider-specific metadata.annotations if an internal LB is needed.
  # There is no single portable internal-LB annotation across all providers.
spec:
  type: LoadBalancer
  selector:
    app: inventory
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
  loadBalancerSourceRanges:
    - 192.0.2.0/24
~~~

**`192.0.2.0/24` is a TEST-NET range reserved for documentation.** In real environments, the source list must contain **approved CIDRs**, accounting for IPv6 and proxy/NAT paths; this example **does not provide live connectivity** from that address. Enforcement mode and support for **`loadBalancerSourceRanges`** depend on the controller, dataplane, and cloud firewall; **verify actual enforcement** rather than assuming presence in YAML guarantees it.

### 11.1. Why Is This Configuration Not Production-Ready?

- No provider-specific **internal LB** configuration is set, so it cannot be assumed private.
- Frontend uses plaintext HTTP port 80 with **no TLS**; sensitive apps need TLS at the right point plus mTLS/identity where needed.
- No WAF, API gateway, rate limiting, or authorization; LoadBalancer does not provide these.
- No NetworkPolicy, owner metadata, admission policy, monitoring, logging, or change approval.
- Does not guarantee backend Pods are reachable only via the LB; ClusterIP, NodePort, or other paths may still exist.

### 11.2. If the Cluster Lacks a LoadBalancer Implementation

The Service may remain at **`EXTERNAL-IP: pending`**, while ClusterIP/NodePort still exist per the Service spec. Bare-metal environments may use implementations such as MetalLB or dedicated LB appliances, but must manage **address pools, BGP/L2 advertisements, external routing, and firewalls**. Do not misinterpret `pending` as an application bug.

## 12. A Service Can Be Reached via Multiple Paths

With `NodePort` or `LoadBalancer`, the Service type usually **adds an entry path** rather than removing internal ones.

~~~mermaid
flowchart TB
    IN[Pod in cluster] -->|Service DNS / ClusterIP| S[Service inventory]
    EXT[Private network client] -->|NodeIP:NodePort if reachable| NP[Node Port]
    PUB[Internet/Partner Client] -->|LB frontend if allowed| LB[LoadBalancer]
    NP --> S
    LB --> S
    S --> P[Inventory Pods]
~~~

### 12.1. Security Implications

If a WAF is placed only in front of the **LoadBalancer**, yet NodePorts remain open to nodes in the cloud firewall, a client with direct access to **`NodeIP:NodePort`** can bypass the WAF. Inventory **every entry path**: Ingress/Gateway API, LoadBalancer, NodePort, Pod `hostNetwork`/`hostPort`, `port-forward`, `externalIPs`, private connectivity, and any other proxies.

### 12.2. Do Not Confuse Kubernetes Service Type with Internet Policy

A `LoadBalancer` Service might have only a private frontend; a `NodePort` Service might be publicly reachable if nodes have public IPs and open ACLs; a `ClusterIP` might be reachable to privileged clients over VPN/routes. The type name alone is **insufficient** to assess exposure.

## 13. Service DNS and Cross-Namespace Access

Kubernetes DNS typically generates names of the form:

~~~text
<service>.<namespace>.svc.<cluster-domain>

Example, if cluster domain = cluster.local:
inventory.shop.svc.cluster.local

Within the same namespace shop:
inventory

From namespace web:
inventory.shop
inventory.shop.svc.cluster.local
~~~

### 13.1. DNS Is Not Access Control

A Pod knowing **`inventory.shop.svc.cluster.local`** does not mean it is permitted to connect if NetworkPolicy, CNI policies, or firewalls block it. Conversely, a Pod can call a ClusterIP directly without querying DNS; **blocking DNS does not equal blocking data access to the service**.

### 13.2. Endpoints and DNS Must Both Be Checked

Failures can occur at multiple layers:

1. DNS fails to resolve the Service name due to CoreDNS/kube-dns, search domains, or client config.
2. DNS resolves the ClusterIP correctly, but **the Service has no endpoints** due to selector or readiness issues.
3. Endpoints exist, but the app is not listening on `targetPort` or NetworkPolicy drops packets.
4. Connections reach the backend, but the app returns `401`/`403`/`404`/`500`; this is the HTTP/auth layer.
5. Headless Services return endpoint IPs directly rather than a standard ClusterIP VIP.

### 13.3. CoreDNS Is Also a Workload Requiring Protection

In a cluster with **default-deny egress NetworkPolicy**, Pods typically need DNS access to the actual DNS system on TCP/UDP 53 if using CoreDNS/kube-dns. Identify the exact DNS Pods/namespace and compatible CNI policy; do not open egress to **the entire `kube-system` namespace or all Pods** just to keep DNS working.

## 14. Selector, EndpointSlice, and Readiness

A Kubernetes Service typically identifies backends via a **selector**, while **EndpointSlices** store addresses, ports, and associated readiness conditions.

| Component | What to Check | Consequence if Misconfigured |
|---|---|---|
| **Service selector** | Which labels are matched? | No backends or wrong Pods selected |
| **Pod labels** | Consistent with workload/owner? | Routes traffic through unintended Pods |
| **Readiness probe** | Is the Pod `Ready` to serve? | Endpoint may not be selected to receive requests |
| **EndpointSlice** | Addresses, ports, endpoint conditions, node | Load balancing cannot find backends |
| **Target port** | Does the container have a matching listener? | Connection refused or timeout |
| **Terminating endpoints** | How are endpoints shutting down/draining? | Connection draining or rollouts may error |
| **Topology/node placement** | Is a Pod on the receiving node when policy is `Local`? | Nodes without local endpoints cannot serve |

### 14.1. Readiness Is Not Security Validation

A readiness probe indicates that a Pod satisfies serving conditions defined by the app/controller. It does not prove the Pod is free of malware, authorized to access data, or holding valid authentication certificates. Combine **image provenance, admission, runtime security, NetworkPolicy, mTLS, and application authorization**.

### 14.2. Changing One Label Can Redirect a Service

If a principal has unauthorized permission to modify Pod labels or EndpointSlices, it can alter where traffic is routed. Investigating a "Service pointing to the wrong backend" requires **Kubernetes audit logs and RBAC** alongside network logs. Restrict **`create`/`update`/`patch`** on Services, Pods, and EndpointSlices by role.

### 14.3. EndpointSlice Is Not a Proxy

EndpointSlice is **endpoint discovery data**, not an inline proxy receiving client connections. The dataplane/connections choose endpoints based on Service data, policy, and implementation. For selectorless Services, EndpointSlices can be managed manually by an authorized controller; ensure backend addresses come from a trusted source.

## 15. Service Dataplane: kube-proxy, nftables, IPVS, and eBPF

When a Service uses a VIP, Kubernetes does not necessarily run a dedicated reverse-proxy process per Service. Nodes can use **kube-proxy** to program kernel rules, or an **alternative CNI/dataplane** that handles Service load balancing.

### 15.1. Common Implementations

| Implementation Type | Concept | Caveats |
|---|---|---|
| **iptables** | Kernel rules pick backends, NAT/forwarding | Conntrack, rule scale, NAT timing relative to NetworkPolicy |
| **IPVS** | Kernel virtual servers and schedulers | Support/configuration varies by cluster version |
| **nftables** | Dataplane using nftables where supported/configured in kube-proxy | Do not assume all distros support or enable it identically |
| **eBPF CNI** | Dataplane/eBPF replaces or augments Service forwarding | SNAT, source IP, and policy semantics vary by vendor/CNI |
| **Cloud/controller-specific** | LB targets node or Pod endpoints directly | Check health, routes, controller IAM, and backend mode |

**Do not use a single iptables model to explain every cluster.** Kubernetes version, kube-proxy configuration, CNI, cloud provider, host firewall, and overlay/underlay all affect the real packet path.

### 15.2. New vs. Existing Connections

A TCP connection picks a backend when established; multiple HTTP requests over a single keepalive or HTTP/2 connection may hit **the same Pod** rather than round-robining per HTTP request. When backends rotate or a Pod dies, **conntrack/session state** can cause resets or failover delay; **Service does not guarantee zero downtime** without proper app draining, readiness, and termination handling.

### 15.3. Load Balancing Is Not Always Evenly Distributed

Distribution depends on implementation, session affinity, connection reuse, topology preferences, health, and traffic policies. Never assume `N` replicas means each Pod receives exactly `1/N` of requests.

## 16. Traffic Paths and NAT/SNAT: Why Does the Source IP Change?

An external client calling a Service may traverse **cloud LB → node → Pod**, with multiple hops potentially rewriting source or destination addresses. In certain Service networking modes, **SNAT** causes the Pod to see the node's or proxy's IP instead of the original client IP.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client 198.51.100.44
    participant L as External LB
    participant N as Node + Service dataplane
    participant P as Backend Pod
    C->>L: TCP to LB frontend
    L->>N: Forward to NodePort or backend
    N->>P: NAT/forward per traffic policy
    P-->>N: Response
    N-->>L: Reply via NAT/route path
    L-->>C: Client response
~~~

### 16.1. Three Distinct Sources May Be Observed

- **Socket source IP** at the Pod may be the client IP, node IP, or LB IP depending on the path.
- **`X-Forwarded-For`/`Forwarded`** are meaningful only with an L7 proxy that sets/forwards headers and a **trusted proxy chain**.
- **mTLS identity and token/user identity** belong to the authentication layer and cannot be inferred from the socket IP.

**Never use a client-supplied IP in an HTTP header as proof of user identity.** For API access control, verify tokens/mTLS and scopes independently of the network client IP. For investigations, correlate LB logs, proxy logs, Kubernetes Service/endpoints, and firewall flow telemetry.

### 16.2. Read Logs at the Right Observation Point

A firewall in front of the LB sees the client IP; a Pod may see the node IP. Two logs showing different source IPs do not necessarily contradict each other. Use **request ID / trace ID, timestamps, LB connection logs, service name, backend Pod IP, and NAT context** to correlate them.

## 17. externalTrafficPolicy: Cluster vs. Local

For **`NodePort`** and **`LoadBalancer`** Services, **`externalTrafficPolicy`** defines how external traffic arriving at supported entry points is routed.

| Value | High-Level Behavior | Impact |
|---|---|---|
| **`Cluster`** (common default) | Receiving node can forward traffic to backends on other nodes | Broader distribution; source IP may be SNATed depending on implementation |
| **`Local`** | Receiving node forwards external traffic only to eligible local endpoints | Can preserve client source IP through node dataplane; nodes without local backends do not serve as in `Cluster` mode |

### 17.1. `externalTrafficPolicy: Local` Does Not Automatically Preserve "Real IP" in Every Architecture

If an **L7 proxy/CDN** or SNATing LB sits in front of the nodes, the Pod will still see the proxy/LB IP. **`Local` only affects part of the in-cluster traffic path**; it does not undo earlier NAT.

### 17.2. The Zero Local Endpoints Problem

If an LB sends traffic to a node with no local backend Pod in **`Local`** mode, requests can fail. The LB implementation must use appropriate **health checks and endpoint/node readiness** to route only to eligible nodes. During Pod rescheduling, rolling deploys, or autoscaling, the set of healthy nodes changes dynamically.

### 17.3. LoadBalancer Health Checks

Some LB Services use **`healthCheckNodePort`** when **`externalTrafficPolicy: Local`**, as supported by Kubernetes/the provider. Not all LBs perform health checks identically, and health check ports should not be opened to the entire Internet if only cloud health probes need access. Review security groups, source CIDRs, and provider-specific health check logic.

### 17.4. Local Mode Can Cause Imbalance

If Node A hosts 3 Pods and Node B hosts 1 Pod, an LB distributing evenly per node **does not necessarily** distribute load evenly per Pod. Monitor per-node/per-pod traffic, zone distribution, and HPA rather than enabling `Local` for an imagined performance gain.

## 18. internalTrafficPolicy and Internal Traffic Distribution

**`internalTrafficPolicy`** can steer in-cluster traffic using values such as **`Cluster`** (cluster-wide) or **`Local`** (node-local endpoints only) where supported by Kubernetes.

### 18.1. Using Local for Internal Traffic

- Can reduce cross-node hops for caches/agents or optimize locality.
- **If a node has no eligible local endpoint**, Service traffic on that node may have no selectable backend; clients can see errors even while the Service has endpoints on other nodes.
- Do not treat `Local` as **authorization**. A Pod may have other paths to backends depending on network policies; `Local` is strictly a distribution preference.
- Validate alongside **readiness, autoscaling, topology spreading, and failure domains**.

### 18.2. Topology Preferences Differ from Security Policy

Node/zone locality features and traffic hints optimize locality and performance, but should not be viewed as **hard enforcement keeping traffic within a subnet or zone**. True network constraints require **CNI policy, routing/firewalls, and workload authorization**.

## 19. Advanced LoadBalancer Options: NodePort Allocation, Class, and Source Ranges

### 19.1. allocateLoadBalancerNodePorts

A standard LoadBalancer Service may have NodePorts allocated by Kubernetes. Setting **`spec.allocateLoadBalancerNodePorts: false`** can be used with LB implementations that route **directly to Pods** or do not need NodePorts.

~~~yaml
# Illustrative spec snippet; use only with controllers supporting direct routing.
spec:
  type: LoadBalancer
  allocateLoadBalancerNodePorts: false
  selector:
    app: inventory
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

**Limitations:**

- If the controller still requires NodePorts, disabling NodePort allocation can break the LB.
- If **NodePorts were already allocated before changing the field**, setting it to `false` does not automatically remove existing `nodePort` values; Service ports/configuration must be updated deliberately per platform guidance.
- Never equate **no NodePort = secure**: the LB can still be public, and Pod endpoints may have other paths.

### 19.2. loadBalancerClass and Controller Ownership

In clusters with multiple LB controllers, **`spec.loadBalancerClass`** specifies which implementation handles the Service. It determines **who fulfills the LB request** and, per Kubernetes semantics, generally cannot be mutated once set. Verify that the controller actually manages that class, check controller IAM, public/internal defaults, and cleanup behavior upon Service deletion.

### 19.3. loadBalancerSourceRanges

Specifies **allowed source CIDRs** for LB clients where supported by the implementation. However:

- Enforcement may happen at cloud firewalls, node rules, or another layer depending on the controller.
- NAT/proxies in front of the LB can cause the observed source address to differ from the original client.
- Must cover and test **both IPv4 and IPv6** if the service is dual-stack.
- Never use source IP lists as a replacement for **mTLS, OAuth/JWT, API scopes, and application authorization**.
- Audit both LB public endpoints and **NodePort bypass paths**.

### 19.4. Avoid Arbitrary loadBalancerIP or Address Annotations

Assigning static IPs, choosing address pools, creating internal LBs, or scoping subnets is usually **provider/controller-dependent**. **`spec.loadBalancerIP`** lacks portable semantics across implementations and is deprecated in modern Kubernetes; use controller-supported mechanisms and review before deploying.

## 20. Dual-Stack IPv4/IPv6 and Exposure Scope

A Kubernetes cluster may support **IPv4-only, IPv6-only, or dual-stack**. A Service can use **`ipFamilyPolicy`** and **`ipFamilies`** per cluster configuration and receive multiple ClusterIPs if dual-stack is provisioned.

~~~yaml
# Illustrative spec snippet: requires a dual-stack-enabled cluster.
spec:
  type: ClusterIP
  ipFamilyPolicy: PreferDualStack
  selector:
    app: inventory
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
~~~

**`PreferDualStack`** does not guarantee two addresses are always allocated in every cluster; inspect actual **`spec.ipFamilies`**, **`spec.clusterIPs`**, and CNI/DNS status.

### 20.1. Check Both Address Families

| Component | IPv4 | IPv6 |
|---|---|---|
| NodePort bind/route | Node IPv4, security group/host firewall | Node IPv6, security group/host firewall |
| LoadBalancer frontend | IPv4 address/hostname | IPv6 frontend and policy if provider supports |
| Service VIP | IPv4 ClusterIP | IPv6 ClusterIP if allocated |
| DNS | A record | AAAA record |
| Source ranges | IPv4 CIDR | IPv6 CIDR |
| NetworkPolicy/`ipBlock` | IPv4 CIDR | IPv6 CIDR, implementation-dependent semantics |
| Backend Pod | Pod IPv4 | Pod IPv6 when supported by CNI/pod network |

**Protecting IPv4 does not automatically protect IPv6.** A LoadBalancer with a firewall blocking public SSH on IPv4 that provisions an unreviewed IPv6 frontend can create an unintended path. Include **both A/AAAA, IPv4/IPv6 routes, and rule parity** in test plans.

## 21. NetworkPolicy: Controlling Pod Traffic, Not Service Type

**Kubernetes NetworkPolicy** defines the **L3/L4** flows Pods are allowed to send or receive by namespace, pod labels, IP blocks, and ports. NetworkPolicy takes effect only when **the network plugin/CNI supports enforcement**; if the plugin does not enforce it, creating a NetworkPolicy object alone **does not protect traffic**.

### 21.1. Core Semantics

- By default, a Pod not isolated by any NetworkPolicy in a given direction is **not blocked by NetworkPolicy by default**.
- **Ingress isolation** occurs when a Pod is selected by an active policy covering `Ingress`; **Egress isolation** works similarly for `Egress`.
- For an isolated Pod, **allow rules from multiple NetworkPolicies combine as an additive union**; standard NetworkPolicy has no ordered deny/allow precedence.
- A Pod A → Pod B connection must satisfy **A's egress if A is egress-isolated**, and **B's ingress if B is ingress-isolated**.
- Standard NetworkPolicy does not inspect HTTP paths, JWTs, user accounts, TLS certificates, or application actions.
- CNI/vendor extensions such as **GlobalNetworkPolicy, FQDN policies, or L7 policies** are not portable features of standard Kubernetes NetworkPolicy.

### 21.2. Default Deny Is Not a Single Cluster-Wide Click

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy selects all Pods in namespace **`shop`** without declaring any allow rules, thereby requesting denial of both ingress and egress under NetworkPolicy semantics if enforced by the CNI. **Applying it directly to production can break DNS, APIs, metrics, readiness probes, management tools, and business flows.** Apply only through tested rollouts, canaries, and mandatory allowlists.

### 21.3. NetworkPolicy Should Target Pods, Not Rely Solely on Service VIPs

To permit access to the **`inventory` Service**, write rules matching **backend `inventory` Pods** and **caller Pods/namespaces** whenever possible, rather than relying solely on **`ipBlock`** for the ClusterIP. NAT (DNAT/SNAT) and policy evaluation order can differ by CNI, causing Service-VIP-based rules to behave unexpectedly.

### 21.4. Remember to Check Node-Originated Traffic

Traffic between **node/host processes** and Pods, `hostNetwork` Pods, health checks, kubelet, and management mechanisms may receive special handling depending on the CNI/implementation. **Do not use standard NetworkPolicy to claim all node-origin or host-network traffic is blocked.** Host firewalls, cloud security groups, admission/security policies, and live path tests are required.

## 22. Sample YAML — Allowing Only Orders to Call Inventory

Assume:

- Namespace **`shop`** exists; caller Pods carry **`app: orders`**.
- Target Pods carry **`app: inventory`** and listen on TCP 8080.
- Service **`inventory`** has **`port: 80, targetPort: 8080`**.
- The CNI supports NetworkPolicy.

### 22.1. Inventory Ingress Policy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-allow-orders
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders
      ports:
        - protocol: TCP
          port: 8080
~~~

This policy isolates ingress for **`inventory` Pods** (assuming no other ingress policy applies), allowing traffic only from **`app: orders` Pods in the same namespace** to TCP 8080; traffic from other Pods is only permitted if another NetworkPolicy allows it or a CNI/node-specific exception applies.

**Important:** another Pod able to change its label to **`app: orders`**, or a user permitted to create Pods or patch labels in the namespace, can abuse label-based source matching. NetworkPolicy label selectors must be paired with **Kubernetes RBAC, admission, namespace ownership, and workload identity**.

### 22.2. Orders Egress Policy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-inventory
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
~~~

If a default-deny egress policy is active, Orders Pods can only reach egress routes allowed **by NetworkPolicy**, so **DNS and other dependencies still need explicit allow rules**. Actual behavior also depends on the CNI and any additional policies.

### 22.3. Controlled DNS Allow

~~~yaml
# Example must be ADJUSTED to match the specific cluster's DNS labels and topology.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-cluster-dns
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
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

**Not every cluster uses DNS Pod label `k8s-app: kube-dns`.** NodeLocal DNSCache may run on a node-local address or host network and require a different allowance. Identify the real DNS endpoints and check your cluster's NetworkPolicy/CNI behavior; do not blindly open all egress to **`kube-system`**.

### 22.4. Why This Policy Alone Does Not Secure the Application

- **`Orders`** may be allowed at the IP/port layer while the current user is unauthorized to view the data.
- **`inventory` Pods** may serve unencrypted HTTP or lack mTLS where the trust path requires it.
- **`NodePort`/`LoadBalancer`** may create paths from outside the cluster; network policies must be tested against actual sources/NAT.
- **Default-deny ingress** does not replace blocking direct-to-node access or cloud firewalls at the right boundary.
- Application **egress** may still reach other networks via additional CNI policies, `hostNetwork`, or node routing permissions depending on the environment.

## 23. NetworkPolicy with Ingress Controller and LoadBalancer

When Internet clients connect:

~~~text
Client -> WAF/Cloud LB -> Ingress Controller Pod
       -> Service ClusterIP -> Backend Pod
~~~

In such an architecture:

1. **Cloud firewall/LB** restricts sources/ports to the ingress controller and handles TLS/edge behavior.
2. **Ingress controller** validates host/path, TLS, and applicable policies.
3. **Backend ingress NetworkPolicy** permits traffic only from **ingress controller Pods** in the designated namespace, not from all Pods.
4. **Backend application** enforces AuthN/AuthZ and may use **mTLS** between proxy and backend as required.
5. **Ingress controller egress** to backends must be allowed if the controller is egress-isolated.
6. **DNS, tracing/logging, and service discovery** must be accounted for in policies so operational flows are not broken.

### 23.1. When Traffic Flows Directly via a LoadBalancer Service

With a LoadBalancer Service pointing directly to Pods, **the source seen by the CNI** depends on LB SNAT or direct-to-pod mode. A policy permitting only direct client IPs or only node IPs **may behave differently than expected**. Test on your live CNI and controller rather than copying NetworkPolicy templates from another environment.

### 23.2. Do Not Open Backend Ingress to an Entire Namespace Just Because the Proxy Shares It

If a namespace contains multiple Pods, a **`namespaceSelector`-only** rule can allow non-ingress Pods in that namespace to call the backend. Match both **trusted namespace and Pod labels** appropriately, isolate the ingress namespace, and restrict label modification permissions.

## 24. Ingress, Gateway API, API Gateway, and Service LoadBalancer

These concepts are related but operate at different abstraction layers:

| Component | Function | Typical Use Case |
|---|---|---|
| **Service ClusterIP** | Routes a TCP/UDP/... destination to backends | Internal backends |
| **Service NodePort** | Port on nodes forwarding to a Service | Bare metal or backend for proxies/LBs |
| **Service LoadBalancer** | Requests a controller to provision an external/internal LB frontend | Services requiring a dedicated LB |
| **Ingress** | Describes HTTP/HTTPS host/path routing for an Ingress controller | Exposing multiple backends through one edge |
| **Gateway API** | Gateway/Route/GatewayClass model with controller and role separation | Edge/mesh architectures with rich route policies |
| **API gateway** | Product/application layer managing auth, quotas, policy, observability, routing | APIs needing AuthN/AuthZ, throttling, logs |
| **Service mesh** | Inter-workload connectivity and policy, often including mTLS/authorization | East–west service-to-service traffic |

An **Ingress controller** can be exposed via a **`LoadBalancer` Service**; the controller receives HTTP, selects a route, and calls **`ClusterIP` Services**. The mere presence of an **Ingress** resource creates no dataplane without a matching controller.

### 24.1. Ingress Routing Example

~~~yaml
# Illustrative; requires a working Ingress controller and valid TLS Secret.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-api
  namespace: shop
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - api.example.com
      secretName: shop-api-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /inventory
            pathType: Prefix
            backend:
              service:
                name: inventory
                port:
                  number: 80
~~~

**Do not assume the snippet above enables WAF, auth, or rate limiting.** An Ingress resource declares routing and TLS references; security posture depends on the Ingress controller, policies, secrets, LB layer, and NetworkPolicy. If the same app still has a public NodePort, clients can bypass Ingress entirely.

### 24.2. Gateway API and Platform/App Separation of Duties

Gateway API helps separate **Gateway ownership** (platform team) from **Route ownership** (app team) via `ReferenceGrant`/`allowedRoutes`/namespace policies, though the controller and version still matter. Do not grant every app developer permission to modify Gateway listeners or cross-namespace references just because they can create `HTTPRoute` objects.

## 25. Headless Service, ExternalName, externalIPs, and Secondary Paths

Beyond the three primary types, several variants and extensions significantly affect connectivity and security.

### 25.1. Headless Service — `clusterIP: None`

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: database-peer
  ports:
    - port: 5432
      targetPort: 5432
~~~

A Headless Service has no standard **virtual ClusterIP**; DNS can return **endpoint addresses** directly so clients choose peers. It is useful for StatefulSets/peer discovery, not as a security boundary. Access to **Pod IPs, network policies, and app authentication** still must be controlled.

### 25.2. ExternalName

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: external-report
  namespace: shop
spec:
  type: ExternalName
  externalName: reports.partner.example
~~~

**`ExternalName` does not operate as a kube-proxy LB**: DNS returns an alias/CNAME per convention; Kubernetes does not open connections or act as a TLS proxy to the endpoint. **`Host`/SNI/certificate identity** may not match the Service name the client called; inspect application behavior and never disable hostname verification. If users can create/modify `ExternalName` Services, evaluate DNS redirection, SSRF/service discovery abuse, and egress policy risks.

### 25.3. externalIPs

A Service can declare **`spec.externalIPs`** depending on configuration. Kubernetes **does not automatically allocate or manage external routing for these IPs**; when traffic to an external IP reaches a node/dataplane, the Service may handle it per supported mechanisms.

**This is an easily overlooked exposure path when auditing ClusterIP/NodePort/LoadBalancer.** Restrict **`externalIPs`** via admission policies and protect routes/firewalls rather than relying solely on Service type to conclude there is only one entry point.

### 25.4. hostPort, hostNetwork, and port-forward

- **`hostPort`** or **`hostNetwork`** ties an application closely to node networking; **they are not Service types** yet can create node entry paths outside Ingress policies.
- **`kubectl port-forward`** opens a tunnel for authorized users; Kubernetes API **`pods/portforward`** permissions and control-plane access must be restricted, and it must never be used as proof that Service networking is reachable.
- Port-forward traverses the control plane/kubelet with semantics distinct from the Service data path and NetworkPolicy; **do not treat a successful `port-forward` as proof that NetworkPolicy allows normal application traffic**.

## 26. TLS, mTLS, Identity, and Authorization for Kubernetes Services

A **`ClusterIP`, `NodePort`, or `LoadBalancer`** Service does not provide TLS/mTLS by default. Nor does it validate OAuth2 tokens, API keys, session cookies, or data permissions.

### 26.1. Common Protection Models

| Connection Path | Controls |
|---|---|
| **Internet → CDN/WAF/Gateway** | HTTPS/TLS, DNS, WAF, rate limiting, API auth |
| **LB → Ingress controller** | Network ACL/SG, designed TLS mode, trusted proxy headers |
| **Ingress → Backend Service** | NetworkPolicy, TLS/mTLS if required, backend AuthZ |
| **Service A → Service B** | Service identity/mTLS, L3/L4 NetworkPolicy, service authorization |
| **Backend → Database** | Egress allowlist, DB TLS/auth, scoped credentials, query permissions |
| **Node → control plane/metadata** | Node IAM, kubelet/API RBAC, metadata endpoint protection |
| **Monitoring/health checks** | Least-privilege endpoints, source restrictions, no secret leakage |

### 26.2. Service DNS Does Not Prove Server Identity

When a client connects to **`inventory.shop.svc.cluster.local`**, the TLS client must verify that the server certificate presents a **matching identity** or use a workload identity such as a **SPIFFE ID** with an appropriate validator. **ClusterIP and Service DNS only provide routing and name lookup**, not certificate verification, trust domain validation, or mTLS policy.

### 26.3. Client IP Behind a Proxy Does Not Replace User Identity

With **`externalTrafficPolicy: Local`**, source IPs may be preserved to the Pod on certain paths, yet **`X-Forwarded-For` still requires a trusted proxy chain** and **user authorization still requires token/session/permission checks**. Never grant admin API privileges just because a request appears to originate from a VPC IP.

### 26.4. Where Does TLS Terminate?

Know whether TLS terminates at the **cloud LB, ingress, gateway, or application**, and whether the segment from that point to the backend is encrypted and authenticated. **TLS at the LB frontend does not equal end-to-end encryption** if the backend hop is plaintext.

## 27. Kubernetes RBAC, Admission, and Cloud IAM: Who Can Expose a Service?

Securing Services is more than choosing **`type: ClusterIP`**; you must govern who can **create, modify, or delete Services** and their underlying infrastructure.

### 27.1. Permission to Edit a Service Is Permission to Alter Network Architecture

A principal permitted to create or edit Services can:

- Change **`ClusterIP` → `NodePort`/`LoadBalancer`** where allowed by the API and supported by controllers, introducing unintended entry points.
- Modify **`ports`, `selector`, `externalIPs`, `loadBalancerSourceRanges`, or `externalTrafficPolicy`**.
- Add annotations causing a cloud controller to provision a **public LB** instead of an internal LB.
- Point a Service to **different Pod labels**, redirecting traffic.
- Delete a Service, causing an outage or removing a routing control another API relies upon.

### 27.2. RBAC Does Not Constrain Service Spec Fields Directly

Standard Kubernetes RBAC grants permissions by **API group, resource, verb, namespace, or specific resource names**. It has no built-in permission meaning **"allowed to create ClusterIP but forbidden from creating LoadBalancer"** based on Service type fields.

To restrict Service contents, combine RBAC with **admission controls** such as **ValidatingAdmissionPolicy, policy engines (OPA Gatekeeper/Kyverno), or controlled webhooks**. Rules can enforce:

- Only **`ingress-system`** or approved owners may create **`LoadBalancer`** Services.
- Private services must specify provider-specific internal LB annotations/classes.
- Unapproved public NodePorts and `externalIPs` are rejected.
- Owner, environment, approved CIDRs, and change IDs are required.
- Selectors cannot be changed from one team's backend to another team's sensitive Pods without authorization.
- Firewall/LB security annotations cannot be modified in unauthorized namespaces.

**Admission policies themselves must be protected for both integrity and availability.** A fail-open webhook or a controller lacking healthy replicas can result in policy bypass or outages depending on configuration; clearly define `failurePolicy`, scope, and emergency procedures.

### 27.3. Cloud-Controller IAM

When a user creates a `LoadBalancer` Service, **the controller** may call AWS/Azure/GCP APIs under an identity far stronger than the user's own. Safeguards:

1. Grant the cloud controller IAM permissions strictly for needed LB/network resources.
2. Prevent arbitrary Service annotations or fields from targeting resources outside approved accounts, subnets, or pools.
3. Govern network resource names, tags, ownership, API change logs, and cost quotas.
4. Use IaC/governance to detect **orphaned LBs, firewall rules, and public addresses** left behind after Service deletion.
5. Audit both the **Kubernetes API actor** and the **cloud IAM actor/controller** for every change.

### 27.4. Least-Privilege Design Pattern

~~~yaml
# Governance pseudocode, not an applyable Kubernetes RBAC/Admission policy.
roles:
  app_team:
    service_read: true
    clusterip_service_create_update: "approved_namespaces_only"
    nodeport_service_create_update: false
    loadbalancer_service_create_update: false
    kubernetes_networkpolicy_edit: "team_namespace_with_review"
  platform_ingress:
    loadbalancer_service_create_update: "ingress_namespaces_only"
    public_frontend_changes: "change_approval_required"
  network_security:
    admission_policy_ownership: true
    public_exposure_audit: true
  cloud_controller:
    cloud_iam: "scoped_lb_and_firewall_actions_only"
    log_control_plane_mutations: true
guardrails:
  - "disallow_unreviewed_NodePort"
  - "disallow_unreviewed_externalIPs"
  - "require_internal_loadbalancer_for_private_apps"
  - "restrict_LB_source_ranges_and_IPV6"
  - "no_direct_to_origin_bypass"
~~~

**This is a design specification, not pre-built RBAC.** Translate it into real RBAC, admission policies, and cloud IAM, and test **ALLOW/DENY** cases rather than assuming declarative policy pseudocode enforces itself.

## 28. Threat Modeling: What Does Changing a Service Affect?

| Asset | Scenario / Risk | Defenses |
|---|---|---|
| **Private backend** | Service switched to public LoadBalancer | Admission guardrails, private LB policy, cloud firewalls |
| **Node network** | NodePort exposed to Internet, bypassing Ingress | Node SG/ACL/host FW, restrict NodePort, exposure inventory |
| **Service selector** | Selects unintended Pods | Label ownership, Pod admission/RBAC, EndpointSlice audits |
| **EndpointSlice** | Spoofed endpoint / bad mapping on selectorless Service | Restrict endpoint edit rights, review custom controllers |
| **Pod-to-Pod path** | Another namespace calls internal Service | Default-deny + explicit allow NetworkPolicy, mTLS |
| **DNS/Service discovery** | DNS target altered or client trusts wrong alias | DNS policy, TLS hostname/SPIFFE validation |
| **Cloud LB** | Public frontend, bad source ranges, orphaned LB | Provider-specific internal LB, source controls, cloud IAM/audit |
| **NodePort/Local policy** | Traffic hits node without local endpoint | LB health checks, Pod spreading, monitoring |
| **NetworkPolicy** | CNI does not enforce or policy is overly broad | Verify CNI, negative tests, policy audits |
| **Traffic source identity** | SNAT or XFF spoofing breaks attribution | `externalTrafficPolicy` review, trusted proxy chain, verified identity |
| **Ingress/WAF** | Direct NodePort/origin access bypasses WAF | Block direct paths, source allowlists, backend authorization |
| **IPv6** | Public IPv6 exposed while IPv4 is blocked | Dual-stack review and tests |
| **TLS/mTLS** | LB terminates TLS but backend hop is plaintext | Encrypt/authenticate appropriate hops, certificate validation |
| **Cloud controller** | Over-privileged role, namespace user provisions LB | Least-privilege IAM, admission, cloud audit |
| **Operational availability** | Missing endpoints, NodePort collision, LB pending | Readiness/EndpointSlices, controllers, SLI/health checks |

### 28.1. STRIDE at the Service Level

- **Spoofing:** forging caller identity via headers, Pod labels, or unprotected credentials; Service does not authenticate clients.
- **Tampering:** altering Service selectors, ports, cloud LB annotations, or EndpointSlices.
- **Repudiation:** missing Kubernetes API audit or cloud LB change logs prevents identifying who exposed a Service.
- **Information disclosure:** public LB/NodePort exposing data endpoints, or unauthenticated internal APIs.
- **Denial of service:** empty selectors, unready endpoints, unhealthy nodes, pending LBs, or `Local` policy lacking local endpoints.
- **Elevation of privilege:** Pod/service account allowed to alter Services/admission, or cloud controller invoked via out-of-scope annotations.

**This is an educational threat model; not every environment shares the same weaknesses.** Verify the actual CNI, provider, IAM/RBAC, controllers, and live data paths before drawing conclusions.

## 29. Defense-in-Depth Architecture

Example e-commerce application with a public API and internal backends:

~~~mermaid
flowchart TB
    U[Internet User] --> E[DNS + CDN/WAF + TLS]
    E --> L[Public LB for Ingress Controller]
    L --> I[Ingress / API Gateway Pods]
    I --> S[Orders ClusterIP Service]
    S --> O[Orders Pods]
    O --> T[Inventory ClusterIP Service]
    T --> V[Inventory Pods]
    V --> D[Private DB]
    P[NetworkPolicy + CNI enforcement] -. Restrict ingress/egress .-> O
    P -. Restrict ingress/egress .-> V
    M[mTLS / App AuthZ] -. Verify service and user .-> O
    M -. Verify service and user .-> V
    G[Admission + RBAC + Cloud IAM] -. Guard Service/LB changes .-> L
    G -. Guard changes .-> S
    G -. Guard changes .-> T
    L -. Logs .-> SIEM[SIEM + Network Observability]
    I -. Request IDs / WAF events .-> SIEM
    O -. App logs .-> SIEM
~~~

### 29.1. Recommended Architectural Rules

1. **One deliberately chosen public entry path**: typically CDN/WAF → public LB → ingress/API gateway, avoiding arbitrary NodePorts for applications.
2. **Default backend Services to ClusterIP** with only necessary NetworkPolicy allows; keep databases private and require authentication.
3. **Never treat namespaces as firewalls**, nor cloud private IPs as proof of caller authorization.
4. **Enforce TLS/mTLS and AuthN/AuthZ** at appropriate layers; enforce user/tenant/object checks in the application.
5. **Approve public/private LBs via admission + cloud networking controls**, with clear owner, region, and IP family metadata.
6. **Restrict egress traffic too**, preventing apps behind Ingress from calling metadata endpoints, the Internet, or management networks freely.
7. **Do not overlook administrative channels**: Kubernetes API, kubelet, node SSH, `port-forward`, and `hostNetwork` each carry distinct security boundaries.
8. **Log at every layer and run negative tests**: denied lateral access, denied direct NodePort paths, and rejected invalid service identities.
9. **Enforce change control** for Service manifests, EndpointSlice/RBAC, Ingress controllers, NetworkPolicy, and cloud LB resources.

### 29.2. Example Division of Responsibilities

| Team | Scope |
|---|---|
| **Application team** | Pods, ClusterIP Services, approved app routes, health/readiness |
| **Platform team** | Ingress/Gateway controllers, LB classes, CNI, DNS, node/network config |
| **Network security team** | Public exposure guardrails, NetworkPolicy baselines, cloud firewalls, trust boundaries |
| **IAM/Cloud team** | RBAC, admission ownership, controller IAM, workload identities |
| **SRE/NOC** | Availability, latency, EndpointSlice/health, rollouts and rollbacks |
| **SOC** | WAF/flow/app/cloud/Kubernetes audit correlation, detection, and incident response |

Do not turn every role into a cluster administrator. Organizations may combine responsibilities, but must preserve **SoD, auditing, and practical least privilege**.

## 30. Service Observability: Audit, Metrics, Logs, and Flow Telemetry

Each layer answers a distinct question:

| Data Source | What It Shows | What It Does Not Prove Alone |
|---|---|---|
| **Kubernetes Service API** | Type, ports, selector, ClusterIPs, LoadBalancer status | Does not prove traffic actually gets through |
| **EndpointSlice/Pod state** | Backend addresses, readiness, placement | Does not prove the app returns valid responses |
| **Kubernetes Events** | Certain provisioning, controller, or Pod issues | Not a complete log of all API mutations |
| **Kubernetes API audit** | Who created/updated/deleted Services/NetworkPolicies per audit policy | Does not prove data-plane routing updated cleanly |
| **Cloud LB/controller audit** | LB create/update/delete, target/SG changes | Does not verify app-level authorization |
| **Ingress/API gateway logs** | Host/route/status/latency, request IDs, AuthN/AuthZ/WAF decisions | Does not cover NodePort or direct-to-Pod bypasses |
| **CNI/NetworkPolicy flow logs** | Allowed/denied connections where supported by CNI | Not available on all CNIs or with L7 detail by default |
| **Node/firewall/VPC flow logs** | IPs/ports/flows, NAT context where available | IP alone is not a user identity |
| **Application logs/traces** | API status, dependencies, business permissions, latency | Misses requests blocked before reaching the backend |
| **DNS logs** | Service name resolution, DNS errors, and caching | A successful DNS lookup does not prove TCP connectivity |

### 30.1. Essential Metrics and Alerts

- **Service count by type and namespace**; alert on new `NodePort`/`LoadBalancer`/`externalIPs` Services outside owner allowlists.
- **Public LB inventory** by source ranges, IP family, annotations/class, cloud account/subnet, and ingress controller.
- **Services with zero Ready EndpointSlices/endpoints** on active routes.
- **Endpoint churn**, readiness failures, Pod restarts, and Pod distribution across nodes/zones.
- **LB pending/provisioning errors**, health check failures, and unhealthy backends.
- **Per-Service 4xx/5xx, p95/p99 latency, and request volume** tied to ingress and backends.
- **NetworkPolicy denied flows** and count of Pods/namespaces lacking baseline isolation.
- **Kubernetes API mutations** on Service, NetworkPolicy, EndpointSlice, Ingress, Gateway, and RBAC.
- **Cloud IAM/network changes** triggered by controllers or admins, including public IPs, security groups, listeners, routes, and DNS.
- **TLS/mTLS failures**, unexpected proxy source IPs, or authentication bypass signals.
- **Logging disablement or ingestion gaps**, to avoid mistaking "no logs" for "no traffic."

### 30.2. Request ID vs. TCP Connection

A single HTTP/2 TCP connection can carry many HTTP requests. Service proxies may track connections/flows at L4, whereas Ingress/backends log **request IDs / trace IDs** at L7. Never assume **one flow log = one API request**. With gRPC, HTTP status and **`grpc-status`** can also differ; compute SLIs at the proper layer.

### 30.3. Separate Event Time and Ingest Time

Cloud controller logs, CNI flow telemetry, and application traces can arrive with delay. Always record timestamps with timezones, maintain NTP/clock sync, log **event time, ingest time, source component**, and skew tolerances so timelines across LB, Service, Pod, and cloud firewalls are never inverted.

### 30.4. Do Not Log Credentials to Troubleshoot Networking

Store only **request IDs, routes, statuses, verified client/source context, service/Pod/namespace, policy decisions, endpoints, and latency** as needed. Never ingest **`Authorization` headers, JWTs, API keys, cookies, TLS private keys, or sensitive query/body payloads** into SIEM just to trace a NodePort.

## 31. Read-Only Diagnostics with kubectl

The commands below **do not modify resources**, though they can still expose topology, labels, addresses, and security policies. Run them only with authorized kubeconfig, namespaces, and clusters. **`kubectl` context** is critical: accidentally reading production instead of staging can expose out-of-scope information.

### 31.1. Verify Cluster Context and Service Types

~~~bash
# Check current context and list configured contexts.
kubectl config current-context
kubectl config get-contexts

# List Services across namespaces your account is permitted to read.
kubectl get services --all-namespaces -o wide

# Inspect a specific assigned Service in full.
kubectl describe service inventory -n shop
kubectl get service inventory -n shop -o yaml
~~~

**Note:** having read access across multiple namespaces does not imply permission to **create `NodePort` or `LoadBalancer` Services** in those namespaces.

### 31.2. Inspect the Endpoint Set

~~~bash
# Cross-check Service selector, Pods, and EndpointSlices.
kubectl get service inventory -n shop -o wide
kubectl get pods -n shop -l app=inventory -o wide
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=inventory -o wide

# Inspect status and why a Pod is not Ready.
kubectl describe pod INVENTORY_POD_NAME -n shop
~~~

Replace **`INVENTORY_POD_NAME`** with a Pod name within your authorized scope. Events and Pod specs can contain sensitive data; never paste raw dumps into public tickets.

### 31.3. Inspect Nodes and NetworkPolicy

~~~bash
kubectl get nodes -o wide

kubectl get networkpolicies --all-namespaces
kubectl describe networkpolicy inventory-allow-orders -n shop

# Check current Kubernetes permissions without granting or altering access.
kubectl auth can-i get services -n shop
kubectl auth can-i create services -n shop
kubectl auth can-i patch services -n shop
kubectl auth can-i get endpointslices -n shop
~~~

**`kubectl auth can-i create services`** answers only for **resource/verb** for the current identity in that scope; it **cannot distinguish creating a ClusterIP from a LoadBalancer** by spec type and does not prove admission or controllers will accept the manifest.

### 31.4. Check a Pending LoadBalancer

~~~bash
kubectl get service inventory-lb -n shop -o wide
kubectl describe service inventory-lb -n shop

# View recent Events in the namespace per permissions.
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

If `EXTERNAL-IP` stays `pending`, check controller/provisioner status, quotas, LB class, internal annotations, subnet/IP pools, and cloud IAM per platform. **Never spin up another public LoadBalancer as a "quick test" in production.**

### 31.5. Application Debugging from an Authorized Test Pod

You can use a **prepared test Pod in a test namespace** to query DNS or send requests to an **authorized health endpoint**. The following commands probe the application and are not strictly passive on the network; use only when authorized:

~~~bash
# Example: test Pod equipped with nslookup/curl targeting a lab endpoint.
kubectl exec -n shop TEST_POD_NAME -- \
  nslookup inventory.shop.svc.cluster.local

kubectl exec -n shop TEST_POD_NAME -- \
  curl --silent --show-error --max-time 5 \
  http://inventory.shop.svc.cluster.local:80/health
~~~

**Never use unencrypted HTTP checks for sensitive data.** This is strictly a lab health check. If the Service requires TLS/mTLS or tokens, use an authorized test identity rather than disabling certificate validation or pasting production tokens into commands or chats.

## 32. Symptom-Based Troubleshooting

| Symptom | Possibilities to Check | Key Evidence |
|---|---|---|
| **Service name fails to resolve** | CoreDNS, namespace, cluster domain, DNS policy | `nslookup`/`dig` from test Pod, DNS logs |
| **ClusterIP resolves but times out** | NetworkPolicy, routes/CNI, node networking, hung backend | EndpointSlice, denied flows, Pod logs |
| **Connection refused** | No listener / wrong `targetPort`, bad endpoint, dataplane path | App process/Pod ports, Endpoints, proxy logs |
| **Service has no endpoints** | Wrong selector, Pod not Ready, wrong namespace | Service selector, Pod labels, EndpointSlice |
| **Some Pods succeed, others fail** | Namespace-specific NetworkPolicy, node/zone reachability | Source Pod/namespace, CNI logs |
| **NodePort works only on some nodes** | `externalTrafficPolicy: Local`, `nodePortAddresses`, node firewall, endpoint placement | Nodes, policy, Pod locations |
| **NodePort unexpectedly reachable** | Public node IP, cloud SG/ACL, firewall rule, route | Node address inventory, cloud policy, flow logs |
| **LB stuck at `EXTERNAL-IP: pending`** | Missing controller, IAM/quota/subnet/class error | Service Events, LB controller logs |
| **LB has IP but receives no traffic** | LB health, source ranges, subnet, routes, port/protocol, CNI | Cloud target health, flow logs |
| **LB sends traffic to only a few Pods** | Local node policy, session affinity, connection reuse, health | Endpoint placement and per-Pod traffic |
| **Pod sees node IP instead of client** | SNAT/NAT, `externalTrafficPolicy: Cluster`, upstream proxy | Dataplane config, LB/proxy logs |
| **Frontend 502/503** | No healthy endpoints, wrong `targetPort`, backend readiness | Ingress logs, EndpointSlice, app logs |
| **Frontend 401/403** | JWT/mTLS/route authorization/WAF/app policy | Gateway/app security events, request ID |
| **DNS OK but TLS hostname error** | Certificate SAN differs from called name, SNI/proxy config | TLS validation logs, server certificate |
| **Policy object exists but traffic passes** | CNI does not enforce, mismatched selectors, another allow policy | CNI/policies, controlled negative test |
| **Old connections reset after rollout** | Pod termination, conntrack, readiness, connection drain | Pod lifecycle, TCP/gateway logs |
| **IPv4 works, IPv6 fails or leaks** | Dual-stack LB, AAAA, IPv6 SG/ACL, CNI, routes | IPv6 tests, Service families, flow logs |

### 32.1. Ordered Investigation Checklist

1. **What name/IP/port is the client calling?** ClusterIP, NodePort, LB, Ingress, or a secondary endpoint?
2. **What are the Service type, ports, and selector?**
3. **Does EndpointSlice contain eligible endpoints?**
4. **Is the backend listening and Ready?**
5. **Do L3/L4 paths and NetworkPolicy permit it?**
6. **Are the CNI/kube-proxy/eBPF dataplane and LB controller healthy?**
7. **Is the application returning its own HTTP/TLS/auth error?**
8. **Which layer's ID/logs pinpoint the exact failure?**
9. **Are IPv6, `hostNetwork`, `externalIPs`, direct NodePort, or bypass routes involved?**

Never "fix" issues by **opening SG `0.0.0.0/0`, deleting NetworkPolicy, or switching a Service to a public LoadBalancer**.

## 33. Safe Service Deployment Runbook

### Step 1 — Identify Access Scope

Document **service owner, namespaces, cluster, environment, callers, ports, protocols, and data classification**. If only internal Pods call it, default to **ClusterIP**. For public APIs, use an **approved Ingress/API Gateway** in front of private backends rather than spinning up individual LoadBalancers for sensitive services.

### Step 2 — Map Access Boundaries

Diagram **Internet → CDN/WAF → LB → ingress/controller → ClusterIP → Pod → data store** or your specific model. Inventory **`NodePort`, `externalIPs`, `hostNetwork`, peering/VPN, and IPv4/IPv6** so no side paths are missed.

### Step 3 — Choose Service Type and Ports

Use **ClusterIP** for internal-only services, **NodePort** only with documented operational/routing/firewall/owner justification, and **LoadBalancer** with an approved controller and external/internal frontend design. Avoid arbitrary static ports or vague source ranges.

### Step 4 — Lock Down Identity and Configuration

- RBAC restricts who can create/patch Services, EndpointSlices, and Ingress/Gateways.
- Admission policies validate Service type, `externalIPs`, source CIDRs, LB annotations/classes, and labels.
- Cloud IAM constrains LB controller permissions.
- IaC/Helm/Kustomize changes are peer-reviewed with owner, change ID, plan/diff, and rollback.

### Step 5 — Configure NetworkPolicy and Identity

Apply **controlled default-deny** and permit only **caller Pods/namespaces, backend ports, DNS, health, and observability traffic** matching your design and CNI. Enforce **TLS/mTLS and API authorization** at the proper points. Never treat namespaces or ClusterIP as a sole security boundary.

### Step 6 — Canary/Staging Validation

Test **Service DNS, endpoints, readiness, NodePort/LB health, positive/negative reachability, client IP behavior, TLS hostnames, IPv4/IPv6**, and unintended paths. Use only approved test identities and endpoints.

### Step 7 — Rollout and Monitoring

Watch **EndpointSlice churn, Pod rollouts, LB target health, 5xx rates, latency, NetworkPolicy denies, cloud IAM/network changes, and public exposure inventory**. When toggling `externalTrafficPolicy` between `Cluster` and `Local`, verify node placement and health checks to avoid blackouts.

### Step 8 — Decommission / Cleanup

When retiring a service, delete resources via change control and verify **cloud LBs, public IPs, security groups/firewall rules, DNS records, service account permissions, and policy exceptions** do not remain as orphaned exposure. Never assume all cloud resources vanish instantaneously with the Service object.

~~~mermaid
flowchart TD
    A[Caller + Data Classification] --> B[Select Service type and entrypoint]
    B --> C[RBAC/Admission/Cloud IAM Guardrails]
    C --> D[NetworkPolicy + TLS/mTLS + AuthZ]
    D --> E[Staging positive/negative tests]
    E --> F{Right allows, right denies, healthy?}
    F -- No --> G[Fix Service/Endpoint/CNI/LB/Policy]
    G --> E
    F -- Yes --> H[Canary production rollout]
    H --> I[Observability + drift/exposure audit]
    I --> J[Decommission/cleanup when retired]
~~~

## 34. Incident Response Runbook: Unintentionally Exposed Public Service

### Hypothetical Scenario

SOC detects that the **`inventory`** Service—previously ClusterIP-only—now has a **LoadBalancer** with a public frontend. Kubernetes audit logs show a Service patch; cloud audit logs confirm the controller provisioned a frontend and security group. It is not yet known whether unauthorized clients accessed the endpoint.

### Phase 1 — Confirm and Collect Evidence

1. Record **incident ID, namespace, Service UID/name, owner, timestamp, before/after types, ports, selector, LB address, NodePorts, source ranges, and IP families**.
2. Inspect **Kubernetes API audit, IaC changes/PRs, admission events, controller logs, and cloud IAM/network audit** to identify the change source.
3. Verify which sources can **actually reach** the frontend via LB/cloud firewall/routes/DNS; do not assume an active attack solely from **`EXTERNAL-IP`**.
4. Review **WAF/ingress bypasses, access logs, VPC/flow logs, and app auth logs** within retention to assess actual requests.
5. Check **IPv6, NodePort, `externalIPs`, `hostPort`/`hostNetwork`, and other Services sharing the selector**.

### Phase 2 — Contain and Remove Exposure

- If unauthorized, coordinate with the owner to **restrict sources at the LB/cloud firewall or roll back the Service to its approved state**, prioritizing exposure reduction without causing a cascading outage.
- **Do not immediately delete the Service, NetworkPolicy, or LB** without assessing impact, especially if dependent applications rely on it.
- Prevent recurrence via **admission, RBAC, and cloud controller IAM**, checking whether the actor can modify other resources.
- If tokens/service accounts appear compromised, handle credential rotation and Kubernetes/cloud access under the incident plan.
- Preserve audit and traffic metadata; **never log or export raw tokens, bodies, or secrets** during investigation.

### Phase 3 — Verify

1. **Authorized clients** still connect through the approved path.
2. **Clients outside the allowlist** cannot reach LB, NodePort, or direct-origin paths.
3. **NetworkPolicy** blocks unauthorized namespaces.
4. **TLS/mTLS/authorization** continues rejecting invalid identities.
5. LB/cloud networking, DNS, EndpointSlices, and IPv4/IPv6 match baseline.
6. SIEM records link **Kubernetes actor → Service change → cloud LB creation → traffic**.

### Phase 4 — Root Cause Analysis

Causes may include **overly broad namespace RBAC, an admission policy missing that namespace, ineffective internal LB annotations, overly broad provider controller permissions, CI/IaC targeting the wrong environment, or skipped risk review**. Add automated detections for **new NodePort/LoadBalancer, `externalIPs`, public source ranges, and orphaned LBs**.

**Only evidence of network access and application activity establishes data access scope; public exposure alone does not prove data exfiltration.**

## 35. Twelve Real-World Scenarios

### A — ClusterIP Called from an Unauthorized Namespace

**Symptom:** an app in namespace `test` can call `inventory.shop.svc.cluster.local`.

**Explanation:** **Namespaces are not firewalls**. ClusterIP is normally reachable across the cluster unless blocked by policy. Require CNI-enforced default-deny/allow matching Pod + namespace, mTLS caller identity, and API AuthZ. Renaming the Service is not a fix.

### B — Service Has No Endpoints

**Symptom:** DNS resolves the ClusterIP, but requests find no healthy backend.

**Check:** Service selector, Pod labels, readiness probes, EndpointSlice, `targetPort`. Never fix by creating a public LB or opening SGs; fix the **Service → Pod** mismatch.

### C — NodePort Unexpectedly Reachable from the Internet

**Symptom:** Nodes have public IPs and a cloud security group opens the NodePort range, bypassing the WAF.

**Remediation:** close unapproved direct paths, tighten SG/node firewalls, audit NodePort Services, and route through the designed public ingress. Keep backend auth and NetworkPolicy active.

### D — NodePort Works Only on Certain Nodes After Enabling Local

**Symptom:** clients reaching Node A succeed, while Node B times out.

**Analysis:** **`externalTrafficPolicy: Local`** forwards only to local endpoints; Node B may lack Ready Pods. Adjust LB health checks/target selection, deployment topology, and failover; never open NodePort to the Internet for testing.

### E — LB Has an IP but Health Checks Fail

**Symptom:** `status.loadBalancer.ingress` shows an IP, yet the LB marks targets unhealthy.

**Check:** backend node/pod health, target port, NetworkPolicy/CNI, SGs, firewalls, `Local` endpoint distribution, readiness, and `healthCheckNodePort` where applicable.

### F — LoadBalancer Unintentionally Public

**Symptom:** an internal service is created as `LoadBalancer`, and the controller defaults to a public frontend.

**Remediation:** verify the provider's internal LB mechanism, restrict IAM/admission, lock down cloud source ranges, roll back, and check for unauthorized traffic. **Never assume `LoadBalancer` defaults to internal.**

### G — `externalTrafficPolicy: Local` Yet App Still Sees Proxy IP

**Symptom:** Pod sees a proxy/LB IP instead of the end-user IP.

**Explanation:** an upstream CDN/L7 proxy/LB already SNATed before the node, or dataplane behavior differs. Rely on a trusted proxy chain and entry-point source IP logs; never trust client-supplied `XFF`.

### H — NetworkPolicy Created but Not Blocking

**Symptom:** an unknown Pod still reaches `inventory` despite a default-deny manifest.

**Investigate:** whether the CNI enforces NetworkPolicy, whether `podSelector`/`namespaceSelector` match, whether another policy allows it, or whether traffic arrives from `hostNetwork`/node or undergoes special NAT. **Policy object presence does not prove enforcement.**

### I — Switching to Headless Service Changes Client Behavior

**Symptom:** the app receives multiple Pod IPs from DNS, changing connection persistence and failover.

**Explanation:** headless Services do not use a standard kube-proxy VIP; **clients choose endpoints directly**. Implement retries, proper DNS TTL/caching, and TLS identity verification; never use headless Services as a replacement for a public LoadBalancer.

### J — API Returns 403 Despite Healthy Service

**Symptom:** EndpointSlices, TCP, and LoadBalancer are all healthy, yet the API returns 403.

**Explanation:** 403 typically stems from **Ingress/WAF/gateway auth or backend object authorization**, not Service routing. Trace request IDs, policy decisions, and verified identities instead of disabling WAF or mTLS.

### K — Post-Rollout 502s and Connection Resets

**Symptom:** rapid Pod replacement updates Service endpoints, breaking some in-flight connections.

**Analysis:** inspect readiness, `preStop`/`terminationGracePeriod`, ingress/LB draining, conntrack/keepalive, and dependency behavior. Service does not guarantee zero-downtime alone; graceful termination and readiness testing are required.

### L — Cloud LB Deleted, NodePort Remains

**Symptom:** team believes public exposure is gone because the LB was removed, yet the Service still has a NodePort and open node firewall.

**Remediation:** inspect Service types/ports, cloud LB resources, allocated NodePorts, node public IPs, and SGs/routes. Never audit cloud LBs alone; inventory **every entrypoint type**.

## 36. Matrix of 40 Safety Tests

Run all tests strictly in **authorized test clusters or environments** using valid test Pods/users. Never scan the Internet, mutate production Services without approval, or generate overload traffic.

| ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| **T-01** | ClusterIP Service with matching selector/Pod labels | Accurate backend EndpointSlices | Service/Pod/EndpointSlice |
| **T-02** | Same-namespace client calls ClusterIP | Succeeds when policy permits | Test request + Pod logs |
| **T-03** | Client outside allowlist namespace calls ClusterIP | Blocked by NetworkPolicy/CNI | Denied flow / test result |
| **T-04** | Mismatched Pod selector label | No matching endpoints | EndpointSlice + Pod labels |
| **T-05** | Backend not Ready | Not selected as ready endpoint per policy | Readiness/EndpointSlice |
| **T-06** | Wrong `targetPort` | Failure detected; no arbitrary ports opened | App listener / connection test |
| **T-07** | Valid Service DNS FQDN | Resolves VIP/records per mode | Cluster DNS test |
| **T-08** | Wrong namespace in DNS | No cross-namespace FQDN confusion | DNS/route check |
| **T-09** | Auto-allocated NodePort in valid range | Service receives valid `nodePort` | Service spec |
| **T-10** | Duplicate explicit NodePort in lab | API validation rejects conflicting config | Admission/API response |
| **T-11** | NodePort with public SG blocked by policy | Unlisted Internet sources unreachable | Node/cloud firewall test |
| **T-12** | NodePort reachable only from VPN/private | Authorized clients succeed | VPN/route/firewall logs |
| **T-13** | NodePort `externalTrafficPolicy: Cluster` | Cross-node path matches CNI behavior | Per-node/Pod test |
| **T-14** | NodePort `externalTrafficPolicy: Local` with local Pod | Node routes to local traffic properly | Endpoint placement |
| **T-15** | NodePort `Local` with no local endpoint | Does not forward to Pod on another node | Per-node test / LB health |
| **T-16** | LoadBalancer with controller and quota | Provisioned with right class/pool | Events/cloud LB inventory |
| **T-17** | LoadBalancer without controller | Pending detected; no ad-hoc public workaround | Service status / controller health |
| **T-18** | Provider-specific internal LB annotation | Private frontend provisioned as approved | Cloud LB state |
| **T-19** | Unsupported internal LB annotation | Unintended exposure caught in testing | Admission/cloud config |
| **T-20** | Public LB restricted by `sourceRanges` | Clients outside allowlist truly denied | LB FW/flow logs |
| **T-21** | LB Service with NodePort backends | NodePorts included in exposure inventory | Service ports/SG |
| **T-22** | LB direct-to-Pod without NodePort allocation | Supported by controller and targets healthy | LB config/EndpointSlices |
| **T-23** | LB `Local` health checks after reschedule | Only healthy nodes/targets receive traffic | Health checks + Pod placement |
| **T-24** | Traffic source IP preservation | Peer IP/NAT path accurately logged | Gateway/LB/Pod logs |
| **T-25** | Client-forged `X-Forwarded-For` | Not accepted as verified identity | Trusted proxy processing |
| **T-26** | NetworkPolicy default-deny ingress | Unauthorized Pod cannot connect | CNI test logs |
| **T-27** | NetworkPolicy allow Orders → Inventory | Authorized caller reaches exact port | Pod/namespace selector test |
| **T-28** | NetworkPolicy default-deny egress + DNS allow | DNS and specific endpoint work; others denied | DNS/CNI tests |
| **T-29** | CNI without NetworkPolicy support | Missing enforcement caught pre-production | CNI capability report |
| **T-30** | Pod label matching rule modified in lab | Unauthorized selector drift detected/rejected | Audit/admission |
| **T-31** | App team creates allowed ClusterIP | Admission/RBAC allows | Kubernetes API audit |
| **T-32** | App team requests out-of-policy NodePort | Admission denies | Policy response/audit |
| **T-33** | App team requests unapproved public LB | Admission denies | Admission/cloud controller |
| **T-34** | Out-of-allowlist `externalIPs` | Request rejected per policy | Admission test |
| **T-35** | Direct-to-origin/NodePort bypass of WAF | Unauthorized path blocked | SG/CNI/network logs |
| **T-36** | Service API over TLS/mTLS with wrong identity | Certificate/AuthZ denied as designed | TLS/app security event |
| **T-37** | IPv4/IPv6 dual-stack exposure | Both IP families match allow/deny rules | LB/DNS/CNI/flow test |
| **T-38** | Backend rollout/drain | Healthy requests meet SLO; errors investigated | EndpointSlice/ingress/SLO |
| **T-39** | Kubernetes Service modified via CI | Actor/change ID mapped to cloud resource | API + cloud audit |
| **T-40** | Delete test Service | LB/NodePort/SG/DNS cleaned up per controller | Cloud/network inventory |

### 36.1. Both ALLOW and DENY Must Be Tested

Testing only that **authorized clients connect** does not prove NodePort isn't public or another namespace can't call the Service. Testing only **DENY** risks breaking DNS, health probes, monitoring, or legitimate services. Secure deployments require **positive and negative tests** with evidence at the exact boundary layer.

### 36.2. NetworkPolicy and Service Are Tested Together but Mean Different Things

- **Service check:** are VIP, DNS, endpoints, and ports configured and load-balancing correctly?
- **NetworkPolicy check:** are Pods, namespaces, and ports allowed or denied per security intent?
- **Cloud firewall/LB check:** can external sources reach nodes/LBs only within the allowlist?
- **TLS/AuthZ check:** are peer/user/service identities and API permissions valid?
- **Observability check:** are logs complete and events mapped accurately?

## 37. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| **"A Service having a stable IP means Pod IPs are stable too."** | Service VIP/DNS abstracts mutable backend Pod IPs. |
| **"ClusterIP cannot be accessed without authorization."** | Other Pods, peered routes/VPNs, or special paths may reach it; NetworkPolicy and AuthZ are needed. |
| **"Namespaces are firewalls."** | Namespaces are administrative boundaries, not automatic traffic blockers. |
| **"NodePort automatically creates a public IP."** | NodePort allocates a node port; public reachability depends on node addresses, routes, and firewalls. |
| **"NodePort only works on nodes running the Pod."** | `Cluster` mode can forward across nodes; `Local` restricts to local backends. |
| **"LoadBalancer is always public."** | Internal/private frontends depend on controller/provider configuration. |
| **"LoadBalancer always includes WAF/TLS."** | LB does not inherently provide these features. |
| **"`EXTERNAL-IP: pending` means the Pod failed."** | May reflect a missing LB controller, quota, IAM/class issue, or subnet problem. |
| **"LoadBalancer Services have no NodePort."** | Many controllers still allocate NodePorts; disabling it works only in supported modes. |
| **"`externalTrafficPolicy: Local` preserves client IP regardless of proxies."** | Layers in front of nodes may NAT or proxy; inspect the entire path. |
| **"Service traffic balances evenly per HTTP request."** | Dataplanes typically balance per connection/flow; keepalive and policies affect distribution. |
| **"Service manages user access permissions."** | TLS/mTLS, IAM, AuthN/AuthZ, and app logic are required. |
| **"Having a NetworkPolicy object means traffic is blocked."** | The CNI must support and enforce it properly. |
| **"NetworkPolicy selects a Service ClusterIP like an L7 firewall."** | Standard NetworkPolicy selects Pods/IPBlocks/ports at L3/L4. |
| **"A deny NetworkPolicy takes highest priority."** | Standard NetworkPolicy uses additive allow semantics, not ordered deny rules. |
| **"Blocking DNS blocks all Service access."** | Clients can use ClusterIP directly or cached DNS entries. |
| **"Pod `Ready` means the app is secure."** | Readiness does not check authentication, authorization, or malware. |
| **"Headless Services act like a ClusterIP VIP."** | They lack a standard VIP; DNS usually returns endpoint IPs directly. |
| **"`ExternalName` proxies and verifies TLS automatically."** | It provides a DNS alias; the app/client must verify the real endpoint. |
| **"Without a LoadBalancer, there is no public path."** | `NodePort`, `externalIPs`, `hostPort`/`hostNetwork`, or other routes may exist. |
| **"RBAC restricts Service type using the `create` verb."** | RBAC operates on resource/verb; constraining spec fields requires admission policy. |
| **"If Ingress has a WAF, every path to the Pod is protected."** | Direct NodePort, origin, or alternate LB paths can bypass it. |
| **"Every 403/502 is a Service routing bug."** | 403 usually involves security/app auth; 502 can stem from ingress, backend, or health issues. |
| **"An IPv4 firewall suffices for a dual-stack cluster."** | IPv6 `::/0`, routes, LBs, and AAAA records require separate rules and tests. |
| **"Successful `port-forward` means NetworkPolicy allows traffic."** | `port-forward` uses an administrative control-plane path distinct from Service data paths. |
| **"Deleting a Service guarantees immediate cloud firewall/LB removal."** | Controller cleanup can lag or fail; verify cloud inventory. |

## 38. Production Service Readiness Checklist

- [ ] Service owner, callers, data classification, environment, and network trust boundaries are defined.
- [ ] Backends not needing external access default to **ClusterIP**.
- [ ] Service selectors match exact Pod labels without accidentally capturing test/admin Pods.
- [ ] Ready endpoints exist and `targetPort` matches the actual listener.
- [ ] Service DNS, cluster domain, and namespace are verified.
- [ ] CNI/dataplane supports required NetworkPolicy and Service networking features.
- [ ] Default-deny and explicit allow NetworkPolicies match callers/ports where appropriate.
- [ ] DNS, observability, probes, and required dependencies are narrowly allowed.
- [ ] Tested that Pods in other namespaces **cannot** access the Service without permission.
- [ ] Service VIPs and namespaces are never treated as identity or firewalls.
- [ ] Each workload/application has AuthN/AuthZ and TLS/mTLS aligned with trust boundaries.
- [ ] Client-supplied `X-Forwarded-For` headers are never trusted by default.
- [ ] `port`, `targetPort`, and `nodePort` are distinguished and port collisions avoided.
- [ ] All NodePorts are inventoried with justification, owner, firewalls, and access restrictions.
- [ ] NodePorts cannot be used as unintended direct-to-origin bypasses.
- [ ] `externalTrafficPolicy` (`Cluster`/`Local`) is chosen based on source IP, health, and placement needs.
- [ ] `internalTrafficPolicy: Local` is tested for nodes lacking local endpoints.
- [ ] LoadBalancer controller/class and cloud IAM are scoped and audited.
- [ ] Public/private LB exposure is verified in **cloud state**, not just annotations.
- [ ] `loadBalancerSourceRanges` enforcement is verified, including IPv4/IPv6 if supported.
- [ ] NodePort allocation, direct-to-Pod LB modes, and secondary paths are audited.
- [ ] Cloud SG/NSG/firewalls, subnet routes, private endpoints, and peering are reviewed.
- [ ] Ingress/Gateway/API gateway enforces TLS, WAF, rate limits, and policies as required.
- [ ] Backends have NetworkPolicies permitting only valid ingress/controller/service callers.
- [ ] `hostNetwork`, `hostPort`, `externalIPs`, `ExternalName`, and `port-forward` are governed.
- [ ] Headless Services are not mistaken for LB VIPs or security boundaries.
- [ ] ClusterIP/NodePort are never opened network-wide merely to troubleshoot DNS or timeouts.
- [ ] Kubernetes RBAC restricts mutations on Services, EndpointSlices, Ingresses, and Gateways.
- [ ] Admission policies block unapproved public LoadBalancers and NodePorts.
- [ ] Separation of duties exists for modifying admission policies and cloud controller IAM.
- [ ] Service changes are managed via IaC with peer review and rollback plans.
- [ ] Logs cover Kubernetes API, cloud LB, ingress/WAF, CNI, and application layers.
- [ ] Alerts exist for new public LBs/NodePorts, `externalIPs`, zero endpoints, and source-range drift.
- [ ] IPv4/IPv6, DNS A/AAAA, LBs, firewalls, and TLS are tested.
- [ ] Both ALLOW tests for valid callers and DENY tests for out-of-scope callers exist.
- [ ] Load balancing, draining, and readiness are tested under rollouts and failover.
- [ ] Runbooks cover `EXTERNAL-IP: pending`, zero endpoints, 502/503, and NAT/source IP issues.
- [ ] Decommissioning includes verifying no orphaned cloud LBs, public IPs, firewalls, or DNS remain.
- [ ] Network scans, Service mutations, and sensitive log exports are restricted to authorized scope.

## 39. Self-Check Questions

**1. Why is a Kubernetes Service needed when Pods already have IPs?**  
Because Pod IPs change on restart or rescheduling; Service provides a stable logical access point, DNS name, and backend selection mechanism.

**2. How do ClusterIP and Pod IP differ?**  
ClusterIP is a Service virtual IP, whereas a Pod IP belongs to a specific endpoint. The dataplane forwards Service traffic to Pods based on endpoint state.

**3. Does NodePort necessarily create a public IP?**  
No. It allocates a node port via the Service mechanism; external reachability depends on node interfaces, routes, SGs/firewalls, and configuration.

**4. What is the default Kubernetes NodePort range?**  
Typically **30000–32767**, configurable by the cluster administrator.

**5. Does a LoadBalancer Service automatically provide HTTPS/WAF and AuthZ?**  
No. Those controls require properly configured LB/controllers, ingress/API gateways, service meshes, or the application itself.

**6. When does a `LoadBalancer` Service lack an `EXTERNAL-IP`?**  
When no controller exists, the provider has not provisioned it yet, the class/annotations are invalid, quotas/IAM/subnets fail, or provisioning is still in progress.

**7. How do `port`, `targetPort`, and `nodePort` differ?**  
`port` is the Service port, `targetPort` is the backend Pod port, and `nodePort` is the node port receiving traffic for NodePort/LoadBalancer Services when allocated.

**8. What is the main effect of `externalTrafficPolicy: Local`?**  
It forwards external traffic only to node-local endpoints, helping preserve client source IPs on certain paths while requiring careful endpoint placement and LB health checks.

**9. Why doesn't `Local` always preserve the end-user's IP?**  
An upstream CDN, L7 proxy, or LB before the node may perform SNAT, so the Pod sees the proxy's address.

**10. Does an existing NetworkPolicy object guarantee the CNI is blocking traffic?**  
No. The CNI must support and enforce it, and policy selectors and additive allow rules must also be verified.

**11. Why isn't a namespace a network security boundary?**  
Because Pods in other namespaces can still reach Services unless blocked by enforced policy or network controls.

**12. What can default-deny ingress + egress break?**  
DNS, backend/dependency connections, metrics, probes, and management flows if corresponding allow rules are not configured.

**13. Are Ingress and a `LoadBalancer` Service the same thing?**  
No. Ingress defines host/path HTTP routing for a controller; a `LoadBalancer` Service requests a dataplane LB frontend, often used to expose the ingress controller itself.

**14. How does a Headless Service differ from a ClusterIP VIP?**  
It specifies `clusterIP: None`, and DNS can return endpoint IPs directly rather than a standard VIP.

**15. Does `ExternalName` provide L4 load balancing?**  
No. It primarily provides a DNS alias/CNAME; the client and endpoint TLS must still be verified properly.

**16. What is the problem with having a WAF on Ingress while a NodePort is publicly reachable?**  
Clients can connect directly to the NodePort, bypassing Ingress and the WAF; close or restrict NodePort paths and protect backends independently.

**17. Why do creating and editing Services require both RBAC and admission?**  
RBAC restricts principals and verbs; admission validates **`spec.type`, `externalIPs`, LB modes, source ranges, and labels** to prevent out-of-policy public exposure.

**18. When Service DNS resolves accurately but connections fail, what should you check?**  
EndpointSlices, readiness, selectors, `targetPort`, NetworkPolicies, CNI/routing, LB health, and the app listener along the path.

**19. Why doesn't a Service with three Pods always split requests exactly 1/3 each?**  
The Service dataplane often balances at the connection/flow level, and keepalive, session affinity, and health/locality also affect distribution.

**20. Does an unexpected public LB prove data was exfiltrated?**  
No. You must verify reachability, traffic flows, application/AuthZ logs, and exposure duration; public exposure is a risk to remediate, not automatic proof of exfiltration.

## 40. References

- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): Service concepts, ClusterIP, NodePort, LoadBalancer, traffic policies, EndpointSlices, and Service options.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress semantics, isolation, and CNI requirements.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): backend endpoint discovery, readiness, and topology.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS names and resolution rules inside a cluster.
- [Kubernetes — kube-proxy](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-proxy/): Service dataplane and operational options.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): HTTP routing, TLS, and Ingress controllers.
- [Kubernetes — Gateway API](https://gateway-api.sigs.k8s.io/): route/gateway/controller API and ownership boundaries.
- [Kubernetes — Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/): controllers implementing Ingress resources.
- [Kubernetes — Service Internal Traffic Policy](https://kubernetes.io/docs/concepts/services-networking/service-traffic-policy/): internal/external traffic policies per applicable version documentation.
- [Kubernetes — Network Policy Recipes](https://github.com/ahmetb/kubernetes-network-policy-recipes): learning examples that must be verified against the active CNI.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): API permission governance and least privilege.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): constraining Kubernetes resource fields by policy.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): auditing control-plane API calls to see who altered Services/NetworkPolicies.
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/): troubleshooting Service, DNS, EndpointSlices, and dataplane connectivity failures.
- [Kubernetes — Dual-stack networking](https://kubernetes.io/docs/concepts/services-networking/dual-stack/): Service IP families and IPv4/IPv6.
- [Kubernetes — Cloud Controller Manager](https://kubernetes.io/docs/concepts/architecture/cloud-controller/): integrating the control plane with cloud provider resources.
- [CNCF — CNI](https://www.cni.dev/): networking plugin interface and ecosystem for container environments.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container network isolation, configuration, and threat modeling.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity, least privilege, and policy-driven connection segmentation.

**Remember:** **Service** is an abstraction to locate and route connections to backends, **not a complete security policy**. **ClusterIP** suits internal communication, **NodePort** opens access through node ports when networking allows, and **LoadBalancer** requests a controller-managed frontend that may be public or private. Safe operation requires simultaneously controlling **Service selectors/EndpointSlices/ports, CNI/NetworkPolicy, NodePort and cloud firewalls/LBs, TLS/mTLS and application authorization, RBAC/admission/cloud IAM, logging, and ALLOW/DENY testing**. Always verify the actual path, including **IPv6, direct NodePorts, `externalIPs`, host networking, and ingress bypass routes**.
