# Distinguishing Ingress vs. Egress Policies and How Pods Become Isolated

## Lesson objectives

A Kubernetes application may only need to accept requests from the frontend, be allowed to call a specific backend database, and query cluster DNS, while not being free to talk to every Pod or every Internet address. **NetworkPolicy** is the API that describes the **allowed** portion of network traffic to or from Pods based on declared conditions. However, to know whether a policy actually protects a workload, we must answer: *Which Pods are selected by the policy, does the policy apply to the ingress or egress direction, what traffic is allowed by the combined set of policies, and is the CNI enforcing it?*

The focus is on three distinctions:

- **Ingress:** traffic **entering the target Pod**; ingress policies can constrain the sending source and destination port of the Pod.
- **Egress:** traffic **leaving the source Pod**; egress policies can constrain the destination and destination port of the connection.
- **Isolation:** initially, a Pod is usually *non-isolated* in a given direction. When **at least one NetworkPolicy selects that Pod and applies to the corresponding direction**, the Pod becomes *isolated* in that direction: only traffic matching **at least one allow rule** in the applicable policies, plus network system exceptions, can pass through.

**There is no “deny beats allow” ordering in standard NetworkPolicy.** Baseline policies are a collection of additive *allow* rules; to block all ingress/egress, you must first select the Pod for the corresponding direction without **providing allow rules** for that direction.

After this lesson, you can:

1. Explain the difference between inbound and outbound when observing **the same connection**.
2. Predict when a Pod is ingress-isolated, egress-isolated, both, or non-isolated.
3. Accurately read policy-level `podSelector`, `policyTypes`, `ingress`, `egress`, `from`, `to`, and `ports`.
4. Explain the **additive allow** rule across multiple NetworkPolicies, **OR across rules/peers**, and **AND across conditions within the same peer**.
5. Distinguish target Pod selectors from peer selectors, along with the difference between `podSelector` and `namespaceSelector`.
6. Write default deny ingress, default deny egress, allow by namespace, allow by app, allow DNS, and allow to external CIDRs outside the cluster.
7. Understand the limits of `ipBlock`, Service VIP NATting, NodeLocal DNSCache, hostNetwork/Node traffic, and CNI-specific enforcement.
8. Organize a transparent lab: default `kind` may **lack NetworkPolicy enforcement**; treat blocked-traffic results as valid only when the cluster uses a supporting CNI.
9. Diagnose Service DNS errors, policy timeouts, wrong selectors, readiness, ports, kube-proxy/dataplane, and RBAC permissions.
10. Build a step-by-step NetworkPolicy rollout runbook using evidence to avoid locking applications out of DNS, databases, or observability.

**Module scope:** This lesson belongs to the *NetworkPolicy* chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module: mastering Kubernetes mechanisms from Pod, Deployment, and Service to networking, storage, scheduling, RBAC, and autoscaling, and operating according to **desired state and safety** principles. We only modify sample resources in a dedicated lab namespace and **do not test default deny in production** without an inventory and recovery plan.

## 1. Scenario: frontend → API → database

Consider the architecture:

```text
Namespace: shop

  frontend Pod ----HTTP 8080----> orders-api Pod ----TCP 5432----> database Pod
       |                                 |
       |                                 +---- DNS query ---> CoreDNS
       |
       +---- DNS query ---> CoreDNS

  debug/unknown Pod ---X---> orders-api Pod
```

Desired state:

1. `orders-api` only receives HTTP from trusted `frontend` Pods.
2. `orders-api` only calls `database` on port 5432 and necessary DNS.
3. A `debug` Pod in the same namespace cannot call the API.
4. The database only accepts connections from `orders-api`, not from `frontend`.

Problem: NetworkPolicy does not express relationships like “an application named frontend calls HTTP GET path /orders”; it inspects **labels/namespaces/IPs, protocol, and port**, and does not by default decrypt HTTP, verify JWTs, or authenticate users.

**Distinguishing the two sides of a connection:**

```mermaid
flowchart LR
    F["frontend Pod<br/>source"] -->|"Egress: TCP dst 8080"| N["Pod Network / Service dataplane"]
    N -->|"Ingress: TCP in 8080"| A["orders-api Pod<br/>destination"]
```

The exact same packet traveling from frontend to API is:

- **Egress** if we look at a policy selecting **frontend**.
- **Ingress** if we look at a policy selecting **orders-api**.

If both Pods are isolated by policies in their respective directions, **both the source's egress and the destination's ingress must allow** the connection. Allowing on only one side is not enough.

### 1.1. Example with both policies

| Egress from frontend | Ingress to orders-api | New traffic outcome |
|---|---|---|
| Allowed | Allowed | May pass if CNI/routing/app also work |
| Allowed | Blocked | Not allowed by NetworkPolicy |
| Blocked | Allowed | Not allowed by NetworkPolicy |
| Blocked | Blocked | Not allowed by NetworkPolicy |

The table applies to **traffic within the scope of enforced NetworkPolicy**. In practice, an application can still time out due to DNS, CNI, target port, readiness, Node firewall, or dependencies, even when NetworkPolicy allows it.

### 1.2. Why do many teams misconfigure this?

A team writes a policy:

```yaml
kind: NetworkPolicy
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
```

And then concludes “frontend can only call orders-api.” **Incorrect**: this policy **selects `orders-api` as the target Pod and restricts its ingress**. It **does not restrict `frontend`'s egress to other destinations**. To restrict `frontend` outbound traffic, you must have an **egress policy selecting `frontend`**, while also ensuring target Pods' ingress matches needs.

## 2. Prerequisite: the CNI must enforce NetworkPolicy

Kubernetes provides the `networking.k8s.io/v1` API to store NetworkPolicy, but the API server **does not filter packets itself**. The network layer/CNI or NetworkPolicy engine deployed in the cluster must actually receive and enforce those policies.

```mermaid
flowchart TB
    U["GitOps / kubectl apply"] --> API["Kubernetes API<br/>NetworkPolicy"]
    API --> ENG["CNI / NetworkPolicy controller<br/>watches and reconciles"]
    ENG --> DP["Dataplane on Node<br/>eBPF / netfilter / rules / agent"]
    S["Source Pod"] -->|"Packet"| DP
    DP -->|"Allow or drop per policy"| D["Destination Pod"]
```

**Without an enforcement engine:** the API server still accepts the manifest and `kubectl get networkpolicy` still returns results, yet traffic **is not blocked** as expected. A namespace named “restricted” or a default-deny manifest does not become an isolated network just by having labels/CRDs.

### 2.1. Appropriate CNI and plugin

Networking solutions such as Calico, Cilium, Antrea, or other plugins can support NetworkPolicy, but you must verify **the actual version, mode, and configuration**. Some CNIs only provide Pod-to-Pod connectivity; not every CNI configuration enforces Kubernetes NetworkPolicy.

In many **default kind** environments, the default network layer does not enforce NetworkPolicy the way this lesson requires. Therefore:

- Applying a policy on default `kind` may be **API-valid** without **creating isolation**.
- To genuinely test blocked packets, you need a lab cluster **prepared with a NetworkPolicy-capable CNI and enforcement enabled**.
- Do not install a second CNI on top of a shared cluster or disable the current CNI just to test.
- Hands-on practice later splits into two modes: **observing objects** on regular `kind` and **verifying enforcement** on a policy-capable lab cluster.

### 2.2. How to verify enforcement

A **safe empirical check inside a lab namespace**:

1. Use two lab Pods, one source and one destination; confirm TCP calls succeed with no policy.
2. Apply ingress default deny **selecting the destination Pod**.
3. Call the same IP/port again; on a cluster with standard enforcement, new connections must be rejected by the policy (usually manifesting as a timeout).
4. Apply an allow from the source Pod; calling again must succeed.
5. Inspect CNI health/metrics if needed rather than guessing solely from policy existence.

Because NetworkPolicy typically manifests as a **silent drop**, there is no HTTP 403 or ICMP reject by default. Timeouts can have multiple causes; what matters is **comparing before/after in a controlled environment** and cross-checking selectors/policies.

### 2.3. Kubernetes NetworkPolicy and advanced policies

Basic Kubernetes NetworkPolicy lacks priority `Deny` actions, rule ordering, CIDR DNS FQDNs, or built-in L7 HTTP path matching. Some CNIs have custom CRDs/policies supporting those features, but **do not project their semantics onto `networking.k8s.io/v1`**.

When protection is needed:

- Use standard NetworkPolicy for L3/L4 scope as needed.
- Use RBAC, admission, Pod Security, and restrictions on changing Pod/Namespace labels.
- For HTTP traffic, combine authn/authz, mTLS, Gateway/Ingress, service mesh, or appropriate app policies.
- Control Node/host network, cloud firewalls, and traffic outside NetworkPolicy scope.

**NetworkPolicy does not replace application authentication.**

## 3. When does a Pod become ingress- or egress-isolated?

By default, a Pod is usually **non-isolated** for both ingress and egress. That means if no NetworkPolicy selects the Pod for a given direction, NetworkPolicy **does not restrict** traffic in that direction. Note that other settings like CNI/firewalls/service routing can still block traffic.

### 3.1. Four basic states

| Ingress | Egress | Meaning at the NetworkPolicy layer |
|---|---|---|
| Non-isolated | Non-isolated | No policy selects the Pod for either direction |
| Isolated | Non-isolated | Inbound subject to allow rules; outbound unrestricted by policy for that Pod |
| Non-isolated | Isolated | Outbound subject to allow rules; inbound unrestricted by policy for that Pod |
| Isolated | Isolated | Both inbound and outbound must be allowed by policies |

**Being isolated does not mean “all traffic is blocked.”** If a policy selects a Pod for ingress and has a rule allowing all ingress, the Pod is still ingress-isolated in policy classification terms, even though allowed traffic is broad. Isolation describes the fact that traffic must pass through an **allow set**, not how many real connections are blocked.

### 3.2. Rules for selecting Pods by policyTypes

A Pod becomes **ingress-isolated** when at least one NetworkPolicy in **the Pod's namespace**:

- Has a `spec.podSelector` matching the Pod; and
- Applies to the `Ingress` direction (explicitly listed in `policyTypes` or defaulted by the API).

Similarly, **egress-isolated** when a policy selects the Pod and applies to `Egress`.

A policy in namespace A with `podSelector` cannot **directly select Pods in namespace B as the isolated targets**. It only selects Pods in the same namespace as the NetworkPolicy itself. Namespace selectors in **peer rules** only describe allowed communication peers; they do not change the namespace of the Pods selected by the policy.

### 3.3. Policy selects Pods, not by Service selector

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-deny-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
```

This is a policy **selecting Pods with label `app=orders-api` in namespace `shop`**, not selecting a Service named `orders-api`.

If a Deployment changes its template label to `app=orders-v2` while the policy still uses `orders-api`, the new Pods may **no longer be selected by the policy**, creating a segmentation gap. Therefore, the label contract must be managed alongside Deployment/GitOps.

### 3.4. No NetworkPolicy: is that Zero Trust?

**No.** To restrict internal networking by default, you must:

1. Verify the CNI actually enforces.
2. Apply default deny with the right scope.
3. Add necessary allow rules.
4. Verify applications and DNS/observability work.
5. Manage permissions to create/edit policies/labels so Pods cannot escape segmentation.

The cluster network may have other ACLs or firewalls, but segmentation should not be inferred from Pods being in different namespaces. **Namespaces are API management scopes**, not automatic default network deny boundaries.

## 4. Standard NetworkPolicy structure

Manifest:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Reading layer by layer:**

| Field | Meaning |
|---|---|
| `apiVersion: networking.k8s.io/v1` | Standard NetworkPolicy API |
| `metadata.namespace` | Namespace containing the policy and Pods that `spec.podSelector` can select |
| `spec.podSelector` | **Pods governed by the policy**; not a source peer when at the `spec` level |
| `spec.policyTypes` | Declared isolation/rule directions: Ingress, Egress |
| `spec.ingress[]` | Rules allowing **traffic into** the selected Pods |
| `spec.ingress[].from[]` | Allowed sources for the corresponding ingress rule |
| `spec.ingress[].ports[]` | Allowed destination protocols/ports on the receiving Pod |
| `spec.egress[]` | Rules allowing **traffic out** from the selected Pods |
| `spec.egress[].to[]` | Allowed destinations for the corresponding egress rule |
| `spec.egress[].ports[]` | Allowed destination protocols/ports when going out |

**Landmark:** within the same policy, `spec.podSelector` is the target scope; `podSelector` inside `ingress[].from` or `egress[].to` is the peer. Both places use the same field name, but their meanings differ.

### 4.1. Explicitly declaring policyTypes

Write clearly:

```yaml
policyTypes:
  - Ingress
  - Egress
```

If `policyTypes` is **omitted**, Kubernetes applies defaulting rules: **Ingress is included**, and **Egress is included when egress rules are declared in the API-inferred manner**. Because default behavior is easy to misread in GitOps or when adding/removing fields, **always explicitly declare the intended directions** in important policies.

For example, if you want *only default-deny egress* without this policy affecting ingress, use:

```yaml
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress: []
```

Do not rely on writing `egress: []` while forgetting `policyTypes` and hoping the API infers Egress; inferred rules may not match your intent. Explicit `policyTypes` makes code review clear.

### 4.2. Empty podSelector selects all Pods in the namespace

```yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

This is **default deny ingress** for all Pods governed by the policy in **the NetworkPolicy's namespace**, not cluster-wide default deny.

If you want to select only the API:

```yaml
podSelector:
  matchLabels:
    app: orders-api
```

**Do not confuse:** `podSelector: {}` at the policy level means *all Pods in the namespace*; omitting or leaving selector structures invalid against schema is validated by the API and should not rely on guesswork.

