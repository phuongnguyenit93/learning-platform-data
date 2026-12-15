# NetworkPolicy Ingress Rules and Egress Rules in Kubernetes

A development team deploys three components in Kubernetes: a frontend, an order-processing API, and a database. By default, many clusters allow Pods to communicate with other Pods at the network layer. If the frontend is compromised, it could attempt to connect to the database despite having no functional need to do so. The security team wants **only the frontend to call the API on port 8080**, **only the API to connect to the database on port 5432**, and only approved workloads to send DNS queries to the name-resolution system.

Kubernetes `NetworkPolicy` provides a declarative way to specify **traffic permitted to enter a Pod (Ingress)** and **traffic permitted to leave a Pod (Egress)** based on label selectors, namespaces, IP ranges, protocols, and ports. However, NetworkPolicy **does not create network isolation if the cluster lacks a CNI supporting policy enforcement**; nor does it verify user identities, HTTP paths, tenants, or L7 packet payloads.

This lesson belongs to the **Kubernetes Network Security** chapter of module **SECURITY_NETWORK_SECURITY**, connecting to network segmentation, firewalls, connection authentication, DNS, VPNs, IDS/IPS, TLS, cloud networking, and threat modeling.

**Core principle:** **Ingress and Egress in NetworkPolicy define traffic direction relative to the Pods selected by the policy.** Allow rules are **additive**, with no firewall ACL priority ordering and no standard `deny` field. Policies take effect accurately only when **the CNI, network topology, and object scope** actually support them.

## 1. Learning Objectives

After completing this lesson, you should be able to:

1. Explain the differences between **NetworkPolicy Ingress**, **NetworkPolicy Egress**, and the Kubernetes **HTTP Ingress resource**.
2. Read `podSelector`, `namespaceSelector`, `ipBlock`, `policyTypes`, `ports`, `from`, and `to` accurately.
3. Distinguish an **empty** rule list, an **empty rule `- {}`**, and omitted peer/port lists.
4. Build **default-deny ingress/egress**, then add **minimal allow** flows for DNS and applications.
5. Explain how policies **combine additively via union**, how two-sided ingress/egress rules interact, and how reply traffic behaves.
6. Write multi-namespace policies by placing `namespaceSelector` and `podSelector` inside **the same peer item**.
7. Identify limitations of IP-based egress, Service/ClusterIP, NAT, CNI, `hostNetwork`, node traffic, service meshes, and pre-existing connections.
8. Design positive/negative tests, monitoring, rollouts, rollbacks, and checklists for Kubernetes network segmentation.

## 2. Distinguishing Ingress Rules, Egress Rules, and the Ingress Resource

| Term | Belongs To | Meaning | Do Not Interpret As |
|---|---|---|---|
| **NetworkPolicy Ingress** | `NetworkPolicy.spec.ingress` | Permits traffic **entering selected Pods** | An HTTP Ingress rule routing hostnames/paths |
| **NetworkPolicy Egress** | `NetworkPolicy.spec.egress` | Permits traffic **leaving selected Pods** | A NAT gateway or cloud Internet egress policy |
| **Kubernetes Ingress** | `Ingress` resource | Declares HTTP/HTTPS routing to Services via an ingress controller | A network firewall filtering Pods by source/destination |
| **Gateway API HTTPRoute** | `HTTPRoute` resource | L7 routing by hostname/path/header and Gateway | A mechanism blocking all L3/L4 Pod-to-Pod traffic |
| **Cloud security group/firewall** | Cloud VPC/VNet or host | Controls flows at its respective infrastructure layer | A complete replacement for NetworkPolicy |

Example from the API Pod's perspective:

~~~text
  [Frontend Pod] -- TCP/8080 --> [Orders API Pod] -- TCP/5432 --> [DB Pod]
                                  ^
                                  |
                      Orders API Ingress

  Frontend Egress:   to Orders API:8080
  Orders API Egress: to DB:5432 and DNS per policy
  DB Ingress:        only from Orders API:5432
~~~

The name `Ingress` causes confusion because Kubernetes also has an Ingress Controller and `Ingress` resource. Throughout this lesson, unless stated otherwise, **Ingress/Egress rules always refer to NetworkPolicy directions relative to Pods**.

### 2.1. At Which Layer Do Policies Operate?

Standard `NetworkPolicy` focuses on **L3/L4** connectivity: Pods, namespaces, IP ranges, and TCP/UDP/SCTP ports where supported by the plugin. It does **not** govern:

- HTTP URL path `/admin`, HTTP `Host` headers, or request headers.
- OAuth/JWT permissions, user roles, tenant IDs, or object IDs.
- TLS certificate/hostname verification and mTLS peer identity.
- DNS FQDN allowlists via a standard Kubernetes NetworkPolicy field.
- Host/node traffic or every NAT path uniformly across all CNIs.

Some CNIs and service meshes provide **extended CRDs** for FQDN, L7, identity, or host policies; those are **product-specific features**, not built into `networking.k8s.io/v1`.

## 3. Where Is Kubernetes NetworkPolicy Enforced?

The API server accepts and stores NetworkPolicy resources. **The network plugin (CNI) or integrated policy engine** is responsible for translating declarations into live packet-filtering rules per implementation. API server acceptance **does not mean rules are enforced**.

~~~mermaid
flowchart LR
    OPS["Operator / GitOps"] --> API["kube-apiserver"]
    API --> NP["NetworkPolicy API object"]
    NP --> ENGINE["CNI / network-policy enforcement"]
    ENGINE --> VETH["Pod networking / datapath"]
    A["Source Pod"] --> VETH --> B["Destination Pod"]
    POLICY["RBAC / admission / workload identity"] -.-> API
    L7["TLS / App AuthN/AuthZ"] -.-> B
~~~

### 3.1. Prerequisites

Before authoring policies for production, verify:

1. Which **CNI/plugin** and version the cluster runs, and how it supports **Ingress/Egress NetworkPolicy**?
2. Does it support `ipBlock.except`, named ports, SCTP, `endPort`, IPv6, and policy on the active traffic paths?
3. Do Pods use `hostNetwork`, secondary interfaces, Multus, egress gateways, eBPF datapaths, or a service mesh?
4. Does DNS route to **CoreDNS Services, DNS Pods, NodeLocal DNSCache, or external resolvers**?
5. Are cloud security groups, host firewalls, VPC routing, NAT, or endpoint policies in the path?
6. Can you capture **flow verdicts/logs** from the CNI or matching observability tools?

**Never treat creating a `NetworkPolicy` as security proof.** Test live traffic from selected Pods and control Pods in an authorized environment.

## 4. Anatomy of a NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-api-from-web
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
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
~~~

**Reading from outside in:**

- `metadata.namespace: orders`: the NetworkPolicy **lives in namespace `orders`** and selects Pods within this namespace.
- `spec.podSelector.matchLabels.app: orders-api`: **only `orders-api` Pods in namespace `orders`** are governed by this policy.
- `policyTypes: [Ingress]`: the policy establishes isolation and allowances for **inbound traffic** to those selected Pods.
- `ingress.from`: the source must be a Pod labeled `app=web` **inside the namespace labeled `kubernetes.io/metadata.name=edge`**.
- `ports`: **TCP traffic to destination port 8080** is allowed provided other network and identity layers also permit it.
- This policy **grants no egress permission to `web` Pods** and **does not select Pods in namespace `edge`** as policy targets.

