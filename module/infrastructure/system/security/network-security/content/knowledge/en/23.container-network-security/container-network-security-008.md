# Network Isolation Between Applications in Container Network Security

**Network isolation between applications** is the set of mechanisms that restrict **which application or container workload can initiate connections to which other application, in which direction, over which protocol/port, and under which trust conditions**. The goal is not to cut off all communication between containers, but to **permit only the flows required by the business**, so that when a container is misconfigured or compromised, an attacker cannot easily reach other services.

In Docker, several levels of isolation arise from **Linux network namespaces, virtual Ethernet (veth) pairs, bridges, host routing, and host firewalls**. In Kubernetes, **Pods receive their own network addresses under the cluster networking model**, while the **CNI plugin, NetworkPolicy, extended network policies, and service mesh** govern much of connection enforcement. These layers must work alongside **IAM/RBAC, TLS/PKI, mTLS, DNS security, ingress/egress gateways, monitoring, node security, and application security**.

This lesson belongs to the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module: understanding network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, traffic protection, and threat modeling to design secure networks. The emphasis here is on **blocking unnecessary connections between applications**, not merely splitting resources into separate namespaces or creating an overlay network.

> **Overarching principle:** A connection should exist only when **the network path is allowed**, **the peer's identity is properly authenticated**, and **the action on the resource is authorized**. Network isolation primarily addresses the first condition; the other two still require dedicated mechanisms.

Examples use the hypothetical workloads **orders-api**, **inventory-api**, **payments-api**, and **database**, in the namespaces **orders**, **inventory**, and **payments**. IP addresses use ranges reserved for documentation. All test commands that generate requests apply strictly within **authorized clusters/labs**, without scanning or loading unauthorized infrastructure.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish among **network namespaces, network interfaces, bridges, overlays, CNI, Services, NetworkPolicy, firewalls, mTLS, and application authorization**.
2. Identify **north–south traffic**, **east–west traffic**, ingress/egress, and trust boundaries inside a cluster.
3. Explain why **separate containers, separate Kubernetes namespaces, or private Pod IPs** do not automatically create deny-by-default network isolation.
4. Design policies following **default deny + explicit allow** for the right Pods, namespaces, ports, and connection directions.
5. Read and write **Kubernetes NetworkPolicy** resources using **podSelector, namespaceSelector, ipBlock, policyTypes, ingress, and egress**.
6. Distinguish between **AND** logic among selectors in the **same peer item** and **OR** logic across separate peer items.
7. Understand the exact scope of standard Kubernetes NetworkPolicy: **L3/L4, additive allow-lists, CNI-dependent**, without built-in HTTP policies, FQDN selectors, or certificate verification.
8. Design required connectivity to **DNS, identity/CA, telemetry, cloud APIs, databases, ingress controllers, and the service mesh control plane**.
9. Recognize risks from **hostNetwork, privileged containers, node access, NodePort, published ports, multiple interfaces, and direct backend bypass**.
10. Combine **mTLS/workload identity and authorization** to avoid over-trusting IPs or labels.
11. Observe **policy verdicts, flows, DNS, routing, service discovery, drops, and root causes of failures**.
12. Build an **allow/deny, failover, rollout, and performance** test suite along with an incident response runbook.

## 2. What Does Network Isolation Protect Against?

Suppose **orders-api** only needs to read stock levels from **inventory-api** and send approved requests to **payments-api**. It has no need to:

- Access the payroll database directly.
- Connect to the Kubernetes management API.
- Read content from another tenant's service.
- Call arbitrary Internet endpoints.
- Access the node control plane or metadata endpoint directly.
- Connect to admin/debug backends outside the business flow.

If the `orders-api` container suffers **remote code execution**, a flat network permitting pod-to-pod traffic everywhere expands the blast radius. With **segmentation and network policies**, unnecessary traffic is blocked even before the target application ever processes a request.

### 2.1. Three Security Goals

| Goal | Meaning | Example |
| --- | --- | --- |
| **Reduce blast radius** | A compromised workload cannot easily reach other services | orders-api cannot call payroll-db |
| **Prevent unintended access** | Every flow must be declared and approved | Only inventory-api:8080 accepts orders-api |
| **Improve evidence and change control** | Allow/deny decisions can be explained by policy/flow records | CNI logs record source identity, destination, port, verdict |

**Isolation does not fix vulnerabilities inside a permitted service.** If orders-api is allowed to call payments-api and payments-api has an authorization flaw, network policy alone will not block unauthorized actions on that API.

### 2.2. Limitations to Remember

- **NetworkPolicy does not encrypt traffic by itself**.
- An L3/L4 firewall **does not understand** HTTP GET/DELETE endpoints or object-level permissions.
- Kubernetes labels are metadata governing Pod selection, not cryptographic proof of process identity.
- Incorrect, missing, or bypassed CNI enforcement can render policies ineffective.
- Containers running inside the same Pod share a network namespace and are not isolated from one another by Pod-to-Pod network policies.

## 3. Architectural Model: North–South and East–West

**North–south traffic** crosses the cluster boundary or exposed service edge, such as Internet → ingress gateway → orders-api. **East–west traffic** flows between internal workloads, such as orders-api → inventory-api.

```mermaid
flowchart TD
    Internet["Internet / External client"]
    Edge["Ingress Gateway / WAF\nPublic TLS/AuthN"]
    O["orders-api\nnamespace orders"]
    I["inventory-api\nnamespace inventory"]
    P["payments-api\nnamespace payments"]
    DB["inventory-db\nprivate datastore"]
    DNS["Cluster DNS"]
    E["Approved external API"]
    GW["Egress Gateway / Firewall"]
    Internet -->|"North-south ingress"| Edge
    Edge -->|"Allow: orders port 8080"| O
    O -->|"Allow: inventory 8080"| I
    O -->|"Allow: payments 8443"| P
    I -->|"Allow: DB 5432"| DB
    O -. "DNS queries" .-> DNS
    O -->|"Controlled egress"| GW --> E
```

This diagram illustrates **intended flows**; not every cluster enforces these arrows by default.

### 3.1. Questions to Answer Before Writing a Policy

1. Which workload is the **source** and which is the **destination**?
2. Which side **initiates** the connection? Are requests and responses tracked statefully?
3. Is the actual destination a **Pod IP, Service ClusterIP, external DNS name, private endpoint, or host/node IP**?
4. Is the port/protocol TCP, UDP, SCTP, or something else?
5. Does traffic pass through a **sidecar, ingress controller, NodePort, NAT, egress gateway, or VPN**?
6. Do **trust domain, tenant, and environment** match?
7. Are **mTLS, JWT, service account identity, and AuthZ** required after passing the network check?
8. Once denied by default, what are the minimal operational paths for DNS, health checks, metrics, and certificate issuers?

## 4. Layers of Isolation: More Than Just One Firewall

| Layer | Purpose | Limitation |
| --- | --- | --- |
| **Linux network namespace** | Separates network stack, interfaces, routes, socket tables | Does not itself decide which Pods may communicate |
| **Bridge/VLAN/VRF/overlay** | Separates connectivity domains and forwarding | Misconfigured bridging/routing can still join domains |
| **Host firewall/eBPF/iptables/nftables** | Enforces packet/flow rules on host or dataplane | Rules must sit on the right hooks and match topology |
| **CNI NetworkPolicy** | Allows/denies Pod traffic by labels, IP/ports, and direction | May be unimplemented by CNI; native policy lacks L7 AuthZ |
| **Namespace/tenant boundary** | Organizes resources, RBAC, quotas, and configs | Separate namespaces **do not** deny network traffic |
| **Ingress/egress gateway** | Control point for north–south flows | Bypass paths outside the gateway may exist |
| **Service mesh mTLS/AuthZ** | Authenticates workloads, encrypts, enforces identity policy | Must ensure traffic passes through the enforcement point |
| **Application authorization** | Checks APIs, resources, users/tenants, business logic | Does not replace blast-radius reduction at network layer |
| **Cloud SG/NACL/NetworkPolicy** | Restricts at NIC/subnet/VPC or cloud workload level | May lack visibility into individual Pods or proxy identity |
| **Host/kernel/node security** | Protects the CNI execution layer and workloads | A compromised node can affect many Pods |

**Defense in depth:** CNI blocks unnecessary network flows; mesh/mTLS authenticates peers; applications reject unauthorized actions; cloud firewalls and node hardening guard paths outside CNI scope.

## 5. Linux Network Namespaces, veth Pairs, and Bridges

Many container runtimes use **Linux network namespaces** so each container or Pod gets its own view of interfaces, addresses, routes, and sockets.

```mermaid
flowchart LR
    subgraph N1["Network namespace A"]
       A["Container A\neth0"]
    end
    subgraph H["Linux Host"]
       V1["veth A peer"]
       Bridge["Linux Bridge / CNI dataplane"]
       V2["veth B peer"]
       Uplink["Host uplink / route"]
    end
    subgraph N2["Network namespace B"]
       B["Container B\neth0"]
    end
    A <--> V1 <--> Bridge <--> V2 <--> B
    Bridge <--> Uplink
```

