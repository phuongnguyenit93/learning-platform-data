# NodePort Services and Node-Based Access Scope

An API runs under a Deployment with three Pods in Kubernetes. Each Pod has its own IP, can be recreated on a different node, and changes IP after each rollout. If clients had to track individual Pod IPs, deployments and Pod replacements would break connections. A **Service** provides a stable logical access point to eligible Pods. Among Service types, **NodePort** adds the ability to send traffic to a **port on a node's IP address**, forwarding onward to backend Pods.

For example, a client with a network path to a worker node can call **http://NODE_IP:31234**. However, **NodePort does not turn a node IP into a public Internet address**. Reachability depends on routing, firewalls, security groups, node addresses, the Service proxy mechanism, and Ready backend Pods. Nor does it mean the node receiving the request must be running a backend Pod locally.

This lesson belongs to the **Services and DNS** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pod, Deployment, Service, networking, storage, scheduling, RBAC, and autoscaling orchestration with safe deployment, monitoring, and troubleshooting under the **desired state** principle.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain a **type: NodePort** Service and the relationship among ClusterIP, Node IP, `nodePort`, and Pod endpoints.
- Distinguish **port**, **targetPort**, **nodePort**, **containerPort**, and **hostPort**, avoiding calling the wrong address or port.
- Describe the path client → Node IP:NodePort → Service proxy/dataplane → EndpointSlice → Pod.
- Understand why **a NodePort can be reached on multiple eligible nodes**, including nodes not running a local backend Pod when using `Cluster` policy.
- Compare **externalTrafficPolicy: Cluster** vs. **Local**, their impact on nodes with/without local endpoints, and client source IP preservation.
- Distinguish **in-cluster Service DNS** from accessing a NodePort from an external network; understand routing, NAT, firewall, and CNI requirements.
- Verify **Service selector**, Pod labels, readiness, and EndpointSlices before concluding networking is broken.
- Identify differences among **NodePort**, **ClusterIP**, **LoadBalancer**, **Ingress**, and **Gateway API**.
- Practice creating a Deployment and NodePort Service, inspecting the allocated port, and testing DNS/ClusterIP and node connectivity in a safe environment.
- Diagnose connection timeouts, connection refused, missing backends, wrong ports, changed source IPs, and failures when nodes or Pods are replaced.
- Apply security and operational principles: network access control, TLS/authentication, RBAC, resource requests, rolling updates, and monitoring.

## 2. What Is a NodePort Service Really?

A **NodePort Service** has an in-cluster Service IP like ClusterIP and adds **a node-level port** for each requested Service port.

~~~mermaid
flowchart LR
    C["Client with network path to node"] --> NP["Node IP : NodePort"]
    NP --> S["Service routing / dataplane"]
    S --> ES["Ready endpoints from EndpointSlice"]
    ES --> P1["Pod api-a : 8080"]
    ES --> P2["Pod api-b : 8080"]
    ES --> P3["Pod api-c : 8080"]
    DNS["DNS api.ns.svc.cluster.local"] --> CIP["ClusterIP : 80"]
    CIP --> S
~~~

The diagram illustrates **two ways to access the same Service**:

- **Inside the cluster:** clients can call **ClusterIP:port** or the Service DNS name, e.g., **api.demo.svc.cluster.local:80**.
- **Via a node address:** clients with an appropriate network path can call **NodeIP:nodePort**, e.g., **192.0.2.10:31234**. The address 192.0.2.10 here is a documentation IP for illustration, not a real node IP.

Kubernetes defines Services and endpoints in the control plane; the dataplane may be implemented by **kube-proxy** via iptables/IPVS/nftables depending on the environment, or by an **alternative mechanism** such as a CNI's eBPF dataplane. Therefore, do not conclude NodePort is broken just because **ss -lnt** does not show a process in LISTEN state on `nodePort`.

### 2.1. NodePort Does Not Create Pods or a Public Load Balancer

| Component | Role | What It Does Not Do Automatically |
| --- | --- | --- |
| Deployment | Maintains Pod replicas | Does not create external access addresses |
| Pod | Runs containers with Pod network address | Does not have a stable IP/port across replacements |
| NodePort Service | Provides ClusterIP and `nodePort` to route to endpoints | Does not allocate public IPs, public DNS, or TLS |
| EndpointSlice | Holds endpoints and related status for the Service | Does not create Internet routing to nodes |
| Node/CNI/dataplane | Provides network path and executes forwarding | Does not ensure external firewalls are open |
| LoadBalancer/Ingress/Gateway | May provide higher-level entrypoint/routing per implementation | Does not replace security controls or backend availability |

**NodePort is a connectivity building block**, not a complete solution for safely exposing services to the Internet.

## 3. Four Easily Confused Port Types

A minimal manifest:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-nodeport
  namespace: demo
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
      nodePort: 31234
~~~

Assume the application Pod listens on TCP 8080.

| Field | In Example | Where Is It Used? |
| --- | --- | --- |
| **Service.spec.ports[].port** | **80** | ClusterIP and Service DNS, e.g., `api-nodeport.demo.svc:80` |
| **Service.spec.ports[].targetPort** | **8080** | Port on the backend Pod that the dataplane forwards to |
| **Service.spec.ports[].nodePort** | **31234** | Port used with a **node address** on the NodePort access path |
| **Pod.containerPort** | Usually declared **8080** | Metadata describing container port; can be named for reference |
| **Pod.hostPort** | Not configured in example | Host port bound for a Pod when using `hostPort`; not NodePort |

Traffic paths:

~~~text
External client (with network path):
  http://NODE_IP:31234

NodePort forwarding -> Service backend:
  PodIP:8080

In-cluster client via Service DNS:
  http://api-nodeport.demo.svc.cluster.local:80
  -> PodIP:8080
~~~

**NodePort 31234 is not a port the application must listen on in the host process.** The container still only needs to listen on Pod IP/port **8080**, and the Service dataplane handles forwarding.

### 3.1. targetPort Using a Container Port Name

This is common when Pods declare named ports:

~~~yaml
# In Deployment.spec.template.spec.containers[]
ports:
  - name: http
    containerPort: 8080
~~~

~~~yaml
# In Service.spec.ports[]
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: http
~~~

With **targetPort: http**, Kubernetes resolves to the container port named **http** on selected Pods. Port names allow changing the underlying port across container versions while preserving a logical reference; ensure real Pods declare valid port names and matching protocols.

**containerPort does not open firewalls or create a Service.** It is a declaration on the container. The app must actually listen on that port; otherwise requests to `PodIP:targetPort` fail even when EndpointSlice lists endpoints.

### 3.2. hostPort Differs from NodePort

**hostPort** binds a port on a node to a specific Pod and can restrict scheduling multiple Pods using the same port on one node. **NodePort** is managed by the Service and dataplane, normally routing across **multiple Pods on multiple nodes**. Never treat `hostPort` as a direct replacement for NodePort when Service load distribution and dynamic backends are required.

### 3.3. port and nodePort Are Not Equal by Default

A common mistake is calling:

~~~text
http://NODE_IP:80
~~~

when the Service has **port: 80** and **nodePort: 31234**. Reaching the node via NodePort requires **31234**. Port 80 is for **ClusterIP/Service DNS**, unless another component on the node or outside maps port 80 to the NodePort.

## 4. How Is a NodePort Allocated?

In common Kubernetes configurations, the default NodePort range is **30000–32767**. The actual range is configured on the API server via **--service-node-port-range**, so **do not hardcode assumptions across all clusters**.

### 4.1. Letting Kubernetes Pick the Port Automatically

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-nodeport
  namespace: demo
spec:
  type: NodePort
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

When **nodePort** is omitted, Kubernetes allocates a port from the configured range and stores it in the Service object.

Inspect it:

