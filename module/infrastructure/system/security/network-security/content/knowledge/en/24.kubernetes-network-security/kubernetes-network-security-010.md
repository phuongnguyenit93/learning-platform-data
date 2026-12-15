# CNI Plugins and Their Impact on Network Policy

In Kubernetes, **Container Network Interface (CNI)** is an interface specification between the runtime/orchestrator and plugins that configure networking for workloads. In practice, CNI and related networking components determine **how a Pod gets its interface and IP address, whether it has a path to another Pod, whether overlay or direct routing is used**, and in many solutions also support **network policy enforcement**. However, **the CNI specification itself does not define or guarantee that Kubernetes NetworkPolicy is enforced**.

This distinction is critical. A cluster with working Pod-to-Pod connectivity can still **fail to enforce NetworkPolicy** if the networking solution does not provide a corresponding policy engine or if policies are not properly applied. Conversely, a cluster using a CNI that supports NetworkPolicy can still experience unintended access due to **overly broad selectors, hostNetwork/NodePort paths, NAT, ingress/egress flows outside the analyzed path, or policies allowing DNS without blocking application destinations**.

For example, the security team wants only Pods labeled **app=checkout** in the **shop** namespace to call **orders-api** in the **payments** namespace over TCP 8443. A syntactically valid NetworkPolicy YAML file does not prove that boundary. You must verify **actual CNI/policy agent enforcement, that the packet path traverses the enforcement point, that selectors match the intended Pods, and that alternate ingress/egress paths are tested**.

In the **Kubernetes Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic connects with network segmentation, cloud firewalls, VPN/hybrid routing, TLS/mTLS, DNS, IDS/IPS, service controls, and intrusion observability. The content focuses on understanding the **datapath** and connectivity access control, not just how to write YAML.

> **Principle:** **A Pod having an IP and connectivity** is a networking capability; **NetworkPolicy describes allowed flows**; **the CNI/network dataplane enforces according to its actual capabilities**; while **TLS, workload identity, and application authorization** verify source, destination, and data permissions. Do not use one layer to replace another.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the role of the **CNI specification, CNI plugin, IPAM, network namespace, kubelet/CRI**, and networking components in the Pod lifecycle.
2. Distinguish **Pod networking**, **Service networking**, **DNS discovery**, and **Kubernetes NetworkPolicy**.
3. Identify **VXLAN/Geneve overlay, direct routing/BGP, and cloud VPC-native Pod IP** models, as well as the roles of **iptables, nftables, eBPF, and Open vSwitch** in deployments.
4. Understand the conditions required for **NetworkPolicy to actually be enforced**; explain why a system that only provides connectivity does not imply network isolation.
5. Correctly interpret the semantics of **podSelector, namespaceSelector, ipBlock, ingress, egress, protocol/port, and default deny**, especially **AND/OR** logic between peers and the union of policies.
6. Analyze the impact of **Service VIP, kube-proxy or replacement dataplanes, DNAT/SNAT, source IP preservation, hostNetwork, NodePort, LoadBalancer, and Ingress**.
7. Design policies for **DNS egress, cross-namespace service access, external APIs, databases, and administration**, including IPv4/IPv6.
8. Distinguish **standard Kubernetes NetworkPolicy** from extensions such as FQDN-aware policies, L7 HTTP rules, global policies, and service identity.
9. Diagnose from **Pod → Service → endpoint → node → cloud firewall** using authorized inspection commands and logs at the right observation points.
10. Build a **positive/negative test matrix**, rollout procedure, change controls, and runbook when replacing a CNI or enabling default deny.

## 2. What CNI Is and What It Is Not

### 2.1. CNI Specification

**CNI** describes how a runtime invokes a network plugin to configure or tear down networking for a workload: provisioning interfaces, addresses, routes, and corresponding information according to plugin capabilities. The conceptual operations commonly referenced are **ADD**, **DEL**, and **CHECK** in the appropriate versions/support levels.

CNI **is not a single security tool** and **is not required to provide Kubernetes NetworkPolicy**. A deployment typically consists of the plugin invoked during Pod creation, **IP Address Management (IPAM)**, and daemons/agents/controllers to subsequently manage routes, policies, and dataplane state.

### 2.2. Kubelet, CRI, and the Pod Creation Process

Conceptually:

1. The Scheduler assigns the Pod to a node.
2. **Kubelet** requests the container runtime via the **Container Runtime Interface (CRI)** to set up the Pod sandbox.
3. The runtime and network stack invoke the appropriate CNI component to configure interfaces/IPs/routes according to the architecture.
4. CNI/IPAM can provide the Pod IP and node/cluster connectivity paths.
5. Agents/controllers of the networking solution continue to maintain **service routing, policy enforcement, and observability** if supported.
6. Containers within the same Pod typically share a **network namespace and Pod IP**, even when there are multiple application or sidecar containers.

The diagram is architectural; exact ordering and executing components depend on runtime, plugin, Kubernetes version, and managed cluster environment.

~~~mermaid
flowchart TD
    K["Kubelet / CRI"] --> S["Pod sandbox and network namespace"]
    S --> C["CNI plugin: ADD / network setup"]
    C --> IP["IPAM: Pod IP + routes/interfaces"]
    IP --> DP["Dataplane: veth/overlay/direct routing"]
    DP --> Q{"Is the policy engine active?"}
    Q -->|Yes| P["Enforce NetworkPolicy according to capabilities"]
    Q -->|No| N["Connectivity may work but without K8s policy enforcement"]
    P --> APP["Pod ↔ Pod/Service/External"]
    N --> APP
    CTRL["CNI agents / controllers"] -. "Program routes, service, policy" .-> DP
~~~

### 2.3. CNI vs. Kubernetes NetworkPolicy

| Component | Primary Decision/Function | What Must Not Be Inferred |
| --- | --- | --- |
| **CNI specification** | Container network configuration interface | Does not guarantee a policy engine |
| **CNI/IPAM plugin** | Interfaces, addresses, and basic routes | Does not automatically grant API permissions |
| **CNI dataplane / networking agents** | Packet forwarding, NAT/tunnels, possibly Service/policy handling | Not every dataplane has the same features |
| **Kubernetes NetworkPolicy API** | Expresses allowed L3/L4 connectivity between Pods and peers | Not self-enforcing without a corresponding engine |
| **Admission/RBAC/policy-as-code** | Controls who can create/modify manifests and governance constraints | Does not replace runtime enforcement |
| **TLS/mTLS/service mesh** | Verifies endpoint/service identity, can apply L7 authorization | Does not replace all network isolation |
| **Cloud security group / network firewall** | Restricts traffic at cloud/network boundaries | Does not necessarily see pod identity or overlay flows |

### 2.4. A Pod IP Is Not a Long-Term Trusted Identity

A Pod can be recreated and receive a different IP. A policy that ties permissions solely to a **static Pod IP** easily breaks during scaling, restarts, or rescheduling. Kubernetes NetworkPolicy typically uses **labels/selectors** to track workloads; conversely, **permissions to create/modify labels and namespaces** must be protected, otherwise an untrusted workload can claim membership in an allowed group.

## 3. Layers Along a Packet's Path

A **checkout → orders-api** request may traverse:

~~~mermaid
flowchart LR
    A["checkout Pod<br/>namespace shop"] -->|"TCP 8443"| V["Service VIP / DNS-resolved address"]
    V -->|"Service LB / NAT / eBPF"| E["orders-api endpoint Pod"]
    A -. "Egress policy" .-> PE["CNI policy dataplane"]
    PE -. "Ingress policy" .-> E
    E --> APP["TLS / API authentication & authorization"]
    APP --> DATA[("Business data")]
~~~

In reality, a packet may pass through a veth pair, Linux bridge, routing table, tunnel, node eBPF hooks, OVS flows, host firewall, and cloud virtual network. **NAT ordering and policy evaluation points are not identical across all CNIs.**

### 3.1. Distinguishing Five Activities

| Activity | Primary Question | Example Check |
| --- | --- | --- |
| **DNS** | Which IP does the Service name return? | Service DNS A/AAAA |
| **Service discovery** | Which endpoints does the Service have? | Service, EndpointSlice, readiness |
| **Routing/NAT** | Which path does the packet take to reach the endpoint? | ClusterIP, node routing, kube-proxy/eBPF |
| **Network policy** | Is the source allowed to connect to the destination/port? | CNI policy agent, flow verdict |
| **Application security** | Does the caller have permission to act on the data? | TLS identity, JWT, RBAC/business logic |

**DNS succeeding followed by a TCP timeout** may be a network policy or dataplane issue; **TCP succeeding followed by HTTP 403** is typically an application/gateway-layer decision. Do not conflate these failures as "CNI broken".

## 4. Network Namespaces, veth, and Pod Networking

### 4.1. Network Namespace

A Pod typically has a **network namespace** with the Pod's interfaces, addresses, routing table, and loopback. Containers in the same Pod share the network space, so a sidecar and an application can communicate via **localhost**. Two different Pods do not share loopback by default.

**Standard NetworkPolicy selects Pods**, and does not distinguish two containers in the same Pod on localhost ports in the way some people expect. If two components with different trust levels need isolation, placing them in the same Pod requires separate evaluation.

### 4.2. veth Pair and Packet Path

Many CNIs use a **virtual Ethernet pair (veth)** to connect a Pod's namespace to the node/bridge or corresponding dataplane. One end of the veth is inside the Pod, and the other end is in the host/network stack. However, **not every CNI, mode, or runtime uses the same veth/bridge architecture**.

Conceptual diagram:

~~~mermaid
flowchart LR
    NS1["Pod A netns"] --> VA["veth/attachment A"]
    VA --> NODE["Node dataplane<br/>routing/bridge/eBPF/OVS"]
    NODE --> TUN["Overlay tunnel or underlay"]
    TUN --> N2["Node B dataplane"]
    N2 --> VB["veth/attachment B"]
    VB --> NS2["Pod B netns"]
~~~

### 4.3. IPAM

**IPAM** allocates and manages Pod IPs within the designed network scope. Depending on the CNI, IPs may come from:

