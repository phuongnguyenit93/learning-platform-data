# Network Policy for Service Discovery: Finding the Right Service, Permitting Only the Right Connections

In a microservices system, the `orders` service calls `payments` via `payments.apps.svc.cluster.local`. After enabling a **default deny egress** policy, the app starts throwing "name resolution failed." Operations opens port 53 so DNS works; the service name resolves successfully, yet HTTPS calls still time out. Someone proposes letting every Pod connect to every IP in the cluster to "get service discovery working again."

That suggestion fixes one symptom while potentially **shattering security boundaries**. Service discovery and application connectivity are **two separate flows with distinct authorization conditions**: a client needs permission to query the name resolver or service registry, and then permission to connect to the application endpoint—after which the destination app must still authenticate and authorize the request.

**Network policy for service discovery** means designing network rules and control-plane permissions so workloads can **locate the services they need**, without gaining rights to enumerate, alter registries, or reach arbitrary services across the infrastructure. This lesson belongs to the **API and network service security** chapter of **SECURITY_NETWORK_SECURITY**, connecting segmentation, firewalls, DNS, NAC, VPNs, IDS/IPS, TLS/mTLS, wireless networks, and cloud architecture.

**Principle:** **DNS/registries answer "where is the service?"; network policies answer "which network path is permitted?"; authentication/authorization answer "which actions may the principal execute?"**. Never use name resolution results or IP addresses as proof of authorization.

## 1. Learning Objectives

After this lesson, learners should be able to:

1. Describe **DNS-based service discovery**, **service registries/APIs**, and how service names resolve to concrete endpoints.
2. Distinguish the **discovery control plane**, **DNS/registry query path**, **data plane to the service**, and **application-layer permissions**.
3. Explain how **Kubernetes `NetworkPolicy`** selects Pods via labels, how ingress/egress policies combine additively, and why **default deny** does not automatically exempt DNS.
4. Design least-privilege policies for `orders` → DNS resolver → `payments`, covering **UDP/TCP 53**, Pod targets, namespaces, and application ports.
5. Recognize variations including **CoreDNS, NodeLocal DNSCache, headless Services, `ExternalName`, IPv4/IPv6 dual-stack, service meshes, and DNS proxying**.
6. Explain limitations of standard `NetworkPolicy` regarding **FQDNs**, service identity, multicast, and node/host protection.
7. Build positive/negative test matrices, threat models, telemetry, and controlled rollout/rollback workflows.

## 2. What Is Service Discovery and What Forms Exist?

When endpoints churn due to autoscaling, deployments, failovers, or Pod recreation, clients should not hardcode individual IPs. **Service discovery** lets clients look up logical services or current endpoints via environment mechanisms.

| Mechanism | How Services Are Found | Common Environments | Boundaries to Protect |
|---|---|---|---|
| **DNS-based discovery** | `A`/`AAAA`/`CNAME`/`SRV` queries and related mechanisms | Kubernetes DNS, internal DNS, cloud private DNS | Path to resolver, namespace visibility, answer integrity |
| **Kubernetes Service** | DNS name pointing to virtual Service IP or endpoints per Service type | Kubernetes clusters | Permissions to edit Services, EndpointSlices, DNS, Pod reachability |
| **Headless Service** | DNS can return multiple endpoint IPs directly instead of a virtual ClusterIP | Stateful workloads, database clusters | Dynamic endpoint IPs, client-side selection, Pod-selecting policies |
| **API-based service registry** | Clients/agents query a registry holding instances and health | Consul, Eureka, or custom registries | Registry client auth, read/write ACLs, transport security |
| **Service mesh discovery** | Data-plane proxies receive service identity/endpoints/config from control plane | Istio/Envoy and similar platforms | Proxy ↔ control-plane auth, mTLS, workload policies |
| **mDNS/zeroconf** | Local multicast service discovery | Wi-Fi/IoT/office LANs | L2 broadcast/multicast domains, metadata exposure, rogue responders |
| **Cloud service discovery** | Private DNS, managed registries, endpoint services, VPC/VNet DNS | Hybrid/cloud systems | IAM, security groups, routing, private endpoint policies |

No single network policy fits every discovery model. **Kubernetes `NetworkPolicy`** is this lesson's practical centerpiece, yet principles of **least privilege, trusted registries, egress controls, and service identity** apply equally to VMs, clouds, and corporate networks.

### 2.1. Service Name vs. Endpoint

Example:

~~~text
Service name:       payments.apps.svc.cluster.local
Service port:       8443/TCP
Service ClusterIP:  10.96.30.40       (illustrative address)
Endpoint Pod A:     10.244.2.18:8443  (illustrative address)
Endpoint Pod B:     10.244.4.21:8443  (illustrative address)
~~~

These IPs merely illustrate one cluster subnetting scheme and are **not universal conventions**. Likewise, `cluster.local` is common yet **configurable** per Kubernetes installation.

For a `ClusterIP` Service, DNS typically returns the **Service address** to clients. Cluster forwarding/load balancing then routes traffic to ready backend Pods. Note however:

- A **headless Service** (`clusterIP: None`) causes DNS to return **direct endpoint IPs**.
- **`ExternalName`** provides mainly a **DNS `CNAME`**, without creating a proxy or guaranteeing the target is authorized.
- Backends churn IPs as Pods restart; treating a previously resolved IP as a durable identity breaks easily.
- A `Service` can expose multiple ports; discovery **does not** authorize apps to use all of them.

### 2.2. Name Resolution Can Succeed While Connection Fails

~~~mermaid
flowchart LR
    A["orders Pod"] -->|"DNS query 53"| D["CoreDNS / DNS resolver"]
    D -->|"A/AAAA/SRV response"| A
    A -->|"TCP 8443"| S["payments Service"]
    S --> EP["payments Pod(s)"]
    EP --> DB[("Payment data")]
    P["NetworkPolicy / CNI"] -.->|"Enforce egress/ingress flows"| A
    P -.-> EP
    I["mTLS / API AuthN/AuthZ"] -.-> EP
~~~

This diagram shows logical paths: CNI policies execute at **plugin- and datapath-dependent enforcement points**, not as a single inline middlebox intercepting packets as drawn.

**Permitting DNS** only lets clients fetch an address. If `orders` lacks **egress to `payments`** or `payments` lacks **ingress from `orders`**, calls still fail. Conversely, opening IP reachability without application auth lets valid callers invoke unauthorized actions.

## 3. Mapping Trust Boundaries for Service Discovery

### 3.1. Four Distinct Paths to Map

1. **Client workload → DNS/registry:** querying names, endpoints, service metadata, or health.
2. **Registry/control plane → DNS/agent:** updating Service and endpoint lists based on read/watch permissions.
3. **Client workload → service endpoint:** actual TCP/UDP/gRPC/HTTPS carrying business data.
4. **Operator/controller → registry/configuration:** creating, editing, or deleting Services, routes, labels, EndpointSlices, certificates, and network policies.

The control-plane path where the Kubernetes API server serves CoreDNS watches **is completely different** from letting every application Pod access the Kubernetes API just to resolve DNS.

### 3.2. Data and Control Flows in Kubernetes

