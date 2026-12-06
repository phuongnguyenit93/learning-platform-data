# Same-Node, Cross-Node, and External Pod Communication

> **Chapter:** Cluster Networking  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Scope:** Pod packet paths, inter-node networking, Services and DNS, egress to external systems, NetworkPolicy boundaries, and observation/troubleshooting workflows.

Kubernetes orchestrates Pods, Deployments, and Services according to the **desired state** principle. An application may be placed on any node meeting scheduling constraints; Pods may be recreated on another node during deployments, updates, or recovery. Therefore, cluster networking must enable applications to exchange data **regardless of whether two containers happen to land on the same machine or different machines**.

To operate safely, learners must distinguish three common paths:

1. **Pod A → Pod B on the same node:** traffic traverses the node-internal datapath organized by CNI/runtime and the OS.
2. **Pod A → Pod B on two different nodes:** data must traverse inter-node network infrastructure via native routing or CNI overlay/tunnel mechanisms.
3. **Pod A → external service outside the cluster:** beyond routing and DNS, you must account for egress gateways, SNAT/masquerade, firewalls, NetworkPolicy, proxies, and TLS.

**Remember from the start:** Pod IP, Service ClusterIP, Node address, DNS address, and public egress IP are **different concepts**. Kubernetes has a common **connectivity model**, yet does not force every cluster to use the exact same bridges, tunnels, iptables, or eBPF.

## Learning Objectives

After this lesson, you can:

1. Describe key address types: Pod IP, node IP, Service ClusterIP, endpoint IP, DNS hostname, and externally observed source address.
2. Explain why two containers in the **same Pod** can use `localhost`, whereas **two different Pods** must use a Pod IP or a Service address.
3. Diagram typical **same-node** Pod-to-Pod paths through network namespaces, veths, and CNI bridges/routing/eBPF.
4. Compare cross-node communication using **overlay encapsulation** versus **native/direct routing**, understanding infrastructure routing, MTU, and firewall conditions.
5. Understand the roles of Service, ClusterIP, EndpointSlice, `kube-proxy` or alternative dataplanes, and CoreDNS.
6. Analyze connections from Pods to external databases/APIs across DNS, routes, SNAT, NAT gateways, proxies, NetworkPolicy, and TLS.
7. Distinguish **outbound** egress from **inbound** ingress via NodePort, LoadBalancer, or Gateway/Ingress.
8. Use `kubectl` and in-Pod tools to isolate **DNS, TCP connectivity, TLS, HTTP, Service endpoint, CNI, and egress policy** issues.
9. Practice a non-privileged Deployment + Service + client Pod in a lab namespace, comparing direct Pod IP calls with Service calls.
10. Design appropriate security controls, observability, and troubleshooting when workloads move across nodes or autoscale.

## 1. Map of Addresses Inside a Cluster

Consider the following illustrative model. All IP addresses are **fictional values**: some belong to documentation ranges and others to common private ranges; they do not represent real configurations on every cluster.

~~~text
                      Kubernetes cluster
   ┌───────────────────────────────────────────────────────┐
   │ Node A: 192.0.2.11                                   │
   │  Pod frontend-a: 10.244.1.10                         │
   │  Pod worker-a:   10.244.1.11                         │
   │                │                                     │
   │                └── CNI / node datapath               │
   │                          │                           │
   │  ───────── underlay network / tunnel / route ─────── │
   │                          │                           │
   │ Node B: 192.0.2.12    ───┘                           │
   │  Pod catalog-b: 10.244.2.20                          │
   │  Pod catalog-c: 10.244.2.21                          │
   │                                                       │
   │ Service catalog: ClusterIP 10.96.10.50:8080          │
   │ DNS: catalog.demo.svc.cluster.local                  │
   └───────────────────────────────────────────────────────┘
                   │
                   │ egress via routing / possible SNAT
                   ▼
          External API / database outside cluster
~~~

### 1.1. Addresses Have Different Responsibilities

| Concept | Illustrative Example | Who Uses It? | Characteristics |
| --- | --- | --- | --- |
| **Node IP** | `192.0.2.11` | Infrastructure/kubelet/underlay | Node communication address; a node can have multiple interfaces/IPs |
| **Pod IP** | `10.244.1.10` | Pod-to-Pod or endpoint | Assigned to **one Pod**; may change when the Pod is recreated |
| **Container localhost** | `127.0.0.1` | Containers **in the same Pod** | Containers sharing the Pod network namespace typically share loopback |
| **ClusterIP** | `10.96.10.50` | In-cluster clients calling a Service | Logical Service VIP, not a permanent IP of one Pod |
| **Endpoint IP** | `10.244.2.20` | Dataplane forwarding to real backends | Usually the Pod IP of a Pod selected by the Service |
| **Service DNS** | `catalog.demo.svc.cluster.local` | Clients wanting a stable name | Typically resolves to the ClusterIP of a regular Service |
| **Public egress IP** | Gateway/NAT IP assigned by infrastructure | Observed by external services | Can differ from both Pod IP and Node IP |

**Note:** `192.0.2.0/24` is a documentation range; examples are not for applying to clusters. Actual Pod CIDR and Service CIDR depend on CNI/cluster configuration, not necessarily `10.244.0.0/16` and `10.96.0.0/12`.

### 1.2. Pod IP Is Not Service IP

If you run:

~~~bash
kubectl -n demo get pods -o wide
kubectl -n demo get services -o wide
kubectl -n demo get endpointslices
~~~

you can see a Service has **one ClusterIP** while multiple backend Pods have **different IPs**. This is why Services are useful: clients do not have to track which Pod just changed IP during a rollout.

**ClusterIP is not guaranteed to be reachable from the Internet or machines outside the cluster.** It is a virtual address served by the cluster dataplane and networks with appropriate routing/handling.

### 1.3. Standard Networking Model

At the Kubernetes model level, it is generally expected that:

- Every Pod has its own IP address within the cluster scope, except special configurations like `hostNetwork`.
- Containers in the same Pod share a network namespace, IP, and port space.
- Pods can communicate directly with other Pods via Pod IP, **without requiring applications to perform NAT themselves for Pod-to-Pod addressing**.
- Kubelet and node components can communicate with Pods per the networking model requirements, with implementations varying by runtime/CNI.

**The model does not imply connectivity is permitted under all conditions:** NetworkPolicy, firewalls, routes, CNI, service meshes, or additional security rules can still block traffic. Nor does it mean the network **automatically encrypts** traffic between nodes; encryption depends on application protocols or CNI/infrastructure.

## 2. Distinguishing `localhost` Within a Pod from Communication Between Two Pods

### 2.1. Two Containers in the Same Pod

A Pod may have container `app` listening on TCP `8080` and container `proxy` calling `http://127.0.0.1:8080`. This works because they normally share the **same network namespace**, including the Pod IP and loopback.

~~~text
Pod frontend-0 (IP 10.244.1.10)
  ├── Container app:   listen 0.0.0.0:8080
  └── Container proxy: connect 127.0.0.1:8080
            │
            └── shared network namespace / localhost
~~~

**Ports are shared resources within a Pod.** If two containers both attempt to bind `0.0.0.0:8080` in the same namespace, an `address already in use` conflict occurs. Two containers do not each receive their own IP/port namespace simply by running in two containers.

### 2.2. Two Different Pods, Even on the Same Node

~~~text
Pod frontend-a IP 10.244.1.10
  app calls 127.0.0.1:8080  → Pod frontend-a itself

Pod catalog-a IP 10.244.1.20
  server listen :8080

To call catalog-a from frontend-a:
  http://10.244.1.20:8080
  or http://catalog:8080 if a Service exists
~~~

**Common mistake:** Thinking Pod A and Pod B on the same node can use `localhost`. In fact, **`localhost` belongs to a network namespace**, not "every container on the node." Loopback is shared only among containers in the same Pod or special namespace setups.

### 2.3. Containers Must Listen on the Right Interface

If a server in Pod B only binds `127.0.0.1:8080`, it can be called from Pod B itself, yet **Pod A calling Pod B's IP cannot get in**. For other Pods to connect, the server usually must listen on **`0.0.0.0:8080` or the specific Pod IP**, then control access with NetworkPolicy/TLS/application auth.

~~~text
Bind 127.0.0.1:8080 → only that Pod's loopback
Bind 0.0.0.0:8080   → applicable IPv4 interfaces, including Pod IP
~~~

Do not view `0.0.0.0` as "automatically open to the Internet": whether the Internet can reach the Pod still depends on routes, Service/ingress, policies, and infrastructure. However, binding all interfaces widens the receiving surface on the Pod network, so restrict access appropriately.

## 3. Same-Node Pod-to-Pod: Where Does Data Flow?

### 3.1. A Common Implementation

Many CNIs place one end of a veth pair inside the Pod's network namespace and the other end on the node. A Linux bridge, routing table, iptables/nftables, or eBPF datapath connects those interfaces. Not every cluster uses bridges or veth pairs in the exact same way.

~~~mermaid
flowchart LR
    PA["Pod A\n10.244.1.10:random"] --> VA["Pod netns A / veth"]
    VA --> DP["Node datapath:\nbridge, routing, or eBPF"]
    DP --> VB["veth / Pod netns B"]
    VB --> PB["Pod B\n10.244.1.20:8080"]
~~~

When Pod A sends a TCP packet to `10.244.1.20:8080`:

1. The application resolves the destination address if using a hostname, then opens a TCP socket.
2. Packets leave Pod A's network namespace through the CNI-prepared interface.
3. The dataplane on the **same node** forwards packets to Pod B's namespace if routes/policies allow.
4. Pod B's TCP stack receives the packets and delivers them to the listening process.
5. Responses return to Pod A; packets do not need to hit a physical switch on this standard path.