- A dedicated cluster/CNI address pool.
- A CIDR assigned to the node or overlay.
- A cloud/VPC address range, potentially attached to node interfaces.
- An auxiliary IPAM plugin or controller mechanism.

Misconfigured IPAM can cause **IP conflicts, IP exhaustion during scaling, or route blackholes**, causing connections to fail even when NetworkPolicy permits them. **Allocation capacity** must be distinguished from security rule failures.

### 4.4. Security Implications

- A Pod may receive a different IP after recreation: **do not hardcode allowlists by Pod IP** unless necessary.
- A Pod with multiple containers shares a namespace: **localhost is not a security boundary between containers in a Pod**.
- Pod CIDR ranges may **not be routable outside the cluster** when using overlay/NAT.
- You must verify the **actual source IP at the enforcement point**, especially when traffic passes through SNAT, a gateway, or a cloud load balancer.

## 5. Overlay vs. Underlay/Direct Routing

### 5.1. Overlay

In the **overlay** model, Pod-to-Pod packets can be encapsulated in a tunnel such as **VXLAN** or **Geneve** to traverse the network between nodes. The underlay network sees packets between nodes/tunnel endpoints, while the original Pod addresses reside inside the encapsulated packet.

Consequences:

- Cloud/network firewalls in the underlay may see only **node IPs + tunnel protocol**, and not directly see original Pod IPs or service ports without an internal decryption/inspection mechanism.
- MTU decreases due to tunneling overhead; fragmentation/PMTU issues can cause strange failures.
- Enforcing policies by Pod/namespace typically requires enforcement at the **node/CNI dataplane** where full context is available.
- A cloud firewall rule restricting only tunnel traffic between nodes **does not replace** isolation of Pods inside.

### 5.2. Direct Routing / Underlay-Routable Pod IP

In **direct routing**, the network between nodes has routes to forward packets by Pod CIDR/IP without requiring the same kind of overlay tunnel. Some CNIs may use **BGP** or route programming, or assign addresses directly from the cloud VPC/VNet.

Benefits may include reduced encapsulation overhead or increased Pod IP visibility at certain points. However, **route leaks, lost routes when nodes change, CIDR overlaps, cloud quotas, and firewall policies** still require evaluation.

### 5.3. Comparison from a Security Perspective

| Characteristic | Overlay/Tunnel | Direct Routing / VPC-Native |
| --- | --- | --- |
| Pod addresses on the underlay | Typically inside tunnel packets | May be directly visible/routable |
| Cloud firewall visibility of Pod flows | May see only tunnel/node traffic | May see Pod IPs, depending on NAT/observation point |
| Optimal policy enforcement | CNI dataplane close to the Pod | CNI and/or appropriate cloud-native controls |
| Routing dependencies | Tunnel connectivity, nodes, MTU | Pod CIDR routes, peering, cloud IP/ENI |
| Failure points | Tunnel/MTU/encapsulation, CNI agent | Route propagation, IP exhaustion, cloud ACL |
| Default NetworkPolicy present? | **Do not infer** from overlay | **Do not infer** from direct routing |

**Overlay is not inherently less secure than direct routing, and direct routing does not automatically grant better authorization.** Effective control depends on the policy engine, threat model, and enforcement evidence.

## 6. Enforcement Technologies: iptables, nftables, eBPF, OVS

A CNI or policy engine may use different kernel/network mechanisms:

| Technology | Common Role | Investigation Notes |
| --- | --- | --- |
| **iptables** | Filtering, NAT, connection tracking, and Service/policy rules in some stacks | Chain/rule ownership is complex; may use the nftables backend |
| **nftables** | Linux packet filtering/NAT framework | Rules and hook ordering must be understood per deployment |
| **eBPF** | Programs on appropriate hooks for forwarding, policy, observability | Do not assume all eBPF dataplanes have identical L7/identity features |
| **Open vSwitch (OVS)** | Virtual switching and OpenFlow/flow tables | Must read flows/actions on the exact bridge and pipeline |
| **Linux routing/conntrack** | L3 forwarding, session state tracking | NAT, state timeouts, and asymmetric paths can change verdicts |

### 6.1. eBPF Does Not Automatically Mean Stronger Security

eBPF is a technology that enables building a dataplane/observability stack in a specific way. An eBPF solution may support effective network policies or deeper extensions, but **the enabled features and how traffic is processed** determine actual defensive capability. Do not rely on the name **eBPF** to conclude that all L7 rules, ingress/egress, or encryption are active.

### 6.2. Policy Can Be Enforced at Multiple Points

A plugin may attach hooks at the Pod veth, node network stack, or another forwarding point. When inspecting a **Service ClusterIP → endpoint** packet, you must know **whether policy is applied before or after DNAT** and how the engine identifies services/backends.

**You cannot make a universal claim that NetworkPolicy ipBlock always sees the original IP or the post-NAT IP**: Kubernetes notes that behavior regarding rewriting and ipBlock can vary by plugin/network implementation.

## 7. Examples of CNI Families and Policy Capabilities

A product name is not proof of the current configuration. The table below only helps identify which questions need verification:

| CNI Solution/Type | Commonly Known Model | Key Questions When Choosing |
| --- | --- | --- |
| **Flannel** | Primarily provides connectivity/overlay or routing | Is another policy engine paired with it? Do not assume Flannel alone enforces NetworkPolicy |
| **Calico** | Networking and network policy on supported dataplanes/modes | Is it using iptables or eBPF? Which standard vs. extended policies are enabled? |
| **Cilium** | eBPF-based dataplane, Kubernetes policies, and some extensions | Which Cilium policies, kube-proxy replacement, and observability modes are enabled? |
| **Antrea** | OVS-based Kubernetes networking and network policies | How are the agent/controller, OVS flows, and policy extensions supported? |
| **OVN-Kubernetes** | OVN-based networking and integrated network policy per environment | How are OVN ACLs, route/NAT, namespace policies, and platform integration configured? |
| **Cloud VPC-native CNI** | Pod IPs integrated with cloud networking per service model | Which component is the policy engine, do network rules apply to Pods or nodes, are there quota/ENI constraints? |

**Features, limitations, and installation methods of each product vary by version and managed Kubernetes provider.** During deployment, consult the documentation for the exact version in use rather than comparing by brand name or assuming "having Kubernetes means having NetworkPolicy".

### 7.1. CNI Chaining and Multiple Components

In some architectures, one plugin handles IP assignment/connectivity while **another component** provides policy, observability, or secondary network attachments. Chaining or multiple interfaces may be used via supported mechanisms.

Do not conclude a cluster lacks policy merely because the primary CNI focuses on connectivity, nor conclude policy is active merely because a policy controller is installed while the **agent/dataplane is not ready**.

## 8. Kubernetes NetworkPolicy API and Enforcement Conditions

**NetworkPolicy** is a Kubernetes object used to describe allowed traffic for selected Pods by **ingress** and/or **egress**. It is an L3/L4 policy with key fields such as:

- **podSelector**: Pods in the NetworkPolicy's own namespace.
- **policyTypes**: Ingress, Egress, or both.
- **ingress.from**: allowed sources reaching the selected Pods.
- **egress.to**: allowed destinations from the selected Pods.
- **ports**: allowed protocol/port per API rules.
- **namespaceSelector, podSelector, ipBlock** in peer selectors.

NetworkPolicy **is not Kubernetes RBAC**: permitting network connectivity to a Pod does not automatically grant API call permissions or data read access. And the Kubernetes API server accepting a manifest **does not guarantee the dataplane enforces it**.

### 8.1. CNI Support and Active Operation Required

For NetworkPolicy to take effect, a networking solution/policy controller must **support enforcement** for the policies used. Verification steps:

1. Identify the **CNI/policy implementation** running in the cluster.
2. Check the status of agents/controllers and which egress/ingress policies are actually supported.
3. Ensure policies select the intended Pods by labels/namespace.
4. Check flows that may bypass the enforcement point: **hostNetwork, NodePort, external traffic, CNI/host specifics**.
5. Run **positive and negative connectivity tests**, with logs/flow verdicts at the right layer.

### 8.2. Union of Policies

Standard NetworkPolicies are **additive for allow permissions** on selected Pods' traffic. If multiple policies apply together, a connection may be permitted if it matches any applicable rule according to semantics. There is no standard Kubernetes NetworkPolicy rule of a "higher-priority deny" to override other allows.

**For traffic from Pod A to Pod B to succeed**, whichever direction the respective Pods are isolated in must have a matching allow rule: **egress on A's side** and **ingress on B's side** if both sides are isolated.

### 8.3. Directional Isolation

| Policy-Selected Pod | Ingress | Egress | Meaning |
| --- | --- | --- | --- |
| Not ingress-isolated | Not restricted by standard Kubernetes NetworkPolicy on ingress by default | Depends on egress policy | May still be blocked by cloud firewall/host policy |
| Ingress-isolated | Only ingress allowed by the union of rules | Does not automatically change egress if not isolated | Without a matching ingress rule, dropped per enforcement |
| Egress-isolated | Does not automatically change ingress if not isolated | Only egress allowed by the union of rules | DNS egress may break if not permitted |
| Isolated in both directions | Applies ingress rules | Applies egress rules | Return flows and service dependencies must be designed properly |

For stateful connections, return traffic is typically handled by dataplane connection tracking; **return traffic must not be confused with permission to open a new connection in the reverse direction**.

## 9. Default Deny and the Gap Between Configuration and Enforcement

### 9.1. Standard Namespace Default Deny

The following NetworkPolicy example **selects all Pods in the shop namespace** and declares no ingress/egress allow rules:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

With an engine that fully enforces Kubernetes NetworkPolicy, selected Pods will be isolated in both directions according to the corresponding semantics, **except for flows permitted by other NetworkPolicies and network-implementation-specific exceptions**.

### 9.2. Default Deny Never Means "Nobody Can Touch the Node"

According to the Kubernetes NetworkPolicy model, traffic **to/from the node**, host networking, and platform specifics have distinct rules/differences that must be understood separately. Never automatically claim that a namespace default-deny-all has:

- Blocked all traffic between Pods and the host/node.
- Blocked all Internet access arriving via NodePort/LoadBalancer in every CNI mode.
- Blocked localhost between containers in the same Pod.
- Blocked service-account API permissions or Secret access from the API server.
- Blocked traffic on secondary networks outside network interfaces managed by the policy engine.

### 9.3. Mandatory Negative Testing

After creating a policy, a lab Pod outside the allowlist **must fail to connect** to the protected port, while a Pod inside the allowlist **still connects**. If both connect, inspect **label selectors, policy aggregation, enforcement agents, and the packet path**, rather than merely confirming that the apply command reported success.

## 10. Selector Semantics: namespaceSelector, podSelector, and AND/OR

This is one of the most common sources of error when writing NetworkPolicy.

### 10.1. Where Is podSelector?

In **spec.podSelector** of a NetworkPolicy, the selector chooses the **Pods to which the policy applies** within the **namespace containing the NetworkPolicy**. Inside a peer item of **ingress.from** or **egress.to**, podSelector chooses target/source peers according to rules combining it with namespaceSelector.

### 10.2. Two Selectors in the Same Peer Item Mean AND

Example:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: shop
    podSelector:
      matchLabels:
        app: checkout
~~~

This means **only Pods with app=checkout belonging to namespaces with the matching label**. Because the two conditions are in the **same item** of the `from` list, they are evaluated with **AND** logic.

### 10.3. Two Separate Peer Items Mean OR

Example:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: shop
  - podSelector:
      matchLabels:
        app: checkout
~~~

These are **two independently allowed sources**: all Pods in the selected namespace **or** Pods with `app=checkout` in the NetworkPolicy's own namespace (per Pod-only selector semantics). If the intent was only `checkout` from `shop`, this configuration may **grant broader access than intended**.

### 10.4. Labels Are Not Cryptographic Identity by Themselves

An attacker or untrusted workload can exploit label-based policies if they have uncontrolled permissions to create/modify Pods or namespace labels. The system needs **RBAC, admission policy, namespace ownership, and policy-as-code** to protect the source of labels used to grant access. **NetworkPolicy does not automatically verify a Pod's mTLS principal.**

### 10.5. Whether Namespace Labels Exist

The **kubernetes.io/metadata.name** label is generally provided on namespaces by Kubernetes in appropriate versions, but you should still check the version, actual labels, and conditions in your environment. If using team-managed labels such as **environment=prod**, you must protect permissions to alter those labels.

## 11. Example Policy: Allow Only checkout to Call Orders API

Lab assumptions:

- Namespace **shop** has client Pod **app=checkout**.
- Namespace **payments** has backend Pods **app=orders-api**.
- Orders API serves **TCP 8443**, with separate TLS/authorization.
- The CNI genuinely enforces Kubernetes NetworkPolicy.

### 11.1. Backend Ingress Policy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-approved-checkout
  namespace: payments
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
              kubernetes.io/metadata.name: shop
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 8443
~~~

**What this policy does:** for `app=orders-api` Pods in `payments`, declares an allowed inbound flow from `checkout` Pods in the `shop` namespace to TCP 8443 based on selectors.

**What it does not do:** does not automatically block flows permitted by **other ingress policies** on the same Pods; does not restrict `checkout`'s egress; does not protect data per user/tenant; does not verify ingress/Service/TLS endpoints.

### 11.2. Client Egress Policy

To restrict `checkout` to calling only the Orders backend for corresponding application flows, apply an egress policy in the `shop` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-to-orders
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8443
~~~

**Note:** if `checkout` is egress-isolated and DNS is also blocked, **the client may fail to resolve Service names** even though the policy permits TCP connections to the backend. You must add **DNS egress** according to the cluster's mechanism.

### 11.3. Policy Union and Practical Implications

If another policy exists selecting `checkout` and allowing egress to any destination on TCP 8443, that broad rule can continue permitting traffic outside Orders. **There is no standard NetworkPolicy deny rule with higher priority to "override" that broad allow.**

To be certain **only Orders is permitted**: review **all applicable NetworkPolicies**, along with cluster-wide/extended CNI policies if present. Positive testing only proves legitimate connectivity; **negative testing verifies that destinations outside the list are unreachable**.

## 12. DNS Egress and NetworkPolicy

When applying egress isolation, Pods typically need to send DNS requests to **cluster DNS, CoreDNS, or NodeLocal DNSCache**, depending on the design.

### 12.1. DNS Policy Example with Specific Assumptions

The YAML snippet selects `checkout` Pods in the `shop` namespace and permits UDP/TCP 53 to DNS Pods in the `kube-system` namespace using assumed labels:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-to-cluster-dns
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout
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

**This is not a default configuration applicable to every cluster.** You must verify the exact CoreDNS labels, DNS Service address, whether the CNI applies policy before/after Service translation, and whether NodeLocal DNSCache is present.

### 12.2. NodeLocal DNSCache

If a Pod uses **NodeLocal DNSCache**, queries may go to a link-local address on the node and will not match the DNS Pod selector example above. CNI enforcement behavior for **node-local endpoints** may differ from Pod-to-Pod communication. Test from an actual Pod, do not rely solely on reading the manifest.

### 12.3. FQDN-Aware Egress Is Not in Standard NetworkPolicy

Standard Kubernetes NetworkPolicy has no portable field like **allowFQDN: api.partner.example.test**. Some CNIs support **FQDN/domain policy extensions** using a DNS proxy/cache or proprietary mechanism, but you must understand:

- Domains/IPs change based on TTL, CDN, and resolvers.
- Rules for **direct IPs, DNS over HTTPS/TLS, and IPv6** vary by product.
- One hostname can point to multiple IPs; one IP can serve multiple domains.
- A DNS answer does not verify **TLS hostname/service identity**.

Allowing a Pod to query DNS for a database name **does not imply permission to connect to the database**; network egress and database authentication must be separate.

## 13. ipBlock and Uncertainty Caused by NAT

**ipBlock** in Kubernetes NetworkPolicy lets you specify an IP/CIDR address range, optionally using the **except** field to exclude sub-ranges per supported syntax.

Example of egress to a **documentation address range** in a lab:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: batch-to-approved-lab-external-range
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: batch-report
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
            except:
              - 203.0.113.128/25
      ports:
        - protocol: TCP
          port: 443
~~~

The **203.0.113.0/24** range is reserved for documentation and should not be treated as a live Internet service endpoint. The manifest illustrates CIDR allow and except structure; do not use it as a production policy.

### 13.1. ipBlock Is Typically Suited for CIDRs Outside the Cluster

Kubernetes recommends using **podSelector/namespaceSelector** for Pods because Pod IPs are dynamic; `ipBlock` is generally useful for **address ranges outside the cluster**. Different implementations handle Pod CIDRs/`ipBlock` differently, especially with NAT/Service translation, so do not use Pod CIDRs as a substitute for Pod identity without evidence.

### 13.2. Service IP and DNAT Ordering

Suppose a Pod calls Service VIP **10.96.0.20**, which is translated to backend Pod **10.244.2.17**. If a policy only allows one of those two IPs, **the outcome depends on the policy evaluation point and how the dataplane identifies Service mappings**. Do not make portable claims that `ipBlock` is always evaluated before or after DNAT.

### 13.3. ExternalTrafficPolicy and Source Address

For Service types handling external traffic, options such as **externalTrafficPolicy: Local/Cluster** can affect endpoint distribution, preserved source addresses, and packet/NAT paths depending on the environment. These differences impact **logging, IP-based allowlisting, rate limiting, and policy enforcement**; do not use the IP observed by the backend as proof of user identity.

## 14. Service, kube-proxy, and eBPF Replacement

A Kubernetes **Service** provides a logical access point to one or more endpoints. For ClusterIP, traffic to the Service VIP is typically handled by **kube-proxy** or a replacement dataplane (for example, a CNI providing eBPF-based service load balancing) depending on cluster configuration.

### 14.1. Do Not Equate Service Proxy with CNI Plugin

One CNI might provide only Pod routing while leaving Service handling to kube-proxy; another CNI might integrate **Service routing/load balancing** and replace some or many kube-proxy functions. **Do not assume kube-proxy is running and programming iptables on every cluster.**

### 14.2. Packet Path Before/After Service Translation

~~~mermaid
flowchart TD
    C["Client Pod"] --> VIP["Service ClusterIP: 10.96.0.20:8443"]
    VIP --> MAP["Service dataplane / endpoint selection"]
    MAP --> DNAT["Pod endpoint: 10.244.2.17:8443"]
    DNAT --> POL["CNI ingress/egress policy verdict per implementation"]
    POL --> A["Backend Pod"]
    C -. "Policy may also be evaluated at a hook before VIP translation" .-> POL
~~~

Example addresses are illustrative only. In some dataplanes, policy enforcement may occur **before** the mapping step or at multiple hooks; the diagram does not prescribe a universal ordering across all products.

### 14.3. EndpointSlice and Readiness

If a Service has no **ready endpoints**, DNS can still return the ClusterIP while connections fail to reach a ready backend. Therefore, **DNS returning an IP**, **Service VIP reachability**, **backend endpoint existence**, **CNI policy allowance**, and **TLS/application readiness** must be verified separately.

### 14.4. Hairpin and Same-Node Traffic

**Hairpin traffic** can occur when a Pod calls a Service that routes back to a Pod on the same node or the Pod itself. Packet forwarding behavior depends on the Service dataplane/NAT and CNI. A lab testing only **cross-node** paths can miss **same-node/hairpin** issues and vice versa.

## 15. NodePort, LoadBalancer, Ingress, and Actual Entry Paths

An external client may traverse:

**Internet → Cloud LoadBalancer → NodePort/ingress controller → Service → backend Pod**.

Depending on the platform, the load balancer may target nodes or Pod endpoints directly based on configuration. Where NetworkPolicy observes and handles **source IP, destination IP, and routes** can differ.

### 15.1. An Ingress Object Is Not a Network Firewall

**Ingress/Gateway routing** defines how a reverse proxy/gateway receives and forwards HTTP(S) requests; it does not automatically replace **NetworkPolicy between the ingress controller and backend Pods**, nor does it grant per-user API authorization.