A **veth pair** consists of two virtual interfaces linking two ends: one in the container namespace and the other in the host or runtime/CNI network layer. A Linux bridge forwards Ethernet frames between bridge ports; another CNI might use **routing, eBPF, tunnels, or other models** instead of a plain Linux bridge.

### 5.1. A Namespace Isolates the Network Stack, Not Peer Access

A container with its own `eth0` can still communicate with another container if:

- A host bridge/route connects both addresses.
- CNI permits cluster-wide Pod-to-Pod traffic.
- No NetworkPolicy is declared or supported.
- The Pod/host exposes a published port or similar forwarding path.

### 5.2. Containers in the Same Pod

In Kubernetes, standard containers within the **same Pod share a network namespace**: the same Pod IP, the same TCP/UDP port space, and communication over loopback.

**Kubernetes NetworkPolicy selects Pods**, not separate rules between two app containers in the same Pod. If two applications require a strong trust boundary, do not place them in the same Pod merely for deployment convenience; split them into separate workloads and control the actual flow.

### 5.3. Do Not Treat Network Namespaces as Absolute Sandboxes

Containers running **privileged**, granted excessive Linux capabilities, or having access to host/kernel/network controls can break out of network namespace constraints. Network isolation must accompany **runtime hardening, minimal capabilities, seccomp/AppArmor/SELinux, host security, and admission policies**.

## 6. Docker Bridge Networks: Different Networks Do Not Replace AuthZ

Docker commonly offers **bridge**, **host**, **none**, and various plugin/overlay networking modes.

| Mode | Meaning | Security Note |
| --- | --- | --- |
| **Bridge** | Containers connect via a Docker-managed bridge | Containers on the same user-defined bridge can usually communicate unless restricted |
| **Separate user-defined bridges** | Separates connectivity domains by network membership | Published ports, host routing, or gateways can still bridge domains |
| **Host network** | Container uses the host network stack | Eliminates network stack separation; restrict strictly |
| **None** | No normal networking besides loopback | Useful for offline jobs, does not replace filesystem/process controls |
| **Overlay** | Connects containers across multiple hosts | Overlay does **not automatically** provide encryption or proper workload policies without configuration |

### 6.1. Docker Compose Example Splitting Frontend and Backend

Below is the intended connectivity model: **web** only needs to call **api**; **api** is permitted to call **database**. Web needs no direct route to database.

```mermaid
flowchart LR
    Web["web\nfront network"]
    API["api\nfront + data networks"]
    DB["database\ndata network"]
    Web -->|"front bridge"| API
    API -->|"data bridge"| DB
    Web -. "No direct membership" .- DB
```

A Compose sample **for learning network membership**, not a complete production stack:

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      - front
    ports:
      - "127.0.0.1:8080:80"

  api:
    image: registry.example.net/demo/api:1.0
    networks:
      - front
      - data

  database:
    image: postgres:17
    networks:
      - data
    # Do not publish the database port to the host

networks:
  front:
    driver: bridge
  data:
    driver: bridge
    internal: true
```

**Notes for reading this example:** it only illustrates network membership, omits database initialization details, and must not be treated as production-ready. The API image is fictional, and Postgres requires credentials/volumes/backups per policy. **`127.0.0.1:8080:80`** binds only host loopback for local demonstration, not Internet exposure.

### 6.2. Common Docker Isolation Pitfalls

- Publishing database ports with **`ports`** on all interfaces.
- Using **`network_mode: host`**, putting the container directly on the host network.
- Attaching too many apps to a single **shared bridge**.
- Connecting the **api** container to two networks and letting it proxy arbitrary web requests straight to the database.
- Letting a container modify host firewall rules or control the Docker daemon.
- Believing **`expose`** or a network name authenticates callers at the application layer.
- Forgetting to inspect host firewalls and Docker-generated rules.

**Bridge membership is a network boundary**, not proof of which user or service is calling an API.

## 7. Published Ports, `hostNetwork`, and Bridge Bypasses

Publishing a container port to the host can open an external path to the application, depending on bind address, host firewall, and NAT/proxy implementation.

### 7.1. Cases to Distinguish

```text
Public publishing:
  host:0.0.0.0:8443 -> container:8443

Loopback-only local publishing:
  host:127.0.0.1:8080 -> container:8080

No published port:
  container:5432 reachable only according to container network membership
  and other network paths/policies
```

Publishing on **`0.0.0.0`** on a host may cause the service to listen across interfaces, though Internet reachability still depends on **cloud routes/SGs, host firewalls, and listeners**.

### 7.2. Firewall Ordering in Docker

Docker can insert NAT/firewall rules to handle published ports. Manually created host firewall rules **may not behave as an administrator expects** if placed in the wrong hook or chain. Whenever custom filtering is required, consult **Docker networking and firewall integration documentation for your version**, test from authorized sources, and maintain rules via supported mechanisms.

### 7.3. Host Networking Differs from Standard Pod Networking

Containers using the **host network** present a different connectivity surface; in Kubernetes, **`hostNetwork: true`** and host-level agents/DaemonSets require separate assessment, because NetworkPolicy enforcement for host-networked traffic **depends on the CNI and enforcement point**.

Never claim that all NetworkPolicies apply identically to `hostNetwork` Pods or node-originated traffic.

## 8. Kubernetes Pod Networking: A Logical Network That Is Not Secure by Default

In typical Kubernetes setups, every Pod gets **its own IP address**, and Pods can communicate across nodes via the CNI without application containers needing routing awareness. A **Service ClusterIP** supplies a virtual service address or routing mechanism to Pod endpoints.

Implementations may include:

- `veth` + Linux bridge.
- Pod routing / BGP.
- VXLAN / Geneve or overlay tunnels.
- eBPF dataplane.
- Cloud-native VPC IP allocation, ENIs, or network interfaces.
- Other combinations of dataplanes and service proxies.

### 8.1. Role of the CNI

The **Container Network Interface (CNI)** is a plugin interface/framework for configuring workload networking. In Kubernetes, the CNI plugin and control/agent components handle addressing, routing, and **NetworkPolicy enforcement** when supported.

**Not every CNI plugin enforces Kubernetes NetworkPolicy.** Just because the API server accepts a `NetworkPolicy` object **does not guarantee traffic is blocked**; verify the running plugin and test the actual dataplane.

### 8.2. Kubernetes Namespaces Are Not Independent Virtual Networks

Namespaces primarily serve to **organize resources, apply RBAC, enforce quotas, and scope naming**. A Pod in namespace **orders** can still connect to a Pod in namespace **payments** if networking and policies allow it.

Separating namespaces helps administrative delegation, yet **does not replace firewall segmentation**.

## 9. Service, ClusterIP, EndpointSlice, and Real Packet Paths

An application might call:

```text
http://inventory-api.inventory.svc.cluster.local:8080/v1/stock
```

DNS typically resolves the Service name to a ClusterIP or equivalent info. Traffic is forwarded to a backing Pod endpoint of that Service.

### 9.1. A Service Is Not a Security Policy

A **Service** merely publishes how to locate/select endpoints per configuration. It does not prove `orders-api` is allowed to call `inventory-api`, nor does it prevent another Pod from calling the **Pod IP directly**.

**NetworkPolicy usually selects Pod endpoints via labels/namespaces**, rather than treating a Service name as a security principal.

### 9.2. Why Testing Only by Hostname Is Insufficient

A client can:

- Call the Service name via DNS.
- Call the ClusterIP.
- Call the Pod IP directly if routing/policy permits.
- Traverse a gateway/proxy/service mesh.
- Reach a NodePort or external LoadBalancer depending on topology.

To prove isolation, test both **permitted paths and bypass paths**, not solely one valid request using a Service hostname.

### 9.3. NAT and Timing in NetworkPolicy

Some packet headers may undergo **NAT before or after** the NetworkPolicy enforcement point depending on CNI/service implementation. Especially when relying on **`ipBlock`**, external LoadBalancer source IPs, or Service VIPs, test on the target platform. Never assume Kubernetes policies evaluate the exact same source/destination IP across all CNIs.

## 10. Kubernetes NetworkPolicy: The Standard Model to Understand

A **NetworkPolicy** is a Kubernetes resource declaring **which L3/L4 connections are permitted for selected Pods** inside a namespace.

Fields:

| Field | Meaning |
| --- | --- |
| **metadata.namespace** | Namespace containing the policy |
| **spec.podSelector** | Selects **target Pods governed by the policy** in that namespace |
| **policyTypes** | Selects **Ingress**, **Egress**, or both |
| **ingress** | Sources and ports/protocols allowed **into the target Pods** |
| **egress** | Destinations and ports/protocols allowed **out from the source Pods** |
| **from/to podSelector** | Selects peer Pods by label |
| **from/to namespaceSelector** | Selects peer namespaces by label |
| **ipBlock** | Selects an IP CIDR and optional excluded sub-CIDRs |
| **ports** | Ports and protocols, typically TCP/UDP; SCTP depends on implementation |

### 10.1. Applies Only to Selected Pods

If **`spec.podSelector: {}`**, the policy selects **every Pod in the policy's namespace**. If the selector specifies **`app: inventory-api`**, it selects only Pods carrying that label.

**A policy in namespace A cannot directly choose a Pod in namespace B as its protected subject**, though it can use selectors to match **source/destination peers** in other namespaces.

### 10.2. Ingress and Egress Are Evaluated Independently

A flow from Pod A → Pod B is allowed only when:

- **Egress from A** is allowed by policies selecting A (or A is not egress-isolated).
- **Ingress to B** is allowed by policies selecting B (or B is not ingress-isolated).

In short: **both relevant directions must allow the flow**. If A permits egress yet B denies ingress, the request is still blocked.

### 10.3. NetworkPolicies Are Additive

In **standard Kubernetes NetworkPolicy**, there are no rule priorities or ordered explicit-deny statements like traditional firewalls. If multiple policies select the same Pod, permitted flows equal the **union of allow rules** per direction. One overly broad allow policy can undermine another narrow policy's intent.

**CNI products may offer extended policy resources** with explicit denies, tiers, or priorities; do not mistake those for standard NetworkPolicy behavior.

## 11. Default Deny: The First Step in Segmentation

A new namespace does not inherently provide network isolation. Building deny-by-default requires explicit policies and CNI support.

### 11.1. Block All Ingress in Namespace `orders`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

With **no ingress rules**, selected Pods become ingress-isolated and accept **no new ingress connections unless explicitly permitted by another NetworkPolicy** in supported environments.

### 11.2. Block All Egress in Namespace `orders`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

When both policies exist, all Pods in namespace `orders` are isolated for **both ingress and egress**.

### 11.3. One Policy Blocking Both Directions

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: inventory
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

The YAML above is valid Kubernetes NetworkPolicy syntax. However, **deploying it directly in production will break workloads** unless allow rules are added for DNS, business connectivity, telemetry, and required dependencies.

### 11.4. Note on Existing Connections

When NetworkPolicies change, how the dataplane handles **established connections** and connection tracking can vary across plugins. Never assume every open session drops immediately. Test **both new and established connections** against your CNI and security requirements.

## 12. Explicit Allow Ingress: Only `orders-api` May Call `inventory-api`

Goal: only Pods labeled **`app: orders-api`** in namespace **`orders`** may connect to Pods labeled **`app: inventory-api`** on **TCP/8080** in namespace **`inventory`**.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-to-inventory
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: inventory-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

**An ingress isolation policy is needed** for target Pods if you want clear protection across different Pods; the policy above itself also makes selected `inventory-api` Pods ingress-isolated to the scope it allows. If another policy grants broader ingress, **the allow sets are combined (unioned)**.

### 12.1. Why Both `namespaceSelector` and `podSelector`?

Because both appear in **the same item** under **`from`**, they require **both conditions simultaneously**:

- The namespace has label **`kubernetes.io/metadata.name: orders`**.
- The Pod inside that namespace has label **`app: orders-api`**.

The label **`kubernetes.io/metadata.name`** is automatically added to Namespaces on supported Kubernetes versions; verify on your actual cluster. If using organization-defined namespace labels, restrict **who may edit namespace labels**.

### 12.2. TCP Sources Still Need AuthN/AuthZ

A Pod bearing matching labels can be admitted by network policy, yet **labels do not prove it runs authentic `orders-api` code**. If an attacker can create a Pod with matching labels inside namespace `orders`, it gains network access. Protect **RBAC/admission, service accounts, workload identity/mTLS, and API authorization**.

## 13. Explicit Allow Egress: `orders-api` Calls Only `inventory-api`

The ingress policy in `inventory` is only half of the connection. When namespace `orders` has default-deny egress, you must allow outbound traffic from `orders-api` to `inventory-api`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-egress-to-inventory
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
              kubernetes.io/metadata.name: inventory
          podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 8080
```