### 4.3. ingress: [] and ingress: [{}] are completely different

This is a critical trap:

```yaml
# No ingress allow rules:
ingress: []
```

If the policy selects Pods and has `policyTypes: [Ingress]`, the result is **deny ingress** under NetworkPolicy semantics.

Whereas:

```yaml
# An empty rule: allows ingress from any peer, on any port/protocol
ingress:
  - {}
```

Here, the rule imposes no restrictions on `from` or `ports`, so it **allows all ingress within NetworkPolicy scope**. Two empty braces have completely different meanings.

Similarly for egress:

```yaml
egress: []        # no allow rules: deny egress
```

versus:

```yaml
egress:
  - {}             # an unrestricted allow rule: allow all egress
```

Do not turn `ingress: []` into `ingress: - {}` during templating/formatting without understanding the impact: you just switched from **deny all** to **allow all** for that direction.

### 4.4. Unrestricted from/to and unrestricted ports

Example of ingress restricting only port:

```yaml
ingress:
  - ports:
      - protocol: TCP
        port: 8080
```

When `from` **is omitted**, the rule allows all sources within the IP/Pod semantics supported by NetworkPolicy **on TCP destination port 8080**.

If only sources are declared:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
```

then the source must match, while **port/protocol is not restricted by this rule**.

For egress, omitting `to` means unrestricted destinations, and omitting `ports` means unrestricted ports/protocols for that rule. You must read all four fields to tell whether the network was accidentally opened wide.

### 4.5. NetworkPolicy has no deny priority in the core API

You cannot declare rules like:

```yaml
# INVALID SYNTAX FOR STANDARD KUBERNETES NETWORKPOLICY:
action: Deny
priority: 100
```

This is just an example of **invalid syntax** in standard NetworkPolicy. Fields like action/priority may belong to a CNI's custom API, but do not add them to `networking.k8s.io/v1` expecting the API server to understand them.

If two NetworkPolicies both select a Pod, one “deny ingress” with an empty list and the other with an allow ingress, **the allow in the second policy still takes effect**. There is no rule where the first policy denies with higher priority.

## 5. How to interpret Ingress

Ingress policies select Pods **receiving** traffic. Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Effect on `app=orders-api` Pods in namespace `shop`:**

- TCP connections **to destination port 8080** from `app=frontend` Pods in namespace `shop` are allowed by this rule.
- TCP to 8080 from `app=unknown` Pods in the same namespace **are not allowed by the rule**.
- TCP to port 9090 from frontend **is not allowed by the rule**.
- Egress of `orders-api` **is not restricted by this policy**, unless another policy selects `orders-api` for Egress.
- Egress of `frontend` **is not restricted by this policy**, unless another policy selects `frontend` for Egress.

You must evaluate the **sum of all policies selecting a Pod** before concluding traffic is definitely blocked. Another policy might allow a source/port not listed here.

### 5.1. Ingress refers to the target object, not traffic from the Internet

Naming the field `ingress` in NetworkPolicy makes it easy to confuse with the Kubernetes `Ingress` resource.

| Concept | Meaning |
|---|---|
| `NetworkPolicy.ingress` | Traffic going **into Pods selected by the policy**, whether the source is another Pod, a Node, or an external client |
| `kind: Ingress` | Object declaring HTTP/HTTPS routing by host/path, requiring an Ingress controller |
| Ingress controller Pod | Actual proxy/gateway; it can itself be selected by NetworkPolicy and must be allowed appropriate connections |

Ingress NetworkPolicy does not apply only to traffic coming from the Internet. A **Pod A → Pod B** request is also ingress for B.

### 5.2. Accessing a backend via Service does not change the policy target

For example, a client calls:

```text
http://orders-api.shop.svc.cluster.local:80
```

The Service has `port: 80` and `targetPort: 8080` to the Pod. Ingress NetworkPolicy usually needs to account for **the backend Pod's destination port** (e.g., TCP 8080), not just port 80 on the Service VIP. However, **NAT timing and how the dataplane/CNI enforces policy may vary**; verify on your cluster.

On a CNI supporting standard NetworkPolicy, allowing backend ingress on TCP 8080 is the common way to describe an application Pod listening on 8080. Do not hardcode the assumption that a rule applies before/after DNAT identically across every plugin when troubleshooting a Service.

### 5.3. Ingress does not open an application port by itself

Allowing TCP 8080 in NetworkPolicy does not make a process inside the container listen on that port. If the backend only binds to `127.0.0.1:8080` inside the Pod's network namespace, other Pods cannot connect over the Pod IP.

Similarly, a `Ready` Pod does not mean the application satisfies every business request. When traffic fails, separate policy, endpoint/port, DNS, service dataplane, and application issues.

## 6. How to interpret Egress

Egress policies select Pods **sending** traffic. Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-only-to-db
  namespace: shop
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
```

Effect:

- Selects API Pods labeled `app=orders-api` in namespace `shop` as **egress-isolated sources**.
- Allows them to initiate TCP connections to port 5432 of `app=orders-db` Pods **in the same namespace**.
- No other rules in this policy allow egress to the Internet, external services, or CoreDNS.
- **Ingress of API is not restricted by this policy**, unless another policy selects API for ingress.
- **Ingress of the database must still allow API** if the database is ingress-isolated.

### 6.1. Egress default deny can break DNS

When a Pod is egress-isolated, DNS queries to CoreDNS/NodeLocal DNS **are also outbound traffic**. If you only allow database TCP 5432 without allowing DNS, calls to `orders-db.shop.svc` may fail at name resolution. If calling the Pod IP directly works, that is evidence pointing toward checking DNS egress rather than continuing to tweak the Service selector.

**Do not work around this with an `egress: - {}` rule** in production, because it opens all egress and defeats outbound restrictions.

### 6.2. Egress does not mean the Pod cannot receive requests

A frontend with egress deny-all that is not ingress-isolated can still receive incoming connections from other clients per network conditions, though it cannot initiate policy-blocked outbound connections itself. With normal stateful connection tracking, **return packets of an allowed ingress connection** do not always need a corresponding egress rule; rely on the CNI's NetworkPolicy semantics rather than treating TCP replies as independent new outbound connections.

The necessary condition for a **new connection from A to B** is that both **A's egress policy** and **B's ingress policy** allow it, if those directions are isolated.

### 6.3. Egress to external services

The basic API allows specifying `ipBlock.cidr`/`except` for certain destination IPs, e.g.:

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
    ports:
      - protocol: TCP
        port: 443
```

**`203.0.113.0/24` is reserved for documentation**; this example does not open access to any real SaaS. CIDR can be used to restrict an IP range managed by the organization, but for SaaS with dynamic IPs/CDNs, maintaining a static allowlist is error-prone. Standard NetworkPolicy **has no field for FQDN domains**; domain-based egress policy features, if available, are custom extensions of a CNI/gateway.

### 6.4. “Only allowed to call database” still requires checking the destination side

An API Pod having egress allow to a database does not prove the database will **accept** the connection: the database may have an ingress deny policy, firewall, TLS/auth requirement, NotReady status, or broken network route.

Do not skip the **principle of least privilege** at the application layer; NetworkPolicy only limits network paths and does not replace password rotation or database RBAC.

## 7. Peer selectors: podSelector, namespaceSelector, and ipBlock

Inside `ingress[].from[]` and `egress[].to[]`, each **NetworkPolicyPeer** can specify:

- `podSelector`: Pods by labels.
- `namespaceSelector`: Namespaces by labels.
- `ipBlock`: IP address ranges by CIDR/except.

**Peer selectors are not how you declare which objects are governed by the policy.** Isolated objects are always the Pods matching the policy-level `spec.podSelector`.

### 7.1. podSelector in a peer only selects Pods in the same namespace if namespaceSelector is absent

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
```

If the NetworkPolicy is in namespace `shop`, the peer above represents **Pods with `app=frontend` in namespace `shop`**. It does not automatically find Pods labeled `frontend` in namespace `production-frontend`.

### 7.2. namespaceSelector alone selects all Pods in matching namespaces

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: storefront
```

The rule allows traffic from Pods in **any namespace with label `access-group=storefront`**, without restricting Pod labels inside those namespaces. If a namespace contains both debugging tools and frontend, both may be allowed by this rule.

A policy with `namespaceSelector: {}` in a peer can **select all namespaces**, making it very broad. Do not confuse it with spec-level `podSelector: {}` which only selects all Pods **in the policy's namespace**.

### 7.3. podSelector + namespaceSelector in **the same peer** means AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: storefront
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Read as:

```text
Source is in a namespace with access-group=storefront
AND
Source is a Pod with app=frontend in that namespace
AND
Connection uses TCP and destination port 8080
```

This is the right design when you want to combine **namespace scope and Pod identity by label**. However, labels are only trustworthy if label-modification permissions are controlled.

### 7.4. Two separate `from` items means OR

Compare with:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: storefront
      - podSelector:
          matchLabels:
            app: frontend
```

These are **two different peers**:

```text
(All Pods in namespace access-group=storefront)
OR
(Pod app=frontend in the namespace containing NetworkPolicy)
```

Not `namespaceSelector AND podSelector`. With the same indentation, the placement of `-` in YAML determines the logical operator. This is a very common mistake that widens access.

### 7.5. Distinguishing four selector structures

| Structure | Peers that can be selected |
|---|---|
| `from: [{podSelector: {matchLabels: {app: frontend}}}]` | `frontend` Pods **in the policy's namespace** |
| `from: [{namespaceSelector: {matchLabels: {team: web}}}]` | All Pods in `team=web` namespaces |
| One item containing both namespaceSelector and podSelector | Only Pods with matching label **in namespaces with matching label** |
| Two separate items, one namespaceSelector and one podSelector | **Union (OR)** of the two groups above |

For egress, the rules are identical except the peer is the connection **destination**. Restricting the peer's namespace does not alter the source Pod selector.

### 7.6. Standard namespace label kubernetes.io/metadata.name

In modern Kubernetes versions, Namespaces typically have the label:

```yaml
metadata:
  labels:
    kubernetes.io/metadata.name: team-frontend
```

You can use:

```yaml
namespaceSelector:
  matchLabels:
    kubernetes.io/metadata.name: team-frontend
```

to select a namespace by name if the cluster guarantees the standard label. However, verify **actual labels, version, and admission rules** on the cluster. Legacy systems or custom configurations may differ; security policies should not rely on arbitrarily self-applied labels.

**How namespace labels are controlled is part of the security model.** A principal allowed to edit namespace labels used as trust markers can alter who is permitted to connect.

### 7.7. ipBlock: allowing address ranges

```yaml
ingress:
  - from:
      - ipBlock:
          cidr: 198.51.100.0/24
          except:
            - 198.51.100.128/25
    ports:
      - protocol: TCP
        port: 443
```

These are CIDRs reserved for documentation and do not represent a real network. Meaning at the rule layer: allow source IPs belonging to `198.51.100.0/24` **except** `198.51.100.128/25`, on TCP destination port 443 when other conditions are satisfied.

**Key points:**

- `except` must be a valid subrange of `cidr` per validation.
- `ipBlock` is for IP addresses, typically suited to express sources/destinations **outside the cluster**, not Pod identities whose IPs get replaced by controllers.
- Pod and Service IPs can change; to select Pods by labels, use `podSelector`/`namespaceSelector`.
- NAT before/after NetworkPolicy enforcement can make the IP seen by the plugin differ from the client IP or Service VIP.
- With dual-stack, check IPv4/IPv6 ranges and the actual CNI implementation.

Do not use `ipBlock: 0.0.0.0/0` and claim all Internet egress is safe. That opens a very broad IPv4 scope and may allow many unexpected destination paths depending on implementation; review the combined policies and other network layers.

### 7.8. Do not use CIDR to “select a Service by name”

A ClusterIP Service is typically a VIP NATted by the dataplane to Pod IPs. Standard NetworkPolicy **has no `serviceSelector`**. Writing an `ipBlock` pointing to a ClusterIP to “only allow calling Service X” **is not portable**: depending on NAT and enforcement order, the policy might see the **Service VIP or the Pod IP**.

For internal backend Pods, prefer peers by **labels/namespace**. For external services with static IPs and full network verification, `ipBlock` may fit. If egress by dynamic FQDN/SaaS API is needed, consider an organization-supported CNI/gateway solution rather than trying to deduce it from standard NetworkPolicy.

## 8. OR, AND, and the additive mechanism across multiple policies

### 8.1. Logical rules to remember

In standard NetworkPolicy:

- **Policy-level podSelector:** determines the set of governed Pods.
- **Ingress rules:** if **at least one ingress rule** matches, ingress is allowed under the applicable policy set.
- **Egress rules:** same for egress.
- **`from`/`to` peers in one rule:** different items are **OR**.
- **`namespaceSelector` and `podSelector` in the same peer:** **AND**.
- **`ports` entries in one rule:** different items are **OR**.
- **A rule with peers and ports:** must match **peer AND port/protocol**.
- **Multiple policies selecting the same Pod for the same direction:** allow rules are **unioned**.

### 8.2. Union diagram

```mermaid
flowchart TD
    P["Pod app=api"] --> A["NetworkPolicy A<br/>allow frontend TCP 8080"]
    P --> B["NetworkPolicy B<br/>allow monitoring TCP 9090"]
    P --> C["NetworkPolicy C<br/>ingress: []"]
    A --> U["Allowed ingress set:<br/>A OR B OR C"]
    B --> U
    C --> U
    U --> R["frontend:8080 and monitoring:9090<br/>remain allowed per conditions"]
```

Policy C **does not negate** the allows granted by policies A/B. If you want to block monitoring TCP 9090, you must **edit/delete policy B's allow** or use a priority-deny feature of a dedicated solution with clear design; do not add an `ingress: []` policy expecting it to override.