### 15.2. NodePort and Bypassing the Gateway Path

If a Service/NodePort or another load balancer is exposed directly, clients may have a path to **bypass the WAF/ingress controller**. You need:

- An inventory of Service types/NodePorts/LoadBalancers.
- Cloud firewall/source restrictions at entry points.
- Ingress NetworkPolicy on backends targeting the **actual source Pod/endpoint**.
- TLS/authn/authz at both gateway and backend.
- Negative tests from unauthorized paths.

### 15.3. HostPort and hostNetwork

**hostPort/hostNetwork** places certain flows close to or directly inside the node network namespace per runtime mechanics. Standard Kubernetes NetworkPolicy cannot describe all behavior for host traffic across all CNIs. Using `hostNetwork` for monitoring/ingress may require **host firewalls, CNI host policies, cloud security groups**, or other controls.

### 15.4. Do Not Trust Client-Supplied X-Forwarded-For

Behind multiple proxies/load balancers, the backend may see the proxy or node IP due to SNAT. **X-Forwarded-For** is HTTP metadata that can be spoofed unless normalized at a trusted proxy chain. Never use a self-reported client header as proof of source IP to omit NetworkPolicy or grant admin access.

## 16. Cross-Node, Same-Node, and Host-to-Pod Traffic

Many policy bugs appear on only one type of path:

| Test Path | Components That May Differ | What Must Be Verified |
| --- | --- | --- |
| **Pod A → Pod B same node** | Local veth/bridge/eBPF/OVS | Policy is not bypassed because traffic avoids tunnels |
| **Pod A → Pod B different node** | Routing, tunnel, cloud firewall, MTU | Consistent routing and enforcement |
| **Pod → Service VIP → another Pod** | Service translation, endpoint selection | Policy matches the actual Pod, not confused by VIP |
| **Pod → host/node** | Host network, local gateway | May require host-specific controls |
| **Host/node → Pod** | Node-originated traffic, monitoring, probes | Behavior is not always equivalent to Pod-to-Pod |
| **Internet → LB/NodePort → Pod** | Cloud firewall, NAT, ingress proxy | Source identity and policy coverage |
| **Pod → Internet via NAT** | Egress routing, SNAT, proxy | Both CNI egress policy and cloud egress firewall |
| **Pod → private endpoint** | Cloud routing, DNS, and IAM | Endpoint policy and application authorization |

### 16.1. How Is Traffic To/From the Node Special?

Kubernetes NetworkPolicy specifies that Pods can communicate with the **node on which they run** under certain semantics; other host-related traffic may depend on the CNI. This is why **default-deny must not be treated as complete host isolation**.

### 16.2. Liveness/Readiness Probes

Kubelet commonly issues **liveness/readiness/startup probes** from the node to Pods. Check how the CNI identifies and handles these flows to avoid designing policies that break health checks in certain implementations. Conversely, a health endpoint returning 200 **does not prove the Pod has proper application authorization**.

## 17. IPv4, IPv6, and Dual-Stack CNI Policy

Kubernetes can be deployed as **IPv4-only, IPv6-only, or dual-stack** depending on the cluster and CNI. The two address families have distinct routing, firewall, and Service behavior and must be tested separately.

### 17.1. Key Questions

1. Do Node and Pod CIDRs have IPv4, IPv6, or both?
2. Which IP families do Services have, and does DNS return **A/AAAA** records?
3. Does the active CNI mode enforce NetworkPolicy for **IPv6**?
4. Do CNI/cloud firewalls have routes to **::/0** or external IPv6 by design?
5. Do `ipBlock` rules accept **IPv6 CIDRs**, and do exclusions behave correctly?
6. Does a managed load balancer/Ingress have a public IPv6 listener creating a new entry path?
7. Does observability log verdicts for IPv6 and correlate them with IPv4?

### 17.2. Example of Policy Mismatch

A workload is configured to block egress to external IPv4 destinations, but the application resolves AAAA and connects over IPv6 through an uncontrolled path. If the architecture allows dual-stack, **do not assume IPv4 restrictions automatically carry over to IPv6**.

### 17.3. Testing IPv4 Alone Is Not Enough

A failing negative test on IPv4 can create a false sense of security while IPv6 or another ingress path still allows traffic. The test matrix must separate **A/AAAA, protocols, routes, network policies, and cloud firewalls** for each enabled address family.

## 18. Cloud-Native Paths and Cloud Firewall Boundaries

In managed Kubernetes, Pod networking can be deeply integrated with **VPC/VNet, cloud NIC/ENI, IP pools, or cloud-native routing**. In such environments:

- Cloud firewalls may apply only at **node interfaces/security groups** or have per-Pod attachment features depending on the platform.
- Node SNAT/Pod IP translation alters the source address seen by cloud firewalls.
- Load balancers may dispatch traffic to nodes or Pod IPs directly depending on Service type and controller.
- Kubernetes network policies may coexist with **cloud firewalls, subnet ACLs, route rules, and org-level policies**.

### 18.1. AWS/Azure/GKE and Product Names

Systems such as **Amazon EKS, Azure Kubernetes Service (AKS), and Google Kubernetes Engine (GKE)** offer multiple dataplane/CNI modes and networking policies depending on version/tier. From the managed service name alone, you cannot conclude that:

- Every Pod has been assigned its own security group.
- Standard NetworkPolicy is enforced.
- eBPF/kube-proxy replacement is enabled.
- Cloud firewalls see Pod names or namespaces.
- Extended L7/FQDN policies are in effect.

**Verify cluster configuration and features for the exact version/profile in use.** Product comparison tables are only useful alongside the question "where does it enforce?".

### 18.2. Pod-to-Cloud Managed Services

A Pod accessing object storage, a secret manager, or a managed database over a **private endpoint** still needs **IAM/workload identity, service authorization, and TLS**. NetworkPolicy only restricts connection flows if the endpoint is recognized by the dataplane and policies apply properly.

### 18.3. Hybrid VPN and Overlay

If a cluster connects on-prem via VPN/private circuit, check **CIDR overlaps, route propagation, tunnel encapsulation, source NAT, return routes, and permitted destination lists**. Do not equate internal/VPN networks with an application trust zone.

## 19. Standard NetworkPolicy vs. Extended CNI Policies

Standard Kubernetes NetworkPolicy primarily supports **L3/L4 allow-based access control** using fields in the stable API. Some CNIs extend this via **CustomResourceDefinitions (CRDs)** or proprietary APIs to implement:

- Global/cluster-wide policies and distinct rule-ordering/deny semantics.
- FQDN-aware egress or DNS-based policies.
- HTTP path/method, gRPC, or application-layer rules where an appropriate dataplane/sidecar/proxy is present.
- Policies based on **service identity** or tags beyond standard selectors.
- Protection for **host endpoints, node traffic**, and segmentation on special interfaces.
- Inter-node encryption, flow visibility, DNS proxy, or L7 protocol visibility.

### 19.1. Capability Comparison Table

| Requirement | Standard NetworkPolicy | May Need CNI Extension / Another Layer |
| --- | --- | --- |
| Allow only app Pods to call DB TCP 5432 | Yes, if the engine supports it | Not mandatory |
| Allow by namespace + Pod labels | Yes | Must protect label modification permissions |
| High-priority deny overriding a broad allow | **No** in the standard model | Product-specific global/deny policies |
| Allow by FQDN and track DNS TTL | No portable standard field | FQDN-aware CNI/egress proxy |
| Block specific HTTP POST /admin | No standard HTTP path/method rule | Gateway, WAF, service mesh/L7 policy |
| Authorize by user JWT or object | No | API authorization |
| Mutual workload auth with mTLS | No | Service mesh, workload PKI |
| Block all node-to-Pod/hostNetwork traffic | Not portably guaranteed | Host policies/cloud/host firewall |
| Protect multiple interfaces/secondary networks | Not guaranteed | Network-attachment/dataplane policy |
| Monitor flow verdicts and HTTP details | Not a mandatory API feature | CNI observability, proxy, SIEM |

### 19.2. Portability Considerations

A standard NetworkPolicy is generally **more portable** across supporting CNIs, though it still requires testing due to NAT/host exceptions. A proprietary CRD can provide very useful capabilities but creates **vendor lock-in and migration effort** when changing CNIs.

Do not try to "translate" a priority-based deny policy from product A into **an allow-only Kubernetes NetworkPolicy** and assume equivalence. You need a **threat model and allow/deny matrix** to verify behavioral equivalence.

### 19.3. Layer 7 Is Not Automatic When a CNI Uses eBPF

An eBPF dataplane can parse network metadata or coordinate with an L7 proxy, but that does not mean all HTTPS traffic is decrypted. **Enforcing policies on HTTP path/method requires an observation point with access to content**; end-to-end TLS hides payloads from a dataplane that does not terminate/decrypt TLS.

## 20. Network Segmentation, Service Identity, and Zero Trust in Kubernetes

NetworkPolicy helps shrink the connection surface inside the cluster network, but Zero Trust requires **not trusting a connection by default merely because it originates from a Pod with the right label**.

### 20.1. Three Decision Layers

| Layer | Question | Illustrative Controls |
| --- | --- | --- |
| **Network reachability** | Which Pod/source may reach which service/port? | CNI NetworkPolicy, cloud firewall |
| **Workload/service authentication** | Did the connection truly come from an approved service and reach the right server? | mTLS, platform SPIFFE/SVID, workload identity |
| **Application authorization** | Is the caller allowed to perform the operation on the specific resource/tenant? | Access token scope/audience, app RBAC/ABAC, object checks |

A compromised Pod retaining the label **app=checkout** can continue calling Orders API as permitted by network policy. Therefore the backend must verify **service identity, user/context, and action permissions**, never trusting a connection solely because it comes from an IP range or namespace.

### 20.2. ServiceAccount Is Not Automatically a Network Principal

A Kubernetes **ServiceAccount** relates to a workload's identity when interacting with the Kubernetes API or integrated systems; standard NetworkPolicy has no direct peer selector like "ServiceAccount name equals X". Some CNIs/service meshes integrate identity in their own ways, but attestation mechanisms and claim mappings must be verified.