The `kubernetes.io/metadata.name` label is automatically populated on namespaces in supported Kubernetes versions; in custom environments, **verify existing labels**. Never assume an arbitrary namespace carries custom labels operators have not applied.

### 4.1. `spec.podSelector` Differs from `podSelector` Inside Peers

| Location | Meaning | Scope |
|---|---|---|
| `spec.podSelector` | Selects **Pods governed by the policy** | Namespace containing the NetworkPolicy |
| `ingress[].from[].podSelector` without `namespaceSelector` | Selects **source Pods** | Same namespace as the NetworkPolicy |
| `egress[].to[].podSelector` without `namespaceSelector` | Selects **destination Pods** | Same namespace as the NetworkPolicy |
| Peer with both `namespaceSelector` and `podSelector` | Selects matching Pods **inside selected namespaces** | Cross-namespace |
| Standalone `namespaceSelector` | Selects all Pods in matching namespaces | Cross-namespace, potentially broad |
| `ipBlock` | Matches IPs in CIDR minus `except` | IPv4/IPv6 per CNI/datapath support |

**Common trap:** placing `namespaceSelector` and `podSelector` as **two separate `from` items** creates **OR**, not AND.

## 5. Isolation: When Are Pods Blocked by Default?

NetworkPolicy follows a **default-allow model until a policy isolates a Pod in a given direction**, within CNI/datapath enforcement scope.

- If **no policy** selects a Pod for Ingress: the Pod is **not ingress-isolated** by NetworkPolicy.
- If **at least one policy** selects the Pod with `Ingress` in `policyTypes`: the Pod **is ingress-isolated**; only flows matching **at least one ingress allow rule** across policies selecting that Pod are allowed.
- Likewise, `Egress` isolates the Pod's **outbound direction** without automatically isolating inbound traffic.

Isolation levels can differ across Pods in the same namespace when label selectors target distinct subsets.

### 5.1. Default-Deny Ingress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Explanation:

- `podSelector: {}` selects **all Pods in namespace `orders`**, not all Pods cluster-wide.
- `policyTypes: [Ingress]` isolates the Ingress direction for those Pods.
- `ingress: []` defines zero allow rules **within this policy**.
- If **another Ingress policy** also selects these Pods, its allow rules remain active because policies combine additively.
- **Egress is not isolated by this policy** unless another Egress policy applies.

### 5.2. Default-Deny Egress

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
  egress: []
~~~

Potential impact: Pods fail to resolve DNS because DNS queries are **egress**; applications lose database, API, telemetry, and identity connectivity until matching allow rules are added.

### 5.3. Bidirectional Default-Deny

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This serves as a **baseline policy** for namespace `orders`, **not an unbreakable absolute deny**. Another policy allowing traffic will add to it. You cannot apply a "new deny NetworkPolicy" to override an existing allow rule: you must edit or remove the overly broad allow policy.

### 5.4. Risks of Omitting `policyTypes`

When `policyTypes` is omitted, Kubernetes infers policy types from the rules: **`Ingress` is always included by default**, while **`Egress` is added only if egress rules exist**. Therefore:

- Do not assume `egress: []` **without `policyTypes: [Egress]`** always gives the intended default-deny egress.
- For readability and clarity, **declare `policyTypes` explicitly**.
- Never look at a policy containing only `ingress` and conclude outbound traffic is isolated.

## 6. Additive Rules: NetworkPolicy Has No Standard `deny`

If Pod `orders-api` matches three Ingress policies:

~~~text
Policy A: allows frontend to TCP/8080.
Policy B: allows monitoring to TCP/9090.
Policy C: allows namespace staging to TCP/8080.

Effective Ingress allowed to Pod:
  union(A.allow, B.allow, C.allow)

There is NO:
  "C is last, so C overrides A"
  "default-deny outranks allow"
  "a separate deny policy revokes B"
~~~

A new policy **can only expand** permitted flows; it cannot narrow allowances granted by another policy.

### 6.1. How This Differs from Ordered Firewall ACLs

| Model | Decision Mechanism |
|---|---|
| Standard Kubernetes NetworkPolicy | Allow rules across all matching policies are **unioned**; isolated per direction |
| Traditional firewall rule list | Supports ordered deny/allow, priority, first-match, or custom semantics |
| Typical cloud security group | Usually additive allow, though specifics vary by cloud |
| CNI vendor policy CRDs | May support explicit deny, tiers/priorities, and L7; **not** standard NetworkPolicy API |

When an unintended flow is permitted, inspect **all NetworkPolicies selecting the Pod** and evaluate every rule—not just the most recent manifest applied by GitOps.

### 6.2. Test Before Trusting a Policy

Suppose default-deny is applied yet connections to the API still succeed:

1. Do the target Pod's namespace and labels match what the policy selects?
2. Does the CNI support and enforce NetworkPolicy?
3. Does **another policy** permit that same flow?
4. Is this normal Pod traffic or a `hostNetwork`/node/service special path?
5. Was the TCP connection already established **before the policy changed**?

Never try to fix it by writing an imaginary "deny policy" in standard NetworkPolicy.

## 7. Evaluating an Ingress Rule

Example:

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: gateway
      - namespaceSelector:
          matchLabels:
            environment: observability
    ports:
      - protocol: TCP
        port: 8080
      - protocol: TCP
        port: 9090
~~~

For **target Pods selected by `spec.podSelector`**, this rule allows:

- Traffic from Pods labeled `role=gateway` **in the policy's namespace**; **OR**
- Traffic from **all Pods** in namespaces labeled `environment=observability`;
- And the destination port must be **TCP/8080 OR TCP/9090**.

The two `from` items have an **OR** relationship. The two `ports` items also have an **OR** relationship. A peer condition and a port condition within **the same ingress rule** must both be satisfied to permit traffic.

### 7.1. Writing AND Correctly for Namespace and Pod

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: edge
        podSelector:
          matchLabels:
            app: web
    ports:
      - protocol: TCP
        port: 8080
~~~

This is **one peer** with two selectors; the result is **Pod `app=web` AND in namespace `edge`**, not every Pod in `edge`.

### 7.2. A YAML Indentation Bug That Expands Access

~~~yaml
# ANTI-PATTERN: 2 items in from => OR, NOT AND.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: edge
      - podSelector:
          matchLabels:
            app: web
    ports:
      - protocol: TCP
        port: 8080
~~~

Effect: allows:

1. **Every Pod in namespace `edge`**, even without `app=web`; **or**
2. **Every Pod `app=web` in the policy's namespace**, even outside `edge`.

This is a frequent example of **cross-namespace privilege expansion** caused not by a CNI bug, but by YAML list-item nesting.

### 7.3. Omitting `from` or `ports`

An ingress rule omitting `from` generally matches **all sources** within NetworkPolicy semantics; a rule omitting `ports` generally matches **all supported ports/protocols**. Thus the following rule is extremely broad:

~~~yaml
# ANTI-PATTERN: allows inbound from all sources to selected Pods.
ingress:
  - {}
~~~

**Completely opposite** to `ingress: []`, which defines **zero allow rules in the policy**. When reviewing YAML, distinguishing an **empty list** from a **list containing an empty rule** is mandatory.

## 8. Evaluating an Egress Rule

Egress applies to Pods selected by `spec.podSelector`, while `to` and `ports` describe **the destination and port of outbound traffic**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-to-db
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Read as: only Pods `app=orders-api` in namespace `orders` are **permitted to send TCP to port 5432 of `app=orders-db` Pods in the same namespace**, subject to other controls.