**Do not assume "same-node means packets definitely bypass all datapath/service logic."** If Pod A calls a **Service ClusterIP** rather than a Pod IP, packets still pass through Service translation logic even if the endpoint is on the same node; a service mesh or eBPF CNI can also introduce extra paths.

### 3.2. Conditions for a Successful Connection

| Condition | If Missing, You May See |
| --- | --- |
| Pod B has a Pod IP and network setup completed | Pod `ContainerCreating`, no usable endpoint yet |
| Process B listens on the right interface/port | `Connection refused` or timeout depending on path |
| CNI dataplane on the node works | Timeout, packet drops, Pod missing routes |
| NetworkPolicy/host firewall permits | Timeout/drop or TCP RST depending on mechanism |
| Application protocol matches | HTTP 400/404/500 despite TCP success |
| TLS hostname/certificate is valid | TLS handshake/verification error |

**`containerPort` in a manifest is only metadata**; it does not make a process listen on that port and usually does not act as an internal firewall switch. You must verify the **actual process** and relevant policies.

### 3.3. Does Same-Node Traffic Need NAT?

In the direct Kubernetes Pod-to-Pod model, clients normally see the **source Pod IP and destination Pod IP**; no NAT between Pods is required. However, actual dataplanes may apply translation in specific scenarios such as Service calls, hairpinning, or CNI/mesh specifics.

**Do not reason from a blanket "Kubernetes never uses NAT" statement.** Separate:

- **Pod IP → Pod IP:** direct model.
- **Pod IP → ClusterIP → endpoint Pod IP:** typically involves Service NAT or equivalent forwarding logic.
- **Pod IP → external IP:** may involve SNAT/masquerade/egress gateway.

### 3.4. Is Same-Node Always Faster?

A node-internal path generally avoids extra network hops and underlay dependencies, yet **latency, bandwidth, and performance** are also governed by:

- CNI datapath (bridge, veth, eBPF, vSwitch), conntrack, and policy enforcement.
- CPU contention, softirqs, IRQs, kernel networking, and CPU limits.
- Sidecars/service mesh mTLS, proxy hops, and L7 routing.
- Application serialization, HTTP connection pooling, and database calls.

Do not make fixed promises that same-node is always faster than cross-node or ignore topology design just to chase microseconds. Measure with real telemetry and evaluate fault tolerance.

## 4. Pod-to-Pod Across Two Different Nodes

With Pod A on Node A and Pod B on Node B, packets must be transported across the **network connecting the two nodes**. Kubernetes requires CNI/cluster networking to establish the logical path, yet **does not dictate that every cluster use an overlay**.

### 4.1. General Path

~~~mermaid
flowchart LR
    A["Pod A\n10.244.1.10"] --> NA["Node A dataplane\nroute, policy"]
    NA --> U["Underlay network\n192.0.2.11 ⇄ 192.0.2.12"]
    U --> NB["Node B dataplane\nroute, policy"]
    NB --> B["Pod B\n10.244.2.20"]
~~~

The path typically consists of:

1. Pod A sends packets to Pod B's IP, e.g., via the route in the Pod namespace.
2. Node A / dataplane looks up which node hosts Pod B.
3. Packets travel across the underlay network to the destination node (either **encapsulated** or **natively routed**).
4. Node B delivers packets into Pod B's namespace.
5. Responses need a return path; routes/firewalls/policies in **both directions** matter.

### 4.2. Overlay/Tunnel Model

Some CNIs use VXLAN, Geneve, or a similar tunneling mechanism:

~~~text
Original inner packet:
  Src Pod A: 10.244.1.10
  Dst Pod B: 10.244.2.20

Encapsulated outer packet:
  Src Node A: 192.0.2.11
  Dst Node B: 192.0.2.12
  Payload: inner Pod-to-Pod packet
~~~

When Node B receives the outer packet, its dataplane decapsulates it and forwards the inner packet to Pod B. Depending on the system, tunnels may be handled by the kernel, eBPF, or software/network appliances.

**Consequences:**

- The underlay must permit the corresponding tunnel protocol/ports across inter-node firewalls.
- Encapsulation adds headers, **reducing the effective MTU** available for in-Pod packets.
- Overlay **does not automatically guarantee encrypted traffic**. Encapsulation only changes transport; data confidentiality requires TLS/mTLS or CNI/infrastructure encryption (such as IPsec/WireGuard if deployed).
- Node-to-node reachability remains foundational. Tunnels cannot bypass blocked baseline firewalls or routes.

### 4.3. Native/Direct Routing Model

Some CNIs and cloud networks route directly to Pod CIDRs/Pod IPs instead of encapsulating every packet:

~~~text
Node A knows the route to 10.244.2.0/24 via Node B / underlay route
             ↓
Packets retain Pod IPs at the IP layer matching the routing model
             ↓
Node B receives and forwards to Pod B
~~~

To work:

- Routers, VPC route tables, BGP, or CNI route distribution must know paths to Pod subnets.
- Underlays/firewalls must permit traffic with those source/destination IPs.
- No overlapping CIDRs may cause misrouting.
- Return routes must be valid; asymmetric routes and stateful firewalls can cause one-way failures.

**Native routing is not automatically better than overlay in every cluster.** The choice depends on topology, scale, network fabric capabilities, cloud provider limits, policies, MTU, and operations.

### 4.4. Comparison Table

| Aspect | Overlay | Native/Direct Routing |
| --- | --- | --- |
| Cross-node transport | Encapsulates Pod packets inside underlay packets | Routes Pod packets across a network aware of Pod CIDRs/IPs |
| Underlying network requirement | Node IP reachability + tunnel traffic allowed | Routes/ACLs/underlay to Pod CIDRs or IPs |
| MTU | Must subtract encapsulation overhead | Potentially less overhead, though still path-dependent |
| Logical source/dest IPs | Pod A ↔ Pod B in inner packet | Usually Pod A ↔ Pod B directly |
| Complexity | Tunnel config, endpoint state, policies | Route management, BGP/VPC routes, firewalls, and CIDRs |
| Encryption | **Not by default** | **Not by default** |
| Failure examples | Blocked tunnel traffic, wrong MTU, stale tunnel endpoints | Missing routes, asymmetric routes, ACL blocking Pod CIDR |

### 4.5. What Does CNI Do and Not Do?

**CNI (Container Network Interface)** integrates networking with the container runtime and CNI plugins/implementations. Depending on the plugin, the system may handle:

- Creating network interfaces / network namespace integration for Pods.
- Allocating Pod IPs via IPAM or infrastructure mechanisms.
- Installing routes, bridges, tunnels, policies, and/or eBPF maps.
- Distributing route/endpoint information across nodes.
- Supporting NetworkPolicy/observability/encryption if the plugin and deployed configuration provide them.

**Not every CNI plugin supports NetworkPolicy**, nor must every plugin use bridges/overlays. Do not guess a cluster's architecture from a single Pod IP output; inspect the actual managed platform configuration—though this lesson does not require editing CNI.

### 4.6. MTU and Errors Occurring Only on Large Responses

MTU is the network-layer packet size a link can carry. With overlays, encapsulation headers reduce effective payload size. A connection might show:

- DNS works.
- TCP connect succeeds.
- Small HTTP requests receive responses.
- Yet large TLS handshakes, uploads, or large responses time out/hang when Path MTU Discovery/fragmentation is blocked.

This can be an **MTU/PMTUD/ICMP filtering** problem, not a Service selector issue. Diagnostics must compare payload sizes, same-node vs. cross-node paths, CNI MTU config, packet drops, and network paths per infrastructure runbooks. Never blindly alter production node interface MTUs to test.

### 4.7. When a Node Fails and Pods Are Recreated

A Deployment may recreate Pod B on Node C, assigning `10.244.3.20` instead of `10.244.2.20`. If clients hard-code the old IP, connections fail. **Services/DNS** stabilize the logical access point by updating endpoints once the new Pod is Ready.

Therefore, regular applications should call **Service DNS** instead of pinning Pod IPs. Exceptions are software needing per-member communication like database clusters; in those cases use per-Pod DNS / headless Services or dedicated controller/leader discovery.

## 5. Service and DNS: Calling a Logical Name Instead of Tracking Pod IPs

Calling a Pod IP directly suits labs and diagnostics, yet when an application runs on a multi-replica Deployment, Pod IPs change with scheduling, rollouts, and scaling.

### 5.1. Regular Service

Example:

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
      port: 8080
      targetPort: 8080
~~~

With two backend Pods carrying label `app=catalog`, the Service provides the logical name:

~~~text
catalog.demo.svc.cluster.local:8080
~~~

Within the same namespace `demo`, clients can usually use the short name:

~~~text
http://catalog:8080/
~~~

From another namespace, use the namespace-qualified name such as `catalog.demo.svc` or the appropriate FQDN.

### 5.2. Data Path Through ClusterIP

~~~mermaid
flowchart LR
    A["Client Pod\nGET http://catalog:8080"] --> DNS["CoreDNS:\ncatalog → ClusterIP"]
    DNS --> VIP["Service ClusterIP\n10.96.10.50:8080"]
    VIP --> DP["kube-proxy or eBPF dataplane"]
    DP --> EP["EndpointSlice:\nPod catalog-a/b"]
    EP --> B["Chosen endpoint Pod\n10.244.2.20:8080"]
~~~

Logically:

1. The client resolves the Service hostname to the appropriate address/record.
2. The client opens a TCP connection to the ClusterIP and Service port.
3. The cluster dataplane forwards traffic to an eligible backend endpoint. Implementations may use **iptables, nftables, IPVS, or eBPF/alternatives**, depending on the cluster.
4. If the chosen backend is on another node, packets traverse the **cross-node dataplane** as in section 4.
5. Responses return to the client via connection tracking / dataplane state.

**A Service ClusterIP does not open a listening process on the VIP like a regular Pod**; it is a virtual service address implemented by the dataplane. Do not expect every cluster to run traditional `kube-proxy` processes; some CNIs replace `kube-proxy` with eBPF.

### 5.3. EndpointSlice, Selector, and Readiness

A Service has `spec.selector`; a controller manages **EndpointSlices** reflecting selected backends. The dataplane evaluates endpoints and conditions such as readiness/serving/terminating depending on Kubernetes version, Service config, and traffic policies.

When a Pod is not Ready, the backend is normally excluded from receiving Service traffic under standard semantics, except under features/fields like `publishNotReadyAddresses`. If the Service selector is wrong:

~~~text
Service catalog selector app=catalog
Pod labels: app=catalog-v2

→ Service exists, ClusterIP exists, DNS can resolve,
  yet there are no matching backend endpoints
~~~

**Having a Service does not prove it has healthy backends.** Check all three:

~~~bash
kubectl -n demo get service catalog -o wide
kubectl -n demo get pods -l app=catalog -o wide
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=catalog
~~~

### 5.4. CoreDNS and the Name Resolution Chain

CoreDNS (or an equivalent in-cluster DNS service) typically resolves Service/Pod names. Pods receive resolver configuration such as `/etc/resolv.conf`, depending on `dnsPolicy` and node/cluster settings.

~~~text
Inside a Pod in namespace demo:

catalog
   ↓ resolver/search domains
catalog.demo.svc.cluster.local
   ↓ CoreDNS
ClusterIP of Service catalog
~~~

Key points:

- The short name `catalog` is usually convenient only within the **same namespace**.
- `catalog.demo.svc.cluster.local` relies on the **default cluster domain `cluster.local`**; clusters can use another domain.
- Search domains and `ndots` can trigger multiple DNS queries before returning a result.
- DNS caching / negative caching can delay visibility of new endpoints or names.
- Egress NetworkPolicy or firewalls blocking DNS can make **every hostname fail** even when calling Pod IPs works.

### 5.5. Headless Service vs. ClusterIP

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-headless
  namespace: demo
spec:
  clusterIP: None
  selector:
    app: catalog
  ports:
    - port: 8080
      targetPort: 8080
~~~

A headless Service **has no regular ClusterIP VIP**. DNS can return endpoint addresses directly; clients pick/connect to individual endpoints based on application software and DNS resolvers. It is useful for member discovery (such as StatefulSets), yet **does not implement Service VIP load balancing or leader election**.

### 5.6. NetworkPolicy Can Block Even When the Service Has Endpoints

A Service having Ready endpoints does not mean every source can call it. Policies at source/destination can block egress/ingress, or a service mesh may enforce mTLS/auth. Hence:

~~~text
DNS OK ≠ TCP OK
TCP OK ≠ TLS OK
TLS OK ≠ Business HTTP OK
Endpoint Ready ≠ every client is permitted access
~~~

Separating verification layers avoids editing a Kubernetes Service when the fault lies in NetworkPolicy or credentials.

## 6. From Pod to Services Outside the Cluster

An "external service" can be:

- A public API on the Internet (e.g., a payment gateway).
- A database in a private VPC/VNet outside the cluster.
- A datacenter service over VPN/private link.
- Cloud object storage or a managed messaging service.
- Another Kubernetes cluster via peering/mesh/gateway.

Each type has different routes, firewalls, DNS, and identity. Kubernetes **does not guarantee every Pod has Internet egress by default**.

### 6.1. Common Flow: Pod Calls an HTTPS API

~~~mermaid
flowchart TD
    P["Client Pod\n10.244.1.10"] --> D["DNS query: api.partner.example"]
    D --> IP["DNS returns target address"]
    P --> C["TCP/TLS connects to IP:443"]
    C --> NP["CNI / egress NetworkPolicy"]
    NP --> R["Node routing / optional SNAT"]
    R --> G["NAT gateway, egress gateway\nor proxy (if present)"]
    G --> FW["Underlay/VPC firewall / routes"]
    FW --> EXT["External HTTPS service"]
    EXT --> RET["Response along return path"]
    RET --> P
~~~

**Steps to distinguish:**

1. Application calls hostname; DNS looks up the external service's address (possibly via CoreDNS forwarding to upstream resolvers).
2. TCP connection to IP/port (e.g., 443) needs a route to the destination network.
3. Egress NetworkPolicy or service mesh/egress gateway policies may allow or deny it.
4. CNI/node/egress gateway may apply **SNAT/masquerade**.
5. Cloud NAT gateways, firewalls, or corporate proxies may participate.
6. TLS handshake validates hostname/certificate, then application authentication decides if the request is authorized.

**Success at the DNS step says nothing about TCP/TLS/HTTP.** Conversely, succeeding directly against an external IP while the hostname fails to resolve points to DNS.

### 6.2. SNAT and the Public IP Seen Externally

Example model:

~~~text
Source Pod IP:      10.244.1.10
Node private IP:    10.0.4.12
Egress gateway IP:  203.0.113.25  (illustrative address)
External API:       198.51.100.80:443

External API may see:
  Src IP = 203.0.113.25 (gateway)
  Not 10.244.1.10
~~~

Public IPs in the example belong to documentation ranges, not real egress IPs.

Depending on the cluster:

- Pod egress may be SNATted to the **Node IP** before exiting to certain networks.
- Cloud NAT gateways may further translate to a **public egress IP**.
- A CNI/mesh egress gateway may assign a fixed source address per workload.
- With VPC-native networking / private routes, Pod IPs may be preserved inside the VPC or private network without SNAT at that hop.
- An HTTP proxy may serve as the outbound connection point, making the server see the proxy IP rather than the Pod.

**Do not assert "Internet servers always see the Node IP."** For partner allowlisting, verify the **actual source address on the organization's published egress path**, stability of NAT/egress gateways, and whether node autoscaling changes IPs.

### 6.3. Egress Does Not Automatically Have a Fixed Public IP

If a partner only accepts an IP allowlist, Pods running on Node A versus Node B can produce different source IPs without a consistent egress policy/gateway. Design options include:

- Fixed NAT gateways per subnet/zone with approved IP management.
- CNI egress gateway / effective source-IP policies if supported by the cluster.
- Controlled corporate HTTP(S) proxy or API gateway.
- Private endpoints / PrivateLink / VPC peering / VPN to avoid the public Internet.

**Account for egress HA:** a single NAT/proxy can become a single point of failure; multi-zone routing and failover may produce multiple public IPs that must all be allowlisted properly.

### 6.4. Egress NetworkPolicy and DNS

When a Pod is egress-isolated by policy, you typically must **allow DNS to the right resolver** and **allow traffic to the destination service** under the active model. Allowing TCP 443 to an IP while blocking UDP/TCP DNS prevents hostname resolution.

**Do not apply a "allow all 53/UDP to any IP" rule in production if organizational policy requires restricted egress.** Identify the actual DNS resolver (`kube-dns`/CoreDNS or NodeLocal DNSCache), namespace/ports, and how CNI enforcement behaves. DNS can also use TCP 53 on fallback or other configured resolver protocols.

Basic IP/port NetworkPolicies are **not dynamic FQDN firewalls**. External services change IPs via DNS/CDNs; some CNIs offer FQDN policy extensions, though they are **not part of the standard NetworkPolicy API** and require verifying your environment first.

### 6.5. Private Database Outside the Cluster

Suppose an in-cluster Pod needs to connect to a managed PostgreSQL instance in a private subnet:

~~~text
orders-api Pod → DNS database.internal → private IP:5432
              → CNI/node route → VPC peering/private route
              → firewall/SG → PostgreSQL
~~~

Beyond routing:

- Private DNS zones must resolve from inside the Pod.
- Egress NetworkPolicy must permit it if the namespace/workload is isolated.
- The DB's cloud security group/firewall must allow the actual source (Pod subnet, Node subnet, NAT gateway... depending on datapath).
- Database credentials must be managed via Secrets/workload identity, never hard-coded in manifests/logs.
- TLS certificates/hostnames must match; do not disable TLS verification to mask hostname errors.
- Connection pools/retries must handle Pod restarts, DNS failover, and DB endpoint changes.

**Common mistake:** the DB returns `password authentication failed` and the team edits CNI. If TCP and TLS to the DB already succeeded, the error is application authentication, not packet routing.

### 6.6. Proxies and Environment Variables