### 8.3. Union table with multiple policies

Suppose two policies select the API Pod:

```text
Policy A: ingress for app=frontend TCP 8080
Policy B: ingress for app=monitoring TCP 9090
```

| Client | Destination port | Allowed by policy A? | Allowed by policy B? | Resulting allow set |
|---|---:|---|---|---|
| frontend | 8080 | Yes | No | Yes |
| frontend | 9090 | No | No | No |
| monitoring | 9090 | No | Yes | Yes |
| monitoring | 8080 | No | No | No |
| unknown | 8080 | No | No | No |

Actual outcomes also depend on source-side policies when the source is egress-isolated and on other network layers. **There is no precedence of A over B by name, creation time, or YAML file order.**

### 8.4. One rule from multiple sources to the same port

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
      - podSelector:
          matchLabels:
            app: monitoring
    ports:
      - protocol: TCP
        port: 8080
```

This rule allows **frontend OR monitoring** to **TCP 8080**. If you want frontend on 8080 but monitoring only on 9090, you must split into **two ingress rules**:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
  - from:
      - podSelector:
          matchLabels:
            app: monitoring
    ports:
      - protocol: TCP
        port: 9090
```

A common mistake is grouping multiple peers and multiple ports into **one rule**, unintentionally creating a **Cartesian product**: every peer is allowed on every port. Think of each rule as a pair **(peer set, port set)** and review each pair.

### 8.5. Order-independent semantics

Standard Kubernetes NetworkPolicy has no “first match wins.” Renaming policies, changing their order in a YAML file, or creating a “deny” policy last **cannot undo** an existing allow.

Therefore, to move from allow-all to least-privilege, you must **inventory all policies selecting the Pod**, not just check the newest policy.

## 9. Ports, protocols, and return connections

### 9.1. Common port fields

```yaml
ports:
  - protocol: TCP
    port: 8080
  - protocol: UDP
    port: 53
```

`port` can be a number or a port name where supported by the API and CNI. Protocols are usually TCP/UDP; SCTP is present in the API when supported by the cluster/platform.

**Port in ingress/egress rules is the destination port** of the connection under NetworkPolicy semantics, not the random (ephemeral) source port used by the client. Do not whitelist `sourcePort: 50000` — standard NetworkPolicy has no `sourcePort` field.

### 9.2. Named ports

If the target Pod declares:

```yaml
spec:
  containers:
    - name: web
      image: example.invalid/web:1.0
      ports:
        - name: http
          containerPort: 8080
```

you can use in ingress NetworkPolicy:

```yaml
ports:
  - protocol: TCP
    port: http
```

This references the **named port defined on the matching Pod**, rather than automatically querying a port name in a Service. For egress named ports, syntax/name resolution requires the destination Pod to be properly understood; for external IP destinations without Pod named ports, do not assume it behaves like a fixed port number.

When diagnosing, compare:

```text
Service.port      = 80
Service.targetPort= http
Pod named port    = http:8080
NetworkPolicy     = TCP 8080 or TCP named port http
```

**Do not equate Service port 80 with Pod destination port 8080** on the post-DNAT path; verify the actual CNI if NAT or service-specific behavior is involved.

### 9.3. endPort

Modern NetworkPolicy APIs can declare:

```yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
```

This means a range of destination TCP ports from 8000 to 8010 under the rule's conditions. `endPort` requires numeric `port` and `endPort` not less than `port`; **actual enforcement support must be verified on the CNI/plugin and cluster version**.

Do not use unnecessarily wide port ranges when the application only needs one port.

### 9.4. UDP and DNS

DNS commonly uses **UDP 53** and can use **TCP 53** (especially for large/truncated responses or resolver settings). An egress allow opening only UDP 53 can cause some DNS queries to still fail. When designing DNS egress, consider allowing **both UDP and TCP 53 to the right resolver**.

An application might use DNS-over-TLS/HTTPS or a custom resolver; default L4 NetworkPolicy does not distinguish “valid DNS queries” from arbitrary data on UDP/53 without separate L7 features.

### 9.5. Connection tracking and return traffic

NetworkPolicy fundamentally evaluates **connection** traffic, not separate allowlists for every SYN/ACK in each direction like a naive stateless firewall. Once a new connection is allowed by source egress and destination ingress, **return traffic for the allowed connection is typically permitted** per plugin semantics.

For example, an egress-isolated API is allowed to call DB TCP 5432; the DB returns ACK/response on that connection, and you **do not by default need to add an allow egress from DB to the API's ephemeral port** as a separate new connection. If you see timeouts, check the actual CNI/policy, conntrack, and firewall.

When Pods/labels/NetworkPolicies change, **existing connections** may continue operating for a while due to flow state depending on implementation; do not use an old TCP session as the sole proof that a new policy was or was not applied. Test using **new connections** after the controller/dataplane converges.

## 10. Common policy patterns: default deny and minimal allow

**Do not apply the manifests below to a production namespace before inventorying traffic.** Default deny can cut off DNS, API, telemetry, metrics, database, messaging, webhooks, or network-based liveness/readiness depending on CNI/topology.

### 10.1. Default deny ingress for the whole namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Interpretation:

- NetworkPolicy resides in namespace `shop`.
- `podSelector: {}` selects **all Pods belonging to namespace `shop`**.
- Selects `Ingress` as the isolation direction.
- `ingress: []` provides no ingress allow rules from this policy.
- If no other policy allows the corresponding traffic, new ingress connections to the isolated Pods will be blocked per enforcement semantics.
- Pod egress remains **unrestricted by this policy**.

**Not an absolute deny for every packet in every circumstance:** there are host/Node/CNI exceptions, and another allow can still let traffic through.

### 10.2. Default deny egress for the whole namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

Effect:

- Selects all Pods in namespace `shop` for the outbound direction.
- No egress allow from this policy itself.
- DNS, API/DB calls, outbound HTTP, and other new connections within enforcement scope may be blocked.
- **Ingress is not automatically isolated by this policy** if no other policy targets ingress.

In real deployments, inventory outbound traffic **first**, and prepare necessary allows in the same approved change set/phase. Avoid doing “deny all” and then scrambling to remember every cut-off destination during peak hours.

### 10.3. Default deny in both directions

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This is a baseline **isolating all Pods in both directions** in the namespace. With a NetworkPolicy-enforcing CNI, without additional allow policies, flows within NetworkPolicy scope are blocked. In a zero-trust model this can be a starting point, but for an active namespace, sudden application is a **large blast radius** change.

**Additive note:** adding a default-deny policy does not override existing allows; check **all NetworkPolicies in the namespace**. The name `default-deny-both` confers no special priority.

### 10.4. Default deny ingress for only one application

Instead of changing the entire namespace, you can isolate individual workloads:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-deny-inbound
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
```

This limits the scope of change and is useful for **canary**. However, another ingress allow policy already selecting the API will still allow matching traffic; check the full set.

### 10.5. Allowing frontend to call API TCP 8080

After default deny ingress for the API, create an allow policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

This is an **ingress-only** pattern. It **does not** restrict frontend to calling only the API, and **does not** open database ingress if the DB has another policy.

### 10.6. Allowing API to call database TCP 5432

An egress policy selecting API:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-db-egress
  namespace: shop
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
```

And if the DB is ingress-isolated, a corresponding inbound allow is needed on the **DB Pod**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-allow-api-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

When both Pods are isolated in the relevant directions, the pair of rules creates the **API egress + DB ingress path** for new connections. Still, the DB must listen on TCP 5432, have valid permissions/credentials, and not be blocked by Node firewall, NetworkPolicy engine, or Service routing errors.

### 10.7. Separating HTTP ingress and metrics ingress

If an API Pod exposes port 8080 for frontend and 9090 for Prometheus, do not combine both sources and both ports in one rule (which would let frontend into metrics).

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-http-and-metrics
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 9090
```

The label `app.kubernetes.io/name: prometheus` is only an example; do not assume real Prometheus setups use that exact label. Metrics might also be on another port; check workload manifests and Pod labels.

### 10.8. Reviewing by matrix instead of looking at a single YAML

| Source | Destination | Port | Expected | Required conditions |
|---|---|---:|---|---|
| frontend | orders-api | TCP 8080 | Allow | Frontend egress (if isolated) and API ingress allow |
| debug | orders-api | TCP 8080 | Deny | API ingress has no allow for debug |
| frontend | orders-api | TCP 9090 | Deny | No other policy allows this port |
| orders-api | orders-db | TCP 5432 | Allow | API egress + DB ingress (if isolated) |
| orders-api | Internet | TCP 443 | Deny except approved targets | API egress isolated with no broad allow |
| orders-api | DNS | UDP/TCP 53 | Allow when needed | DNS egress to right resolver |

**Desired policy must be checked against all existing allow rules**; this table is a design goal, not an assertion that one individual policy produces all these results.

## 11. DNS is required egress, yet not all DNS setups are identical

### 11.1. Why does default deny egress cause DNS errors?

A client calls:

```text
http://database.shop.svc.cluster.local:5432
```

Before opening a TCP connection, the resolver usually sends a DNS query to the IP listed in `/etc/resolv.conf` (e.g., Service `kube-dns` or a NodeLocal DNSCache).

```text
Client Pod --UDP/TCP 53--> DNS resolver
          |
          +--TCP 5432-------> database backend
```

If the policy only allows TCP 5432 without allowing DNS egress, **DNS queries can time out**, causing the app to report “unknown host” even when the database is completely healthy.

### 11.2. Pattern to allow DNS to CoreDNS Pods by label

On many clusters, CoreDNS is in namespace `kube-system` and its Pods have label `k8s-app=kube-dns`. **This is not a portable assumption**: check the labels of the namespace and DNS Pods.

Pattern:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
  namespace: shop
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

Key points:

- The policy is in namespace `shop` and **selects all Pods in `shop` as egress sources**.
- The peer selects `k8s-app=kube-dns` Pods **in namespace `kube-system`** because both selectors are in **the same `to` item**.
- UDP and TCP port 53 are allowed.
- It does not “open the Internet” for Pods in general.

**However**, on clusters with NodeLocal DNSCache, DNS proxies, `hostNetwork`/NodeIP resolvers, or NAT-specific behavior, this pattern may **not be enough** or may apply through a different mechanism. Check the actual nameserver IP inside the Pod, DNS architecture, and CNI enforcement path.

### 11.3. Checking the resolver before writing policy

Read-only commands on an authorized Pod:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- cat /etc/resolv.conf

kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get pods --show-labels

kubectl --context <APPROVED_CONTEXT> \
  get namespace kube-system --show-labels

kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get service kube-dns -o wide
```

These are syntax examples; the DNS Service may have a different name, and some clusters do not grant users permission to view `kube-system`. When lacking permissions, ask the platform team for DNS details rather than requesting higher privileges.

### 11.4. DNS to Service VIP and NAT path

A Pod may send DNS queries to the **`kube-dns` ClusterIP**, while CNI enforcement may evaluate the destination before or after NAT to the CoreDNS Pod IP depending on implementation. Thus:

- An `ipBlock` rule pointing to the **DNS Service IP** may work on one CNI but should not be treated as portable.
- A rule selecting **CoreDNS Pod labels** clearly expresses intent, yet still needs real testing against the Service dataplane.
- NodeLocal DNSCache may direct DNS to a local/host address unlike a CoreDNS Pod.
- DNS caching can keep a new lookup from actually emitting packets, so the test may not reflect a newly updated rule.

To test, use **fresh controlled DNS queries** and observe the resolver/network policy engine, rather than treating a DNS cache hit as completion proof.

### 11.5. Maintaining least privilege

If the goal is simply to let an app call an external API by domain, do not open:

```yaml
egress:
  - {}
```

just to make DNS work. That rule opens **all egress** within enforcement scope. You need a separate DNS allow along with an appropriate outbound control mechanism for the external service (gateway proxy, approved CNI FQDN policy, or a provider-managed IP range).

### 11.6. DNS policy and search domains

Pods can use `dnsPolicy: ClusterFirst`, `ClusterFirstWithHostNet`, `Default`, or custom DNS settings. If the application uses an external resolver outside the cluster, a policy for CoreDNS will fix nothing. When hitting `NXDOMAIN` or timeouts:

1. Check `/etc/resolv.conf`.
2. Try the real FQDN, not just short names.
3. Check resolver status and CNI egress.
4. Test UDP/TCP 53 where appropriate.
5. Separate *name lookup* errors from *TCP connect* errors to the destination IP.

## 12. NetworkPolicy when traffic passes through Services and Nodes

### 12.1. Services are not objects selected in NetworkPolicy

Example Service:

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
    - port: 80
      targetPort: 8080
```

NetworkPolicy still selects **backend Pods** via labels:

```yaml
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
```

There is no standard syntax such as:

```yaml
# INVALID in networking.k8s.io/v1 NetworkPolicy:
serviceSelector:
  name: orders-api
```

Clients can call the Service DNS or Pod IP, but network policy targets **Pods/IP peers**, not Service names like an L7 ACL.

### 12.2. NAT before or after enforcement?

For a connection:

```text
Client Pod
  --> Service VIP:80
  --> kube-proxy / eBPF Service dataplane
  --> backend PodIP:8080