It does **not**:

- Allow any app to read the database with arbitrary accounts.
- Automatically grant ingress on `orders-db` Pods if the database is ingress-isolated.
- Guarantee DNS or Service IPs to the database work on every CNI.
- Remove egress allowances granted by other policies.

### 8.1. Unrestricted Egress Destination Is a Potential Vulnerability

~~~yaml
# ANTI-PATTERN if the goal is controlling Internet egress:
egress:
  - ports:
      - protocol: TCP
        port: 443
~~~

Because **`to` is omitted**, the rule lets selected Pods send TCP/443 to **any destination** in matching scope, not solely legitimate HTTPS services. Egress TCP/443 **does not mean only trusted sites or the right tenant**.

To restrict by **FQDN/SaaS**, standard NetworkPolicy **has no domain selector**. You need an egress proxy/gateway, cloud firewall, or CNI extension with tested DNS/FQDN policy support.

## 9. Two Sides of a Connection: When Are Both Ingress and Egress Needed?

For Pod A → Pod B, evaluate outbound **from Pod A** and inbound **to Pod B**:

~~~mermaid
flowchart LR
    A["Pod web (namespace edge)"] -->|"web egress: TCP/8080"| LINK["Datapath / Service / routing"]
    LINK -->|"orders-api ingress: TCP/8080"| B["Pod orders-api (namespace orders)"]
    B -.->|"Response traffic via flow state/CNI"| A
~~~

- If `web` is **egress-isolated**, a policy must allow **web → orders-api**.
- If `orders-api` is **ingress-isolated**, a policy must allow **web → orders-api** on `orders-api`.
- If one side is **not isolated in its direction**, NetworkPolicy on that side needs no extra allowance.
- If both sides are isolated, **both conditions** must be satisfied.
- **Reply traffic** for an allowed connection is generally permitted by stateful datapath/CNI connection tracking without writing explicit reverse rules. Protocol/conntrack and CNI edge cases must still be tested.

### 9.1. Bidirectional Matrix

| Pod A Egress | Pod B Ingress | NetworkPolicy Result for A → B |
|---|---|---|
| Not isolated | Not isolated | Not blocked by NetworkPolicy |
| Isolated, no allow | Not isolated | Blocked at side A |
| Not isolated | Isolated, no allow | Blocked at side B |
| Isolated, allows B | Isolated, no allow for A | Blocked at side B |
| Isolated, no allow for B | Isolated, allows A | Blocked at side A |
| Isolated, allows B | Isolated, allows A | Permitted by NetworkPolicy; still depends on DNS, routes, Service, AuthZ |

**Permitted by NetworkPolicy ≠ connection will succeed.** The target Pod may lack a listener, the Service selector may be wrong, TLS certificates may mismatch, the DB may reject login, or cloud firewalls may block it.

## 10. Designing a Three-Tier Application

We construct a lab model with:

| Component | Namespace | Illustrative Labels | Application Port |
|---|---|---|---|
| Frontend | `edge` | `app=web` | Calls API |
| Orders API | `orders` | `app=orders-api` | Receives TCP/8080 |
| Orders DB | `orders` | `app=orders-db` | Receives TCP/5432 |
| DNS | `kube-system` | Label per CoreDNS setup | UDP/TCP/53 or node-local path |

**Target policy:**

- Namespaces `edge` and `orders` start with **default-deny ingress/egress** for all Pods in both namespaces.
- `web` Pods may send TCP/8080 to `orders-api` Pods; cannot connect directly to DB.
- `orders-api` Pods accept TCP/8080 only from `web` in namespace `edge`.
- `orders-api` Pods may send TCP/5432 to `orders-db` Pods.
- `orders-db` Pods accept TCP/5432 only from `orders-api`.
- `web`/`API` may send DNS queries to approved resolvers; exact DNS path depends on cluster.
- API/DB/TLS authorization and Secrets management still apply independently.

### 10.1. Flow Diagram

~~~mermaid
flowchart TD
    subgraph EDGE["Namespace edge"]
      WEB["Pod app=web"]
    end
    subgraph ORDERS["Namespace orders"]
      API["Pod app=orders-api"]
      DB[("Pod app=orders-db")]
    end
    subgraph DNS["Namespace kube-system / node DNS"]
      RES["CoreDNS or NodeLocal DNSCache"]
    end
    WEB -->|"ALLOW TCP/8080"| API
    API -->|"ALLOW TCP/5432"| DB
    WEB -->|"ALLOW DNS per topology"| RES
    API -->|"ALLOW DNS per topology"| RES
    WEB -.->|"DENY TCP/5432"| DB
    WEB -.->|"DENY unapproved"| OUT["Other destinations"]
~~~

In this lab, namespace and Pod labels must match the design. This is an **illustrative scenario**; reading the lesson does not create any real Deployment, Service, or DB.

## 11. Step 1 — Per-Namespace Baseline Default-Deny

A NetworkPolicy selects Pods **only inside its own namespace**; therefore, create baselines for **each namespace** to be isolated.

~~~yaml
# Namespace edge
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: edge
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# Namespace orders
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: orders
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
~~~

**Operational warning:** applying default-deny Egress to a production namespace can break **DNS, API calls, registry access, telemetry, OAuth/IdP, databases, message queues, and webhooks**. Never apply it blindly to system namespaces or customer-facing clusters. Inventory flows, canary, and prepare a recovery plan.

## 12. Step 2 — Permit Exact Application Flows

### 12.1. API Ingress Strictly from Frontend in Namespace `edge`

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-edge-web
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
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
~~~

When reviewing, check that **`namespaceSelector` and `podSelector` sit under the same `-` bullet in `from`**. Wrong indentation or splitting into two peers expands access unintentionally.

### 12.2. Frontend Egress Strictly to API

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-egress-to-orders-api
  namespace: edge
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
~~~

Policies 12.1 and 12.2 pair to enable **`web → orders-api`** when both `web` egress and `API` ingress are isolated.

### 12.3. API Egress Strictly to Database

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-to-orders-db
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

### 12.4. Database Ingress Strictly from API

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-ingress-from-orders-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

**Expected lab outcome:** `web` to `API/8080` succeeds under NetworkPolicy; `API` to `DB/5432` is allowed; direct `web` to `DB/5432` is denied. Still, **database authorization remains independent**: an unauthorized DB account must be rejected even when networking allows the connection.

## 13. Step 3 — DNS Egress After Default Deny

**DNS is one of the most frequently forgotten connections under default-deny Egress.** Pods often need to resolve `orders-api.orders.svc.cluster.local` to a Service IP before connecting. When DNS is blocked, apps usually report "host not found" before ever attempting TCP to the API.

### 13.1. Example Allowing DNS to CoreDNS Pods

In a lab cluster, assume CoreDNS Pods reside in `kube-system` with label `k8s-app=kube-dns` (an **assumption that must be verified**):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-egress-to-cluster-dns
  namespace: edge
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes: [Egress]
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

**Verify before applying:**