~~~mermaid
flowchart TB
    subgraph CONTROL["Control plane / management zone"]
       K["Kubernetes API server"]
       O["Operators / controllers"]
       R["Service / EndpointSlice state"]
       O -->|"RBAC-controlled writes"| K
       K --> R
    end
    subgraph SYSTEM["System namespace"]
       DNS["CoreDNS / DNS service"]
       NODE["NodeLocal DNSCache, if present"]
    end
    subgraph APPS["Application namespace apps"]
       ORD["orders Pod"]
       PAY["payments Pod"]
       SVC["payments Service"]
    end
    DNS <-->|"Authorized read/watch via API"| K
    ORD -->|"DNS UDP/TCP"| NODE
    NODE -.->|"Cache miss/forward when configured"| DNS
    ORD -->|"Service IP/endpoint request"| SVC
    SVC --> PAY
    FW["CNI NetworkPolicy + node/cloud firewall"] -.-> ORD
    FW -.-> PAY
    AUTH["Service auth/mTLS/API authorization"] -.-> PAY
~~~

In clusters **without NodeLocal DNSCache**, Pods query the DNS Service ClusterIP directly; the NodeLocal branch is optional. Some environments use CNI- or mesh-provided DNS proxies or external resolvers, so **verify `/etc/resolv.conf`, the DNS Service, and actual traffic paths** rather than guessing.

| Boundary | Risk If Misconfigured | Enforcement Point |
|---|---|---|
| **Pod → resolver** | Resolution fails or hits rogue resolver/zone | Egress policy, DNS proxy, endpoint config |
| **Resolver → Kubernetes API** | Stale Service/EndpointSlice updates or metadata leaks | RBAC/service accounts, API connectivity, auditing |
| **Pod → target workload** | Lateral movement or false timeouts | Pod ingress/egress policy, CNI datapath, cloud ACLs |
| **Workload → data** | Right service, wrong tenant/resource | mTLS, token scopes, application AuthZ |
| **Tenant → registry objects** | Spoofed Services or tampered labels/endpoints | RBAC, admission policies, namespace ownership |
| **Proxy/mesh ↔ control plane** | Bad routes/certs or leaked workload identity | Workload certs, authorization, management network |

**Names are often guessable; access must be hard to spoof.** DNS security or hiding service names never replaces network segmentation, identity, and authorization.

## 4. Kubernetes NetworkPolicy Mechanics: Exact Semantics Matter

Standard Kubernetes `NetworkPolicy` specifies **L3/L4** traffic rules across Pods, namespaces, and IP blocks. Actual enforcement requires a **network plugin/CNI supporting NetworkPolicy**; successfully creating the API object **does not prove packets are filtered**.

### 4.1. Policies Select Pods, Not Services by Name

Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sample-policy
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress: []
~~~

Meaning: **Pods in namespace `apps` labeled `app=orders`** become **egress-isolated**; `egress: []` permits zero outbound flows. **Ingress** to those Pods is unaffected unless another ingress policy selects them. Nor does this policy affect Pods in other namespaces.

Do not assume Pod IPs or DNS names work directly as selectors. In **standard Kubernetes `NetworkPolicy`**, `podSelector` and `namespaceSelector` match **labels**; `payments.apps.svc.cluster.local` **cannot** be written as a native `to: FQDN` target in standard `NetworkPolicy`.

### 4.2. Ingress and Egress Are Independent

- If no policy selects a Pod for **egress**, that Pod is not egress-isolated by standard `NetworkPolicy`.
- Once at least one policy selects a Pod and includes `Egress`, **only egress flows permitted by the union of all matching policies** are allowed per NetworkPolicy semantics.
- **Ingress** evaluates identically, yet **independently per direction**.
- For Pod → Pod connections when both sides are isolated, **source egress** and **destination ingress** must both be allowed. Return packets for permitted connections follow stateful policy/datapath semantics.
- Standard `NetworkPolicy` combines **additive allow rules** with **no explicit deny rules** overriding another allow. A "deny all" policy never overrides a separate allow policy.

Therefore:

> **Default deny + narrow allow rules** is the deployment model—not layered firewalls where "deny overrides allow."

### 4.3. Namespace and Pod Selectors: AND vs. OR

Inside a single `to` peer entry:

~~~yaml
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: finance
    podSelector:
      matchLabels:
        app: payments
~~~

**Both selectors in the same array item** mean **Pods labeled `app=payments` inside namespace `finance`**: an **AND** condition.

By contrast:

~~~yaml
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: finance
  - podSelector:
      matchLabels:
        app: payments
~~~

These are **two separate items** (OR): the first allows every Pod in `finance`, and the second allows `app=payments` Pods **in the policy's own namespace**. Confusing these two structures opens unintended access.

The `kubernetes.io/metadata.name` namespace label is auto-populated in modern Kubernetes versions; verify label availability on older or customized clusters. With custom tenant labels, ensure tenants cannot **self-label namespaces/Pods** to match whitelisted selectors.

### 4.4. IPBlock, Ports, and Selector Limits

| Attribute | Meaning | Caveat |
|---|---|---|
| `podSelector` | Selects Pods in policy namespace or peer Pods in selector context | Pod labels can change; guard label edit rights |
| `namespaceSelector` | Selects namespaces by label | Requires ownership and admission controls |
| `ipBlock.cidr` | Selects IP ranges with optional `except` exclusions | Poor default for dynamic Pod IPs |
| `ports` | Filters protocol/port, e.g., TCP 8443 or UDP 53 | Blind to HTTP methods, hostnames, or app permissions |
| `policyTypes` | Specifies `Ingress`, `Egress`, or both | Do not assume egress is denied just because an ingress policy exists |
| `podSelector: {}` in `spec` | Selects all Pods in the **policy namespace** | Handle carefully with deny-all/allow-all |

**Standard `NetworkPolicy` has no native FQDN policy** and cannot verify service identity certificates. Some CNIs offer **extended CRDs for FQDN, L7, identity, or egress gateways**; keep vendor extensions clearly distinguished from the core Kubernetes API.

## 5. DNS Lookup Is an Independent Network Request

### 5.1. Which Ports Do CoreDNS/`kube-dns` Use?

Standard DNS uses **UDP 53**; **TCP 53** must also be considered for large answers, retries, authorized transfers, or resolver policies. Do not restrict clients solely to UDP 53 if your environment uses DNS over TCP.

Notes:

- **DNS-over-TLS (DoT)** typically uses TCP 853, and **DNS-over-HTTPS (DoH)** uses HTTPS. Neither is the default path for standard Kubernetes Pods.
- DNS clients also interact with `nsswitch`, local stub resolvers, caches, mesh DNS capture, or sidecars.
- In Kubernetes, `kube-system` typically hosts resolver Pods behind a Service often named `kube-dns`, though exact names, labels, IPs, and topologies must be **verified per cluster**.
- **NodeLocal DNSCache** often listens on a node-local IP (such as a configured link-local address). Traffic to that resolver may behave differently from standard egress to CoreDNS Pods.

### 5.2. DNS Policy Must Follow the Real Resolver Path

~~~mermaid
flowchart TD
    C["App Pod wants to find payments"] --> R{"Which resolver is configured on Pod?"}
    R -->|"Cluster DNS Service"| S["DNS ClusterIP"]
    S --> K["CoreDNS Pod(s)"]
    R -->|"NodeLocal DNSCache"| N["Node-local address"]
    N -->|"Cache miss/forward per policy"| K
    R -->|"Custom/external resolver"| X["Approved resolver"]
    K --> A["DNS records/Service state"]
    X --> A
    A --> C
~~~

An allow rule matching `kube-system` + CoreDNS labels **can** work on compatible CNIs/datapaths, provided you verify:

1. Do Pods query the **ClusterIP** or **NodeLocal DNSCache**?
2. Does the CNI evaluate policy against the **Service IP pre-DNAT or backend Pod IP post-DNAT** in your deployment mode?
3. Do Pods or CoreDNS use `hostNetwork` or custom DNS proxies?
4. Are there separate DNS paths for IPv6 or cloud resolvers?
5. Does service-mesh DNS capture redirect lookups through a local proxy?

**Never "fix" DNS by opening UDP/TCP 53 to `0.0.0.0/0` when only an internal resolver is needed.** Opening outbound DNS to the Internet lets workloads query rogue resolvers, bypassing query logging and private DNS governance.

### 5.3. DNS Search Paths and `ndots`

A Pod may contain:

~~~text
/etc/resolv.conf (illustrative example):
nameserver 10.96.0.10
search apps.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

Values **depend on cluster settings**. For a short name like `payments`, resolvers cycle through search suffixes. Never assume `nslookup payments` emits only a single DNS query. Search paths, caching, and negative answers amplify query counts; monitor load and timing during DNS issues.

With split-horizon DNS, one hostname may resolve differently across zones/views. Always trace **right name → right IP → right route → right permissions**.

## 6. Hands-On Example: `orders` Discovers and Calls Only `payments`

Suppose namespace `apps` runs two workloads:

- `orders`: client calling the payment API.
- `payments`: HTTPS service on **TCP 8443**.

Service `payments.apps.svc.cluster.local` selects Pods labeled `app=payments`. Cluster DNS runs CoreDNS with hypothetical labels `k8s-app=kube-dns` in a namespace labeled `kubernetes.io/metadata.name=kube-system`.

**These are educational assumptions.** Never deploy policies before verifying **real labels, namespaces, CNIs, resolver paths, Service endpoints, and operational dependencies**.

### 6.1. Application Service (Reference)

~~~yaml
# Example Kubernetes Service, not a complete workload manifest.
apiVersion: v1
kind: Service
metadata:
  name: payments
  namespace: apps
spec:
  selector:
    app: payments
  ports:
    - name: https
      protocol: TCP
      port: 8443
      targetPort: 8443
~~~

Under normal cluster setups, this Service gets a **ClusterIP** and cluster DNS name, yet holds no endpoints if matching Pods are absent or unready. **A Service existing does not guarantee healthy backends.**

### 6.2. Default Deny for the Application Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: apps
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This selects **every Pod in `apps`**; with a supporting CNI, it isolates them in **both directions**. Every required flow must be explicitly permitted by additional policies.

**Impact to evaluate upfront:** not only `orders → payments`, but metrics scraping, log shipping, external probes, DB/queue links, identity providers, NTP, or control-plane calls depending on architecture. Never apply broad default-deny in production without a traffic inventory and rollback plan.

### 6.3. Allow `orders` to Query Only Managed DNS Resolvers

~~~yaml
# Illustrative for clusters where CoreDNS Pods carry k8s-app=kube-dns
# in kube-system, and CNI evaluates policies on Pod labels.
# Adjust if using NodeLocal DNSCache or DNS proxies.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-cluster-dns
  namespace: apps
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

**Step-by-step explanation:**

1. `podSelector` selects **source `orders`** in namespace `apps`.
2. Inside `to[0]`, namespace and Pod selectors combine via **AND**: matching only DNS-labeled Pods inside `kube-system`.
3. Only **UDP/TCP 53** is permitted; it does not open HTTPS to other `kube-system` Pods.
4. This policy **does not open TCP 8443 to `payments`**.
5. **Not guaranteed across all clusters**: if lookups traverse Service ClusterIP/NodeLocal/proxies or CNI evaluates elsewhere, test and adjust per vendor docs.
6. If **CoreDNS Pods themselves are ingress-isolated** in `kube-system`, add an **ingress allow for UDP/TCP 53** from legitimate query sources along the real path. An egress allow on `orders` does not override ingress deny on the resolver.

If `payments` also needs DNS to reach a DB or identity service, add a matching DNS rule for `payments`; this example **grants DNS strictly to `orders`** to demonstrate least privilege.

### 6.4. Allow `orders` to Connect to `payments` Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-to-payments
  namespace: apps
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
              app: payments
      ports:
        - protocol: TCP
          port: 8443
~~~

Because `to` contains only `podSelector`, it matches `app=payments` Pods **within the same `apps` namespace**—not similarly labeled Pods in other namespaces.

### 6.5. Allow `payments` to Receive Connections from `orders`

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-from-orders
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders
      ports:
        - protocol: TCP
          port: 8443
~~~

Because default-deny isolates both directions, **both `orders` egress and `payments` ingress must be allowed** under standard NetworkPolicy semantics.

### 6.6. Expected Outcomes

| Flow | Expected Result | Additional Conditions |
|---|---|---|
| `orders → CoreDNS UDP/TCP 53` | ALLOW | Resolver path and CNI match assumptions |
| `orders → payments:8443/TCP` | ALLOW | Healthy Service endpoints; TLS/app working |
| `orders → payments:5432/TCP` | DENY | No other policy permits this port |
| `orders → random Pod in apps:8443` | DENY | Random Pod lacks matching label |
| `payments → orders` new outbound connection | DENY | Unless explicitly allowed separately |
| `orders → external DNS/Internet` | DENY | No other egress allow; node/host exceptions depend on datapath |
| `orders → payments` via direct Pod IP | May ALLOW on 8443 | NP selects **target Pods**, without forcing clients through DNS first |

That final row is crucial: **NetworkPolicy permits traffic to matching Pods without requiring prior DNS queries.** A client knowing `payments`'s IP can connect directly if network policy and routes permit it. Proving service identity requires **TLS/mTLS hostname/workload verification and AuthZ**, not expecting clients to "ask DNS first."

## 7. Cross-Namespace Service Discovery and Tenant Isolation

Suppose `payments` moves to namespace `finance` while `orders` stays in `apps`. The full DNS name becomes `payments.finance.svc.cluster.local`.

### 7.1. Egress Policy Combining Two Selectors

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-to-finance-payments
  namespace: apps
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
              kubernetes.io/metadata.name: finance
          podSelector:
            matchLabels:
              app: payments
      ports:
        - protocol: TCP
          port: 8443
~~~

This policy **permits egress** to `payments` in `finance`; if destination Pods are ingress-isolated, add a matching **ingress rule in `finance`** permitting `orders` from `apps`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-from-apps-orders
  namespace: finance
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
          podSelector:
            matchLabels:
              app: orders
      ports:
        - protocol: TCP
          port: 8443
~~~

These two YAMLs are **alternative examples** for cross-namespace setups—do not stack them on top of the earlier examples without auditing additive allow rules.

### 7.2. Labels and Namespaces Are Security Assets Too

An often-overlooked risk: if a caller can deploy a Pod labeled `app=orders` or edit a namespace label to match a whitelisted value, it satisfies NetworkPolicy selectors despite lacking the real workload identity.

Therefore:

- Restrict rights to create/edit namespaces, Pods, labels, and service accounts via RBAC/admission controls.
- Never use client-controlled labels as the sole strong identity proof.
- Constrain security-sensitive labels, namespace ownership, and workload identities via admission policies.
- Pair with **mTLS/service accounts/IAM** and application authorization for business permissions.
- Monitor drift when `Deployment`, `Service`, `EndpointSlice`, or policies change.