### 20.3. Host-Level Threat Model

If a node or privileged container is compromised, an attacker can manipulate the dataplane/traffic under specific conditions. Node-resident NetworkPolicy **does not provide absolute protection against an adversary with node administrative access**. You also need node hardening, Kubernetes RBAC, Pod Security Standards, admission controls, runtime detection, host firewalls, and control plane monitoring.

### 20.4. Encrypted Traffic and IDS/IPS

NetworkPolicy generally makes L3/L4 decisions; IDS/IPS or CNI observability sees data depending on vantage point, traffic encryption, and enabled hooks. An IDS on the overlay underlay may **miss Pod addresses or full HTTP payloads**, whereas per-node eBPF flow logs can see metadata closer to the Pod. **Do not assume every sensor sees the exact same flow.**

## 21. Governance: Permissions to Modify Policies, Labels, and CNI Configuration

In a cluster, permissions to alter NetworkPolicy, labels, namespace membership, or CNI configuration directly affect segmentation.

### 21.1. Changes Requiring Control

- Creating/editing/deleting **NetworkPolicy** or extended policy CRDs.
- Creating Pods or modifying **pod labels**, Pod template labels, and workload controllers.
- Changing namespace labels used in **namespaceSelector**.
- Modifying **CNI DaemonSet, ConfigMap, CRDs, or agent/controller RBAC**, depending on the product.
- Changing **Service, EndpointSlice, NodePort, Ingress/Gateway, or cloud LoadBalancer**.
- Changing **PodCIDR/IPAM pools, routes, tunnels, BGP peers, or kube-proxy replacement**.
- Enabling **hostNetwork, hostPort, privileged/host access, or secondary interfaces**.
- Modifying cloud firewalls, subnet ACLs, security groups, or cluster routes.

### 21.2. Process-Driven Governance

1. Assign a **network/platform owner** and **security reviewer** for policies.
2. Define **required business flows** via a service inventory rather than relying on "allow all" to avoid outages.
3. Use **GitOps/IaC** and code review for policies/routes/CNI parameters.
4. Run validation for schemas, selectors, public exposure, and required DNS egress.
5. Test in lab/staging matching production's CNI version/mode.
6. Roll out per namespace/canary while monitoring DNS/TCP/error rates.
7. Maintain a **rollback plan** and evidence of effective policies/flow verdicts.
8. Review exceptions periodically with ticket/owner/expiry.

### 21.3. Why "kubectl apply Succeeded" Is Not Enough

The Kubernetes API server can store valid YAML even if the CNI/policy agent has failed to program the rule, lacks support for the required feature, or the dataplane never sees the flow. **Apply success proves the control plane accepted the declaration, not that network isolation exists.**

### 21.4. Do Not Patch Outages by Opening All Ports

A DNS outage after default-deny should normally be fixed with **specific DNS egress**; a health check failure may be due to host traffic semantics; an IPAM issue requires pool management. Opening **arbitrary egress** or deleting all policies easily introduces vulnerabilities and masks root causes.

## 22. Changing CNI: Migration Must Be Based on Actual Behavior

Changing the CNI or dataplane mode is a high-impact change. Two systems that both support standard Kubernetes NetworkPolicy may still differ in **NAT timing, hostNetwork behavior, IPAM, tunneling, cloud integration, observability, and policy extensions**.

### 22.1. Pre-Migration Checklist

| Component | Questions to Verify |
| --- | --- |
| **Inventory** | How many nodes, Pods, namespaces, policies, CRDs, and special networking modes exist? |
| **Compatibility** | Do Kubernetes, the kernel, CRI, and cloud drivers support the new CNI? |
| **IPAM** | Must Pod CIDRs, IP pools, cloud ENIs/quotas, or secondary interfaces change? |
| **Routing** | What are overlay/direct modes, BGP, node-to-node tunnels, MTU, and return routes? |
| **Service** | Does kube-proxy keep running? eBPF replacement? ClusterIP/NodePort/LoadBalancer parity? |
| **Policy** | Does standard NetworkPolicy have identical semantics on active paths? How are extended CRDs converted? |
| **Host traffic** | How are node, hostNetwork, hostPort, probes, and metadata endpoints protected? |
| **Egress** | Do NAT, DNS, IPv6, private endpoints, and external IP allowlists change? |
| **Observability** | Do flow logs, drops, policy verdicts, and dashboards work? |
| **Rollback** | Is there a path back to the old mode compatible with IPAM/state while avoiding data loss? |

### 22.2. Staged Migration

A cautious process:

1. Inventory and capture a baseline of **effective policies/allow-deny outcomes**.
2. Build a lab/staging environment with representative flows: same-node, cross-node, Service VIP, DNS, ingress/egress, cloud endpoints.
3. Evaluate CNI-specific CRDs, extensions, and dependencies.
4. Plan node pool/cluster migration along a vendor-supported path; **do not swap plugins ad hoc on individual production nodes**.
5. Run canary testing and compare **allowed-flow success**, **negative-test denies**, latency, and errors.
6. Verify fallback/rollback, upgrade paths, backups, and IPAM state.
7. Update documentation and monitoring for the new CNI.

### 22.3. Comparing "No Errors" with "Isolation Present"

A post-migration cluster may achieve **100% HTTP 200 for legitimate traffic** while failing to enforce deny rules as intended. You must run tests **from unauthorized Pods to databases** to catch issues invisible to availability metrics alone.

## 23. Vendor-Neutral Policy/Architecture Template

The YAML below describes **required controls and evidence**, not a configuration to apply directly to Calico, Cilium, Antrea, Flannel, cloud CNIs, or Kubernetes.

~~~yaml
kubernetesCniSecurityRequirements:
  name: cni-network-policy-enforcement
  environment: isolated-training
  architecture:
    kubernetesVersion: approved-and-supported
    cniPluginAndVersion: recorded-from-runtime
    ipamMode: documented
    dataPathMode: overlay-or-direct-or-vpc-native
    serviceProxyMode: kube-proxy-or-approved-replacement
    podAddressFamilies: explicitly-documented-ipv4-ipv6
  trustZones:
    namespaces:
      shop: frontend
      payments: backend
      data: sensitive
      kube-system: infrastructure
    labelIntegrity: protected-by-rbac-and-admission
    directNodeAccess: separately-controlled
  policy:
    requireNetworkPolicyEnforcementEvidence: true
    ingressEgressDefaultDeny: staged-per-namespace
    allowCrossNamespaceTraffic: approved-pods-and-ports-only
    preserveRequiredDnsEgress: to-effective-cluster-resolver
    avoidAllowAllEgress: true
    rejectUnauthorizedPublicServiceExposure: true
    reviewIpv6AndServiceNat: true
    doNotAssumePortableFqdnOrL7: true
    protectHostNetworkAndSecondaryInterfaces: separately
  serviceSecurity:
    validateTlsServerIdentity: true
    useServiceToServiceAuthForSensitiveApps: true
    requireObjectAndTenantAuthorization: true
  operations:
    protectCniAgentsAndControllers: true
    verifyAgentHealth: true
    captureFlowVerdicts: where-supported
    correlateDnsServiceAndNetworkFailures: true
    auditPolicyAndLabelChanges: true
    testSameNodeAndCrossNode: true
    testServiceAndDirectPodPaths: true
    testIpv4AndIpv6: when-enabled
    testIngressEgressAndExternalTraffic: true
  governance:
    changeApprovalForCniOrServiceMode: true
    testExtendedPolicyPortability: true
    expireTemporaryExceptions: true
    maintainRollbackPlan: true
~~~

### 23.1. Do Not Confuse an Intent Model with an Enforcement Engine

A line like **requireNetworkPolicyEnforcementEvidence: true** does not make a policy enforced. Implementers must translate requirements into:

- Appropriate CRD/API policies.
- Protected workload/network labels.
- Running CNI/policy controllers/agents programming the dataplane.
- Coordinated network/cloud firewalls for paths outside standard scope.
- Test verdicts and application logs at source/destination.

### 23.2. Defining Policy Ownership

Every policy should record at least **namespace, owner, purpose, target Pod labels, allowed peers/ports, expiration if temporary, ticket, version, and test evidence**. Do not leave a policy named "allow-temp" in place indefinitely with nobody knowing which sources it permits.

## 24. Layered Troubleshooting: Is CNI or NetworkPolicy Causing the Failure?

**This procedure applies only on authorized clusters**, prioritizing read-only observation and bounded test traffic. Do not remove policies, disable CNI agents, or alter production nodes solely for testing.

### Step 1 – Record the Exact Flow

Simulated example:

~~~text
Source:       checkout Pod, namespace shop, node-01
Destination:  orders-api Service, namespace payments
Protocol:     TCP
Port:         8443
DNS name:     orders-api.payments.svc.cluster.local
Expected:     ALLOW only from app=checkout in namespace shop
Observed:     DNS resolves, TCP connection times out
Environment:  authorized lab
~~~

Note that **successful DNS resolution** shows one step succeeded, not the policy outcome for TCP packets.

### Step 2 – Inspect Pod/Service Objects

~~~bash
# Observe authorized objects; replace Pod/namespace names per lab.
kubectl -n shop get pods -o wide --show-labels
kubectl -n payments get pods -o wide --show-labels
kubectl -n payments get service orders-api -o wide
kubectl -n payments get endpointslice -l kubernetes.io/service-name=orders-api
~~~

Inspect **Pod labels, Pod IP, node placement, Service IP, port, targetPort, endpoints, and readiness**. A Service with no ready endpoints must not be "fixed" by loosening NetworkPolicy.

### Step 3 – Inspect Relevant NetworkPolicies

~~~bash
kubectl -n shop get networkpolicy -o yaml
kubectl -n payments get networkpolicy -o yaml
kubectl get namespace shop --show-labels
kubectl get namespace payments --show-labels
~~~

**Inspect every policy selecting the Pod**, not just the most recently modified policy. Cross-check AND/OR logic of peer items, ports/protocols, and namespace selectors.