```

The dataplane can perform DNAT and sometimes SNAT/masquerade. NetworkPolicy implementations may observe tuples at different hooks. Kubernetes documentation notes that **NAT ordering relative to NetworkPolicy is not standardized to behave identically across all plugins**.

Consequences:

- Do not assume an egress `ipBlock` rule to a Service VIP is as portable as a selector to backend Pods.
- Do not assume ingress policy always sees the original client source IP when traffic comes via an external LB/NodePort.
- If testing Service TCP port 80 while the backend listens on 8080, know which destination port the policy evaluates on the real path.
- With dual-stack or DSR/eBPF socket LB, the packet path may differ from iptables examples.

At the level of desired Kubernetes policy, **selecting Pods by labels and backend port** for internal communication is generally easier to manage than selecting Service IPs. Still, **test with the real CNI**.

### 12.3. Ingress from NodePort or LoadBalancer

Suppose an Internet client goes through an LB:

```text
Internet client
  --> External LoadBalancer
  --> NodeIP:NodePort
  --> Service dataplane
  --> API PodIP:8080
```

When the API Pod is ingress-isolated, the policy must allow traffic based on **the source that enforcement actually sees**. With `externalTrafficPolicy: Cluster`, SNAT may occur on the Node making the source become the Node IP; with `Local`, original IPs may be better preserved in some topologies, though an external LB in front may have already changed the source IP.

Therefore:

- An ingress policy `ipBlock` allowing “customer IPs” may fail when the LB/Node performs SNAT.
- Allowing “Node IPs” too broadly may not give the desired security meaning.
- Use LB firewalls/security groups/source ranges at the outer boundary.
- If user authentication is needed, use TLS/mTLS and application/Gateway authn/authz, not just an IP allowlist.

**Do not use NetworkPolicy as the sole means of controlling Internet traffic** when the network path has multiple layers of NAT or proxies.

### 12.4. Node traffic and hostNetwork

The Kubernetes NetworkPolicy API targets **Pod traffic** within the NetworkPolicy engine's scope. There are exceptions/limitations regarding:

- Traffic between a Pod and **the Node running the Pod**, per semantics and execution paths.
- `hostNetwork: true` Pods, which do not have a separate Pod network namespace like regular Pods.
- Kubelet probes, CNI agents, NodeLocal DNSCache, or host components.
- Host network firewalls, cloud security groups, CNI host endpoint policies.

**Policy enforcement on `hostNetwork` Pods and Node traffic is implementation-dependent**; do not be confident that a standard default deny blocks all traffic from the host or prevents all connections originated by the Node.

If the goal is to protect the Node control plane, kubelet, metadata service, or `hostNetwork` workloads, **additional infrastructure design** beyond standard NetworkPolicy is needed, and CNI capabilities must be checked.

### 12.5. NetworkPolicy does not replace Cloud Firewalls or Security Groups

A Pod with egress-deny does not mean the Node/VM is prevented from connecting to external networks. Kubernetes NetworkPolicy **selects Pods**; host processes or workloads outside the namespace may have other egress paths.

Conversely, a cloud firewall can block traffic even when NetworkPolicy allows it. These are **two independent policy layers**, both of which generally need to allow a request for it to succeed.

### 12.6. Service meshes, sidecars, and egress proxies

When a Pod has an Envoy/sidecar or egress gateway:

- NetworkPolicy sees the actual network connections, which may be **app → local sidecar** and **sidecar → remote endpoint**.
- IP/port structures change compared to the app calling the backend directly.
- mTLS identity and HTTP authorization are usually handled by the mesh/gateway, not standard NetworkPolicy.
- An egress policy selecting a Pod with a sidecar must allow the necessary mesh/control-plane paths.

Do not apply a “only egress to DB:5432” manifest when the app actually needs the mesh control plane or token/certificate providers without inventorying them first. You might preserve one connection while breaking certificate rotation or telemetry.

### 12.7. Tricky corners in dual-stack

If the cluster supports both IPv4 and IPv6:

- `ipBlock.cidr` can be an IPv4 or IPv6 CIDR; you must cover the actual address family.
- DNS can return A or AAAA records.
- EndpointSlice has a corresponding `addressType`.
- Cloud LB/NodePort/CNI capabilities may differ across the two families.

Do not test only IPv4 and declare the policy has isolated both stacks in dual-stack. Test the IPv6 path too if the cluster actually uses it.

## 13. Namespace boundaries and least privilege

A namespace is where a NetworkPolicy and the Pods it selects live. A multi-team architecture requires separation:

```text
Namespace frontend-team: app=web
Namespace orders-team:   app=orders-api
Namespace data-team:     app=postgres
Namespace kube-system:   CoreDNS / system agents
```

### 13.1. NetworkPolicy lives in the destination namespace when restricting ingress

To allow only `frontend-team` to call API Pods in `orders-team`, create the NetworkPolicy **in `orders-team`**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-web
  namespace: orders-team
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
              kubernetes.io/metadata.name: frontend-team
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
```

If namespace `frontend-team` has egress default deny, you also need an egress policy **in `frontend-team`** selecting frontend Pods and allowing access to `orders-api` in `orders-team`.

### 13.2. NetworkPolicy lives in the source namespace when restricting egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-egress-orders
  namespace: frontend-team
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders-team
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

This rule does not force the backend to accept traffic if `orders-api`'s ingress is denied; you need a **matching pair of policies on both sides** when both are isolated.

### 13.3. If using the same selector name in two namespaces

An ingress policy located in namespace `orders-team` with:

```yaml
from:
  - podSelector:
      matchLabels:
        app: web
```

**does not select** web Pods in `frontend-team`. That selects only `app=web` Pods **in the same namespace `orders-team`**.

For cross-namespace access, add `namespaceSelector` in **the same peer** as in example 13.1. If you add it as a second peer, you have created an OR broader than intended.

### 13.4. RBAC and label-editing permissions are security factors

In a label-based policy model:

- Anyone with permission to create Pods can attach labels like `app=frontend` if admission does not control them.
- Anyone with permission to patch a Deployment Pod template can change labels to match an allow peer.
- Anyone with permission to edit Namespace labels can make a namespace appear as a trusted group.
- Anyone with permission to edit NetworkPolicy can create broader allow rules or delete default deny.
- Anyone with permission to modify CNI/Nodes typically has lower-level control over enforcement than the API layer.

Thus **`podSelector`/`namespaceSelector` are not cryptographic identities**. Strong security partitioning requires:

1. Least-privilege RBAC for Pods, Deployments, Namespaces, NetworkPolicies.
2. Admission policies restricting labels, `hostNetwork`, and dangerous settings.
3. Clear namespace ownership and platform-managed trust labels.
4. Regular verification of CNI enforcement.
5. Application authentication/mTLS/SPIFFE or workload identity where appropriate.
6. Auditing label/policy changes and controlling GitOps drift.

### 13.5. NetworkPolicy has no automatic “deny by namespace”

Two Pods in different namespaces **can communicate** if not blocked by CNI policies and the network permits it. Naming namespaces `prod`, `staging`, or `sensitive` does not automatically create deny rules. When traffic from staging to prod must be blocked, explicitly design policies/infrastructure and check label manipulation permissions.

### 13.6. Example allowing health/metrics checks from the observability namespace

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: observability
        podSelector:
          matchLabels:
            component: scraper
    ports:
      - protocol: TCP
        port: 9090
```

This pattern **only** allows Pods labeled `component=scraper` in the `observability` namespace (via the standard label) to access the metrics port. If monitoring runs in another namespace or port, adjust per your actual inventory.

Do not assume every kubelet probe, cloud LB health check, or host agent carries the scraper Pod label; node-origin traffic has separate semantics.

## 14. Security limits of standard NetworkPolicy

NetworkPolicy is an important tool for reducing lateral movement, but expectations must be set properly.

### 14.1. NetworkPolicy is an L3/L4 allowlist, not a web application firewall

Standard NetworkPolicy can inspect **Pod/namespace labels, IP/CIDR, protocol, and destination port**. It does **not** natively understand:

- HTTP method/path/header, JWT claims, or authenticated users.
- SQL statements or database roles.
- Destination HTTPS domain names by FQDN in the baseline API.
- Malicious code in application payloads.
- Certificate identities or service mesh mTLS policies.

Therefore, even if frontend is allowed TCP 8080 to the API, users must still pass proper authorization inside the application. NetworkPolicy does not check token values in requests.

### 14.2. No explicit deny override

Because allow policies are additive, an unintended “permissive” policy can defeat the segmentation goal of a baseline deny. There is no standard `Deny` to override an allow from another policy.

If you need prioritized tiers and ordered denies, consider extended APIs supported and separately governed by your CNI/cluster. Do not silently assume Calico/Cilium GlobalNetworkPolicy semantics apply to standard Kubernetes `NetworkPolicy`.

### 14.3. Applying alone does not prove enforcement

A manifest can be:

- Validated and stored by the API server.
- Shown as Synced/Healthy in GitOps.
- Listed in `kubectl get networkpolicies`.

yet traffic still goes unblocked if **the CNI does not support it or the engine is failing**. Security testing requires **packet-level behavior** with controlled paths and policy verification. API application audits are **control-plane evidence**, not data-plane evidence.

### 14.4. Sources that are hard to isolate completely

Be especially cautious with:

- Traffic from the Node where the Pod runs, `hostNetwork`, and host systems.
- Kubernetes control plane and kubelet probes.
- NodeLocal DNSCache, metadata endpoints, storage/CSI traffic.
- Privileged Pods, `hostNetwork`/`hostPID` permissions, or `hostPath` volumes.
- NetworkPolicy enforcement before/after Service NAT.
- Non-TCP/UDP/SCTP protocols if the CNI does not support corresponding policies.

In those cases you may need host firewalls, cloud security groups, egress gateways, admission, Pod Security, lower-layer network segmentation, and workload privilege controls.

### 14.5. Namespace names and labels are not guaranteed identities

An attacker with permission to create Pods with a trusted label in an allowed namespace can exploit label-based rules if admission/RBAC is loose. **Do not rely solely on `app=frontend` to authenticate access to sensitive APIs.**

Combine segmentation with **service-layer authentication/authorization**, ServiceAccount identity, and anomalous traffic detection.

## 15. Lab: verifying ingress/egress isolation with real Pods

**Note before starting:** This lab has two distinct verification layers:

1. **API/YAML layer:** Can be run on default `kind` to learn selectors, resources, `policyTypes`, dry-run, and reading NetworkPolicy status. **Do not infer traffic is blocked**.
2. **Real enforcement layer:** Only conclude deny/allow tests work when **the lab cluster has a CNI/NetworkPolicy engine verified to support and enable enforcement**. A default `kind` cluster may not enforce NetworkPolicy.

We **do not install or replace the CNI** in this lesson. If you want to test enforcement, use a **dedicated lab/staging cluster prepared by the platform team** with Calico/Cilium/Antrea or another supporting implementation; verify before applying policies. Do not replace the CNI on a cluster serving real work.

### 15.1. Goals, diagram, and resource names

Create three types of Pods:

```text
namespace: np-flow-lab

frontend Pod (app=frontend)
    |
    | TCP 8080, Service api or PodIP
    v
api Deployment -> 1 Pod (app=api), BusyBox HTTP
    ^
    |
    | TCP 8080
intruder Pod (app=intruder)

Ingress NetworkPolicy selecting app=api
Egress NetworkPolicy selecting app=frontend
```

Verification stages:

| Stage | API Ingress | frontend Egress | frontend to API | intruder to API |
|---|---|---|---|---|
| A. No NetworkPolicy | Non-isolated | Non-isolated | Succeeds if network/app healthy | Succeeds if network/app healthy |
| B. Deny API ingress | Isolated, no allow yet | Non-isolated | Blocked if CNI enforces | Blocked |
| C. Add allow frontend ingress | Isolated, allow frontend:8080 | Non-isolated | Succeeds | Blocked |
| D. Deny frontend egress | Isolated, allow frontend:8080 | Isolated, no allow yet | Blocked | Blocked |
| E. Add allow frontend egress to API | Isolated, allow frontend:8080 | Isolated, allow API:8080 | Succeeds | Blocked |
| F. Namespace default deny both | All Pods isolated both ways | Frontend still has Egress allow + API Ingress allow | Succeeds via PodIP if allows are right | Blocked |

**These are expected results on a compatible enforcing CNI**, not a guarantee for default `kind`. Tests target **Pod IP:8080** directly to avoid DNS egress confusion during deny stages. Calling Service DNS is an additional test once appropriate DNS is allowed.

### 15.2. Cluster preflight and permissions

Requirements:

- `kubectl`, `kind`, and a container engine if creating a dedicated `kind` cluster.
- Image `busybox:1.36` pullable by the Node.
- Permissions to create Namespace, Deployment, Pod, Service, and NetworkPolicy in a **dedicated lab cluster**.
- Enough time to wait for controller/EndpointSlice/CNI convergence; no need to modify Node/kernel.
- A CNI supporting NetworkPolicy if you want to conclude packets are blocked.

Check:

```bash
kubectl version --client
kind version
kind get clusters
```

If the name `np-flow-lab` does not exist and you have permission to create a local `kind` cluster:

```bash
kind create cluster --name np-flow-lab