**`NetworkPolicy` is not a Pod authentication system.** It filters based on metadata and traffic observed by the datapath. Hardening who sets metadata and launches Pods is part of the threat model.

## 8. `EndpointSlice`, Headless Services, and Dynamic Destinations

### 8.1. `EndpointSlice` and Instance Updates

Service controllers/authorized sources publish **`EndpointSlice`** objects tracking current Service backends. As Pods scale, roll, or flip readiness, endpoints update.

Distinguish carefully:

- **DNS returns names/addresses at a point in time**; caches, TTLs, and connection pools can retain stale endpoints briefly.
- **Pod-label NetworkPolicies** handle Pod IP churn far better than hardcoded IPs.
- **Service selectors** and **NetworkPolicy selectors** must stay aligned: if a Service selects `app=payments` while policy selects `role=payment-v1`, inconsistent labels during rollouts break connectivity.
- Selectorless Services or manually managed EndpointSlices carry a distinct trust model: lock down endpoint write rights and verify destination IPs/identities.

### 8.2. Headless Services

With `clusterIP: None`, clients receive backend Pod IPs directly. When endpoints churn rapidly, new connections follow fresh discovery while long-lived connections stick to older backends.

Matching targets by Pod labels lets compliant CNIs track churn seamlessly. Yet if discovery returns **out-of-cluster IPs**, label selectors will not cover them. Never assume egress to one ClusterIP protects every Service mode.

### 8.3. `ExternalName` and Outbound External Services

Kubernetes `ExternalName` typically returns a DNS alias/`CNAME` pointing outside the cluster. It **does not**:

1. Create a Service proxy to external IPs.
2. Open egress firewalls or NetworkPolicies.
3. Validate TLS certificates on the aliased hostname.
4. Stop clients from calling other IPs/hostnames directly.

When clients connect via an internal Service name while the remote server presents a certificate valid only for the external hostname, clarify **TLS/SNI/hostname validation** design—never "fix" it by disabling certificate checks.

### 8.4. IP/FQDN-Based Egress: An Important Limitation

Standard Kubernetes `NetworkPolicy` supports CIDRs via `ipBlock` and has **no** native `toFQDNs` field. For SaaS endpoints behind CDNs with rotating IPs or geo-DNS:

- Allowlisting a single static IP breaks when DNS shifts.
- Opening `0.0.0.0/0` or `::/0` to avoid breakage creates wide-open egress.
- Some CNIs/secure web gateways provide **FQDN-aware egress**, DNS proxies, L7 HTTP policies, or identity policies; recognize these as **vendor extensions** requiring checks on policy sync lag, caches, TTLs, `CNAME`s, IPv6, and bypasses.
- **Observing a valid DNS query does not bind subsequent sockets to that resolved IP.** Clients can use cached IPs, direct IPs, DoH, or rogue resolvers.

For public external APIs, egress gateways, TLS-verifying proxies, managed allowlists, and workload identities provide stronger protection than IP-only rules.

## 9. Do Not Confuse DNS Reachability with DNS Security

Permitting DNS queries is a **network reachability right**; it does not guarantee answers are authentic or target services are authoritative.

| Issue | How It Appears | Control Layers |
|---|---|---|
| **Rogue resolver** | Pod steered to unmanaged resolver | Egress caps, resolver configs, node security |
| **DNS poisoning/misconfig** | Wrong records, stale TTLs, zone leaks | DNSSEC where applicable, change control, logging, monitoring |
| **Service-name enumeration** | Callers guess names via DNS | DNS ACLs where available, minimize metadata; secure target connections primarily |
| **DNS tunneling/exfiltration** | Abusing queries as covert data channels | Resolver egress, query analytics, endpoint controls |
| **DoH/DoT bypass** | Apps querying external HTTPS/TLS resolvers | Egress/web policies, endpoint agents, app audits |
| **DNS amplification/abuse** | Query storms or abnormal traffic | Rate limits, capacity, caching, alerts |
| **Private DNS view leaks** | Internal names leaked to public resolvers | Split DNS and DNS egress restrictions |

**Do not assume blocking UDP 53 blocks all DNS**: DNS runs over TCP 53, DoT, DoH, or embedded app resolvers. Conversely, do not block all HTTPS blindly just because DoH uses 443 without understanding legitimate traffic.

### 9.1. CoreDNS Itself Needs Control-Plane Connectivity

A poorly scoped policy on `kube-system` can block CoreDNS from **reaching the Kubernetes API server** to watch Services/EndpointSlices, or from **forwarding to configured upstream resolvers**.

When securing DNS components, inventory separately:

- CoreDNS ↔ Kubernetes API server per cluster networking.
- CoreDNS ↔ upstream resolvers/forwarders if used.
- Health/metrics endpoints, logging, and resolver availability.
- NodeLocal DNSCache ↔ CoreDNS/upstreams and DaemonSet health.
- System-namespace policies, node firewalls, and control-plane networks; never assume standard `NetworkPolicy` governs `hostNetwork`/host processes identically.

Never grant all applications Kubernetes API rights just because DNS needs Service read/watch permissions. Keep **DNS ServiceAccounts/RBAC** strictly separate from app workloads.

## 10. Service Registries: Consul, Eureka, and Self-Managed Systems

With registry APIs, clients/agents may:

- **Register:** advertise instances/services and health status.
- **Discover/read:** query active endpoints for a service.
- **Watch/subscribe:** receive live endpoint updates.
- **Health check:** evaluate serving status per implementation.
- **Deregister:** withdraw stale endpoints on exit.

These operations carry **very different privilege levels**. An app merely calling `payments` should **never hold permissions to overwrite `payments` endpoints** or alter another service's health.

### 10.1. Separating Policy by Role

| Principal | Needed Permissions | Permissions to Deny |
|---|---|---|
| Application consumer | Read endpoints for permitted services | Edit registry entries, ACLs, admin APIs |
| Service instance/agent | Register/report health for its own identity | Register on behalf of other services |
| Registry controller | Manage instances within operator scope | Sharing one admin credential across every Pod |
| Operator | Investigate and apply approved config edits | Direct admin access from every app namespace |
| Security/automation | Audit, reconcile, revoke permissions | Logging raw tokens/secrets |

### 10.2. Registry Connections Need Both L3/L4 and L7 Protection

- **Network policy:** which Pods reach the registry endpoint, over which TCP/UDP ports and segments?
- **TLS/mTLS:** clients verify the true registry server and registry verifies callers where appropriate.
- **Registry ACL/RBAC:** which objects can each caller `read`, `register`, `update`, or `watch`?
- **Record integrity:** who may edit service names, tags, health, zones, addresses, and ports?
- **Egress/application policy:** after discovering an endpoint, callers still need connection rights and API permissions.

Never assume "registry uses TLS" means every client can edit records; nor does a registry ACL replace firewalls and application authorization.

### 10.3. Registry Poisoning and Manipulated Health State

If an attacker modifies `payments`'s endpoint to point to an attacker-controlled host, clients follow legitimate discovery to the wrong target. Defend by:

- Restricting agents/service identities to register only their own endpoints.
- Validating ownership, zone, namespace, and accepted address ranges.
- Enforcing TLS/mTLS verifying the **target service's server identity** after discovery.
- Alerting on anomalous endpoint/health changes and acting accounts.
- Never failing open ("registry unavailable → connect to any found IP").

## 11. Service Meshes, Sidecars, and NetworkPolicy

