# NetworkPolicy and CNI Support Requirements

> **Context:** This lesson belongs to the **Pod Protection** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across workload build, distribution, and runtime—from image design, vulnerability scanning, SBOM, and registry protection to Linux privileges, secrets, Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on using **Kubernetes NetworkPolicy** to restrict Pod ingress/egress traffic, while identifying why a policy only takes effect when the cluster's network implementation/CNI supports and enforces it.

**Key principle:** A `NetworkPolicy` resource accepted by the API server **does not mean traffic is already blocked**. Kubernetes defines the NetworkPolicy API and semantics; the dataplane/network plugin must implement enforcement. If the CNI or network provider does not support NetworkPolicy, creating a policy may cause no network change whatsoever. A secure design must simultaneously verify **a correct policy, CNI support, policy programming on nodes, and passing actual allowed/denied tests**.

> **Safety scope:** The namespaces, IPs, domains, labels, images, and services in this lesson are illustrative data. Only test on an authorized sandbox cluster. Do not apply default-deny directly to a production namespace without an inventory of dependencies, canary/rollback, and verified administrative/monitoring paths. Do not use `0.0.0.0/0` or `::/0` as a workaround when you do not understand the traffic path.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain that NetworkPolicy controls **L3/L4 traffic** to/from Pods and what standard policies do not control.
2. Understand **default allow**, **ingress/egress isolation**, **additive allow rules**, and the absence of deny/priority rules in the standard NetworkPolicy API.
3. Write policies selecting Pods using `podSelector`, `namespaceSelector`, combined selectors, `ipBlock`, ports, and protocols.
4. Design default-deny ingress/egress and allowlists by namespace, app labels, DNS, backend/API, and external dependencies.
5. Distinguish traffic between Pods, Services, nodes, hostNetwork Pods, LoadBalancer/NodePort, and external IPs; understand how NAT/connection tracking can affect observed peers.
6. Explain that the CNI/network provider must support NetworkPolicy enforcement; distinguish CNI plugin, IPAM, dataplane, policy engine, and service mesh.
7. Check feature support/version/installation mode of Calico, Cilium, Antrea, or cloud-managed CNIs used by the cluster.
8. Identify standard limitations such as FQDN filtering, HTTP path/user identity, host traffic, and implementation-dependent protocols/features.
9. Roll out policies incrementally, observe policy propagation and logs/flow records, and troubleshoot without over-opening permissions.
10. Write negative tests proving traffic outside the allowlist is blocked and positive tests proving the application still works.
11. Integrate NetworkPolicy with Pod Security, service identity, mTLS, ingress controller, egress gateway, DNS, and runtime monitoring.
12. Build checklists, runbooks, and evidence to accept network policies for container workloads.

## 2. Opening Scenario: Policy Exists in API, Yet Pods Can Still Connect

A team creates a policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

They expect all Pods in the `orders` namespace to have all ingress and egress blocked. `kubectl apply` returns success, the resource appears in `kubectl get networkpolicy`, yet Pods can still connect to other workloads and the internet.

**There may be multiple causes:**

- The CNI/network provider does not implement Kubernetes NetworkPolicy.
- The cluster uses a network mode/feature configuration that does not enable policy enforcement.
- The policy selector does not match actual Pods or the Pods run in another namespace.
- The test traverses a traffic path not handled as expected by the implementation (hostNetwork, node-local, host endpoint, NAT).
- Another policy allows the traffic (standard NetworkPolicy allow rules are additive).
- Existing flows/conntrack/policy propagation cause observed results not to update as expected.

**You cannot conclude from `kubectl apply` alone that a firewall is active.** You must identify the CNI, feature mode, and effective labels/selectors, then test from controlled sources.

## 3. Traffic Model and Where NetworkPolicy Sits

~~~mermaid
flowchart LR
  SRC["Source Pod / External Client"] --> IN["Node network / CNI dataplane"]
  IN --> NPIN["Destination Pod ingress policy"]
  NPIN --> APP["Application container"]
  APP --> NPOUT["Source Pod egress policy"]
  NPOUT --> CNI["CNI / routing / service dataplane"]
  CNI --> DST["Destination Pod / External service"]
  DNS["DNS resolver / CoreDNS / NodeLocal DNS"] --> APP
  NPIN -. "Policy API alone does not enforce" .-> API["Kubernetes NetworkPolicy object"]
  API -. "plugin must implement" .-> CNI
~~~

### 3.1. What Is NetworkPolicy?

`NetworkPolicy` is a Kubernetes API resource in `networking.k8s.io/v1` used to specify **which Pods are isolated for ingress and/or egress**, then declare allowed peers/ports. Policies are namespaced and select Pods by labels.

### 3.2. What Does Standard NetworkPolicy Control?

- **Ingress:** Traffic entering selected Pods, by source peers and destination ports.
- **Egress:** Traffic leaving selected Pods, by destination peers and destination ports.
- **Peer:** Pod selectors, namespace selectors, or IP blocks.
- **Port/protocol:** Primarily TCP, UDP, and SCTP according to API/implementation support.

### 3.3. Standard NetworkPolicy Is Not a General-Purpose Firewall

Standard NetworkPolicy **does not define**:

- HTTP URL/path, method, header, JWT claim, or user identity.
- FQDN/domain allowlists in the standard API.
- TLS/mTLS encryption or service identity verification.
- Rules based on processes/containers inside a Pod.
- A node-wide host firewall policy for all processes.
- An arbitrary deny rule/priority order like some firewall vendors.
- Protection for data already read by the app or prevention of application-layer exfiltration.

To control L7, FQDN, host endpoints, identity-aware access, or policy priority, you need complementary solutions such as a service mesh, API gateway, egress proxy, host firewall, or vendor-specific network policy. Those features have their own semantics and should not be attributed to standard Kubernetes NetworkPolicy.

## 4. CNI: Mandatory Requirement for NetworkPolicy to Take Effect

### 4.1. What Does CNI Do?

**Container Network Interface (CNI)** is an interface specification/plugin ecosystem for configuring network connectivity for container workloads. A Kubernetes network implementation typically includes components such as:

- CNI plugin and node agent: attach network interfaces/endpoints to Pods.
- IPAM: allocate/manage Pod IPs.
- Routing/overlay/underlay dataplane: deliver packets to the right node/Pod.
- Service load balancing: iptables/IPVS/eBPF or equivalent mechanisms.
- Network policy engine/dataplane: enforce allow/deny per Kubernetes NetworkPolicy or custom policy APIs.
- Observability: flow logs, counters, policy verdicts, and metrics.

**Simply because a cluster uses a CNI plugin does not automatically mean every NetworkPolicy feature is supported.** You need to check the exact network provider, version, mode, node agent, policy controller, and enabled features.

### 4.2. The API Server Is Not a Packet Filter

The Kubernetes API server stores/validates NetworkPolicy objects. A controller/plugin watches those objects and translates policies into dataplane rules. Actual packets are typically processed in the node/host network stack, eBPF dataplane, iptables/nftables, or provider-specific mechanisms.

~~~text
kubectl apply NetworkPolicy
          |
          v
Kubernetes API stores desired policy
          |
          v
CNI / policy controller watches object
          |
          v
Node agents program dataplane
          |
          v
Packet matches effective policy -> allow / drop
~~~

If the plugin does not watch or does not implement NetworkPolicy, the object can still exist in the API without restricting traffic.

### 4.3. CNI Spec and Kubernetes NetworkPolicy Are Two Separate Layers

The CNI specification focuses on how a plugin creates/configures network attachments; the Kubernetes NetworkPolicy API has its own semantics. Do not assume that **every CNI plugin conforming to the spec is required to implement NetworkPolicy**. NetworkPolicy support comes from the plugin/provider and integration configuration.

### 4.4. Questions That Must Be Answered Before Writing Policies

1. Which network provider/CNI and version is the cluster running?
2. Is NetworkPolicy enforcement enabled, and in which node/cluster mode?
3. Does the plugin support Kubernetes `networking.k8s.io/v1` NetworkPolicy or only vendor-specific CRDs?
4. Does it support ingress, egress, namespace/pod selectors, IPBlock, SCTP, and `endPort`?
5. How are HostNetwork Pods, node traffic, LoadBalancer/NodePort, external traffic, and NAT handled?
6. Are there tools to inspect policy verdicts/flow logs and verify policies are programmed on nodes?
7. When an agent/plugin is down or a new node joins, how are policies restored?

### 4.5. Examples of Implementations

| Network implementation | NetworkPolicy support | What to verify |
|---|---|---|
| **Calico** | Supports Kubernetes NetworkPolicy and has its own policy APIs | Dataplane mode, Felix/node agent, eBPF/iptables, features/version |
| **Cilium** | Supports Kubernetes NetworkPolicy and extended CiliumNetworkPolicy/Clusterwide policies | Cilium mode, kube-proxy replacement, identity/host policies, and version |
| **Antrea** | Supports Kubernetes NetworkPolicy and Antrea-specific policies | Agent/controller health, feature gates, version, and traffic scope |
| **Cloud-managed CNI** | Depends on cloud provider, add-on, dataplane, and cluster version | Whether policy add-on/agent enablement, node restart, or new node pool is required |
| **Plugins providing Pod networking/IPAM only** | May not enforce NetworkPolicy | Must add a compatible plugin/policy engine or change network provider |