**Verify the Pod's real port:** a Kubernetes Service might expose **port 80 → targetPort 8080**. NetworkPolicy evaluates ports at the appropriate CNI dataplane point; when using named ports or Service NAT, verify the Service manifest and actual endpoint port rather than assuming Service port 80 equals Pod targetPort 80.

### 13.1. Meaning of the Egress Policy

This policy does not open outbound access from every Pod in namespace `orders`. It only permits Pods with **`app: orders-api`** to connect to destinations matching the selector. Other Pods remain blocked by **`default-deny-egress`** unless another allow policy selects them.

### 13.2. An Allowed Connection Does Not Mean Every HTTP Method Is Valid

If `orders-api` calls **`GET /v1/stock`**, `inventory-api` may allow it, yet **`DELETE /v1/stock`** must still be denied by API authorization, even though both share TCP/8080.

## 14. AND/OR: The Most Dangerous Selector Mistake

Compare two ways of writing an ingress NetworkPolicy.

### 14.1. Single Peer Item: AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: orders
        podSelector:
          matchLabels:
            app: orders-api
```

This means allow **Pods labeled `orders-api` belonging to namespace `orders`** (assuming labels are trustworthy).

### 14.2. Two Separate Peer Items: OR

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: orders
      - podSelector:
          matchLabels:
            app: orders-api
```

This means:

1. **Every Pod in namespace `orders`** matching the namespace selector, **OR**
2. Any Pod labeled **`app: orders-api` in the policy's own namespace** (because that `podSelector` item has no `namespaceSelector`).

This is **far broader** than intending only `orders-api` in `orders`. During reviews, carefully inspect **YAML indentation** and the number of items in **`from`/`to`**.

### 14.3. Empty Selectors Do Not Mean Deny

- **`podSelector: {}`** selects all Pods in the policy's target namespace.
- **`namespaceSelector: {}`** as a peer selector matches every namespace.
- An **`ingress: - {}`** rule allows all sources on all ports for selected Pods, not deny.
- Similarly, **`egress: - {}`** opens all destinations and ports.

To block an entire direction, declare the corresponding **`policyTypes`** entry with **no allow rules for that direction**, then add minimal allow rules as separate policies or rules.

## 15. DNS Egress: The Most Commonly Forgotten Dependency Under Default Deny

A service calling **`inventory-api.inventory.svc.cluster.local`** usually depends on **DNS**. After enabling default-deny egress, connections may fail right at name resolution if DNS resolver access was omitted.

### 15.1. Example Policy Allowing DNS for All Pods in `orders`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: orders
spec:
  podSelector: {}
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
```

**Verify actual DNS labels.** Some clusters run CoreDNS with different labels, NodeLocal DNSCache, a CNI DNS proxy, or custom resolvers. Do not copy this policy blindly if your cluster lacks Pods labeled **`k8s-app: kube-dns`**, or DNS will remain blocked.

### 15.2. NodeLocal DNSCache

Some clusters run **NodeLocal DNSCache** on each node, often at a link-local address or custom topology. Traffic to a `hostNetwork`/node-local resolver may not match the **Pod selectors** above. Determine the **actual DNS IP/endpoint, NAT path, and CNI enforcement**.

### 15.3. Allowing DNS Does Not Allow Arbitrary Internet Egress

Permitting UDP/TCP 53 queries to the resolver does not automatically permit TCP/443 to the Internet. Conversely, if the DNS resolver resolves external names, **allowing DNS does not inspect or restrict which TCP destination an app attempts to reach afterward**.

## 16. Internet Egress, `ipBlock`, and FQDN: Boundaries of Standard Policy

When a workload must call an external API, teams often want to allow by **domain** such as `api.partner.example`. Standard Kubernetes NetworkPolicy **provides no FQDN/hostname selector field** to allow traffic by DNS name.

### 16.1. `ipBlock` by CIDR

Example allowing a group of Pods to connect over TCP/443 to an authorized lab network range:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-lab-egress-cidr
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
      ports:
        - protocol: TCP
          port: 443
```

**`203.0.113.0/24` is a documentation range, not a real partner.** In real deployments, CIDRs must be approved by the partner and network governance.

### 16.2. Limitations

- CDN/SaaS IPs can change by DNS response, region, or time.
- Using **`ipBlock`** to match Pod IPs or Service IPs is not guaranteed portable across all CNIs.
- **SNAT/DNAT occurring before or after policy evaluation** can alter how CIDRs match.
- Allowing a CIDR does not verify the peer's **hostname or TLS identity**.
- Any service reachable within the permitted CIDR still requires authentication and AuthZ.
- IPv6 egress is a **separate address family**, requiring matching policies and tests.

### 16.3. When Domain/URL-Aware Egress Is Needed

You can use an **egress proxy, secure web gateway, DNS-aware network firewall, or CNI-specific FQDN policy** where supported. However, you must control:

1. DNS resolution and actual connection paths, across both IPv4 and IPv6.
2. IP reuse, DNS rebinding, and contextual HTTP redirects.
3. TLS certificate validation and SNI/hostname consistency.
4. Any **direct egress bypass** skipping the gateway/proxy.
5. Workload identity and permission scopes.
6. Logging, quotas, HA, and fail-closed/fail-open behavior when the proxy/identity service is unavailable.