### Step 4 – Confirm the Enforcing CNI/Policy Engine

Check the cluster inventory maintained by the platform team to confirm **CNI version, agent/controller health, and policy engine mode**. You may inspect system pods for authorized objects, but **do not rely on one fixed label across all CNIs** since products/versions differ.

Do not assume **CNI agent Healthy** guarantees all policies are enforced; perform a deliberate deny test in the lab.

### Step 5 – Separate DNS, Service Dataplane, and Network Policy

1. Does the DNS name return the right **Service VIP/AAAA**?
2. Does the Service have healthy endpoints?
3. Can the Pod connect to the endpoint over an authorized direct path?
4. Do source and destination policies allow the relevant direction?
5. Is TCP permitted by host/cloud firewalls?
6. Which Service NAT, NodePort, proxy, or overlay path does traffic take?

If using a debug tool, use an **approved toolbox image** in the lab; never arbitrarily launch privileged Pods in production or install packages directly into application Pods.

### Step 6 – Correlate Network and Application Logs

Look for evidence such as **drop verdicts/policy identity/rule ID**, CNI agent errors, node flow records, and Service traces. Cross-check against **application listener/TLS logs** to distinguish blocked connections from application 401/403 responses.

### Step 7 – Check Host/IPv6/Alternate Paths

If only same-node Pod-to-Pod was tested, add **cross-node**, Service VIP, ingress LB, hostNetwork, and IPv6 where enabled. Special paths may handle NAT/policy differently.

### Step 8 – Make a Narrow Fix, Verify Allow and Deny

Fix only the **selector/egress/ingress rule** causing the issue; do not open all ports. Verify:

- Legitimate `checkout` calling Orders: **allow**.
- Pod outside `shop`/`checkout` calling Orders: **deny**.
- `checkout` calling an unlisted endpoint: **deny**.
- Required DNS/health/telemetry still works.
- TLS/application authorization has not been relaxed.

## 25. CNI Observability: Flow Logs, Verdicts, Metrics, and Audit

### 25.1. Why "No Deny Logs" Is Not Proof of an Allowlist

If Pod traffic **misses the policy hook**, the CNI agent is failing, logging is disabled, or flows take a different network path, the system may record no deny events. **Missing logs** can mean zero traffic, missing telemetry, or **loss of enforcement coverage**.

Data sources to correlate:

| Source | Typical Data | Limitations |
| --- | --- | --- |
| **CNI flow verdicts/monitoring** | Source/destination Pod/identity, port, allow/drop, policy/rule ID if supported | Depends on CNI/version/dataplane and sampling |
| **CNI agent/controller logs** | Policy programming, IPAM, routing, tunnel, and service mapping errors | May not log individual packets |
| **Kubernetes audit** | Who created/edited NetworkPolicy, Pods, labels, Services, CRDs | Does not itself prove traffic was blocked |
| **Service/EndpointSlice state** | Endpoint readiness, Service IP, port/targetPort | Does not report policy verdicts |
| **Cloud flow/firewall logs** | IP/port, flow result in cloud network | Overlays may hide Pod IPs inside tunnels |
| **DNS logs/CoreDNS** | Queried names, RCODE, latency, upstream errors per config | Does not see bypass resolvers/DoH |
| **Proxy/Ingress/WAF** | HTTP host/path, rules, responses, client context where present | Only covers flows traversing the proxy |
| **Application/TLS logs** | Request ID, TLS identity, status, user/tenant decisions | May not see packets dropped before reaching the app |
| **Host/EDR telemetry** | Process network behavior, node threats | Visibility and coverage depend on the agent |

### 25.2. Synthetic Log: Egress/Ingress Policy Blocking Unauthorized Pod

~~~json
{
  "timestamp": "2026-11-28T21:05:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "kubernetes_network_policy_verdict",
  "cni_mode": "policy-enabled-lab",
  "source": {
    "namespace": "shop",
    "pod": "unapproved-client-01",
    "labels": {"app": "debug-client"},
    "node": "lab-node-01",
    "pod_ip": "10.244.1.31"
  },
  "destination": {
    "namespace": "payments",
    "pod": "orders-api-01",
    "pod_ip": "10.244.2.17",
    "port": 8443,
    "protocol": "TCP"
  },
  "policy_direction": "ingress",
  "decision": "drop",
  "rule_context": "orders-from-approved-checkout",
  "reason": "source-selector-not-allowed",
  "application_received_request": false
}
~~~

This is **synthetic data**, not a specific CNI's schema. Some products lack a **rule_context** field or do not fully observe the destination Pod after Service NAT. Showing a drop at the ingress policy while the Pod receives no request provides stronger evidence than relying on client timeouts alone.

### 25.3. Synthetic Log: Policy Agent Failing to Program the Dataplane

~~~json
{
  "timestamp": "2026-11-28T21:08:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "cni_policy_reconciliation_error",
  "node": "lab-node-03",
  "policy": "default-deny-all",
  "namespace": "data",
  "desired_version": "network-policy-2026-11-28-04",
  "observed_version": "network-policy-2026-11-28-02",
  "reason": "dataplane-programming-failed",
  "impact": "enforcement-state-not-verified",
  "action": "quarantine-and-validate-node-before-trusting-policy"
}
~~~

**You cannot assume every CNI fails open when rule programming errors occur.** Some solutions may drop traffic, retain the old policy, or behave differently by mode. The log illustrates **an uncertainty requiring investigation**, not a universal fail mode across all products.

### 25.4. Synthetic Log: Same Pod, Different Service Translation Context

~~~json
{
  "timestamp": "2026-11-28T21:10:00+07:00",
  "dataset": "synthetic-training-event",
  "request_id": "lab-service-req-027",
  "source_pod": "checkout-01",
  "service_ip": "10.96.0.20",
  "service_port": 8443,
  "selected_endpoint_ip": "10.244.2.17",
  "selected_endpoint_port": 8443,
  "network_policy_decision": "allow",
  "tls_server_identity_validation": "pass",
  "application_status": 403,
  "interpretation": "network-allowed-but-application-authorization-denied"
}
~~~

This example separates **network policy allowing the connection** from **application authorization rejecting it**. An HTTP 403 here is not evidence of a CNI failure.

### 25.5. Metrics to Monitor

- Number of nodes with **CNI agent ready**, policy reconciliation success/failure, and node coverage.
- Utilization of **Pod IP/IPAM pools**, address exhaustion, orphan allocations, and ADD/DEL errors.
- **Policy drop/allow** rates by namespace/service/port (where provided).
- **Same-node vs. cross-node** latency, packet drops, tunnel health, and MTU/fragmentation issues.
- **Service VIP → endpoints** mapping/connection failures, kube-proxy or dataplane health.
- DNS timeouts/NXDOMAIN/SERVFAIL and DNS egress denies.
- Unusual changes in **hostNetwork, NodePort, LoadBalancer, namespace/Pod labels**.
- IPv4/IPv6 coverage, cloud network paths, and return-route failures.
- Rule/config drift and count of overdue **temporary allow exceptions**.
- API/TLS/identity failure rates to avoid blaming every failure on CNI.

### 25.6. Protecting Logs and Privacy

Flow logs may contain IPs, labels, service names, network destinations, hostnames, and access timestamps. Appropriate **IAM/RBAC, retention, access audit, redaction, and encryption** must be applied. Never collect Bearer tokens, private keys, or sensitive request payloads solely to investigate policy issues.

## 26. Lab Test Matrix for CNI and NetworkPolicy

**Scope:** authorized clusters and network routes. Do not apply stress/flood loads to production CNI, do not alter node routes/iptables/eBPF maps on operational machines just to prove denies, and do not access third parties outside approved targets.

### 26.1. Test Cases

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T-01 | Pod A and Pod B on same node, no isolation in lab | Connects per topology and service readiness |
| T-02 | Pod A/B on different nodes with valid route/tunnel | Pod-to-Pod reachability as designed |
| T-03 | Service FQDN DNS returns valid ClusterIP | DNS succeeds, tested independently of TCP |
| T-04 | Service VIP connects to ready endpoint | Application connection succeeds when policy permits |
| T-05 | `payments` namespace uses ingress default deny in lab | Client without allow is blocked |
| T-06 | `app=checkout` in `shop` calls Orders TCP 8443 | Allowed per approved ingress/egress rules |
| T-07 | Pod in `shop` with `app=debug-client` calls Orders TCP 8443 | Denied, does not match source selector |
| T-08 | `app=checkout` in `dev` namespace calls Orders | Denied if only `shop` is permitted |
| T-09 | `app=checkout` calls Orders on disallowed TCP port | Denied |
| T-10 | `checkout` egress-isolated without DNS egress | DNS blocked by policy; do not conclude CoreDNS is unhealthy |
| T-11 | `checkout` has DNS allow UDP/TCP 53 to right resolver | DNS succeeds; other app ports can still deny |
| T-12 | DNS Pod label/namespace differs from manifest assumption | Policy must be adjusted to match actual config and tested |
| T-13 | NodeLocal DNSCache enabled in lab | DNS path and host/policy handling work properly |
| T-14 | Two policies select the Pod: one broad allow, one narrow allow | Union-of-allow behavior confirmed; do not assume priority deny |
| T-15 | Peer AND in one item: `shop` namespace + `app=checkout` | Only sources matching both are permitted |
| T-16 | Peer OR across two separate items | Test detects broader scope than intended |
| T-17 | `ipBlock` egress to approved lab CIDR | Proper allow/except per implementation and NAT path |
| T-18 | Service VIP/DNAT and direct Pod-IP destination | Outcomes explained by actual dataplane |
| T-19 | Hairpin/same-node traffic to Service | Connectivity and policy verdict match expectation |
| T-20 | Pod → node/host endpoint in lab | Host path tested separately, not relying solely on default deny |
| T-21 | `hostNetwork`/`hostPort` Pod authorized for lab test | Host firewall/CNI host policy and exposure evaluated |
| T-22 | Internet → LoadBalancer/Ingress → backend | Only approved public path works; backend enforces auth |
| T-23 | NodePort/alternate LB bypassing ingress if present in lab | Detected and restricted per cloud/network policy |
| T-24 | App-to-DB TCP 5432 from correct role workload | Allowed at network; DB auth still required |
| T-25 | Dev Pod or wrong-role workload to production DB | Denied, logged at enforcement point |
| T-26 | Pod → external Internet via SNAT | Both egress policy and cloud firewall align |
| T-27 | IPv4/IPv6 Service/Pod on dual-stack cluster | Both address families tested separately |
| T-28 | CNI agent fails on one node in isolated lab | Alert and fail mode observed/recorded, not generalized |
| T-29 | Pod IP pool nearing exhaustion in lab node pool | Alert/quota observed, not confused with policy deny |
| T-30 | Switch overlay → direct or replace CNI in staging | Positive and negative tests preserve parity per design |
| T-31 | CNI extended FQDN/L7 policy enabled in supported lab | Behavior matches version, not mistaken for standard API |
| T-32 | Policy selector by Pod/namespace labels modified illicitly in lab | Admission/RBAC/audit detects; traffic does not open unintendedly |
| T-33 | HTTPS to API has network allow but access token lacks scope | Application rejects, not attributed to network |
| T-34 | Pod to cloud private endpoint with insufficient IAM permissions | Network can reach endpoint, resource action denied |
| T-35 | Zonal Node/CNI agent failure and recovery test | No new fail-open path created; logs/metrics complete |