Service meshes deploy workload proxies handling discovery, mTLS, retries, and L7 authorization. Yet they **do not eliminate** network questions:

1. App containers still connect to local sidecars or inbound/outbound proxies.
2. Sidecars fetch configs/discovery from the **mesh control plane**.
3. Data-plane proxies connect to target service endpoints.
4. With mTLS, peer workload identity/authorization must still be verified.
5. Some apps may have **proxy-bypass** traffic requiring explicit policy.

When a sidecar shares the **Pod network namespace**, standard `NetworkPolicy` selects the **Pod**, rather than distinguishing individual containers/processes inside it like host firewalls. If meshes intercept packets, CNI-observed sources/destinations may differ from naive assumptions—verify CNI integration and real datapaths.

### 11.1. DNS Capture in Meshes

Some meshes intercept DNS or proxy DNS lookups through the local proxy before CoreDNS or registries. Allowing egress purely from Pods to CoreDNS may misalign with the actual enforcement point. Verify:

- Whether DNS capture is enabled, interception rules, and sidecar startup ordering.
- Backend resolver/control-plane paths and timeouts.
- Proxy-to-endpoint network rules.
- L7 authorization and ensuring DNS paths never bypass mesh security.

### 11.2. Can mTLS Replace NetworkPolicy?

**Not completely.** mTLS authenticates peers and encrypts channels within mesh scope; `NetworkPolicy` curbs **lateral movement and L3/L4 reachability**. Combine:

- **`NetworkPolicy`:** default deny + narrow source/destination/port allows.
- **Mesh `AuthorizationPolicy`** (if available): workload identity, method/path, service permissions.
- **API AuthZ:** end-user/tenant/object-level permissions.
- **Infrastructure IAM/RBAC:** governing edits to labels, routes, certificates, and policies.

If a sidecar is bypassed, mesh mTLS/policies may miss traffic; `NetworkPolicy` contains blast radius. If Pod selectors are spoofed, mTLS identities still block impostors.

## 12. Dual-Stack, Cloud, and Out-of-Cluster Discovery

### 12.1. IPv6 and Policy Parity

Dual-stack environments return `A` and `AAAA` records with IPv4/IPv6 Service/backend addresses. Test `NetworkPolicy` across both families:

- An IPv4 allow CIDR never includes IPv6.
- FQDNs can resolve to IPv6 preferred by the OS/Happy Eyeballs.
- Verify CNI/cloud network policies actually enforce IPv6 per design.
- Never assume failing IPv4 pings prove IPv6 gRPC/HTTPS is blocked.

Never open `::/0` just to silence IPv6 app timeouts. Verify DNS answers, routes, and destination workload/egress policies instead.

### 12.2. Cloud VPC/VNet and Hybrid Service Discovery

In hybrid clouds, on-prem resolvers may forward DNS queries to **cloud private DNS zones** across VPN/Direct Connect/ExpressRoute or dedicated interconnects. Align all layers:

| Layer | What to Check |
|---|---|
| DNS forwarding | Which zones forward where; which resolver IPs are permitted |
| Network routing | VPC/VNet/subnet/VRF routes to private endpoints |
| Security groups / cloud firewalls | Source workloads and ports to service endpoints |
| Kubernetes/CNI policy | Pod ingress/egress and DNS paths |
| Service identity | TLS hostnames, mTLS/authorization, token scopes |
| Observability | DNS queries, flow logs, discovery errors, cloud audits |

A private DNS name **does not make an app private** if its endpoint remains public or firewalls stay wide open; verify real exposure and identity.

### 12.3. mDNS on Wi-Fi/IoT Differs from Cluster Unicast DNS

mDNS commonly uses **multicast UDP 5353** on local links, potentially leaking device or service names (printers, IoT) across a shared broadcast/multicast domain.

Unlike Kubernetes ClusterIP DNS, multicast discovery relies on L2/VLANs, AP client isolation, multicast filtering, or inter-zone gateway proxies. **Kubernetes `NetworkPolicy` is not a general solution for Wi-Fi mDNS.** Design VLANs, firewalls/multicast gateways, NAC, and service publishing policies appropriately.

## 13. Threat Modeling: Ways Boundaries Break

| ID | Risk | Scenario | Controls & Verification |
|---|---|---|---|
| D01 | **Open DNS egress to Internet** | Pod queries rogue resolvers outside policy | Allow managed resolvers only; monitor DoH/DoT |
| D02 | **Missing TCP 53** | Large/truncated UDP answers or TCP retries fail | Test UDP and TCP DNS across response sizes |
| D03 | **Selector OR vs. AND mistake** | Exposes entire namespace or unrelated Pods | Review single-peer vs. multi-peer YAML blocks |
| D04 | **Label spoofing** | Attacker creates Pods bearing allowed labels | Namespace RBAC, admission controls, workload identity |
| D05 | **Default deny unenforced by CNI** | Policy object exists while traffic still flows | Verify CNI support; run negative network tests |
| D06 | **NodeLocal DNSCache overlooked** | DNS fails despite allowing CoreDNS Pods | Inspect `resolv.conf`, datapath, node/CNI policy |
| D07 | **CoreDNS loses Kubernetes API access** | Services/EndpointSlices change without DNS updates | RBAC, API connectivity, CoreDNS logs |
| D08 | **Registry record tampered** | `payments` endpoint points to attacker host | Registry RBAC, cert identity, change audits |
| D09 | **Overlapping/wrong Service selector** | Service routes to wrong Pods or another tenant | Label governance, EndpointSlice inspection |
| D10 | **Direct Pod IP bypasses discovery** | Caller connects without querying DNS | NetworkPolicy plus target mTLS/AuthZ |
| D11 | **Headless endpoint churn** | Stale IP times out or hits reassigned workload | Client retries/TTLs, label policy, identity checks |
| D12 | **`ExternalName` or CDN IP drift** | Egress allowlists break or open too wide | Verified FQDN-aware controls, egress proxies |
| D13 | **DoH/DoT bypass** | Client reaches external HTTPS/853 resolvers | Egress/web policies, endpoint governance |
| D14 | **IPv6 policy gap** | IPv4 blocked while `AAAA`/IPv6 connects | Dual-stack tests, IPv6 firewall/CNI rules |
| D15 | **Mesh DNS capture/sidecar bypass** | Policy misses real datapath | Test datapath, mesh identity, CNI integration |
| D16 | **Cross-tenant registry reads** | Client views another tenant's service metadata | Registry ACLs and namespace isolation |
| D17 | **Egress reaches Kubernetes API** | App Pod holds unnecessary API route/token | Kube RBAC, ServiceAccount controls, network scoping |
| D18 | **Stale health info** | Unhealthy endpoint stays selected | Health checks, readiness, retry budgets, SLOs |
| D19 | **DNS queries/logs leak metadata** | Query names reveal sensitive internal systems | Log RBAC, retention, redaction |
| D20 | **Additive allow policy widens access** | Separate policy adds `egress to any`, voiding default deny | Policy inventory, admission guardrails, drift detection |
| D21 | **Node/`hostNetwork` bypass assumptions** | Host process skips Pod NetworkPolicy unexpectedly | Node firewalls, CNI-specific controls, host hardening |
| D22 | **mTLS identity mismatches service** | DNS steers to attacker while TLS client skips checks | Certificate/hostname/workload ID verification |

### 13.1. Prioritizing Boundaries by Risk

