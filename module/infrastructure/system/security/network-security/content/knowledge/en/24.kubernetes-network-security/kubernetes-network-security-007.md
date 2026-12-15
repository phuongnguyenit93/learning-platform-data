# Namespace Isolation and Cross-Namespace Traffic in Kubernetes

A Kubernetes cluster can host multiple application teams: **team-a** operates the API gateway, **team-b** operates the catalog service, and **data** operates databases. Each group has its own namespace, ServiceAccount, and RBAC permissions. Yet if Pods sit on the same cluster network, a workload in **team-a** can still call a Service in **team-b**—or even connect directly to a Pod IP—unless network layers restrict it. **Namespaces are not traffic-isolation boundaries by default.**

**Namespace isolation** is the design of administrative, identity, and traffic boundaries to prevent workloads in one namespace from accessing another namespace without authorization. **Cross-namespace traffic** covers every flow between workloads, Services, controllers, or ingress/egress points belonging to different namespaces. Securing it properly requires combining **Kubernetes NetworkPolicy (when enforced by the CNI), DNS/service discovery, service identity, TLS/mTLS, authorization, RBAC, admission, and cloud/on-prem network layers**.

Within module **SECURITY_NETWORK_SECURITY**, this lesson belongs to the **Kubernetes Network Security** chapter, connecting network segmentation, firewalls, VPNs, IDS/IPS, DNS, NAC, cloud networking, and threat modeling. It focuses on **identifying required flows, applying default deny, granting precise allowances, and verifying live paths**, rather than treating placing applications in separate namespaces as sufficient security.

> **Core principle:** Namespaces **separate resource naming scopes and administrative policies**; **NetworkPolicy** (only when supported by the CNI) restricts L3/L4 Pod traffic; **mTLS and authorization** govern identity and business permissions. A passing TCP connection check does not prove an API call is authorized, and the presence of a NetworkPolicy manifest does not prove the CNI enforces it.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **namespace scope, RBAC isolation, Pod network reachability, NetworkPolicy enforcement, and application authorization**.
2. Explain how Pods and Services in **different namespaces** discover and call each other via DNS.
3. Understand the semantics of **`podSelector`, `namespaceSelector`, `ingress`, `egress`, `policyTypes`, `ports`, `ipBlock`**, and the **additive union** rule of NetworkPolicy.
4. Design **default-deny ingress/egress** and purposeful **allow** rules, including valid DNS flows.
5. Distinguish **AND selectors within one item**, **OR across separate items**, and empty selector behavior.
6. Analyze **Service/ClusterIP, Pod IP, Ingress, NodePort, LoadBalancer, Gateway API, and cross-namespace reference** paths.
7. State the limits of **standard NetworkPolicy** for node/`hostNetwork` traffic, FQDN egress, IP translation, and HTTP method policies.
8. Integrate **RBAC, ServiceAccount, Pod Security Admission, mTLS/service mesh, secrets, and tenant authorization** with NetworkPolicy.
9. Use **read-only commands and authorized tests** to diagnose DNS failures, wrong policy selectors, blocked egress, and workload bypasses.
10. Build **ALLOW/DENY** test matrices and pre/post-change runbooks for production policies.

## 2. What Do Namespaces Actually Isolate?

A **Namespace** is a logical scope for grouping Kubernetes resources and naming them. For example, a `catalog` Deployment in **team-a** and a `catalog` Deployment in **team-b** do not collide because they reside in separate namespaces.

~~~text
Kubernetes Cluster
|
+-- Namespace: team-a
|     Deployment / Pod / Service / Secret / Role
|
+-- Namespace: team-b
|     Deployment / Pod / Service / Secret / Role
|
+-- Namespace: data
|     StatefulSet / Service / Secret / Role
|
+-- Cluster-scoped resources
      Nodes / Namespaces / ClusterRoles / CRDs / ...
~~~

Namespaces partition **administrative objects** and serve as the scope for many policies. However:

- Pods in namespace A **do not receive automatic network isolation** from Pods in namespace B simply by being in different namespaces.
- Certain resources such as **Node, Namespace, and ClusterRole** are **cluster-scoped**, not owned by any single namespace.
- **RBAC permissions on the Kubernetes API** do not create a packet firewall between workload A and workload B.
- Each namespace **does not get its own Linux kernel or cluster control plane**; tenants share underlying infrastructure per architecture.
- A **ServiceAccount token** or Kubernetes Secret does not become unreachable to a compromised Pod if RBAC, mounts, or credential handling are misconfigured.

### Three Boundaries to Distinguish

| Boundary | Prevents | Does Not Automatically Prevent |
|---|---|---|
| **Namespace naming/scope** | Resource name collisions across namespaces; scopes object visibility | Pod A connecting to Pod B's IP/port |
| **RBAC** | Users/ServiceAccounts performing unauthorized Kubernetes API actions | Direct TCP/HTTP traffic between Pods if the network permits |
| **NetworkPolicy/CNI** | L3/L4 connections not matching applied policies | Whether the caller holds a valid JWT for a tenant/resource |

**Never use the phrase "namespace isolation" as an absolute security promise** without specifying which layers are enforced and which paths have exceptions.

## 3. Default Pod Networking Model and Security Implications

Kubernetes expects a Pod networking model where **each Pod has an IP on the cluster network** and can communicate per the CNI implementation. In many clusters, Pods in different namespaces can connect to one another via **Pod IP or Service**, unless blocked by network policies, firewalls, or other controls.

~~~text
Namespace team-a                      Namespace team-b
----------------                      ----------------
Pod gateway                           Pod catalog
IP 10.244.1.10                        IP 10.244.2.20
        |                                   ^
        | TCP / HTTP :8080                  |
        +-----------------------------------+
                 cluster network

What must be verified: is a NetworkPolicy/CNI/SG/mesh
enforcing a DENY decision on this flow?
~~~

This is a **logical model**; Pod CIDRs, overlays, routing, NAT, and firewall placement vary across CNIs and cloud providers.

### Why Separating Namespaces Does Not Stop Lateral Movement

If a service in **team-a** is compromised, an attacker can attempt to reach Redis/databases, admin APIs, or metrics in **team-b** if network paths remain open. Namespaces can hide objects in the API via RBAC, yet **workloads are not restricted to calling only Services they can list in the Kubernetes API**. Pod IPs, DNS names, or addresses found in configs/logs can still be used to initiate connections.

That is why **east–west segmentation** must be built on **required flows and identity**, not merely splitting names into folders.

## 4. Defense in Depth Across Multiple Namespaces

~~~text
      External / VPN / Partner
                |
         Cloud Firewall / LB
                |
         Ingress / Gateway
                |
     +------------------------+
     | Kubernetes Cluster     |
     |                        |
     | Namespace team-a       |
     |   Pod gateway          |
     |      |                 |
     |      | NetworkPolicy   |
     |      | + mTLS          |
     |      v                 |
     | Namespace team-b       |
     |   Pod catalog          |
     |      |                 |
     |      | NetworkPolicy   |
     |      v                 |
     | Namespace data         |
     |   Database Pod         |
     +------------------------+
                |
        App auth / IAM / Audit
~~~

| Layer | Question It Must Answer |
|---|---|
| **Cloud routing/firewall** | Which external networks have routes to the cluster, LBs, nodes, or Pods? |
| **Gateway/Ingress** | Who may enter the cluster, and where are hostnames and TLS terminated? |
| **NetworkPolicy** | Which Pods may send/receive traffic to which Pods on which protocol/port? |
| **Service mesh / mTLS** | Do workload peers have cryptographically verified identities? |
| **Application authorization** | Does the caller have permission for the specific method and object/tenant? |
| **Kubernetes RBAC** | Which principals may administer Pods, Services, Secrets, and NetworkPolicies? |
| **Admission / Pod Security** | Who may deploy `privileged`/`hostNetwork`/`hostPath` Pods or modify labels? |
| **Observability** | Is there evidence of ALLOW/DENY verdicts, bypass traffic, and policy drift? |

**Each layer's responsibility must be defined.** A CNI can filter L3/L4 efficiently yet has no idea whether a ServiceAccount is authorized to read Tenant B's records.

## 5. Cross-Namespace Service Discovery

Kubernetes DNS generally lets Pods locate Services in other namespaces via fully qualified or namespace-qualified names.

~~~text
Namespace: team-b
Service:   catalog-api
DNS FQDN:  catalog-api.team-b.svc.cluster.local
Port:      8080/TCP (example)

Caller in team-a:
  catalog-api.team-b.svc.cluster.local:8080
~~~

**`cluster.local` is a common cluster domain**, not guaranteed in every cluster. Always check the **actual cluster domain, DNS search paths, and Service names** in authorized configs.

### Short Names vs. Fully Qualified Names