### 26.2. Evidence to Retain

1. **Environment/test authorization, source/destination**, Pod/namespace/node, and labels.
2. **CNI name/version/dataplane mode, IPAM, Kubernetes version**, policy engine status.
3. **Applicable NetworkPolicy/CRDs**, rule ID/config version, other policies selecting the same Pod.
4. **DNS name, Service VIP, EndpointSlice/Pod IP, TCP port**, IPv4/IPv6.
5. **Ingress and egress policy verdicts**, source identity/NAT context per tool support.
6. **Routes/MTU/host/cloud firewalls** if traffic crosses nodes or goes to the Internet.
7. **TLS/API authorization outcomes**, to avoid equating network allow with application permission.
8. **Pass/fail**, execution time, impact on legitimate requests, and rollback.

### 26.3. Why HTTP 200 Does Not Prove Isolation

If you only test legitimate `checkout` and observe HTTP 200, the system may be **allow-all**, or a broad policy may allow every client. You must test an **unauthorized Pod** along the same Service and port; that request must be blocked at the right layer and never reach the backend.

### 26.4. Why a Timeout Does Not Prove a Rule Denied It

A timeout can result from missing routes, CoreDNS failure, a Service with no endpoints, MTU issues, node outages, or a non-listening target. **You need flow verdicts, routing/endpoint evidence, and application logs** to prove the intended policy is enforcing.

### 26.5. Testing Boundaries

Do not run broad scans or test from unauthorized sources. For negative tests, prefer **one or a few bounded connections** and synthetic logs; do not perform flooding, exhaustion, or improper production dataplane edits.

## 27. Runbook: NetworkPolicy No Longer Blocks After CNI Change

**Scenario:** After changing the dataplane mode on a node pool, the `checkout` application can still call Orders API, but an unauthorized test Pod can also connect to Orders API over TCP 8443. The NetworkPolicies still exist in Kubernetes and reading the manifests reports no errors.

### 27.1. Initial Triage

This is a **suspected loss of network isolation**. Do not immediately assume the cluster is compromised, but reduce risk by treating **passing positive tests combined with failing negative tests** as a sign that policy may not be properly enforced.

### 27.2. Step 1 – Preserve Evidence

Record:

- Timestamp of the CNI change, before/after versions and modes.
- Namespace/Pod/node of the legitimate source and the prohibited source.
- Service VIP, Pod endpoint, IP family, ingress path, and port.
- All related **NetworkPolicy/extended policies**, policy config versions.
- Agent/controller health, errors, and CNI flow verdicts.
- Cloud firewall/host routing/Service dataplane logs if flows traverse those layers.

Ensure logs do not contain credentials; do not read or record secrets unnecessarily.

### 27.3. Step 2 – Verify Policies Select the Right Pods

1. Check **actual labels** of backend and client.
2. Check whether **namespaceSelector AND podSelector** are inside the same peer item.
3. Read **all policies** selecting the backend: is a broader allow rule present?
4. Read the client's egress policies; a broad allow may permit outbound traffic, yet the backend must still enforce ingress isolation when selected.
5. Cross-check **network policy modes/CRDs** on the new CNI: were any rules ignored during the switch?

If the issue stems from modified selectors, tighten the selector and verify logs; do not blame the CNI upgrade.

### 27.4. Step 3 – Inspect Engine and Dataplane

- Are the agent/daemonset ready on **both source and destination nodes**?
- Has policy reconciliation succeeded, or is it pending/erroring?
- Is the expected **iptables/nftables/eBPF/OVS hook** handling the flow in the new mode? Use platform-team-supported tools; do not manually edit node configs.
- Did Service proxy mode switch from kube-proxy to replacement or vice versa?
- Is there a difference between **ClusterIP traffic, direct Pod IP, and same-node/cross-node**?
- Is a `hostNetwork`/NodePort/secondary network path unprotected as expected?
- Was the source IP NATted, causing CIDR/identity rules to evaluate differently?

**A CNI agent running without errors does not guarantee all rules are installed properly.** Check **observable verdicts and negative tests**.

### 27.5. Step 4 – Containment

Following approved incident/change procedures:

- Pause rollout of the new CNI/dataplane to other node pools.
- Restrict traffic to sensitive resources at an **appropriate independent control point** if feasible (cloud firewall/service mesh auth/endpoint policy).
- Do not disable application TLS/mTLS/authorization; this is the remaining line of defense.
- If an unchanged node pool still enforces policies, consider migrating workloads via a supported operational procedure; assess IPAM/data availability risks first.
- Avoid arbitrarily deleting CNI resources, editing eBPF maps, or running direct `iptables` commands on production nodes.

### 27.6. Step 5 – Verify Recovery

| Test | Expectation |
| --- | --- |
| Legitimate `checkout` → Orders TCP 8443 | Allow |
| Pod `app=debug-client` from `shop` → Orders | Deny on the proper ingress/policy path |
| Pod `app=checkout` from another namespace → Orders | Deny |
| `checkout` → required DNS | Allow |
| `checkout` → backend port other than 8443 | Deny if unapproved |
| Internet/NodePort/bypass path → Orders | Governed by separate cloud+ingress policies, not unintentionally open |
| T-01/T-02 same-node/cross-node | Consistent results |
| Enabled IPv4/IPv6 | No secondary access path exists |
| TLS/API auth | Continues to verify full caller permissions |

### 27.7. Step 6 – Root Cause and Prevention

Summarize root cause: **inactive policy controller**, changed hook, label/rule mismatch, incompatible CNI-specific CRDs, Service NAT path, hostNetwork path, or unexpected IPAM/routing behavior. Add **migration acceptance tests** so every CNI or dataplane change requires **negative-test gating**, not just ready Pods and request success rates.

## 28. Composite Case Study: Valid Policy YAML Yet Backend Remains Exposed

A company has three namespaces:

- **shop**: checkout frontend.
- **payments**: Orders API.
- **data**: PostgreSQL and services holding sensitive data.

Security requirements: only `checkout` in `shop` may call Orders API TCP 8443; only Orders API may connect to PostgreSQL TCP 5432; Internet traffic enters only through gateway/WAF.

The team deploys a CNI supporting NetworkPolicy and applies an ingress rule in `payments`. In staging, `checkout` requests succeed. However, testing from a debug Pod in `shop` can also call Orders API. At the same time, the database has an unremoved legacy LoadBalancer.

### 28.1. First Issue: Overly Broad Peer Structure

A rule was written as follows:

~~~yaml
# ANTI-PATTERN: Two peer items create OR, not AND.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: shop
  - podSelector:
      matchLabels:
        app: checkout
~~~

This can permit **any Pod from shop** or a `checkout` Pod in the policy's own namespace. To allow only `checkout` in `shop`, combine `namespaceSelector` and `podSelector` into **the same peer item** as in Section 11.

### 28.2. Second Issue: Remaining Public Path

The database was exposed via a **legacy LoadBalancer**, allowing traffic to arrive along a path not passing through the expected controlled ingress. Having a NetworkPolicy on Orders API does not automatically block a public path to the database.

You must inventory Service types, cloud LBs, public IPv4/IPv6, NodePorts, firewalls, Ingress/Gateway mappings, and database authentication. **Do not conclude data was read solely from the existence of a public LB**; check reachability, listeners, and database audit logs.

### 28.3. Third Issue: Missing Policy at the Data Tier

Suppose the `data` namespace lacks proper **ingress isolation** and Orders API still uses overly broad shared database credentials. When another Pod is routed to the database, it can attempt connections without going through Orders API.

Defenses:

1. Data-tier NetworkPolicy allowing only approved source Pods to TCP 5432.
2. Cloud/network firewalls blocking public access and bypass paths.
3. PostgreSQL authentication, TLS, and database permissions scoped per workload.
4. Workload identity/secret management and access auditing.
5. Negative tests for unauthorized Pods and external paths.

### 28.4. Defense Diagram After Remediation

~~~mermaid
flowchart LR
    PUB["Internet"] -->|"Approved public HTTPS"| EDGE["Gateway / WAF"]
    EDGE -->|"Approved route"| CHECK["checkout / shop"]
    CHECK -->|"TCP 8443; matching namespace AND Pod labels"| ORD["orders-api / payments"]
    ORD -->|"TCP 5432; dedicated app role"| DB[("PostgreSQL / data")]
    PUB -. "Deny direct public LB/NodePort" .-> DB
    WRONG["debug-client / shop"] -. "NetworkPolicy deny" .-> ORD
    WRONG -. "NetworkPolicy deny" .-> DB
    ORD -. "mTLS + application authorization" .-> DB
~~~

### 28.5. Acceptance Criteria