1. Check actual **DNS Pod labels**; many clusters use different labels.
2. Check the DNS Service IP in Pod `/etc/resolv.conf` and whether NodeLocal DNSCache is used.
3. Verify how the CNI enforces policies when requests hit a **Service ClusterIP** and get NATed/routed to DNS Pods. Do not assume all dataplanes match pre/post-DNAT identically.
4. Check whether DNS traverses a node-local IP, link-local address, or proxy; the Pod-to-Pod selector above may be **insufficient**.
5. Check both **UDP/53 and TCP/53** where needed. Large responses, retries, or certain resolver modes require TCP.
6. Never use `egress: - {}` to "fix DNS," as it permits **all egress** under NetworkPolicy semantics.

If Orders API also needs DNS resolution, create a matching policy in **namespace `orders`** selecting `app=orders-api`. A policy in `edge` does not apply to `orders`.

### 13.2. Why Not Allow Every Pod to Send Outbound UDP/53?

A rule restricting only **port 53** without restricting **destinations** still lets workloads query any reachable rogue resolver. That undermines internal domain control and visibility.

To secure DNS:

- Constrain both sources and **target DNS resolvers** with enforceable policies.
- Use managed resolvers with policy-aligned logging/retention and anti-abuse controls.
- Address clients using **DoH/DoT**: standard NetworkPolicy cannot extract domain names from TCP/443 connections.
- Provision explicit egress paths for identity systems, certificate validation, or cloud APIs if truly needed; never lump everything under a "DNS exception."

## 14. `ipBlock`: Restricting by IP Address and CIDR

`ipBlock` is useful when matching **IP/CIDR ranges**, typically suited for stable **out-of-cluster addresses**. Example:

~~~yaml
# Lab example; DOES NOT connect to a real Internet service.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: demo-egress-to-documentation-range
  namespace: sandbox
spec:
  podSelector:
    matchLabels:
      app: cidr-lab-client
  policyTypes: [Egress]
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

`203.0.113.0/24` is an IPv4 range reserved for **documentation**, not a real service endpoint. The rule illustrates allowing TCP/443 to part of a CIDR while excluding the upper half via `except`.

### 14.1. Common Limitations

- **SaaS, CDN, storage, and cloud API IPs change**, are shared across tenants, or depend on DNS/region.
- IPs after **SNAT/DNAT**, Services, ingresses, or egress gateways may differ from what the app thinks it connects to. **NAT vs. network-policy ordering is not standardized uniformly across all CNIs.**
- Pod IPs have dynamic lifecycles; prefer `podSelector`/`namespaceSelector` over `ipBlock` for **in-cluster workloads**.
- IPv6 requires matching IP ranges and dual-stack CNI support; protecting only IPv4 can leave IPv6 paths wide open.
- `ipBlock.except` excludes a range within **that single peer entry**, not as a **global deny** overriding other policies.

If Policy A allows `203.0.113.0/24` minus the second half, while Policy B allows all of `203.0.113.0/24` on the same port, **B reopens the range excluded by A** because allowances union.

### 14.2. `ipBlock` Is Not an FQDN Firewall

Never rely on manual `ipBlock` lists to assume safety when public services rotate IPs frequently. To restrict by **domain name / service identity**, consider egress proxies, private endpoints, cloud firewalls, API gateways, service meshes, or CNI extensions with explicit DNS caching, TTL, and source-identity semantics.

Allowing a CDN's public IP at L3/L4 does not prove the app sent data to **the right hostname and TLS peer**. HTTPS clients still require certificate/hostname validation and application authorization.

## 15. `ports`, Named Ports, and `protocol`

### 15.1. `port` Is the Destination Port

Ingress example:

~~~yaml
ports:
  - protocol: TCP
    port: 8080
~~~

This allows traffic to **port 8080 of the destination Pod** per rule conditions. In Egress, `port` likewise specifies the **connection destination port**, not the client's ephemeral source port.

If `protocol` is omitted, Kubernetes NetworkPolicy defaults to **TCP**; however, writing it explicitly makes production reviews clearer, especially alongside UDP DNS.

### 15.2. Named Ports

A Pod can declare a named container port:

~~~yaml
# Pod container spec excerpt, not a complete Pod manifest.
containers:
  - name: orders-api
    image: registry.example.test/orders/api:demo
    ports:
      - name: http-api
        containerPort: 8080
        protocol: TCP
~~~

An Ingress NetworkPolicy can reference it:

~~~yaml
ports:
  - protocol: TCP
    port: http-api
~~~

Named ports resolve against the **destination Pod's port name** per NetworkPolicy semantics and CNI support. Never mistake a named port for a Service port name or an HTTP route. For Egress named ports, verify plugin support and target-Pod resolution, especially when traffic does not go to a standard Pod.

### 15.3. Port Ranges and SCTP

Some NetworkPolicy implementations support `endPort` for numeric port ranges and SCTP where infrastructure, runtime, and CNI support it. Never assume all plugins enforce a field simply because the Kubernetes API accepts it.

If an application legitimately uses dynamic port ranges (e.g., certain multimedia protocols), design with a supporting service/policy engine rather than reflexively opening `all ports`.

## 16. Selectors and Easy-to-Miss Logic Bugs

### 16.1. Label Matching Is Not Cryptographic Identity

Selectors rely on **labels on Kubernetes API objects**. If a developer can create a Pod labeled `app=web` in namespace `edge`, the new Pod can **match the rule allowing `web → orders-api`** unless admission or other policies restrict Pod creation and labeling.

Therefore:

- Restrict **RBAC `create`/`update` on Pods/Deployments** and label modifications.
- Enforce label conventions, namespace ownership, and admission policies as needed.
- For sensitive services, pair labels with **mTLS/workload identity, IAM, and application authorization**.
- Never equate `app=trusted` with cryptographically proven service identity.

### 16.2. Empty Selectors Are Very Broad

| Expression | Typical Scope |
|---|---|
| `spec.podSelector: {}` | All Pods in the policy's namespace |
| Peer `podSelector: {}` without namespace selector | All Pods in **the same namespace** |
| Standalone peer `namespaceSelector: {}` | Pods in **all namespaces** |
| Peer with `namespaceSelector: {}` and `podSelector: {}` | All Pods in all namespaces |
| Peer `ipBlock: {cidr: 0.0.0.0/0}` | All IPv4 addresses matching IP rules, subject to CNI/NAT |
| `ingress: []` or `egress: []` | Zero allow rules in this policy for that direction |
| `ingress: - {}` or `egress: - {}` | One allow rule unrestricted by peer or port—**very broad** |

### 16.3. `matchExpressions` and Label Drift

Beyond `matchLabels`, selectors support `In`, `NotIn`, `Exists`, and `DoesNotExist` per label-selector semantics. These can be useful, provided you account for unlabeled Pods or labels altered by Helm, GitOps, or rollouts.

Because policies evaluate **Pod labels at enforcement time**, changing a label can move a Pod **into or out of the permitted set** without editing the NetworkPolicy itself. Monitor both selector edits **and** workload/namespace label changes.

## 17. NetworkPolicy, Service VIP, NAT, and Multi-Path

### 17.1. Do Service Connections Traverse Policy the Same Way as Pod IPs?

Applications usually call `orders-api.orders.svc.cluster.local`, connecting to the **Service ClusterIP** while the datapath forwards to a **Pod endpoint**.

~~~mermaid
flowchart LR
    WEB["Web Pod"] -->|"DNS query"| DNS["CoreDNS"]
    DNS -.->|"ClusterIP answer"| WEB
    WEB -->|"TCP to Service VIP"| SVC["Service ClusterIP / kube-proxy/eBPF"]
    SVC -->|"Select Pod endpoint"| API["orders-api Pod"]
    NP["NetworkPolicy engine"] -.->|"Enforced per datapath/CNI"| SVC
    NP -.->|"Enforced per datapath/CNI"| API