1. **Protect registry integrity:** restrict Service/EndpointSlice/registry writes and verify target identity.
2. **Block lateral movement:** open app egress and service ingress strictly per real consumer/provider pairs.
3. **Prevent DNS bypasses:** enforce managed resolvers, telemetry, and DoH/DoT controls.
4. **Harden the control plane:** restrict ServiceAccount tokens, list/watch privileges, and management interfaces.
5. **Verify datapaths:** confirm CNI support, node-local/mesh/cloud behaviors, and IPv4/IPv6 parity.

Never assume "only port 53 is open" stops service discovery. Discovery also happens through registry APIs, metadata, logs, configs, or guessable naming. **The decisive control is denying unauthorized callers access to sensitive services and operations.**

## 14. Observability and Diagnostics from DNS to Service

### 14.1. Data Sources to Correlate

| Source | Information to Inspect | What It Isolates |
|---|---|---|
| **Application** | Queried name, timeouts, TLS errors, HTTP/gRPC status | DNS vs. TCP vs. AuthN/AuthZ |
| **Pod resolver config** | `nameserver`, `search`, `ndots` | Active resolver and search suffixes |
| **CoreDNS logs/metrics** | Query rates, RCODEs, latency, upstream errors | `NXDOMAIN`/`SERVFAIL`/timeouts |
| **NodeLocal DNSCache** | Cache hits, forwarding errors, health | Local cache vs. upstream failure |
| **Service/EndpointSlice** | ClusterIP, ports, endpoint IPs, readiness | Whether Service has active backends |
| **NetworkPolicy/CNI** | Selected labels, allow/deny flows, policy revisions | Blocked at egress vs. ingress |
| **Registry API** | ACL decisions, updating actor, service revisions, health | Unauthorized caller vs. bad record |
| **Mesh/proxy** | Service identity, routes, mTLS, proxy errors | Data-plane reachability vs. L7 denial |
| **Cloud/node firewall** | Routes, SG/ACL actions, node flow logs | External-to-cluster blocks |
| **API service** | TLS peer, token scopes, 401/403s, tenant decisions | Reached right target yet lacked permissions |

### 14.2. Isolating Faults by Symptom

~~~mermaid
flowchart TD
    A["orders cannot call payments"] --> D{"Did DNS lookup return an answer?"}
    D -->|"No"| DNS["resolv.conf, CoreDNS/NodeLocal, UDP/TCP 53, CoreDNS RBAC"]
    D -->|"Yes"| S{"Does Service have ready endpoints?"}
    S -->|"No"| ES["Service selector, EndpointSlice, readiness"]
    S -->|"Yes"| N{"Can TCP 8443 connect?"}
    N -->|"No"| NP["CNI ingress/egress, routing, Service NAT, node/cloud ACLs"]
    N -->|"Yes"| T{"Did TLS/mTLS succeed?"}
    T -->|"No"| TLS["Certificate, hostname, workload identity, mesh config"]
    T -->|"Yes"| H{"API returns success or 401/403/5xx?"}
    H -->|"401/403"| AZ["Check user/service identity and tenant/object rights"]
    H -->|"5xx"| BE["Backend dependencies, timeouts, retries, app logs"]
    H -->|"Success"| OK["Record path and policy as expected"]
~~~

**Passing DNS lookups do not prove application policies work; connection timeouts do not prove NetworkPolicy denied deliberately.** Run baseline checks from an authorized Pod and inspect logs at the enforcing layer.

### 14.3. Useful Operational Metrics

- DNS `NOERROR`, `NXDOMAIN`, `SERVFAIL`, timeout rates, and p95/p99 query latency.
- NodeLocal DNSCache or DNS proxy cache-hit and forward-error rates.
- Service/EndpointSlice counts, `ready` endpoint counts, and endpoint churn.
- Policy deny counts for `orders → payments` and unauthorized cross-namespace flows.
- TCP connection success/timeouts by service identity, port, and CNI policy version.
- mTLS handshake failures, HTTP 401/403/5xx, and business SLOs.
- Registry read/write audits, ACL edits, registration spikes.
- Drift in labels, namespace ownership, DNS resolver configs, and policy manifests.

Avoid logging raw access tokens, registry secrets, business payloads, or queries containing personal data unless required. For DNS/flow logs, include timestamps, Pod UID/namespace, and policy revisions so recycled IPs never confuse attribution.

## 15. Read-Only Verification Commands

Commands below are for **lab clusters or authorized clusters**. Never apply NetworkPolicies, stop DNS, or restart CNI/NodeLocal in production just for exercises. Never assume every container includes shell/`nslookup`/`curl`.

### 15.1. Verifying Service and EndpointSlice

~~~bash
# Inspect Service and endpoints in namespace apps.
kubectl -n apps get service payments -o wide
kubectl -n apps get endpointslice \
  -l kubernetes.io/service-name=payments -o wide

# Inspect Pod labels relevant to policies.
kubectl -n apps get pods --show-labels
~~~

If a Service has zero endpoints, check selectors, Pod readiness, and namespaces. Never widen network policies to open all ports to compensate for missing Service backends.

### 15.2. Inspecting DNS and Active NetworkPolicies

~~~bash
# Inspect DNS Services and system Pod labels.
kubectl -n kube-system get services
kubectl -n kube-system get pods --show-labels
kubectl get namespaces --show-labels

# Read policies without applying, deleting, or editing.
kubectl -n apps get networkpolicy
kubectl -n apps describe networkpolicy orders-allow-cluster-dns
kubectl -n apps get networkpolicy orders-egress-to-payments -o yaml
~~~

`kubectl describe` shows **configuration intent** and metadata only: confirming enforcement requires checking CNI capabilities, flow logs, and negative tests. **Do not assume every CNI emits policy-deny logs**; some provide only counters or limited telemetry.

### 15.3. Checking Resolvers and Name Lookups from Existing Pods

~~~bash
# Read-only commands inside an existing Pod/Deployment with tools installed.
kubectl -n apps exec deploy/orders -- cat /etc/resolv.conf
kubectl -n apps exec deploy/orders -- nslookup payments.apps.svc.cluster.local

# If the container includes getent, compare against OS resolution.
kubectl -n apps exec deploy/orders -- getent hosts payments.apps.svc.cluster.local
~~~

These assume `Deployment/orders` exists and includes `cat`, `nslookup`, and `getent`. Distroless images often omit them; rely on authorized lab diagnostics instead. Never spin up unmanaged privileged debug Pods in production clusters.

### 15.4. Checking TLS-Protected Services

In a lab with suitable tools, send a **non-mutating** request to an authorized endpoint:

~~~bash
# Example only when app exposes safe GET /healthz with valid host cert.
# Run inside an authorized lab Pod/container with curl.
curl --fail-with-body --show-error --silent \
  https://payments.apps.svc.cluster.local:8443/healthz
~~~

Never add `-k`/`--insecure` to bypass TLS errors. If the cert fails hostname matching, fix **SANs, SNI, service identity, or mesh TLS** rather than skipping peer verification. Depending on `curl` version, `--fail-with-body` may not exist; observe HTTP status via an equivalent flag.

An HTTP `200` proves only **that specific read request worked**. It does not prove write APIs enforce authorization.

## 16. Positive and Negative Test Matrix