kubectl config get-contexts
kubectl --context kind-np-flow-lab cluster-info
kubectl --context kind-np-flow-lab get nodes -o wide
```

If cluster `np-flow-lab` already exists and ownership is uncertain, **do not delete or overwrite it**. Pick another cluster and replace the context in all commands.

**Important:** `kind create cluster` only creates a cluster; it **does not guarantee NetworkPolicy enforcement**. If using default `kind`, practice only policy CRUD and explain why deny does not alter traffic. To actually see traffic blocked, use a prepared lab cluster with a supporting CNI; replace `--context kind-np-flow-lab` with the specific context **after verifying**. Do not run test applies on production.

### 15.3. Creating a dedicated namespace

```bash
kubectl --context kind-np-flow-lab get namespace np-flow-lab
```

Only if the API returns `NotFound` on a cluster you are authorized to use:

```bash
kubectl --context kind-np-flow-lab create namespace np-flow-lab
```

On a lab cluster with another CNI, replace the context in all commands. If the namespace already contains someone else's resources, choose another name and update `metadata.namespace` in the manifests; **do not delete the namespace to force recreation**.

### 15.4. Lab workloads: API Deployment, Service, and two client Pods

Save the manifest to **your local file** `np-workloads.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-demo
  namespace: np-flow-lab
  labels:
    app.kubernetes.io/part-of: np-flow-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
        app.kubernetes.io/part-of: np-flow-lab
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'api-demo-ok\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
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
  name: api
  namespace: np-flow-lab
  labels:
    app.kubernetes.io/part-of: np-flow-lab
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: np-flow-lab
  labels:
    app: frontend
    app.kubernetes.io/part-of: np-flow-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 300; done"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: intruder
  namespace: np-flow-lab
  labels:
    app: intruder
    app.kubernetes.io/part-of: np-flow-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 300; done"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

**Why use simple HTTP?** To distinguish whether TCP is allowed or dropped by policy without having to deploy a database, TLS, Secrets, or real auth. The app only returns the string `api-demo-ok` and contains no sensitive data.

### 15.5. Applying and inspecting workload status before policies

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-workloads.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  diff -f np-workloads.yaml

# Only on a verified lab cluster/namespace:
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-workloads.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  rollout status deployment/api-demo --timeout=180s

kubectl --context kind-np-flow-lab -n np-flow-lab \
  wait --for=condition=Ready pod/frontend --timeout=120s

kubectl --context kind-np-flow-lab -n np-flow-lab \
  wait --for=condition=Ready pod/intruder --timeout=120s

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get pods,services -o wide
```

`kubectl diff` may return **exit code 1** when differences exist; not every exit code 1 is a technical error. Dry-run checks API/admission but **does not prove the traffic path works**.

### 15.6. Recording Pod IP and EndpointSlice

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  get pods -l app=api -o wide

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get pods -l app=api \
  -o jsonpath='{.items[0].status.podIP}{"\n"}'

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get endpointslices -l kubernetes.io/service-name=api
```

Record the backend's **actual Pod IP**, e.g., `10.244.0.12`. That address is illustrative; replace it with the IP returned by the command. **Do not use Service ClusterIP instead of Pod IP** in the main isolation tests, to avoid depending on DNS/NAT when egress is denied.

### 15.7. Stage A: no policy, verifying baseline connectivity

Replace `<API_POD_IP>` with the address you just read:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

Both are expected to return:

```text
api-demo-ok
```

If the baseline fails, **stop the policy enforcement lab** and check Pod IP, readiness, HTTP server, CNI Pod-to-Pod, existing NetworkPolicies, and the NetworkPolicy engine. You cannot use a connection that was already broken before policy as proof that default deny works.

To distinguish Service/DNS, you can test from `frontend`:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://api/
```

In Stage A, Service `api` port 80 will forward to Pod 8080 if EndpointSlice and dataplane work. Still, the **Pod IP test** remains the clearest baseline for the policy steps that follow.

### 15.8. First NetworkPolicy: isolate API ingress

Save local file `np-api-deny-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-deny-ingress
  namespace: np-flow-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
```

Apply after verifying the CNI:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-api-deny-ingress.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-api-deny-ingress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies

kubectl --context kind-np-flow-lab -n np-flow-lab \
  describe networkpolicy api-deny-ingress
```

After the CNI converges, open **new connections** from `frontend` and `intruder` to the Pod IP:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Expected on an enforcing CNI:** both new connections **are not allowed** and may time out. **Expected on non-enforcing default `kind`:** they may still return `api-demo-ok`. That does not make the manifest invalid; it shows the API object **is not yet enforced by the dataplane**.

**Never claim “production deny is configured” just because `apply` succeeded.**

### 15.9. Stage C: adding allow ingress only from frontend

Save `np-api-allow-frontend.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: np-flow-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Apply:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-api-allow-frontend.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-api-allow-frontend.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies -o wide
```

On an enforcing CNI, after convergence:

```bash
# Expected allowed:
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

# Expected blocked:
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Explanation:** both `api-deny-ingress` and `api-allow-frontend` select `app=api`. The first policy has an empty allow set; the second allows `frontend:8080`. **The union of both policies still allows `frontend`**; a policy named “deny” does not override an allow policy.

If `intruder` can still connect, check CNI enforcement, other broad allow NetworkPolicies, Pod labels, sync time, Node traffic paths, and actual route behavior. Do not draw conclusions from the policy name alone.

### 15.10. Stage D: deny egress for frontend separately

Save `np-frontend-deny-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-deny-egress
  namespace: np-flow-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress: []
```

Validate then apply:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-frontend-deny-egress.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-frontend-deny-egress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  describe networkpolicy frontend-deny-egress
```

Now the API **still has an ingress policy allowing frontend**, but **frontend's egress is isolated with no allows yet**.

Test:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Expected on an enforcing CNI:** the new connection fails. This is a critical step: **destination ingress allowing is not enough when source egress does not allow**.

With non-enforcing default `kind`, the connection may still succeed; record the result accurately for your environment instead of altering the policy to force a fake behavior.

### 15.11. Stage E: allow frontend egress to API

Save `np-frontend-allow-egress-api.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-allow-egress-api
  namespace: np-flow-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
```

Validate and apply:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-frontend-allow-egress-api.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-frontend-allow-egress-api.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies
```

Test new connections:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**On an enforcing CNI, expected:**

- `frontend → API TCP 8080` succeeds because **frontend egress allows + API ingress allows**.
- `intruder → API TCP 8080` remains blocked because API ingress does not allow `intruder`.
- Frontend to other destinations can be blocked due to being egress-isolated, barring other allow policies.

At this point we have proven **both independent directions**, while also seeing **additive allows across multiple policies**.

### 15.12. Stage F: default deny for the entire namespace

This is an advanced step **only on a newly created lab namespace** whose objects are fully known. If using a multi-team staging cluster, skip it or create your own dedicated namespace.

Save `np-default-deny-both.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: np-flow-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Apply:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-default-deny-both.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-default-deny-both.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies
```

After Stage F, `api`, `frontend`, and `intruder` are all isolated for both ingress and egress at the baseline. However, **`frontend → API TCP 8080` can still succeed** on an enforcing CNI because the two existing allow policies remain:

```text
frontend egress:
  default-deny-both          = no allow
  frontend-deny-egress       = no allow
  frontend-allow-egress-api  = ALLOW app=api TCP 8080

api ingress:
  default-deny-both          = no allow
  api-deny-ingress           = no allow
  api-allow-frontend         = ALLOW app=frontend TCP 8080

Result:
  frontend -> API TCP 8080 is allowed in both directions
```

Test:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Expected:** `frontend` succeeds, `intruder` fails on a compatible enforcing CNI. The response from API to frontend is **return traffic of an allowed connection**, and does not by default need an API egress rule to frontend's ephemeral port.

If `frontend` fails in Stage F, check other policies, CNI behavior/connection tracking, Pod labels, IP/backend health, and convergence time. Do not widen to `egress: - {}` or `ingress: - {}` just to make the test “pass.”

### 15.13. DNS test after default deny

Run:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- cat /etc/resolv.conf

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- nslookup api.np-flow-lab.svc.cluster.local
```

On an enforcing CNI, DNS may **time out** when frontend egress is limited only to API Pod TCP 8080 (barring Node/DNS path exceptions). If it still succeeds, it may be due to CNI/NodeLocal DNS, caching, another policy, or a host mechanism; **do not conclude DNS egress was allowed by the API policy**.

If the cluster has verified CoreDNS Pods with matching labels, you can create a DNS allow like the pattern in section 11 **while changing the namespace from `shop` to `np-flow-lab`**. Then re-test DNS and call the Service:

```bash
# Test only after allowing DNS properly and understanding the service NAT path.
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://api/
```

**Note:** `http://api/` uses Service port 80, whereas direct Pod IP uses port 8080. Because the Service VIP/NAT path differs, if direct Pod IP works while Service DNS fails, check DNS, EndpointSlice, Service dataplane, and CNI NetworkPolicy semantics rather than immediately assuming the ingress allow is wrong.

### 15.14. Interpreting logs and exit codes properly

When NetworkPolicy blocks traffic, `wget` may output:

```text
wget: download timed out
```

or another message. This is **not the only official message**; depending on CNI, kernel, network path, and BusyBox version, it can be a timeout or another failure.

**Do not confuse**:

- `Connection refused`: usually TCP received an RST response, e.g., process not listening.
- `Timeout`: packets may be dropped by policy/firewall **or** broken route/Node.
- `NXDOMAIN`: DNS name does not exist/lookup failed, not a TCP connection to the Pod.
- HTTP `403`: usually returned by an application server/proxy, not an HTTP response generated by standard NetworkPolicy.

Compare **pre-policy baseline**, post-policy conditions, and CNI logs/flows if permitted.

### 15.15. How to summarize lab results

Create a table:

| Step | API ingress-isolated? | frontend egress-isolated? | frontend→API PodIP | intruder→API PodIP | Notes |
|---|---|---|---|---|---|
| A | No | No | | | Baseline |
| B | Yes | No | | | Deny ingress only |
| C | Yes | No | | | Allow frontend ingress |
| D | Yes | Yes | | | Deny frontend egress |
| E | Yes | Yes | | | Allow frontend egress |
| F | Yes | Yes | | | Namespace default deny both, allows still union |

Specify the **CNI/version, cluster type, and context**, not just “PASS/FAIL.” If using non-enforcing default `kind`, record:

> NetworkPolicy manifests were accepted by the API server; traffic was not blocked because CNI NetworkPolicy enforcement was not verified. The result validates only the control plane layer, not dataplane isolation.

This is an **accurate and valuable** conclusion; do not fake cluster behavior to force an expected outcome.

### 15.16. Controlled cleanup

Delete only resources **created by this lab**. Before deleting, verify context/namespace:

```bash
kubectl --context kind-np-flow-lab cluster-info
kubectl --context kind-np-flow-lab -n np-flow-lab \
  get deployments,pods,services,networkpolicies
```

Delete by the exact filenames/names created (if the files exist and belong to your lab):

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-default-deny-both.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-frontend-allow-egress-api.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-frontend-deny-egress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-api-allow-frontend.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-api-deny-ingress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-workloads.yaml
```

If you **did not run every policy step** (e.g., only Stages A–C), skip deleting files you never created; do not use an option that deletes all policies in another team's namespace.

Only when the namespace and `kind` cluster are **your own dedicated resources**, containing no one else's data/Pods:

```bash
kubectl --context kind-np-flow-lab delete namespace np-flow-lab

# Delete the entire kind cluster only when certain it is a dedicated lab cluster.
kind delete cluster --name np-flow-lab
```

`kind delete cluster` deletes the **entire cluster** with that name. If working on a lab cluster with a CNI prepared by another group, **do not delete the cluster**; delete only the resources/namespaces you own per operational guidelines.

### 15.17. What this lab has not yet proven

The lab uses Pod IP, TCP, and a single namespace; it has **not** yet proven:

- Traffic via NodePort/LoadBalancer, SNAT, or client source IP preservation.
- Cross-namespace policies in a multi-team environment.
- NodeLocal DNSCache, CNI `hostNetwork` enforcement.
- IPv6 family, SCTP, or `endPort` on a real plugin.
- FQDN filtering, L7 HTTP authorization, mTLS.
- Zero-downtime policy rollout, connection draining, and all existing flows.
- Protections against actors with permissions to modify labels/NetworkPolicies.

Those scenarios require dedicated testing in environments with matching topology and enforcement.

## 16. Troubleshooting: policy fails to block or blocks the wrong traffic

A failed request does not prove NetworkPolicy is blocking it, and an existing manifest does not prove the enforcement engine has synced the policy. Investigation must separate three layers:

1. **Control plane:** NetworkPolicy, Pod labels, namespace labels, spec, additive policies.
2. **Data plane:** CNI/enforcement agent, NAT/service routing, Node/host paths, flow tables.
3. **Application:** Pod readiness, listening process, DNS, TCP/TLS/HTTP, auth, retries/timeouts.

### 16.1. Diagnostic tree

```mermaid
flowchart TD
    A["New connection fails or is not blocked as expected"] --> B["Right context, namespace,<br/>source/target Pods, and IP/port?"]
    B --> C{"Did baseline PodIP:port<br/>work before policy?"}
    C -->|No| D["App listen/Ready,<br/>CNI routing, firewall, Service"]
    C -->|Yes| E{"Does CNI support and<br/>enforce NetworkPolicy?"}
    E -->|No or unclear| F["Check CNI/agent and<br/>test enforcement in lab"]
    E -->|Yes| G["Check spec.podSelector,<br/>policyTypes, all policies"]
    G --> H{"Source egress-isolated?<br/>Destination ingress-isolated?"}
    H --> I["Compute allow set per direction,<br/>peer AND/OR, ports"]
    I --> J{"PodIP works,<br/>Service DNS/VIP fails?"}
    J -->|Yes| K["DNS egress, EndpointSlice,<br/>SNAT/DNAT, Service dataplane"]
    J -->|No| L["CNI flow logs, Node/host,<br/>protocol/IP family, conntrack"]
```

This decision tree is meant to guide investigation; branches are not mutually exclusive. A CNI can both lack enforcement and have routing errors, or an app might only fail on one IP family. Record exact evidence and test locations.

### 16.2. Step 1 — Verify context and objects

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide --show-labels

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe networkpolicy <POLICY_NAME>
```

Do not rely on implicit context in scripts that could modify production. When diagnosing traffic, always record source, destination, namespace, Node, IP family, protocol, and **destination port**.