These examples represent implementation groups, **not a guarantee of uniform support across all versions/editions**. Some plugins can run alongside another CNI/IPAM or require dedicated configuration. Read official documentation for the exact version before changing production dataplanes.

### 4.6. Flannel and Policy Enforcement

Flannel is commonly used to provide Pod networking/overlay, but **Flannel alone should not be treated as a NetworkPolicy enforcement engine**. Some deployments pair Flannel with Calico or another policy engine. When inventory shows Flannel, determine whether a separate enforcement component is running; do not conclude from the CNI name alone.

## 5. Basic Semantics: Default Allow, Isolated When Selected

### 5.1. Default Behavior

In a namespace with no NetworkPolicy selecting a Pod, the Kubernetes NetworkPolicy model allows ingress and egress traffic for that Pod by default (aside from other cluster network controls).

A Pod becomes **ingress-isolated** when at least one policy applying to it specifies `policyTypes: [Ingress]`. Similarly, a Pod becomes **egress-isolated** when at least one applying policy specifies `policyTypes: [Egress]`.

### 5.2. Policies Apply by Pod Selector

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-api-ingress
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
~~~

This policy selects Pods with label `app=orders-api` in the `orders` namespace and isolates ingress; because there are no ingress allow rules, no source Pod is allowed by this ingress policy. The effective result still depends on the semantics of other NetworkPolicies (allow rules are additive).

### 5.3. Ingress and Egress Isolation Are Independent

| Policy type applied to Pod | What is isolated |
|---|---|
| `Ingress` | Connections entering the Pod |
| `Egress` | Connections leaving the Pod |
| Both | Both incoming and outgoing traffic |
| No policy selects the Pod | Default allow per NetworkPolicy model |

If a Pod is selected only by an ingress policy, egress may still be allowed by default. Do not infer that an ingress deny policy blocks outbound connections.

### 5.4. Namespace-Wide Default Deny

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

`podSelector: {}` selects all Pods in the **`orders` namespace**. This policy has no rules, so it isolates both ingress and egress of selected Pods. It can block DNS, metrics, service dependencies, webhook calls, external APIs, and application control/monitoring traffic. Apply only after preparing allowlists, tests, an owner, and rollback.

### 5.5. Allow Rules Are Additive

Standard NetworkPolicy has **additive allow semantics**. If a Pod is isolated, the allowed connections are the union of connections permitted by all NetworkPolicies selecting that Pod. There is no “first policy wins” order or deny rule in the standard API.

~~~text
Pod selected by:
  Policy A: allow ingress from frontend
  Policy B: allow ingress from monitoring
Effective allowed ingress = frontend UNION monitoring
Other sources = denied (if ingress isolated)
~~~

If Policy A allows traffic from a source and Policy B tries to “deny” that same source by omitting it from its allowlist, B cannot negate the permission granted by A. To change that, you must edit/remove the allow policy granting the permission, or use a policy engine with documented custom semantics.

## 6. Pod Selector, Namespace Selector, and Combining Conditions

### 6.1. `podSelector`

`podSelector` selects Pods in **the same namespace as the NetworkPolicy**:

~~~yaml
podSelector:
  matchLabels:
    app: orders-api
    tier: backend
~~~

Labels inside a single `matchLabels` map are combined with **AND**: the Pod must have `app=orders-api` **and** `tier=backend`.

### 6.2. `namespaceSelector`

~~~yaml
namespaceSelector:
  matchLabels:
    team: orders
    environment: production
~~~

This selector matches namespaces that have both labels above. It does not itself select a specific app inside that namespace; if a peer has only a namespace selector, all matching Pods in selected namespaces are peers under NetworkPolicy semantics.

### 6.3. Combining Namespace and Pod Selectors in the Same Peer

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
    podSelector:
      matchLabels:
        app: web
~~~

Two selectors placed inside **the same peer item** are combined with **AND**: only Pods with `app=web` inside namespaces labeled `team=frontend` are selected.

### 6.4. Two Separate Peer Items Are OR

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
  - podSelector:
      matchLabels:
        role: metrics
~~~

Two items in the `from` list are two peer alternatives (OR): allow Pods from the frontend namespace **or** Pods with `role=metrics` in the policy's namespace. YAML authors often confuse splitting selectors into two list items with combining them inside one item; the result can expose much broader traffic than intended.

### 6.5. Empty Selectors

| Selector | Meaning |
|---|---|
| `spec.podSelector: {}` | Selects all Pods in the policy's namespace |
| `namespaceSelector: {}` in a peer | Selects all namespaces |
| `podSelector: {}` in a peer, with no namespace selector | Selects all Pods in the policy's namespace |
| Namespace + Pod selector in the same peer | Selects matching Pods within matching namespaces |

Read YAML carefully and test with real labels. `podSelector: {}` at **`spec`** differs from `podSelector: {}` inside a **peer** with or without a namespace selector.

### 6.6. Labels Are Part of the Security Boundary

If an actor has permission to patch labels on a Pod or namespace, they can change which targets a policy selector matches. Namespace labels such as `team`, `environment`, and `trust-zone` must be governed; security-meaningful Pod labels should be protected via RBAC/admission. Do not rely on a workload-controlled label as the sole proof of trust.

## 7. Ingress: Allowing Only the Right Sources to the Right Pods

### 7.1. Example: Frontend → Orders API

Assume:

| Component | Namespace | Labels | Port |
|---|---|---|---|
| Web frontend | `frontend` | `app=web` | TCP 8443 |
| Orders API | `orders` | `app=orders-api` | TCP 8080 |
| Monitoring | `observability` | `app=prometheus` | TCP 9090 |

The policy below allows only frontend and monitoring to access the specified ports on orders API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: orders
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
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9090
~~~

`kubernetes.io/metadata.name` is a namespace label automatically set by Kubernetes in currently supported versions; verify your cluster version. You can also use platform-governed namespace labels such as `team=frontend`, provided RBAC/admission protects those labels.

### 7.2. How to Read a Rule

- `podSelector` under `spec`: **destination** Pods subject to the policy.
- `from`: source peers permitted to reach destination Pods.
- `ports`: destination port/protocol on destination Pods.
- Each item in `ingress` is one rule; rules are ORed.
- Items in `from` are also peer alternatives; selectors within **the same peer object** are combined with AND.

Omitting `from` allows all sources (still restricted by ports if present). Omitting `ports` allows all ports from the specified peers. Never omit fields just “to leave defaults” when a strict allowlist is required.

### 7.3. Allowing Ingress from the Same Namespace

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: trusted-worker
    ports:
      - protocol: TCP
        port: 8080
~~~