- Policy matcher selects only **app=checkout in shop**, excluding other Pods.
- No broad allow exists in another NetworkPolicy that defeats the goal.
- CNI enforces consistently across same-node/cross-node, via Service VIP and direct Pod IP as designed.
- The database is not exposed directly to the Internet and has separate NetworkPolicy/app auth.
- The API still verifies **TLS identity and business authorization**; never trusts Pod labels as user identity.
- Flow logs and app/DB audit logs provide sufficient evidence when a request is denied or access succeeds.

**Takeaway:** syntactically valid YAML, a succeeding request, and a policy-capable CNI are only individual conditions. A **security boundary** requires combining correct policy, real enforcement, and coverage across all entry/exit paths.

## 29. Common Misconceptions and Self-Check Questions

### 29.1. Common Misconceptions

| Misconception | Impact | Correct Practice |
| --- | --- | --- |
| "CNI plugins always enforce NetworkPolicy" | Cluster has connectivity without isolation | Verify the policy engine and run negative tests |
| "Apply success proves deny" | K8s stores the object while dataplane does not enforce | Check flow verdicts and test |
| "Only ingress allow matters; egress isolation is unimportant" | Workloads can initiate connections to unintended targets | Review both directions against the threat model |
| "Two peer items mean AND" | Rule is broader than intended | Merge `namespaceSelector` and `podSelector` into one peer item |
| "A narrow policy overrides a broad allow policy" | Flow remains permitted by another policy | Inspect the union of standard policies; remove redundant allows |
| "Default-deny-all blocks node/host too in every CNI" | Host bypass or unexpected admin reachability | Control host networking and node/cloud firewalls |
| "Label app=admin is a trusted identity" | Changing labels can open connections | Protect labels with RBAC/admission and use mTLS |
| "Having ClusterIP means having isolation" | Service discovery/routing does not grant authorization | NetworkPolicy + application auth |
| "iptables always holds all rules" | Overlooks eBPF/OVS/other dataplanes | Identify actual packet path and CNI tools |
| "eBPF automatically decrypts HTTPS for L7" | Relying on undeployed capabilities | Check actual TLS termination/L7 proxy |
| "Overlay makes cloud firewalls see Pod IPs" | Wrong vantage point and allowlisting | Understand encapsulation and CNI-level logs |
| "ipBlock always checks Service VIP before DNAT" | Policy is non-portable across modes | Test actual NAT/Service semantics |
| "DNS UDP/53 alone is sufficient" | TCP fallback/NodeLocal DNS gets blocked | Verify actual DNS path and protocol |
| "Standard NetworkPolicy has an FQDN allowlist" | Misses DNS bypass/IP changes | Use supported CNI extension/egress proxy |
| "Blocking IPv4 means blocking IPv6" | Alternate-family bypass | Test dual-stack policies/firewalls |
| "HostNetwork Pods isolate like regular Pods" | Node path is insufficiently protected | Host-specific security controls |
| "NodePort is safe because Ingress exists" | Bypass path around WAF/gateway | Inventory routes, cloud firewalls, and LBs |
| "Healthy service means policy is enforced" | Availability masks isolation gaps | Mandatory negative tests |
| "HTTP 403 means NetworkPolicy blocked it" | Backend/gateway may return 403 | Inspect flow verdicts and app logs |
| "Replacing CNI leaves old policies unaffected" | Extensions/NAT/host semantics differ | Migration parity testing and rollback |
| "When Pod IPs change, update IP allowlists" | Policy breaks easily after scaling | Managed Pod/namespace selectors |
| "Private endpoint means data permission" | Wrong IAM/resource authorization | Network + IAM + TLS + app checks |

### 29.2. Question 1 – Does the CNI Specification Require NetworkPolicy?

**Hint:** No. CNI defines a container network configuration interface; enforcing Kubernetes NetworkPolicy requires a corresponding network/policy implementation.

### 29.3. Question 2 – Why Does a Succeeding Pod-to-Pod Connection Not Prove Network Isolation?

**Hint:** Policy may not exist, the agent may not be enforcing, or a broad allow may apply. You must test denial using an unauthorized Pod.

### 29.4. Question 3 – If One NetworkPolicy Correctly Allows checkout While Another Allows the Whole Namespace, What Happens?

**Hint:** Standard policies additively unite allowed flows; there is no priority deny in the standard API to override it.

### 29.5. Question 4 – Where Must namespaceSelector + podSelector Be Placed?

**Hint:** In the same peer item to create AND. Two separate items mean OR.

### 29.6. Question 5 – Is Flannel Providing Pod Networking Enough to Claim NetworkPolicy Protection?

**Hint:** No. Verify whether another policy engine/paired CNI solution exists and test enforcement.

### 29.7. Question 6 – Why Does Overlay CNI Mode Affect Cloud Firewall Visibility?

**Hint:** Underlay cloud firewalls may only see packets between nodes/tunnel endpoints instead of inner Pod IPs/ports.

### 29.8. Question 7 – Why Do NAT/Service VIPs Make ipBlock Behavior Implementation-Dependent?

**Hint:** Policy hooks may sit before/after translation, and CNIs identify endpoints/services in different ways.

### 29.9. Question 8 – An Egress-Isolated Pod Suddenly Cannot Call Service Names. Should You Open All Egress?

**Hint:** No. Check the actual resolver, UDP/TCP 53, CoreDNS/NodeLocal, policies, and the CNI dataplane.

### 29.10. Question 9 – Do ServiceAccount and Pod Labels Automatically Prove a User Is Authorized to Read Data?

**Hint:** No. You need TLS/workload identity and application authorization.

### 29.11. Question 10 – Why Does Standard NetworkPolicy Not Fully Protect hostNetwork and NodePort?

**Hint:** Host/node paths and Service translation have semantics varying by CNI, cloud, and proxy; additional host/cloud/ingress controls are needed.

### 29.12. Question 11 – When Switching a CNI from iptables to an eBPF Dataplane, What Must Be Retested?

**Hint:** Standard/extended policies, Service VIP, NAT, host paths, cross-node, DNS, IPv6, flow visibility, and negative cases.

### 29.13. Question 12 – Why Is Timed-Out Traffic Insufficient to Prove NetworkPolicy Deny?

**Hint:** Routes, IPAM, DNS, Service endpoints, MTU, host firewalls, or the listener can all cause connection failures.

### 29.14. Architecture Design Exercise

A Kubernetes cluster has **namespaces shop, payments, data, monitoring, and kube-system**; workloads include `checkout`, `orders-api`, `billing-api`, PostgreSQL, and CoreDNS. The cluster runs on the cloud with a public ingress gateway, NodeLocal DNSCache, and a managed storage service via a private endpoint.

Complete the following:

1. Draw **Pod → CNI/IPAM → node/overlay/direct dataplane → Service VIP → endpoint** and mark where policies can enforce.
2. Identify CNI version/mode, NetworkPolicy engine, and **hostNetwork/NodePort/IPv6** exceptions to inspect.
3. Build a matrix of **source → destination → port → ingress/egress policy → TLS/service identity → application authorization**.
4. Write a **default-deny ingress/egress** for the `data` namespace under controlled rollout.
5. Write an allow rule permitting only **app=orders-api in payments** to connect to PostgreSQL TCP 5432 in the `data` namespace.
6. Write appropriate allow egress for `checkout` to call `orders-api` TCP 8443 and query cluster DNS through the actual endpoint.
7. Explain AND/OR between `namespaceSelector` and `podSelector`, and write a negative test detecting an overly broad OR.
8. Point out **ipBlock** limitations and how Service NAT or cloud SNAT affects policy/log interpretation.
9. Design the path from a Pod to the **private storage endpoint**, combining NetworkPolicy/egress controls, IAM, and TLS.
10. Design **host/NodePort/LoadBalancer protection** so Internet traffic cannot bypass the public ingress gateway.
11. Create at least **ten positive/negative tests** across same-node, cross-node, Service VIP, DNS, NodeLocal, egress, IPv6, and cloud LB.
12. Propose observability across flow verdicts, Kubernetes audit, CNI agent logs, and application authorization during incidents.
13. Build a **CNI replacement plan with acceptance gates**, canary, and rollback based on deny outcomes, not just request success.
14. Write a runbook for when a debug Pod can call Orders API after an ingress policy has been deployed.

**Pass criteria:** the cluster has network paths permitting legitimate business flows, while unauthorized sources **cannot connect** to sensitive ports; all conclusions have **evidence from both policy and dataplane**, and the API continues performing independent authentication/authorization.

## 30. Key Takeaways

- **CNI provides the container network configuration mechanism; NetworkPolicy enforcement is not an automatic guarantee of every CNI.**
- **Pod IPs, IPAM, veth, overlay/direct routing, Service proxies, NAT, and eBPF/iptables/OVS** can change the packet path and where policy is evaluated.
- **Standard NetworkPolicy is L3/L4 allow-based and policies unite additively**; default deny is only meaningful within the scope of an actually enforcing engine.
- **namespaceSelector and podSelector in the same peer item mean AND; separating them into distinct peer items means OR.**
- **Ingress and egress isolation must be considered on both sides**; DNS, node/host, kube-system, and service dependencies must be verified against the real topology.
- **ipBlock, Service VIP, NodePort, hostNetwork, and IPv6 have portability limits**; NAT, cloud firewalls, and CNI-specific behavior must be checked.
- **Extended policies such as FQDN/L7/host protection depend on CNI/version**, and are not default features of the Kubernetes NetworkPolicy API.
- **Labels/service accounts do not replace TLS/mTLS workload identity or application authorization**; a Pod permitted on the network does not automatically have permission to read data.
- **Missing deny flows or HTTP 200 responses do not prove isolation**; both allow and deny must be tested at the proper enforcement point.
- **Changing CNI/dataplane must be treated as a major security change**, with a migration matrix, canary, coverage monitoring, and rollback.
- **Implementing least privilege must go alongside RBAC/admission, policy-as-code, auditing, cloud networking, and monitoring** to protect both configuration and runtime.
- **Test only in authorized environments**, collect logs/flow verdicts, and ensure unauthorized sources are blocked while legitimate flows keep working.