~~~bash
kubectl -n demo get service api-nodeport
kubectl -n demo get service api-nodeport -o yaml
kubectl -n demo get service api-nodeport \
  -o jsonpath='{.spec.ports[0].nodePort}{"\n"}'
~~~

**Do not guess the `nodePort` from the Service name or port 80.** Always read back the value assigned by the API server.

### 4.2. Manually Specifying nodePort Only When Needed

~~~yaml
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: http
    nodePort: 31234
~~~

A manual port must lie within the permitted range and not be claimed by another Service in the cluster/protocol scope. If invalid or conflicting, the API server rejects the request. Kubernetes uses internal allocation strategies by version/config, but **never rely on automatic port selection algorithms as a stable API**.

**Lab recommendation:** let the API server auto-allocate the port, read it back from the Service, and then test connectivity. In production, manage ports via configuration sources and network change processes.

### 4.3. Multiple Ports and Protocols

A Service can declare multiple **spec.ports**. Each eligible NodePort entry can receive its own **nodePort**. Protocols must match traffic usage: **TCP**, **UDP**, and in supported environments **SCTP** each have distinct semantics.

For instance, an API uses HTTP over TCP; **HTTP/TCP curl cannot test a UDP Service**. Port names and protocols across Service and Pods must be accurate, avoiding collisions and listener mismatches.

### 4.4. Changing Type or Modifying Ports Has Consequences

- Changing a Service from **NodePort → ClusterIP** removes the NodePort path as controller/dataplane converge, breaking external clients.
- Changing **nodePort** may require updating ACLs, monitoring, reverse proxies, and external client configs.
- Deleting and recreating a Service instead of updating it may allocate a different port; do not assume the port stays identical by Service name.
- A **LoadBalancer** Service commonly uses NodePorts in standard implementations, yet has its own allocation controls like **allocateLoadBalancerNodePorts** depending on the LB implementation. Do not equate LoadBalancer with raw NodePort.

## 5. Traffic Path Across Multiple Nodes

Suppose there are three worker nodes:

~~~text
worker-a: Node IP 10.0.10.11; Pod api-1 (Ready)
worker-b: Node IP 10.0.10.12; no api Pods
worker-c: Node IP 10.0.10.13; Pod api-2 (Ready)

Service:
  type: NodePort
  port: 80
  targetPort: 8080
  nodePort: 31234
  externalTrafficPolicy: Cluster
~~~

With a normally configured dataplane and valid network paths to the nodes, all three addresses:

~~~text
10.0.10.11:31234
10.0.10.12:31234
10.0.10.13:31234
~~~

can act as NodePort entry points. Requests arriving at **worker-b** can be proxied to **api-1** on worker-a or **api-2** on worker-c. **The receiving node does not need a local backend Pod when externalTrafficPolicy=Cluster.**

~~~mermaid
sequenceDiagram
    participant C as Client on permitted network
    participant N as worker-b / NodePort
    participant K as Service dataplane
    participant P as Pod api-2 / worker-c
    C->>N: TCP to 10.0.10.12:31234
    N->>K: Process NodePort rule
    K->>P: Forward to PodIP:8080
    P-->>K: HTTP response
    K-->>C: Response via network path
~~~

This diagram is a logical model. NAT behavior, endpoint selection, session handling, and return paths depend on the Service implementation, topology, and network.

### 5.1. Do Not Assume Every Request Alternates Evenly Across Pods

NodePort/Services typically distribute connections across endpoints via the dataplane. **There is no guarantee that HTTP requests alternate strictly per Pod**, especially when apps use persistent TCP connections, keep-alive, HTTP/2, or session affinity.

If a single client sends multiple HTTP requests over one long-lived connection, they may hit the same backend. To verify readiness or traffic distribution, inspect metrics/logs and many real connections rather than running `curl` twice and concluding load balancing is broken.

### 5.2. Not Every Node Address Is Reachable

**NodePort is programmed on node addresses matching Service proxy configuration**, yet clients still need network reachability to those addresses. Nodes may have:

- An InternalIP inside a VPC/private subnet.
- An ExternalIP or external NAT, if provisioned by the platform.
- Multiple network interfaces; the proxy may restrict which addresses serve NodePort.
- Firewalls/security groups/network ACLs allowing only certain traffic.

If Internet clients cannot route to **10.0.10.12**, NodePort will not automatically turn that private address into a public endpoint.

## 6. Service Selector, EndpointSlice, and Readiness

NodePort **does not determine backend Pods by Deployment name**. For normal selector-based Services, the Service controller watches label-matched Pods and manages EndpointSlices accordingly.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-nodeport
  namespace: demo
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Pod template:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout-api
spec:
  containers:
    - name: api
      image: example.invalid/checkout-api:1.0.0
      ports:
        - name: http
          containerPort: 8080
~~~

Always check:

1. Does **Service.spec.selector** match **Pod labels** in the same namespace?
2. Is the container **actually listening** on `targetPort`?
3. Is the Pod **Ready** per its `readinessProbe`?
4. Does EndpointSlice have valid endpoints and the expected backend port?
5. Do NetworkPolicies/dataplane allow traffic to reach the Pod?

### 6.1. Inspecting EndpointSlices

~~~bash
kubectl -n demo get service api-nodeport -o wide
kubectl -n demo get pods -l 'app.kubernetes.io/name=checkout-api' -o wide
kubectl -n demo get endpointslices \
  -l 'kubernetes.io/service-name=api-nodeport'
kubectl -n demo get endpointslices \
  -l 'kubernetes.io/service-name=api-nodeport' -o yaml
~~~

In EndpointSlices, inspect endpoint addresses, **conditions.ready**, any other conditions present, **nodeName**, and ports. For selector-based Services, EndpointSlices are updated by the controller as Pods are created, become Ready, or are deleted.

**A Running Pod is not automatically a Ready endpoint.** If `readinessProbe` fails, that backend is excluded from normal traffic endpoint selection even while the Pod keeps running.

### 6.2. Without Ready Endpoints, a NodePort Can Still Exist

~~~text
NodePort Service:
  nodePort = 31234
  selector = app=api
  Ready endpoints = 0
~~~

The Service object can be created normally with an allocated `nodePort`, yet **have zero Ready Pods to serve traffic**. Clients may see timeouts, resets, connection refused, or similar errors depending on the dataplane; having a `nodePort` alone does not guarantee requests will succeed.

**publishNotReadyAddresses** serves specialized needs, primarily stateful peer discovery. Never enable it to mask failing readiness on regular APIs.

### 6.3. Do Not Confuse Selectors with Access Permissions

Selectors pick backends—**they are not ACLs**. A Service selecting the right Pods does not mean every client is authorized to call it. Access must be enforced using routing/firewalls, security groups, NetworkPolicies (if CNI-supported), authentication, TLS, and platform policies.

## 7. externalTrafficPolicy: Cluster and Local

A key setting on NodePort Services is **spec.externalTrafficPolicy**. It governs how **external entry traffic** arriving at a node is distributed to backends. The two primary values are **Cluster** and **Local**.

### 7.1. Cluster — Can Forward to Endpoints on Other Nodes

~~~yaml
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
~~~

This is normally the default when omitted.

- A node receiving NodePort traffic can forward it to a **Ready endpoint on any eligible node in the cluster**.
- Nodes **not running a backend Pod** can still act as entry points if the NodePort dataplane and network paths work.
- Can introduce a **cross-node path**, adding a hop or network overhead.
- The traffic path often involves SNAT so return packets route back properly. **The IP seen by the application may not be the original client IP**, depending on dataplane and path.
- Multiple nodes accepting NodePort does not imply each of those nodes hosts a local Ready backend.

Example diagram:

~~~mermaid
flowchart LR
    C["Client"] --> NB["Node B : 31234"]
    NB --> PR["NodePort / Service proxy"]
    PR --> PA["Ready Pod on Node A : 8080"]
    PR --> PC["Ready Pod on Node C : 8080"]