~~~

NetworkPolicy expresses selectors by Pod, yet **when policy is evaluated relative to Service DNAT/SNAT** varies across plugins, kube-proxy/eBPF modes, ingress/egress gateways, and topologies. Therefore:

1. Test connectivity via **Service DNS/ClusterIP**, not just direct Pod IP.
2. Observe the actual source/destination seen by the policy engine under NAT.
3. Never assume an `ipBlock` containing a public LoadBalancer IP behaves like a Pod IP.
4. When Service endpoints shift between Pods, selectors must track workload labels rather than hardcoding Pod IPs.

### 17.2. Internet Ingress via LoadBalancer / Ingress Controller

~~~text
Internet client
   -> Cloud Load Balancer / edge WAF
   -> Kubernetes Ingress/Gateway controller
   -> Service VIP
   -> Application Pod
~~~

The application Pod may see the source IP of the **Ingress Controller Pod**, node IP, or client IP behind NAT depending on configuration. An Ingress NetworkPolicy allowlisting only client public `ipBlock` ranges may **fail to match** as expected.

To protect applications behind proxies:

- Allow traffic only from **approved Ingress Controller Pods/namespaces** to the app port when topology permits.
- Protect the public edge with **cloud firewalls, WAF/rate limits, TLS, and HTTP routing policies**.
- Validate forwarded headers, user identity, and AuthN/AuthZ at the backend; never treat raw `X-Forwarded-For` as proof of identity.
- Test node-local, `hostNetwork`, and service routing paths in your cluster.

### 17.3. Pre-Existing Connections When NetworkPolicy Changes

NetworkPolicy is typically enforced by a datapath with **connection tracking**. When updating a policy, behavior for **already-established TCP connections** can depend on the plugin/implementation and flow state. Never point to a pre-existing open socket and claim a new rule had no effect.

During testing:

- Open **new connections** after the policy/controller converges.
- Record apply timestamps, policy versions, and flow evidence.
- Test long-lived gRPC, WebSocket, and database sessions per business requirements.
- For emergency access revocation, use session/identity termination alongside NetworkPolicy.

## 18. Scope Not Guaranteed by Standard NetworkPolicy

| Component / Flow | Limitation to Remember | Compensating Controls |
|---|---|---|
| `hostNetwork` Pod | May not follow standard Pod-networking policy semantics | Host firewall, CNI host policies if supported, Pod Security Admission |
| Host/node IP, kubelet, runtime socket | NetworkPolicy is not a general node firewall; node traffic gets special handling | Host ACLs, kubelet AuthN/AuthZ, Unix socket permissions |
| Kubernetes API server | Private/public endpoints may traverse separate control-plane paths | Cluster API access policy, IAM/RBAC, TLS, audit |
| etcd | Not automatically protected by Pod policy when running on host/control plane | Network segmentation and mTLS/client certs |
| DNS via NodeLocal DNSCache | Resolver may be a node-local endpoint rather than CoreDNS Pods directly | DNS-topology-specific controls/tests |
| Secondary CNI interfaces | Not all plugins enforce policy on every interface | Multus/CNI-specific network policies |
| Traffic using `ipBlock` across NAT | IP at enforcement point may differ from original IP | Route/NAT evidence, cloud firewalls |
| IPv6 | IPv4 policies do not block IPv6 paths automatically | Dual-stack policies and validation |
| HTTP path, header, JWT, tenant | NetworkPolicy operates only at network/transport layers | WAF, API gateway, mTLS, application AuthZ |
| SaaS egress by FQDN | Standard API does not match domain names | Egress proxy/gateway, service-specific policies |

**No policy named `default-deny-all` guarantees blocking all connections on a host or cluster.** Resource names are user-chosen; effective scope depends on selectors, `policyTypes`, other policies, and the CNI.

### 18.1. NetworkPolicy and Service Mesh

A service mesh can enforce mTLS and workload-identity authorization while routing traffic through sidecars or node dataplanes. NetworkPolicy can **restrict network paths among workloads, sidecars, and ingress gateways**, provided you:

- Inspect port interception, health probes, injected proxy labels, DNS, and egress gateway paths.
- Avoid assuming Pod-to-Pod direct routes match actual paths when sidecars or ambient dataplanes exist.
- Enforce service identity/AuthZ in the mesh or application to prevent tenant spoofing rather than relying solely on labels.
- Test sidecar/proxy bypasses or direct Pod IP paths where topology permits.

Mesh mTLS **does not replace NetworkPolicy** for non-mesh sources; NetworkPolicy **does not replace mTLS** when L7 peer authentication is required.

## 19. Threat Modeling: 22 Common Risks

| ID | Risk | Scenario | Control / Evidence |
|---|---|---|---|
| NP01 | **CNI does not enforce policy** | API creates NetworkPolicy cleanly yet traffic stays unrestricted | Verify CNI capabilities and negative tests |
| NP02 | **Confusing Ingress resource with ingress policy** | HTTP Ingress exists, leading team to assume Pods are segmented | Separate NetworkPolicy and data-path review |
| NP03 | **Default-deny covers Ingress only** | Outbound access to DB/Internet stays open | Declare `policyTypes` explicitly and run egress tests |
| NP04 | **Default-deny breaks DNS** | Pods fail to resolve Services post-rollout | Allow DNS to exact resolver and protocols |
| NP05 | **Empty rule `- {}` opens everything** | Empty rule added to fix connectivity bug | Diff/review for empty rules; reject broad exceptions |
| NP06 | **Two peer selectors split into OR** | Every Pod in `edge` namespace reaches API | Combine selectors in one list item for AND |
| NP07 | **Additive policy reopens traffic** | Another policy permits `0.0.0.0/0` / all ports | Inventory all selecting policies |
| NP08 | **Missing either egress or ingress** | Source egress allows, yet target ingress denies | Two-sided policy matrix |
| NP09 | **Label modified to match trusted role** | Tenant creates Pod `app=web` | RBAC/admission label ownership, workload identity |
| NP10 | **Wrong `ipBlock` due to NAT** | Service IP vs. Pod endpoint matches unexpectedly | Test Pod IP, ClusterIP, and packet paths |
| NP11 | **Wrong port/protocol** | Only TCP/53 allowed, UDP DNS fails | UDP/TCP DNS, port/protocol inventory |
| NP12 | **NodeLocal DNS differs from CoreDNS path** | CoreDNS Pod selector policy fails | NodeLocal DNS architecture review |
| NP13 | **`hostNetwork` bypass / coverage gap** | Pod/agent uses host network namespace | Host firewall, PSA, CNI-specific enforcement |
| NP14 | **Uncontrolled IPv6** | IPv4 denied while IPv6 route remains open | Dual-stack negative tests |
| NP15 | **LoadBalancer source IP differs** | Client `ipBlock` fails due to SNAT | Ingress controller policy, cloud LB review |
| NP16 | **Overly broad TCP/443 egress rule** | Workload exfiltrates to unintended host | Egress proxy/identity, scoped allowlist, and audit |
| NP17 | **Missing tenant API AuthZ** | Allowed network flow exposes another tenant's data | App/service AuthN/AuthZ, DB roles |
| NP18 | **Rule stops matching Pod directly** | Deployment changes labels, dropping Pod out of policy | Selector/label drift monitoring |
| NP19 | **NetworkPolicy update not converged** | Existing sessions continue or flows diverge | New-connection tests, convergence metrics |
| NP20 | **System namespace hit by default-deny** | CNI, DNS, or metrics stop functioning | Namespace ownership, canary, rollback |
| NP21 | **Incomplete network flow logs** | Unclear whether source or destination dropped flow | CNI flow verdicts + app/DNS/TLS evidence |
| NP22 | **Over-scoped cross-namespace selector** | `namespaceSelector: {}` selects whole cluster | Policy review, scoped labels, namespace permissions |