**A CNI vendor's FQDN rule is not a standard Kubernetes NetworkPolicy field.** Document the implementation dependency explicitly.

## 17. Egress to the API Server, Metadata, and Control Plane

A Pod should never automatically gain access to every management interface simply because it resides inside the cluster.

Sensitive destinations to evaluate:

- **Kubernetes API server** and its authentication/authorization endpoints.
- **Cloud instance metadata service**, depending on provider.
- **Kubelet, node management ports**, and container runtime APIs.
- **Service mesh control plane, CA, and identity issuer**.
- **Secret managers, database management ports, and internal dashboards**.
- **Container registries, telemetry collectors, and package mirrors**.

### 17.1. Both Network Restrictions and RBAC Are Necessary

Blocking network access to the API server reduces certain abuse paths, yet **Kubernetes RBAC** must still restrict ServiceAccount permissions. Conversely, an unprivileged ServiceAccount does not stop a Pod from exploiting another network service.

### 17.2. Metadata and SSRF

A **Server-Side Request Forgery (SSRF)** flaw can trick an application into sending requests to metadata or management IPs. Some endpoints use **link-local or host-network paths** that may not follow egress rules the way an operator assumes. Implement:

- Provider metadata service hardening (such as token-required IMDS versions).
- Least-privilege workload identity / IAM.
- Appropriate host-level and CNI/node network controls.
- URL allowlists and anti-SSRF defenses in the application.
- Network telemetry and auditing of credential usage.

**Never assume a default-deny NetworkPolicy completely blocks the metadata endpoint across all CNIs.** Test the real path.

## 18. Multi-Tenant Isolation: Namespace, Node Pool, or Dedicated Cluster?

A Kubernetes cluster shares **the control plane and nodes/kernels** across many workloads. Namespace + NetworkPolicy can suit segmentation between **application teams with baseline mutual trust**, yet it is not inherently strong enough for mutually untrusted tenants.

### 18.1. Choosing an Isolation Tier

| Tier | Typical Fit | Limitations to Weigh |
| --- | --- | --- |
| **Pod/network policy** | Services within one organization across teams | Shared CNI/nodes, policy bypasses, label governance |
| **Namespace + RBAC + quotas** | Separating dev/prod or apps by admin scope | Does not segment network traffic on its own |
| **Node pool / taints / affinity** | Workloads needing dedicated host controls/resources | Shared control plane; Pods may still be routable |
| **Dedicated VPC/VNet or subnet** | Stronger boundary at cloud layer | Needs firewall/VPN/peering trust controls |
| **Dedicated cluster / account / project** | High-risk tenants or strict compliance | Higher cost/complexity; still needs IAM and network policy |
| **VM / microVM / sandbox runtime** | Workloads less trusted than shared-kernel containers | Distinct operational and assurance requirements |

### 18.2. When Should Clusters Be Separated?

Consider **dedicated clusters or stronger isolation** if tenants can run untrusted code, face strict regulatory mandates, exceed acceptable blast radius, or require kernel/node isolation. NetworkPolicy constrains L3/L4 flows, yet **does not isolate the kernel or control plane**.

### 18.3. Namespace Label Governance

If a policy allows **every Pod in any namespace labeled `environment=production`**, anyone permitted to modify namespace labels could make another namespace match as production. Therefore, use **RBAC/admission** to govern Namespace/Pod label edits and service accounts, and avoid relying on labels as the sole strong identity source.

## 19. Ingress Gateway, LoadBalancer, and NodePort

Inter-application network isolation must also consider how external requests **enter the cluster**.

Common publication mechanisms:

- **ClusterIP:** internal service address/routing within cluster topology.
- **NodePort:** opens a port across nodes per Service model; can create a path bypassing the ingress gateway.
- **LoadBalancer:** provisions a cloud/external load balancer frontend.
- **Ingress / Gateway API controller:** routes HTTP/TLS by hostname/path and policy rules.
- **Service mesh ingress gateway:** authenticates, routes, and enforces policies on inbound traffic.

### 19.1. Prevent Backend Bypass

If `orders-api` is protected at a WAF/API Gateway, yet its Pod/Service also has another **NodePort or public LoadBalancer**, traffic can take an alternate route bypassing intended inspection and identity enforcement.

Actions needed:

1. Inventory **all Services, Ingresses, Gateways, and public endpoints**.
2. Create public LBs/NodePorts only when explicitly approved.
3. Lock down backend reachability with **NetworkPolicy, cloud firewalls/security groups, and routing**.
4. Enforce AuthN/AuthZ on the backend itself, not blindly trusting proxy headers.
5. Inspect IPv4/IPv6 paths, direct Pod/Node paths, and cloud LB health checks.
6. Review permissions of controllers that provision load balancers.

### 19.2. Select the Right Source for Ingress Policies

Traffic originating from an **ingress controller Pod** may match that controller's Pod labels. However, traffic arriving via an **external LoadBalancer, NodePort, `hostNetwork`, or SNAT** can present a different source IP at the dataplane. Never copy a rule selecting only the ingress Pod unless traffic genuinely traverses that Pod without source alteration.

## 20. Service Mesh mTLS: An Identity Layer Atop Segmented Networks

A service mesh can authenticate service-to-service traffic with **mTLS** using certificates/workload identities. NetworkPolicy and service mesh address distinct boundaries.

```mermaid
flowchart LR
    A["orders-api app"]
    PA["Mesh proxy A\nidentity orders"]
    PB["Mesh proxy B\nidentity inventory"]
    B["inventory-api app"]
    CA["Workload CA / Issuer\nTrust bundle"]
    A -->|"local app flow"| PA
    PA <-->|"mTLS + identity policy"| PB
    PB -->|"local flow"| B
    CA -. "Rotate certificates" .-> PA
    CA -. "Rotate certificates" .-> PB
```

### 20.1. Three Required Conditions

- **NetworkPolicy:** `orders-api` is allowed to reach `inventory-api` on the required port.
- **mTLS identity:** `inventory-api` verifies the peer is truly `orders-api` in the proper trust domain, not merely an IP or label.
- **Application authorization:** `orders-api` is permitted to invoke only authorized APIs/resources/methods.

### 20.2. "mTLS Enabled" Is Not Enough

- The mesh may be in **permissive** mode or unintentionally permit plaintext.
- Certain ports, `hostNetwork` Pods, or un-injected workloads can bypass the proxy.
- Valid certificates issued by the same CA do not automatically authorize every API call.
- A backend trusting proxy-added user identity headers is vulnerable if direct access remains open to spoof headers.
- Traffic to the **control plane, CA, and DNS** may require additional policies.
- Depending on sidecar vs. ambient modes and CNI integration, the dataplane has **different traffic paths and enforcement points**.

Test that **plaintext traffic is rejected when policy requires mTLS**, and verify legitimate flows survive certificate rotation.

## 21. Identity-Based Policy and Zero Trust

**Label selectors** are convenient for L3/L4 rules, yet labels can be changed by authorized Kubernetes users. Stronger assurance requires a **workload identity** issued by a trusted authority (such as an X.509-SVID/SPIFFE ID) bound tightly to admission/RBAC.

### 21.1. Anatomy of an Access Decision

```text
Network decision:
  source workload / Pod selector
  destination workload / namespace selector
  protocol + destination port
  ingress and egress allowed?

Peer identity decision:
  mTLS certificate trusted?
  service identity + environment + trust domain matched?

Resource authorization:
  API route/method/resource/tenant allowed?
  delegated user identity required and verified?

Audit:
  source identity + destination + policy ID + decision + trace ID
```

**Zero Trust** does not mean buying one specific product. It is an approach that **never implicitly trusts "internal" networks**, evaluates policy by identity and context, and applies layered enforcement.

### 21.2. Do Not Group Every Service into One "Trusted" Label

Using a broad **`tier: backend`** label that lets all backend services talk to one another recreates a nearly flat network. Author policies strictly from **service dependencies**: `orders → inventory`; `inventory → its database`; `payments → approved processor`—never mesh-wide all-to-all backend access.

## 22. HostNetwork, Node-Originated Traffic, and Privileged Pods

Certain traffic paths **bypass standard Pod-to-Pod dataplane enforcement**:

- **`hostNetwork` Pods** share the node's network stack.
- Kubelet, container runtimes, or host agents send traffic directly.
- Certain **DaemonSets** attach to host namespaces.
- CNI/networking agents run privileged or edit host rules.
- Host ports, NodePorts, and node-to-Pod routing.
- SR-IOV or secondary interfaces may not traverse the primary CNI policy path.

### 22.1. Why Do These Create Gaps?

A standard NetworkPolicy tested between regular Pods can block Pod A → Pod B while failing to block **traffic originating from the node** or `hostNetwork` Pods in the same way. Some implementations permit node-to-Pod traffic for operational health checks; verify these boundaries per CNI.

### 22.2. Defenses