~~~

### 7.2. Local — Uses Only Local Backends for External Traffic

~~~yaml
spec:
  type: NodePort
  externalTrafficPolicy: Local
~~~

With **Local**, a node receiving NodePort traffic forwards only to backends that are **Ready and considered local on that exact node** per dataplane/controller semantics.

- If the node has a Ready local backend Pod, requests can be forwarded to that Pod.
- If the node **has no eligible local endpoints**, NodePort requests normally cannot be served at that node and **will not forward to Pods on other nodes**.
- This policy helps preserve the **client source IP** in compatible network flows because cross-node Service proxy SNAT is typically avoided.
- **Local cannot restore a source IP already rewritten by an upstream proxy/NAT.** If an upstream HTTP/TCP load balancer performs NAT, the app still sees the proxy's IP.
- Traffic distribution can become **uneven across Pods**: connection counts per node depend on how clients or upstream LBs pick nodes rather than cluster-wide Service balancing.

~~~mermaid
flowchart LR
    C["Client"] --> NA["Node A : 31234"]
    C --> NB["Node B : 31234"]
    NA --> P["Pod api on Node A"]
    NB --> X["No local Ready Pod"]
    X --> FAIL["No local backend to serve traffic"]
~~~

**Common point of confusion:** with **externalTrafficPolicy: Local**, a node still displays normal Service/port configuration even with no local endpoints; from the client side, connections to that node fail. Never conclude the entire Service is broken based on one node.

### 7.3. Comparison Table

| Concern | externalTrafficPolicy: Cluster | externalTrafficPolicy: Local |
| --- | --- | --- |
| Node with no local backend Pod | Can forward to a Pod on another node | Does not use remote-node backends for external traffic |
| Cross-node hop by Service proxy | Possible | Avoids cross-node forwarding under this policy |
| Client source IP seen by Pod | May be rewritten via SNAT/NAT | Can preserve source IP if upstream does not NAT |
| Distribution when upstream calls multiple nodes | Continues selecting endpoints cluster-wide | Selects only each node's local endpoints |
| Behavior after Pod moves to another node | Multiple nodes can still reach the Service | Old node lacking local endpoints stops serving |
| Best suited for | Flexible entry where any node can accept traffic | Client IP preservation, locality, or path control |
| Risks | Cross-node overhead, source IP loss | Nodes without local backends fail; upstream must choose healthy nodes |

### 7.4. healthCheckNodePort Is Not Automatic Health Checking for Plain NodePort

For **LoadBalancer Services** with **externalTrafficPolicy: Local**, Kubernetes provides **healthCheckNodePort** for compatible LB implementations to detect nodes with local endpoints. **Do not assume a standalone NodePort Service automatically exposes a public health check so external devices know which nodes hold Ready Pods.**

If you place a self-managed reverse proxy or load balancer in front of a `Local` NodePort, configure **health checks, node selection, and draining** accordingly. Nodes without local endpoints must be removed from the upstream target list, or clients must pick another node.

### 7.5. internalTrafficPolicy Is a Separate Concern

**spec.internalTrafficPolicy** controls backend selection when clients call the **internal Service path (ClusterIP)** on supported Kubernetes versions. It is not another name for **externalTrafficPolicy**. A Service can set different internal and external policies.

Never assume setting **internalTrafficPolicy: Local** fixes a NodePort issue for an external client; always verify which path the traffic actually takes.

## 8. Access Scope: Node IP, Routing, NAT, and Firewalls

NodePort is commonly summarized as **NodeIP:NodePort**, yet clients must actually be able to reach that Node IP.

### 8.1. InternalIP Is Not Public by Default

~~~text
Cluster in a VPC:
  worker-a InternalIP: 10.10.1.21
  worker-b InternalIP: 10.10.2.32
  NodePort: 31234

Client in same VPC with routing and firewall allowed:
  10.10.1.21:31234 -> testable

Client on Internet:
  10.10.1.21:31234 -> private IP normally unroutable publicly
~~~

For Internet clients to reach nodes, proper network architecture is required: public IPs, NAT/port forwarding, VPN/private connectivity, or a properly configured load balancer. **Kubernetes does not allocate a public endpoint just because Service type=NodePort.**

### 8.2. nodePortAddresses

In kube-proxy setups, **`--nodeport-addresses`** or **`nodePortAddresses`** in kube-proxy configuration can restrict **which node addresses/CIDRs** handle NodePort traffic. Defaults and enforcement vary by cluster and dataplane.

For example, a node may have both a private interface and a management interface. The platform may enable NodePort only on the private range and ignore management addresses. Never infer from **`kubectl get svc`** that every node interface accepts NodePort traffic.

**Note:** this is cluster-level infrastructure configuration. The lab does not alter kube-proxy or CNI settings and does not recommend changing these values in production without security and networking review.

### 8.3. Layers That Usually Need Permission

~~~mermaid
flowchart TD
    C["Client"] --> R["Route / VPN / LB / NAT to Node IP"]
    R --> F["Cloud security group / NACL / host firewall"]
    F --> NP["NodePort dataplane"]
    NP --> N["NetworkPolicy / CNI / Pod network"]
    N --> P["Ready Pod : targetPort"]
    P --> A["App listening on right port"]
~~~

A TCP timeout can happen at any layer. Check:

- The address used by the client is an unreachable **Node InternalIP**.
- Cloud security group/NACL or host firewall blocks the port/protocol.
- NodePort is restricted to other addresses via `nodePortAddresses`.
- Cluster networking/CNI dataplane is broken or cannot route to PodIP.
- NetworkPolicy blocks traffic to the Pod (when CNI enforces policies).
- Service selector has zero Ready endpoints.
- App is not listening on `targetPort` or binds only loopback inside the container.
- Node uses **externalTrafficPolicy: Local** without a local backend.

### 8.4. Source IP and NAT Vary Across Environments

An application may see an unexpected client IP because:

- Clients pass through an upstream reverse proxy or L7 LB.
- Edge/VPC or node NAT rewrites addresses.
- Service proxy applies SNAT on cross-node paths.
- Connections traverse a tunnel/overlay or another mechanism.

**Never trust a client-sent HTTP header for access control** unless proxies enforce trust boundaries and overwrite headers cleanly. If your app relies on client IPs for auditing or rate limiting, verify the **actual source IP at the Pod** and **X-Forwarded-For/Forwarded/PROXY protocol** handling (if used) with upstream systems.

### 8.5. kind, minikube, and Local Environments

In **kind**, nodes run inside Docker containers; internal container node IPs may not be directly routable from your host depending on OS and network setup. In **minikube**, **`minikube service --url`** or a tunnel creates a dev-specific access path.

Never conclude NodePort is broken solely because **`NodeIP:NodePort` fails from your laptop** if your local environment lacks a route. Conversely, **`kubectl port-forward`** succeeding only proves the API/port-forward tunnel to the backend works—**it does not test the NodePort path through Node IPs**.

## 9. NodePort and Service DNS

Kubernetes typically provides internal DNS via CoreDNS or an equivalent component. For normal Services with a ClusterIP, internal DNS names take the form:

~~~text
<service>.<namespace>.svc.<cluster-domain>
~~~

For example, when `cluster-domain` is **cluster.local**:

~~~text
api-nodeport.demo.svc.cluster.local
api-nodeport.demo.svc
api-nodeport
~~~

Short names resolve as expected only within the Pod's matching namespace/search domains and DNS policy. The real cluster domain **does not have to be `cluster.local`**, though that is common.

### 9.1. NodePort DNS Typically Returns ClusterIP, Not a List of Node IPs

Suppose a Service has:

~~~yaml
spec:
  type: NodePort
  clusterIP: 10.96.123.45
  ports:
    - port: 80
      targetPort: 8080
      nodePort: 31234