| Caller in `team-a` Uses | Possible Interpretation |
|---|---|
| **`catalog-api`** | Resolved first via `team-a`'s search domain if present |
| **`catalog-api.team-b`** | May expand via DNS search suffixes to the Service in `team-b` |
| **`catalog-api.team-b.svc.cluster.local`** | Explicitly identifies Service and namespace in the illustrative cluster domain |
| **`10.244.2.20`** | Calls Pod IP directly, bypassing Service names without bypassing NetworkPolicy |

**DNS resolution is not authorization.** Resolving **`catalog-api.team-b.svc.cluster.local`** does not mean the Pod is permitted to connect or call the API. Conversely, **blocking DNS** only hinders name lookup, not connections to already-known IPs.

### A Service Does Not Mean "Only Same-Namespace Callers"

Standard Kubernetes Services **do not automatically block callers from other namespaces**. A **`ClusterIP`** Service can be called by Pods across the cluster if routes and policies allow. A Service's namespace scopes its resource name, not an allowlist of callers.

## 6. NetworkPolicy: The Standard Model

**NetworkPolicy** in API **`networking.k8s.io/v1`** specifies which network connections are permitted to/from **selected Pods**. Policies take effect only when **the network implementation/CNI supports and enforces** them.

~~~text
NetworkPolicy object
      |
      +-- namespace (policy scope)
      +-- podSelector (Pods governed by policy)
      +-- policyTypes: Ingress / Egress
      +-- ingress rules: source peers + ports
      +-- egress rules: destination peers + ports
      |
      v
CNI/network dataplane implements allowed flows
      |
      v
Actual Pod traffic
~~~

Key points:

1. **NetworkPolicy is a namespaced resource**; **`podSelector` selects Pods only within the policy's namespace**.
2. **`namespaceSelector`** inside ingress/egress peers can match Pods in other namespaces.
3. **`policyTypes`** determines which directions of the selected Pods are isolated.
4. **Ingress** rules define permitted sources sending traffic to the selected Pods.
5. **Egress** rules define permitted destinations receiving traffic from the selected Pods.
6. **There is no explicit deny action with first-match ordering in standard NetworkPolicy**. Permitted flows are the union of policies selecting a Pod.
7. CNIs and cloud dataplanes may offer **extended policies** distinct from standard NetworkPolicy; never infer their semantics from the core resource alone.

### NetworkPolicy Primarily Expresses L3/L4

Rules match sources/destinations by Pod/namespace/IP block and port/protocol. It is **not a firewall for HTTP methods, URL paths, gRPC services, JWT claims, or user tenants**. Controlling those attributes requires a gateway, service mesh authorization, or the application itself.

## 7. Which Pods Does `podSelector` Select?

A NetworkPolicy in **`team-b`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-policy
  namespace: team-b
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress: []
~~~

When enforced properly by the CNI, this policy isolates **ingress** for **Pods labeled `app=catalog-api` in namespace `team-b`**, without selecting identically labeled Pods in `team-a`.

### Empty Selector Case

~~~yaml
podSelector: {}
~~~

In **`spec.podSelector`**, an empty selector means **all Pods in the policy's namespace**. This is essential for setting **namespace-wide default-deny ingress/egress**, yet is a common source of mistakes if an author confuses **`{}`** with "no Pods."

### Do Not Assume All Pods with the Same Label Are the Same Workload

Labels are orchestration metadata; if a tenant can modify Pod labels in its namespace, using labels to grant network access **lets the tenant join the trusted source group**. Production policies must pair with **RBAC/admission/namespace ownership** to prevent label-spoofing impersonation.

## 8. `namespaceSelector` and `podSelector`: AND vs. OR

This is the single most important cross-namespace configuration pitfall to master.

### One `from` Item Containing Both Selectors: AND

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: team-a
        podSelector:
          matchLabels:
            app: approved-gateway
    ports:
      - protocol: TCP
        port: 8080
~~~

Meaning: only **Pods with `app=approved-gateway` located in namespace `team-a`** match that peer item. The two selectors are **combined with AND** inside the same list element.

### Two Separate `from` Items: OR

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: team-a
      - podSelector:
          matchLabels:
            app: approved-gateway
    ports:
      - protocol: TCP
        port: 8080
~~~