### 16.3. Step 2 — Read all policies selecting the Pod

Suppose `app=api` is not receiving requests, yet the new policy seems to allow it. Inspect **all** NetworkPolicies in the API's namespace, not just the policy you edited:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <API_POD> --show-labels
```

Evaluate for **each running Pod**:

- Which policies have a `spec.podSelector` matching the Pod's labels?
- Which policies list `Ingress` or `Egress` in `policyTypes`?
- Is there an allow-all policy `ingress: - {}`/`egress: - {}`?
- Which peers actually match source/destination Pods?
- Do other rules open ports/CIDRs wider than intended?
- Are namespace labels accurate and trustworthy?

If the source is in another namespace, check **both policies in the source namespace** for egress, and **policies in the destination namespace** for ingress; you cannot inspect just one side and assert the state of the whole connection.

### 16.4. Step 3 — Check actual Namespace and Pod labels

```bash
kubectl --context <APPROVED_CONTEXT> \
  get namespaces --show-labels

kubectl --context <APPROVED_CONTEXT> -n <SOURCE_NAMESPACE> \
  get pod <SOURCE_POD> --show-labels

kubectl --context <APPROVED_CONTEXT> -n <DEST_NAMESPACE> \
  get pod <DEST_POD> --show-labels
```

Do not assume from a Deployment's current labels that all older Pods have received the new labels. During a rollout, two ReplicaSets with different labels can exist simultaneously, causing **one replica to be protected by policy while another is not**.

Avoid editing production labels just to force a policy match without review; it can affect Service selectors, monitoring, admission, and the scheduler.

### 16.5. Step 4 — Is the CNI actually enforcing?

Verify with the platform team and lab tests:

| Evidence | Proves | Does NOT prove |
|---|---|---|
| `kubectl get networkpolicy` shows object | API server stored the resource | Kernel dataplane is dropping packets |
| `kubectl apply` succeeds | Manifest passes admission validation | CNI has synced rules on every Node |
| CNI Pods Running | Agent is running | Policies on every Node path enforce accurately |
| Test baseline OK → deny fails → allow OK | Enforcement evidence on tested path | All Pods/Nodes/IPv6/NodePorts are protected |
| Matching CNI flow/deny logs | Suggests packets hit rule at observation point | Does not prove the entire request path end-to-end |

Do not try installing agents/CRDs or deleting kube-proxy in production to verify. If the cluster has no NetworkPolicy engine, what's needed is an **approved infrastructure solution**, not patching app YAML.

### 16.6. Step 5 — Separate DNS, Pod IP, and Service VIP

From an authorized client Pod:

```text
1. DNS resolve:       api.namespace.svc.<cluster-domain>
2. Call PodIP:8080:   bypasses Service VIP
3. Call ClusterIP:80: bypasses DNS, still traverses Service routing
4. Call Service DNS:  DNS + Service forwarding
```

Sample commands:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- cat /etc/resolv.conf

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- nslookup <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- wget -T 3 -qO- http://<POD_IP>:8080/

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- wget -T 3 -qO- http://<CLUSTER_IP>:80/
```

Placeholders are directional examples, not to be run verbatim. If an app using TLS requires hostname/SNI, calling the IP directly may fail TLS even though the network allows it; test with the right protocol to avoid false conclusions.

### 16.7. Step 6 — EndpointSlice and app readiness

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <BACKEND_POD>
```

If the Service selector does not match Pods, EndpointSlice will have no backends; NetworkPolicy does not make a Service selector match automatically. If a Pod is `NotReady`, the Service dataplane may exclude the endpoint, causing errors even when policy allows.

### 16.8. Step 7 — Node traffic, NAT, and health checks

If a client Pod reaches the backend PodIP fine, yet traffic from an external LB fails:

- Is the path LB → NodePort/PodIP routed properly?
- Is `externalTrafficPolicy` Cluster or Local?
- Which source IP does the backend see after SNAT/NAT?
- At which hook does the CNI apply policy before/after NAT?
- Do health checks originate from the Node/host network?
- Are there separate firewalls/security groups/host-endpoint NetworkPolicies?

**Do not create `ipBlock: 0.0.0.0/0` just to “let the LB in.”** You may open too broadly or still fail to match the source due to NAT.

### 16.9. Minimal permission check commands

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i get networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i create networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i get pods
```

`auth can-i` reflects authorization in the context at check time; admission can still block an action even if RBAC allows it. When lacking permissions, escalate to the owner; do not use `cluster-admin` or exec into a Pod holding Secrets to test.

### 16.10. Common errors and causes table

| Symptom | Priority cause to inspect | Resolution |
|---|---|---|
| API accepts NetworkPolicy yet intruder still connects | CNI does not enforce or policy does not select API | Check CNI/selector/all allow policies |
| Frontend blocked even though API ingress allows frontend | Frontend egress-isolated or peer mismatch | Check source egress policies, Pod labels |
| App times out on DNS after default deny egress | Missing resolver UDP/TCP 53 allow | Check `resolv.conf`, CoreDNS/NodeLocal DNS, CNI |
| API Service DNS fails while Pod IP works | DNS or Service dataplane/NAT/policy path | Test name, ClusterIP, EndpointSlice |
| Same policy yet one replica is reachable and another isn't | Different Pod labels, Node/CNI sync differences | Compare ReplicaSet/Pod labels, Node, agent |
| Namespace selector doesn't match | Missing or wrong Namespace label | Inspect `namespaces --show-labels` |
| “frontend in team A” rule allows too broadly | Split `namespaceSelector` and `podSelector` into two OR peers | Put both in a single peer |
| Port 80 ingress rule doesn't allow traffic to Pod 8080 | Service port vs. `targetPort` and NAT semantics | Check ports/EndpointSlice, test backend |
| New connections blocked, old TCP connections keep running | Existing connection tracking/flow state persists | Open a new connection, check plugin behavior |
| Egress to SaaS IP works intermittently | SaaS IP/CDN changes, CIDR doesn't cover all | Use suitable egress architecture, update IPAM |
| Allowed DNS to CoreDNS Pod labels yet queries fail | NodeLocal DNSCache / different resolver | Check nameserver inside Pod and policy path |
| HTTP 403 despite policy allowing TCP | App/Gateway auth policy | Check HTTP/auth logs, do not blame L3/L4 |
| NodePort reachable yet direct PodIP blocked | Different NAT/source/host path or LB policy | Test each path cleanly, check CNI |
| UDP works yet TCP DNS fallback fails | Only UDP 53 allowed | Consider allowing TCP 53 to resolver too |
| CNI supports policy yet rules don't apply to `hostNetwork` | Host networking limitations | Use appropriate host firewall/policy engine |
| Policy disappears after GitOps deploy | Reconciliation/ownership/manifest drift | Check desired state, audit, controller ownership |

### 16.11. Why you shouldn't “open everything” during an incident

Changing to:

```yaml
ingress:
  - {}
egress:
  - {}
```

may restore traffic, but **invalidates the purpose of network segmentation**. In production, if reducing policy is unavoidable to restore service, that is a risky security change requiring approval, a time limit, auditing, monitoring, and a plan to return to least privilege.

The preferred resolution path is **identifying the exact missing peer/port** and adding a minimal rule, rather than opening the entire namespace over a single request timeout.

## 17. Runbook for rolling out NetworkPolicy in real environments

A NetworkPolicy is a network change capable of affecting many workloads simultaneously. Moving from “every Pod can talk freely” to default-deny must be organized as an **infrastructure and security change with clear checkpoints**, not a harmless YAML tweak.

### 17.1. Phase 0 — Inventory and permissions

Before editing:

1. Verify **cluster context, namespace, owner, and environment**.
2. Identify the running CNI/NetworkPolicy engine and enforcement semantics.
3. Record labels of relevant Pods, Deployments, StatefulSets, and Namespaces.
4. Draw the **source → destination → protocol/port** graph for current and required traffic.
5. Explicitly list external endpoints: managed databases, SaaS APIs, artifact registries, telemetry.
6. Inventory DNS resolvers, NodeLocal DNSCache, service mesh/control plane, token providers.
7. Account for traffic emitted by kubelet probes, LB health checks, and Node/hostNetwork components.
8. Account for CronJobs/Jobs, autoscaling, rolling upgrades, and new Pods with new labels.
9. Determine who may edit Pod/Namespace labels and NetworkPolicies; apply RBAC/admission.
10. Prepare tests from **representative client Pods** and a policy rollback method via GitOps.

A namespace with ten microservices and no service dependency map **should not suddenly receive bidirectional default-deny**.

### 17.2. Phase 1 — Designing a minimal allow matrix

Example:

| Source | Destination | Protocol/port | Required? | Evidence of need |
|---|---|---|---|---|
| storefront frontend | orders-api | TCP 8080 | Yes | Direct API requests |
| orders-api | managed database | TCP 5432 | Yes | DB connection pool |
| orders-api | CoreDNS/NodeLocal resolver | UDP/TCP 53 | Yes if using DNS | Resolver config inside Pod |
| observability scraper | orders-api metrics | TCP 9090 | Yes per operations | Prometheus scrape config |
| orders-api | external payment API | TCP 443 to approved targets | Yes when processing payments | Egress inventory |
| debug unknown | orders-api | TCP 8080 | No | No approved need |
| orders-api | any Internet | Any | No | Least privilege |

Do not insert a policy allowing `0.0.0.0/0` “to avoid management overhead” if the goal is restricting egress. Account for actual operational needs so you don't accidentally strip telemetry, DNS, certificates, or token refreshes.

### 17.3. Phase 2 — Starting with a canary workload

Instead of applying `podSelector: {}` to the whole namespace:

1. Pick a low-risk stateless Deployment in staging.
2. Ensure the Pod template has stable dedicated labels, e.g., `app=orders-api` and a canary label when suitable.
3. Write minimal allow ingress/egress based on the dependency map.
4. Apply isolating policies **only to the canary Pod** and test new connections.
5. Test both allowed and disallowed traffic.
6. Monitor HTTP error rate, latency, DNS failures, retries, Pod readiness, restarts.
7. Expand across replicas/namespaces once results are stable.

**Warning:** If a policy selects by a canary label that users can edit, do not treat it as a permanent security boundary. Canary here is a blast-radius-reduction method for rollout, not a substitute for RBAC/admission.

### 17.4. Phase 3 — Preparing allows before isolating

To minimize downtime, one approach is:

1. Create **allow policies** with appropriate peers/ports for the target workload.
2. Verify selectors are accurate and not overly broad.
3. Create isolating `Ingress`/`Egress` policies as planned.
4. Test immediately once policies are synced by the CNI.

**However**, the moment a NetworkPolicy has `policyTypes: [Ingress]` and contains allow rules, it **already makes the Pod ingress-isolated** for that direction—without waiting for a default deny to appear. Pre-creating an allow policy can **immediately alter traffic** by dropping unlisted sources.

Therefore, the workflow **cannot assume applying an allow first is a no-op**. You need staging tests/traffic inventory/canary and a complete allow set ready from the moment the very first policy selects the Pod. Some CNIs have extended audit/dry-run modes, though those are not standard Kubernetes NetworkPolicy features; if using them, read implementation docs and test thoroughly.

### 17.5. Phase 4 — Deploying via manifest review/GitOps

Example steps, **executed only in an approved context**:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-networkpolicy.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-networkpolicy.yaml

# Only after change approval:
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply -f approved-networkpolicy.yaml
```

`kubectl diff` may return exit code 1 when differences exist; dry-run only checks admission/schema and **does not test the packet path**. With GitOps, ensure the manifest in the source of truth is updated, avoiding manual operator edits that the controller reverts.

### 17.6. Phase 5 — Testing both positive and negative cases

Do not test only **allowed** requests:

- **Positive test:** frontend connects to API TCP 8080 successfully.
- **Negative test:** intruder/unauthorized namespace **cannot** connect to API.
- **Wrong-port test:** frontend cannot access ungranted ports.
- **Egress test:** API calls DB/DNS properly, but cannot call unapproved external targets.
- **Cross-namespace test:** other team namespaces cannot cross the boundary.
- **Service path test:** call PodIP and Service DNS/VIP, distinguishing NAT/DNS paths.
- **Rollout test:** new Pods with new labels/on new Nodes still enforce the policy accurately.

**Do not** run negative tests against production sensitive data using requests that mutate business state. Use read-only test/health endpoints and approved test permissions.

### 17.7. Phase 6 — Monitoring and auditing

Measure:

- NetworkPolicy enforcement/flow drop metrics if provided by the CNI.
- DNS timeouts, lookup latency/errors.
- Request timeouts/5xx, connection resets, and retry rates.
- Deployment Ready/Available status, Pod restarts, HPA scale events.
- Cross-node/zone connectivity and endpoints/Service data path.
- CNI agent health, policy sync/reconcile errors.
- Change audits for Pod/Namespace labels, policy create/update/delete.

**Do not assume Kubernetes has a built-in standard `networkpolicy_denied_total` metric**; metric names and tracing depend on the plugin. Flow data can contain internal IPs or metadata, requiring access/retention controls.

### 17.8. Phase 7 — Safe rollback

If a policy causes an outage:

1. Identify the policy/version causing the change and the actual Pod scope.
2. If time and safety permit, add the **exact missing rule** in the manifest.
3. If rollback is needed to restore service, apply the previously approved policy version; log security impact for audit.
4. Test allowed/disallowed traffic after rollback.
5. Investigate why the traffic dependency was missed and update tests/inventory.

**Deleting a policy does not always mean traffic returns to being restricted**: if no other policy selects the Pod in that direction, it returns to **non-isolated** under standard NetworkPolicy. An unplanned rollback can widen the access surface.

Conversely, if another policy still selects the Pod with a narrower allow set, deleting one allow policy can **tighten** traffic further. Recompute the **union** before deleting.

### 17.9. Go/No-go checklist

| Check item | Go when | No-go when |
|---|---|---|
| CNI | Enforcement verified on a path similar to production | Only API object seen, no traffic tests |
| Traffic inventory | Sources/destinations/protocols/ports and owners clear | DNS/DB/telemetry dependencies unknown |
| Selectors | Pod/Namespace labels stable and controlled | Users can freely apply trusted labels |
| Allow rules | Not overly broad, no core dependencies missing | An empty `- {}` rule accidentally allows all |
| Test plan | Positive/negative, PodIP, DNS/Service, cross-namespace | Only a single successful curl |
| Observability | Metrics/logs/error rates and responders ready | Cannot view CNI drops/Pod readiness |
| Rollback | Impact of removing/restoring policy understood; GitOps synced | Planning to delete all policies in namespace |
| Scope | Canary/staging first, change approved | Cluster/namespace-wide production default deny without inventory |

### 17.10. Policy as code and long-term testing

When a new app version adds an external dependency, existing NetworkPolicies can cause the new rollout to fail even if the code is valid. Therefore:

- Update the dependency map and policies **alongside application changes**.
- Write integration tests proving essential traffic paths work.
- Use linters/manifest validation and review selector logic.
- Test policies in staging with a CNI as close to production as possible.
- Detect drift between GitOps desired state and live policy labels.
- Maintain ownership documentation, exceptions, and expiration dates for temporary allows.

This turns NetworkPolicy into part of **desired state**, rather than untraceable hand-edited firewall rules.

## 18. Real-world scenarios to analyze

### 18.1. Scenario A — API ingress allows it, yet frontend still times out

In namespace `shop`:

```text
Policy api-from-frontend:
  selects API, Ingress, allows frontend TCP 8080