| ID | Source and Action | Expected | Evidence |
|---|---|---|---|
| P01 | `orders` queries cluster DNS via UDP 53 | Resolves accurately | Resolver logs, response, policy path |
| P02 | `orders` queries DNS via TCP 53 | Resolves per server support | TCP flow, DNS answer |
| N01 | `orders` queries unlisted external DNS | Denied per egress policy | CNI/egress flows, baseline comparison |
| P03 | `orders` resolves `payments.apps.svc.cluster.local` | Returns current Service address | DNS record + Service/EndpointSlice |
| P04 | `orders` calls `payments:8443/TCP` | Network reachable; app completes TLS/AuthZ | Source/dest flows and app logs |
| N02 | `orders` calls `payments:5432/TCP` | Blocked by network policy | Policy/port evidence |
| N03 | `orders` calls Pod without `payments` label | Blocked absent another allow policy | Pod labels + deny flow |
| N04 | Unrelated Pod calls `payments:8443` | Denied by ingress policy | Ingress rule and flow logs |
| N05 | Tenant A user queries Tenant B DNS name | May resolve name, yet denied cross-tenant access | Network + app AuthZ |
| P05 | Scale `payments` Pod +1 | Service/EndpointSlice updates; new Pod inherits policy | Endpoint and label reconciliation |
| P06 | Delete `payments` Pod in authorized lab | Service drops unready endpoint | EndpointSlice state and recovery |
| N06 | New Pod lacks expected label | Not silently granted wrong permissions | Policy selection and admission logs |
| N07 | Namespace and Pod selectors split into two OR items | Test catches unintended wide allow | Policy diff and negative tests |
| P07 | Cross-namespace `apps → finance/payments` | Ingress + egress and TLS succeed if allowed | Namespace labels, CNI logs |
| N08 | Unapproved namespace calls `finance/payments` | Denied | Source namespace, policy |
| P08 | CoreDNS queries Kubernetes API per RBAC | Reads required Service metadata | CoreDNS health, RBAC, API logs |
| N09 | App Pod tries writing another Service registry | Denied by RBAC/registry ACL | API audit/ACL; never run in production |
| P09 | NodeLocal DNSCache if enabled | DNS path permitted and cache works | Resolver config, NodeLocal metrics |
| N10 | Out-of-policy DoH/DoT DNS query | Cannot bypass egress controls | Web/DNS agent, flow logs |
| P10 | Dual-stack `A`/`AAAA` | Traffic permitted accurately for IPv4/IPv6 | Routes, DNS, CNI policy |
| N11 | IPv6 path to disallowed zone | Blocked equivalently to IPv4 | IPv6 deny logs |
| N12 | Direct Pod IP to unauthorized service | Cannot bypass segmentation/identity | CNI and service AuthZ |
| P11 | Registry health flips unhealthy | Caller avoids bad endpoint per design | Registry and client logs |
| N13 | Forged registry entry attempted in lab | Write blocked for unauthorized callers | Audit and identity |
| P12 | Mesh sidecar/capture active | Datapath, mTLS/AuthZ intact | Proxy/control-plane logs |
| N14 | Mesh bypass path | Cannot reach data service outside policy | CNI deny + service auth |
| P13 | Policy change canary | Correct behavior and SLO, rollback ready | Manifest diff, telemetry |
| N15 | CNI not enforcing NetworkPolicy | Negative test exposes fail-open | CNI status and flow evidence |

Tests altering objects, scaling, deleting Pods, or writing test records **run only in authorized labs under a test/change plan**. This matrix is a verification plan, not an instruction to disrupt live systems.

### 16.1. Distinguishing Real Denials from Random Failures

A negative test confirms enforcement only when:

- The **target endpoint is healthy** and verified via a control check from an authorized caller.
- DNS answers, target IP/port, and source/destination namespace/Pod context are recorded.
- Evidence exists from the **CNI policy engine, firewall, mesh, or application authorization**.
- Timeouts from Pod crashes, missing routes, or cert errors are not misread as intentional denials.
- **IPv4/IPv6** and alternate endpoints (Service IP/headless/direct Pod IP) are verified as needed.

## 17. Troubleshooting: Common Traps

| Symptom | Possible Cause | Verification Steps |
|---|---|---|
| `nslookup` times out from all app Pods | Default deny missing resolver allow, wrong NodeLocal path | `resolv.conf`, CoreDNS/NodeLocal health, CNI |
| Only TCP DNS fails | Policy opened only UDP 53 | TCP port rules and TCP DNS test |
| DNS returns `NXDOMAIN` on short names | Search suffix/namespace or Service name mismatch | FQDN and `ndots`, Service inventory |
| DNS returns `SERVFAIL` | CoreDNS/upstream/control-plane or DNSSEC validation failure | CoreDNS logs, upstream path |
| DNS returns ClusterIP yet TCP times out | App egress or `payments` ingress deny; Service NAT/routing | Source/dest policies, CNI datapath |
| Service exists with zero endpoints | Pod selector mismatch, failed readiness | EndpointSlice/Pod labels/readiness |
| Only a new `payments` deploy fails | New labels mismatch policy or certificate | Deployment diff, selectors, mTLS logs |
| Unexpected cross-namespace access | OR/AND selector bug, namespace label spoofing | NetworkPolicy diff, RBAC/admission |
| Internal DNS works yet public SaaS fails | Missing upstream egress, FQDN/IP drift, proxy auth | Upstream resolver, egress gateway |
| Dual-stack app connects intermittently | `A`/`AAAA`, IPv6 policy gap, route/MTU | DNS + IPv4/IPv6 lookups, CNI logs |
| Only sidecar-injected Pods fail | Mesh capture mismatch with CNI/registry control plane | Envoy/mesh policies, proxy routes |
| HTTP 403 returned | AuthN/AuthZ failed despite valid network path | mTLS/token/scope/tenant logs |
| Occasionally hits stale endpoints | TTLs/caches, stale EndpointSlices, connection pooling | Registry/DNS events, client resolvers |
| Policies exist yet traffic passes freely | CNI unenforced or another policy grants broad allow | CNI support, policy union, negative tests |

**Investigation rule:** always verify **where DNS queries go**, **which IP comes back**, **which IP/port the client dials**, **which policies actually select the Pod**, and **which layer issued the denial**.

## 18. Design and Rollout Runbook for Production Environments

### Step 1 — Inventory Discovery Flows

Catalog Pods/namespaces/sites/tenants, resolver IPs/Services, CoreDNS, NodeLocal, mesh DNS capture, registry APIs, cloud private DNS, Services/EndpointSlices, and app flows. Separate **DNS queries**, **registry control planes**, and **service data traffic** on DFDs.

### Step 2 — Document Ownership and Trust Boundaries

Identify who owns Services/EndpointSlices, who can edit labels/namespaces, and who reads/writes registries. Define app identities, ServiceAccounts, network zones, TLS/mTLS endpoints, and user/tenant API rights.

### Step 3 — Establish Baselines and Dependencies

Measure DNS latency, RCODEs, HTTP/gRPC success rates, endpoint churn, CNI behavior, IPv4/IPv6, SLOs, and flow logs before denying anything. Confirm **CNI enforcement**, DNAT placement, `hostNetwork`/NodeLocal, Service routing, and node/cloud ACLs.

### Step 4 — Build Allowlists Before Closing Paths

Pick a canary workload or namespace, listing minimal flows: UDP/TCP DNS, target APIs, logging, metrics, DBs/queues, and identity controls. Never copy the `orders`/`payments` example blindly across production namespaces.

### Step 5 — Roll Out Default Deny Coordinatedly

Apply NetworkPolicies in a change window, checking `policyTypes`, selectors/labels, and existing additive policies. Keep rollback ready and watch DNS/control-plane health separately when touching `kube-system`.