- Restrict **`hostNetwork`, `hostPID`, `hostPath`, `privileged`, `CAP_NET_ADMIN`, and `NET_RAW`** strictly to demonstrated needs.
- Enforce **Pod Security Standards/admission** and RBAC.
- Protect kubelet, node SSH, container runtime sockets, and node cloud IAM.
- Apply **host firewalls / cloud security groups** or host endpoint policies where needed.
- Inspect paths across **secondary interfaces**, SR-IOV, and network attachments.
- Keep CNI agents/versions patched and protect the control plane pushing policies.
- Never fold host-level threats into an imaginary NetworkPolicy assumed to stop everything.

## 23. Overlay, Underlay, and Inter-Node Encryption

Kubernetes CNIs may use overlays such as **VXLAN/Geneve**, native routing, or other transports. Pod-to-Pod connections may traverse the **host/underlay network** between nodes.

### 23.1. An Overlay Is Not Automatically Encrypted

An overlay tunnel encapsulates traffic to cross the underlay, yet **that does not mean payloads are encrypted**. Confidentiality depends on CNI features, host transport, VPN/IPsec/WireGuard, or **mTLS**.

### 23.2. Gaps When Neglecting the Underlay

If node-to-node ports/tunnels are left open beyond trusted peers or a node is compromised, risks can include traffic injection, packet capture, or routing abuse depending on architecture.

Required controls:

1. Restrict **node/underlay communications** to authorized peers and protocols.
2. Never expose CNI tunnel control/data ports to the Internet.
3. Determine where **inter-node network encryption** or workload mTLS is required.
4. Audit routing/BGP peers and cloud firewall SG/NACLs per product.
5. Log dataplane and mTLS certificate validation outcomes as required.

### 23.3. Note on Encryption

Encrypting inter-node traffic protects data across the underlay, yet if applications speak plaintext within the same node or behind a proxy, you must still evaluate the **end-to-end application trust boundary**.

## 24. Multus, Multi-Homed Pods, SR-IOV, and Bypassing the Primary Path

A Pod may receive **multiple network interfaces** under multihomed plugins/designs—for example, one interface for cluster traffic and another for a dedicated network.

### 24.1. Risks

- NetworkPolicy enforces on the primary interface while **leaving secondary interfaces unenforced**.
- Workloads gain alternate routes to external networks, VLANs, or VRFs.
- Direct SR-IOV devices attached to a Pod use a separate dataplane path.
- Traffic bypasses CNI telemetry watched by the SOC.
- A storage/data-plane interface becomes an unintended management channel.

### 24.2. Verification Requirements

For every interface, identify:

- **Address, routing table/VRF**, default route, and IP family.
- Which endpoints are reachable over that interface?
- **What enforces firewalls/policies** on that path?
- Does traffic traverse the mesh, proxy, or IDS/IPS?
- Is there mTLS or independent transport encryption?
- Are logs, alerts, and ownership defined?

Testing a policy on **`eth0`** does not prove **`net1`/SR-IOV** is isolated.

## 25. Cloud VPC/VNet and Kubernetes NetworkPolicy Must Coordinate

In cloud-hosted Kubernetes, at least two network policy layers typically coexist:

1. **Cloud-level:** VPC/VNet, subnet routes, security groups/NSGs, firewall rules, private/public IPs, NAT/IGW.
2. **Pod-level:** Kubernetes NetworkPolicy or CNI-native policies.

### 25.1. Private Service Example

```mermaid
flowchart TD
    Internet["Internet"]
    LB["Public WAF / LB\nTLS/AuthN"]
    Cluster["Private Worker Nodes\nCloud SG/Firewall"]
    Ingress["Ingress Controller"]
    App["orders-api Pod"]
    Inventory["inventory-api Pod"]
    DB["DB / Managed service"]
    Internet --> LB
    LB --> Cluster --> Ingress --> App
    App -->|"CNI allow 8080"| Inventory
    Inventory -->|"Restricted DB flow"| DB
```

**Do not rely solely on cloud SGs keyed by Node IP** when you need to distinguish `orders-api` from another Pod on the same node, unless the platform supports Pod-identity/ENI-level cloud policies. Conversely, NetworkPolicy does not replace cloud SGs for blocking **Node SSH, public LoadBalancer exposure, or host-level paths**.

### 25.2. Egress and Private Endpoints

When a workload must reach cloud object storage or a secret manager, consider **private endpoints** instead of broad Internet egress where supported. Private endpoints still require:

- IAM and resource-level permissions.
- DNS and TLS hostname verification.
- Source network policy and private endpoint firewall rules.
- Request/action monitoring and policy-change alerts.

## 26. Application Segmentation Driven by a Dependency Graph

A common mistake is starting with arbitrary rules—such as **allow all TCP/443 between all namespaces**—before asking which traffic is necessary. A better approach models the **application dependency graph**.

### 26.1. Illustrative Flow Matrix

| Source | Destination | Protocol/Port | Purpose | Access Policy |
| --- | --- | --- | --- | --- |
| ingress-gateway | orders-api | TCP/8080 | Public API ingress via gateway | Allow with source identity |
| orders-api | inventory-api | TCP/8080 | Read stock levels | Allow; backend AuthZ |
| orders-api | payments-api | TCP/8443 | Create business transaction | Allow; mTLS/OAuth + AuthZ |
| inventory-api | inventory-db | TCP/5432 | Scoped DB read/write | Allow; DB credentials and roles |
| workloads | cluster DNS | UDP/TCP 53 | Name resolution | Allow to approved resolver |
| workloads | telemetry collector | TCP/4317 | Traces/metrics if deployed | Allow per owner/policy |
| workloads | CA/identity issuer | Product protocol/port | Credential rotation | Controlled allow |
| payments-api | approved external processor | HTTPS via egress gateway | Payment integration | Allow; hostname/TLS verified |
| orders-api | payroll-db | Any | No dependency | Deny |
| dev namespace | prod-sensitive APIs | Any | Not permitted | Deny |

Each flow needs an **owner, use case, port, identity, and review date**. Separate data-plane (application) flows from control-plane (DNS/CA/telemetry) dependencies with explicit justification.

### 26.2. Process from Graph to Policy

1. Gather **application architecture docs, distributed traces, service discovery records, flow telemetry**, and API specs.
2. Remove obsolete traffic; investigate connections with **unknown origins**.
3. Confirm every flow with both **source and destination owners**.
4. Choose governed **namespace/pod labels**, avoiding overly broad shared labels.
5. Author **default deny** per application group.
6. Add allow rules for exact ports/peers; separate DNS/identity/telemetry policies.
7. Run positive/negative tests in staging.
8. Canary-roll out and monitor drops/latency/SLOs.
9. Track configuration drift and review periodically as services evolve.

## 27. Full Example: Policies for Three Applications

Below is a **standard Kubernetes illustrative policy package**, assuming namespaces and Pod labels already exist:

- Namespace **`orders`** contains Pods with **`app: orders-api`**, Service targeting Pod port 8080.
- Namespace **`inventory`** contains Pods with **`app: inventory-api`**, port TCP/8080.
- Namespace **`payments`** contains Pods with **`app: payments-api`**, port TCP/8443.
- Source gateway in namespace **`ingress-system`**, Pods labeled **`app: ingress-gateway`**.
- CNI supports NetworkPolicy.
- DNS and control-plane access are added per real topology.

### 27.1. Default Deny for the Entire `orders` Namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
```

### 27.2. Allow Ingress from Gateway to `orders-api`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-gateway
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
```

**Caution:** if the ingress gateway runs with `hostNetwork`, sits behind an external LB, or undergoes different SNAT, a **Pod selector** rule might not match as expected. Measure the actual source address and CNI behavior.

### 27.3. Allow `orders-api` Egress to `inventory-api` and `payments-api`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-business-dependencies
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: inventory
          podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 8080
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments
          podSelector:
            matchLabels:
              app: payments-api
      ports:
        - protocol: TCP
          port: 8443