~~~

From a Pod inside the cluster, querying DNS **`api-nodeport.demo.svc.cluster.local`** typically returns **ClusterIP 10.96.123.45** (assuming SingleStack IPv4 and standard cluster DNS).

**DNS does not automatically return Node IPs with NodePorts**, nor does it create public Internet DNS records. External DNS can be configured separately to point to public IPs/LBs or a set of nodes, which is an independent external DNS and health-checking design.

### 9.2. Testing DNS Differs from Testing NodePort

Inside a Pod:

~~~bash
nslookup api-nodeport.demo.svc.cluster.local
~~~

Testing via Service DNS:

~~~text
http://api-nodeport.demo.svc.cluster.local:80/
~~~

Testing via NodePort from an authorized network:

~~~text
http://REACHABLE_NODE_IP:31234/
~~~

These three checks verify different layers. Service DNS tests name resolution; ClusterIP tests internal Service routing; NodePort tests node reachability and the external dataplane path.

### 9.3. Headless Services Are Not Like NodePort

A Service with **`clusterIP: None`** (headless) has different DNS semantics, normally used for direct endpoint/StatefulSet discovery rather than standard NodePort routing. Do not apply "NodePort DNS points to ClusterIP" rules to headless or special Services without checking `type` and `spec`.

## 10. Comparing NodePort with ClusterIP, LoadBalancer, Ingress, and Gateway

| Mechanism | Primary Entry Point | Purpose | Prerequisites |
| --- | --- | --- | --- |
| **ClusterIP** | ClusterIP or internal DNS | Service-to-Service communication inside cluster | Network path inside cluster |
| **NodePort** | Node IP : nodePort | Exposes Service port across nodes on reachable networks | Routing, firewall, nodePort dataplane, and endpoints |
| **LoadBalancer Service** | Platform-allocated LB IP/hostname | Managed cloud/bare-metal LB entrypoint | LB controller/implementation, network policies |
| **Ingress** | HTTP/HTTPS via Ingress controller | Host/path routing, TLS, reverse proxy per controller features | Ingress controller and entrypoint |
| **Gateway API** | Gateway implementation listeners/routes | Flexible routing and ownership model | Gateway controller, GatewayClasses, and config |
| **hostPort/hostNetwork** | Pod port/network directly on node | Specialized agents/workloads | Placement control, port collision avoidance, security |

**Ingress/Gateway does not replace backend Pod Services.** They usually route to Services or endpoints per controller; their actual entrypoint may use LoadBalancer, NodePort, hostNetwork, or another mechanism. NodePort may sit underneath, yet external clients do not need to know the NodePort number when a reverse proxy or LB sits in front.

### 10.1. When Should You Choose NodePort?

Suitable for:

- Learning Service and forwarding mechanics in a lab.
- Internal services with dedicated private network reachability to nodes and controlled policies.
- Backends behind a self-managed LB or reverse proxy with explicit health checks and security.
- A temporary component in a specific architecture after reviewing port exposure, monitoring, and node lifecycle.

Do not pick NodePort just because it feels "fastest to get onto the Internet" without evaluating authentication, TLS, DDoS/rate limiting, changing node IPs, firewalls, and node replacement operations.

### 10.2. NodePort Does Not Provide TLS, Authentication, or Domains

NodePort can forward **raw TCP bytes** of HTTPS if the backend app or proxy terminates TLS, yet a Kubernetes Service does not itself:

- Issue certificates.
- Enforce HTTP authentication.
- Filter requests by host/path.
- Validate JWTs.
- Provision public DNS domains.
- Rate-limit users.

An application, proxy, controller, or platform security layer must actually provide these capabilities.

## 11. Traffic Distribution and Pod/Node Changes

### 11.1. Pods Moving Between Nodes

Suppose scaling or a rollout moves a Pod from worker-a to worker-c. Once new Pods are Ready, EndpointSlice updates and the dataplane converges.

- With **Cluster**, clients can keep calling any reachable node, even one without local Pods; the dataplane forwards to endpoints on other nodes.
- With **Local**, if worker-a loses its last local Ready endpoint, NodePort requests to worker-a fail. Clients or LBs must switch to nodes hosting local backends.

NodePort does not push a list of preferred nodes to clients in `Local` mode.

### 11.2. Node Disconnection

If the node receiving traffic becomes unreachable, clients calling that **`NodeIP:NodePort`** directly fail, even though backend Pods still run on other nodes. NodePort does not move a **client-hardcoded Node IP** to another node automatically.

Fault-tolerant entry requires DNS/LB/VIP or an external mechanism managing node pools and health checks.

### 11.3. externalTrafficPolicy and Load Balancing Skew

An external LB balancing **connections evenly across nodes** does not mean backend Pods receive equal traffic:

- With **Cluster**, each node can continue distributing connections across cluster-wide endpoints.
- With **Local**, Ready Pod counts vary per node; a node with fewer Pods receiving equal node-level traffic can overload its local Pods.
- TCP keep-alive, session affinity, and backend response times also skew distribution.

For optimal topology-aware distribution, evaluate **LB policy, `trafficDistribution` (if used), proxy/CNI behavior, application behavior, and real metrics** rather than guessing from `externalTrafficPolicy`.

## 12. Security When Using NodePort

NodePort expands the **network access surface onto nodes** across addresses allowed by the dataplane. Risk increases significantly if nodes have public IPs or overly permissive security groups.

Recommended practices:

- **Never test on production or public clusters** just to practice. Use private/lab networks and dedicated namespaces.
- Restrict **security groups, NACLs, host firewalls, and network routes** to only required client ranges.
- Enforce **TLS** and **authentication/authorization** in the app or proxy layer, not relying on Service type.
- Apply **NetworkPolicy** where supported by the CNI; verify how NAT affects source CIDR matching and ingress policies.
- Apply least-privilege **RBAC** for creating/editing Services/Deployments and cluster-scoped Node reads.
- Avoid overly broad Service selectors that could expose unintended backends via NodePort.
- Monitor **allocated NodePorts, Ready endpoint counts, error rates, TCP resets/timeouts**, and node changes.
- For temporary debugging access only, prefer **kubectl port-forward** via controlled API permissions instead of opening a NodePort for convenience.
- Always delete lab NodePort Services afterward to release ports and close exposure.

**NetworkPolicy is not a firewall replacement for security groups or node firewalls.** Its enforcement and observed source addresses depend on the dataplane, CNI, and NAT; test from actual client networks.

## 13. Layers to Verify Before Diagnosing

Instead of concluding "NodePort is broken" after one failed `curl`, verify from inside out:

~~~mermaid
flowchart TD
    A["Is app running and listening on targetPort?"] --> B{"Is Pod Ready?"}
    B -->|No| X["Inspect logs, probes, resources, startup"]
    B -->|Yes| C{"Are Service selector and EndpointSlice right?"}
    C -->|No| Y["Fix labels/selector/targetPort"]
    C -->|Yes| D{"Do internal ClusterIP/DNS calls work?"}
    D -->|No| Z["Check Cluster DNS, CNI, dataplane, policies"]
    D -->|Yes| E{"Does NodeIP:NodePort work from an authorized network?"}
    E -->|No| F["Check routing, firewall, NodePort addresses, externalTrafficPolicy"]
    E -->|Yes| G["Monitor latency, distribution, and source IP"]
~~~

This separates application/backend errors from node routing issues. If internal ClusterIP works while NodePort fails, the investigation scope narrows dramatically.

## 14. Lab: HTTP Deployment and NodePort Service in a Dedicated Namespace

This lab deploys a **two-replica Deployment** serving HTTP on 8080 and a **NodePort Service** mapping **port 80 → targetPort 8080**. Kubernetes auto-allocates the **nodePort** to avoid colliding with an in-use port.