Policy frontend-default-deny-egress:
  selects frontend, Egress, egress=[]
```

Frontend calling API PodIP:8080 directly times out.

**Explanation:** API ingress allows it, but frontend is **egress-isolated** and has no rule for this connection. To restore properly:

1. Inspect all policies selecting frontend for Egress.
2. Add an allow `to: podSelector app=api` TCP 8080 **in the frontend namespace**.
3. Open a new connection and check both directions.

**Do not** create a second allow-all ingress policy on the API; that widens destination access without fixing egress properly.

### 18.2. Scenario B — A NetworkPolicy named deny exists, yet intruder still gets in

Two policies select the API:

```yaml
# Policy A
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress: []

---
# Policy B
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - {}
```

**Explanation:** Policy B contains an **unrestricted** ingress rule, allowing all inbound traffic within NetworkPolicy scope. Policy A does not override it.

**Resolution:** identify Policy B's owner and purpose, review impact before replacing/deleting. If only `frontend:8080` is needed, change Policy B to a narrow allow and test. Do not add another “super-deny” policy with a higher-priority-sounding name.

### 18.3. Scenario C — Cross-namespace overly broadened by YAML indentation

Goal: only frontend Pods in namespaces labeled `team=storefront` may call the API.

Current YAML:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        team: storefront
  - podSelector:
      matchLabels:
        app: frontend
```

This is **OR**:

```text
All Pods in namespace team=storefront
OR
frontend Pods in the policy's namespace
```

This allows more sources than requested. Fix by putting **both selectors in the same peer**:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        team: storefront
    podSelector:
      matchLabels:
        app: frontend
```

And check who is allowed to edit `team=storefront`/`app=frontend` labels to prevent trust spoofing.

### 18.4. Scenario D — Default deny egress causes DNS errors across the whole app

A team applies:

```yaml
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: []
```

Afterward, the API reports `UnknownHostException` or `no such host`.

**Analysis:**

- DNS is Pod **egress**, which has been isolated.
- Before calling the database, the client needs the resolver.
- `/etc/resolv.conf` may point to the CoreDNS Service IP or NodeLocal DNSCache.
- The DNS allow rule must target the **actual resolver** on UDP/TCP 53 per enforcement path.

Do not resolve with `egress: - {}` unless approved as a temporary full egress opening with a runbook back to least privilege.

### 18.5. Scenario E — Policy has an app selector, yet a new rollout bypasses it

Before:

```text
Deployment app=payments
NetworkPolicy podSelector app=payments
```

After changing the template:

```text
New Pods app=payments-v2
NetworkPolicy still selects app=payments
```

The new Pods may **no longer be selected by this policy**, changing their isolation state. Without another policy, traffic can become wider than intended.

This is why labels used for NetworkPolicy should be a **stable contract reviewed alongside the workload**. Check actual Pod labels across ReplicaSets during rollouts rather than assuming from the Deployment object's labels.

### 18.6. Scenario F — Traffic from Node still enters despite default deny

In a cluster with ingress default deny on the API, a health check originating from the Node still receives a response.

This **does not necessarily prove NetworkPolicy is ignored**. Some paths from the Node running the Pod or `hostNetwork` traffic have CNI-specific semantics/exceptions. Check:

- Is the actual source the Node, a regular Pod, or a `hostNetwork` Pod?
- What paths do kubelet probes, LB health checks, or sidecar proxies take?
- Does the CNI/enforcement engine have separate host policies?
- Is the intended policy protecting Pod-to-Pod traffic rather than all host traffic?

If you need to block/trust Node-origin traffic, use appropriate host firewalls/Node policies/admission and the platform team's runbook.

### 18.7. Scenario G — Calling Pod IP works, calling Service ClusterIP fails

Frontend has egress allow to Pod `app=orders-api` TCP 8080 and API ingress allows frontend TCP 8080. Direct connection to PodIP:8080 succeeds. Yet calling `orders-api.shop.svc:80` fails.

Possibilities:

- Missing DNS egress allow to the actual resolver.
- Wrong Service selector/EndpointSlice/targetPort.
- CNI enforces NetworkPolicy differently on the Service VIP/NAT path than the direct Pod path.
- Cluster Service dataplane/kube-proxy replacement is failing.
- App requires a different Host/TLS when called via Service name.

**Do not conclude the Pod selector policy is wrong** if the direct path already proved frontend→backend is allowed. Isolate DNS, ClusterIP, PodIP, targetPort, and dataplane to pinpoint the issue.

### 18.8. Scenario H — `ipBlock` rule for public clients does not work

An API behind a LoadBalancer Service has an ingress NetworkPolicy:

```yaml
from:
  - ipBlock:
      cidr: 198.51.100.0/24
```

Yet clients in this CIDR are still blocked, or other sources get in.

Check:

- Does the external LB proxy/SNAT or passthrough?
- Is `externalTrafficPolicy` Cluster or Local?
- Does the backend/CNI see the client IP or the Node/LB IP?
- Does NetworkPolicy apply before/after NAT?
- Are there `hostNetwork`/Node path exceptions?
- Are cloud firewalls and LB allowlists enforcing properly?

**Do not add `0.0.0.0/0` to mask the problem**. For public ingress, ACLs/rate-limits/TLS/auth at the LB/Gateway are generally more reliable and clearer in responsibility than an `ipBlock` relying on source IPs that may be NATted.

### 18.9. Scenario I — A CNI accepts policy without enforcing it

On a default `kind` lab, a default-deny NetworkPolicy is saved by the API server, yet `intruder` still connects to the API.

The right conclusion **is not immediately that the policy YAML is wrong**. Verify whether the CNI supports Kubernetes NetworkPolicy. If not, that behavior is expected. To practice enforcement, use a prepared lab with a supporting CNI.

Do not run commands to delete the current CNI, install another plugin, or change kube-proxy on a shared cluster. **NetworkPolicy is a contract between the API and the dataplane.**

### 18.10. Scenario J — A metrics allow policy also opens HTTP

Policy:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
      - podSelector:
          matchLabels:
            app: monitoring
    ports:
      - port: 8080
        protocol: TCP
      - port: 9090
        protocol: TCP
```

The team expects frontend on 8080 only and monitoring on 9090 only, but actually **both sources are allowed on both ports**.

Fix into **two ingress rules**, each pairing the corresponding peer with its own port. This is a classic example of **OR within peers, OR within ports, AND between the two sets**, easily creating a Cartesian product if combined unintentionally.

### 18.11. Scenario K — An old gRPC connection keeps working after tightening policy

An operator adds egress deny, yet a previously opened gRPC channel continues sending data briefly.

This may be due to **flow/conntrack state** or how the CNI handles existing connections. Do not use old connections as proof the policy is not enforced. Instead:

1. Check policy/agent health.
2. Open a **new connection** from the source Pod after rules converge.
3. Inspect CNI flow logs if available and permitted.
4. Assess impact if you want to tear down active sessions — that is an operational action requiring approval.

### 18.12. Scenario L — Service mesh rollout fails after deny egress

An app has a sidecar proxy and certificate rotation. After allowing egress only to the database, new Pods become Ready slowly or lose mTLS certificates.

The cause may be that the policy blocked:

- Mesh control-plane/identity issuer.
- DNS or xDS/service discovery.
- Certificate refresh/secret manager.
- Telemetry endpoint.

Map out the **real flows of a Pod with a sidecar**, not just business flows in application source code. Still, do not open all egress just to “make the mesh work”; add exact allows and verify.

### 18.13. Scenario M — Internet egress appears blocked yet the host still reaches outside

NetworkPolicy selects an egress-deny Pod. A process running on the Node host still calls the Internet successfully.

**No contradiction:** NetworkPolicy selects Pods, not automatically blocking all Node traffic. If Node-wide egress restriction is required, use corresponding firewalls/VPC ACLs/host networking policies.

### 18.14. Scenario N — Copying a policy across clusters breaks production

Cluster A uses CoreDNS Pods in `kube-system` with label `k8s-app=kube-dns`. Cluster B uses NodeLocal DNSCache, a different resolver IP, and a CNI with a different enforcement path.

Copying Cluster A's DNS egress policy verbatim to B does not guarantee DNS will work. You must:

- Check CNI implementation and version.
- Check resolver inside each Pod.
- Inspect real CoreDNS/NodeLocal DNS/host paths.
- Test PodIP/Service VIP and fresh DNS queries.
- Manage policies via templates parameterized per environment with tests.

**A portable API does not guarantee a specific DNS/host-network manifest is portable across every topology.**

## 19. Common misconceptions

**Wrong:** “NetworkPolicy ingress is Kubernetes Ingress for HTTP from the Internet.”  
**Right:** Ingress in NetworkPolicy is **traffic entering a Pod**, including from other Pods in the same namespace.

**Wrong:** “NetworkPolicy egress is the response to an ingress request.”  
**Right:** Egress is **traffic initiated from the policy-selected Pod going outward**; responses for allowed connections follow connection-tracking semantics and do not constitute a separate new connection.

**Wrong:** “A Pod must have both an ingress and an egress policy to become isolated.”  
**Right:** Both directions are **independent**; a policy selecting the Pod for Ingress makes it ingress-isolated, and similarly for Egress.

**Wrong:** “Just writing `kind: NetworkPolicy` blocks all traffic for the Pod.”  
**Right:** Effect depends on `podSelector`, `policyTypes`, allow rules, and **CNI enforcement**.

**Wrong:** “A policy named `default-deny` always beats other allow policies.”  
**Right:** Standard NetworkPolicy has **additive allows**, with no deny priority by name or order.

**Wrong:** “`ingress: []` and `ingress: - {}` both mean deny.”  
**Right:** `[]` has no allow rules; `- {}` is an unrestricted allow rule.

**Wrong:** “`podSelector: {}` at the policy level selects all Pods in all namespaces.”  
**Right:** It selects only **all Pods in the policy's namespace**.

**Wrong:** “`podSelector` inside `from` does not restrict namespaces.”  
**Right:** Without `namespaceSelector` in the same peer, it selects Pods **in the same namespace as the NetworkPolicy**.

**Wrong:** “Two separate peers, one `namespaceSelector` and one `podSelector`, mean AND.”  
**Right:** Two peers are **OR**; for AND, place both selectors **in the same peer**.

**Wrong:** “One rule with frontend/monitoring and ports 8080/9090 pairs each source with its respective port.”  
**Right:** Each source can match each port; you need **two separate rules** to restrict peer/port pairs.

**Wrong:** “Allowing frontend on ingress means frontend can only call the API.”  
**Right:** It only restricts inbound traffic to **the API**; to restrict frontend outbound traffic, add an **egress policy selecting frontend**.

**Wrong:** “Allowing egress to the DB is enough even when the DB is ingress-isolated.”  
**Right:** When both relevant directions are isolated, **source egress and destination ingress** must both allow.

**Wrong:** “A default-deny egress policy does not affect DNS.”  
**Right:** DNS queries are outbound traffic; you must allow the right resolver, often both UDP/TCP 53.

**Wrong:** “Allowing CoreDNS Pods is always enough on every cluster.”  
**Right:** NodeLocal DNSCache/resolver/Service NAT/CNI semantics vary; verify the real setup.

**Wrong:** “NetworkPolicy has built-in `serviceSelector` or FQDN domain fields.”  
**Right:** Standard API focuses on Pod/Namespace selectors, `ipBlock`, protocol/port; other features are extension/provider-specific.

**Wrong:** “Allowing `ipBlock` to ClusterIP always works like a Service selector.”  
**Right:** NAT/enforcement order can vary; selecting backend Pods by labels is usually better for internal traffic.

**Wrong:** “NetworkPolicy always sees the real client source IP behind a LoadBalancer.”  
**Right:** LB/Node may SNAT; `externalTrafficPolicy` and dataplane affect this, so test it.