### 19.1. Do Not Equate a Failed Connection with a Working Policy

If a test from `web` to `DB` fails, the cause might be an unstarted DB, wrong Service selector, TLS error, or NetworkPolicy. A valid negative test requires a **positive control**: a healthy DB reachable from an authorized source, plus telemetry showing the **exact control** denied the unauthorized source.

### 19.2. Blast Radius by Flow

~~~mermaid
flowchart TD
    COMP["Compromised frontend"] --> CHOICE{"NetworkPolicy and identity controls"}
    CHOICE -->|"Overly broad Ingress/Egress"| WIDE["Can reach other APIs/DBs/services on network"]
    CHOICE -->|"Proper segmentation"| LIMITED["Only designed web → API:8080 path exists"]
    LIMITED --> AUTH["API enforces AuthN/AuthZ and tenant limits"]
    WIDE --> IR["Expands investigation / IR scope"]
    AUTH --> IR
~~~

NetworkPolicy shrinks **network path reachability**, yet if `frontend` is allowed to call the API, attackers can still abuse the API within **granted application permissions**. Network segmentation and authorization must work together.

## 20. Read-Only Observation Before Applying Policies

The commands below are strictly for **authorized cluster administration**. They read configs and state without modifying NetworkPolicies or creating Pods. If RBAC denies read access, that may itself be proper security policy in action.

### 20.1. Verify Cluster/Context

~~~bash
# Confirm context to avoid confusing production and lab clusters.
kubectl config current-context

# Read network policies and namespaces without editing.
kubectl get networkpolicies -A
kubectl get namespaces --show-labels

# Read Pod labels in illustrative namespaces.
kubectl get pods -n edge --show-labels
kubectl get pods -n orders --show-labels

# Inspect real DNS Pods, Services, and labels.
kubectl get pods -n kube-system --show-labels
kubectl get services -n kube-system
~~~

Never extract full kubeconfigs or Secrets to bypass read limits. Without `get networkpolicies` rights, request a review output from the cluster owner through process rather than escalating privileges.

### 20.2. Read Effective Policies by Namespace

~~~bash
# Read policies stored in the API server within authorized scope.
kubectl get networkpolicy -n edge -o yaml
kubectl get networkpolicy -n orders -o yaml

# Describe a specific policy (if it exists).
kubectl describe networkpolicy -n orders api-ingress-from-edge-web

# Check workload labels/ports to compare selectors.
kubectl get deployment -n orders --show-labels
kubectl get services -n orders -o wide
~~~

**Never conclude CNI enforcement solely from YAML or `kubectl describe`.** Test connectivity from selected sources and compare CNI flow logs with target Pod/service health.

### 20.3. Check Administrative Permissions

~~~bash
# Query current authorization without creating/modifying resources.
kubectl auth can-i get networkpolicies -n orders
kubectl auth can-i create networkpolicies -n orders
kubectl auth can-i patch deployments -n edge
kubectl auth can-i update namespaces
~~~

`create`/`patch` permissions determine who can alter labels or policies and thus widen network access. Do not audit only who can edit NetworkPolicies while forgetting who can **create/edit Pods carrying trusted labels**.

## 21. Controlled Lab Connectivity Testing

**Unlike the read-only commands in Section 20**, connectivity tests generate traffic to applications. Run them only against Pods/Services **in authorized lab environments**, without installing tools in production containers, creating privileged debug Pods, or opening out-of-policy endpoints.

### 21.1. Layered Test Procedure

1. Record **source namespace/Pod labels**, destination, policy version, and timestamp.
2. Verify DNS resolution and target Service IP/port.
3. Open **a new connection** from an authorized source to an allowed destination/port.
4. Test from an unauthorized source to the same destination/port; observe datapath reject/timeout and flow verdict.
5. Test an unapproved port from an authorized source; e.g., `web` to `API/5432` must deny.
6. Test the same flow across **Service DNS**, ClusterIP, and Pod IP where appropriate to catch NAT/path gaps.
7. Verify TLS/HTTP/API authorization once network connectivity succeeds.
8. Repeat after Pod IP changes/rollouts or with dual-stack/secondary CNIs.

### 21.2. Example Connectivity Commands Using Existing Lab Utilities

If the lab `web` Pod already contains a diagnostic utility and the cluster owner permits it:

~~~bash
# Observational connectivity checks; do not write API data.
# Run only if matching Pod and tool already exist in the lab.
kubectl exec -n edge deploy/web -- \
  sh -c 'nc -z -w 3 orders-api.orders.svc.cluster.local 8080'

# Direct connection to DB from web should be blocked per target policy.
kubectl exec -n edge deploy/web -- \
  sh -c 'nc -z -w 3 orders-db.orders.svc.cluster.local 5432'
~~~

`nc` may be absent from images, `kubectl exec` may be blocked by RBAC, and probing **does not explain why a connection succeeded or failed**. Never grant `pods/exec` or ship debug shells in production images just for an example. Use approved test workloads, CNI connectivity diagnostics, or platform observability tools instead.

**Never cite HTTP 401/403 as proof of NetworkPolicy denial.** An HTTP response proves traffic traversed at least part of TCP/TLS to reach the app/gateway; API rejections reflect **AuthN/AuthZ**, not network isolation.

## 22. Positive and Negative Test Matrix

Assume the three-tier example in Sections 10–13 is deployed **with live Pods and Services**:

| ID | Source → Destination | Expected | Evidence |
|---|---|---|---|
| P01 | `edge/web → orders/orders-api:8080/TCP` | ALLOW via both egress and ingress | Flow verdict, request/API result |
| P02 | `orders/orders-api → orders/orders-db:5432/TCP` | ALLOW per network policy | Flow + DB listener/handshake |
| P03 | `edge/web → DNS resolver:53/UDP` | ALLOW to exact resolver | DNS answer, CNI flow |
| P04 | `edge/web → DNS resolver:53/TCP` where needed | ALLOW to exact resolver | DNS TCP test, flow |
| N01 | `edge/web → orders/orders-db:5432` | DENY per segmentation | CNI denial + DB healthy control |
| N02 | Pod `app=unknown` in `edge` → API/8080 | DENY for missing source selector | Pod labels and flow verdict |
| N03 | Pod `web` in another namespace → API/8080 | DENY unless another policy allows | Namespace selector + flow |
| N04 | `edge/web → orders-api:9090/TCP` | DENY when port not allowed | Port-specific test |
| N05 | `orders/orders-api → Internet:443` | DENY unless egress approved | Egress logs, source evidence |
| N06 | Pod in `guest` namespace → `orders-db/5432` | DENY DB ingress per policy | DB control + flow verdict |
| P05 | `orders-api` allowed to DB with wrong DB credentials | Network ALLOWs, **DB auth DENYs** | DB audit and connectivity |
| N07 | Rule `from` splits two selectors into OR in lab | Review/test proves widened sources | Policy diff, cross-namespace tests |
| N08 | Add broad allow policy in lab | Detects union expanding access | Enumerate selecting policies, flow |
| N09 | Workload changes label outside selectors | Loses intended allowance | Label change and rule-selection evidence |
| P06 | Service ClusterIP → Pod endpoints | Path matches policy and routing | Service/endpoint/flow observation |
| N10 | IPv6 path in dual-stack | No out-of-policy bypass | IPv6-specific route/flow test |
| N11 | NodeLocal DNSCache path | DNS allowed **only** per real topology | DNS topology verification |
| N12 | `hostNetwork` workload to node control services | Protected by host-level controls | Host firewall/identity evidence |
| P07 | CNI datapath converges post-rollout | New connections follow new policy version | Change time + new-connection probes |
| N13 | TCP connection opened prior to policy edit | Do not draw conclusions from old session | Separate old/new connections |
| N14 | Accidental broad `0.0.0.0/0` egress | Caught and fixed in review | Manifest diff and egress audit |
| N15 | User lacking policy/label edit rights | Cannot alter NetworkPolicy or trusted Pod labels | RBAC/admission result |
| P08 | Approved application traffic after lab rollback | Restores expected SLO and allowances | Config version/metrics |
| N16 | Egress DNS to out-of-allowlist resolver | DENY where policy and network enforce | Resolver identity/flow verdict |
| N17 | HTTP API Tenant A calls Tenant B over allowed network flow | Rejected by **application** | API AuthZ/tenant logs |

### 22.1. Defining Outcomes Accurately

- **NetworkPolicy ALLOW:** packet flow matches policy; may still be rejected by firewalls, TLS, services, or the app.
- **NetworkPolicy DENY:** datapath/policy engine evidence shows the active policy version blocked the exact source/destination/protocol.
- **A negative test without a positive control** is weak evidence; prove the target is healthy and an authorized source succeeds.
- **A Pod resolving DNS** does not prove all egress is controlled.
- **A rule-free policy** does not prove traffic is denied if Pods are unselected or another policy opens the flow.

## 23. Ordered Troubleshooting for Ingress/Egress

| Symptom | Hypothesis | Verification |
|---|---|---|
| All Pods in namespace lose DNS | Default-deny Egress lacks real resolver allow | DNS topology, UDP/TCP 53, resolver/flow logs |
| `web` fails to reach API via Service, succeeds via Pod IP | Service VIP/DNAT, CNI datapath, or kube-proxy rule | Service/EndpointSlice, Pod-IP path, flow observation |
| `web` to API blocked despite ingress allow | `web` egress missing allow or wrong source labels/namespace | Two-sided policies + selectors |
| Database receives connections from unknown Pod | Another policy allows, Pod label spoof, or host path | Selecting policies, labels, RBAC, host firewalls |
| API/8080 open to all namespaces | Standalone `namespaceSelector` caused OR, or `{}` selector | YAML list nesting and match scope |
| Rule matches source yet port fails | Named port/protocol/port mismatch | Pod container ports and CNI support |
| UDP DNS fails, TCP DNS works | Missing UDP/53 or alternate resolver path | UDP/TCP-specific logs |
| Policy exists yet traffic unaffected | CNI unsupported or policy engine not converged | CNI config/metrics, new flow tests |
| IPv6 bypasses only | IPv6 policy coverage or datapath differs | Dual-stack DNS/route/flow |
| Pod restart restores connectivity | Connection tracking, cached route, or policy convergence | Old/new sessions, endpoint state |
| Unexpected block from LoadBalancer | SNAT source IP / Ingress Controller identity differs | LB/Ingress logs, observed Pod source |
| Breaks after adding service mesh sidecar | Port redirection, sidecar labels, egress gateway path | Mesh proxy, CNI flows, ports |
| Access returns HTTP 403 | WAF/API/RBAC/tenant AuthZ, not necessarily NetworkPolicy | Response source/trace, auth logs |
| Node/etcd still reachable after default-deny | Host/network boundary outside policy scope | Host firewalls, control-plane reachability |

### 23.1. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Cannot connect to service"] --> B{"Does DNS return the right address?"}
    B -->|"No"| DNS["DNS resolver path, egress UDP/TCP 53, Service DNS"]
    B -->|"Yes"| C{"Is source egress-isolated?"}
    C -->|"Yes"| E["Read all egress policies selecting source Pod"]
    C -->|"No"| D{"Is destination ingress-isolated?"}
    E --> D
    D -->|"Yes"| I["Read all ingress policies selecting destination Pod"]
    D -->|"No"| N["Check routes, Service, CNI, firewalls"]
    I --> N
    N --> T{"Does TCP/TLS reach target?"}
    T -->|"No"| FLOW["CNI flow verdict, NAT, node/host path, health"]
    T -->|"Yes"| AUTH["Application, IAM/AuthZ, certs, and data service"]
    DNS --> FIX["Apply smallest fix, re-test"]
    FLOW --> FIX
    AUTH --> FIX
~~~

Avoid "fixing" issues by adding `egress: - {}` or `ingress: - {}`. Those rules can disable segmentation even though the app stops erroring.

## 24. Monitoring and Detecting Policy Drift

### 24.1. Data Sets to Track

| Source | Data | Why |
|---|---|---|
| Kubernetes audit | Create/update/delete of NetworkPolicies, Pods, namespaces, labels | Tracks control-plane changes |
| CNI flow observability | Source/destination identities, ports, protocols, policy verdicts | Verifies enforcement and spots unexpected flows |
| Kubernetes resources | Pod labels, Namespace labels, Services, EndpointSlices | Explains selector and route matching |
| Application logs | AuthN/AuthZ decisions, request IDs, statuses/errors | Separates policy denials from app denials |
| DNS metrics/logs | Resolver, qname, responses, failure rates | Diagnoses blocked DNS egress |
| Cloud/host firewalls | Allow/deny across VPC/VNet/host | Tracks layers outside NetworkPolicy |
| CI/GitOps/IaC | Policy versions, PR approvers, rollout state | Drift and rollback tracking |
| Service mesh/WAF | TLS peers, mTLS identities, HTTP policies/traces | L7 security independent of NetworkPolicy |

Flow telemetry can reveal internal workload names, IPs, namespaces, and app topology. Enforce **least-privilege access, masking/redaction, retention, and privacy reviews**. Never capture raw tokens, HTTP bodies, or Secret values merely to observe a TCP/8080 flow.

### 24.2. High-Value Alerts

- Appearance of `namespaceSelector: {}`, `podSelector: {}` in peers, or `ingress/egress: - {}` in sensitive namespaces without an exemption.
- New policy allowing `0.0.0.0/0` or `::/0` added to a default-deny-egress workload.
- Pod/namespace label change causing a workload to start matching a trusted rule.
- Policy deleted or `policyTypes` altered outside a change ticket.
- Spike in flow denials post-rollout, or allowed flows to networks absent from the dependency inventory.
- DNS failures, probe failures, and app SLO shifts coinciding with policy updates.
- Unhealthy CNI / agent restarts on nodes signaling potential enforcement anomalies.

**Do not automatically treat every denied flow as an incident:** default deny routinely blocks discovery probes, telemetry, or retries to unapproved targets. Correlate ownership, baselines, and business impact.

## 25. Safe NetworkPolicy Deployment Workflow