Because only `podSelector` is in the peer, the policy allows Pods labeled `app=trusted-worker` **in the `orders` namespace** (the policy's namespace). It does not match that label cluster-wide.

### 7.4. Allowing Ingress from Multiple Namespaces

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-to-orders: "true"
    ports:
      - protocol: TCP
        port: 8080
~~~

This policy allows **every Pod** in namespaces labeled `access-to-orders=true` to access port 8080. If only one specific app should be permitted, add `podSelector` inside the same peer object to narrow it.

### 7.5. Do Not Let Namespace Labels Become a “Backdoor”

If developers have permission to add `access-to-orders=true` to their namespaces, they can admit their entire namespace into the allowlist. Labels defining trust zones must only be modified by platform/security administrators; control `patch/update namespaces` and admission policies. Treat namespace label governance like firewall rule management.

## 8. Egress: Restricting Where Pods Can Connect Outbound

### 8.1. Example: Orders API May Only Call Database and DNS

Assume the database Pod is in namespace `data` with label `app=orders-db`, TCP port 5432; the DNS service may be CoreDNS in `kube-system`. Policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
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

This example must be adapted to your actual cluster: CoreDNS namespace/labels may differ; NodeLocal DNSCache may alter the packet path. Do not assume every cluster uses selector `k8s-app=kube-dns` or that DNS traffic always goes directly to CoreDNS Pods.

### 8.2. DNS Often Requires Both UDP and TCP

DNS commonly uses UDP 53 but can use TCP 53 (for example, large responses/truncation or certain resolver behaviors). Allowing only UDP can cause hard-to-diagnose failures. If the cluster uses DNS-over-TLS/HTTPS, node-local caches, or custom resolvers, ports/destinations differ and must follow the actual resolver path.

### 8.3. Default-Deny Egress Can Break Workload Connectivity

When a Pod is egress-isolated, only destinations/ports allowed by policies selecting it are permitted outbound. Commonly forgotten dependencies:

- DNS resolver.
- Database/cache/message broker.
- Internal APIs and service discovery.
- Object storage/secrets/identity endpoints.
- Telemetry, metrics, tracing, and log collectors.
- Webhooks, license servers, and update/config endpoints.
- Proxies, egress gateways, or service mesh control plane.

Inventory dependencies from application traces/flow logs and test before enforcing.

### 8.4. Default Deny Egress Independent of Ingress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

This policy only isolates egress for Pods in namespace `orders`. Ingress remains governed by other ingress policies or defaults to allow. If you want both, declare both policy types (or use the `default-deny-all` policy in Section 5).

### 8.5. Egress to External APIs

Standard NetworkPolicy has no FQDN peer. `ipBlock` only supports IP CIDRs. For external APIs with dynamic IPs/CDNs, CIDR allowlists may be too broad or brittle when IPs rotate. Options include:

1. An egress proxy/gateway with FQDN policy and TLS validation.
2. Vendor-specific FQDN policy if the plugin supports it with clear version/semantics.
3. Cloud firewall/security group/NAT gateway controls combined with NetworkPolicy.
4. Private endpoints/service endpoints to reduce public egress.

Do not use `0.0.0.0/0:443` to work around DNS/FQDN issues unless this is a decision with explicit risk acceptance.

## 9. ipBlock: Allowing CIDRs and NAT Traps

### 9.1. Example Allowing Egress to an External CIDR

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-partner-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-exporter
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.16/28
            except:
              - 203.0.113.24/32
      ports:
        - protocol: TCP
          port: 443
~~~

`203.0.113.0/24` is TEST-NET-3 reserved for documentation, not a real partner endpoint. `except` must lie within the declared CIDR. The rule above permits TCP 443 to the sample range, excluding one IP.

### 9.2. A Peer Selects Only One Kind

A peer in standard NetworkPolicy is one of:

- `podSelector` (optionally paired with `namespaceSelector`).
- `namespaceSelector`.
- `ipBlock`.

Do not combine `ipBlock` with `podSelector`/`namespaceSelector` inside the same peer object as an AND condition. To express other conditions, use appropriate peers/rules or policy extensions with explicit semantics.

### 9.3. NAT Changes the Observed IP

Across Kubernetes Services, NodePort, LoadBalancer, SNAT/DNAT, and cloud networking, the source/destination address seen by the policy engine may depend on **when policy is enforced relative to NAT** and on the CNI dataplane. Therefore, an `ipBlock` applied to external clients/sources may not always match the IP visible in application logs.

When testing:

1. Map the request path: external LB → node → Service → Pod or Pod → egress NAT → Internet.
2. Check documentation for whether the CNI enforces policy before or after Service DNAT/SNAT.
3. Inspect flow logs in both the policy dataplane and the application.
4. Test source IPs in a sandbox along the real network path.

### 9.4. Do Not Use ipBlock to Replace Internal Pod Selectors

Pod IPs can change on reschedule/restart; Pod IP ranges may be NATted or overlap. For cluster Pod-to-Pod communication, prefer `podSelector`/`namespaceSelector` to express workload identity through labels. `ipBlock` is better suited to stable, managed external CIDRs, while still checking NAT behavior.

### 9.5. Egress to ClusterIP Services

A Pod typically calls a Service DNS name/ClusterIP; kube-proxy or the dataplane translates the request to an endpoint Pod. Policy enforcement may see pre- or post-Service-translation addresses depending on implementation. For internal services, allowing by **destination Pod** selectors is usually easier to maintain than allowing a mutable ClusterIP; for external IP blocks, NAT-aware testing is required.

## 10. Ports, Protocols, Named Ports, and Port Ranges

### 10.1. Numeric Ports Are Most Predictable

~~~yaml
ports:
  - protocol: TCP
    port: 8443
  - protocol: UDP
    port: 5353
~~~

If `protocol` is omitted, the API defaults to TCP. For policy clarity and easier reviews, state the protocol explicitly. In an ingress rule, port refers to the destination port on the selected Pod; in an egress rule, it refers to the destination port on the peer.

### 10.2. Named Ports

NetworkPolicy can reference a named port matching a container port declared in the Pod, depending on protocol/implementation support. Example:

~~~yaml
# Inside Pod spec (fragment)
containers:
  - name: api
    ports:
      - name: https-api
        containerPort: 8443
        protocol: TCP
~~~

A policy can reference `port: https-api` in a port rule. The port name must exist and match the protocol; for egress to multiple different peers, named-port resolution may depend on Pod endpoints. **Numeric ports are generally more portable** when troubleshooting.

### 10.3. endPort

~~~yaml
ports:
  - protocol: TCP
    port: 32000
    endPort: 32010
~~~

This example requests allowing TCP destination ports 32000–32010. `port` must be numeric when using `endPort`; `endPort` cannot be less than `port`. Both must use the same protocol. The CNI must support port ranges; check Kubernetes version/feature support and your plugin before relying on it.

### 10.4. Protocol Support

The standard API includes TCP, UDP, and SCTP protocols depending on Kubernetes API/version. However, not every CNI/provider implements all protocols/features equally. ICMP and ARP have no equivalent portable representation in standard NetworkPolicy; some plugins offer custom policy extensions. Do not use custom syntax without knowing your implementation.

### 10.5. Do Not Confuse containerPort with Opening a Firewall Port

`containerPort` is primarily container metadata/port declaration; declaring it alone does not create a firewall allow rule or a Service. NetworkPolicy controls traffic, Service routes to endpoints, and Ingress/Gateway/LoadBalancer provide separate entry paths. Review all three.

## 11. Service, Ingress, NodePort, and NAT-Traversed Traffic

### 11.1. Separate the Three Layers

~~~text
Client
  |
  v
Ingress / Gateway / LoadBalancer / NodePort
  |
  v
Kubernetes Service (ClusterIP)
  |
  v
Endpoint Pod
  |
  v
NetworkPolicy + CNI dataplane (implementation-specific packet path)
~~~

Service/Ingress decides how traffic is routed to Pods; NetworkPolicy decides whether selected Pods are permitted to receive/send that traffic according to policy. An existing Service does not automatically punch ingress through NetworkPolicy. Conversely, an allow policy does not create a Service or external cluster route.

### 11.2. Client IP May Be Preserved or Replaced

LoadBalancers, ingress controllers, node SNAT, kube-proxy, and CNIs can make the source IP reaching a Pod differ from the original client IP. Settings such as `externalTrafficPolicy` can affect source IP preservation and node routing. When using `ipBlock` for ingress, verify the IP seen by **the policy engine**, not only the application access log.

### 11.3. Ingress Controllers Are Also Workloads

A common architecture:

- External traffic arrives at a LoadBalancer.
- The ingress controller receives the traffic.
- The ingress controller calls backend Services/Pods.

Backend NetworkPolicies typically need to allow ingress **from the ingress controller's Pods** to application ports. Do not allow entire external CIDRs to the backend when the ingress controller is the sole entry point. Protect namespace labels, ingress controller identity, and TLS termination.

### 11.4. NodePort Is Not a Default Policy Bypass

NetworkPolicy enforcement for NodePort/LoadBalancer traffic depends on the dataplane and NAT path. Do not assume NodePort traffic is blocked before or after DNAT identically across Calico, Cilium, and cloud CNIs. Test from outside and from a node in a sandbox, inspecting policy verdicts/flow logs, firewalls/security groups, and application source IPs.

## 12. HostNetwork, Node Traffic, and Special Boundaries

### 12.1. HostNetwork Pods

A Pod setting `hostNetwork: true` shares the node's network namespace. Standard Kubernetes NetworkPolicy **does not define portable behavior for hostNetwork Pods**; whether policies apply depends on the CNI/provider and host endpoint features. Do not use a default-deny NetworkPolicy as proof that a hostNetwork workload is isolated.

### 12.2. Traffic To and From Nodes

Traffic between Pods and nodes (kubelet, node-local DNS, metrics endpoints, metadata services, host agents) may be handled differently from Pod-to-Pod traffic. Some plugins provide host endpoint policies/host firewall CRDs to manage these flows; those are additional features rather than uniform semantics of standard NetworkPolicy.

### 12.3. NodeLocal DNSCache

If the cluster uses NodeLocal DNSCache, Pods may send DNS queries to a node-local address instead of directly to CoreDNS Pods. A policy allowing only CoreDNS's Pod selector might not match the actual path. Verify the resolver IP inside the Pod, node-local agent mode, CNI host traffic support, and how the policy engine observes destinations.

### 12.4. Metadata Endpoints

Cloud metadata endpoints can issue node credentials or workload identities. Egress deny/allow design must distinguish:

- Node instance metadata (which may hold node role credentials).
- Workload identity metadata server/agent (which may be a legitimate token issuance path).
- Cloud STS/token exchange endpoints.
- Cloud resource API endpoints.

Do not block/allow all metadata traffic with a single blanket rule; understand the provider, node pool, CNI NAT, and identity design first.

### 12.5. ICMP, Health Checks, and Node Probes

Standard Kubernetes NetworkPolicy focuses on TCP/UDP/SCTP ports; ICMP lacks an equivalent portable rule. Some CNI/vendor policies can control ICMP or host probes. If health checks use node-to-Pod traffic or provider load balancer probes, identify the source path/port and configure via supported mechanisms. Do not open all ingress to “fix health checks” without verification.

## 13. NetworkPolicy and Other Security Layers

### 13.1. Defense in Depth

| Layer | Control |
|---|---|
| Pod security context | Non-root, drop capabilities, seccomp, read-only rootfs |
| NetworkPolicy | Pod-level L3/L4 ingress/egress |
| CNI host endpoint/network policy | Node/host network boundary, plugin-dependent |
| Service mesh | mTLS, service identity, L7 authorization/retries |
| Ingress/API gateway | External entry, TLS, authentication, WAF/rate limits |
| Cloud firewall/security group | VPC/subnet/node/external network boundary |
| DNS/egress proxy | FQDN filtering, proxy authentication, destination audit |
| IAM/workload identity | Cloud API identity and resource permissions |
| Runtime monitoring | Unexpected connections, process/network behavior |

Do not use NetworkPolicy as a substitute for IAM, mTLS, authentication, or Pod Security. A Pod permitted to connect to TCP 5432 still needs database authentication/authorization; a Pod permitted HTTPS egress still needs TLS certificate verification.

### 13.2. NetworkPolicy and Service Mesh

NetworkPolicy typically restricts **IP/port**; a service mesh can authenticate service identity and enforce L7 policies such as HTTP method/path based on mTLS identity. The two layers can complement each other: NetworkPolicy allows traffic to required sidecars/proxies, while mesh policy constrains app-to-app calls. However, mesh control planes, sidecar injection, health checks, and ambient dataplanes introduce their own network dependencies; do not apply default-deny without testing.

### 13.3. Egress Gateway/Proxy

For FQDN allowlists, an egress proxy can act as a centralized exit point. NetworkPolicy then only lets Pods call the proxy; the proxy checks domain/TLS/identity and writes audit logs. You must prevent Pods from bypassing the proxy via direct IPs using egress policies, CNI controls, and cloud firewalls. If the proxy is compromised or permits overly broad CONNECT requests, it becomes a centralized point with a large blast radius.

### 13.4. Policy Does Not Protect Data at the Application Layer

An allowed connection can still carry malicious data, credential theft, or SQL injection. NetworkPolicy only reduces reachability; application authentication, authorization, input validation, encryption, secret hygiene, and data-loss controls remain necessary.

## 14. CNI Capabilities and Dataplane Selection

### 14.1. CNI Selection Checklist

| Criterion | Question requiring evidence |
|---|---|
| Kubernetes NetworkPolicy | Does it enforce `networking.k8s.io/v1`? Both ingress and egress? |
| Version/installation | Plugin version, chart/add-on, feature flags, node agent health? |
| Dataplane | iptables/nftables/eBPF/OVS/provider-managed? |
| Policy coverage | Pod-to-Pod, Pod-to-external, ingress LB, NodePort, hostNetwork? |
| Selectors | pod/namespace selectors, namespace labels, named ports? |
| IP blocks | CIDR/except, NAT visibility, IPv4/IPv6 dual-stack? |
| Protocols | TCP/UDP/SCTP, endPort/port ranges? |
| DNS/FQDN | Standard policy lacks FQDN; what vendor extensions exist and their limits? |
| Host protection | Are host endpoint/host firewall policies supported? |
| Observability | Flow logs, policy verdicts, dropped packet metrics, CLI? |
| Scale | Number of policies/endpoints/rules, convergence time, update overhead? |
| Failure mode | Behavior when agent is down, node joins/restarts, or controller is unavailable? |
| Upgrade | Policy compatibility, migration, rollback, and disruption? |

### 14.2. CNI Is Not Always a Single Daemon

A managed cluster may use a cloud CNI for IP allocation and a separate policy agent/add-on for enforcement. An inventory should record:

- Primary network plugin/IPAM.
- Policy controller/agent and version.
- Node-level daemon/daemonset status.
- Control-plane integration/feature flags.
- Dataplane mode and kube-proxy replacement if applicable.
- External cloud firewalls/security groups outside the cluster.

Do not just look at DaemonSet names like `aws-node`, `calico-node`, or `cilium` and assume a feature is enabled; check actual configuration and health.

### 14.3. Vendor-Specific Policies

Calico, Cilium, Antrea, and some cloud providers offer extended CRDs/constructs: global/clusterwide policies, host endpoints, FQDN, L7, deny/priority, service-aware identity, or policy tiers. They solve use cases beyond the standard API, but:

1. They are not portable across vendors.
2. They have version-specific semantics.
3. They may interact with standard Kubernetes NetworkPolicy additive rules in specific ways.
4. They require controller/agent/CRD lifecycle management and admission controls.
5. They may produce deny/priority behavior different from standard NetworkPolicy.

Document the exact policy kind in runbooks and do not mix syntax across CRDs.

### 14.4. Flannel, kube-proxy, and Dataplane

Flannel primarily provides Pod connectivity; kube-proxy or a replacement dataplane handles Service routing/load balancing; policy enforcement may be handled by Calico/Cilium/Antrea/another cloud add-on. These components interact, yet **they do not perform the same function**. When debugging, inspect each layer instead of installing a second CNI outside a supported architecture.

## 15. Pod-to-Pod Connectivity: Both Source and Destination Must Allow

### 15.1. Both Policy Sides Must Be Satisfied

Suppose a frontend Pod calls an orders-api Pod:

~~~text
frontend Pod (source)
  |
  | source EGRESS policy must allow
  v
orders-api Pod (destination)
  |
  | destination INGRESS policy must allow
  v
TCP 8080 connection
~~~

If the source Pod is egress-isolated, its egress policy must permit the connection. If the destination Pod is ingress-isolated, its ingress policy must also permit the connection. **Both conditions must hold** for Pod-to-Pod traffic to be permitted under the NetworkPolicy model.

### 15.2. Example: Why Opening Ingress Alone Is Not Enough

Orders-api ingress policy allows frontend, yet frontend has default-deny egress without a rule to orders-api: requests are still blocked by frontend's egress isolation. Conversely, if frontend egress allows it but orders-api ingress denies it: requests are also blocked.

### 15.3. Matrix Analysis

| Source egress | Destination ingress | Result under policy model |
|---|---|---|
| Not isolated | Not isolated | Default allow |
| Isolated, rule allows | Not isolated | Allow |
| Not isolated | Isolated, rule allows | Allow |
| Isolated, rule denies | Isolated, rule allows | Deny |
| Isolated, rule allows | Isolated, rule denies | Deny |
| Both isolated, both allow | Both allow | Allow |

Network controls outside NetworkPolicy (cloud firewalls, mesh, host firewalls, security groups) may still block the connection even when this matrix permits it.

### 15.4. Policies Across Two Namespaces Can Interact

NetworkPolicy in the source namespace governs egress; policy in the destination namespace governs ingress. Therefore, changing one team's allowlist can break connectivity managed by another team. Ownership/service contracts and two-sided testing are required before rollout.

## 16. Safe Rollout: Inventory First, Deny Later

### 16.1. Do Not Start with Cluster-Wide Default Deny

Default-deny can block DNS, monitoring, readiness checks, identity endpoints, webhook calls, storage/network agents, or application dependencies. A practical sequence:

1. **Inventory:** list Pods, namespaces, Services, ingress controllers, DNS, databases, external endpoints, and node-local services.
2. **Ownership:** identify owner, criticality, and expected source/destination/port/protocol for each flow.
3. **Observe:** use flow logs, service telemetry, and test traffic to discover dependencies.
4. **Design:** create allow policies for approved flows, separating ingress and egress.
5. **Validate:** verify selector labels, namespace labels, CNI feature support, and rendered YAML.
6. **Canary:** deploy in a sandbox/test namespace or non-critical workload group.
7. **Negative/positive tests:** verify approved paths work and unauthorized paths are blocked.
8. **Enforce:** apply default-deny to specific namespaces/workloads that are ready.
9. **Monitor:** watch drops, errors, readiness, latency, and application health.
10. **Rollback:** maintain policy change history and a fast adjustment/removal procedure with change owners.

### 16.2. Split Policies by Purpose

An easily reviewable policy set typically includes:

- `default-deny-ingress` for a defined Pod group.
- `default-deny-egress` for a defined Pod group.
- `allow-from-ingress-controller` to exact backend ports.
- `allow-from-approved-namespace` for internal services.
- `allow-dns` to the actual resolver.
- `allow-to-database`/`allow-to-broker` by Pod selectors and ports.
- External egress via a governed proxy/gateway or CIDR.

Do not lump everything into one huge policy if that obscures owners and scope. Remember additive semantics, however: separate policies **combine permissions**, so you must audit the aggregate of all policies selecting a Pod.

### 16.3. `policyTypes` Should Be Declared Explicitly

Kubernetes has defaulting behavior for `policyTypes` based on present rule fields. So reviewers do not have to infer intent and to avoid accidentally missing egress isolation, declare explicitly:

~~~yaml
policyTypes:
  - Ingress
  - Egress
~~~

Include only the types the policy actually manages. If a policy only has ingress rules and omits `policyTypes`, egress may not be isolated as intended. Always inspect effective YAML after template/Helm/Kustomize rendering.

### 16.4. There Is No Atomic Transaction Across a Policy Set

When applying multiple policy objects, the CNI/controller may ingest and program them over time. Do not assume all nodes update simultaneously in a single transaction. For critical policy changes, test convergence across multiple nodes, consider a rollout window, and maintain independent administrative/monitoring paths.

### 16.5. Rollback Is More Than Deleting Default-Deny

Deleting a policy can revert a Pod to default allow if no other policy isolates it. During rollback, you need to know the **effective state** after deletion, whether other policies still select the Pod, and whether external cloud/network firewalls still restrict traffic. Do not let a rollback inadvertently reopen all egress.

## 17. Namespace Boundaries and Multi-Tenancy

### 17.1. Per-Namespace Default Deny

Namespaces are a convenient scoping unit for standard NetworkPolicy. Dedicated namespaces per team/application make policies easier to review, yet **a namespace is not a network firewall on its own** without policies and CNI enforcement.

### 17.2. Protect Namespace Labels

Selectors rely on labels such as:

~~~yaml
metadata:
  labels:
    team: payments
    environment: production
    trust-zone: restricted
~~~

These labels can be used as peer selectors. Anyone permitted to `patch` namespaces can alter which Pods are allowed to connect. Only platform automation/authorized operators should modify trust labels; audit namespace label changes and enforce immutable/approved values via admission when needed.

### 17.3. Pod Labels Also Require Governance

If a policy selects `app=orders-api`, an actor could add that label to another Pod so it becomes selected (possibly stricter) or remove the label from the real Pod (possibly causing the policy to stop applying). Outcomes depend on other policies and the CNI. Protect labels via deployment templates, RBAC, admission constraints, and runtime inventory.

### 17.4. Cross-Namespace Access Must Be Explicit

Do not grant every namespace sharing a broad label like `environment=prod` access to every backend merely for convenience. Pick labels with specific authorization meaning, clear owners, and when app-specific access is needed, combine `namespaceSelector` + `podSelector` within the same peer item.

### 17.5. NetworkPolicy Does Not Replace Kubernetes RBAC

NetworkPolicy restricts packet flows; it does not decide who can `get secrets`, `exec` into Pods, create Services, change Pod labels, or modify policies. RBAC/admission protect API operations; NetworkPolicy protects network reachability. Multi-tenant clusters require both.

## 18. Observability: Proving Policies Are Enforced

### 18.1. Minimum Evidence

| Layer | Evidence |
|---|---|
| API | Policy exists with accurate namespace/labels/spec |
| CNI/controller | Agent/controller healthy; policy ingested and programmed |
| Node/dataplane | Effective rules/endpoints or corresponding policy verdicts |
| Network test | Allowed flows succeed; denied flows fail for expected reasons |
| Application | Readiness, error rate, latency, and logs |
| External controls | Cloud firewall/security group/egress gateway logs if traffic traverses them |

Having YAML and `kubectl get networkpolicy` alone is insufficient proof of enforcement.

### 18.2. CNI Flow Logs and Verdicts

Policy engines can provide flow visibility with source/destination identity, labels, ports, protocol, policy verdict, and node. Examples:

- Calico flow logs/metrics or tools matching your edition/dataplane.
- Cilium Hubble flow visibility and policy verdicts when Hubble is enabled.
- Antrea flow exporter/trace or Antrea tooling depending on version.
- Cloud provider network flow logs and policy diagnostics.

Names, fields, and retention capabilities depend on version/configuration. Before enabling in production, evaluate cost, sensitive metadata, retention, and access controls.

### 18.3. Read-Only Commands for Inventory

~~~bash
# Read-only resource checks; does not modify policies.
kubectl get networkpolicy --all-namespaces
kubectl -n orders get pods --show-labels
kubectl -n orders get services,endpoints
kubectl get namespaces --show-labels
~~~

These commands help inspect policies/labels/endpoints. They **do not prove** the dataplane is enforcing or that traffic is dropped.

### 18.4. Do Not Misread Policy Count as Enforcement

A cluster with hundreds of NetworkPolicies where the CNI lacks policy support may still perform no filtering. Conversely, a cluster with one default-deny policy and full CNI support can isolate many Pods. Resource count is not a security metric.

### 18.5. Metrics to Monitor

- Policy programming/convergence errors.
- CNI agent readiness/restarts and node coverage.
- Allowed/denied flow counts by policy/namespace.
- Unexpected drops of DNS, readiness, API, metrics, or storage traffic.
- Egress flows to unapproved IPs/domains.
- Policy object changes outside change windows.
- New Pods missing expected labels/owners or exhibiting selector drift.

## 19. Layered Troubleshooting Without Recklessly Opening the Firewall

### 19.1. Inspection Sequence

1. **Pod target:** Namespace, labels, Pod IP, node, and `hostNetwork` flag.
2. **Policy selection:** Does `podSelector` match the Pod? Is ingress/egress isolated?
3. **Peer matching:** Are namespace labels, Pod labels, `ipBlock`, `except`, and OR/AND groupings right?
4. **Ports/protocol:** Destination port, protocol, and named port/`endPort` support.
5. **Policy union:** Does another policy permit the flow? Is default deny present in the right direction?
6. **CNI:** Does the provider/version/mode enforce? Are agents on source/destination nodes healthy?
7. **Path/NAT:** Service DNAT, SNAT, NodePort, LoadBalancer, hostNetwork, or node-local DNS?
8. **Other controls:** Cloud firewall/security group, service mesh, host firewall, proxy, app TLS/auth.
9. **Convergence:** Is the policy programmed on the node yet? Are old flows/conntrack affecting tests?
10. **Test:** Run positive/negative tests from the proper source/target Pods in a sandbox.

### 19.2. Symptoms and Likely Causes

| Symptom | Check first |
|---|---|
| Policy exists yet traffic still flows | CNI support/enforcement, policy agent, selectors, other allow policies |
| Pod loses DNS after default-deny | Actual resolver, UDP/TCP 53, NodeLocal DNS, CNI host traffic |
| Pod fails calling Service while Pod IP test differs | Service translation/NAT, endpoint selectors, CNI behavior |
| Only LoadBalancer traffic fails | Source IP preservation, health probes, `externalTrafficPolicy`, firewalls |
| Egress to a hostname fails after IP change | Standard NetworkPolicy lacks FQDN; DNS/proxy/external IP strategy |
| Policy only fails on one node | CNI agent/node health, version/config drift, dataplane convergence |
| Ingress allowed yet requests time out | Source egress isolation, destination port, app listener, service mesh |
| Egress allowed yet backend rejects | Destination ingress policy, app auth/TLS, endpoint health |
| HostNetwork agent not blocked by policy | Undefined/implementation-specific hostNetwork handling |
| Flow log says allowed yet app fails | Other policy layers, TLS/auth, service routing, app health |
| Flow log says denied with no obvious policy | Other CNI/vendor policy, host endpoint policy, external firewall |

### 19.3. Avoid Dangerous Workarounds

- Do not widen `podSelector: {}` to a broader selector just to make connectivity work.
- Do not remove namespace-wide default-deny without identifying required flows.
- Do not allow `0.0.0.0/0`/`::/0` or all ports to cure timeouts.
- Do not add `hostNetwork: true` to a Pod merely to “bypass NetworkPolicy”.
- Do not install another CNI/policy engine onto a running cluster without a migration plan.
- Do not delete another policy without knowing which workloads it selects and which additive permissions will change.

### 19.4. Collecting Redacted Evidence

Record policy name/namespace/resourceVersion, Pod UID/labels/node, CNI name/version/mode, source/destination IP/port/protocol, timestamps, flow verdicts, and request correlation. You do not need to dump secrets, app payloads, or tokens to troubleshoot networking.

## 20. NetworkPolicy and CNI Changes

### 20.1. CNI Migration Is a Major Infrastructure Change

Changing the CNI/policy engine can affect Pod IPAM, routes, MTU, service routing, kube-proxy integration, network policies, DNS, ingress, storage traffic, and node bootstrapping. Do not install incompatible plugins side by side or run two IPAM controllers managing Pod addresses unless the architecture explicitly supports it.

### 20.2. Migration Checklist

1. Inventory current CNI/IPAM/dataplane, cluster version, and cloud networking.
2. Verify the new plugin supports the NetworkPolicy semantics/features in use.
3. Export/version-control standard policies and vendor-specific CRDs.
4. Build a compatibility matrix for hostNetwork, NodePort, IPv6, SCTP, `endPort`, and FQDN/host policies.
5. Test in a canary cluster/node pool with no production workloads.
6. Measure policy convergence, packet drops, DNS, service routing, and node readiness.
7. Maintain a migration/rollback plan per vendor docs, including node replacement if required.
8. After cutover, rerun all positive/negative tests and verify flow logs.

### 20.3. Do Not Treat Portable NetworkPolicy YAML as the Entire Migration

Kubernetes NetworkPolicy objects may remain intact, yet vendor-specific CRDs, labels, host endpoint rules, and FQDN policies do not automatically convert. Verify behavior, rather than merely comparing YAML.

## 21. Acceptance Criteria for CNI NetworkPolicy Support

### 21.1. Evidence-Backed Capability Matrix

Before adopting NetworkPolicy into the security baseline, the platform team should maintain a matrix:

| Item | Value to record |
|---|---|
| Kubernetes version/distribution | API server version, node version, and managed service release |
| Primary CNI/IPAM | Plugin/provider name, version, mode |
| Policy engine | Enforcing component, version, configuration |
| Policy API | Kubernetes NetworkPolicy, vendor CRDs, or both |
| Direction | Ingress/egress support and scope |
| Selectors | Pod, namespace, combined selectors, namespace labels |
| Address family | IPv4, IPv6, dual-stack |
| Ports | TCP/UDP/SCTP, named ports, `endPort` |
| Service/NAT | ClusterIP, NodePort, LoadBalancer, `externalTrafficPolicy` |
| Host traffic | hostNetwork, node-local DNS, host endpoints |
| External egress | CIDR, FQDN extension/proxy, NAT gateway |
| Visibility | Flow logs, verdicts, counters, audit |
| Lifecycle | Node join/restart, agent unavailable, upgrade/rollback |

Do not mark `SUPPORTED` solely because the plugin's general documentation mentions a feature; you must match the exact **version + mode + deployment** of the running cluster.

### 21.2. Mandatory Acceptance Tests

A minimum test suite requires:

1. Pod A is allowed to call Pod B per defined selector/port.
2. Pod C outside the allowlist is blocked when B is ingress-isolated.
3. Egress-isolated Pod A is blocked when no allow rule exists.
4. DNS to the approved resolver still works after default-deny.
5. External CIDR allow works over the real NAT path; out-of-scope CIDRs are blocked.
6. Tests run across at least two nodes to confirm policy does not work locally only.
7. Policy updates converge to node agents with supporting telemetry.
8. Agent/controller restarts or node replacements restore enforcement.
9. hostNetwork/node-local traffic behavior is explicitly documented rather than assumed.
10. The CNI policy engine does not allow traffic outside rules additively permitted by NetworkPolicies.

### 21.3. Checking Failure Modes

Ask the vendor/provider:

- When the policy controller/API watch is unavailable, are existing rules retained or flushed?
- When a node agent crashes, does the dataplane fail-open or fail-closed?
- How is a newly scheduled Pod handled on a node where the agent is not ready yet?
- Does node restart restore rules from desired state?
- Are there alerts if policy programming fails or an endpoint has no policy attached?
- Can you detect when a policy object exists in the API but is not yet applied to the dataplane?

Do not assume **fail-closed** or **fail-open**; behavior depends on implementation. Know beforehand because both carry risks: fail-open loses isolation, while fail-closed can disrupt workloads.

### 21.4. Change Control for the Policy Engine

Changing the CNI version, dataplane mode, IPAM, policy controller, or node agent can alter enforcement. Require:

- Release notes and compatibility review.
- Policy regression tests.
- Canary node pool.
- Rollback/version pinning.
- Monitoring of drops, latency, CPU/memory, and packet loss.
- Owner sign-off on downtime/impact.

## 22. Runbook When NetworkPolicy Fails to Block Traffic or Disrupts Services

### 22.1. Classify the Two Incident Types

| Type | Example | Priority |
|---|---|---|
| **Fail-open / enforcement gap** | Pod still reaches external API after default-deny | Verify CNI support, node agents, selectors, and alternate paths |
| **Fail-closed / overblocking** | DNS/database/health checks dropped after policy rollout | Identify exact flow and open a narrow controlled allow rule |

An incident can involve both: one node stops enforcing while another node enforces a faulty selector. Do not alter policies broadly before scoping the issue.

### 22.2. Investigation Procedure

1. Record timestamp, namespace, Pod UID, source/destination node/IP, port, protocol, and request ID.
2. Save active NetworkPolicy objects, `resourceVersion`, labels, and policy types.
3. Inventory all policies selecting the source Pod (egress) and destination Pod (ingress); compute the additive allow union.
4. Verify CNI/network provider, policy mode, node agents, and controller health.
5. Collect flow verdicts, policy programming status, CNI logs, and cloud firewall/security group events.
6. Check NAT/Service/NodePort/LoadBalancer/hostNetwork/NodeLocal DNS.
7. Re-run positive/negative tests from exact nodes in a sandbox or canary.
8. Contain within scope: temporarily isolate the workload, block egress at a cloud gateway, or adjust a narrow allow rule per the incident commander.
9. Monitor application health, DNS, service connectivity, latency, and drops after changes.
10. Verify effective policy across all nodes and archive changes/evidence.

### 22.3. Do Not Remediate by Opening Everything Broadly

If database connections time out, do not add `to: {}` or `ports: []` just to “make it work”. Identify database Pod labels/namespace, destination port, source egress, and destination ingress. If DNS fails, identify the real resolver before allowing port 53 across the cluster.

If policy objects are not enforced at all, fix/enable the CNI policy engine per the vendor runbook; **do not add more NetworkPolicies**, because new API objects cannot compensate for an unsupported dataplane.

### 22.4. Incident Evidence Template

~~~text
incident_id:          <ticket>
observed_at:          <RFC3339 UTC>
cluster/version:      <cluster and Kubernetes version>
cni/policy_engine:    <name, version, mode>
namespace/policy:     <namespace, policy name, resourceVersion>
source_pod:           <UID, labels, node>
destination:          <Pod/service/external IP>
flow:                 <source IP:port -> destination IP:port/protocol>
expected_decision:    ALLOW | DENY
observed_decision:    ALLOW | DENY | UNKNOWN
policy_verdict:       <flow log reference>
nat/service_path:     <known path or UNKNOWN>
other_controls:       <mesh/cloud firewall/host firewall>
containment:          <action, owner, timestamp>
verification:         <positive and negative test results>
residual_risk:        <scope/owner>
~~~

Do not record application payloads, credentials, or secret data in incident records.

## 23. Safe Hands-On Labs (Lab A–L)

> **General rules:** Perform inside an instructor-provided sandbox namespace/cluster. Use approved images pinned by digest from the organization registry. Do not apply default-deny to shared/production namespaces. Do not delete CNI policies, swap plugins, enable `hostNetwork`, or open broad CIDRs to complete a lab. Every lab must record **expected allow**, **expected deny**, CNI/version, and observed evidence.

### Lab A — Inventory CNI and Policy Engine

**Objective:** Accurately identify what provides Pod networking and what enforces NetworkPolicy.

Read-only commands on an authorized cluster:

~~~bash
kubectl get nodes -o wide
kubectl get daemonsets -A
kubectl get pods -A -o wide
kubectl api-resources --api-group=networking.k8s.io
kubectl get networkpolicy -A
~~~

**Tasks:**

1. Record Kubernetes version, distribution, and node OS.
2. Identify CNI/IPAM, policy controller/agent, and dataplane mode if known.
3. Determine whether the plugin supports `networking.k8s.io/v1` NetworkPolicy.
4. Note unknown features: ingress/egress, `ipBlock`, SCTP, `endPort`, `hostNetwork`, and flow logs.
5. Locate official documentation for the exact version/provider as proof.

**PASS:** Produce an evidence-backed capability matrix or mark `UNKNOWN`; do not infer from DaemonSet names or API resource existence alone.

### Lab B — Distinguish Default Allow and Isolation

**Objective:** Understand why a Pod is not isolated until a policy selects it.

In a dedicated sandbox namespace, assume two Pods `client` and `server`. Analyze:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-server-ingress
  namespace: lab-netpol
spec:
  podSelector:
    matchLabels:
      app: server
  policyTypes:
    - Ingress
  ingress: []
~~~

**Tasks:**

1. Before the policy, how does the NetworkPolicy model treat ingress/egress for both Pods?
2. After the policy, which Pod is ingress-isolated?
3. Is `server` egress isolated?
4. If another egress policy selects `server`, how does the result change?
5. Why is real CNI testing needed?

**Answer:** Only `server` is ingress-isolated; egress is not isolated by this policy. Without CNI enforcement, the resource may not block traffic.

### Lab C — Additive Rules: Finding the Policy Opening Access

A Pod `app=ledger` in namespace `finance` is selected by two policies (plus a third isolating policy):

~~~text
Policy A: allow ingress from namespace=frontend on TCP 8080
Policy B: allow ingress from namespace=observability on TCP 9090
Policy C: empty ingress rules, policyTypes=[Ingress]
~~~

**Tasks:**

1. Compute the allowed ingress set when A/B/C all apply.
2. Can C deny traffic permitted by A?
3. To revoke permission from frontend, which component must be edited?
4. If another policy allows all sources, what happens?

**Answer:** The allow union of A and B; C does not negate other allow rules. Edit/remove the permitting rule in A; if an allow-all policy exists, that policy must be modified.

### Lab D — Selector AND/OR and Empty Selectors

Given:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
    podSelector:
      matchLabels:
        app: web
  - namespaceSelector:
      matchLabels:
        team: observability
~~~

**Tasks:**

1. Explain why the first peer is AND between namespace and Pod labels.
2. Which Pods does the second peer allow?
3. If `podSelector` is removed from the first peer, how does the scope change?
4. If `namespaceSelector: {}` is used, what is the scope?
5. Who can edit `team` labels on namespaces and how should it be audited?

**PASS:** Draw a namespace/Pod label table and classify allow/deny accurately; state explicitly that peer list items OR, while selectors inside one peer AND.

### Lab E — Default Deny Egress While Still Allowing DNS

**Objective:** Design an egress allowlist to the actual resolver.

**Tasks:**

1. Determine the DNS IP from a sandbox Pod and the resolver architecture (CoreDNS vs. NodeLocal DNSCache).
2. Inspect the resolver's namespace/labels/ports in the test cluster.
3. Create an egress-isolation policy allowing only UDP 53 and TCP 53 to the right resolver peers in the sandbox.
4. Test that DNS queries succeed; test that an unapproved destination is blocked.
5. If DNS goes to a node-local IP, explain why a CoreDNS Pod selector may not match the real path.

**PASS:** Positive DNS lookup succeeds, unauthorized egress is denied, and flow evidence matches. Do not allow port 53 to all IPs to bypass selectors.

### Lab F — Ingress and Egress Must Agree

`frontend` calls `orders-api:8080`. Orders API ingress policy allows frontend, yet frontend egress is default-deny.

**Tasks:**

1. Predict whether requests will succeed.
2. Add a narrow egress allow rule from frontend to orders-api's Pod selector and TCP 8080.
3. Keep the ingress policy on orders-api.
4. Test from frontend to API; test from an unapproved `untrusted` Pod.
5. Demonstrate why opening ingress on the destination alone is insufficient.

**PASS:** Both source egress and destination ingress allow; unapproved Pods are blocked.

### Lab G — ipBlock and NAT

A workload must call a partner endpoint in CIDR `203.0.113.16/28` (TEST-NET placeholder).

**Tasks:**

1. Write an egress policy for TCP 443 with `ipBlock` and `except`.
2. Diagram the flow across Pod → node SNAT/egress gateway → Internet.
3. Identify whether the CNI enforces policy before or after NAT.
4. Compare the IP in app logs, flow logs, and policy verdicts.
5. Test an IP outside the CIDR in the sandbox and confirm DENY.

**PASS:** Do not use placeholder IPs outside the lab; test source/destination along the actual network path; document NAT limitations. If the endpoint uses a CDN/dynamic IP, propose a proxy/FQDN mechanism instead of a wide CIDR.

### Lab H — Testing CNI Enforcement Across Two Nodes

**Objective:** Detect policies that only work locally or node agents that have not converged.

In a sandbox cluster with at least two worker nodes:

1. Create a client Pod on node A and a server Pod on node B using provided node selectors.
2. Confirm traffic succeeds before applying the policy.
3. Apply a narrow ingress deny/allow policy in the lab namespace.
4. Re-test from node A and from a third unapproved Pod.
5. Observe flow verdicts, node agent logs, and policy programming state.

**PASS:** Allowed flow works and denied flow is blocked cross-node; evidence records Pod UIDs/nodes/CNI version. If only one node exists, mark `NOT_TESTED` and do not claim cross-node enforcement.

### Lab I — Analyzing Service/NodePort and Source IP

A backend only allows ingress from the ingress controller. LoadBalancer traffic is rejected even though the policy peer selector looks right.

**Tasks:**

1. Trace the path: client → LoadBalancer → NodePort/Service → ingress controller → backend.
2. Identify policies applied on the ingress controller and on the backend.
3. Check `externalTrafficPolicy`, source IP preservation, and provider SNAT behavior.
4. Inspect CNI flow verdicts to identify which source IP/identity the policy engine sees.
5. Design tests from both external clients and internal Pods in the sandbox.

**PASS:** Distinguish controller and backend ingress policies, identify the actual peer, and avoid opening the backend to whole external CIDRs.

### Lab J — HostNetwork and Node-Local DNS

**Objective:** Recognize traffic outside standard NetworkPolicy portable semantics.

Given a node agent DaemonSet using `hostNetwork: true` and a cluster with NodeLocal DNSCache enabled.

**Tasks:**

1. Explain why standard NetworkPolicy cannot be assumed to govern `hostNetwork` Pods.
2. Identify the resolver IP inside Pods and the NodeLocal DNS path.
3. Look up CNI/provider docs on host endpoint policies and node traffic.
4. Propose how to constrain the agent with a host firewall/vendor policy if needed.
5. Write a test matrix for regular Pods, `hostNetwork` agents, and node-local DNS.

**PASS:** Document real CNI behavior with evidence; do not claim default-deny NetworkPolicy protects host agents without testing.

### Lab K — Troubleshooting an Unenforced Policy

Assume:

~~~text
kubectl get networkpolicy -> default-deny exists
Pod A -> Pod B -> connection succeeds unexpectedly
Pod A and B are on different nodes
~~~

**Tasks:**

1. Check `podSelector`, labels, namespace, and `policyTypes`.
2. List all policies selecting Pod B (ingress) and Pod A (egress) and compute the allow union.
3. Verify CNI/network provider and policy feature mode.
4. Check node agents on both nodes, policy convergence, and flow logs.
5. Check NAT/`hostNetwork`/other firewalls/mesh paths.
6. Propose positive/negative tests confirming root cause.

**PASS:** Do not stop at “Kubernetes bug”; pinpoint whether the cause is the API object, selector, CNI dataplane, or an alternate path.

### Lab L — CNI Migration Tabletop

An organization plans to migrate from network plugin A to plugin B in a cluster running Kubernetes NetworkPolicies alongside vendor-specific FQDN/host endpoint policies.

**Tasks:**

1. Build a compatibility matrix for NetworkPolicy API, selectors, ports, NAT, `hostNetwork`, FQDN, IPv6, and observability.
2. Classify portable policies vs. policies needing rewrites.
3. Identify IPAM/routing/kube-proxy/MTU and node agent dependencies.
4. Design canary, acceptance tests, rollback, and node replacement strategy.
5. Set go/no-go gates: no unexpected allow, DNS/service health, all nodes enforced, and flow visibility.

**Deliverable:** A migration runbook with owners, timeline, dependencies, test evidence, and rollback criteria. Do not perform a CNI migration on production in this lab.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Creating a NetworkPolicy successfully means packets are already filtered.” | The API server stores the resource; the CNI/policy engine must enforce it. |
| “Every spec-compliant CNI plugin supports NetworkPolicy.” | The CNI spec and Kubernetes NetworkPolicy API are two separate layers; feature support depends on implementation. |
| “`kubectl get networkpolicy` output is proof of enforcement.” | You need CNI health, dataplane evidence, and allowed/denied tests. |
| “No policy means all traffic is blocked.” | The NetworkPolicy model defaults to allow for unisolated Pods. |
| “An ingress deny policy also blocks outbound traffic.” | Ingress and egress isolation are independent. |
| “Allowing ingress at the destination is enough for Pod-to-Pod connections.” | Both source egress and destination ingress must allow when both sides are isolated. |
| “Policies apply in YAML order or by policy name.” | Standard NetworkPolicy allow rules are additive with no first-match priority. |
| “Policy B omitting source X denies X even if Policy A allows it.” | An allow rule from another policy still grants access; edit/remove the allowing rule. |
| “A rule missing `from` only allows Pods in the same namespace.” | A rule without peers can allow all sources for the specified direction/ports. |
| “Omitting `ports` means deny all ports.” | Omitting `ports` in an allow rule allows all ports from the specified peers. |
| “`podSelector: {}` always selects every Pod in the cluster.” | In `spec` it selects all Pods in the policy's namespace; peer semantics differ with/without a namespace selector. |
| “`podSelector` and `namespaceSelector` in the same peer are OR.” | Within the same peer object they combine with AND; separate peer list items combine with OR. |
| “`namespaceSelector` is safe because Kubernetes creates namespaces.” | Actors with label patch permissions can place a namespace into an allowlist. |
| “A `team=prod` label proves a production workload is trustworthy.” | Labels must be governed, protected by admission/RBAC, and audited. |
| “Standard NetworkPolicy has FQDN allowlists.” | The standard API uses Pod/namespace selectors and CIDR `ipBlock`, with no FQDN field. |
| “`ipBlock` is the best way to allow internal Pods.” | Pod IPs change or get NATted; prefer Pod/namespace selectors for workload peers. |
| “`ipBlock` always sees the original client IP.” | NAT/DNAT/SNAT and CNI dataplanes can alter observed source/destination addresses. |
| “`except` can use CIDRs outside the parent CIDR.” | `except` CIDRs must fall within the declared CIDR. |
| “NetworkPolicy automatically exposes Service/Ingress/LoadBalancer.” | Policies only allow/deny flows; Services/Ingress/routes are separate resources. |
| “`containerPort` opens a firewall port.” | `containerPort` is metadata; Services and NetworkPolicies have distinct roles. |
| “Default-deny egress does not affect DNS.” | DNS is also egress traffic and requires allowing the actual resolver path. |
| “DNS only uses UDP 53.” | TCP 53 may be required; NodeLocal DNSCache/custom resolvers take different paths. |
| “CoreDNS is always in `kube-system` with label `k8s-app=kube-dns`.” | Namespace/labels depend on the cluster; perform real inventory. |
| “HostNetwork Pods are always governed by standard NetworkPolicy.” | `hostNetwork` behavior is not portable or uniformly defined; it depends on the CNI. |
| “Default-deny protects host traffic and node endpoints.” | Host/node traffic needs appropriate CNI host policies/firewalls. |
| “Standard NetworkPolicy has rules for ICMP/ARP.” | The standard API has no portable representation for those protocols. |
| “SCTP/`endPort`/named ports are supported identically by every CNI.” | Check Kubernetes API version, feature support, and the plugin. |
| “NetworkPolicy has deny rules to override allow rules.” | The standard API has no deny/priority; allow rules are additive. |
| “One policy in the source namespace protects both directions.” | Source egress and destination ingress may reside in separate namespaces/policies. |
| “NetworkPolicy replaces RBAC.” | RBAC controls API operations; NetworkPolicy controls network reachability. |
| “NetworkPolicy replaces mTLS/TLS/authentication.” | Policies neither encrypt traffic nor verify application identity. |
| “Service mesh completely replaces NetworkPolicy.” | L7/mTLS mesh and L3/L4 NetworkPolicy complement each other; both have dependencies. |
| “CNI fail-open/fail-closed behavior is always identical.” | Failure mode depends on implementation/version/configuration. |
| “A policy applies instantaneously on every node.” | Policy controllers/dataplanes have convergence delays; observe and test across multiple nodes. |
| “Deleting default-deny is always a safe rollback.” | Pods may fall back to default allow if no other isolating policy remains. |
| “Flannel enforces NetworkPolicy by itself.” | Flannel usually provides connectivity; verify any accompanying policy engine. |
| “Installing another CNI will fix NetworkPolicy.” | CNI/IPAM/dataplane compatibility matters; migrations require a formal plan. |
| “Flow log says allowed means the app will work.” | TLS/auth, Service routing, app health, and other controls can still fail. |
| “Flow log says denied definitely means Kubernetes NetworkPolicy.” | It may be caused by vendor policy, host firewall, cloud firewall, or mesh. |
| “If one node test passes, the whole cluster passes.” | Cross-node tests and node agent coverage are required. |
| “CNI docs mention a feature so the cluster has it enabled.” | Verify actual version, mode, add-ons, node agents, and configuration. |
| “Opening `0.0.0.0/0:443` is a safe egress workaround.” | Expands the exfiltration surface; specify exact endpoints/proxies/CIDRs. |

## 25. Deployment and Acceptance Checklist

### 25.1. CNI Support and Platform Readiness

- [ ] Identify Kubernetes distribution/version and node OS/architecture.
- [ ] Inventory primary CNI, IPAM, dataplane, policy controller/agent, and version.
- [ ] Confirm the plugin enforces Kubernetes NetworkPolicy API for both ingress and egress.
- [ ] Verify support for selectors, `ipBlock`/`except`, protocols, named ports, and `endPort`.
- [ ] Verify IPv4/IPv6, dual-stack, Service NAT, NodePort, and LoadBalancer semantics.
- [ ] Verify `hostNetwork`/node-local DNS/node traffic behavior and limitations.
- [ ] Confirm node agents/controllers are healthy across all nodes.
- [ ] Ensure policy verdicts/flow logs or equivalent verification tooling exist.
- [ ] Document failure modes when agents/controllers/nodes restart or become unavailable.
- [ ] Maintain release notes, compatibility matrix, canary, and rollback for CNI upgrades.

### 25.2. Policy Design and Selectors

- [ ] Every policy has an owner, namespace, workload purpose, and review date.
- [ ] `podSelector` selects the right Pods without relying on tenant-editable labels.
- [ ] Namespace labels used for trust zones are protected by RBAC/admission.
- [ ] Combine `namespaceSelector` + `podSelector` in the same peer when AND is needed.
- [ ] Split peer list items intentionally since they combine with OR.
- [ ] Empty selectors are reviewed for exact scope.
- [ ] `policyTypes` are declared explicitly for ingress/egress intent.
- [ ] The additive allow union of **all** policies selecting a Pod is audited.
- [ ] No assumption of deny/priority rules in standard Kubernetes NetworkPolicy.
- [ ] Ingress/egress are analyzed separately for both source and destination Pods.
- [ ] Ports/protocols are explicit; named/`endPort` support is verified.
- [ ] `ipBlock` is used only for appropriate CIDRs; `except` stays within parent CIDR.
- [ ] CIDR allowlists do not replace selectors for internal Pods unnecessarily.

### 25.3. DNS, Service, and External Traffic

- [ ] DNS resolver/namespace/labels/IP/port are inventoried in reality.
- [ ] Allow UDP and TCP 53 when required by the resolver; NodeLocal DNS path is tested.
- [ ] Ingress controller/backend policies are separated with accurate source identity.
- [ ] Service/ClusterIP/NodePort/LoadBalancer translation and NAT are tested.
- [ ] `externalTrafficPolicy`/source IP preservation/health probes are verified.
- [ ] External egress uses an approved proxy/FQDN extension/CIDR/private endpoint.
- [ ] `0.0.0.0/0`/`::/0` or all ports are never opened just to fix timeouts.
- [ ] Metadata/identity endpoints are distinguished from node role metadata.
- [ ] CNI host endpoint/firewall policies are reviewed for `hostNetwork`/node traffic.

### 25.4. Rollout, Tests, and Observability

- [ ] Dependency inventory and flow observation precede default-deny.
- [ ] Positive tests exist for every approved connection.
- [ ] Negative tests exist for peers/ports/CIDRs outside the allowlist.
- [ ] Source egress and destination ingress are tested together.
- [ ] Tests cover multiple nodes and required node pools/architectures.
- [ ] Canary namespace/node pool and rollback criteria are established.
- [ ] Policy convergence and CNI programming errors are monitored.
- [ ] Application readiness/latency/error rates are monitored during rollout.
- [ ] Flow logs/verdicts are enabled with retention/access/PII review.
- [ ] Policy/API changes are audited and GitOps/IaC version-controlled.
- [ ] CNI upgrades/migrations have regression tests and owners.

### 25.5. Operations and Incident Response

- [ ] Runbooks exist for both fail-open and overblocking.
- [ ] Procedures distinguish CNI vs. NetworkPolicy vs. NAT vs. cloud firewall.
- [ ] `hostNetwork`/`privileged` or broad CIDRs are not used as workarounds.
- [ ] Teams can compute effective allow unions and identify policy owners.
- [ ] Node-level evidence can be gathered when policy fails to enforce on one node.
- [ ] Plans exist for CNI agent downtime/policy convergence failures.
- [ ] Rollback procedures avoid unintentionally reverting to default allow.
- [ ] Incident records contain no secrets/payloads.
- [ ] Post-incident checks include positive/negative tests and all-node enforcement verification.

## 26. Summary

**Kubernetes NetworkPolicy is an L3/L4 allowlist mechanism for Pods, and the CNI/network provider is the component that turns API policies into real enforcement.**

1. **NetworkPolicy does not filter packets by itself:** the API server stores the resource; the CNI/policy engine must support it and program the dataplane.
2. **Default is allow for unisolated Pods:** ingress and egress are isolated independently when a policy selects the Pod with the matching policy type.
3. **Allow rules are additive:** standard Kubernetes NetworkPolicy lacks deny/priority; another policy can still allow traffic.
4. **Selectors must be read accurately:** Pod selector, namespace selector, AND/OR, and labels form access boundaries; protect labels and every policy selecting the same Pod.
5. **Both sides of a connection must agree:** both source egress and destination ingress must allow when both are isolated.
6. **DNS, Services, and NAT cannot be ignored:** resolvers, NodePort, LoadBalancer, `hostNetwork`, node-local DNS, and metadata endpoints have CNI-dependent semantics.
7. **No FQDN/L7 in the standard API:** use proxies, service mesh, gateways, host policies, or vendor extensions when required, while understanding their scope.
8. **CNI support must be accepted with evidence:** version/mode/agent health, cross-node tests, policy verdicts, failure modes, and rollback all require proof.
9. **Defense in depth:** NetworkPolicy complements RBAC, Pod Security, mTLS, IAM, cloud firewalls, and runtime monitoring rather than replacing them.
10. **Responsible rollout:** inventory dependencies, run a canary, verify positive/negative tests, monitor, and prepare rollback before broad default-deny.

In **DEVSECOPS_CONTAINER_SECURITY**, the right question is not merely *“Have we created a NetworkPolicy?”* but **“Which Pods are isolated for ingress/egress, what is the combined union of policies allowing traffic, which CNI/version enforces them, and have we proven with flow evidence that approved paths work while unapproved paths are blocked across all nodes?”**

## Official References

1. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): semantics, selectors, ingress/egress, additive rules, and `hostNetwork` limitations.
2. [Kubernetes — Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/): creating and testing NetworkPolicy.
3. [Kubernetes — NetworkPolicy API reference](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/): schema, peer, ports, and `policyTypes`.
4. [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, LoadBalancer, and Service routing.
5. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS names and cluster resolvers.
6. [Kubernetes — CNI](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/): network plugin integration.
7. [CNI specification and plugins](https://github.com/containernetworking/cni): CNI interfaces and plugin ecosystem.
8. [Calico — Network Policy](https://docs.tigera.io/calico/latest/network-policy/): Kubernetes/Calico policy and dataplane behavior.
9. [Cilium — Network Policies](https://docs.cilium.io/en/stable/security/policy/): Kubernetes and Cilium policies, identities, and observability.
10. [Antrea Documentation](https://antrea.io/docs/): Antrea network policy, agent, and dataplane.
11. [Amazon EKS — Network Policies](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html): AWS VPC CNI NetworkPolicy support and configuration.
12. [Google Kubernetes Engine — Network Policy](https://cloud.google.com/kubernetes-engine/docs/how-to/network-policy): GKE network policy enablement and implementation constraints.
13. [Azure Kubernetes Service — Network Policies](https://learn.microsoft.com/en-us/azure/aks/use-network-policies): AKS network policy options and CNI considerations.
14. [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): node placement interactions for network agents.
15. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container network and runtime security context.

> **Applicability limit:** Standard NetworkPolicy semantics may differ from vendor policy CRDs. Support for SCTP, `endPort`, named ports, `hostNetwork`, host endpoints, NodePort, NAT, FQDN, IPv6, and failure modes depends on Kubernetes version, CNI/provider version, dataplane mode, and cluster configuration. The documentation/manifests in this lesson are educational samples, not policies to copy verbatim into every environment. Before a production rollout, verify exact provider docs/versions, inventory dependencies, test across multiple nodes, prepare canary/rollback, and gather policy verdict evidence. **Do not use broad default-deny, switch CNIs, or open global CIDRs for experimentation on production clusters.**