```

### 27.4. Allow DNS to the Real DNS Resolver

Apply the dedicated DNS policy from Section **15** after verifying actual labels/ports and NodeLocal DNSCache. If apps must call a mesh CA, telemetry collector, or service discovery on other ports, add **separate owner-tracked policies** rather than opening all egress to silence errors.

### 27.5. Target Peers Must Still Allow Ingress

If the `inventory`/`payments` namespaces are ingress-isolated, you must include rules permitting requests from `orders-api` (see Section **12**), and `payments-api` needs an equivalent policy for TCP/8443. An egress policy on the `orders` side **cannot open the connection alone** while the target side denies ingress.

### 27.6. Can This Package Be Applied Straight to Production?

**No.** This is a learning example illustrating semantics. First verify:

- Actual CNI capabilities and namespace labels.
- Ports/targetPorts, named ports, and readiness probes.
- Sidecar/service mesh traffic, DNS, CA, and telemetry.
- Host/node traffic and cloud LBs.
- Service accounts/RBAC and authorization.
- Potential outage risk when turning on default deny.
- Existing policies and the resulting **union of allow rules**.
- Logging, rollback, and complete service dependencies.

## 28. Logging, Flow Telemetry, and Policy Verdicts

Network isolation must be **observable**. Reading NetworkPolicy YAML alone cannot prove the dataplane is enforcing properly.

### 28.1. Data Fields Needed

| Field | Question Answered |
| --- | --- |
| **Timestamp/cluster/node** | When, and on which node/cluster? |
| **Source namespace/Pod/workload** | Which caller initiated the flow? |
| **Destination namespace/Pod/workload** | Where is the flow headed? |
| **Source/destination IP:port** | Which real addresses/ports carried the traffic? |
| **Protocol/IP family** | TCP/UDP/SCTP, IPv4 or IPv6? |
| **Service name/EndpointSlice** | Via Service VIP or direct Pod IP? |
| **Policy ID/label selector match** | Which rule allowed or denied it? |
| **Verdict/drop reason** | Allowed, denied, route failure, conntrack? |
| **DNS query/answer** | What address did the hostname resolve to? |
| **mTLS identity/certificate** | Was the peer authenticated? |
| **HTTP/gRPC status and trace ID** | Network passed, so why did the app reject it? |
| **Policy version/change ID** | After which deployment did errors start? |

### 28.2. Controlled Event Sample

```json
{
  "timestamp": "2026-11-28T08:00:00Z",
  "cluster": "prod-cluster",
  "source": {
    "namespace": "orders",
    "pod": "orders-api-demo",
    "identity": "orders-api"
  },
  "destination": {
    "namespace": "inventory",
    "pod": "inventory-api-demo",
    "port": 8080,
    "protocol": "tcp"
  },
  "direction": "egress",
  "network_policy_verdict": "allow",
  "policy_reference": "orders/allow-business-dependencies",
  "application_authorization": "verified_separately",
  "trace_id": "trace-demo-001",
  "credential_values_logged": false
}
```

This is an **illustrative schema**, not native output from Kubernetes NetworkPolicy. The Kubernetes API does not emit flow/verdict logs in this format automatically; observability comes from your **CNI, eBPF, firewall/NDR, mesh, or monitoring agents**.

### 28.3. Never Log Raw Credentials

Do not write **JWTs, OAuth bearer tokens, mTLS private keys, database passwords, or full sensitive payloads** into pcaps or logs just to debug policy. Network telemetry can reveal IPs/users/hostnames and requires **RBAC, retention, auditing, and privacy controls**.

## 29. Testing Network Isolation: Positive and Negative Tests

**Positive tests** prove legitimate connections continue working. **Negative tests** prove unauthorized connections are genuinely denied. Both are mandatory; otherwise turning on default deny can break services or leave overly permissive policies undetected.

### 29.1. Test Design Principles

1. **Test sources** must be Pods/workloads in the real namespace, labels, and identity.
2. **Test targets** should cover Service name, Service IP, Pod IP, and alternate network paths where relevant.
3. Record **namespace/pod labels, service accounts, policy versions, and CNI version** during the test run.
4. Test appropriate TCP/UDP/DNS protocols; never treat ICMP/ping as proof for API connectivity.
5. Test both **IPv4 and IPv6** on dual-stack clusters.
6. Test **allow**, **deny**, **deny after label/policy change**, and **failover**.
7. With a service mesh, test both **mTLS identity pass/fail** and API AuthZ.
8. Avoid generating disruptive load on production; use a lab or canary with rollback.
9. Correlate **CNI verdict + application status**, not merely a `curl` exit code.
10. Store concise evidence with sensitive values redacted.

### 29.2. 30-Scenario Test Matrix

| ID | Authorized Test | Expected Result |
| --- | --- | --- |
| **T01** | Verify CNI supports NetworkPolicy on cluster | Dataplane enforcement active, not merely API objects present |
| **T02** | Default deny ingress in namespace `orders` | New connections outside allowlist blocked |
| **T03** | Default deny egress in namespace `orders` | Connections to unauthorized destinations blocked |
| **T04** | Gateway with right label/namespace calls `orders-api:8080` | Legitimate ingress flow permitted |
| **T05** | Spoofed Pod in another namespace calls `orders-api:8080` | Denied |
| **T06** | `orders-api` calls `inventory-api:8080` | Permitted when both sides allow |
| **T07** | `orders-api` calls `inventory-api:9090` | Blocked with no matching allow rule |
| **T08** | `orders-api` calls `payments-api:8443` | Permitted per business dependency and AuthZ |
| **T09** | `dev` workload calls `inventory` production | Denied by namespace/identity policy |
| **T10** | Pod has matching label in wrong namespace | Blocked by AND selector |
| **T11** | Test selector mistakenly written as two peer items | Catches unintended OR expansion |
| **T12** | Overlapping broad allow policy exists | Catches union-allow widening beyond intent |
| **T13** | `orders-api` queries DNS UDP/53 | Resolves valid names when DNS policy is correct |
| **T14** | DNS over TCP/53 when needed | Succeeds when permitted |
| **T15** | Cluster runs NodeLocal DNSCache | Topology-aware policy allows valid DNS |
| **T16** | App calls external API outside allowlist | Denied across relevant network paths |
| **T17** | App calls approved external API | DNS, routing, TLS, and AuthZ all pass |
| **T18** | `ipBlock` across Service/NAT path | Behavior matches actual CNI, not guesswork from YAML |
| **T19** | Pod attempts unauthorized metadata/control-plane call | Blocked by combined runtime/network/IAM controls |
| **T20** | Caller targets Pod IP directly instead of Service | Does not bypass security policy |
| **T21** | NodePort / public LB alternate path | Backend not exposed outside approved ingress |
| **T22** | `hostNetwork` / node-originated traffic | Actual enforcement and compensating controls verified |
| **T23** | Pod has secondary interface / SR-IOV | No unmonitored bypass path outside policy |
| **T24** | Service mesh mTLS wrong identity | Rejected despite L3/L4 reachability |
| **T25** | Valid API token lacking resource permission | HTTP 403 / AuthZ deny, not mistaken for network error |
| **T26** | Workload cert / trust bundle rotated | Valid traffic continues within SLO |
| **T27** | Canary rollout of default deny | DNS, metrics, health checks, and dependencies stay healthy |
| **T28** | Policy change during established connection | Conntrack behavior measured and documented in runbook |
| **T29** | DNS/CA/telemetry outage simulated in lab | Root cause diagnosed accurately and recovered safely |
| **T30** | Faulty policy rollback | App restores while deny paths stay intact |

### 29.3. Negative Testing Does Not Mean Attacking Infrastructure

A single TCP attempt to a **lab service** or an authorized DNS query proves many deny rules cleanly. There is no need to exploit systems, scan broadly, flood connections, or create disruptive traffic on someone else's infrastructure.

## 30. Non-Destructive Kubernetes Observation Commands

Run these commands only with **authorized cluster read access** without modifying cluster state. Outputs can contain sensitive topology, label, and endpoint information.

### 30.1. Viewing NetworkPolicies

```bash
# List policies across namespaces readable by the current account
kubectl get networkpolicy --all-namespaces

# Inspect policies and selectors for an application
kubectl -n orders get networkpolicy -o wide
kubectl -n orders describe networkpolicy allow-business-dependencies

# View full YAML to review AND/OR structure and ports
kubectl -n inventory get networkpolicy allow-orders-to-inventory -o yaml
```

**`kubectl get`/`describe` output only shows desired state** and metadata; it does not prove the CNI is actively blocking traffic.

### 30.2. Viewing Pod/Namespace Labels and Service Endpoints

```bash
# Namespace labels critical for namespaceSelector
kubectl get namespaces --show-labels

# Pod labels and node placement
kubectl -n orders get pods -o wide --show-labels
kubectl -n inventory get pods -o wide --show-labels

# Services and EndpointSlices to match target ports/IPs
kubectl -n inventory get services -o wide
kubectl -n inventory get endpointslices
```

The **EndpointSlice** resource aligns with modern endpoint discovery; exact output/permissions vary by cluster. When debugging, reconcile **Service port → targetPort → Pod listener**.

### 30.3. Viewing Service Status and Events

```bash
# Deployment/Pod events help distinguish an unready app from a policy drop
kubectl -n orders get deployments
kubectl -n orders get pods
kubectl -n orders get events --sort-by=.lastTimestamp
```

Never treat Pod **Ready** status as proof that all outbound API dependencies pass NetworkPolicy; readiness probes might not exercise those connections.

### 30.4. Inspecting Operator Permissions

```bash
# Permissions of the current Kubernetes identity
kubectl auth can-i list networkpolicies -n orders
kubectl auth can-i create networkpolicies -n orders
kubectl auth can-i update namespaces
```

If a team has overly broad rights to **update Pods/Deployments/Namespace labels**, review label governance because labels directly drive policy selectors.

## 31. Connectivity Testing in an Approved Lab

Below are **testing concepts**, not commands to execute on production without change approval.

### 31.1. Testing from a Pod with Verified Labels

In a test namespace containing a running Pod (or a test Pod created under procedure), call an approved business endpoint:

```bash
# This sends a request to an approved lab service
# without altering NetworkPolicy or Service definitions.
kubectl -n orders exec deploy/orders-api -- \
  sh -c 'wget -S -O /dev/null --timeout=3 http://inventory-api.inventory.svc.cluster.local:8080/health'