The app returns JSON containing **Pod name**, **Node name**, and **remote_addr** observed by the container. This distinguishes the receiving node from the actual backend Pod; `remote_addr` is only the address seen after any NAT/proxy hops.

**Prerequisites before testing:**

- Use an **authorized test cluster/lab namespace**, never production. If nodes have public IPs, confirm network protection because NodePort can create external exposure.
- Working `kubectl` with the right context, permissions to create Namespaces, Deployments, and Services, and read Pods/EndpointSlices in the namespace.
- Linux nodes able to pull **python:3.12-alpine**; no image build required.
- No Kubernetes `cluster-admin`, kube-proxy edits, Node label/taint edits, or Internet-wide firewall openings needed.
- Reaching NodePort from your workstation works only when node addresses are reachable and ACLs permit it. Otherwise, complete the ClusterIP/DNS checks and record the NodePort external reachability limitation for that network.

### 14.1. Step 1 — Check Context and Permissions

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl auth can-i create namespaces
kubectl create namespace nodeport-lab
kubectl auth can-i create deployments -n nodeport-lab
kubectl auth can-i create services -n nodeport-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n nodeport-lab
~~~

If **nodeport-lab** already exists, use it only if dedicated to your lab and free of others' overlapping object names. If you cannot create namespaces, use an assigned test namespace and update all **metadata.namespace** fields and **`-n`** flags.

**Never open security groups or firewalls to 0.0.0.0/0 just to run a lab.** Without a trusted client network path to nodes, verify the internal Service path first.

### 14.2. Step 2 — Save `nodeport-demo.yaml`

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nodeport-web
  namespace: nodeport-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: nodeport-web
  template:
    metadata:
      labels:
        app.kubernetes.io/name: nodeport-web
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              import os
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path == "/":
                          status = 200
                          payload = {
                              "pod": os.environ.get("POD_NAME"),
                              "node": os.environ.get("NODE_NAME"),
                              "remote_addr": self.client_address[0]
                          }
                          body = (json.dumps(payload) + "\n").encode()
                          content_type = "application/json"
                      elif self.path in ("/readyz", "/livez"):
                          status = 200
                          body = b"ok\n"
                          content_type = "text/plain"
                      else:
                          status = 404
                          body = b"not found\n"
                          content_type = "text/plain"
                      self.send_response(status)
                      self.send_header("Content-Type", content_type)
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
---
apiVersion: v1
kind: Service
metadata:
  name: nodeport-web
  namespace: nodeport-lab
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
  selector:
    app.kubernetes.io/name: nodeport-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Design choices in the manifest:**

- **Deployment replicas: 2** maintains two Pods without forcing separate nodes; the scheduler decides placement.
- **Service selector** matches Pod label **app.kubernetes.io/name: nodeport-web**.
- The HTTP server actually listens on **0.0.0.0:8080** inside the container rather than merely declaring `containerPort`.
- **targetPort: http** points to named container port 8080.
- **Service port: 80** is used when clients call ClusterIP or Service DNS.
- **NodePort** is auto-allocated by the API server because `nodePort` is omitted in YAML.
- **externalTrafficPolicy: Cluster** lets NodePort accept traffic on nodes without a local backend if networking/dataplane work.
- Pods need no Kubernetes API permissions, root user, hostNetwork, hostPath, or privileged mode, and use small resource requests/limits.
- **/readyz** and **/livez** do not call external dependencies, keeping the lab focused on Service routing.
- The app **provides no TLS/auth**, so run it only on trusted test networks.

### 14.3. Step 3 — Dry-Run and Deploy

~~~bash
kubectl apply --dry-run=server -f nodeport-demo.yaml
kubectl apply -f nodeport-demo.yaml
kubectl -n nodeport-lab rollout status \
  deployment/nodeport-web --timeout=180s
kubectl -n nodeport-lab get deployments,pods,services -o wide
~~~

**--dry-run=server** validates API schema and admission; it does not guarantee network routing or backend startup. If the rollout times out, inspect **describe pod**, events, image pulls, node resources, and readiness before testing NodePort.

### 14.4. Step 4 — Find the Allocated NodePort

~~~bash
kubectl -n nodeport-lab get service nodeport-web
kubectl -n nodeport-lab get service nodeport-web -o yaml
kubectl -n nodeport-lab get service nodeport-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}{.spec.ports[0].port}{"\n"}{.spec.ports[0].targetPort}{"\n"}{.spec.ports[0].nodePort}{"\n"}'
~~~

Illustrative example (port varies by cluster):

~~~text
ClusterIP: 10.96.123.45
Service port: 80
targetPort: http (named port, mapped to containerPort 8080)
NodePort: 31234
~~~

This is **not your actual output**. Use the real values returned by the API server, especially the auto-allocated **nodePort**.

Also check node IPs and Pod placement:

~~~bash
kubectl get nodes -o wide
kubectl -n nodeport-lab get pods \
  -l 'app.kubernetes.io/name=nodeport-web' -o wide
~~~

If Pods run only on worker-a while a client calls NodePort on worker-b, the connection can still succeed under **externalTrafficPolicy: Cluster**, provided worker-b has network connectivity to the backend.

### 14.5. Step 5 — Inspect Service Selector and EndpointSlice

~~~bash
kubectl -n nodeport-lab get pods \
  -l 'app.kubernetes.io/name=nodeport-web' --show-labels

kubectl -n nodeport-lab get endpointslices \
  -l 'kubernetes.io/service-name=nodeport-web'

kubectl -n nodeport-lab get endpointslices \
  -l 'kubernetes.io/service-name=nodeport-web' -o yaml
~~~

Verify:

- Endpoint addresses match Pod IPs.
- Endpoint port is 8080 (resolved from named `targetPort` **http**).
- **conditions.ready** reflects Pod readiness.
- **nodeName** shows which node hosts each endpoint, which explains `externalTrafficPolicy: Local` if you try the optional step.

If zero Ready endpoints exist, **do not troubleshoot firewalls first**: check Deployment/Pod readiness and selectors, then retry.

### 14.6. Step 6 — Test DNS and Internal Service via a Client Pod

Create a short-lived client Pod to test the ClusterIP/DNS path independently of Node IP routing:

~~~bash
kubectl -n nodeport-lab run dns-check \
  --image=busybox:1.36 --restart=Never \
  --command -- /bin/sh -c \
  'nslookup nodeport-web.nodeport-lab.svc.cluster.local && wget -qO- http://nodeport-web.nodeport-lab.svc.cluster.local/'

kubectl -n nodeport-lab wait \
  --for=jsonpath='{.status.phase}'=Succeeded \
  pod/dns-check --timeout=120s

kubectl -n nodeport-lab logs pod/dns-check
~~~

Expected: **nslookup** resolves the Service and the HTTP request returns JSON containing the Pod/backend name.

If your cluster DNS domain is not **cluster.local**, the command with the hardcoded domain may fail to resolve. Check the real cluster DNS domain or use the shorter **nodeport-web.nodeport-lab.svc** from inside the cluster.

If image pull or CNI fails, the client Pod may not start; inspect:

~~~bash
kubectl -n nodeport-lab describe pod dns-check
kubectl -n nodeport-lab get events --sort-by=.metadata.creationTimestamp
~~~

Clean up the client Pod after reading its logs:

~~~bash
kubectl -n nodeport-lab delete pod dns-check --ignore-not-found
~~~

**This test verifies DNS/ClusterIP and backends**, not NodePort reachability from an external client network.

### 14.7. Step 7 — Test NodePort from an Authorized Client

From a machine on an **authorized admin/lab network with a route to the node** and permitted by firewalls, use a real node address and the port read in Step 4:

~~~bash
curl -v --connect-timeout 5 --max-time 10 \
  "http://REACHABLE_NODE_IP:ALLOCATED_NODE_PORT/"
~~~