### Step 1 — Inventory Flows Before Blocking

Diagram data flows across frontend, API, database, DNS, metrics, identity, cloud APIs, external SaaS, ingress controllers, and service meshes. Record **source labels/namespace, destination labels/namespace/IP, port, protocol, direction, and owner**.

### Step 2 — Check CNI and Exceptions

Verify CNI enforcement of ingress/egress, IPv6, named ports, NodeLocal DNSCache traffic, Service/LoadBalancer NAT, `hostNetwork`, and secondary CNIs. If security requirements exceed standard NetworkPolicy capabilities, add compensating layers rather than deploying unenforceable policies.

### Step 3 — Separate Namespace and Workload Trust Boundaries

Classify tenants, apps, monitoring, management, CI, and system workloads. Control **who can create Pods / edit labels** so untrusted users cannot self-assign trusted labels. Configure RBAC and admission alongside NetworkPolicy.

### Step 4 — Design Default Deny and Allow Rules

Author baselines for each namespace to isolate. Separate Ingress and Egress explicitly; use stable labels, proper AND selectors within a peer, specific ports/protocols, and topology-matched DNS policies.

### Step 5 — Test in Lab or Canary

Evaluate positive/negative tests and live flows, covering both **Service VIP** and **Pod IP** as needed, dual-stack, DNS, ingress controllers, mTLS, and DB AuthZ. Require a positive control for every deny.

### Step 6 — Roll Out in Waves and Measure

Apply to low-risk namespaces first, then expand by workload tier. Watch CNI policy sync, flows, DNS errors, application p95 latency, HTTP 5xx, and critical background jobs.

### Step 7 — Controlled Recovery

Keep pre-change manifest versions, owners/approvers, and rollback paths ready. When restoring availability, **avoid reflexively deleting default-deny** and forgetting to re-enable it; prefer a minimal scoped allow rule or reviewed rollback while monitoring blast radius.

### Step 8 — Periodic Review

Re-evaluate policies whenever adding services or namespaces, or changing CNI versions, cloud ingress, meshes, DNS caches, IPv6, API backends, or labels. Expire temporary allowances and reconcile IaC against live policies.

## 26. Scenario Exercise: Policy Exists Yet Frontend Still Reaches Database

**Hypothetical scenario:** a lab environment runs the three Pods from Section 10. The platform team applied `default-deny-both` in namespace `orders`, then created an Ingress policy for the database:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-ingress-review
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

An engineer believes this means "only `orders-api` in namespace `edge` can call the database." In reality, `orders-api` runs in namespace `orders`, while `edge` contains multiple frontend Pods and test workers.

### 26.1. Questions

1. Are the two `from` items in the example **AND or OR**?
2. Under this structure, **which sources** match the DB rule?
3. If `frontend` in `edge` calls the DB successfully, can you immediately conclude `default-deny-both` is broken?
4. Rewrite an ingress policy allowing only **Pod `app=orders-api` in namespace `orders`** to reach DB/5432.
5. If `frontend` in `edge` is simultaneously **egress-isolated** without an allow to DB, will `web → DB` succeed?
6. If another policy already permits all namespaces to DB/5432, is fixing `db-ingress-review` alone enough to block unknown callers?
7. If the DB Pod accepts TCP yet receives invalid DB login credentials, which control must reject it?
8. Propose at least three negative tests and two positive tests with controls.

### 26.2. Guided Solution

- The two peers in `from` are **OR**. The rule permits **any Pod in namespace `edge`**, OR Pod `app=orders-api` **in namespace `orders`**, to TCP/5432.
- Default deny simply marks selected Pods **isolated**; **`db-ingress-review`'s ingress allow opened the port** to matching sources. Thus `edge` connecting reflects **valid semantics matching flawed security logic**, not a CNI bug.
- To allow only Orders API in the same `orders` namespace, use **one peer `podSelector.matchLabels.app: orders-api`** without `namespaceSelector`.
- If `frontend` is egress-isolated without an egress allow to DB, **the source side blocks it**; both sides must match when both are isolated.
- If another policy remains broadly open, allowances **add via union**, so that other policy must also be narrowed.
- The database still requires **authentication, schema/table privileges, TLS/identity**, and auditing independent of network allows.

Corrected ingress policy example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-ingress-only-from-orders-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

**Note:** the new example **replaces the flawed policy's logic only after change approval**; if the old `db-ingress-review` remains in place, it keeps adding its broad allowance. Never deploy a "new policy" expecting it to override an old one.

## 27. Checklist for NetworkPolicy Ingress Rules and Egress Rules

- [ ] Distinguished NetworkPolicy Ingress/Egress from HTTP Ingress / Gateway API routing.
- [ ] Confirmed CNI / network policy engine supports and enforces policies on the active datapath.
- [ ] Identified the exact namespace and which Pods `spec.podSelector` selects.
- [ ] Understood `Ingress`/`Egress` describe direction relative to selected Pods.
- [ ] Declared `policyTypes` explicitly rather than inferring from resource names.
- [ ] Distinguished `ingress: []` / `egress: []` (no allows) from `- {}` (very broad allow).
- [ ] Applied baseline default-deny per namespace requiring isolation, avoiding blind application to system namespaces.
- [ ] Understood policies **combine additively**, with no standard explicit deny/priority to override allowances.
- [ ] Evaluated each Pod A → Pod B flow on both **A's egress** and **B's ingress** when both sides are isolated.
- [ ] Accounted for return traffic, pre-existing TCP sessions, and CNI connection tracking.
- [ ] Placed `namespaceSelector` + `podSelector` inside **one peer item** when AND is intended.
- [ ] Avoided splitting two selectors into two `from`/`to` items causing unintended OR.
- [ ] Avoided `namespaceSelector: {}` or `ipBlock: 0.0.0.0/0` unless intentional and approved.
- [ ] Protected labels used for network reachability via RBAC/admission and ownership.
- [ ] Specified exact ports/protocols; verified DNS UDP/TCP 53 and named ports.
- [ ] Inventoried actual resolvers, CoreDNS Services/Pods, NodeLocal DNSCache, and private DNS paths.
- [ ] Tested Service ClusterIP, DNS resolution, NAT/SNAT, and Ingress Controller source identity.
- [ ] Avoided relying solely on dynamic CIDRs for cloud/SaaS egress without lifecycle management.
- [ ] Added compensating controls for IPv4/IPv6, secondary interfaces, `hostNetwork`, and node traffic.
- [ ] Never treated NetworkPolicy as a substitute for TLS, OAuth, mTLS, or tenant/resource authorization.
- [ ] Executed positive/negative tests against healthy Pods/Services with telemetry confirming denial.
- [ ] Logged source/destination, namespaces, Pod labels, flow verdicts, policy versions, and app events.
- [ ] Excluded Secrets, tokens, and sensitive bodies from logs used to verify TCP flows.
- [ ] Maintained canary rollouts, rollback procedures, change approvals, and allowance owners.
- [ ] Re-audited whenever CNI, DNS, service mesh, workload labels, cloud routes, or ingress topology change.

**Remember:** **NetworkPolicy Ingress governs traffic entering selected Pods; Egress governs traffic leaving them.** Communication permissions form through **additive allow rules** and may need to be satisfied **on both sides of a connection**. A secure design combines **properly scoped default-deny, accurate selectors, verified DNS and Service datapaths, real CNI enforcement, monitoring, and independent application authentication and authorization**.