```

**Do not assume** the `orders-api` image includes `sh` or `wget`. Many production images are **distroless** with no shell; launching a **dedicated authorized test workload** is cleaner and safer.

### 31.2. Measuring Denied Paths

From an unauthorized test Pod in another namespace, probe the same endpoint at low rate and record the outcome. **Timeout/connection refused** is a clue, yet **insufficient to prove NetworkPolicy denial** without checking DNS, routing, target listeners, and CNI verdicts.

### 31.3. Avoid Drawing Conclusions from ICMP

Standard Kubernetes NetworkPolicy focuses on **TCP/UDP/SCTP** in supported models; whether ICMP passes or drops varies by CNI. **Ping pass/fail does not reliably represent L4 policy enforcement**.

### 31.4. Distinguishing DNS, TLS, and AuthZ Errors

- **DNS failure:** service name fails to resolve before any application TCP connection occurs.
- **Network deny:** flow dropped by dataplane; commonly causes timeouts/drops depending on plugin.
- **TCP refused:** Pod/service not listening, firewall rejects, or port mismatch.
- **TLS `unknown_ca` / hostname mismatch:** wrong transport identity, not necessarily a network block.
- **HTTP 401:** missing or invalid authentication credential.
- **HTTP 403:** missing authorization even though network and TLS succeeded.
- **HTTP 502/503/504:** gateway/upstream/availability failure; not automatically caused by NetworkPolicy.

## 32. Controlled NetworkPolicy Rollout Process

A frequent error is enabling **`default-deny-all`** across all of production before mapping dependencies. Network isolation must roll out through an evidence-backed change workflow.

### 32.1. Phases

1. **Inventory:** collect services, namespaces, labels, ports, endpoints, and owners.
2. **Observe:** gather flow traces, CNI telemetry, DNS records, and the dependency graph.
3. **Design:** default to deny-by-default, write minimal allows, and document residual risks.
4. **Preflight:** confirm CNI enforcement support, node/`hostNetwork`/SR-IOV behaviors.
5. **Staging:** run positive/negative test matrices covering mesh/DNS/CA/telemetry.
6. **Review:** sign-off from app owners, platform, network security, and SRE.
7. **Canary:** apply to a limited Pod group/namespace, measuring SLOs and policy drops.
8. **Rollout:** expand across verified namespaces and services.
9. **Reconcile:** compare desired policies against live CNI behavior and cloud routes.
10. **Maintain:** review whenever services, labels, namespaces, ports, or CNI versions change.

### 32.2. GitOps and Policy-as-Code

- Store NetworkPolicy manifests in versioned repos with code review.
- Use **admission/policy-as-code** to block overly broad **`namespaceSelector: {}`** or non-baseline public network settings.
- Include tests/linters checking **selector semantics, duplicate allows, and malformed default denies**.
- Attach owner, change ticket, and purpose metadata to every policy.
- Distinguish **CNI vendor cluster-wide security policies** from standard Kubernetes NetworkPolicy.
- Govern who can modify policies across app teams vs. platform automation.

### 32.3. Rollback Is Not "Enable Allow-All"

When a policy causes an outage, pinpoint the missing rule for **DNS/CA/telemetry/backend** and restore the **verified prior configuration** per the change plan. Deleting all policies or adding a temporary allow-all policy can open uncontrolled lateral movement paths.

If an emergency exception is unavoidable, record **owner, scope, expiry, approval, and revocation method**.

## 33. Real-World Incident Scenarios

### 33.1. Case A — After Default Deny, App Fails DNS Resolution

**Symptom:** `orders-api` was healthy; immediately after applying `default-deny-egress`, requests to `inventory-api` fail DNS lookup.

**Hypothesis:** UDP/TCP 53 to the actual resolver was not allowed; cluster uses NodeLocal DNSCache or different CoreDNS labels than the template policy.

**Investigation:** inspect `/etc/resolv.conf` or resolver config inside an authorized test Pod, Kubernetes DNS service/Pod labels, CNI drop telemetry, and actual source/destination IPs.

**Remediation:** open traffic strictly to the **right DNS resolver**, never add egress allow-all. Verify UDP/TCP DNS and app connectivity by Service name.

### 33.2. Case B — Namespaces Are Split, Yet Dev Still Reaches Prod

**Symptom:** a Pod in `dev` reaches `inventory-api` in `prod` by Pod IP or Service.

**Common root cause:** a separate namespace was created **without any NetworkPolicy**, or a policy uses an overly broad **`namespaceSelector`**, or the CNI does not enforce NetworkPolicy.

**Remediation:** verify CNI enforcement; apply default deny on target/source per policy; specify governed namespace/pod selectors. Verify `dev` is blocked while `orders-prod` succeeds.

### 33.3. Case C — Indentation Review Miss Opens an Entire Namespace

**Symptom:** intended only `orders-api` in `orders`, yet every Pod in `orders` can call `inventory-api`.

**Root cause:** policy placed **`namespaceSelector`** and **`podSelector`** as two separate items under **`from`**, forming OR instead of AND.

**Remediation:** merge both selectors into **one peer item**, verify with differently labeled Pods, and check YAML structure prior to deploy.

### 33.4. Case D — Mesh mTLS Works, Yet Direct Backend Port Is Open

**Symptom:** requests traversing the mesh proxy are authenticated; however, an un-meshed Pod can still connect directly to the backend via another path.

**Root cause:** mesh is in permissive mode, traffic isn't redirected, or NetworkPolicy/cloud firewalls fail to block direct backend access.

**Remediation:** enforce strict mTLS where required, block proxy bypass paths, and authenticate workload identity properly; test that plaintext/unauthorized peers are rejected.

### 33.5. Case E — App with Secondary Interface Bypasses CNI Policy

**Symptom:** `eth0` traffic is blocked as designed, yet a workload with **`net1`/SR-IOV** still reaches a sensitive VLAN.

**Root cause:** CNI policy applies only to the primary interface; the secondary network uses a separate dataplane/policy domain.

**Remediation:** inventory multihomed networks, enforce firewall/VRF/host policies on the secondary path or remove unneeded interfaces. Test every attached network path.

### 33.6. Case F — LoadBalancer Service Created Outside Process

**Symptom:** team intended ClusterIP + ingress gateway, yet changing a Service type to LoadBalancer spun up a new external frontend.

**Root cause:** Kubernetes RBAC/admission or cloud controller privileges failed to restrict public exposure types.

**Remediation:** restrict Service types/annotations, tighten cloud IAM, audit active public endpoints and backend policies; never treat NetworkPolicy as the sole guard against Internet ingress.

### 33.7. Case G — HTTP 403 Misdiagnosed as NetworkPolicy Block

**Symptom:** service A completes TCP/TLS to service B, then receives HTTP 403.

**Likely causes:** JWT scope, API RBAC/ABAC, tenant mismatch, ownership check, or mTLS identity mapping.

**Remediation:** correlate CNI allow logs + TLS peer validation + application AuthZ logs by request ID. Never widen network CIDRs over an HTTP 403.

### 33.8. Case H — CNI Upgrade Causes Intermittent Drops

**Symptom:** only certain nodes show elevated drops after a CNI upgrade.

**Hypothesis:** policy enforcement behavior change, agent health, eBPF map limits, conntrack differences, or routing mismatch.

**Investigation:** compare node/CNI versions, agent logs, flow verdicts, service endpoints, and node placement before vs. after upgrade.

**Remediation:** follow approved rollout/rollback plans and verify per node. Never disable all policies to mask an upgrade bug.

## 34. Threat Model: Where Network Isolation Fails

| Weakness | Consequence | Defense |
| --- | --- | --- |
| No NetworkPolicy; CNI defaults to allow | Easier lateral movement | Default deny + CNI dataplane tests |
| Policy API accepted yet unsupported by CNI | False sense of security | Verify plugin/features and negative tests |
| Namespaces split without egress deny | Dev/prod can still connect freely | Enforce isolation in both directions per dependencies |
| `namespaceSelector`/`podSelector` written as OR | Over-exposes peers | YAML reviews, automated selector tests |
| Overlapping broad allow-all policy | Union widens access past intent | Inventory all policies selecting each Pod |
| DNS/CA/telemetry accidentally blocked | Outage or failed cert rotation | Separate owner-tracked dependency policies |
| Broad TCP/443 egress to all IPs | Exfiltration/SSRF over HTTPS | Egress firewall/proxy, identity, app SSRF controls |
| `ipBlock` mismatch due to NAT | Bypass or false denial | CNI-specific data-path tests |
| Pod uses `hostNetwork`/`privileged` | Escapes Pod policy boundary | Admission, RBAC, host firewalls |
| Compromised CNI/host | Enforcement bypassed/tampered | Node security, least privilege, integrity monitoring |
| Secondary interface lacks policy | Alternate path bypass | Inventory all NICs, SR-IOV/VRF controls |
| NodePort / rogue public LB | Direct backend exposure | Ingress inventory, cloud firewall, admission |
| Service mesh mTLS permissive/bypassed | Unauthenticated peer | Strict identity policy + path validation |
| Labels editable arbitrarily | Caller gains unapproved network reach | RBAC/admission/label governance |
| Weak tokens / API AuthZ | Attacker abuses valid network path | mTLS/OAuth and resource-level AuthZ |
| No monitoring of denied flows | Blind to attacks vs. outages | CNI flow logs, SIEM, traces |
| Policy edited without testing established flows | Sessions persist unexpectedly | Validate conntrack behavior |
| Shared nodes / untrusted tenants | Kernel/control-plane blast radius | Dedicated nodes/clusters or sandbox isolation |

### 34.1. Three Distinct Types of Evidence

- **Configuration evidence:** NetworkPolicy YAML, namespace labels, route/firewall configs.
- **Enforcement evidence:** CNI verdicts, authorized packet captures, allow/deny tests.
- **Application evidence:** mTLS/token verification, API AuthZ decisions, traces/statuses.

**Configuration evidence alone never proves isolation works.**

## 35. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "Containers have separate namespaces, so all connections are blocked" | Namespaces isolate network stacks, not peers | Explicit policies/routes/firewalls are needed |
| "A Kubernetes Namespace acts like a VPC" | Namespaces mainly organize resources | NetworkPolicy/CNI segments Pod flows |
| "Having a NetworkPolicy object means traffic is blocked" | CNI may not enforce policies | Test dataplane allow/deny directly |
| "Default-deny ingress blocks all outbound traffic" | Directions are independent | Add egress policy too |
| "Egress allow on A guarantees B accepts" | B may still be ingress-isolated | Both ends must allow |
| "Last rule wins" | Native NetworkPolicy unions allow rules | Inspect all policies selecting a Pod |
| "Higher-priority policy denies traffic" | Native policy has no priority/deny like firewalls | CNI extensions differ from native standard |
| "Two selectors under `from` are always AND" | Separate list items are OR | Same peer item is AND |
| "Empty `podSelector` selects zero Pods" | It selects every Pod in the namespace | Use exact selectors or omit allow rules |
| "NetworkPolicy can allow `api.example.net`" | Native policy has no FQDN field | Use gateway or CNI-specific FQDN policy |
| "Port 443 guarantees valid peers" | TCP port does not authenticate identity | Enforce TLS/mTLS and AuthZ |
| "Allowing DNS opens the entire Internet" | DNS lookup differs from data egress | Control each destination flow |
| "NetworkPolicy encrypts overlay traffic" | Isolation and encryption are distinct | Use mTLS or underlay/network encryption |
| "Pods on the same node are isolated automatically" | Host routing/privileged paths pose risks | Enforce node/host policies too |
| "NetworkPolicy controls all `hostNetwork` flows" | CNI/host behavior varies | Test and enforce host firewalls |
| "Blocking `eth0` blocks SR-IOV" | Secondary NICs use separate dataplanes | Apply multi-interface policies |
| "Service ClusterIP is a firewall" | Services handle discovery/load balancing | Enforce NetworkPolicy and app auth |
| "Ingress gateway guarantees no NodePort bypass" | Alternate ingress paths may exist | Audit ingress inventory, routing, firewalls |
| "Mesh mTLS replaces all NetworkPolicy" | Mesh bypass, DoS, and L3 reachability remain | Combine segmentation with identity |
| "NetworkPolicy replaces app authorization" | L3/L4 policy cannot check objects/tenants/methods | Enforce resource-level AuthZ |
| "An HTTP 403 means the firewall blocked it" | 403 typically comes from HTTP/authz layer | Correlate network, TLS, and app logs |
| "Ping failing means all TCP is denied" | ICMP handling depends on CNI | Test the real target protocol |
| "Private Pods can never be reached from the Internet" | Public LB/Ingress/NodePort can expose them | Audit all frontends |
| "Once default deny is on, stop monitoring" | Config drift and false drops still happen | Keep flow telemetry, regression tests, alerts |

## 36. Checklist for Application Network Isolation

- [ ] Dependency graph exists mapping source–destination by service, namespace, port, protocol, environment, and owner.
- [ ] Flows are classified across north–south, east–west, ingress, egress, and management/control plane.
- [ ] Confirmed CNI enforces Kubernetes NetworkPolicy rather than merely checking API objects exist.
- [ ] Default-deny ingress is configured for workloads/namespaces requiring isolation.
- [ ] Corresponding default-deny egress is configured, not only one direction.
- [ ] Every allow policy selects strictly the needed Pods and namespaces.
- [ ] Selectors use **AND/OR** correctly; tested against identical labels in wrong namespaces.
- [ ] Audited all other NetworkPolicies that could widen the union of allow rules.
- [ ] Namespace/Pod labels are governed by RBAC/admission.
- [ ] ServiceAccounts and permissions to create/edit Pods or network policies are restricted.
- [ ] DNS policy matches the actual resolver (CoreDNS/NodeLocal), covering UDP and TCP as needed.
- [ ] CA, identity, telemetry, registry, and service discovery dependencies have approved paths.
- [ ] Service ports, `targetPorts`, named ports, and endpoints match policies.
- [ ] Connectivity is tested via Service name, ClusterIP, Pod IP, and relevant alternate paths.
- [ ] Egress to external APIs uses controlled IP/CIDR allowlists or gateways/proxies.
- [ ] Vendor FQDN policies are clearly documented as CNI-specific rather than native NetworkPolicy.
- [ ] Both IPv4 and IPv6 address families are covered by policies.
- [ ] Pre-/post-policy NAT/SNAT/DNAT behavior is tested on the live CNI.
- [ ] Metadata, Kubernetes API, kubelet, and node management paths are evaluated separately.
- [ ] `hostNetwork`, privileged Pods, host ports, and DaemonSets are tightly controlled.
- [ ] SR-IOV/Multus/secondary interfaces create no unintended bypass paths.
- [ ] Overlay/underlay and node-to-node control traffic have appropriate routing, firewalls, and encryption.
- [ ] Cloud VPC/VNet SGs/NSGs/NACLs/routes align with Pod-level policies.
- [ ] No public Ingress/NodePort/LoadBalancer bypass exists outside approved gateways/WAFs.
- [ ] Service mesh mTLS enforces peer identity where required with no unintended plaintext fallback.
- [ ] API authorization verifies roles, scopes, tenants, object ownership, and business rules.
- [ ] Alerts exist for CNI agent/flow drops, DNS failures, certificate rotation, and policy edits.
- [ ] Logs capture source/destination identities, policy IDs, timestamps, verdicts, and trace IDs.
- [ ] Raw access tokens, private keys, database passwords, and sensitive payloads are kept out of logs.
- [ ] Positive/negative tests cover valid flows, wrong labels, wrong namespaces, and wrong ports.
- [ ] Node/`hostNetwork`/multi-interface/IPv6 cases are tested per live cluster topology.
- [ ] Canary/rollout/rollback, service SLOs, and established connection behaviors are tested.
- [ ] GitOps/IaC review, policy validation, and change approvals are active.
- [ ] Exceptions record owner, scope, expiration, audit trail, and revocation steps.
- [ ] Runbooks exist to triage DNS, routing, NetworkPolicy drops, TLS/mTLS, 401/403, and availability issues.
- [ ] Untrusted tenants are evaluated for dedicated nodes/clusters or stronger sandboxes.
- [ ] Tests touch only authorized clusters/assets without disruptive load.

## 37. Summary

**Network isolation between applications** reduces the ability of one container workload to reach workloads outside its legitimate business dependencies. In Docker, this involves **network namespaces, veth/bridges, published ports, and host networking**. In Kubernetes, the focus shifts to **CNI enforcement and NetworkPolicy**, built on **ingress/egress default deny, explicit allow by Pod/namespace/port, and additive allow rules**.

**Separate namespaces, Service ClusterIPs, private Pod IPs, or the mere presence of a NetworkPolicy object do not prove effective isolation.** Verification requires checking **actual packet paths, AND/OR selectors, policies on both source and destination, DNS/identity dependencies, Pod IP/Service/NAT paths, node/`hostNetwork` traffic, and secondary interfaces**. Meanwhile, L3/L4 NetworkPolicy **never replaces encryption, peer authentication, or API authorization**.

Within the **SECURITY_NETWORK_SECURITY** module, a resilient architecture combines **network segmentation + CNI NetworkPolicy + cloud/host firewalls + TLS/PKI/mTLS + workload identity + API authorization + continuous monitoring and testing**. The desired outcome is not merely "traffic stops flowing," but **authorized flows follow intended paths, unauthorized flows are denied, changes remain governed, and every connectivity decision rests on verifiable evidence**.