**REACHABLE_NODE_IP** and **ALLOCATED_NODE_PORT** are placeholders—replace them with your actual address and port number. Never copy them verbatim expecting DNS to resolve placeholders.

When successful, the API returns JSON like:

~~~json
{
  "pod": "nodeport-web-7f8c-example",
  "node": "worker-c",
  "remote_addr": "10.10.1.21"
}
~~~

Values are **illustrative**. **node** in JSON is the backend Pod's node, which may differ from the node `curl` connected to. **remote_addr** is the address seen after proxy/NAT, not necessarily the client machine's IP.

If you have network reachability to multiple worker nodes, test the **same nodePort** against a node with a local Pod and a node without one. With **Cluster**, both can succeed if the proxy/dataplane and node reachability work.

Do not open public ports simply because one request fails. If Node IPs are unreachable on kind/minikube/VPC, note the **lab environment boundary** and complete the internal checks first.

### 14.8. Step 8 — Optional: Observe externalTrafficPolicy Local

Try this only if your lab cluster has multiple nodes and you **know which nodes have/lack a local Ready Pod**. On shared or public environments, skip altering NodePort policies.

Switch the **lab Service's** policy:

~~~bash
kubectl -n nodeport-lab patch service nodeport-web \
  --type=merge \
  -p '{"spec":{"externalTrafficPolicy":"Local"}}'

kubectl -n nodeport-lab get service nodeport-web \
  -o jsonpath='{.spec.externalTrafficPolicy}{"\n"}'
~~~

Using the same NodePort, test:

- **Node with a local Ready Pod:** requests succeed.
- **Node without a local Ready Pod:** requests normally do not forward to Pods on other nodes and fail.
- **Node with an unready Pod:** that Pod is not treated as an eligible normal traffic backend.

Never rely on a single timeout alone to prove `Local` is the cause; cross-check EndpointSlice `nodeName`/`ready`, node addresses, and firewalls.

After observing, **restore the Cluster policy** on the lab Service:

~~~bash
kubectl -n nodeport-lab patch service nodeport-web \
  --type=merge \
  -p '{"spec":{"externalTrafficPolicy":"Cluster"}}'
~~~

For real environments managed by GitOps/Helm, update the **desired-state source** instead of only live patching. This lab uses a short-lived patch solely inside an isolated namespace.

### 14.9. Step 9 — Clean Up Resources and Close the Port

~~~bash
kubectl -n nodeport-lab delete service nodeport-web --ignore-not-found
kubectl -n nodeport-lab delete deployment nodeport-web --ignore-not-found
kubectl -n nodeport-lab delete pod dns-check --ignore-not-found
~~~

**Delete the Service first** to remove the NodePort path. Only delete namespace `nodeport-lab` if you created it exclusively and verified it contains no one else's resources.

After cleanup, verify:

~~~bash
kubectl -n nodeport-lab get services,deployments,pods
~~~

Do not treat Service deletion as proof that external firewalls/ACLs were closed if you previously opened rules manually. Clean up any external network changes via their own procedures.

## 15. Operational Guidelines When Exposing a Real Application via NodePort

### 15.1. Controlling Node Lifecycle

Nodes can be replaced during cluster autoscaler scale-downs, node drains, or infrastructure failures. If clients hardcode a single NodeIP in config, losing that node breaks requests even though Deployment replicas remain healthy on other nodes.

A production NodePort architecture typically requires an **external LB/reverse proxy/VIP** managing node addresses, running health checks, and removing unreachable nodes. When using **externalTrafficPolicy: Local**, health checks must also reflect **local Ready endpoints** to avoid sending traffic to nodes with no local backend.

### 15.2. Capacity and Topology Spread

A multi-replica Deployment whose Pods all land on a single node still creates a single point of failure. Consider **`topologySpreadConstraints`** or Pod anti-affinity to distribute Pods across nodes/zones alongside appropriate resource requests/limits and per-zone capacity.

With `Local`, backend placement also determines **which nodes can accept NodePort traffic**. With `Cluster`, any node can accept NodePort traffic, though the data path may cross nodes and incur extra network cost.

For availability-zone resilience, a Deployment can use **`topologySpreadConstraints`** with **`topologyKey: topology.kubernetes.io/zone`** and a `labelSelector` matching the Pod template. Zone spreading does not give NodePort a public IP or public DNS; it affects only Pod placement. With **externalTrafficPolicy: Local**, verify the external LB sends traffic only to nodes with **local Ready endpoints**, even when Pods are well spread across zones.

### 15.3. Readiness and Graceful Shutdown

When Pods are replaced during a RollingUpdate:

1. New Pods must start and pass startup/readiness checks.
2. EndpointSlice updates with ready backends.
3. Old Pods enter termination; the app must handle SIGTERM/draining properly.
4. Client or LB traffic must shift promptly to avoid hitting stopped backends.
5. Existing open TCP connections may still be impacted during backend replacement depending on proxies and timeouts.

**NodePort does not handle graceful shutdown for your app.** Long-lived requests or WebSockets need client, proxy, and server retry/draining strategies.

### 15.4. Multi-Layer Observability

Monitor:

- Service **Ready endpoint** count and each endpoint's node placement.
- Deployment **readyReplicas/availableReplicas**, Pod restarts, and reasons.
- Request rate, HTTP 4xx/5xx, latency, and backend timeouts.
- TCP connect errors/resets, and connection tracking/NAT pressure if the dataplane exposes metrics.
- Request counts reaching each node/LB target and each Pod.
- Client source IP observed by the app vs. at the edge LB to detect NAT/proxy effects.
- Firewall/security group changes, Node events, and CNI/kube-proxy or alternative dataplane health.

Never diagnose everything from a single `curl` or one Pod log. **The NodePort path through nodes** and **the internal ClusterIP path** can fail at different points.

## 16. Diagnosing a NodePort Service from Inside Out

When a NodePort fails, the fastest method is to **find the test closest to the backend that succeeds**, then expand layer by layer. This prevents editing firewalls when the real fault is an empty Service selector.

### 16.1. Check Deployment, Pods, and Application

~~~bash
kubectl -n production get deployments,pods -o wide
kubectl -n production describe deployment <deployment-name>
kubectl -n production describe pod <pod-name>
kubectl -n production logs <pod-name> -c <container-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Verify:

- Container Running and **Pod Ready**? If not, inspect reasons/liveness/readiness.
- Has the app **bound the right address and port**? A server listening only on **127.0.0.1:8080** inside a container cannot accept traffic arriving at `PodIP:8080`.
- Is the Pod **OOMKilled**, crash-looping, failing image pulls, or stuck Pending?
- Does `readinessProbe` target the right port/path? A `Ready=false` Pod will not serve normal traffic.

### 16.2. Check Service Configuration and Endpoints

~~~bash
kubectl -n production get service <service-name> -o yaml
kubectl -n production get pods --show-labels -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=<service-name>' -o yaml
~~~

Compare directly:

- Is **spec.type** actually **NodePort**?
- What is **spec.ports[].port**?
- What is the allocated **spec.ports[].nodePort**?
- Does **spec.ports[].targetPort** point to the app's real named port or port number?
- Does **spec.selector** match Pod labels in the same namespace?
- Do EndpointSlices contain valid addresses and **conditions.ready**?
- Is **externalTrafficPolicy** `Cluster` or `Local`?

**A Service with no Ready endpoints** is a different problem from an **unreachable node**. Never edit public DNS before checking endpoints.

### 16.3. Test DNS/ClusterIP from a Client Pod

Testing from a client Pod in the namespace isolates the internal path:

~~~text
Client Pod -> Service DNS/ClusterIP:port -> Ready PodIP:targetPort
~~~

If this fails, inspect CoreDNS, Service dataplane, NetworkPolicies, backend app, and Pod network. If this works while external NodePort fails, focus on node routes, node addresses, firewalls, NodePort address filtering, and `externalTrafficPolicy`.