### Step 6 — Run Positive/Negative Tests

Test from real Pods: service names, direct Pod IPs, allowed/denied TCP ports, cross-namespace, NodeLocal, IPv6, headless Services, and meshes. **Confirm denials occur at the intended layer**, not because targets are dead.

### Step 7 — Post-Rollout Observation and Rollback

Monitor `SERVFAIL`/timeout spikes, CNI drops, 5xx, p95/p99 latency, cache hits, endpoint readiness, and business errors. If unacceptable impact appears, revert per ticket and check additive rules—never tear down unrelated safeguards wholesale.

### Step 8 — Manage Lifecycle Drift

Whenever Services add ports, switch namespaces, scale, add sidecars, adopt NodeLocal DNS, enable IPv6, or integrate cloud registries, re-audit selectors, RBAC, and allow flows. Automate manifest/policy checks in CI or admission controllers, remembering **successful deployment never replaces runtime verification**.

## 19. Case Study Exercise: Default Deny Breaks Service Discovery

**Context:** An enterprise cluster runs `orders` in `sales`, `payments` in `finance`, and CoreDNS in `kube-system`. Security applies default-deny ingress/egress across `sales` and `finance`.

**Synthetic Observations:**

| Observation | Question to Ask |
|---|---|
| `orders` intermittently sees DNS `SERVFAIL` | Do queries go to CoreDNS or NodeLocal? Can CoreDNS reach the Kubernetes API? |
| `nslookup payments.finance.svc.cluster.local` sometimes succeeds | Do Service/EndpointSlice, DNS cache, and policy paths align? |
| When DNS succeeds, TCP 8443 still times out | Are both `orders` egress and `payments` ingress allowed? |
| `to` policy lists `namespaceSelector` and `podSelector` separately | Is that AND or OR? Did it open unintended Pods/namespaces? |
| `payments` just rolled out Pods labeled `app=payments-v2` | Do Service selectors and NetworkPolicy selectors still match? |
| A guest Pod in the cluster knows `payments`'s direct Pod IP | Can DNS restrictions stop that connection? |
| Registry enforces mTLS, yet API tokens let anyone `register` | Why isn't mTLS enough to protect record ownership? |
| `orders` user calls another tenant's resource and gets `200` | Is this a network issue or application authorization? |

### 19.1. Application Questions

1. Diagram **four flows**: `orders → DNS`, `CoreDNS → API server`, `orders → payments`, and `operator → Service/EndpointSlice`.
2. Write policies letting `orders` in `sales` query resolvers and call `payments:8443` in `finance`, blocking other Pods/ports.
3. Why are both **source egress and destination ingress** needed when both namespaces are isolated?
4. Explain **selector AND/OR** in `NetworkPolicy` and its security consequences.
5. How do you distinguish **DNS resolver path**, **Service endpoint selection**, **network policy deny**, and **mTLS/AuthZ failure**?
6. If switching to NodeLocal DNSCache, which tests and policies require review?
7. Propose at least **three negative tests** proving unfamiliar callers cannot bypass via direct IP, IPv6, or alternate labels/namespaces.
8. How should you handle `payments-v2` changing labels or certificates before policies and Service selectors update?

### 19.2. Suggested Answers

- **DNS path:** clients query the configured resolver; CoreDNS needs path and RBAC to the API server; DNS success reflects discovery reachability only, not app permissions.
- **Service path:** `orders` egress must permit **`payments` Pods in `finance` on TCP 8443**; `payments` ingress must permit **`orders` Pods in `sales`**; both combine selectors in a single peer entry (AND). Align with CNI runtime and Service NAT.
- **Label drift:** update `Service.selector` and NetworkPolicy selectors as part of approved rollouts; Pod-label policies may temporarily cover old and new generations during transitions without opening vague wildcards.
- **Direct Pod IP:** DNS is not an enforcement boundary; `NetworkPolicy`/mTLS/AuthZ must continue denying unauthorized callers.
- **NodeLocal:** verify DNS endpoint, CNI policies to node-local addresses, cache/upstream paths, logs, and negative tests—never copy CoreDNS-only rules assuming they suffice.
- **Registry/tenant:** mTLS authenticates registry clients, yet **registry ACLs** must still restrict service edits; cross-tenant resource reads at the API are governed by **application AuthZ**.

## 20. Network Policy Checklist for Service Discovery

- [ ] Separate **service discovery**, **network connectivity**, **service identity**, and **application authorization**.
- [ ] Document how clients locate services: DNS, Services/EndpointSlices, registry APIs, mesh, or mDNS.
- [ ] Diagram DNS/registry paths and service data-plane paths **separately**.
- [ ] Know the real resolver: CoreDNS ClusterIP, NodeLocal DNSCache, custom DNS proxy, or cloud resolver.
- [ ] Verify UDP/TCP 53 and other DNS protocols per policy.
- [ ] Never open Internet-wide DNS egress when only managed internal resolvers are needed.
- [ ] Confirm Kubernetes `NetworkPolicy` is actively **enforced** by the CNI, not merely accepted by the API server.
- [ ] Understand independent ingress/egress, additive allow rules, and that default-deny never overrides another allow.
- [ ] Use `podSelector`, `namespaceSelector`, and `ipBlock` accurately without confusing AND/OR.
- [ ] Protect namespace/Pod labels with owners, RBAC, and admission guardrails against spoofing.
- [ ] Grant narrow allow rules for DNS callers and exact destination services/ports.
- [ ] Never equate successful DNS resolution with permission to invoke backends.
- [ ] Protect target Pods with ingress policies and app TLS/mTLS/AuthZ.
- [ ] Remember standard `NetworkPolicy` lacks native FQDN selectors; track any CNI extensions explicitly.
- [ ] Test Service ClusterIP, direct Pod IPs, headless Services, and `ExternalName` where relevant.
- [ ] Account for IP/endpoint churn, Service selectors, EndpointSlice readiness, and cache/TTLs.
- [ ] Isolate CoreDNS/NodeLocal/control-plane RBAC, routes, and health checks; never grant all Pods API-server access.
- [ ] Verify boundaries across cloud VPC/VNet, node/`hostNetwork`, service mesh, and CNI.
- [ ] Verify IPv4/IPv6 dual-stack and proxy/DoH/DoT paths leave no policy bypasses.
- [ ] Enforce registry ACLs separating read/register/update/watch and audit endpoint/health changes.
- [ ] Include negative tests for other tenants, Pods, ports, direct IPs, label spoofing, and policy unions.
- [ ] Monitor DNS RCODEs/latency, CNI flows, Service endpoints, mTLS, and API 401/403/5xx.
- [ ] Maintain canary rollouts, change approvals, rollbacks, and business SLO tracking.
- [ ] Protect query/identity logs without storing excess secrets/tokens.
- [ ] Re-review policies whenever ports, labels, namespaces, DNS topology, cloud endpoints, or meshes change.

**Key Takeaway:** **Network policy for service discovery is far more than "opening DNS 53."** You must simultaneously protect **resolver/registry query rights, endpoint record administration, workload connection paths, and API operation permissions**. In Kubernetes, sound design requires mastering **selectors and additive allow unions, bidirectional ingress/egress, CNI datapaths, real DNS paths, and NodeLocal/mesh/IPv6 nuances**. Only after testing both **permitted** and **denied** paths can you confirm discovery works without widening trust boundaries.