**Wrong:** “Standard NetworkPolicy protects all `hostNetwork`, Node, and Kubernetes control-plane traffic equally.”  
**Right:** There are exceptions and implementation differences; supplementary host firewalls/Node policies are needed.

**Wrong:** “Having a NetworkPolicy object means packets are already blocked.”  
**Right:** The API only stores desired state; the CNI/NetworkPolicy engine must enforce it in the dataplane.

**Wrong:** “HTTP 403 error proves NetworkPolicy is rejecting.”  
**Right:** HTTP 403 usually comes from app/proxy/auth; L3/L4 NetworkPolicy typically drops/produces no HTTP response.

**Wrong:** “No one can spoof `app=frontend`, so the policy acts as user authentication.”  
**Right:** Labels require RBAC/admission protection; applications still need authn/authz.

**Wrong:** “Adding an allow policy before default deny does not affect traffic.”  
**Right:** An allow policy selecting a Pod in that direction **also activates isolation in that direction**; non-matching traffic can be blocked immediately.

**Wrong:** “Deleting a policy to roll back is always safer.”  
**Right:** It can return a Pod to non-isolated and **widen access**; review the full allow set when rolling back.

## 20. Questions and exercises

### Exercise 1 — Explaining both directions

Pod A makes a TCP call to Pod B. Both A and B have NetworkPolicies:

```text
A: egress-isolated
B: ingress-isolated
```

Answer:

1. Which policies must allow in order to **open a new connection** from A to B?
2. If A allows egress while B denies ingress, what happens?
3. If B allows ingress while A denies egress, what happens?
4. Why isn't return traffic of an allowed connection treated simply as a new outbound request needing a random source-port whitelist?

### Exercise 2 — Determining isolation state

In namespace `payments`, there are four Pods:

```text
Pod api          labels app=api
Pod frontend     labels app=frontend
Pod worker       labels app=worker
Pod debug        labels app=debug
```

Policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ingress-api
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress: []
```

Make a table for each Pod: ingress-isolated? egress-isolated? If an egress policy selecting `frontend` is added, which state changes?

**Hint:** The policy selects **API**, and does not automatically select `frontend` just because `frontend` initiates requests.

### Exercise 3 — `policyTypes` defaulting rules

Compare:

```yaml
# A: explicit Ingress only
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress: []

# B: explicit Egress only
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: []

# C: both explicit
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
```

Identify the isolation directions of A/B/C. Why should `policyTypes` not be left empty when designing default deny egress for a production namespace?

### Exercise 4 — Empty list trap

Which snippet is deny-all ingress? Which is allow-all ingress?

```yaml
# A
ingress: []

# B
ingress:
  - {}

# C
ingress:
  - ports:
      - protocol: TCP
        port: 8080
```

Explain why C **does not** restrict source peers, and why all three rules must be read **alongside `policyTypes`/`podSelector`**.

### Exercise 5 — Computing the union of two NetworkPolicies

Two policies select `app=api`:

```text
Policy A: allow app=frontend TCP 8080
Policy B: allow app=monitoring TCP 9090
```

Mark which traffic is allowed by ingress NetworkPolicy:

| Source | Port | Allowed? |
|---|---:|---|
| frontend | 8080 | ? |
| frontend | 9090 | ? |
| monitoring | 8080 | ? |
| monitoring | 9090 | ? |
| unknown | 8080 | ? |

If a policy `ingress: []` selecting API is added, does the table change? Why?

### Exercise 6 — OR vs. AND in peers

Find the logic error:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        team: security
  - podSelector:
      matchLabels:
        app: scanner
```

The requirement is “only scanner Pods in namespace `team=security`.” Rewrite the correct YAML. Explain **why two `-` items under `from` create OR** and moving the selectors into the same peer creates AND.

### Exercise 7 — Cross-namespace policy

Given:

```text
namespace frontend-team: Pods app=web
namespace orders-team: Pods app=orders-api
```

Write **two NetworkPolicies**:

1. In `orders-team`: ingress allowing only `frontend-team` `app=web` to TCP 8080.
2. In `frontend-team`: egress allowing only `app=web` to call `orders-team` `app=orders-api` TCP 8080.

Remember to declare `namespaceSelector` and `podSelector` **in the same peer**. If the frontend Pod also needs DNS, what must be added?

### Exercise 8 — Opening only exact ports

The API has HTTP port 8080 and metrics port 9090. Frontend may only call HTTP; monitoring may only scrape metrics. Write two ingress rules (without using one rule with both sources/both ports that widens access).

Review Service port 80/`targetPort` 8080, then explain why you cannot look only at the Service port when checking backend ingress NetworkPolicy.

### Exercise 9 — DNS egress

A Pod is egress-isolated and only allows DB TCP 5432. The app reports `UnknownHostException`.

1. Where is the Pod sending DNS queries?
2. What does `/etc/resolv.conf` tell you?
3. Why are both UDP and TCP 53 usually needed?
4. When might the pattern selecting `kube-system`/`k8s-app=kube-dns` be insufficient?
5. How do you check whether the failure is in DNS or the TCP connection to the DB?

### Exercise 10 — `ipBlock` and NAT

A LoadBalancer Service forwards traffic to a Pod; the Pod's ingress NetworkPolicy allows `198.51.100.0/24`, yet a client with an IP in that range still times out.

List the causes: source IP changed at LB/Node, `externalTrafficPolicy`, NAT/enforcement order, Node host path, firewall/security group, and CNI. Why shouldn't you immediately open `0.0.0.0/0`?

### Exercise 11 — Selectors and spoofed labels

A team relies on `app=trusted-client` to open TCP to a database. Developers in other namespaces have permission to create Pods and edit namespace labels.

Evaluate:

- Does the peer selector select by namespace or Pod?
- Who can set/edit the labels the policy trusts?
- What RBAC, admission, and network segmentation are needed?
- Why does the database still need separate TLS/authn/authz?

### Exercise 12 — Unenforced CNI

On `kind`:

```text
kubectl apply -f deny.yaml => success
kubectl get networkpolicy => shows resource
frontend -> API still succeeds
```

Outline a procedure to distinguish:

1. Policy does not select the right Pod.
2. Another policy allows traffic.
3. CNI lacks NetworkPolicy enforcement.
4. Old connections still retain state.
5. Traffic from Node/hostNetwork takes a special path.

Why must you not conclude the lab succeeded solely from `kubectl get networkpolicy`?

### Exercise 13 — HTTP symptoms

When policy denies ingress, the client gets a timeout. After allowing, the client gets HTTP 403.

- What issues can a timeout suggest?
- What does HTTP 403 mean at the application layer?
- Why are authn/authz and NetworkPolicy two separate layers?
- Which negative tests must be kept to avoid opening the network too broadly?

### Exercise 14 — `policyTypes` when adding fields

A policy initially manages only ingress. Later a PR adds an `egress` block without reviewing `policyTypes`. Analyze:

- Which directions will be isolated under the new configuration?
- When `policyTypes` is explicitly written, does adding `egress` automatically enable egress isolation?
- Why do schema tests/manifest diffs help prevent unintended behavior changes?

### Exercise 15 — Named port and `endPort`

The API Pod declares port:

```yaml
ports:
  - name: web
    containerPort: 8080
```

Write an ingress allow for TCP to named port `web`, then compare it with allowing TCP 8080. Next, write a rule for TCP 8000–8010 using `endPort` and state the CNI support conditions that must be verified.

### Exercise 16 — NetworkPolicy in a StatefulSet

A database StatefulSet has `app=db` Pods, each using a headless Service for replication. Operations applies namespace-wide ingress deny and allows app TCP 5432 to `db`, forgetting **inter-Pod replication ports** and DNS discovery.

List the missing flows that could break quorum/replication. Why shouldn't you force-delete/recreate Pods with PVCs “to retry” before checking policies?

### Exercise 17 — Egress for cert/token refresh

An app uses a service mesh and fetches short-lived tokens from a provider. After egress deny, running Pods may work temporarily, while new Pods fail to bootstrap/refresh certificates.

List the DNS, control-plane, certificate authority, secret manager, and telemetry endpoints that need to be inventoried. Why does an active old connection not prove the policy allows **opening a new session**?

### Exercise 18 — Rollback approach

A new policy causes frontend timeouts. A developer wants to run `kubectl delete networkpolicy default-deny` immediately.

Explain two possibilities:

- If no other policy selects frontend for Egress, frontend may revert to **non-isolated**, opening outbound access.
- If other policies with narrow allowlists still select frontend, deleting one policy does not necessarily open everything.

Propose a rollback with approval, source control, positive/negative tests, and auditing.

### Exercise 19 — Conditional lab exercise

Complete Stages A–F of section 15:

1. Verify baseline PodIP:8080 works from `frontend` and `intruder`.
2. Apply `api-deny-ingress`; test new connections.
3. Apply `api-allow-frontend`; compare `frontend` and `intruder`.
4. Apply `frontend-deny-egress`; verify `frontend` is blocked despite API ingress allow.
5. Apply `frontend-allow-egress-api`; verify `frontend` recovers.
6. Apply `default-deny-both` to the lab namespace; explain why previous allows remain effective.
7. Test DNS queries and compare direct PodIP vs. Service DNS.
8. Record CNI/version/context and conclude enforcement only with packet-test evidence.
9. Delete only the lab resources and do not delete shared CNIs/clusters.

### Exercise 20 — Designing policies for a three-tier application

Design:

```text
web -> api -> db
api -> DNS
monitoring -> api:9090
unknown -X-> api
web -X-> db
db -X-> Internet
```

Requirements:

- Write each NetworkPolicy in **the exact namespace of the selected Pods**.
- Use ingress/egress in the appropriate directions, without relying on Service names.
- Establish least privilege for `web`/`api`/`db` and allow DNS to the real resolver.
- Separate metrics from public HTTP.
- Add rule pairs when both source and destination are isolated.
- Explain what traffic from Node/hostNetwork and external LB still needs separate checking.
- Draw a positive/negative test matrix.

**Goal:** Know how to identify **which objects a policy selects** and **which direction it applies to** before writing each allow rule.

## 21. Verification checklist before marking complete

A NetworkPolicy deployment should only be considered successful after verifying **desired state + traffic enforcement + business behavior**:

| Question | Appropriate evidence |
|---|---|
| Does a CNI/engine enforce NetworkPolicy? | Config/agent status and real deny/allow tests on the path |
| Is the policy placed in the right namespace? | Metadata and ownership |
| Does `spec.podSelector` select right current and future Pods? | Actual Pod labels, ReplicaSet/Deployment templates |
| Does `policyTypes` match the right direction? | Explicit Ingress/Egress declarations |
| Has default deny avoided turning into allow-all via `- {}`? | Manifest review and validation |
| Are peer OR/AND conditions accurate? | Compare YAML structure, selector matrix |
| Are ports/protocols the right destination ports? | Pod named ports, `targetPort`, TCP/UDP |
| Do multiple additive policies open unintended access? | Audit all NetworkPolicies selecting the Pod |
| Do both source egress and destination ingress allow? | Positive test from real client |
| Is ungranted traffic genuinely blocked? | New negative test with unallowed Pod/port |
| Has DNS egress been inventoried and tested? | `/etc/resolv.conf`, UDP/TCP 53, resolver health |
| Have Service/NAT paths been tested separately from PodIP? | Test PodIP, ClusterIP, Service DNS |
| Have Node/hostNetwork/health check traffic been reviewed? | CNI/runbook and special path tests |
| Are cross-namespace labels reliably governed? | Namespace labels, RBAC, admission |
| Is application-layer security still protected? | TLS/authn/authz/secret management |
| Do new Pods during rollout/autoscale get covered properly? | Test new revisions and other Nodes |
| Are observability and rollback in place? | Metrics/logs, GitOps revisions, change process |
| Are out-of-scope workloads/namespaces unaffected? | Owner inventory and post-change checks |

If you only have `kubectl apply succeeded` without **verified negative tests on an enforcing CNI**, the accurate status is **policy stored in the API**, not yet sufficient to conclude network isolation is active.

## 22. Summary

**NetworkPolicy ingress and egress are two independent control directions.** Ingress limits **who can connect into selected Pods**; egress limits **where selected Pods can connect out to**. A Pod becomes *ingress-isolated* or *egress-isolated* when there is a NetworkPolicy **in the Pod's namespace** with a matching `spec.podSelector` and `policyTypes` including that direction. If no policy selects a Pod for a direction, the Pod is **non-isolated** in that direction by default under standard NetworkPolicy.

Policies **have no explicit deny priority**: allow rules across all policies selecting a Pod are **unioned**. `ingress: []`/`egress: []` grant no allow rules; conversely, `ingress: - {}`/`egress: - {}` can open that entire direction. In peer rules, **`namespaceSelector` + `podSelector` in the same item is AND**, while separate `from`/`to` items are OR. For a new connection between two Pods isolated in their respective directions, **both source egress and destination ingress must allow**.

Standard NetworkPolicy does not select Services by name, does not natively inspect HTTP/JWT/FQDN, and does not guarantee protection for all Node/hostNetwork traffic. DNS, Service VIP/NAT, NodeLocal DNSCache, source IPs behind LoadBalancers, and dual-stack must be verified against the **actual CNI/dataplane**. In particular, **successfully applying a NetworkPolicy through the Kubernetes API does not mean traffic is blocked** if the CNI lacks or has not enabled enforcement.

Safe operation follows **inventory network flows → verify CNI → write minimal allows → test ingress and egress independently → verify DNS/Service paths → negative tests → monitor/rollback**. Combining NetworkPolicy with RBAC, admission, TLS/authn/authz, firewalls, and GitOps reduces lateral movement, prevents unintended outages, and maintains a **verifiable desired state** for Kubernetes workloads.