**kubectl port-forward** is useful to verify the backend app responds, yet it uses a completely different path; it does not prove NodePort is open or routed on nodes.

### 16.4. Check Node IP and Port Being Used

~~~bash
kubectl get nodes -o wide
kubectl -n production get service <service-name> \
  -o jsonpath='{.spec.ports[0].nodePort}{"\n"}'
kubectl -n production get service <service-name> \
  -o jsonpath='{.spec.externalTrafficPolicy}{"\n"}'
~~~

From an authorized network, connect to the **actual reachable Node IP** and **exact NodePort**. A node with an ExternalIP whose firewall only allows other ports remains unreachable on NodePort.

If the Service has multiple ports, **`spec.ports[0]`** may not be the port you want. Read the entire Service YAML, port names, and protocols before indexing.

### 16.5. Evaluate Cluster vs. Local in Context

With **Cluster**:

- Nodes without a local Pod should still accept traffic.
- If only one node fails, suspect that node's IP, firewall, node dataplane, or network path.
- If all nodes fail while internal ClusterIP works, check routing/ACLs/cluster-level NodePort support.

With **Local**:

- Expect success only on nodes holding a **local Ready endpoint**.
- Failure on a node without local Pods may be **expected policy behavior**.
- If an external LB sends traffic to every node regardless of local endpoints, fix LB target health/selection rather than just adding replicas.

### 16.6. Distinguishing Timeouts, Refusals, and HTTP Errors

| Client Observation | Investigation Clue | What Cannot Be Concluded Immediately |
| --- | --- | --- |
| **Connection timeout** | Routing/firewall, dataplane drop, no endpoint per policy | Definitely a Pod crash or definitely a firewall |
| **Connection refused/reset** | No listener/route/backend, or dataplane/app closed connection | NodePort wasn't allocated |
| **HTTP 200 with wrong content** | Hit wrong Service/backend or app returned wrong response | Networking is definitely broken |
| **HTTP 404** | App/proxy returned 404 for wrong path/host | NodePort isn't working |
| **HTTP 502/503 from upstream proxy** | Proxy/LB cannot reach upstream or backend failed | Directly a kube-proxy bug |
| **Pod Ready yet NodePort fails** | External entry, ACLs, node routes, Local policy, NAT | Readiness guarantees external access |
| **Intermittent success** | Some nodes unreachable, fluctuating Local endpoints, timeouts | Just bump CPU limits |
| **Source IP in app differs from client** | NAT, upstream proxy, externalTrafficPolicy, CNI | Kubernetes definitely performed SNAT |

**An HTTP response with a clear status code** proves the request reached an application or proxy endpoint; identify the exact hop and host/path before blaming NodePort.

## 17. Advanced Scenarios

### 17.1. Service sessionAffinity: ClientIP

A Service can declare:

~~~yaml
spec:
  sessionAffinity: ClientIP
~~~

When supported by the dataplane, this increases the likelihood that connections from the same client IP stick to a given backend during the affinity window. However:

- Multiple clients behind NAT share one source IP.
- If client IP is SNATed at NodePort or upstream, affinity keys on a non-end-user IP.
- Affinity cannot prevent switching backends when a Pod is deleted or becomes NotReady.
- It does not replace an application session store or shared state.

Never rely on `sessionAffinity` as a substitute for authentication or user session persistence.

### 17.2. Dual-Stack IPv4/IPv6

Services can configure IPv4/IPv6 under cluster dual-stack policies. NodePort reachability over IPv6 depends on:

- Nodes having IPv6 addresses and valid IPv6 network paths.
- Supporting Service IP family / IP family policy.
- NodePort dataplane handling that address family.
- Firewalls, upstream NAT/LB, and the app supporting that family.

Do not infer IPv6 NodePort works because IPv4 works. Internal Service DNS can return records for ClusterIP IP families, which is separate from public DNS for Node IPs.

### 17.3. UDP and SCTP

NodePort is not limited to TCP. However:

- UDP has no TCP handshake or HTTP response, requiring protocol-appropriate test clients.
- Firewalls/NACLs usually separate rules by protocol.
- Application-level timeouts and packet loss behave differently from TCP.
- SCTP requires support across cluster, OS, CNI/dataplane, and Kubernetes version.

Never test a **`protocol: UDP`** Service with **HTTP/TCP `curl`** and report the Service as broken.

### 17.4. Multi-Port Services

With multiple Service ports, give each a distinct **name** and ensure every port maps to the right `targetPort`, `nodePort`, and `protocol`. When inspecting via API:

~~~bash
kubectl -n production get service <service-name> -o yaml
~~~

Never inspect only **`spec.ports[0]`** if the Service exposes HTTP, metrics, and gRPC ports. Each path uses its own port and protocol, and you should evaluate **whether metrics/admin ports should even be exposed via NodePort**.

### 17.5. NodePorts Backed by Non-kube-proxy Dataplanes

When a cluster uses eBPF service load balancing or another proxy mechanism, the logical model **Node IP:NodePort → backend Pod** remains the starting point, yet implementation details such as:

- Presence or absence of iptables rules,
- Endpoint selection and session affinity mechanics,
- SNAT and client source IP behavior,
- Node address restrictions,
- NetworkPolicy enforcement,
- Relevant metrics components,

may differ. **Never rewrite iptables or reinstall kube-proxy without first confirming which dataplane the cluster runs.** For deep issues, follow the specific CNI/platform documentation and observability procedures.

### 17.6. Selectorless Services

Kubernetes supports Services without selectors and manually managed EndpointSlices for special integrations. There, a Service not selecting Pods by labels is **intentional**, while accurate EndpointSlices, ownership, and security become the operator's responsibility. This lab uses a **selector-based Service** for straightforward observation without manual endpoint management.

## 18. Common NodePort Troubleshooting Table

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Service has NodePort yet zero backends | Wrong selector or unready Pods | Labels, readiness, EndpointSlices |
| Client calls `NodeIP:80` and fails | Confused Service port 80 with `nodePort` | Check `spec.ports[].nodePort` |
| In-cluster Service DNS works, laptop fails | No route to Node IP, ACL/firewall | Node IP, VPC/VPN, security groups, `nodePortAddresses` |
| Works on node with Pod, fails on others | `externalTrafficPolicy: Local` or node network error | EndpointSlice `nodeName`, policy, node reachability |
| All nodes time out from Internet | Private nodes or blocked public traffic | IP/NAT/LB architecture, firewalls |
| Service has NodePort yet `ss` shows no LISTEN | Dataplane uses packet rules/eBPF instead of userspace listener | Confirm Service proxy implementation |
| Pod Running yet EndpointSlice not Ready | `readinessProbe` failing | Pod conditions, logs, probe endpoint |
| Service `targetPort` is `http` yet Pod lacks named port | Cannot resolve right target | Pod ports and Service `targetPort` |
| TCP connects yet returns HTTP 404 | Wrong path, Host header, or app routing | Response headers, app/proxy logs |
| HTTP requests skew toward one Pod | Connection reuse, session affinity, routing policy | Requests/connections and backend metrics |
| Need client IP yet app sees node IP | SNAT/NAT at Service or upstream | `externalTrafficPolicy`, packet path, proxy config |
| `externalTrafficPolicy: Local` times out after rollout | Local Ready endpoint moved to another node | Pod placement, upstream health checks |
| Ingress works while direct NodePort fails | Ingress uses a separate path or LB port mapping | Separate Ingress path from NodePort path |
| Port-forward works while NodePort fails | Port-forward bypasses Node IP/port path | Test `NodeIP:nodePort` from proper network |
| NodePort allocation rejected | Port outside range, already taken, or API policy | API error, configured `nodePort` range |
| Service recreated and port changed | Auto-reallocated NodePort | Update firewalls/clients/LB or manage ports explicitly |
| Brief errors when new Pods appear | Readiness/termination/draining uncoordinated | EndpointSlice, probes, rollout, logs |
| ClusterIP works while UDP NodePort fails | UDP firewall or protocol dataplane issue | Service protocol, network ACLs, CNI |
| NetworkPolicy exists yet traffic still enters | CNI doesn't enforce policy or NAT alters source IP | CNI support, policy selectors, packet path |
| Service DNS does not resolve externally | Cluster DNS is internal namespace DNS | Use external DNS / LB entrypoint as appropriate |
| NodePort scanned or attacked | Port open on nodes with public route | Restrict network, enforce auth/TLS, security monitoring |