Completely different meaning: **every Pod in namespace `team-a`** *or* **Pods labeled `app=approved-gateway` in `team-b` (the policy's namespace)** will match. This can grant vastly broader access than intended.

| Syntax | Selected Sources |
|---|---|
| Both **`namespaceSelector` + `podSelector`** in one item | Matching Pods inside matching namespaces |
| Two items, one `namespaceSelector`, one `podSelector` | Union of all Pods in selected namespaces AND matching Pods in the policy's namespace |
| Only **`podSelector`** in a peer | Pods in **the policy's own namespace** |
| Only **`namespaceSelector`** | Every Pod in the selected namespaces |
| Peer **`podSelector: {}`** | All Pods in the policy's namespace (if no `namespaceSelector` accompanies it) |
| Peer **`namespaceSelector: {}`** | Any namespace, per empty-selector semantics |

**Never guess YAML indentation.** One misplaced hyphen alters the entire allowed source set. Explicitly test the unexpected cases: another Pod in `team-a`, an identically labeled Pod in `team-b`, and a Pod in an unauthorized namespace.

### The `kubernetes.io/metadata.name` Label

In modern Kubernetes supporting this standard label, **`kubernetes.io/metadata.name`** on each Namespace reflects its name and makes selectors clear. On older clusters or custom setups, **inspect actual labels**. When using custom labels such as **`security-zone=trusted`**, ensure only authorized administrators can apply or edit labels governing security boundaries.

## 9. Ingress Isolation and Egress Isolation Are Two Separate Decisions

Suppose a gateway Pod in **`team-a`** calls a catalog Pod in **`team-b`**.

~~~text
team-a / gateway                  team-b / catalog
          |                               ^
          |  TCP destination port 8080    |
          +-------------------------------+
               egress            ingress
          policy at A        policy at B
~~~

Under standard NetworkPolicy semantics, check:

1. Is the **source Pod's egress** isolated? If so, an egress rule must permit the destination.
2. Is the **destination Pod's ingress** isolated? If so, an ingress rule must permit the source.
3. Are **other policies** selecting either Pod adding extra allowances?
4. Do cloud firewalls, CNI extensions, mTLS, or application auth impose further checks?

### When No Policy Selects a Pod

Under standard NetworkPolicy semantics, a Pod not isolated in ingress or egress by any active policy is **not restricted by NetworkPolicy in that direction**, even if other cluster controls apply. Creating a new namespace **does not automatically make it default-deny**.

### Return Traffic

When an outbound connection is permitted by policy, **return traffic for that established connection** is generally allowed by NetworkPolicy semantics without writing reverse rules as in stateless NACLs. However, tracking timeouts and fragmented/unusual traffic can vary by dataplane. **Never extrapolate a single passing HTTP test to all protocols or CNIs.**

## 10. Additive Union: Multiple Policies Do Not Override One Another

Standard NetworkPolicy uses **additive** semantics: when multiple policies select the same Pod, allowed connections equal the **union of applicable allow rules**. There is no "higher-priority deny overriding an allow" rule in this resource.

~~~text
Policy A for catalog:
  allow ingress from team-a gateway -> TCP/8080

Policy B also selects catalog:
  allow ingress from any namespace -> TCP/8080

Effective ingress:
  open to any namespace selected by Policy B

Policy A cannot narrow Policy B.
~~~

| Scenario | Logical Outcome |
|---|---|
| One **`ingress: []`** policy selects Pod | Pod is ingress-isolated unless another policy allows |
| Policy allows `A→Pod TCP/8080` | `A→Pod TCP/8080` is permitted within other layers' bounds |
| Add policy allowing `B→Pod TCP/8080` | Both A and B are permitted |
| Add new default-deny policy while an allow-all policy exists | **Does not narrow** the existing allow-all |
| Delete the sole allow policy | Previously permitted flows are blocked |

**There is no rule numbering like firewall ACLs.** To restrict access, inspect every policy selecting the Pod and every allow rule they union—including policies deployed by other controllers or charts.

## 11. Proper Default-Deny Ingress and Egress

### Namespace Default-Deny Ingress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: team-b
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

This selects **every Pod in `team-b`** and places them under ingress isolation. Without additional allow policies, new inbound traffic is blocked under NetworkPolicy semantics **within CNI enforcement scope**.

### Default-Deny Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: team-b
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

This isolates outbound traffic from `team-b` Pods. Without extra allow rules, DNS, databases, telemetry, token validation, and essential services will fail. **Never roll out default deny in production without inventorying dependencies and having a recovery plan.**

### Bidirectional Default Deny

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: team-b
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

**Goal:** establish a baseline paired with **separate allow policies** per requirement. **Warning:** because of additive union, this baseline alone **does not eliminate overly broad permissions granted by other NetworkPolicies**. Auditing effective policies is mandatory.

## 12. Allowing Ingress from a Gateway in Another Namespace

Suppose **`team-b`** runs **`app=catalog-api`** listening on TCP/8080. Only **`app=approved-gateway`** Pods in namespace **`team-a`** are permitted to call `catalog` under the traffic contract.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-team-a-gateway
  namespace: team-b
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: team-a
          podSelector:
            matchLabels:
              app: approved-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

### Reading Accurately

- Policy **lives in `team-b`** and selects **`app=catalog-api` Pods in `team-b`**.
- One **`from`** item combines **`namespaceSelector` AND `podSelector`**: only matching gateway Pods in `team-a`.
- Port **TCP/8080** is the **destination port on the catalog Pod**, not the client source port.
- Provided **no other policy widens access**, other sources are denied ingress by this policy.
- If `team-b` already applies **default-deny ingress**, this policy adds the exact permitted flow.

**Never treat network permission as business authorization.** Catalog must still authenticate service/user identities and enforce authorization per API resource and tenant.

### Additional Checks

1. Does **`app=approved-gateway`** actually exist and can only authorized owners set it?
2. Does namespace **`team-a`** carry the matching label?
3. Does the catalog Pod listen on TCP/8080 on the Pod IP?
4. Does another policy select `catalog` with a broader allow?
5. Is the source gateway **egress-isolated**, requiring a matching egress rule?
6. Does the CNI enforce NetworkPolicy on the nodes running these Pods?

## 13. Allowing Egress from the Source Namespace to Catalog

If **`team-a`** enforces default-deny egress, add an egress rule allowing **`approved-gateway`** to reach the catalog Pod. Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-catalog-egress
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: approved-gateway
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: team-b
          podSelector:
            matchLabels:
              app: catalog-api
      ports:
        - protocol: TCP
          port: 8080
~~~

### Both Ends Matter

~~~text
team-a / approved-gateway             team-b / catalog-api
      |                                       ^
      |  Egress allow to team-b Pod:8080      |
      +---------------------------------------+
                   Ingress allow from team-a gateway

NetworkPolicy allows on both ends
  + valid routing/CNI
  + listening process
  + TLS/auth/authorization
  => yields an application working as intended.
~~~

**The egress policy above places the source gateway under egress isolation**: if the gateway also needs DNS, an identity service, logging, a CA, or another database, each egress dependency needs its own rule. Enabling this policy alone without mapping dependencies can cause an outage.

## 14. DNS Egress Under Default Deny

In many clusters, workloads need DNS to resolve **Services in other namespaces**. After enabling default-deny egress, failures often appear as **name resolution timeouts** rather than explicit "NetworkPolicy DENY" messages.

### Example Allowing UDP and TCP/53 to CoreDNS Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-coredns-egress
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: approved-gateway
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

### Why You Cannot Copy This YAML Blindly Across Clusters

This is a **template for clusters running CoreDNS Pods labeled `k8s-app=kube-dns` in `kube-system`**, not a universal config. A cluster may use:

- **NodeLocal DNSCache** or a node DNS proxy instead of direct connections to CoreDNS Pods.
- A cloud DNS resolver or dedicated endpoint with different addresses, namespaces, or labels.
- **CNI/eBPF Service load balancing** changing when ClusterIP-to-Pod-IP translation occurs.
- DNS over TCP, split-horizon resolvers, or external identity lookups requiring dedicated rules.
- Cluster-wide policies or host-network traffic with distinct semantics.

Before writing DNS allow rules:

1. Check the **Pod's actual resolver** (not just an assumed Service IP).
2. Trace the **path, pre/post-NAT destination addresses**, and where the CNI evaluates policy.
3. Check actual namespace/Pod labels and DNS ports in use.
4. Restrict to approved resolvers only; never open outbound DNS to the whole Internet.
5. Test both **DNS resolution and the TCP app call**; passing DNS does not prove the API is permitted.

### Why Does DNS Need TCP/53?

Standard DNS uses UDP/53, yet TCP/53 is also part of DNS under many conditions. Never assume "UDP only" always suffices. If DoT/DoH or managed DNS is used, protocols, ports, and destinations change and must be inventoried separately.

## 15. Controlled Intra-Namespace Traffic

A namespace does not let Pods inside it communicate freely once default-deny isolates traffic. You can permit selected **same-namespace** connections, while avoiding treating the entire namespace as a flat trust zone.

### Allow All Pods in `team-b` to TCP/9090 (Illustrative Only)

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-same-namespace-metrics
  namespace: team-b
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector: {}
      ports:
        - protocol: TCP
          port: 9090
~~~

**Peer `podSelector: {}`** here selects **every Pod in `team-b`**, not "no Pods" or "every Pod in the cluster." In namespaces shared across workloads or tenants, exposing metrics to the whole namespace may be overly broad.

### Tighter Version

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: approved-metrics-collector
    ports:
      - protocol: TCP
        port: 9090
~~~

This time only **`app=approved-metrics-collector` Pods in `team-b`** match the peer. If the collector lives in another namespace, use **`namespaceSelector` AND `podSelector`** and protect label ownership.

**Same namespace does not mean equal data privileges.** Mixing a dev test workload and a production app in the same namespace blurs trust boundaries, yet separating namespaces alone does not replace NetworkPolicy.

## 16. `ipBlock`: When to Use CIDRs

**`ipBlock`** specifies CIDR network ranges, usually helpful for **destinations outside label-selected Pods** such as partner networks or external service endpoints.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-partner-https
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: approved-gateway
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

**`203.0.113.0/24` is a documentation IP range**, not a real partner endpoint to deploy. In production, IP allowlists require formal agreements and change management.

### Important Caveats

- An **`ipBlock`** checks only IP addresses, verifying neither server nor user identity.
- **`except`** excludes a subrange within that CIDR per policy syntax; it is not an ordered firewall deny rule.
- Pod and Service IPs can rotate and get translated by the CNI; **never use `ipBlock` instead of `namespaceSelector`/`podSelector` for Pod-to-Pod traffic** when durable workload-based rules are desired.
- With **ClusterIP/NodePort/LoadBalancer**, whether policy sees **pre- or post-DNAT/SNAT addresses** depends on the implementation and path; never assume a static `ipBlock` behaves identically everywhere.
- To filter by **FQDN or URL**, standard NetworkPolicy offers no reliable domain or HTTP path filter; use an egress gateway/proxy or verified extension.

## 17. Service vs. Pod IP: Which Object Does Policy Actually Target?

Standard NetworkPolicy applies to **Pods**, not directly to **`Service`** resources. A Service is a routing/load-balancing abstraction targeting backend Pods or endpoints.

~~~text
Gateway Pod team-a
       |
       | DNS: catalog-api.team-b.svc.cluster.local
       v
ClusterIP Service team-b
       |
       +----> Pod catalog-1 (10.244.2.20)
       |
       +----> Pod catalog-2 (10.244.3.21)
                         |
             NetworkPolicy at destination Pod
~~~

### When Service DNS Works Yet Requests Still Fail

- **EndpointSlice** lacks ready endpoints due to selector or readiness failures.
- Service **`port`/`targetPort`** mismatches the port actually bound inside the Pod.
- Source has **egress deny** or destination has **ingress deny**.
- NetworkPolicy matches Pods using **different labels** than the Service selector.
- Gateway/sidecar/service mesh requires mTLS or specific workload identity.
- CNI dataplane or node routing has an error.
- Backend application returns **`401`/`403`/`5xx`**, not an L3/L4 drop.

**Service selectors and NetworkPolicy selectors are independent.** A Service selecting the right Pod does not ensure policy permits callers to reach it, and policy allowing a Pod does not ensure the Service has ready endpoints.

## 18. Cross-Namespace Traffic via Ingress, NodePort, and LoadBalancer

External requests do not originate from a Pod in a client namespace. They may traverse proxies, nodes, and NATed addresses before reaching backends.

~~~text
Internet / Partner / VPN
         |
    Cloud LoadBalancer
         |
  Ingress/Gateway controller
    namespace ingress-system
         |
       Service team-b
         |
       Pod catalog team-b
~~~

### Key Inspection Points

| Point | Security Questions |
|---|---|
| **Cloud LB / firewall** | Public or private? Which source CIDRs may reach listeners? |
| **Ingress controller / Gateway** | Which namespace runs routes and TLS? Where are auth and rate limits? |
| **ClusterIP Service** | Is there a valid path from the gateway to backend Pods? |
| **NodePort** | Are node ports reachable from external networks? |
| **LoadBalancer Service** | Did a provider provision an unintended public endpoint? |
| **Destination NetworkPolicy** | Does it see traffic from the gateway Pod, node IP, or post-NAT address? |
| **App** | Does the request carry valid identity and method/tenant authorization? |

**Never assume selecting `ingress-system` in NetworkPolicy is enough** if controller-to-backend traffic lacks the expected Pod source identity due to `hostNetwork`, node traffic, or NAT. Trace the packet path and check CNI documentation.

### Cross-Namespace Route Permission Does Not Equal Network Reachability

Permitting an admin to point an Ingress/Gateway route at a Service **does not automatically open NetworkPolicy**, nor does it grant business permissions. Conversely, an open network path can allow direct Pod/Service connections even if no Ingress route exists.

## 19. Gateway API `ReferenceGrant` and Cross-Namespace References

**Gateway API** governs **route attachment** and **cross-namespace references**. When a route in one namespace references a backend Service in another namespace, **`ReferenceGrant`** lets the target namespace **explicitly permit the reference** under Gateway API semantics.

### Example: Service in `team-b` Allowing `team-a` `HTTPRoute` References

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-team-a-route-to-catalog
  namespace: team-b
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: team-a
  to:
    - group: ""
      kind: Service
      name: catalog-api
~~~

This is a **conditional example**: valid only when the cluster has Gateway API CRDs/controllers installed supporting **`ReferenceGrant`** at the matching API version/schema. Different Gateway API versions expose **`ReferenceGrant` under different API versions**, so check discovery before applying. **Never deploy unverified version templates.**

### Two Separate Permissions

1. **Route attachment:** Gateway listeners specify which route kinds and namespaces may attach via **`allowedRoutes`** or controller mechanisms.
2. **Backend reference:** Namespace `team-b` uses `ReferenceGrant` to authorize `team-a` routes to reference `catalog-api`.

**`ReferenceGrant` is not NetworkPolicy**; it does not allow TCP/8080 from the gateway to the Pod and does not replace authorization in `catalog`. It governs **cross-namespace configuration references**, not transport security.

### Standard Ingress and Namespaces

With **standard Kubernetes Ingress**, backend Services are normally referenced within **the same namespace** as the Ingress per schema. Do not assume core Ingress allows cross-namespace backends like Gateway API `ReferenceGrant`; controller extensions or `ExternalName` workarounds carry different semantics and require separate security reviews.

## 20. Shared Systems: DNS, Monitoring, PKI, and Control-Plane Dependencies

A production Pod often requires multiple **legitimate cross-namespace flows**:

| Initiator | Dependency | Flow | Why Needed |
|---|---|---|---|
| `team-b` App | `kube-system` DNS service | UDP/TCP DNS | Service/backend resolution |
| `team-b` App | Identity provider / auth API | TCP/TLS per API | Identity/permission checks |
| `team-b` App | PKI/CA or secrets service | Per architecture | Certificate rotation / trust |
| `monitoring` collector | App metrics | TCP/9090 (example) | Telemetry scraping |
| Logging/trace agent | Collector backend | TCP/TLS per agent | Operations and forensics |
| Ingress/Gateway | `team-b` App | TCP/8080 or TLS | Routing caller requests |
| `team-b` App | `data` Database | TCP/5432 (example) | Authorized data access |

**Never open all of `kube-system` or `monitoring` to every Pod just because they are "internal systems."** Privileged service accounts, control-plane agents, and security components require **strictly separated identity, routing, and policies**.

### Control Plane Rarely Uses Simple Pod-to-Pod Paths

The Kubernetes API server, kubelet, CNI agents, DNS daemons, admission webhooks, cloud load balancers, and metadata services follow **platform-specific networking paths**. Standard NetworkPolicy **does not guarantee coverage of all node/control-plane traffic**. Inventory **true control-plane dependencies** before enabling default deny, especially with webhooks or eBPF dataplanes.

## 21. `hostNetwork`, Node Traffic, and Exception Paths

**`hostNetwork: true`** puts a Pod in the node's network namespace; such traffic may bypass standard Pod-IP NetworkPolicy enforcement depending on the CNI and version.

~~~text
Regular Pod team-b
  Pod IP: 10.244.2.20
  Policy may be enforced at Pod endpoint

hostNetwork Pod / Node process
  Node network namespace
  Node IP / host routing and services
  Different enforcement boundaries possible
~~~

### Points to Verify

1. **Node-to-Pod traffic** has special semantics; never assume policy blocks every connection originating from the Pod's host node.
2. **`hostNetwork` Pods** can present node IP/source characteristics different from regular Pods.
3. Some CNIs provide extended **host firewalls / host policies**; these are not default features of standard NetworkPolicy.
4. **Kubelet health/readiness probes** and node daemons follow special paths not governed solely by namespace rules.
5. **NodePort, `externalTrafficPolicy`, and source NAT** can alter source identity/IP at policy evaluation points.
6. With sidecar/service meshes, redirected traffic affects how source and destination are observed.

**Never enable `hostNetwork` or privileged Pods just to work around a NetworkPolicy issue.** Verify the real path, coordinate with CNI/cluster owners, and roll out changes with rollbacks.

## 22. IPv4, IPv6, and Dual-Stack Policies

Kubernetes clusters can run IPv4, IPv6, or dual-stack per cluster/CNI setup. Pods can hold multiple Pod IPs across stacks, and Services can hold multiple ClusterIPs. **NetworkPolicy must be tested across every active address family.**

~~~text
team-a gateway
  IPv4: 10.244.1.10
  IPv6: 2001:db8:244:1::10  (documentation address)
        |
        v
team-b catalog
  IPv4: 10.244.2.20
  IPv6: 2001:db8:244:2::20  (documentation address)
~~~

**`2001:db8::/32`** is an IPv6 documentation prefix, not a live deployment range. Essential checks:

- Are A/AAAA DNS records returned, and do clients select families per policy?
- Are NetworkPolicy Pod/namespace selectors supported by the CNI on both IPv4 and IPv6?
- When using **`ipBlock`**, IPv4 CIDRs never cover IPv6 traffic.
- Are cloud firewalls/SGs/LBs and v6 routes aligned with ingress/egress policies?
- Are required ICMPv6/PMTUD packets allowed across other firewall layers?
- Are there **public IPv6** bypass paths when only IPv4 was tested from the cluster?

**A PASS or DENY test on IPv4 does not prove equivalent IPv6 behavior.** Re-run the connectivity matrix whenever enabling dual-stack or adding new Service address families.

## 23. Multi-Cluster and Hybrid Cloud: Beyond Local NetworkPolicy Scope

A namespace in Cluster A **is not the same namespace in Cluster B**. NetworkPolicy in Cluster A governs Cluster A's Pods per its CNI; it **does not enforce identity or trust policies** on workloads in Cluster B.

~~~text
Cluster A                       Cluster B
Namespace team-a                Namespace team-b
    Pod A                            Pod B
       |                              ^
       |     VPN / peering / mesh      |
       +------------------------------+
         Cloud routing + firewall
         mTLS/service identity
         policies at both endpoints
~~~

### Cross-Cluster Design

1. Check for **IP/CIDR overlaps** between clusters and whether NAT/translation applies.
2. Verify VPN/peering/transit has **bidirectional** routes and matching ingress/egress policies.
3. Determine cross-cluster service discovery (**DNS, Multi-Cluster Services, mesh, or gateways**).
4. Ensure service identity / trust domains accept **only approved workloads**.
5. Check whether an intermediate gateway rewrites Cluster B's source to the gateway IP, affecting selectors or `ipBlock`.
6. Verify cloud SG/NACL/network firewalls and two-hop TLS.

**Never equate "`team-b`" in two clusters simply because the namespace names match.** Identity must bind to the cluster/trust domain, service account, and trustworthy authentication.

## 24. Service Mesh, mTLS, and Workload-Level Permissions

**NetworkPolicy** allows or blocks traffic based on network attributes and selectors. A **service mesh** provides workload identity and **mTLS** for service-to-service connections, plus service-identity/route authorization where supported.

~~~text
    Pod gateway in team-a
     workload identity A
             |
    NetworkPolicy egress
             |
           mTLS
             |
    NetworkPolicy ingress
             |
    Pod catalog in team-b
     workload identity B
             |
    Application resource authorization
~~~

### Separating Three Questions

| Layer | Question |
|---|---|
| **NetworkPolicy** | Which source Pod/namespace may reach the target Pod's port? |
| **mTLS / service identity** | Which peer is authenticated by trusted certificates/identities? |
| **Authorization** | Which methods and tenants/objects may that caller access? |

A valid mTLS channel **does not authorize every RPC**. When a gateway acts on behalf of an end user, the gateway's identity differs from the end user's; backends need signed tokens or trusted context to authorize users.

### Bypass Paths and Verification

- Are sidecars injected while another Pod/port retains a **direct unproxied path**?
- Is a namespace set to **optional mTLS** or `PERMISSIVE` mode allowing cleartext?
- Are specific workloads or ports excluded from proxy redirection?
- Do CA, trust domains, and certificate rotation work across HA and DR paths?
- Could a peer in **`team-a`** use a different ServiceAccount while sharing Pod labels allowed by NetworkPolicy?

**Never take a mesh dashboard showing "mTLS enabled" as proof that no bypasses exist**; verify identity and network enforcement at the exact boundaries.

## 25. RBAC, ServiceAccount, Pod Security, and Tenant Boundaries

Effective namespace isolation restricts **who can modify objects that shape boundaries**:

| Component | Permissions to Audit | Impact |
|---|---|---|
| **Namespace RBAC** | Who can create/update Pods, Deployments, Services? | Can spin up new endpoints or attach Pod labels |
| **NetworkPolicy RBAC** | Who can add allow policies? | Additive NetworkPolicy: a broad rule weakens isolation |
| **Namespace labels** | Who can alter `security-zone`/`tenant` labels? | A namespace can self-enroll into a trusted selector |
| **ServiceAccount** | Tokens, Kubernetes API rights, cloud workload IAM | Credential leakage or privilege escalation |
| **Pod Security Admission** | Admission per namespace standard/policy | Restricts `privileged`, `hostNetwork`/`hostPath`, capabilities |
| **ResourceQuota/LimitRange** | Resource limits per namespace | Mitigates noisy neighbors; not a network firewall |
| **Secrets/ConfigMaps** | Scope and read/mount access | Keep tokens/secrets out of poorly controlled shared namespaces |
| **Controllers/CRDs** | Which controllers can create Services/LBs/policies? | Can alter exposure without directly editing Pods |

### Labels Are Policy Signals, Not Cryptographic Identities

If NetworkPolicy permits every Pod in namespaces labeled **`environment=trusted`**, anyone able to edit Namespace labels controls membership. If policy allows **`app=approved-gateway`**, anyone permitted to launch Pods with that label gets treated like the gateway on the network.

To protect boundaries:

- Restrict label and policy edits with **RBAC and admission**.
- Enforce **mTLS identity / ServiceAccount attestation** for sensitive connections.
- Separate namespaces and administrative duties across untrusted tenants.
- Restrict creation of **`privileged`/`hostNetwork`** workloads.
- When strict isolation is needed between adversarial tenants, evaluate **separate clusters/nodes/trust domains** rather than namespaces alone.

**RBAC governs the Kubernetes API, not application HTTP requests.** You still need both NetworkPolicy and resource-level application authorization.

## 26. Threat Modeling Cross-Namespace Traffic

Namespace isolation design starts with **assets to protect, valid callers, and trust-boundary crossings**. Suppose:

~~~text
External user
     |
Ingress/Gateway (team-a)
     |
     | Allowed: HTTPS/TCP -> catalog:8080
     v
Catalog API (team-b)
     |
     | Allowed: TCP -> inventory-db:5432
     v
Inventory DB (data)

Untrusted workloads (sandbox)
     X no direct access to catalog admin/DB
~~~

### Risk Scenarios

| Threat | Possible Path | Compensating Controls |
|---|---|---|
| **Lateral movement** | `sandbox` Pod calls `catalog`/admin Pods directly | Default-deny + Pod/namespace-scoped allows |
| **Direct database access** | `team-a` Pod calls DB directly instead of via `catalog` | DB ingress allow strictly for `catalog` Pods |
| **Label impersonation** | Tenant sets `app=approved-gateway` | RBAC/admission + mTLS service identity |
| **Policy widening** | Namespace owner adds broad allow NetworkPolicy | Restrict policy edits; lint + approval |
| **Cross-tenant data access** | Caller allowed on TCP/8080 queries another tenant's item | Object-level authorization |
| **Ingress bypass** | In-cluster Pod calls Pod IP, skipping WAF/gateway | NetworkPolicy + app auth, never assume ingress-only |
| **Control-plane bypass** | `hostNetwork`/privileged or node path bypasses standard Pod rules | Admission + host controls + CNI extensions where needed |
| **Egress exfiltration** | Compromised Pod sends data to external APIs/DNS | Egress policy/proxy, logging, appropriate DLP/monitoring |
| **Availability disruption** | Default deny breaks DNS, CA, or telemetry | Dependency inventory, staged rollout, runbooks |
| **Resource exhaustion** | One tenant starves nodes or services | ResourceQuota, runtime limits, rate limits, autoscaling |

### Trust-Boundary Questions

1. Which namespaces represent **organizational/environment groupings**, and which hold genuinely untrusted tenants?
2. Who can **create Pods, edit labels, create NetworkPolicies, or modify Gateways/Services**?
3. Which applications require bidirectional business communication?
4. Are there **direct Pod IP paths**, NodePorts, or `hostNetwork` paths outside the gateway?
5. Do service identity and network identity **diverge after NAT or mesh proxying**?
6. What can a compromised service do with its **Kubernetes API token** under RBAC?

**Never build policies solely from a list of namespace names.** Document **initiator → destination → protocol/port → owner → authorization → tests** for every flow.

## 27. Designing a Traffic Contract and Phased Rollout

### Example Approved Flow Matrix

| Flow ID | Source | Destination | Port | Expected |
|---|---|---|---|---|
| **FLOW-01** | `team-a/approved-gateway` | `team-b/catalog-api` | TCP/8080 | ALLOW |
| **FLOW-02** | `team-b/catalog-api` | `data/inventory-db` | TCP/5432 | ALLOW |
| **FLOW-03** | `team-a/approved-gateway` | Approved DNS | UDP/TCP/53 | ALLOW |
| **FLOW-04** | `monitoring/collector` | `team-b/catalog-api` | TCP/9090 | ALLOW if metrics port active |
| **FLOW-05** | `sandbox/unknown-pod` | `team-b/catalog-api` | TCP/8080 | DENY |
| **FLOW-06** | `team-a/approved-gateway` | `data/inventory-db` | TCP/5432 | DENY |
| **FLOW-07** | `team-b/catalog-api` | Arbitrary Internet | TCP/443 | DENY unless egress approved |
| **FLOW-08** | `team-b/catalog-api` | Auth/PKI/logging APIs | Per real service | Scoped ALLOW |

### Safe Deployment Sequence

1. **Survey:** inventory Services, EndpointSlices, Pod labels, NetworkPolicies, ingress/egress, DNS, and IAM/mesh.
2. **Baseline:** document active paths, owners, and criticality.
3. **Design:** author default-deny + allow policies and test cases; compute **additive union** across all existing policies.
4. **Lint/review:** verify namespace/Pod selectors, YAML list indentation, ports, IP blocks, and `policyTypes`.
5. **Staging:** verify CNI enforcement and test positive/negative traffic, DNS, and dual-stack.
6. **Canary:** apply to a selected Pod subset/namespace if tooling and architecture support it.
7. **Production:** roll out within a change window with metrics, owners, and rollback ready.
8. **Post-check:** continuously audit drift, unauthorized sources, policy bypasses, and policy-editing RBAC.

**Note:** a namespace-wide default-deny policy immediately affects **all selected Pods upon enforcement**, not always allowing direct canarying. To limit blast radius, you can begin with a **`podSelector` targeting a specific workload**, then expand after verifying dependencies and confirming no broad allow policies remain.

## 28. Observability and Read-Only Inspection Commands

No single standard Kubernetes API command outputs the **effective allow/deny matrix** resulting from combining all NetworkPolicies with cloud/CNI extensions. You must combine **config objects, topology, CNI telemetry, and tests from representative sources**.

### Inspect Namespaces and Labels Used in Selectors

~~~bash
# Use only authorized kubeconfig/context and read permissions.
kubectl get namespaces --show-labels
kubectl get pods -n team-a -L app -o wide
kubectl get pods -n team-b -L app -o wide
~~~

### Inspect Policies in Relevant Namespaces

~~~bash
kubectl get networkpolicy -n team-a
kubectl get networkpolicy -n team-b
kubectl describe networkpolicy -n team-b allow-team-a-gateway

# Read policy YAML to check selectors and ports.
kubectl get networkpolicy -n team-b -o yaml
~~~

**Never treat successful `get`/`describe` output as proof of CNI enforcement.** It confirms only the resource in the Kubernetes API; inspect your cluster's network implementation and actual traffic outcomes.

### Inspect Target Services and Endpoints

~~~bash
kubectl get svc -n team-b
kubectl get endpointslices -n team-b
kubectl describe svc catalog-api -n team-b
~~~

Endpoints change with readiness and rollouts; record **timestamps** and check live backend state rather than treating a single inspection as permanent.

### Inspect RBAC and Test-Account Permissions

~~~bash
# Queries current permissions without creating policies.
kubectl auth can-i get networkpolicies -n team-b
kubectl auth can-i create networkpolicies -n team-b
kubectl auth can-i get secrets -n team-b
~~~

**`can-i`** evaluates Kubernetes authorization for the active context (and related policy hooks), without necessarily reproducing every admission/identity condition of other users. Use only authorized identities and **never print Secret contents** into docs or logs.

### Log Sources to Correlate

| Source | What It Can Show | Limitations |
|---|---|---|
| **Kubernetes API audit** | Who created/edited Namespaces, Pods, NetworkPolicies, Services | Does not prove packets were blocked |
| **CNI flow/deny telemetry** | Source/dest/port and dataplane action where supported | May rely on sampling, aggregation, or specific paths |
| **DNS/CoreDNS metrics** | Resolution errors/latency, query counts | DNS PASS does not equal TCP allow |
| **Cloud firewall/flow logs** | Traffic at LB, node, SG, and VPC layers | May miss east–west overlay flows |
| **Service mesh/gateway** | Peer identity, methods, auth decisions | Misses paths bypassing the proxy |
| **Application logs** | JWT/tenant/resource authorization, response statuses | Does not replace packet-level evidence |
| **Tracing** | Hop chains, latency, and cancellations | Sampling may miss rare errors |

**Absence of drop logs does not prove absence of DENY.** Exporters might be disabled, logs uncollected, probes routed elsewhere, or the CNI might not log policy drops.

## 29. Runbook: Cross-Namespace Request Times Out or Is Denied

### Step 1 — Gather Context

1. Source **namespace/Pod/labels/ServiceAccount/node/Pod IP** and target **namespace/Service/backend Pod/port**.
2. Exact DNS name, resolution output, ClusterIP, Pod IP, address family, and timestamp.
3. Status of **CNI, NetworkPolicy, mesh, cloud routes/SGs, and Ingress/Gateway** along the path.
4. Is the error a **DNS timeout, TCP timeout/refused, TLS failure, HTTP 401/403/5xx, or gRPC status**?
5. Most recent changes to **labels, policies, endpoint selectors, Services, deployments, CNI, or namespaces**?

### Step 2 — Branch by Cause

~~~text
Client team-a cannot call catalog team-b
                     |
             Does DNS resolve?
              /           \
             No            Yes
             |              |
     DNS egress path     Service has ready endpoints?
                              /        \
                             No         Yes
                             |           |
                      Readiness/labels   Does TCP reach Pod?
                                          /      \
                                         No      Yes
                                         |        |
                                  Source egress   TLS/mTLS and
                                  + target ingress app authorization
                                  + route/CNI     + service behavior
~~~

### Step 3 — Compute Effective Policy

- List **all policies selecting the source Pod** for egress.
- List **all policies selecting the destination Pod** for ingress.
- Check **`podSelector`/`namespaceSelector` AND vs. OR**, real labels, and protocols/ports.
- Look for **`allow-all`/additive rules** granting unintended access.
- When using `ipBlock` or Services, inspect **NAT/source identity** at CNI enforcement.
- Check **CNI plugin/version** and extended policies, `hostNetwork`, and node traffic.

### Step 4 — Remediate with Approval

1. Identify the **exact minimal missing rule** and source/target owners.
2. If DNS is missing, allow only approved resolvers per verified topology.
3. If selectors mismatch, fix **exact namespace/Pod membership** rather than inserting an empty `namespaceSelector` just to make things pass.
4. If a policy is overly broad, narrow or delete **the exact over-permissive policy**; adding another default-deny will not revoke an additive allow.
5. If the CNI does not enforce policies, never claim the policy is active; deploy an appropriate network enforcement mechanism.
6. Attach a change ticket, expected impact, rollback owner, and before/after ALLOW/DENY tests.

### Step 5 — Post-Check

Verify **valid gateway calls `catalog`**, **`catalog` calls database**, **`sandbox` cannot reach `catalog`**, **gateway cannot reach DB directly**, DNS works, authentication/authorization remain intact, and observability captures evidence. Checking only a single HTTP 200 GET without testing unauthorized sources is insufficient security verification.

## 30. Case Study 1: Separate Namespaces, Database Still Reachable

**Hypothetical scenario:** A cluster has **`sandbox`**, **`team-b`**, and **`data`**. Admins put each workload in its own namespace and lock down RBAC so developers can view only `sandbox` resources. However, no NetworkPolicies exist, and the database exposes a ClusterIP Service on TCP/5432.

### Observations

~~~text
Namespace sandbox:
  Pod demo-client
  Kubernetes API RBAC: cannot read Secrets in namespace data

Namespace data:
  Service inventory-db.data.svc.cluster.local:5432
  Pod inventory-db
  NetworkPolicy: no policy isolating DB ingress

Network result in hypothetical cluster:
  Pod sandbox -> inventory-db:5432
  TCP connection succeeds
~~~

**Risk:** network reachability exists even though RBAC blocks API object reads. If DB auth is weak or credentials leak, a low-trust Pod becomes a foothold to access data.

### Fixing the Exact Boundary

1. Design **default-deny ingress** on the `data` namespace / DB Pods.
2. Allow traffic strictly from **`catalog` Pods in `team-b`** to TCP/5432 via an AND selector.
3. If `catalog` is egress-isolated, add the matching source egress rule.
4. Verify **database authentication/TLS**, credentials, and schema privileges.
5. Test `sandbox` to DB (**DENY**) and `catalog` to DB (**ALLOW**).
6. Protect permissions to edit NetworkPolicies and labels used as trust signals.

**Lesson:** Namespace RBAC never blocks direct TCP connections; NetworkPolicy and DB identity must work together.

## 31. Case Study 2: Wrong Indentation Lets Every `team-a` Pod Call Catalog

**Hypothetical scenario:** Only **`approved-gateway`** in `team-a` should reach `catalog` in `team-b`. Policy reviewers missed a misplaced hyphen:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: team-a
  - podSelector:
      matchLabels:
        app: approved-gateway
~~~

### Impact

- The **`namespaceSelector`** item allows **every Pod in `team-a`**.
- The **`podSelector`** item allows **Pods with that label in `team-b`**.
- The two items are **ORed**, not ANDed.
- A non-gateway Pod in `team-a` passes L3/L4 network checks if other layers permit.

### Fix

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: team-a
    podSelector:
      matchLabels:
        app: approved-gateway
~~~

Both selectors sit inside **one list item**, forming AND. After fixing, inspect other policies to ensure none **broadly allow `team-a`** due to additive semantics.

### Critical Negative Tests

1. **`team-a` `approved-gateway`** → `catalog` TCP/8080: ALLOW.
2. **`team-a` `unapproved-worker`** → `catalog` TCP/8080: DENY.
3. **`approved-gateway`-labeled Pod inside `team-b`** → `catalog` TCP/8080: DENY unless another same-namespace rule allows it.
4. **`sandbox` client** → `catalog` TCP/8080: DENY.

**Lesson:** Syntactically valid YAML can still be a **segmentation vulnerability**. Reviewers must understand list nesting and allowed-source matrices.

## 32. Case Study 3: Enabling Default-Deny Egress Breaks DNS

**Hypothetical scenario:** `team-a` already had an egress policy allowing **`approved-gateway → catalog`**. After enabling namespace-wide default-deny egress, the gateway fails to resolve `team-b` Service names, logging **name resolution timeout**.

### Synthetic Evidence

~~~text
Client: team-a/approved-gateway
Destination DNS name: catalog-api.team-b.svc.cluster.local
Destination TCP: catalog-api:8080
Egress policy:
  allow catalog Pod TCP/8080
  no verified allowance for actual DNS path

Observed:
  DNS resolution fails
  Direct TCP outcome: not yet tested
~~~

### Proper Investigation

1. Inspect Pod DNS config, resolver address, and **cluster DNS mode**.
2. Check CoreDNS/NodeLocal DNSCache, labels, ports, and CNI path.
3. Review source egress policies and any provider policies.
4. Add a **narrow DNS allow matching the actual resolver** for UDP/TCP as needed.
5. Verify name resolution first, then RPC/HTTP to `catalog`.
6. Still verify **`sandbox` cannot call `catalog`**, avoiding opening broad egress/ingress to fix DNS.

**Lesson:** NetworkPolicy egress can break **service discovery** before RPCs begin; separate DNS failures from TCP ingress denies, TLS errors, and application authorization.

## 33. Safe Hands-On Exercise: Evaluating Cross-Namespace Isolation

This lab uses **three hypothetical namespaces (`team-a`, `team-b`, and `sandbox`)** and can be completed **on paper** or on an **authorized lab/staging cluster**. Never apply default-deny to production or delete live NetworkPolicies just to generate evidence. If lacking rights to run test Pods, analyze using **manifests and simulated data**.

### 33.1. Scenario

~~~text
Namespace team-a:
  Pod app=approved-gateway
  Pod app=unapproved-worker

Namespace team-b:
  Service catalog-api :8080
  Pod app=catalog-api

Namespace sandbox:
  Pod app=sandbox-client

Desired:
  team-a/approved-gateway -> team-b/catalog-api TCP/8080: ALLOW
  team-a/unapproved-worker -> team-b/catalog-api TCP/8080: DENY
  sandbox/sandbox-client -> team-b/catalog-api TCP/8080: DENY
  team-a/approved-gateway -> approved DNS: ALLOW
~~~

**Lab prerequisites:** namespace/Pod labels actually match, the CNI enforces NetworkPolicy, the Service has healthy backends, and other network controls do not block valid flows. These conditions must be **verified**, not assumed.

### 33.2. Inspect Existing Resources Before Testing

~~~bash
# Run only on an authorized lab cluster.
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get pods -n team-a --show-labels
kubectl get pods -n team-b --show-labels
kubectl get networkpolicy -n team-a
kubectl get networkpolicy -n team-b
kubectl get svc -n team-b
kubectl get endpointslices -n team-b
~~~

Each **`get`** command only reads the Kubernetes API. However, Pod names, endpoints, Services, and internal addresses are **internal infrastructure details**; never paste real cluster outputs into public docs.

### 33.3. Analyze Selectors on Paper

In `team-b`, evaluate two policies:

~~~yaml
# Policy A: only gateway in team-a
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: team-a
        podSelector:
          matchLabels:
            app: approved-gateway
    ports:
      - port: 8080
        protocol: TCP
~~~

~~~yaml
# Policy B: includes an item for namespace sandbox
# allowing every Pod in sandbox to TCP/9090
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: sandbox
    ports:
      - port: 9090
        protocol: TCP
~~~

**Question:** If the `catalog` Pod listens on TCP/8080 and TCP/9090, which sources can reach each port when both Policy A and B select the Pod? Base your answer on the **union of allow rules**. If `sandbox` should not reach metrics on TCP/9090, Policy B creates **unintended exposure** and must be narrowed/removed; adding a third default-deny policy **will not disable it**.

### 33.4. Testing from an Authorized Lab Pod

If an **approved test Pod already exists and exec is authorized**, run low-volume read-only probes:

~~~bash
# Example: approved test Pod must exist and include nslookup.
kubectl exec -n team-a approved-gateway-test -- \
  nslookup catalog-api.team-b.svc.cluster.local

# Example: test Pod includes curl and /health endpoint is permitted.
kubectl exec -n team-a approved-gateway-test -- \
  curl --connect-timeout 2 --max-time 5 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  http://catalog-api.team-b.svc.cluster.local:8080/health
~~~

**Commands are not universally runnable on every cluster**: Pod names, URLs, image utilities, protocols, ports, and exec permissions vary by environment. Use **HTTPS with certificate verification** on protected paths; plaintext HTTP fits only isolated, approved labs.

When testing from **`unapproved-worker`** or **`sandbox`**, use only authorized test Pods and **a small number of requests**. A timeout alone could stem from **DNS, routes, Service endpoints, TCP policies, or the app**; correlate with CNI logs and effective rules to conclude **NetworkPolicy DENY** accurately.

### 33.5. Testing Application Authorization Separately

Suppose a caller is allowed on TCP/8080 yet **lacks authorization for Tenant B's catalog**. Expected response is **HTTP 403 or gRPC `PERMISSION_DENIED`** per API contract, **not a network timeout**. Never label a 403 response "NetworkPolicy FAIL": the network reached the app, and the application layer rejected it.

### 33.6. Test Record

~~~text
Test ID:               KNP-XNS-001
Cluster/context:       [approved cluster ID]
Environment:           [isolated lab or staging]
Timestamp/timezone:    [time]
Source namespace:      [name]
Source Pod + labels:   [resource and verified labels]
Source ServiceAccount: [identity, no token]
Destination namespace: [name]
Target Service/Pod:    [name, ready endpoint]
Destination port:      [TCP/UDP port]
DNS resolution:        [PASS/FAIL/NOT_TESTED]
Applicable egress:     [selected policies and matching rules]
Applicable ingress:    [selected policies and matching rules]
CNI enforcement:       [confirmed/unknown]
Network path:          [PodIP/ClusterIP/LB/Gateway/host path]
Expected network:      [ALLOW/DENY]
Observed transport:    [connect/timeout/refused/inconclusive]
TLS/application:       [verified/denied/not tested]
Effective verdict:     [PASS/FAIL/INCONCLUSIVE]
Evidence:              [flow log, config, trace without secrets]
Owner + next action:   [team/ticket]
~~~

**Declare isolation PASS only when unauthorized paths are genuinely blocked from the right test point while legitimate paths still work.** Testing from the wrong namespace, wrong Pod label, or wrong IP family is insufficient to claim policy enforcement.

## 34. Acceptance Matrix for Network Isolation and Cross-Namespace Traffic

| Test ID | Scenario | Expected |
|---|---|---|
| **XNS-01** | `team-a` Pod calls `team-b` Service with no isolating policy | Understand it is not blocked by NetworkPolicy by default; check other layers |
| **XNS-02** | Apply default-deny ingress to `catalog` Pod in lab | Unpermitted inbound flows are blocked |
| **XNS-03** | `team-a` `approved-gateway` calls `catalog` TCP/8080 | ALLOW per ingress/egress and business permissions |
| **XNS-04** | `unapproved-worker` in `team-a` calls `catalog` TCP/8080 | DENY at policy unless another allow exists |
| **XNS-05** | `sandbox` Pod calls `catalog` TCP/8080 | DENY per design |
| **XNS-06** | Pod with same gateway label inside `team-b` | Not mistakenly matched by `team-a` AND peer |
| **XNS-07** | YAML `from` splits two selectors into two items | Catches OR wider than intended |
| **XNS-08** | Unauthorized namespace label modification | RBAC/admission blocks network membership escalation |
| **XNS-09** | Tenant self-applies `app=approved-gateway` Pod label | Detects label impersonation risk |
| **XNS-10** | Two policies select the same `catalog` Pod | Effective allow is union, no deny override |
| **XNS-11** | Default-deny coexists with an allow-all policy | Does not falsely mark isolation as successful |
| **XNS-12** | `team-a` gateway is egress-isolated | Egress to `catalog` allowed; unapproved destinations blocked |
| **XNS-13** | `team-b` catalog is ingress-isolated | Only approved sources allowed on service port |
| **XNS-14** | Valid UDP/53 DNS egress | DNS resolution succeeds via actual resolver |
| **XNS-15** | Required TCP/53 DNS egress | Does not break legitimate DNS fallback/use cases |
| **XNS-16** | NodeLocal DNSCache or managed resolver | Policy matches actual topology rather than assuming CoreDNS Pods |
| **XNS-17** | ClusterIP Service has right selector but empty EndpointSlice | Triages Service readiness without blaming NetworkPolicy |
| **XNS-18** | Service `targetPort` mismatches Pod listener | Triages port/listener mismatch accurately |
| **XNS-19** | Pod calls another namespace's Pod IP directly | Policy still protects backend per CNI semantics |
| **XNS-20** | `ipBlock` to approved external CIDR | Egress matches exact CIDR without treating hostname as IP identity |
| **XNS-21** | LB/NodePort Service rewrites addresses | Understands source identity/NAT path for policy evaluation |
| **XNS-22** | Ingress controller uses `hostNetwork` | Checks node/host enforcement instead of assuming Pod source |
| **XNS-23** | Public Ingress routes to `catalog` | Both gateway auth and backend NetworkPolicy are valid |
| **XNS-24** | Gateway API `HTTPRoute` references cross-ns Service | Valid `ReferenceGrant` and separate network authorization |
| **XNS-25** | CNI lacks NetworkPolicy enforcement | Does not mark PASS solely because resource exists |
| **XNS-26** | Extended CNI policy also governs workload | Evaluates combined effective state, not just core NetworkPolicy |
| **XNS-27** | `hostNetwork` Pod probes backend | Verifies node/host paths and active policies |
| **XNS-28** | Same-namespace workload unauthorized for metrics | Restricts `podSelector` instead of opening entire namespace |
| **XNS-29** | Database namespace accepts only `catalog` backend | `team-b` catalog ALLOW; direct `team-a` gateway to DB DENY |
| **XNS-30** | Untrusted TLS/mTLS service identity | Connection rejected despite network ALLOW |
| **XNS-31** | Tenant A user tries reading Tenant B object | Application authorization denies |
| **XNS-32** | Dual-stack IPv4 and IPv6 | Policies and tests cover both address families |
| **XNS-33** | Cross-cluster path via VPN/gateway | Routes, firewalls, mTLS, and policies verified at both ends |
| **XNS-34** | NetworkPolicy updated via GitOps | Diff, review, owner, rollout, and rollback recorded |
| **XNS-35** | Temporary allow policy added then expired | Verified revocation; never left open indefinitely |
| **XNS-36** | Post-policy change DNS/API/tracing failure | Alerts fire at right layer with recovery path |
| **XNS-37** | CNI REJECT logs observed | Investigates real source/dest/port and matching policy |
| **XNS-38** | Missing CNI logs or traces on test path | Marked INCONCLUSIVE rather than claiming blocked |

### Conclusion Criteria

- **PASS:** clear evidence of matching source/namespace/labels, active CNI/policy enforcement, and expected network/app outcomes.
- **FAIL:** legitimate flow unintentionally blocked, or unauthorized flow crosses tested boundary.
- **INCONCLUSIVE:** missing observability, wrong client path, unverified CNI enforcement, or inability to separate DNS/network/auth.
- **NOT_APPLICABLE:** feature genuinely absent (e.g., dual-stack or Gateway API); document reason.

**Never rely on a single failed connection as sole proof that cross-namespace isolation is secure.** It might fail because the app is down or the hostname is wrong while another path to the backend stays open.

## 35. Common Mistakes

| Mistake | Consequence | Proper Practice |
|---|---|---|
| "Putting workloads in separate namespaces isolates their networks." | Pods still connect via PodIP/Service | Use NetworkPolicy/CNI and identity controls |
| "RBAC blocks viewing Services, so Pods can't connect to them." | API RBAC is not a packet firewall | Separate Kubernetes API and data plane |
| "ClusterIP is only callable from the same namespace." | Other namespaces can call it if paths permit | NetworkPolicy / mesh auth |
| "Failing DNS resolution means the network is isolated." | Direct Pod IPs may still be reachable | Positive/negative connectivity tests |
| "Having NetworkPolicy YAML means we are protected." | The CNI might not enforce it | Verify real CNI and datapath |
| "Default-deny blocks everything including old allows." | Additive union keeps broad allows active | Compute all policies selecting the same Pod |
| "Policies evaluate DENY then ALLOW in order like NACLs." | Core NetworkPolicy has no explicit deny priority | Understand additive allow semantics |
| "`podSelector: {}` selects zero Pods." | Selects all Pods in the policy's namespace | Audit empty selectors |
| "`namespaceSelector: {}` means current namespace." | Can select all namespaces | Avoid unintended empty selectors |
| "Two `from` items mean AND." | They create OR and widen scope | Put selectors in one item for AND |
| "One item with two selectors means OR." | Actually requires both conditions | Use YAML linters / test matrices |
| "Destination ingress policy alone is enough." | Egress-isolated sources can still block | Check policies on both sides |
| "Blocking egress doesn't affect DNS." | Service resolution can fail | Inventory resolvers and DNS policies |
| "`kube-system` DNS always has label `k8s-app=kube-dns`." | NodeLocal/managed DNS uses different paths | Inspect live topology |
| "Pod labels are unforgeable identities." | Tenants with rights can alter labels | RBAC/admission + mTLS identity |
| "`namespaceSelector` alone protects a single app." | Allows every Pod in the source namespace | Pair with `podSelector` in the same item |
| "Services have their own NetworkPolicy by Service name." | Standard NetworkPolicy selects Pods | Protect backend Pods and callers |
| "`ipBlock` is best for selecting Pod CIDRs." | Pod IPs/NAT change and CNI semantics vary | Use Pod/namespace selectors where suited |
| "No public Ingress route means Pods aren't directly reachable." | Service/Pod IP/NodePort paths may remain | Check all paths |
| "`ReferenceGrant` is a firewall." | Only authorizes configuration references | Separate NetworkPolicy and app authz |
| "Standard NetworkPolicy filters HTTP methods and JWTs." | Primarily L3/L4 | Gateway/mesh/app policies |
| "`hostNetwork` follows standard Pod policy rules." | Host paths/CNIs have exceptions | Admission and host firewalls / host policies |
| "One IPv4 test covers dual-stack." | IPv6 has separate routes and CIDRs | Test both IPv4 and IPv6 |
| "Mesh mTLS enabled means zero bypasses." | Excluded ports or direct traffic may exist | Verify paths and identities |
| "Connecting on TCP/8080 proves data-read authorization." | App authz can deny or fail | Verify object/tenant permissions |
| "Identically named namespaces across clusters are equivalent." | Trust domains and cluster identities differ | Cross-cluster auth and policies |
| "Just add a new policy to narrow an old broad allow." | Additive allows are never subtracted by another policy | Edit/delete the overly broad policy |
| "Block all traffic in production and open piecemeal safely." | Can break DNS, PKI, webhooks, and logging | Stage, inventory, rollback, and canary |
| "No CNI drop logs means no unauthorized traffic." | Log coverage and sampling have limits | Verify telemetry sources and authorized probes |

## 36. Self-Check Questions

1. What kinds of isolation do Kubernetes Namespaces provide, and what network isolation do they **not** provide automatically?
2. Why can a Pod in `team-a` call a Service in `team-b` even when the user lacks RBAC permission to view Services in `team-b`?
3. What is the typical DNS naming structure for a Service in another namespace? Is the cluster domain always `cluster.local`?
4. Why does blocking DNS not replace blocking Pod-to-Pod traffic?
5. Which namespace's Pods does NetworkPolicy select via **`spec.podSelector`**?
6. How does **`podSelector: {}`** at the `spec` level differ from an empty `podSelector` inside an ingress peer?
7. What logical operation is formed when one list item contains both **`namespaceSelector` and `podSelector`**?
8. What logical operation is formed when two `from` items split those selectors, and what risk arises?
9. Does standard NetworkPolicy offer ordered explicit DENY rules like AWS NACLs?
10. If two policies select the `catalog` Pod, how is effective allowed ingress calculated?
11. Why does adding a default-deny policy fail to override an existing allow-all policy?
12. When the source Pod is egress-isolated and the destination Pod is ingress-isolated, what must be configured on both sides?
13. Why don't you normally need reverse rules for every reply packet as in stateless Network ACLs?
14. When enabling default-deny egress, what causes DNS to fail?
15. Why can't a CoreDNS allow example using labels be copied verbatim to every cluster?
16. When should **`ipBlock`** be used, and why should it not be relied upon to filter Pod IPs?
17. Does a ClusterIP Service with ready EndpointSlices prove TCP is allowed by NetworkPolicy?
18. Why must direct Pod IP access be tested alongside Service calls?
19. How does an **`HTTPRoute` referencing a cross-namespace Service** in Gateway API relate to `ReferenceGrant`?
20. How do `ReferenceGrant` and NetworkPolicy govern different permissions?
21. Why can the source IP seen via Ingress, LoadBalancer, or NodePort differ from the expected Pod source?
22. Which assumptions of standard NetworkPolicy can `hostNetwork` Pods and node-originated traffic bypass?
23. Why does an IPv4 DENY not prove an IPv6 DENY in a dual-stack cluster?
24. Does a NetworkPolicy in Cluster A automatically protect an identically named namespace in Cluster B?
25. At which layers do service mesh mTLS and object-level authorization complement NetworkPolicy?
26. Who has permission to apply **`environment=trusted`** to a Namespace, and how does that affect network isolation?
27. Why can NetworkPolicy creation rights have security impact even if a user lacks permission to edit cloud firewalls?
28. Suppose a developer can attach **`app=approved-gateway`** to a Pod; what controls mitigate that risk?
29. Why don't `ResourceQuota` and Pod Security Admission replace network segmentation?
30. When `catalog` cannot reach the DB, how do you separate DNS, egress, ingress, TLS, and application errors?
31. Which read-only commands inspect Namespace labels, NetworkPolicies, and EndpointSlices?
32. What evidence proves the **CNI enforces** a policy rather than merely the Kubernetes API storing it?
33. In Case Study 2, why did the indentation bug widen the allowed source set?
34. Write an ALLOW/DENY matrix covering `team-a` gateway, `team-b` catalog, `data` DB, and `sandbox` workloads.
35. After fixing default-deny, why must you verify **both successful transactions and denied unauthorized access**?

## 37. Key Takeaways

**Namespaces are naming and administrative boundaries, not automatic network firewalls.** Pods across namespaces can typically discover and call one another via **Service DNS, ClusterIP, or Pod IPs** if the network permits. Achieving **namespace isolation** requires **CNI-enforced NetworkPolicies**, paired with RBAC/admission to protect labels and configs, plus TLS/mTLS and application authorization.

Standard NetworkPolicy primarily governs **L3/L4 ingress and egress on selected Pods** using **`podSelector`, `namespaceSelector`, `ipBlock`, and `protocol/port`**. The **additive union** rule means allowances across policies add together; **default-deny never overrides another broad allow**. Within one peer item, **`namespaceSelector` AND `podSelector`** combine; splitting them into two items yields **OR**. When isolating egress, inventory **DNS, identity providers, CA/PKI, logging, DBs, and real dependencies** rather than opening all namespaces to fix errors.

High-risk areas include **NAT/Service routing, Ingress/Gateway, `ReferenceGrant`, `hostNetwork`/node paths, IPv4/IPv6, multi-cluster, and label ownership**. These behave differently from naive NetworkPolicy assumptions or create bypasses when misunderstood. Reliable operations demand **port/flow inventories, policy reviews, staged rollouts, CNI telemetry, read-only checks, positive/negative tests, incident runbooks, and rollbacks**. Claim isolation is successful only with evidence that **rightful flows succeed, unauthorized flows are blocked, identities are verified, and data permissions remain enforced**.