Some clusters require outbound egress via a proxy, configured through `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or runtime/application proxy settings.

~~~text
Pod app → HTTP CONNECT/HTTPS proxy → External API
~~~

**Check:**

- Do the application/SDKs actually honor those proxy variables?
- Does `NO_PROXY` accurately list internal names/addresses that must bypass the proxy?
- Are Service names, Pod CIDRs, or cluster domains accidentally sent through the proxy?
- Is TLS interception approved by policy, and are CA trust stores in the image right?
- Are proxy credentials kept out of logs and not hard-coded in URLs?

Simply editing `HTTPS_PROXY` in a Pod template does not guarantee every SDK/CLI honors it identically; test actual requests and check redacted logs.

### 6.7. TLS, Authentication, and Networking Are Separate Layers

| Test Result | Common Meaning |
| --- | --- |
| `no such host` / `NXDOMAIN` | DNS failure or wrong name |
| TCP timeout | Route, firewall, NetworkPolicy, gateway, or unresponsive backend |
| `connection refused` | Path reaches destination, yet no listener exists or endpoint actively rejects |
| TLS certificate/hostname failure | CA/SNI/certificate/clock/proxy config, **not inherently a Pod IP error** |
| HTTP 401/403 | Application-layer communication succeeded; typically auth/permission |
| HTTP 429 | Application rate limiting/quota |
| HTTP 502/503/504 | Proxy/upstream/gateway/backend health or timeout; isolate layers |

Do not disable TLS validation, open egress to the entire Internet, or print credentials into logs just to get past errors in a lab.

## 7. Distinguishing Outbound Egress from Inbound Ingress

When a Pod **initiates** calls to an external API, that is **egress**. When **external clients** need to call an in-cluster app, an **ingress** path into the cluster with the right components is required.

| Mechanism | Primarily Serves | Notes |
| --- | --- | --- |
| Pod IP | Communication to a specific Pod, usually on cluster network | IP is unstable over Pod lifecycle |
| ClusterIP Service | **Internal** Service endpoint | Does not provide a public entry by default |
| NodePort Service | Exposes Service via a port on Nodes per network reachability | Needs firewalls/routes; no built-in DNS/TLS |
| LoadBalancer Service | Works with provider/load balancer controller to expose Service | IP can be public or private per config |
| Ingress/Gateway API | HTTP(S)/L4 routing via controller/gateway implementation | Needs controller, listener, TLS, and policies |
| Egress gateway/NAT/proxy | Pods going **outbound** | Controls source address/routes/allowlists; does not make Services public |

**Do not mistake a LoadBalancer Service for the only way Pods call the Internet.** Pod egress usually uses node/VPC/NAT routes; you do not need a LoadBalancer for every partner API. Conversely, having NAT egress **does not allow external clients to reach your app from the Internet**.

## 8. NetworkPolicy: Controlling Who Can Talk to Whom

### 8.1. NetworkPolicy Works Only When CNI Supports Enforcement

The `networking.k8s.io/v1 NetworkPolicy` API describes ingress/egress policies for Pods by labels, namespaces, and IP blocks. **Policies are enforced only if the cluster's network plugin supports it**; a cluster may accept NetworkPolicy objects without filtering traffic if the CNI lacks enforcement.

By default, if no policy isolates a direction, traffic in that direction is generally allowed under the NetworkPolicy model. When a policy selects a Pod for **Ingress**, traffic entering that Pod is governed by the combined allow rules; the same applies to **Egress**.

### 8.2. Ingress and Egress Are Evaluated Independently

A request from client Pod A to server Pod B can be blocked at:

- **Pod A's egress policy**; or
- **Pod B's ingress policy**; or
- External mechanisms outside NetworkPolicy such as host firewalls, mesh auth, Service policies, or cloud ACLs.

**Allowing on one side is not enough** if the other side has a policy isolating that direction without allowing the traffic. Standard NetworkPolicies **sum allowed traffic sets** for selected Pods; there is no ordered "deny rule" overriding allow rules like sequential firewall lists.

### 8.3. Sample Policy Allowing Only Lab Clients to Call Lab Servers

This example is **optional; do not apply to namespaces with other workloads**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-echo
  namespace: net-path-lab
spec:
  podSelector:
    matchLabels:
      app: net-echo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: net-client
      ports:
        - protocol: TCP
          port: 8080
~~~

If the CNI enforces NetworkPolicy, this policy **isolates ingress** for `app=net-echo` server Pods and allows Pods in the **same namespace** with `role=net-client` to call TCP 8080. Other NetworkPolicies selecting the same servers can **open additional traffic**; do not interpret this as an absolute allowlist if other policies exist.

There is no egress rule here because it selects only `Ingress`. Any existing egress policy on the client can still block traffic. The label `role=net-client` is also not trustworthy identity proof if someone can edit Pod labels; sensitive isolation requires combining RBAC/admission and identity.

### 8.4. Do Not Treat Policies as TLS or Authorization

NetworkPolicy can restrict connections by IP/port/selector, yet **does not encrypt payloads**, validate JWTs, or replace TLS/mTLS or database permissions.

For services outside the cluster, policies can allow/block egress by IP/CIDR. However, `ipBlock` and where NAT occurs along the path can have CNI/cluster-specific semantics; **do not assume SNAT/DNAT ordering and enforcement are identical across every plugin**. Test rules in a real environment.

## 9. Lab: Observing Pod IPs, Service DNS, and Cross-Node Connectivity

This lab uses a **three-replica Deployment** running a BusyBox web server, a **ClusterIP Service**, and a **client Pod** for testing. Each server returns its **Pod name and running node name** on `/`. You will see how direct Pod IP calls differ from Service DNS calls, and compare **same-node/cross-node** connections if the cluster has multiple schedulable nodes.

**Do not run commands touching CNI, iptables, firewalls, or Node labels.** This lab operates strictly within a dedicated lab namespace and requires no special container privileges.

### 9.1. Lab Prerequisites and Limits

- A working learning cluster with CNI, DNS, and permissions to create namespaces, Deployments, Services, and Pods.
- Namespace `net-path-lab` is unused by others, or you have an authorized personal namespace; do not delete shared namespaces.
- The cluster can pull `busybox:1.36` or an approved equivalent image.
- Pod Security/admission permits non-root containers, dropped capabilities, `emptyDir`, and `seccompProfile: RuntimeDefault`.
- Nodes have minimal resources to run three small server Pods and one client Pod.
- The lab does not require Internet access; **testing external egress is optional** and may be blocked per cluster security policies.
- Use dummy data only; never send real credentials or customer payloads to public websites.

**Important limitation:** all three replicas may land on one node if the cluster has only one schedulable node or the scheduler does not spread them. In that case, the lab demonstrates **same-node** and **Service**, yet **you must not claim cross-node was tested**. Do not alter taints/labels or force Pods onto control-plane nodes just to get prettier results.

### 9.2. Complete Manifest: Deployment + Service + Client Pod

Save as `net-path-lab.yaml` on your lab machine:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: net-echo
  namespace: net-path-lab
  labels:
    app: net-echo
spec:
  replicas: 3
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: net-echo
  template:
    metadata:
      labels:
        app: net-echo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: net-echo
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'pod=%s\nnode=%s\n' "$POD_NAME" "$NODE_NAME" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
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
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: net-echo
  namespace: net-path-lab
  labels:
    app: net-echo
spec:
  type: ClusterIP
  selector:
    app: net-echo
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  namespace: net-path-lab
  labels:
    role: net-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 7200"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

### 9.3. Manifest Breakdown

| Component | Why It Is in the Lab |
| --- | --- |
| Deployment `net-echo`, `replicas: 3` | Provides backend Pods with distinct Pod IPs and node placements |
| `topologySpreadConstraints.ScheduleAnyway` | **Softly prefers** spreading by hostname without blocking the lab on single-node clusters |
| Downward API `POD_NAME`/`NODE_NAME` | When HTTP hits a server, shows which Pod and node actually served the request |
| `httpd -f -p 8080` | BusyBox HTTP server listening on an unprivileged port |
| `emptyDir` and `/www/index.html` | Generates dynamic response at Pod start without needing a custom image or PVC |
| `readinessProbe` | Ensures Service only selects backends whose HTTP server is ready |
| Service `net-echo` | Provides stable ClusterIP and DNS, routing to Ready endpoints |
| Pod `net-client` | Dedicated client environment to run `nslookup`/`wget` in-cluster |
| Non-root and dropped capabilities | Limits privileges; never touches node network namespaces |

**Important detail:** `topologySpreadConstraints` with `ScheduleAnyway` only creates a **soft spreading preference**; it **does not guarantee** servers exist on two nodes. Furthermore, the client Pod is not forced onto a different node from servers, so only conclude same-node/cross-node **after checking the actual NODE column**.

Image `busybox:1.36` is for learning only; in production pin digests and use policy-vetted images/registries. Some clusters have policies or runtime images lacking `httpd`/`wget`: inspect Events/logs and use a suitable image rather than **stripping security controls just to force it to run**.

### 9.4. Create the Lab Namespace and Apply

~~~bash
# Verify exact cluster/context.
kubectl config current-context
kubectl cluster-info
kubectl get namespaces

# Create namespace only if it does not exist and you are authorized.
kubectl create namespace net-path-lab

# Create the three lab resources.
kubectl apply -f net-path-lab.yaml

# Wait for server and client Pods to start.
kubectl -n net-path-lab rollout status deployment/net-echo --timeout=180s
kubectl -n net-path-lab wait pod/net-client --for=condition=Ready --timeout=120s
~~~

If the namespace already exists because you created it earlier, do not repeat `kubectl create namespace`; apply only after verifying no identically named resources belong to someone else. **Never use `default` or `kube-system` for ad-hoc experiments.**

Inspect results:

~~~bash
kubectl -n net-path-lab get deployment net-echo
kubectl -n net-path-lab get pods -o wide
kubectl -n net-path-lab get service net-echo -o wide
kubectl -n net-path-lab get endpointslices \
  -l kubernetes.io/service-name=net-echo -o wide
~~~

**Illustrative** output (actual IPs, Pod names, and nodes will differ):

~~~text
NAME                    READY   STATUS    IP            NODE
net-echo-7abc-aaaaa     1/1     Running   10.244.1.10   worker-a
net-echo-7abc-bbbbb     1/1     Running   10.244.1.11   worker-a
net-echo-7abc-ccccc     1/1     Running   10.244.2.20   worker-b
net-client              1/1     Running   10.244.1.30   worker-a

Service net-echo:
  TYPE: ClusterIP
  CLUSTER-IP: 10.96.10.50
  PORT: 8080/TCP
~~~

**Do not infer network placement from IP prefixes alone.** Some CNIs allocate Pod IPs per node/subnet; others pull from flat pools. Only the **NODE column** and dataplane config tell you whether two Pods are on the same or different nodes.

### 9.5. Test DNS and Call the Service

~~~bash
# Internal DNS for the Service.
kubectl -n net-path-lab exec net-client -c client -- \
  nslookup net-echo.net-path-lab.svc.cluster.local

# Call short Service name; client and Service share namespace.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://net-echo:8080/

# Call namespace-qualified name within the same cluster.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://net-echo.net-path-lab.svc:8080/
~~~

Expect the server to return two lines:

~~~text
pod=net-echo-7abc-bbbbb
node=worker-a
~~~

Another run may return a different Pod. However, **do not expect strict round-robin**: backend choice depends on conntrack, load-balancing mechanisms, client connection reuse, session affinity, or dataplane behavior. Getting the same Pod three times in a row does not prove the Service has only one endpoint.

If the DNS FQDN above fails while the short name works, check the actual cluster domain (not every cluster uses `cluster.local`). Do not edit CoreDNS before inspecting `/etc/resolv.conf` and cluster config.

### 9.6. Call a Pod IP Directly

Fetch an actual Pod IP from the API:

~~~bash
kubectl -n net-path-lab get pods -l app=net-echo -o wide

# Bash/POSIX shell: get the IP of a server Pod listed by the API.
POD_IP=$(kubectl -n net-path-lab get pods \
  -l app=net-echo \
  -o jsonpath='{.items[0].status.podIP}')

# Call the server directly, bypassing Service ClusterIP.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- "http://$POD_IP:8080/"
~~~

**Observation:** the output stays fixed to the **selected Pod IP** at test time. Unlike a Service, if that Pod is replaced, the old IP disappears. When debugging, read **Pod name, UID, IP, node, and Ready status** so you do not mistake an endpoint replaced by a rollout.

**PowerShell note:** environment variables and command substitution in the example above use **Bash/POSIX** syntax. In PowerShell, fetch the Pod IP via `kubectl get pods -o wide` and paste the actual IP into the URL, or adapt to PowerShell variable syntax. Do not paste Bash scripts verbatim into PowerShell without accounting for syntax differences.

### 9.7. Classify Same-Node and Cross-Node Paths

Build a table from `kubectl get pods -o wide`:

| Source | Source Node | Destination | Destination Node | Path Type |
| --- | --- | --- | --- | --- |
| `net-client` | worker-a | net-echo Pod A | worker-a | Same-node Pod-to-Pod |
| `net-client` | worker-a | net-echo Pod B | worker-b | Cross-node Pod-to-Pod |
| `net-client` | worker-a | Service `net-echo` | Depends on endpoint | ClusterIP; backend may be same-node or cross-node |

This table is illustrative. If the lab has only one node, all servers are on that node; explicitly note **"cross-node was not verified in this environment"** rather than changing node labels/taints or forcing Pods onto nodes holding other workloads.

If two servers reside on two different nodes, make direct Pod IP requests to each server and compare results:

~~~bash
# Replace with exact real IPs from get pods -o wide.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://10.244.1.10:8080/

kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://10.244.2.20:8080/
~~~

**Both IPs in the commands above are examples.** Do not run them verbatim if your cluster lacks those addresses. Observe `node=...` returned by each server to confirm which node actually answered.

### 9.8. Optional: Test External DNS and HTTPS Egress

Only perform this when lab policy allows outbound Internet and you **send no sensitive data**:

~~~bash
# Test if the Pod's resolver can look up a public name.
kubectl -n net-path-lab exec net-client -c client -- \
  nslookup example.com

# Optional: HTTP/TLS check to a standard example domain.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -S -O /dev/null https://example.com/
~~~

**How to interpret:**

- DNS succeeds yet HTTPS times out: routes, firewalls, NetworkPolicy, proxies, or gateways may be blocking it.
- `wget` reports no HTTPS/TLS/CA support: that may be an **image/tooling limitation**, insufficient to prove network blocking.
- TLS certificate error: inspect CAs, hostname, proxy, and system clock; **never disable TLS verification to get a pass**.
- HTTP status 200 does not reveal your public egress IP. Only the destination server or authorized egress telemetry confirms what source IP the partner sees.
- If egress is blocked by policy, treat it as **expected behavior**, record the control condition, and do not create NAT/LoadBalancers or strip NetworkPolicies.

### 9.9. Optional: Test NetworkPolicy in the Lab Namespace

If the cluster supports enforcement and you have permission in a private namespace, you may apply the **`allow-client-to-echo` policy from Section 8.3** via a separate file. Afterward, only Pods with `role=net-client` have ingress to `app=net-echo` under **this policy**, though other policies could allow additional traffic.

Because modifying policies **can break connections** for other Pods in the same namespace, run this only if `net-path-lab` is **dedicated** to this exercise with no shared workloads. Verify:

~~~bash
kubectl -n net-path-lab get networkpolicies
kubectl -n net-path-lab get pods --show-labels
~~~

If unsure whether the CNI enforces policies, never claim "it is secured" solely because the API accepted the object. Test using another Pod **without label `role=net-client`** from the same namespace while confirming no other allow policies exist; testing must be approved by the cluster owners.

### 9.10. Scoped Lab Cleanup

~~~bash
# Before deleting, confirm context/namespace.
kubectl config current-context
kubectl -n net-path-lab get pods,service,deployment

# Delete the exact objects created from the lab file.
kubectl delete -f net-path-lab.yaml

# If the optional policy was created, delete that lab policy.
# kubectl -n net-path-lab delete networkpolicy allow-client-to-echo

# Check if any resources owned by you remain.
kubectl -n net-path-lab get pods,services,deployments,networkpolicies
~~~

**Do not delete a namespace if resources owned by others remain.** Only when you created the namespace solely for yourself and confirmed it is empty should you delete it per runbook. Never run `kubectl delete pods --all -A`, modify cluster-wide CNI/NetworkPolicies, or run privileged packet captures outside approved processes.

## 10. Layered Connection Diagnostics: DNS → Route → TCP → TLS → HTTP

Start from **source Pod, destination Pod/Service/hostname, port, protocol, namespace, and time of failure**. Saying "cannot ping" does not tell whether HTTP/TCP works: ICMP may be blocked while TCP is allowed, and some images lack `ping`.

### 10.1. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Client Pod cannot reach destination"] --> B{"Is Client Pod Running/Ready?"}
    B -->|No| C["Kubelet, image, CNI setup, Pod events"]
    B -->|Yes| D{"Is destination a hostname?"}
    D -->|Yes| E{"Does DNS resolve?"}
    E -->|No| F["CoreDNS/resolv.conf, DNS egress policy, name, namespace"]
    E -->|Yes| G["Confirm target IP and port"]
    D -->|No| G
    G --> H{"Does TCP connect/UDP exchange work?"}
    H -->|No| I["Routes/CNI, NetworkPolicy, firewall, endpoints, process listener, NAT"]
    H -->|Yes| J{"Is TLS used?"}
    J -->|Yes| K{"Are TLS handshake and certificate valid?"}
    K -->|No| L["CA/SNI/hostname, proxy, clock, mTLS"]
    K -->|Yes| M["Check HTTP/app protocol"]
    J -->|No| M
    M --> N{"Does application request succeed?"}
    N -->|No| O["Auth, L7 routing, backend status, timeout, rate limit"]
    N -->|Yes| P["Connection works; monitor latency/loss/metrics"]
~~~

### 10.2. Step 1 — Confirm Context and Workloads

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl -n net-path-lab get pods -o wide
kubectl -n net-path-lab get events --sort-by=.metadata.creationTimestamp
~~~

Check `STATUS` and `NODE` of both client and server. If the client Pod is not scheduled or CNI setup is incomplete, you cannot conclude Pod-to-Pod routing is broken. In particular, distinguish:

- `Pending` / `FailedScheduling`: scheduler/taints/resources.
- `ContainerCreating` / `FailedCreatePodSandBox`: CNI/runtime setup may be failing.
- `ImagePullBackOff`: registry/network/credentials/image.
- `Running` but NotReady: application/probes.

### 10.3. Step 2 — Inspect Service and Backends

~~~bash
kubectl -n net-path-lab get service net-echo -o yaml
kubectl -n net-path-lab get endpointslices \
  -l kubernetes.io/service-name=net-echo -o yaml
kubectl -n net-path-lab get pods -l app=net-echo -o wide
kubectl -n net-path-lab describe deployment net-echo
~~~

Ask:

1. Does the Service selector match Pod labels?
2. Do Service `port` and `targetPort` map to the port the process actually listens on?
3. Does EndpointSlice list backend Pod addresses and valid Ready/serving conditions?
4. Does the Pod use `hostNetwork` or non-default endpoint mechanisms?
5. Which NetworkPolicies select client/server?
6. If the Service has no endpoints, the issue is **Service/backend discovery** before cross-node firewalls.

### 10.4. Step 3 — Check DNS from the Exact Pod

~~~bash
kubectl -n net-path-lab exec net-client -c client -- \
  cat /etc/resolv.conf

kubectl -n net-path-lab exec net-client -c client -- \
  nslookup net-echo

kubectl -n net-path-lab exec net-client -c client -- \
  nslookup net-echo.net-path-lab.svc.cluster.local
~~~

If DNS fails:

- Check hostname namespace, cluster domain, and spelling.
- Check whether the Pod uses custom `dnsPolicy`/`dnsConfig`.
- Inspect the CoreDNS/`kube-dns` Service and Pods in the infrastructure namespace using **read-only commands** within granted permissions.
- Check egress DNS NetworkPolicy, DNS Pod NetworkPolicies, and NodeLocal DNSCache if used.
- Check CNI datapath for the path to the DNS ClusterIP.

**Do not edit CoreDNS config or delete DNS Pods in `kube-system` just to test.** If DNS works in other Pods, focus on the affected Pod/namespace/policy.

### 10.5. Step 4 — Compare Direct Pod IP vs. Service

Fetch a Pod IP and test connecting:

~~~bash
kubectl -n net-path-lab get pods -l app=net-echo -o wide

# Replace the IP below with an actual Pod IP.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://10.244.1.10:8080/

# Call Service via DNS.
kubectl -n net-path-lab exec net-client -c client -- \
  wget -qO- http://net-echo:8080/
~~~

Scenarios:

| Direct Pod IP | Service DNS | Direction to Investigate |
| --- | --- | --- |
| **Works** | **Works** | Basic Pod datapath and Service work; if app still fails, check application layer |
| **Works** | **DNS fails to resolve** | Service name, namespace, CoreDNS/`resolv.conf`, DNS policy |
| **Works** | DNS works but TCP fails | Service selector/EndpointSlice, ClusterIP dataplane, policy/port |
| **Fails** | **Works** | Direct Pod IP may be stale/wrong, different policy, Service picked a different backend |
| **Fails** | **Fails** | CNI/NetworkPolicy/routes, process listener, node conditions, or client issue |

This table does not prove a single root cause automatically; it is a **scope-narrowing guide**. A Service with multiple endpoints can route requests to a different Pod, so Service success does not prove every backend is healthy.

### 10.6. Step 5 — Distinguish Same-Node from Cross-Node Failures

If:

- Pod A → Pod B on the same node works.
- Pod A → Pod C on another node **times out**.

suspect:

1. Routing/encapsulation between Node A and Node C.
2. Underlay firewall/SG/NACL blocking required traffic.
3. CNI agent/tunnel map or routes broken on one node.
4. NetworkPolicy applied or evaluated differently per endpoint/node.
5. MTU/PMTUD if small requests work while large responses fail.

Check the **NODE column**, CNI agent status, and Events using approved read-only commands. Packet captures, node debugging, changing routes/iptables, or restarting CNI can impact the entire cluster, so follow platform team runbooks. Do not guess which CNI is running solely from Pod IPs.

### 10.7. Step 6 — Separate External DNS, Egress, Proxy, and Auth

For external APIs:

~~~bash
# Run only when egress is permitted by the organization.
kubectl -n net-path-lab exec net-client -c client -- \
  nslookup example.com

kubectl -n net-path-lab exec net-client -c client -- \
  wget -S -O /dev/null https://example.com/
~~~

When external DNS succeeds yet HTTPS fails, possible causes include:

- Egress NetworkPolicy allows internal traffic only.
- Cloud NAT gateway / egress gateway lacks a route.
- Firewall/SG/NACL blocks TCP 443 or the actual source IP.
- Mandatory corporate proxy is unconfigured in the Pod.
- Client TLS cert trust/SNI is invalid.
- Partner service blocks/denies the public egress IP or token.

**Distinguish application errors:** HTTP 401/403/429 or business errors usually show the request reached an HTTP endpoint, though not necessarily the final backend if a gateway/proxy sits in front. Do not open firewalls or print tokens to "fix" auth failures.

### 10.8. Step 7 — Read NetworkPolicies Within the Exact Scope

~~~bash
kubectl -n net-path-lab get networkpolicies
kubectl -n net-path-lab describe networkpolicy TEN_POLICY
kubectl -n net-path-lab get pods --show-labels
kubectl get namespaces --show-labels
~~~

Do not inspect only the server namespace's policies: **client egress** and **server ingress** can both determine the outcome. Policies using namespace selectors also depend on namespace labels at that moment. Even if a namespace has no policies, check CNI-specific/global policies, service meshes, or cloud firewalls outside the Kubernetes NetworkPolicy API.

### 10.9. Step 8 — Logs, Events, and Network Telemetry Without Data Leaks

Common observability sources:

- `kubectl get/describe` for Pods, Services, EndpointSlices, NetworkPolicies, and Nodes.
- Application logs with request ID, HTTP status, timeout duration, and logical destination name.
- DNS query metrics/errors in CoreDNS or the deployed resolver.
- CNI-specific flow logs/drop reasons if supported and enabled by the CNI.
- Node networking metrics: drops, conntrack occupancy, tunnel errors, retransmits.
- Service mesh metrics: L7 statuses, mTLS errors, retries, and timeouts.
- Cloud VPC flow logs / NAT gateway metrics where authorized.

**Collect only necessary metadata.** Never enable traffic captures containing payloads, Authorization headers, database passwords, or mTLS keys in labs; production packet captures require explicit authorization, scope, retention rules, and proper redaction.

## 11. Practical Layered Failure Matrix

| Symptom | Suspect Layer | Evidence / Check | What Not to Do |
| --- | --- | --- | --- |
| `nslookup catalog` fails | DNS / service name | `resolv.conf`, right namespace, CoreDNS, DNS egress policy | Edit CNI routes without evidence |
| Service DNS works, no endpoints | Service / controller | `get svc`, `get endpointslices`, Pod labels/Ready | Manually change Pod IP |
| Direct Pod IP same-node OK, cross-node timeout | Cross-node CNI / underlay | NODE column, CNI status, approved route/tunnel/firewall checks | Restart entire CNI |
| TCP connection refused | Process/port or dataplane response | Listener `0.0.0.0`, Service `targetPort`, app logs | Only increase replicas |
| Pod IP cannot be pinged, TCP 8080 OK | ICMP policy / tooling | Test with TCP/HTTP matching real protocol | Conclude network is broken from ping |
| HTTP 503 from Service/gateway | Endpoint / health / L7 | EndpointSlice, readiness, upstream logs | Open Internet egress blindly |
| HTTPS to partner times out | Egress / route / firewall / proxy | DNS, TCP/TLS, NAT/egress telemetry | Disable TLS verification |
| HTTPS TLS verify error | Trust / cert / SNI | Hostname, CA bundle, certificate, clock | Use `-k` in production as a fix |
| HTTP 401/403 | Authentication / authorization | Redacted status, credential revision, provider request ID | `printenv` tokens / `Secret.data` |
| Large file transfer times out, small OK | MTU / PMTUD / transport | Large packets, retransmits, CNI MTU, network path | Edit Service DNS |
| Cross-node fails on one node only | Node / CNI agent / network ACL | Node conditions, CNI flow drops, network routes | Delete every Pod on the node |
| ClusterIP works, public ingress fails | Inbound exposure | LoadBalancer/Gateway listener, firewall/route, external DNS | Randomly edit Pod-to-Pod paths |
| Pod calls external API, partner misses allowlisted IP | SNAT / egress address | NAT gateway/egress gateway, node placement, provider logs | Hard-code Pod IPs into allowlist |
| Pod updated, client calling old IP fails | Pod lifecycle | Service/DNS/EndpointSlice, UID/new Pod IP | Try to pin old IP in Deployment |
| NetworkPolicy created yet does not block | CNI enforcement / other policy | Plugin support, selectors, `policyTypes`, union of allow rules | Treat policy object as proof of enforcement |
| `hostNetwork` Pod behaves differently | Network namespace exception | Pod `hostNetwork`, host firewall/CNI policy specifics | Blindly apply default Pod IP model |

## 12. Security, Availability, and Production Operations

### 12.1. Pod IP Reachability Does Not Mean "Trusted"

Pod A can reach Pod B on the cluster network, yet **internal IP addresses should not be relied upon as proof of identity**. Apply:

- NetworkPolicy or equivalent policies to restrict sources/destinations/ports.
- mTLS/TLS to authenticate and encrypt traffic, especially for sensitive data.
- Application authentication/authorization independent of node placement.
- ServiceAccounts/RBAC to govern Kubernetes API access; do not confuse RBAC with a network firewall.
- Secrets/workload identity to issue credentials safely; never place tokens in ConfigMaps, logs, or URLs.

**NetworkPolicy does not replace TLS**; TLS does not fix routes, DNS, or endpoint health.

### 12.2. DNS Is a Dependency for Both Internal and External Calls

A central DNS failure can cause:

- Pods unable to resolve internal Services.
- Pods unable to resolve external managed databases/APIs.
- Application timeouts even while Pods/Services remain Running/Ready.

Therefore monitor:

- CoreDNS resolver latency, error rates, NXDOMAIN/SERVFAIL.
- Endpoint/backend readiness of the DNS Service.
- NodeLocal DNSCache if deployed.
- DNS egress NetworkPolicies and DNS search domains.
- Behavior during DNS cache expiration, failover, and negative caching.

Do not hard-code IPs to dodge DNS across applications; that merely trades one dependency for the risk of silent endpoint IP changes.

### 12.3. Egress Policies and NAT Gateways Can Become Bottlenecks

When HPA scales up Pods or traffic surges, egress gateways/NATs/proxies can bottleneck on session limits, port mappings, or throughput. Teams see timeouts to external APIs even while Pod-to-Pod traffic looks healthy.

Analyze:

1. Did concurrent connections and connection churn spike?
2. Is the NAT gateway hitting saturation, port exhaustion, or flow drops?
3. Does the proxy have connection pool or worker limits?
4. Is the partner rate-limiting or allowlisting by egress IP?
5. Are retries causing amplification when the backend slows down?

Kubernetes commands show only Pod workloads; finding egress bottlenecks requires metrics from **gateway/cloud/network infrastructure** with proper access.

### 12.4. Spreading Replicas Across Nodes/Zones

If a Service has three Ready Pods all sitting on one node, **losing that node** knocks out all backends. Pod-to-Pod reachability alone does not guarantee HA.

Combine:

- Scheduler-appropriate replica requests/limits.
- `topologySpreadConstraints` or anti-affinity by hostname/zone.
- PodDisruptionBudgets for voluntary disruptions where appropriate.
- Deployment RollingUpdate readiness/`minReadySeconds` and traffic draining.
- Inter-zone network datapaths, latency, and egress/NAT availability.
- Node pool autoscaling with sufficient headroom and storage/topology constraints.

**Do not set overly strict hard anti-affinity if a cluster has only one node** when running the lab matters more. In production, choose the required HA level and actual capacity.

### 12.5. Observability: Knowing Exactly Which Step Failed

A useful network dashboard separates:

| Layer | Metric / Signal | Question |
| --- | --- | --- |
| DNS | Query latency/errors/NXDOMAIN | Did the client find the right IP? |
| Endpoint | Pod Ready / EndpointSlice backend count | Does the Service have healthy targets? |
| Transport | TCP connects, retransmits, timeouts, drops | Do packets travel back and forth reliably? |
| Cross-node | Tunnel/route/MTU flow errors, node health | Does failure occur only between specific nodes? |
| NetworkPolicy | Allowed/denied flows per CNI | Which policy blocked the flow? |
| Egress | NAT/proxy flow count, failures, source IP | Which source do external services see? |
| TLS | Handshake errors, expiry, SNI mismatch | Are identity and CA valid? |
| Application | HTTP codes, p95/p99, errors, retries | Does the business service actually work? |

Avoid substituting **one successful `curl`** for SLO monitoring. Systems can experience mild packet loss, elevated latency, or single-node/zone faults invisible to brief manual checks.

### 12.6. Principles for Debugging Production Networks

- Collect only necessary data; **never dump Secrets, tokens, private keys, or customer payloads**.
- Verify the exact context, namespace, workload owner, maintenance window, and approvals.
- Use **read-only** commands first: `get`, `describe`, Events, redacted logs, metrics.
- Never alter CNI configuration, node routes, tunnel MTUs, iptables/nftables/eBPF maps, or firewalls without an approved runbook and rollback plan.
- Never delete Pods in `kube-system`, CoreDNS, CNI agents, or `kube-proxy` in production as a "try restarting it" step.
- Never remove egress/ingress NetworkPolicies just to make a request succeed; identify the root cause and update rules under control.
- If packet capture, ephemeral debug containers, or node shells are required, treat them as high-privilege, higher-risk actions strictly following organizational processes.
- Record evidence with **timestamps**, as Pod IPs, endpoints, and Node conditions change rapidly during rollouts or node failures.

## 13. Case Study: Two-Node API Calling a Managed External Database

A Deployment `orders-api` runs four replicas across two nodes in two zones. Service `orders-api` serves internal traffic. The API connects to a managed PostgreSQL instance in a private subnet via `orders-db.internal.example`.

### 13.1. Scenario

~~~text
orders-api replicas:
  Pods A/B on zone-a node
  Pods C/D on zone-b node

Internal traffic:
  web frontend → orders-api Service → A/B/C/D

Outbound traffic:
  A/B/C/D → DNS orders-db.internal.example → DB private IP:5432
~~~

During a zone-b node update, two new Pods run on another node, yet DB requests time out; the two Pods in zone-a keep working.

### 13.2. Plausible Hypotheses

1. Private DB DNS returned a different IP, or resolvers in zone-b Pods have an issue.
2. Zone-b's node subnet lacks proper routes/peering/private link to the database.
3. Database security groups/firewalls only allowlist specific Pod/Node subnets.
4. CNI policies or namespace NetworkPolicies block egress for the new Pods/labels.
5. Zone-b egress NAT/proxy is not accepted by the partner/DB.
6. TLS CA/trust, hostname/SNI, or DB authentication changed in the new Pod revision.

**Do not conclude "Service `orders-api` is broken"** just because business requests fail. Inbound Service routing may be fine while **egress from backend to database** is blocked.

### 13.3. Investigation Workflow

1. Run `kubectl get pods -o wide` and map failures by Pod/Node/zone.
2. Check DNS resolution for `orders-db.internal.example` from **one failing Pod and one healthy Pod**, without printing credentials.
3. Test TCP connectivity to DB private IP:5432 using approved diagnostic tooling.
4. Inspect routes/SGs/NACLs/VPC flow logs by subnet and the **actual source IP** used by the egress path.
5. Compare NetworkPolicies, ServiceAccounts, security contexts, and Pod labels between working and failing revisions.
6. If TCP succeeds, inspect TLS handshake and auth status in redacted logs.
7. Only after pinpointing the failing layer, update routes, policies, DB client config, or credentials through the change process.

### 13.4. Scenario Conclusion

Suppose evidence shows the zone-b node subnet was missing from the DB's network allowlist. The right fix is updating the **network allowlist/route in the managed infrastructure source** under approved permissions, verifying connectivity from all zones, and monitoring TCP and business error rates.

There is no need to turn `orders-api` into a NodePort/LoadBalancer, hard-code Pod IPs, or disable TLS. This illustrates how separating **inter-Pod communication** from **external egress** guides remediation at the right layer.

## 14. Common Misconceptions

**"Two Pods on the same node can use `localhost` to communicate."** False. Only containers **in the same Pod** normally share a network namespace and `localhost`.

**"Every Kubernetes Pod must have a Pod IP from a fixed range."** False. Pod CIDR/IPAM ranges depend on CNI and cluster configuration.

**"Kubernetes requires VXLAN."** False. Implementations include overlays, native routing, VPC-native networking, and other dataplanes.

**"Overlay = encrypted."** False. Tunnel encapsulation does not encrypt payloads by default.

**"Pod-to-Pod always goes through a Service."** False. Pods can call Pod IPs directly; Services provide stable access points and backend selection.

**"ClusterIP is a Pod's IP."** False. ClusterIP is a logical Service VIP.

**"If a Service ClusterIP exists, it definitely has Ready backends."** False. Selectors/EndpointSlices/readiness can leave a Service without eligible endpoints.

**"DNS OK means networking OK."** False. TCP, TLS, NetworkPolicy, routes, and applications can still fail.

**"HTTPS calls from a Pod to the Internet always use the Node's public IP."** False. The source address seen by the server may be a NAT/egress gateway/proxy IP.

**"You need a LoadBalancer Service to have egress."** False. LoadBalancers generally serve **inbound** ingress into workloads, not default outbound API calls from Pods.

**"If a NetworkPolicy object exists, CNI definitely blocked traffic."** False. CNI must support enforcement; allow rules are additive.

**"One ingress allow policy on the server is enough for client requests to succeed."** Insufficient if the client has a blocking egress policy.

**"Even with Pod IP, apps always listen on the declared `containerPort`."** False. `containerPort` does not open a listener.

**"HTTP 401 from an external database/API proves CNI is broken."** False. Check app/auth instead; the request reached an HTTP layer that replied 401.

**"One successful request to a Service proves every backend is healthy."** False. Requests may repeatedly hit one healthy Pod while another endpoint fails.

**"Having NetworkPolicy means you don't need TLS or Secrets."** False. Network policy, transport encryption, and authentication are independent layers.

## 15. Self-Check Exercises

### Exercise 1 — What Is the Scope of `localhost`?

Pod `orders-0` contains containers `api` and `sidecar`. Pod `cache-0` runs on the same node with a different Pod IP. Can `api` call `sidecar` via `127.0.0.1`? Can it call `cache-0` via `localhost`?

**Answer hint:** Containers in the same Pod share a network namespace and can call each other via `localhost` if listeners/ports match. Pod `cache-0` has a separate network namespace and requires Pod IP, Service, or another connection mechanism.

### Exercise 2 — Same Node, Different Pods

Pod A and Pod B are both on Node X. A calls B's IP on port 8080 and gets `connection refused`. What are the first things to check?

**Answer hint:** Whether process B listens on the right port/interface, whether it binds `127.0.0.1` instead of `0.0.0.0`, whether policies/firewalls interfere, and whether Pod B is Ready. Do not start with cross-node underlay checks.

### Exercise 3 — Cross-Node with Overlay

Pod A is on Node A and Pod B is on Node B; CNI uses a tunnel. Infrastructure blocks tunnel traffic between Nodes A and B. Service DNS still resolves. What happens?

**Answer hint:** DNS works, yet connections to the endpoint on Node B time out/drop; same-node servers may still work. Inspect CNI routes/tunnels and underlay firewalls under authorized access.

### Exercise 4 — What Does Native Routing Require?

If CNI uses no overlay tunnel, how does Node A deliver packets to the Pod CIDR on Node B?

**Answer hint:** Underlay/routers/VPC/BGP or CNI route distribution must know paths to the Pod subnet/IP; ACLs and return routes must be valid. It does not work automatically just from having Pod IPs.

### Exercise 5 — Service VIP and Endpoints

Service `catalog` has ClusterIP `10.96.10.50`, with two Pod IPs `10.244.1.10` and `10.244.2.20`. A client calls `catalog:8080`: which logical address does it connect to, and what forwards to a Pod?

**Answer hint:** Standard Service DNS points to ClusterIP; the Service dataplane (`kube-proxy` or alternatives like eBPF) forwards to an eligible endpoint.

### Exercise 6 — Service Without Endpoints

Service selector is `app=orders`, while Pod labels are `app=orders-v2`. Service DNS still returns ClusterIP. Why do requests still fail?

**Answer hint:** No endpoints are selected due to selector mismatch; check `get endpointslices`, Pod labels, and readiness. A DNS record does not guarantee working backends.

### Exercise 7 — Service from Another Namespace

A client in namespace `frontend` wants to call Service `catalog` in namespace `demo`. Which hostname should it use?

**Answer hint:** `catalog.demo.svc` or the FQDN with the right cluster domain, e.g., `catalog.demo.svc.cluster.local` on default clusters. Short `catalog` searches inside `frontend` rather than `demo`.

### Exercise 8 — Pod Changes IP After Rollout

A client hard-codes `catalog`'s Pod IP. After a Deployment rollout, the new Pod gets a different IP while Service `catalog` remains. How should the design be fixed?

**Answer hint:** Use Service DNS as the logical entry point and monitor EndpointSlice/readiness. Pod IPs are unstable across Pod lifecycles.

### Exercise 9 — Which Source Does the Outside See?

Pod IP `10.244.1.10` calls a public API through a NAT gateway. The partner asks for an allowlist. Should they definitely allowlist `10.244.1.10`?

**Answer hint:** No. External systems normally see the actual egress/NAT/proxy address, such as the gateway's public IP; verify the egress path and stable IP with the network/platform team.

### Exercise 10 — DNS Works, TCP Times Out

`nslookup api.partner.example` returns an IP, yet HTTPS times out before TLS. List the layers to inspect.

**Answer hint:** Routes, egress NetworkPolicy, node/CNI datapath, firewalls/SGs/NACLs, NAT/egress gateways, proxies, and the remote endpoint. Do not assume DNS is broken.

### Exercise 11 — TLS Fails Though Ping Works

A Pod can ping a partner IP and TCP-connect to 443, yet TLS hostname verification fails. Should certificate checks be disabled?

**Answer hint:** No. Inspect hostname/SNI, CA trust, certificate chain, proxy, and clock; ping/TCP only prove partial network reachability, not valid TLS identity.

### Exercise 12 — Ingress Policy and Egress Policy

Server Pod B has a NetworkPolicy allowing A on 8080. However, A has egress isolation permitting only port 443. Is A → B:8080 guaranteed to succeed?

**Answer hint:** No. A's egress still blocks TCP 8080; all relevant isolated policy directions must allow it, alongside routing and listeners.

### Exercise 13 — Default NetworkPolicy Behavior

You create a valid `kind: NetworkPolicy` in a cluster, yet after testing, traffic still enters the Pod as before. Why might this happen?

**Answer hint:** CNI may lack enforcement support, selectors/namespaces might not match the intended Pods, `policyTypes` may be misconfigured, or another additive allow policy permits it. Verify plugin and active rules.

### Exercise 14 — Egress DNS Blocked

A Pod has a policy allowing only TCP 443 to public IPs without allowing DNS. Can the Pod reliably use public hostnames?

**Answer hint:** Not necessarily; DNS resolution may fail. Allow the proper DNS resolver/UDP+TCP ports or cluster resolver mechanism while still controlling egress destinations.

### Exercise 15 — Large Traffic Fails

Cross-node Pod-to-Pod returns small responses fine while large responses hang; same-node works cleanly. Which hypotheses merit investigation?

**Answer hint:** MTU/PMTUD, encapsulation overhead, blocked ICMP, cross-node tunnels/routes, and retransmits; not just Service selectors or passwords.

### Exercise 16 — No Multi-Node in Lab

You run three `net-echo` replicas, yet all land on the same worker. Can you claim cross-node was tested?

**Answer hint:** No. You demonstrated same-node, Service DNS, and direct Pod IP; a multi-node environment with Pods scheduled across different nodes is required to verify cross-node without forcing system node edits.

### Exercise 17 — New Node Egress Denied

Two older Pods in zone-a reach a managed database; two new Pods in zone-b cannot connect. Inbound Service traffic still works. What to investigate first?

**Answer hint:** Compare Nodes/zones, DNS, and TCP to the DB from both groups; inspect routes/subnets, security groups/ACLs, NetworkPolicies, NAT/egress IPs, and Pod revisions before touching inbound Services.

### Exercise 18 — Choosing a Service Type

A distributed application must connect directly to individual members by ordinal without VIP load balancing. Which Service type should be considered and what caveats apply?

**Answer hint:** Headless Service with per-Pod/endpoint DNS, commonly paired with a StatefulSet. Clients must handle discovery, readiness, and DNS caching; headless does not perform leader election or guarantee replication.

### Exercise 19 — What Does an HTTP Status Show?

A client receives HTTP 403 from a partner API. Can you assert the underlay route is completely healthy and the app is authorized?

**Answer hint:** HTTP 403 shows traffic reached an HTTP endpoint/gateway that responded, yet does not prove the final backend or valid authorization. Investigate auth/authorization and proxy/gateway responses without printing tokens.

### Exercise 20 — Egress Gateway and HA

A cluster spans three zones yet routes all Pods to the Internet through a single egress gateway. What risks exist?

**Answer hint:** That gateway/zone can become a single point of failure with throughput/connection/NAT port limits; design HA, full allowlisted failover IPs, and per-zone egress observability.

## 16. Operational Checklist and Summary

### 16.1. Before Deploying an Application

- [ ] Distinguished **Pod IP, ClusterIP, Node IP, external endpoints, and public egress IPs**.
- [ ] Service selector matches Pod template labels, and `port/targetPort` match the process listener.
- [ ] App binds the right interface if receiving connections from other Pods.
- [ ] CoreDNS/search domains/namespaces match the hostnames used.
- [ ] Nodes have appropriate routes/underlay/CNI for cross-node Pod-to-Pod traffic.
- [ ] Ingress/egress NetworkPolicies tested on a CNI with enforcement.
- [ ] If external dependencies are required, valid DNS/private routes/NAT/proxies/firewalls and TLS/credentials are in place.
- [ ] Accounted for MTU/overlays for large traffic without assuming every cluster uses the same datapath.
- [ ] Probes, requests/limits, and HA-appropriate topology/replica placement configured.
- [ ] Secrets and ServiceAccounts protected; raw credentials never logged.

### 16.2. During an Incident

- [ ] Verified context, namespace, source, destination, protocol, port, timestamp, and Pod UID.
- [ ] Determined whether Pods are scheduled and containers/Pods are Ready.
- [ ] If using a Service, inspected ClusterIP, selector, and EndpointSlice/backend readiness.
- [ ] Tested from the **exact client Pod**, comparing direct Pod IP against Service DNS where appropriate.
- [ ] Distinguished **same-node** from **cross-node** using the actual NODE column.
- [ ] Checked DNS → TCP/UDP → TLS → HTTP in order without conflating layers.
- [ ] Checked NetworkPolicies on both ingress and egress plus global/CNI-specific controls.
- [ ] For external traffic, checked routes, NAT/egress gateways, firewalls/SGs/NACLs, proxies, and actual source IPs.
- [ ] If only large responses fail, checked MTU/PMTUD and retransmits.
- [ ] Refrained from editing production CNI/iptables/routing/Cluster DNS without runbooks and authorization.
- [ ] Recorded results per node/zone rather than relying on a single request.
- [ ] Confirmed applications return to SLOs, not merely `nslookup` or `ping` success.

### 16.3. Final Cheat Sheet

| Path | Key Components | What to Verify |
| --- | --- | --- |
| **Same Pod** | Shared network namespace, `localhost` | Process listener and no port conflicts |
| **Two Pods same node** | Pod IP, CNI veth/bridge/routing/eBPF | Listener, CNI/node datapath, NetworkPolicy |
| **Two Pods cross-node** | CNI + underlay, overlay or direct routing | Bidirectional routes/tunnels/MTU/firewalls, node health |
| **Calling a Service** | DNS, ClusterIP or headless, EndpointSlice/dataplane | Selector, readiness, ports, DNS/policies |
| **Pod outbound** | DNS, routes, SNAT/egress gateway/proxy, TLS | Egress policy, external firewalls, public source IP, identity |
| **External client inbound** | LoadBalancer/NodePort/Gateway/Ingress per design | Public/private exposure, routes, firewalls, TLS, and backends |

**Conclusion:** Kubernetes establishes a unified connectivity model for Pods, while physical paths depend on CNI and network infrastructure. **Same-Pod** containers can use `localhost`; **two Pods on the same node** communicate via Pod IP and the node datapath; **two Pods on different nodes** need underlay routing/overlays; **Services** decouple clients from Pod IPs; and **egress to external services** also involves DNS, NAT/proxies/gateways, firewalls, NetworkPolicy, TLS, and authorization.

When deploying or troubleshooting, verify **Service/Pod desired state**, **actual addresses/endpoints**, **where Pods are running**, and cleanly separate **DNS → routing → TCP/UDP → TLS → application** layers. This disciplined observation keeps Kubernetes workloads reliable as scheduling, rollouts, node autoscaling, and failovers change Pod IPs and node placements, while preserving networking, storage, RBAC, and safe cluster operations.