## 19. Safe NodePort Deployment Checklist

Before releasing a NodePort Service:

1. **Purpose:** Is NodePort truly needed, or is ClusterIP/Ingress/Gateway/LoadBalancer better?
2. **Scope:** Which Node IPs are reachable from clients—private/VPN or public?
3. **Port range:** Verified allocated `nodePort` or manual port falls within the valid range?
4. **Mapping:** Verified `port`, `targetPort`, `nodePort`, port names, and protocols?
5. **Backends:** Does Service selector match Pod labels, and does EndpointSlice have Ready endpoints?
6. **Readiness:** Do Pods report Ready only when the app can genuinely serve requests?
7. **Placement:** For `Local`, do all traffic-receiving nodes host local Ready endpoints?
8. **Policy:** Does `Cluster` or `Local` fit source IP, cross-node hop, and LB health needs?
9. **Firewalls:** Is NodePort restricted strictly to required networks/sources, never open to the whole Internet by default?
10. **NetworkPolicy:** Does CNI enforce it, and how does NAT affect source IP matching?
11. **TLS and auth:** Who terminates TLS, and who authenticates/authorizes clients?
12. **Node lifecycle:** Do clients/LBs automatically drop failed or replaced nodes?
13. **Ingress/LB:** If an upstream LB exists, are health checks, timeouts, and draining tuned?
14. **Capacity:** Do Pod resources and spread across nodes/zones avoid single points of failure?
15. **Rolling updates:** Are readiness, EndpointSlice updates, and graceful shutdown verified across Pod replacement?
16. **Monitoring:** Are metrics/logs tracking NodePort traffic, Ready backends, error rates, timeouts, and node reachability?
17. **GitOps:** Are Service/port changes tracked in the desired-state repository with a rollback plan?
18. **RBAC:** Do Service creators and Node readers follow least privilege?
19. **Testing:** Tested Pod → ClusterIP/DNS → NodePort separately from a real client?
20. **Cleanup:** Are temporary NodePorts and firewall rules closed once lab/testing finishes?

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "NodePort is a public IP" | It is a port accessed via a routable Node IP, not a public IP allocation |
| "NodePort uses port=80 so call NodeIP:80" | You must call **`NodeIP:nodePort`**, usually a port different from 80 |
| "targetPort is the port opened on the node" | `targetPort` is the port on the backend Pod |
| "containerPort opens firewall ports" | `containerPort` is a container declaration; the app must actually listen |
| "NodePort is identical to hostPort" | NodePort belongs to a Service/dataplane and routes to multiple endpoints |
| "A node without a Pod cannot serve NodePort" | With `Cluster`, it can forward to backends on other nodes |
| "externalTrafficPolicy Local still forwards cross-node when empty" | `Local` selects only local backends for external traffic |
| "externalTrafficPolicy Cluster always keeps client IP" | NAT/SNAT can replace the source IP seen at the Pod |
| "Local always guarantees real end-user IP" | Upstream proxies/NAT can still rewrite the source IP |
| "Load balancers get automatic health checks for plain NodePorts" | Upstream health checks must be configured; `healthCheckNodePort` applies to compatible LB Services |
| "Internal NodePort DNS returns Node IPs" | Standard Service DNS returns the ClusterIP |
| "NodePort creates public DNS domains" | Public DNS is a separate system |
| "Having a nodePort means the firewall is open" | ACLs, routing, or firewalls can still block traffic |
| "No LISTEN port in ss means NodePort is broken" | Service proxies can use packet rewriting or eBPF |
| "Pod Running means NodePort has a Ready endpoint" | Readiness and EndpointSlices must be verified |
| "Port-forward working proves NodePort works externally" | Port-forward uses a completely different path |
| "NodePort automatically provides TLS/auth" | TLS and auth must be implemented by app, proxy, or controller |
| "Services load-balance every HTTP request evenly" | Connection reuse and dataplane algorithms can skew distribution |
| "All Node IPs are Internet-reachable" | InternalIPs usually have no public route |
| "NetworkPolicy always blocks all paths to NodePort" | Depends on CNI enforcement, NAT, and infrastructure policies |
| "Service type NodePort is mandatory for every Ingress" | Depends on Ingress/Gateway controller and entrypoint design |

## 21. Self-Check Questions

1. What capability does a **NodePort** Service add over **ClusterIP**?
2. Given **port: 80, targetPort: 8080, nodePort: 31234**, which ports do in-cluster clients and node-reaching clients use?
3. How does **containerPort** differ from **targetPort** and **hostPort**?
4. Does NodePort turn a Node InternalIP into a public IP? Why or why not?
5. Why can a node with no local backend Pod still accept NodePort traffic under **externalTrafficPolicy: Cluster**?
6. With **externalTrafficPolicy: Local**, what happens if a client calls a node lacking any local Ready endpoint?
7. Why can `Local` help preserve source IP yet still not guarantee the app sees the original user IP behind an upstream proxy/NAT?
8. How do **Service selector** and **EndpointSlice** affect the NodePort path?
9. Is a Running Pod whose `readinessProbe` fails used as a normal traffic-serving endpoint?
10. What is the common default range for auto-allocated NodePorts, and which command retrieves the assigned port?
11. Why is seeing no LISTEN socket for `nodePort` not proof that NodePort is broken?
12. How can **nodePortAddresses** restrict which node addresses serve NodePort?
13. Why does a successful **kubectl port-forward** not prove NodePort works from outside the cluster?
14. What type of IP does standard NodePort DNS **`api.demo.svc.cluster.local`** resolve to?
15. When NodePort works inside kind yet a laptop cannot reach the NodeIP, which network architecture layer must you inspect?
16. Why should you distinguish an **HTTP 404** from a **connection timeout** during diagnosis?
17. A NodePort Service has both TCP and UDP ports; why can't TCP `curl` test the UDP flow?
18. When a Deployment rollout moves backend Pods between nodes, what difference does **Cluster vs. Local** make?
19. If a client hardcodes one node's NodeIP and that node is deleted, does the Service automatically update the client's IP?
20. When you need TLS, auth, host-based routing, and public DNS, why is NodePort alone usually insufficient?
21. At what level can NetworkPolicy affect NodePort traffic, and why must NAT/CNI be considered?
22. In the lab, what is the difference between testing DNS/ClusterIP and testing NodePort?
23. If EndpointSlice has zero Ready endpoints, why won't opening more firewall ports fix the issue?
24. With `Local` behind an external LB, which nodes must health checks track?
25. In production, why must NodePort be paired with readiness, topology spread, node lifecycle handling, and monitoring?

**Key Takeaways:** **NodePort allows accessing a Service via `Node IP:nodePort` within actually permitted network scope**, while preserving the internal ClusterIP/DNS path. **port** is the Service port, **targetPort** is the backend port, and **nodePort** is the node-entry port. **externalTrafficPolicy: Cluster** can forward to Pods on other nodes, whereas **Local** uses only local endpoints for external traffic with trade-offs for source IP and health checking. Always inspect **routing, firewalls, Service selectors, EndpointSlices, readiness, CNI/dataplane, and security**, rather than assuming creating a NodePort Service makes a service secure or Internet-reachable.
