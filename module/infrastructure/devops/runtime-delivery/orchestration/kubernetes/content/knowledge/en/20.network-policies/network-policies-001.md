# Connection Allow Model by Pod, Namespace, and Address Range

Suppose a Kubernetes cluster has three application groups: `frontend` handles user requests, `payments` processes transactions, and `analytics` reads aggregated data. All three groups may run in the same cluster, but **not every Pod should connect arbitrarily to every other Pod**. In particular, the `payments` database should only accept connections from the authorized API; an unrelated batch job should not directly access the database port.

Kubernetes provides the **NetworkPolicy** API to describe **allowed** network connections for a group of Pods, based on **Pod** labels, **namespace** labels, and/or **IP address ranges**. However, NetworkPolicy is not a traditional host firewall with an ordered list of allow and deny rules processed sequentially. The core model is:

> **A Pod that is not isolated in a given direction is not restricted by NetworkPolicy in that direction. Once a Pod is isolated, the allowed connections are the union of all applicable allow rules, with no high-priority “deny” rule in standard NetworkPolicy.**

This leads to three distinct concerns:

1. **Selecting protected Pods:** a `NetworkPolicy.spec.podSelector` specifies **the target Pods belonging to the same namespace as the NetworkPolicy itself**.
2. **Selecting allowed sources/destinations:** an `ingress.from` or `egress.to` rule can use `podSelector`, `namespaceSelector`, `ipBlock`; placing them in the same item vs. different items has **different AND/OR semantics**.
3. **Enforcing the policy on real traffic:** requires a **CNI/dataplane that supports NetworkPolicy**, and the outcome also depends on Service routing, DNS, NAT, existing connections, and other network mechanisms.

This lesson belongs to the **NetworkPolicy** chapter of the Kubernetes module covering Pod, Deployment, Service orchestration, networking, storage, scheduling, RBAC, and autoscaling. The goal is to build a network model that can be explained, verified, and safely operated according to desired state—not just writing YAML that looks like a firewall.

After completing this lesson, you can:

- Accurately explain the **isolation** mechanism for `Ingress` and `Egress` along with the meaning of **additive allow rules**.
- Write policies that select the right Pods in the policy's namespace, allowing clients by Pod label, namespace label, or the intersection of both.
- Correctly read **AND/OR** relationships in `from`/`to` structures and when multiple NetworkPolicies select the same Pod.
- Use `ipBlock.cidr`/`except` for appropriate IP ranges without confusing it with Pod identity control.
- Understand why DNS, Service, Ingress/Gateway, and RBAC are independent layers that must be checked together.
- Practice a Pod/namespace allowlist in **new lab namespaces** without changing production policies.
- Diagnose `Connection timed out`, failed DNS lookups, Pods without endpoints, unenforced policies, or mismatched ports/selectors.

## 1. What does NetworkPolicy protect?

**NetworkPolicy** is a Kubernetes API object belonging to **a single namespace**. It selects Pods by labels and then describes traffic allowed to go **into the Pod** (`Ingress`) and/or **out of the Pod** (`Egress`). Standard policies focus on network/transport-layer connections such as IP, TCP, UDP, and SCTP when supported by the environment.

~~~mermaid
flowchart LR
    A["Pod frontend"] -->|"TCP 8080"| S["Pod orders-api"]
    B["Other batch Pod"] -.->|"Not in allowlist"| S
    C["Pod in trusted namespace"] -->|"Matching label/namespace"| S
    NP["NetworkPolicy selecting orders-api"] -->|"Selects protected Pod"| S
    NP -->|"Allows via from/ports"| A
    NP -->|"Allows via namespace"| C
~~~

The arrows in the diagram represent **policy intent**. Actual traffic is only blocked if the cluster's network plugin/dataplane **implements NetworkPolicy**. The API server accepting `kind: NetworkPolicy` does not prove the cluster is blocking connections.

### 1.1. What standard NetworkPolicy can do

| Requirement | Can be expressed via standard NetworkPolicy? | Example |
| --- | --- | --- |
| Select a group of protected Pods | **Yes** | `spec.podSelector.matchLabels.app: orders-api` |
| Allow Pod sources in the same namespace | **Yes** | `ingress.from[].podSelector` |
| Allow Pods from namespaces with specific labels | **Yes** | `namespaceSelector` combined with `podSelector` |
| Allow IP ranges | **Yes**, with caveats about NAT/Pod IP | `ipBlock.cidr` and `except` |
| Restrict TCP/UDP ports | **Yes** | `protocol: TCP`, `port: 8080` |
| Isolate ingress or egress | **Yes** | `policyTypes: [Ingress]`, `ingress: []` |
| Reject a connection with a high-priority deny rule | **No** in standard NetworkPolicy API | No rule ordering with `action: Deny` |
| Select HTTP path, hostname, JWT claim | **No** | Requires Layer 7 Gateway/Ingress/authorization |
| Enforce ServiceAccount identity at the HTTP layer | **No** | Requires identity/authn/authz or other CNI features |
| Filter FQDN using `toFQDNs` | **No** in standard Kubernetes NetworkPolicy | May be a CNI-specific extension |
| Protect node/hostNetwork in all scenarios | **Not guaranteed by standard API** | Depends on CNI and node configuration |

**NetworkPolicy does not replace TLS, mTLS, authentication, or authorization.** It restricts the scope of traffic that can reach a Pod, but does not prove the caller is authorized to read business data or perform transactions.

### 1.2. NetworkPolicy and Service have different roles

- **Service/EndpointSlice:** publishes a logical name/port and a dynamic set of backend Pods.
- **NetworkPolicy:** specifies which traffic is **allowed to/from Pods** by selectors/IP/ports.
- **Ingress/Gateway:** receives/routes inbound traffic by listener, HTTP host/path/TLS depending on the implementation.
- **RBAC:** controls which identities can call the **Kubernetes API**, not permission to send HTTP between arbitrary Pods.

The existence of a `ClusterIP` Service, DNS returning an IP, and an EndpointSlice having two Ready Pods **does not mean** NetworkPolicy allows clients to reach them. Conversely, NetworkPolicy allowing a client does not automatically give a Service endpoints or make the backend application listen on the right port.

## 2. Default model: non-isolated means not restricted by NetworkPolicy

An important point: if a Pod **is not selected by any NetworkPolicy to isolate ingress**, then traffic into that Pod **is not restricted by standard NetworkPolicy for ingress**. The same applies to egress.

This model differs from the assumption that “not writing an allow rule means everything is blocked.”

### 2.1. Isolating ingress

Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-orders-ingress
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
~~~

Whichever namespace the policy is created in, `spec.podSelector` selects **Pods with `app=orders-api` in that namespace**. Other Pods in the namespace are not automatically selected by this policy.

For the selected Pods:

- `policyTypes: [Ingress]` establishes **ingress isolation**.
- `ingress: []` provides no allowed ingress rules.
- If **no other NetworkPolicy grants additional ingress permissions** for that Pod, ingress traffic governed by NetworkPolicy is blocked according to the standard model.
- **Egress traffic from that Pod is not isolated** by this policy.

**Do not call this a high-priority “deny rule.”** If another policy selects the same Pod and allows a source, that source can enter because rules are combined via union.

### 2.2. Isolating egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-orders-egress
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress: []
~~~

For the selected Pods, this policy isolates **outbound** traffic under NetworkPolicy. Without any other allow rules, the Pod may be unable to call DNS, external APIs, databases, or internal Services.

**Ingress isolation and egress isolation are two independent directions.** A policy with only `Ingress` does not automatically block the Pod from sending requests out. A policy with only `Egress` does not automatically block new connections coming into the Pod, although policies on the peer side may still block them.

### 2.3. Isolating both directions

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-orders-both
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This is **default deny in both directions for the selected group of Pods**, within the scope of traffic types controlled by NetworkPolicy/CNI. If `podSelector: {}` at the `spec` level, **all Pods in the policy's namespace** are selected. This is a change that can cut off DNS, monitoring, telemetry, webhooks, and application access; use it only after taking inventory and building an adequate allowlist.

### 2.4. Four states of a Pod across both directions

| Ingress | Egress | What happens under standard NetworkPolicy |
| --- | --- | --- |
| Non-isolated | Non-isolated | NetworkPolicy does not restrict new connections to or from this Pod |
| **Isolated** | Non-isolated | Inbound traffic must be in the union of allow-ingress rules; outbound traffic is not restricted by egress policy |
| Non-isolated | **Isolated** | Outbound traffic must be in the union of allow-egress rules; inbound traffic is not restricted by ingress policy |
| **Isolated** | **Isolated** | Each direction must be in the union of its respective rules; permissions may be needed on both ends |

Other mechanisms such as NetworkPolicy in the opposite direction on the peer Pod, extended CNI policies, cloud firewalls, node security groups, and application authorization can still cause blocks even when the table states “non-isolated.”

## 3. Reading the standard structure of a NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-api
  namespace: application-space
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

In this example:

| Field | Question it answers |
| --- | --- |
| `metadata.namespace` | Which namespace is the policy created in? |
| `spec.podSelector` | **Which Pods in the policy's namespace** will be selected and isolated in the declared directions? |
| `spec.policyTypes` | Isolate and manage rules for `Ingress`, `Egress`, or both? |
| `ingress[].from` | Which sources are allowed to **connect to the selected Pods**? |
| `ingress[].ports` | Which ports/protocols **on the target Pod side** are allowed? |
| `egress[].to` | Which destinations are the selected Pods allowed to **send traffic to**? |
| `egress[].ports` | Which ports/protocols **on the destination side** are allowed? |

**Do not confuse the two `podSelector` fields at different levels:** `spec.podSelector` selects the Pods **subject to the policy**; `ingress.from[].podSelector` or `egress.to[].podSelector` selects the **peer** of the connection according to peer selector semantics.

### 3.1. Namespace scoping rule of a policy

A NetworkPolicy takes effect on **Pods belonging to the namespace of that NetworkPolicy**. A policy in the `application-space` namespace with:

~~~yaml
spec:
  podSelector:
    matchLabels:
      app: orders-api
~~~

does not directly isolate Pods with `app=orders-api` in the `monitoring` namespace.

To manage multiple namespaces, you must create corresponding policies in each namespace or use an organization-approved policy management tool. **A namespaced NetworkPolicy does not “select Pods to protect” cluster-wide just by adding a namespaceSelector**; `namespaceSelector` only appears in **peer** conditions inside `from`/`to`.

### 3.2. Empty podSelector at the spec level

~~~yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Here `spec.podSelector: {}` means **select all Pods in the policy's namespace**. It does not mean “select no Pods.”

If the goal is only to protect a database, use a narrow selector such as `app: payments-db` to avoid isolating frontend, DNS test clients, or monitoring in the namespace as well.

### 3.3. Explicitly declaring policyTypes

The API has a defaulting rule for `policyTypes` if omitted: by default it includes `Ingress`, and `Egress` is also included when corresponding egress rules are present. This can make manifests hard to read if operators misunderstand it.

In lessons and production environments, **explicitly declare `policyTypes`** to show which direction is being isolated and avoid unintended changes when adding `egress` later.

## 4. Allowing by Pod label in the same namespace

Simple case: `frontend` and `orders-api` are in the same namespace, but only Pods with the label `role=frontend` are allowed to reach TCP port 8080 of `orders-api`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-local-frontend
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

In the example, `from[].podSelector` **is not accompanied by `namespaceSelector`**, so it selects `role=frontend` Pods **in the same namespace as the NetworkPolicy**.

If there is a Pod in the `billing` namespace with the label `role=frontend`, it **is not selected by this rule alone**.

### 4.1. Do not confuse labels with strong security identity

Kubernetes labels are convenient for operations, but anyone with permission to create/modify Pods or Pod templates may be allowed to attach labels. If an untrusted principal can create a Pod with `role=frontend` in the application namespace, a label-only policy may not achieve the security boundary you expect.

To increase reliability:

- Separate namespaces by trust level and owning team.
- Restrict RBAC `create/patch/update pods` and workload controllers.
- Apply admission policies controlling sensitive labels or an appropriate CNI/service mesh identity mechanism.
- Use application authentication/authorization and TLS/mTLS for sensitive services.

**Label-based NetworkPolicy is a network segmentation mechanism; it does not itself authenticate that a caller is the “official frontend application.”**

## 5. Allowing by namespace label

Suppose `orders-api` in the `commerce` namespace only allows traffic from Pods belonging to namespaces with the label `network-zone=trusted`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-trusted-namespaces
  namespace: commerce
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
              network-zone: trusted
      ports:
        - protocol: TCP
          port: 8080
~~~

Here `namespaceSelector` selects **Namespace objects with the label** `network-zone=trusted`, and **every Pod in those namespaces** can be considered a source for this rule, not only Pods with a specific name or role.

For example:

| Source namespace | Namespace label | Pod label | Matches `namespaceSelector` peer? |
| --- | --- | --- | --- |
| `frontend-prod` | `network-zone=trusted` | `app=frontend` | **Yes** |
| `reporting-prod` | `network-zone=trusted` | `app=report-job` | **Yes** |
| `sandbox` | `network-zone=untrusted` | `app=frontend` | **No** |
| `commerce` | No `network-zone` | `app=frontend` | **No** by this rule alone |

**If you want only a subset of Pods inside a trusted namespace**, you must combine `namespaceSelector` and `podSelector` **in the same peer item** (next section).

### 5.1. Namespace labels are an authorization factor

A namespace's labels can be inspected via:

~~~bash
kubectl get namespaces --show-labels
kubectl get namespace YOUR_NAMESPACE -o yaml
~~~

However, **do not arbitrarily attach `network-zone=trusted` to a shared namespace** just to make a connection work. Changing a namespace label can **open network access for every Pod in that namespace** when other NetworkPolicies select the same label.

In production, labels used for network authorization should be controlled by the platform/owning team via RBAC and admission; do not treat them as decorative metadata.

### 5.2. Selecting a namespace by name using the system label

In modern Kubernetes versions, namespaces typically have the system label:

~~~text
kubernetes.io/metadata.name: frontend-prod
~~~

You can use `namespaceSelector.matchLabels` with that key to match a namespace name without relying on custom labels. You should check the actual cluster version and labels; in the lab we choose custom labels to illustrate administrative boundaries more clearly.

**NetworkPolicy does not use a raw namespace name such as `namespace: frontend-prod` directly in `NetworkPolicyPeer`**. Namespaces are selected using a label selector.

## 6. AND and OR: the detail that determines allowlist scope

This is a common YAML mistake with significant security consequences.

### 6.1. Same `from` item: namespaceSelector AND podSelector

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            network-zone: trusted
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

This is **one element in the `from` list** containing **two selectors**. It selects:

> Pods with `role=frontend` **and** located in a namespace with `network-zone=trusted`.

It does not mean selecting **all Pods** in the trusted namespace, nor does it mean selecting **all frontends** across every namespace.

### 6.2. Two separate `from` items: namespaceSelector OR podSelector

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            network-zone: trusted
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

This is **two elements** of `from`, which carries **OR** semantics:

> Every Pod belonging to a trusted namespace **or** every Pod with `role=frontend` in the policy's namespace.

This rule is **broader** than the AND condition in `6.1`. Just a difference in line breaks/placement of `-` can drastically change the scope granted.

### 6.3. Truth table illustration

Suppose the NetworkPolicy is created in the `commerce` namespace:

| Source | Trusted namespace? | Pod `role=frontend`? | AND same peer | OR two peers |
| --- | --- | --- | --- | --- |
| Pod A in `frontend-prod` | Yes | Yes | **Allowed** | **Allowed** |
| Pod B in `frontend-prod` | Yes | No | No | **Allowed** |
| Pod C in `sandbox` | No | Yes | No | No |
| Pod D in `commerce` | No | Yes | No | **Allowed** |
| Pod E in `sandbox` | No | No | No | No |

Read this result in terms of the **ingress source rule**; an actual connection also requires the target Pod to be selected by the policy, the port to match, and the egress direction on the source side not to be blocked.

### 6.4. Multiple ingress rules are also combined with OR

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
  - from:
      - namespaceSelector:
          matchLabels:
            network-zone: monitoring
    ports:
      - protocol: TCP
        port: 9090
~~~

Valid connections can be:

- A `role=frontend` source in the policy's namespace **to TCP 8080**.
- A source belonging to a `network-zone=monitoring` namespace **to TCP 9090**.

This is the **union of the sets of connections allowed by the rules**; there is no concept of the second rule “overriding” the first rule.

### 6.5. Empty fields can open scope wider than expected

| Configuration | Meaning to watch out for |
| --- | --- |
| `spec.podSelector: {}` | Selects **all Pods in the policy's namespace** |
| `from: [{podSelector: {}}]` | Selects **all Pods in the same namespace** as sources |
| `from: [{namespaceSelector: {}}]` | Selects **all namespaces**, i.e., all Pods in those namespaces |
| `from: [{}]` | Peer does not restrict sources, very broad scope |
| `ingress: [{ports: [{port: 8080}]}]` | No `from` specified, so **all sources** are allowed to that port under the policy |
| `ingress: []` with `policyTypes: [Ingress]` | No rules allow ingress in **that policy**, though another policy may add permissions |
| `egress: []` with `policyTypes: [Egress]` | No rules allow egress in **that policy**, though another policy may add permissions |

**Visually verify the positions of `-` markers and validate with real tests.** Valid YAML syntax does not guarantee it reflects the exact permissions you intend to grant.

## 7. Allowing by address range: ipBlock, cidr, and except

Sometimes a source/destination is not a labeled Pod, but an IP range **outside the cluster** or a partner network with managed addresses.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-partner-egress
spec:
  podSelector:
    matchLabels:
      app: report-job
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

`203.0.113.0/24` belongs to the **TEST-NET-3 documentation range**, not a real endpoint. This is a structural example; **do not apply it to production to connect to a partner**.

The rule above describes TCP connections to **destination port 443** in `203.0.113.0/24`, **excluding** `203.0.113.128/25`. The remaining portion corresponds to `203.0.113.0–203.0.113.127`.

### 7.1. except is not a global deny

`ipBlock.except` only **excludes a subrange from that ipBlock entry**. It **does not create a high-priority deny rule for all other NetworkPolicies**.

Suppose policy A allows:

~~~yaml
to:
  - ipBlock:
      cidr: 203.0.113.0/24
      except:
        - 203.0.113.128/25
~~~

But policy B selects the same Pod and allows:

~~~yaml
to:
  - ipBlock:
      cidr: 203.0.113.192/26
~~~

When policies are combined, `203.0.113.192/26` can still be **allowed by policy B**. Policy A's `except` does not veto policy B.

### 7.2. Syntax limits of ipBlock

- `cidr` is a valid CIDR range such as `198.51.100.0/24` or an appropriate IPv6 range.
- `except` must be subranges belonging to `cidr`.
- `ipBlock` is **a separate peer type**; do not place `ipBlock` and `podSelector`/`namespaceSelector` together in the same peer to implicitly create an AND.
- IPv4/IPv6 addresses may be governed by the cluster/CNI's dual-stack capabilities.
- Documentation ranges such as `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` **are not public service addresses that can be used to test real connectivity**.

### 7.3. Why ipBlock should not be used to select Pod IPs

In Kubernetes, Pod IPs can change across rollouts/scheduling; Pods can reside in an overlay/underlay, and traffic through a Service can undergo DNAT/SNAT. **The timing of NAT relative to NetworkPolicy enforcement is not guaranteed to be consistent across all CNI/cloud implementations**.

Therefore:

- When the source/destination is a **Pod**, prefer `podSelector`/`namespaceSelector`.
- When you need to allow a managed **external network**, consider `ipBlock` and actual egress/NAT policies.
- Do not assume an `ipBlock` rule targeting a **Service ClusterIP** will always be enforced as you guess.
- Do not use Pod CIDR ranges to “allow a specific Pod” instead of labels, because addresses can be reused and policies may be applied before/after NAT.
- For DNS/FQDN of external APIs, the standard NetworkPolicy API **has no** FQDN-based peer selector; changing IPs require an appropriate mechanism or a verified CNI extension.

### 7.4. Egress scenario to an external service

If a Pod needs to send reports to a partner API over HTTPS:

1. Confirm the endpoint and IP ranges officially published by the partner.
2. Determine whether the Pod exits the cluster via a NAT gateway, egress gateway, proxy, or direct path.
3. Check **at which address** in the flow the CNI applies NetworkPolicy.
4. Allow DNS if the application resolves FQDNs, and allow the appropriate destination IPs/ports.
5. Test connectivity from a test Pod in the right namespace/node.
6. Account for changing IP ranges, CDNs, and TTLs; single addresses may not be durable.

**Do not assume an IP allowlist guarantees connections only to a single domain name or a single service.** Multiple hostnames can share an IP/CDN, and a single domain name can change IPs; for destination identity requirements, TLS hostname verification or appropriate Layer 7 policies are needed.

## 8. Both directions of a connection may need to be allowed

Consider Pod A initiating a TCP connection to Pod B:

~~~mermaid
flowchart LR
    A["Pod A: client"] -->|"Step 1: A's egress"| L["Check egress isolation/allow"]
    L -->|"Step 2: B's ingress"| R["Check ingress isolation/allow"]
    R --> B["Pod B: server:8080"]
~~~

A new connection between two Pods passes under the standard model only when:

- **Pod A's egress:** is non-isolated, **or** is allowed to that Pod B/port by an egress allow rule applicable to A.
- **Pod B's ingress:** is non-isolated, **or** is allowed from that Pod A/port by an ingress allow rule applicable to B.

### 8.1. Outcome matrix

| Egress on A | Ingress on B | Outcome under standard NetworkPolicy |
| --- | --- | --- |
| Non-isolated | Non-isolated | Allowed on both ends |
| Allow A → B | Non-isolated | Allowed on both ends |
| Non-isolated | Allow A → B | Allowed on both ends |
| **Do not allow A → B** | Allow A → B | **Blocked** at A's egress |
| Allow A → B | **Do not allow A → B** | **Blocked** at B's ingress |
| Allow A → B | Allow A → B | Allowed by both ends |

Being allowed by NetworkPolicy **does not guarantee the request will succeed**: DNS, Service routing, firewalls, TLS, Pod readiness, listeners, and the application itself can still fail.

### 8.2. Return traffic and existing connections

NetworkPolicy is typically enforced with an appropriate dataplane connection/flow state concept. Return traffic for an already allowed connection is usually handled as part of that flow rather than requiring an identical “reverse” rule. However, details around UDP, ICMP, connection tracking, and policy changes affecting **existing connections** can differ by CNI.

**Do not use NetworkPolicy as a mechanism to guarantee immediate termination of all open connections** when revoking access. You must test the CNI and have separate measures to terminate connections/rotate credentials if emergency revocation is required.

## 9. Port and protocol: NetworkPolicy is a connection policy, not HTTP path

Example of an ingress rule:

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: web
    ports:
      - protocol: TCP
        port: 8080
~~~

The rule allows traffic to **TCP port 8080 on the selected target Pods** from matching sources. It does not inspect HTTP methods `GET`/`POST`, the Host header, the URI path, or the JSON payload.

### 9.1. Supported protocols

NetworkPolicy supports declaring `TCP` and `UDP`; `SCTP` may be supported depending on the Kubernetes version and CNI. Do not assume every cluster/OS/network plugin supports SCTP the same way as TCP.

If `protocol` is omitted in `ports[]`, the default is usually `TCP`. Write it explicitly for easier review.

### 9.2. Numeric or named ports

~~~yaml
ports:
  - protocol: TCP
    port: 8080
~~~

or:

~~~yaml
ports:
  - protocol: TCP
    port: http
~~~

When using a **named port**, the name is resolved under NetworkPolicy semantics to the named port on the appropriate Pod (for ingress this is the target Pod; egress has implementation-dependent limits/details). To reduce differences in the lab and clearly illustrate Service port vs. Pod port, we use **numeric port 8080**.

### 9.3. Service port 80 differs from Pod port 8080

Suppose:

~~~yaml
# Service receives connections on port 80 and forwards to Pod port 8080
ports:
  - name: http
    port: 80
    targetPort: 8080
~~~

For an **ingress NetworkPolicy selecting backend Pods**, the rule target is usually **Pod port 8080**, not Service port 80. If the policy only allows port 80 while the backend actually listens on 8080, requests to the Service may be blocked on the inbound path to the Pod.

For **egress from a client calling a Service VIP**, the address/port inspected by the dataplane may depend on the NAT implementation. Do not assume all egress rules targeting Service IP:80 behave identically across CNIs. Use real tests and prefer Pod label selectors for Pod-to-Pod traffic when possible.

### 9.4. Port range

NetworkPolicy can also describe a port range using `endPort` when supported by the version/implementation:

~~~yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
~~~

This represents the TCP range 8000–8010, not an HTTP URL range. On clusters without appropriate support, inspect errors/events and CNI capabilities; do not create overly broad port rules just to reduce errors.

## 10. Multiple simultaneous NetworkPolicies: additive permissions, no overrides

Suppose the `app=orders-api` Pod in the `commerce` namespace is selected by three NetworkPolicies:

1. `isolate-orders`: isolates ingress, `ingress: []`.
2. `allow-frontend`: allows `role=frontend` Pods to TCP 8080.
3. `allow-observability`: allows Pods in namespace `network-zone=monitoring` to TCP 9090.

Result:

~~~text
Allowed ingress set for orders-api
  = set of isolate-orders (empty)
    ∪ set of allow-frontend
    ∪ set of allow-observability

  = frontend → 8080
    OR monitoring → 9090
~~~

**There is no precedence where “a policy created later beats a policy created earlier.”** There is no deny priority in standard NetworkPolicy.

### 10.1. Why creating a “deny all” does not block another allow rule

~~~yaml
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress: []
~~~

This policy puts all selected Pods into an ingress-isolated state, but **does not veto** ingress rules opened by another policy.

If you want to revoke connection permissions:

- Identify **all** NetworkPolicies selecting the relevant Pods.
- Review the **union** of ingress/egress rules, selectors, and namespace labels.
- Edit/remove the permissive rule at the **management source**, assess impact, and apply.
- Retest traffic from both allowed and disallowed clients.

Do not create an additional empty policy expecting it to override an existing broad policy.

### 10.2. Set-based reasoning process

For a connection `client Pod A → server Pod B:8080`:

1. Identify Pods A/B and their actual namespaces/labels.
2. Identify all NetworkPolicies whose `spec.podSelector` selects A or B in their respective namespaces.
3. Determine whether A is **egress-isolated**.
4. If A is egress-isolated, take the **union** of all `egress` rules for A and check the destination/port.
5. Determine whether B is **ingress-isolated**.
6. If B is ingress-isolated, take the **union** of all `ingress` rules for B and check the source/port.
7. If allowed on both ends, further check DNS, Service, CNI, node firewall, backend listener, and auth.

This is a more reliable reasoning process than reading policies one by one and trying to find the “final deny rule.”

## 11. CNI, dataplane, and enforcement limits

A NetworkPolicy is **configuration intent** stored by the API server. Network enforcement is typically provided by the **CNI/network plugin and corresponding dataplane**. If the cluster uses a plugin that does not enforce NetworkPolicy or the feature is not enabled, Kubernetes may **accept the manifest without blocking traffic**.

### 11.1. Layers involved

~~~mermaid
flowchart TD
    P["NetworkPolicy API object"] --> API["API server"]
    API --> WATCH["CNI policy controller/agent watches"]
    WATCH --> DP["Dataplane on node:<br/>iptables, eBPF, or other mechanism"]
    C["Client Pod"] --> S["Service / Pod network"]
    S --> DP
    DP --> T["Backend Pod"]
~~~

Not every packet necessarily passes through a single process named “agent”; this is a responsibility diagram. Different CNIs have different enforcement architectures, logs, counters, and additional features.

| Question | Appropriate verification method |
| --- | --- |
| Which CNI does the cluster use? | Infrastructure documentation and configurations/add-ons managed by the platform team |
| Does the CNI enforce **Kubernetes NetworkPolicy**? | Version documentation **and real allow/deny traffic tests** |
| Has the policy reached the node? | CNI status/logs/metrics via appropriate administrative tools |
| Why is traffic blocked? | Pod/namespace labels, combined policies, flow logs if supported by CNI |
| How do policies apply to hostNetwork/node traffic? | Documentation and testing on the **exact CNI**, do not guess from the standard API |
| Is traffic through ClusterIP NATted before inspection? | Check the implementation and run tests on a real cluster |

### 11.2. Do not treat NetworkPolicy as an absolute firewall

Some types of traffic may be out of scope or behave inconsistently across implementations, for example:

- Traffic to/from the **node** where the Pod runs or **hostNetwork Pods**.
- Traffic to node-local DNS, cloud metadata servers, link-local addresses, kubelet, or the API server.
- ICMP/ARP and protocols outside TCP/UDP/SCTP.
- Paths going through Service VIP, NodePort, LoadBalancer, ingress/gateway proxy, or NAT.
- Connections established before the policy change.
- Interactions with an extended CNI policy system outside standard Kubernetes NetworkPolicy.

**Do not conclude “the namespace is completely isolated” solely because a default-deny NetworkPolicy exists.** Assessment must account for the dataplane, node privileges, plugin extensions, admission/RBAC, and application identity.

### 11.3. Verifying that NetworkPolicy is actually enforced

Testing requires **two-way verification**:

1. An **allowed** source actually connects to the exact destination/port.
2. A **disallowed** source is actually blocked.

Testing only the “allow” side can give a green result even when the **CNI does not enforce NetworkPolicy at all**. Testing only the “deny” side can be misleading if the backend is broken, DNS is failing, or the port was already wrong. Therefore, you must take a **baseline** before applying the policy, then measure again from the same clients.

## 12. NetworkPolicy with Service, DNS, Ingress, and Gateway

An application usually receives requests via a Service rather than a Pod IP. The testing model must distinguish:

~~~text
Client Pod
  |
  | DNS Service name
  v
ClusterIP Service (port 80)
  |
  | Dataplane forwards to endpoint
  v
Backend Pod (port 8080)
  |
  | NetworkPolicy selects backend Pod
  v
HTTP application
~~~

### 12.1. NetworkPolicy does not select a Service name as a peer

Standard NetworkPolicy **does not have**:

~~~yaml
# NOT a valid field in standard NetworkPolicy
toService:
  name: orders-api
~~~

To allow traffic between workloads in the cluster, you typically select **backend Pod labels** and namespace labels. You need to understand that the inspected port may be the backend port after NAT or the Service port before NAT depending on direction/implementation.

### 12.2. DNS must be considered separately when isolating egress

If a Pod is isolated by `egress: []`, it may be unable to send DNS queries, leading to:

~~~text
wget: bad address 'orders-api.commerce.svc'
~~~

This **does not prove** the Service or HTTP server is broken. It may simply be that the client Pod cannot send UDP/TCP 53 to DNS.

Illustrative example allowing DNS via CoreDNS Pods with commonly seen labels:

~~~yaml
# ILLUSTRATIVE egress rule SNIPPET; not a complete policy
# Use only after verifying labels, namespace, and DNS topology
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

**Important warning:** not every cluster has CoreDNS with the label `k8s-app=kube-dns`. Some use NodeLocal DNSCache, CoreDNS in a different namespace, a CNI DNS proxy, or DNS configurations managed outside regular Pods. Paths to the DNS Service VIP through NAT can also affect enforcement. Before applying, check:

~~~bash
kubectl -n kube-system get pods --show-labels
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- cat /etc/resolv.conf
~~~

These are read commands and may be blocked by RBAC. Implementing DNS policies must be based on the **cluster's actual DNS structure**, not by copying the snippet above as a universal promise.

### 12.3. The source seen from Ingress/Gateway may be a proxy Pod

External users calling from outside the cluster:

~~~text
Internet client → LB → Ingress/Gateway proxy → Service → Backend Pod
~~~

On the backend side, **the source IP/identity seen by the CNI may be the proxy Pod, a node address, or another value** depending on implementation, NAT, and traffic policy. Do not assume an `ipBlock` for Internet user source IPs will match at the backend.

Typically, when Ingress/Gateway runs as Pods in the cluster, consider allowlisting the **proxy's namespace/Pod labels** according to the CNI architecture; with other types of cloud LBs, check the actual network path.

NetworkPolicy does not read `X-Forwarded-For` to identify HTTP users. If user IP whitelisting is required, evaluate policies at a trusted LB/edge/proxy layer.

### 12.4. NetworkPolicy does not replace RBAC and app authorization

A ServiceAccount without RBAC `get services` can still make HTTP calls to a Service if the network and application permit it. Conversely, a cluster-admin with full API permissions can still be blocked by a network policy/firewall mechanism when sending a request from a Pod not in the allowlist.

**RBAC ≠ NetworkPolicy ≠ Application authentication.** For sensitive data, multiple layers must be used together.

## 13. Designing an allowlist based on real communication flows

Instead of immediately writing `default-deny-all`, create a table of **minimum connectivity needs** for the workload.

Example for the `orders-api` application:

| Source | Destination | Protocol/port | Purpose | Appropriate selector approach |
| --- | --- | --- | --- | --- |
| Frontend Pod in namespace `shop` | Orders API Pod in `commerce` | TCP/8080 | Call orders API | namespaceSelector **AND** podSelector |
| Metrics agent in namespace `observability` | Orders API Pod | TCP/9090 | Scrape metrics | Namespace/Pod selector for agent |
| Orders API Pod | PostgreSQL Pod in namespace `data` | TCP/5432 | Query data | Egress to target namespace/Pod and ingress on DB side |
| Orders API Pod | Cluster DNS | UDP/TCP 53 | Name resolution | Policy compatible with actual DNS |
| Orders API Pod | External payment API | TCP/443 | Call partner | Egress gateway/proxy or verified IP ranges |
| Other unrelated Pods | Orders API | — | Not needed | Not in ingress allowlist |

**Read the table by the direction of new connections**, not just “who wants to receive traffic.” For Postgres, if Orders API is egress-isolated and DB is ingress-isolated, **both sides** need appropriate allow rules.

### 13.1. Planning a rollout without cutting production traffic

Suggested process:

1. Identify Service owners, Pod labels, namespace labels, and real dependency flows.
2. Inventory app traffic using metrics/flow logs over a representative period.
3. Categorize valid flows and exceptions such as DNS, monitoring, metrics, health checks, webhooks, and egress proxies.
4. Confirm the CNI supports NetworkPolicy and know how to measure policy enforcement.
5. Use a staging/lab namespace with the same architecture to test **narrow** default-deny and add allow rules.
6. Assess the risk of any `namespaceSelector: {}`, `from: [{}]`, or overly broad CIDR.
7. Roll out by Pod/namespace group with monitoring, verifying **allowed sources and blocked sources**.
8. Prepare a rollback to the previous policy manifest; do not create an additional empty deny as an override.

When the system is large or uses autoscaling, Pod labels and namespace labels should be managed from manifest/GitOps sources; label changes can **immediately change the set of allowed peers** once the CNI syncs.

## 14. Hands-on: isolate backend and allow only properly labeled Pods/namespaces

The lab is designed to demonstrate three states:

1. **Before policy:** three clients from three namespaces can all call the HTTP Service.
2. **After backend ingress isolation policy:** none of the three clients can reach it (if the CNI enforces NetworkPolicy).
3. **After adding the allowlist policy:** the same-namespace client with `role=tester` and the client in the `network-access=trusted` namespace with `role=tester` are allowed; the client in the untrusted namespace is blocked.

**All new Pods and policies belong to three separate lab namespaces; do not modify production policies, Node labels, CNI, or namespaces.** Tests use only dummy data, HTTP port 8080, and small resource requests.

### 14.1. Prerequisites before starting

- A **test** cluster with a CNI that supports and enforces Kubernetes NetworkPolicy. If not yet verified, use the lab itself to verify, but **do not treat a no-deny result as PASS**.
- `kubectl` has permission to create **three new namespaces** or is pre-assigned three independent test namespaces.
- Permissions to create/read Pods, Services, NetworkPolicies, and `pods/exec` in the lab namespaces.
- At least one node that can run small containers; image `busybox:1.36` or an approved mirror with `httpd` and `wget`.
- No global policy/admission or other network mechanism skewing the baseline; if present, understand it before drawing conclusions.

Check:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces netpol-lab netpol-trusted netpol-other
kubectl auth can-i create namespaces
~~~

The `get namespaces` command may return `NotFound` for namespaces not yet created, which is expected. If any namespace already exists and does not belong to you, **do not reuse or delete it**; choose another set of lab names and replace them consistently across all manifests/commands.

After confirming the context points to the right test cluster and you have permission:

~~~bash
kubectl create namespace netpol-lab
kubectl create namespace netpol-trusted
kubectl create namespace netpol-other
kubectl label namespace netpol-trusted network-access=trusted
kubectl label namespace netpol-other network-access=other
kubectl get namespaces --show-labels
~~~

The two `label namespace` commands **apply only to the newly created dedicated namespaces**. Changing namespace labels can affect other network policies, so do not run them on shared namespaces.

### 14.2. Checking RBAC and support conditions

~~~bash
kubectl auth can-i create networkpolicies.networking.k8s.io -n netpol-lab
kubectl auth can-i create pods -n netpol-lab
kubectl auth can-i create services -n netpol-lab
kubectl auth can-i create pods -n netpol-trusted
kubectl auth can-i create pods -n netpol-other
kubectl auth can-i create pods/exec -n netpol-lab
kubectl auth can-i create pods/exec -n netpol-trusted
kubectl auth can-i create pods/exec -n netpol-other
~~~

If you lack permissions, stop the related task; do not grant yourself a ClusterRoleBinding or run commands bypassing policy. Some clusters apply default-deny via existing policies in lab namespaces; check:

~~~bash
kubectl -n netpol-lab get networkpolicies
kubectl -n netpol-trusted get networkpolicies
kubectl -n netpol-other get networkpolicies
~~~

If policies outside the scope of the lab already exist, note them and re-evaluate the baseline; do not delete policies owned by others.

### 14.3. Creating the HTTP server and Service in netpol-lab

Save the file `netpol-server.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: echo-server
  namespace: netpol-lab
  labels:
    app: echo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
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
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          mkdir -p /work/www
          printf 'netpol-lab-server-ok\n' > /work/www/index.html
          exec httpd -f -p 8080 -h /work/www
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: web-data
          mountPath: /work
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
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: web-data
      emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-svc
  namespace: netpol-lab
spec:
  type: ClusterIP
  selector:
    app: echo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Apply:

~~~bash
kubectl apply -f netpol-server.yaml
kubectl -n netpol-lab wait --for=condition=Ready pod/echo-server --timeout=120s
kubectl -n netpol-lab get pod,service -o wide
kubectl -n netpol-lab describe service echo-svc
~~~

**Explanation:**

- Pod `echo-server` carries `app=echo`, which is the target object of the policy.
- The server listens on TCP **8080**; the Service accepts **port 80** and maps to Pod 8080.
- HTTP readiness helps avoid confusing NetworkPolicy with an unready server.
- `emptyDir` stores test HTML. `fsGroup` and non-root UID provide file-write permissions in the volume using standard mechanisms without granting root to the container.
- The setup does not use a Kubernetes API token inside the container; the lab needs no Secrets or sensitive data.

If the Pod is not Ready, fix image/permissions/HTTP listener or existing general policies before testing NetworkPolicy. **Do not mark a failed HTTP command as “policy deny works” when the server was broken from the start.**

### 14.4. Creating three client Pods with the same Pod label in different namespaces

Save `netpol-clients.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: client-local
  namespace: netpol-lab
  labels:
    role: tester
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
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
  name: client-trusted
  namespace: netpol-trusted
  labels:
    role: tester
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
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
  name: client-other
  namespace: netpol-other
  labels:
    role: tester
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

All three clients carry the same label `role=tester` to prove that **`namespaceSelector` actually distinguishes sources**; the difference cannot come from the Pod role.

~~~bash
kubectl apply -f netpol-clients.yaml
kubectl -n netpol-lab wait --for=condition=Ready pod/client-local --timeout=120s
kubectl -n netpol-trusted wait --for=condition=Ready pod/client-trusted --timeout=120s
kubectl -n netpol-other wait --for=condition=Ready pod/client-other --timeout=120s
kubectl -n netpol-lab get pods --show-labels
kubectl -n netpol-trusted get pods --show-labels
kubectl -n netpol-other get pods --show-labels
~~~

### 14.5. Baseline before policy: all three sources must work

~~~bash
kubectl -n netpol-lab exec client-local -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-other exec client-other -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Baseline PASS:** all three commands return `netpol-lab-server-ok`.

If not:

- `bad address`/`no such host`: check DNS, DNS egress, Service name/namespace.
- `Connection refused`: check Pod listener/Service targetPort.
- `timeout`: check existing NetworkPolicies, CNI, firewall, and network path.
- Pod `NotReady`: fix readiness/backend first.

**Do not proceed to apply default-deny if the baseline has not passed.** If the lab namespaces already have platform-provided policies, analyze existing permissions before interpreting results.

### 14.6. Applying ingress isolation policy only to echo-server

Save `netpol-deny-echo.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-echo
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
    - Ingress
  ingress: []
~~~

~~~bash
kubectl apply -f netpol-deny-echo.yaml
kubectl -n netpol-lab get networkpolicy isolate-echo -o yaml
~~~

Wait for the CNI to sync the policy according to your environment, then re-run **the exact three `wget` commands from the baseline**. Expect all three new connections not to reach the server:

| Source | Expected after isolate-echo |
| --- | --- |
| `client-local` | **Blocked** |
| `client-trusted` | **Blocked** |
| `client-other` | **Blocked** |

Whether it is a timeout, reset, or specific connection failure depends on the CNI; **there is no mandatory universal NetworkPolicy status code**. NetworkPolicy does not necessarily emit a Kubernetes Event `FailedNetworkPolicy` when dropping packets.

If any client still receives a successful HTTP response after the CNI has had enough time to apply the policy, investigate: whether the plugin enforces policy, whether the policy selects the right Pod, whether connections are being reused, or how the dataplane/global policies work. **Record `BLOCKED: enforcement unverified`** rather than declaring the lab successful.

### 14.7. Adding the allowlist: local Pod OR trusted namespace AND Pod

Save `netpol-allow-echo.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-echo-callers
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: tester
        - namespaceSelector:
            matchLabels:
              network-access: trusted
          podSelector:
            matchLabels:
              role: tester
      ports:
        - protocol: TCP
          port: 8080
~~~

Read the `from` structure very carefully:

1. The first peer **has only `podSelector`** → all `role=tester` **in namespace netpol-lab**.
2. The second peer has **`namespaceSelector` and `podSelector` in the same item** → `role=tester` Pods **inside namespaces with `network-access=trusted`**.
3. The two peers are **OR**; a source matching either one can enter TCP 8080.
4. `ports[].port: 8080` is the **server Pod port**, not port 80 on the Service.
5. `isolate-echo` still exists; `allow-echo-callers` **adds** permissions. It is not vetoed by the empty policy.

Apply:

~~~bash
kubectl apply -f netpol-allow-echo.yaml
kubectl -n netpol-lab get networkpolicies
kubectl get namespaces -L network-access
~~~

Test again:

~~~bash
kubectl -n netpol-lab exec client-local -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-other exec client-other -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Expected after allowlist:**

| Client | Namespace label | Pod label | Result |
| --- | --- | --- | --- |
| `client-local` | namespace `netpol-lab` | `role=tester` | **PASS**, matches peer 1 |
| `client-trusted` | `network-access=trusted` | `role=tester` | **PASS**, matches peer 2 (AND) |
| `client-other` | `network-access=other` | `role=tester` | **BLOCKED**, matches neither peer |

This is the most important criterion of the lab: the same Pod label with a **different namespace label** leads to a different decision, and the Pod-only rule still selects only Pods **in the same namespace as the policy**.

**Do not use production accounts or networks to “simulate outsiders.”** A client in another namespace in the lab is sufficient to test the semantics.

### 14.8. Result table to record

| Test | Before policy | `isolate-echo` only | After `allow-echo-callers` |
| --- | --- | --- | --- |
| client-local → echo | Succeeded | Blocked | Succeeded |
| client-trusted → echo | Succeeded | Blocked | Succeeded |
| client-other → echo | Succeeded | Blocked | Blocked |
| Service DNS resolution | Succeeded | Usually still succeeds | Usually still succeeds |
| Service/Pod readiness | Ready | Can still be Ready | Can still be Ready |
| CNI enforcement | Not evaluated | Blocking correctly only proves partially | Both allow + deny working correctly = PASS |

**Why DNS and readiness may still be green:** the `isolate-echo` policy only isolates **ingress to Pod app=echo**; client Pods are not egress-isolated in the lab, so DNS remains allowed under existing policies. HTTP readiness performed by kubelet via the node may have separate semantics and **is not a test of a blocked client Pod**.

If the policy is accepted by the API but traffic does not change, distinguish between **valid YAML** and **CNI enforcement**. Reports should record evidence for each stage, not just the `networkpolicy created` line.

## 15. Optional practice: isolating egress of one client

To illustrate the principle that **both sides of a connection may need to allow it**, you can temporarily isolate egress for **only the `client-trusted` Pod in its dedicated lab namespace**. Then the server still allows sources from `netpol-trusted`, but the client is not allowed to send requests out.

**Do this only after section 14 PASSES, you own the `netpol-trusted` namespace, and no other workflow depends on the lab client Pod.**

Save `netpol-deny-client-egress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-trusted-client-egress
  namespace: netpol-trusted
spec:
  podSelector:
    matchLabels:
      role: tester
  policyTypes:
    - Egress
  egress: []
~~~

~~~bash
kubectl apply -f netpol-deny-client-egress.yaml
kubectl -n netpol-trusted get networkpolicy isolate-trusted-client-egress
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Expected:** the request from `client-trusted` fails because **egress is isolated**, even though `allow-echo-callers` on the server side still allows ingress. The error may appear right at the DNS step if DNS queries are also blocked.

To see that the block is on the **client side**, `client-local` still connects successfully:

~~~bash
kubectl -n netpol-lab exec client-local -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

Restore lab egress permissions by deleting **the exact policy just created**:

~~~bash
kubectl -n netpol-trusted delete networkpolicy isolate-trusted-client-egress --ignore-not-found
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Do not conclude “deleting one policy opens egress” in every cluster.** If another egress policy still selects the Pod, it can continue isolating/blocking it. In a dedicated lab, the expected result once only the initial policies remain is that the allowed client can connect again.

### 15.1. If you want to open egress selectively instead of deleting the policy

A policy can allow egress to **target Pods by namespace + Pod labels**:

~~~yaml
# Illustrative egress rules snippet, do not apply directly to the main lab
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: netpol-lab
        podSelector:
          matchLabels:
            app: echo
    ports:
      - protocol: TCP
        port: 8080
~~~

However, to continue calling **Service DNS names**, you also need to allow real DNS; and Service VIP/port 80 may be subject to differences in **NAT before/after policy** across CNIs. Therefore, this snippet **is not promised to be portable for all Service flows**. Test the Pod-to-Pod flow directly in the lab if permitted, then test the Service path separately.

For production, the right workflow is to **verify the dataplane implementation and traffic flows**, not assuming a label-based allow rule covers every form of egress through a proxy or Service VIP.

## 16. Distinguishing NetworkPolicy from other boundaries

Kubernetes has multiple control layers, and each protects something different:

| Mechanism | Primary decision | What does it NOT do on its own? |
| --- | --- | --- |
| NetworkPolicy | Which Pods can send/receive L3/L4 traffic by selectors/IP/ports | Does not authenticate HTTP users, does not decide RBAC |
| Kubernetes RBAC | Which principals can invoke Kubernetes API operations | Does not automatically allow/block HTTP to a ClusterIP |
| Pod Security Admission | Whether a Pod spec meets runtime security standards | Does not replace source/destination selection rules for all flows |
| Service + EndpointSlice | Stable name/port and appropriate Ready backends | Does not automatically grant network permissions or TLS |
| Ingress/Gateway | HTTP(S) listener, host/path routing, TLS, and implementation policies | Does not automatically allow all backend Pods through NetworkPolicy |
| Application authentication/authorization | Which client/user can call APIs and perform actions | Does not replace Pod-to-Pod segmentation |
| TLS/mTLS | Channel security and/or connection identity | Does not automatically replace CIDR and Pod selector allow/deny |
| Cloud security group/firewall | Traffic at VM/node/VPC/load balancer according to deployment scope | Does not automatically understand all Pod labels |
| Extended CNI policies | May support FQDN, deny rules, layer 7, service account identity... | Not a portable feature of `networking.k8s.io/v1` |

### 16.1. Containers in the same Pod

Containers in the same Pod share a network namespace and can communicate over `localhost`. **Standard NetworkPolicy is not a tool for segmenting network traffic between two containers in the same Pod**. If two containers require different trust levels, reconsider placing them in the same Pod and use appropriate isolation/authorization measures.

### 16.2. Permission to read/write NetworkPolicy is not permission to send traffic

A user without RBAC `get networkpolicies` can still send HTTP from a Pod if the network path allows it. Conversely, an administrator with permission to read all NetworkPolicies does not ensure a Pod running under an isolating NetworkPolicy can connect to a backend.

**API authorization and network authorization are two separate domains.** Do not grant broad `create/patch/delete networkpolicies` permissions to applications that are not responsible for network policy administration, as changing policies can open or cut off traffic for many workloads.

### 16.3. Traffic from nodes and hostNetwork

Some system requests such as kubelet health checks, CNI agents, node-local DNS, or hostNetwork traffic are handled differently from regular Pod network flows. Standard Kubernetes NetworkPolicy **does not guarantee control over all node/host-level traffic**. The infrastructure team must clearly document CNI, kubelet, firewall/node, and dataplane policies, and assess risks if a workload has `hostNetwork` privileges.

Do not use a default-deny NetworkPolicy as the sole proof that kubelet, cloud metadata APIs, or all host processes have been blocked.

## 17. How to investigate when network traffic is unexpectedly blocked

Incidents are often reported with phrases like: “DNS isn't resolving,” “Service has an IP but can't be reached,” “Pod is Ready but requests time out,” “only clients in the same namespace can connect,” or “applied NetworkPolicy and nothing changed.”

Investigate **layer by layer**, rather than deleting all NetworkPolicies as a knee-jerk reaction.

~~~mermaid
flowchart TD
    A["Client cannot connect"] --> B{"Does DNS resolve?"}
    B -->|No| D["Resolver, DNS Pod/Service,<br/>egress policy, and NodeLocal DNS"]
    B -->|Yes| C{"Does Service/EndpointSlice have Ready backends?"}
    C -->|No| E["Service selector/ports,<br/>Pod readiness, rollout"]
    C -->|Yes| F{"Are backend listener/port correct?"}
    F -->|No| G["Container listener, targetPort,<br/>probe, and application logs"]
    F -->|Yes| H["Read network policies of client and server"]
    H --> I{"Do both B ingress and A egress allow?"}
    I -->|No| J["Check selectors, AND/OR, ports,<br/>policyTypes, union of policies"]
    I -->|Yes| K["CNI enforcement, dataplane,<br/>NAT, firewall, node routing"]
~~~

### 17.1. Identifying the exact source, destination, and port

For a specific connection, record:

~~~text
Client Pod:      <namespace>/<name>
Client labels:   role=tester, app=web
Server Pod:      <namespace>/<name>
Server labels:   app=echo
Source network:  Pod network / node / external LB / gateway?
Destination:     Service DNS / ClusterIP / Pod IP
Service port:    80/TCP
Pod port:        8080/TCP
Result:          success / DNS fail / timeout / reset / HTTP error
~~~

Do not just write “Pod A can't talk to Service B”; know whether the client is calling the **Service port or Pod port**, whether DNS works, and where the test was executed from.

### 17.2. Commands to inspect Pods, namespaces, and NetworkPolicies

~~~bash
kubectl config current-context
kubectl -n YOUR_SERVER_NS get pods --show-labels -o wide
kubectl -n YOUR_CLIENT_NS get pods --show-labels -o wide
kubectl get namespaces --show-labels
kubectl -n YOUR_SERVER_NS get networkpolicies
kubectl -n YOUR_SERVER_NS get networkpolicies -o yaml
kubectl -n YOUR_CLIENT_NS get networkpolicies -o yaml
~~~

Note: `kubectl -n ... get networkpolicies -o yaml` can display many rules in a large environment, but **it is not a pre-computed union of policies**. The investigator must determine which policies actually select a Pod by labels and compute the unions.

### 17.3. Checking Service, DNS, and app

~~~bash
kubectl -n YOUR_SERVER_NS get service YOUR_SERVICE -o yaml
kubectl -n YOUR_SERVER_NS get endpointslices \
  -l kubernetes.io/service-name=YOUR_SERVICE -o yaml
kubectl -n YOUR_SERVER_NS describe pod YOUR_SERVER_POD
kubectl -n YOUR_SERVER_NS logs YOUR_SERVER_POD
kubectl -n YOUR_CLIENT_NS exec YOUR_CLIENT_POD -- cat /etc/resolv.conf
~~~

If a production image lacks a shell/`wget`/`nslookup`, do not modify the production image just to debug. Use an **authorized** debug Pod in a test namespace or appropriate CNI/observability tools, avoiding accidental policy bypasses via `hostNetwork`/`privileged` permissions.

### 17.4. HTTP results can be misleading

| Symptom | Potential root cause | Next step |
| --- | --- | --- |
| DNS returns `bad address`/lookup fail | DNS server unreachable or wrong name | Resolver, DNS egress, DNS Service/FQDN |
| DNS works, TCP timeout | NetworkPolicy, firewall, CNI routing, backend not receiving | Both policy directions, Pod IP, TCP listener, and dataplane |
| `Connection refused` | No listener on target/port or dataplane rejects | Check `targetPort`, container, endpoint, and CNI |
| HTTP 403 | Application/proxy authorization | Token/identity, app access logs; do not immediately assume NetworkPolicy |
| HTTP 404 | Route or application lacks path | Service/Ingress/Gateway routing and handler |
| HTTP 502/503/504 from gateway | Upstream health/timeout/route/backend connection | Gateway/Ingress logs, EndpointSlice, readiness |
| Service Ready but one namespace cannot call | Namespace/Pod selector or client-side egress | Compare namespace labels and AND/OR |
| Applied policy does not block traffic | CNI does not enforce, policy does not select Pod, another allow rule | CNI support, policy union, new traffic |
| Policy blocks valid frontend too | Wrong label, overly broad policy, missing egress direction, or wrong port | Check selectors, namespace, Pod port, and client egress |
| DNS breaks after enabling deny egress | Missing DNS allow, NodeLocal DNS differs from assumption | Verify resolver/DNS dataplane then grant exact flow |
| Default-deny policy exists but connection still works | Another policy allows; node/host traffic; or CNI lacks support | Compute union and inspect source/path |

### 17.5. A method to check whether a policy is enforced

In a dedicated lab namespace:

1. Verify **baseline allow** before any policy exists.
2. Apply a narrow ingress isolation policy to the exact server Pod.
3. Open a **new connection** from a client Pod that previously had access.
4. Confirm the connection is blocked; if not, check Pod labels and CNI implementation.
5. Add a rule allowing **exactly one client group**.
6. Confirm that group connects and other groups remain blocked.
7. Record the timestamp of policy changes and observed results, as synchronization can have latency.

**A single passing or failing test is not enough to establish the semantics of the entire cluster.** Especially with pod-to-service through NAT, testing from multiple nodes or inspecting flow logs may be necessary to determine the actual path.

### 17.6. Rollback is not “allow all”

When a new policy breaks an application, roll back **the exact changed policy manifest** to a verified revision, rather than setting:

~~~yaml
# ANTI-PATTERN if opened temporarily without governance:
ingress:
  - {}
~~~

That snippet can widen inbound sources/ports beyond the intended scope. Do not use `namespaceSelector: {}` or `ipBlock: 0.0.0.0/0` as a “temporary” fix without approval and a revocation deadline.

In production incidents, change/incident management processes must balance uptime and safety; the lab only teaches isolation principles and does not prescribe arbitrary changes to production clusters.

## 18. Common configuration mistakes and misconceptions

**“Creating a NetworkPolicy blocks all other traffic.”** False. A policy only selects Pods matching `spec.podSelector` and only isolates the declared directions; unselected Pods are not automatically affected.

**“podSelector without namespaceSelector selects Pods across all namespaces.”** False. A standalone peer Pod selector selects Pods in the policy's own namespace.

**“namespaceSelector is how you select which Pods the policy will isolate across all namespaces.”** False. Isolated Pods are always selected via `spec.podSelector` in the policy's namespace; `namespaceSelector` in a peer only describes allowed sources/destinations.

**“Putting namespaceSelector and podSelector in two peer entries is AND.”** False. Two peers in the list is OR; placing them in **the same peer** is AND.

**“`namespaceSelector: {}` means no namespaces.”** False. An empty selector matches **all namespaces**.

**“`podSelector: {}` means no Pods.”** False. Depending on the level, it selects all Pods in the policy's namespace or all Pods in the selected peer namespaces.

**“A new deny rule overrides an old allow rule.”** False. Standard NetworkPolicy has no deny-priority; allow rules across multiple policies are **unioned**.

**“Adding an `ingress: []` policy is enough to veto another policy.”** False. It only isolates/adds no allows within that policy itself; allows from other policies remain effective.

**“NetworkPolicy always blocks both ingress and egress.”** False. Check `policyTypes` and rules for each direction.

**“If the server allows ingress, the client can always connect.”** False. The client may be isolated by an egress policy.

**“`ipBlock.except` is an absolute deny.”** False. It only excludes a subrange from **one ipBlock peer**, and does not veto allows from other policies.

**“NetworkPolicy can match DNS hostnames directly.”** Not in the standard API; FQDN policies are usually CNI extensions or other network solutions.

**“A Service name is a direct source/destination object of NetworkPolicy.”** Not in the standard API; use Pod/namespace selectors or `ipBlock` with proper semantics.

**“Service port 80 is always the port to write in ingress policies.”** No. Policies selecting target Pods usually need the actual container/backend port such as 8080.

**“API server reporting `networkpolicy created` means it is enforced.”** False. CNI support and testing both allowed and blocked connections are required.

**“Blocking egress does not affect DNS.”** False. DNS is network traffic; default-deny egress can cut off DNS.

**“A Ready Pod proves NetworkPolicy allows all clients.”** False. Readiness may be performed by kubelet/node and does not represent client sources.

**“If a Pod is blocked, there will be a default `FailedNetworkPolicy` Event.”** There is no guarantee of such an Event; CNIs may provide their own flow logs or metrics.

**“NetworkPolicy blocks all node and hostNetwork traffic just like Pod traffic.”** There is no such guarantee in the standard API; verify CNI/node controls.

**“NetworkPolicy ensures secure HTTP access even without authentication.”** False. An allowed connection does not mean the caller is authorized to perform business operations.

## 19. Self-assessment exercises

1. A `NetworkPolicy` is created in namespace `commerce`, with `spec.podSelector` selecting `app=orders`. Is a Pod `app=orders` in namespace `sandbox` isolated by this policy? Why?
2. If a Pod is not selected by any policy for ingress or egress, does standard NetworkPolicy block or allow the corresponding direction by default?
3. A policy selects all Pods via `podSelector: {}` and declares `policyTypes: [Ingress]`, `ingress: []`. What does it do to outbound traffic from those Pods?
4. If another policy allows `frontend → orders:8080`, does `ingress: []` in default-deny veto this permission?
5. What scope of sources does `from: [{podSelector: {matchLabels: {role: frontend}}}]` without `namespaceSelector` select?
6. `from` has one peer containing `namespaceSelector: zone=trusted` and `podSelector: role=frontend`. Is that AND or OR?
7. `from` has **two separate peers**, one `namespaceSelector` trusted, one `podSelector` frontend. Is that AND or OR? What is the risk?
8. Which namespaces does `namespaceSelector: {}` in a peer match?
9. A client in an untrusted namespace adds the label `role=frontend` to itself. In the lab, why is it still blocked after the `allow-echo-callers` policy?
10. An ingress policy allows TCP 8080 on the backend. The Service accepts port 80, `targetPort` 8080. Which port on the target Pod should the ingress policy describe?
11. A Pod is egress-isolated, the Service and server are both healthy, yet `nslookup` fails. Which policy-related cause should be checked?
12. Client A has egress deny to B, while B has ingress allow from A. Is a new TCP connection allowed?
13. `ipBlock: 203.0.113.0/24` with `except: 203.0.113.128/25` still allows which portion? Is this a global deny rule?
14. Why shouldn't you hardcode a Pod IP into `ipBlock` to allow a Kubernetes application?
15. An ingress policy allows all Pods in a namespace with `network-zone=trusted`. Can a batch Pod without the frontend role in that namespace connect if there is no `podSelector` condition?
16. You successfully apply a NetworkPolicy, yet an “untrusted” client can still connect. Can you immediately conclude the policy YAML is wrong? Name at least three things to check.
17. Why doesn't a `kubectl get networkpolicies -o yaml` command automatically return a table of “actual allowed traffic”?
18. When a service mesh proxy sends traffic to a backend, why might NetworkPolicy see a source different from the Internet user's IP?
19. Can standard NetworkPolicy be used to block HTTP path `/admin` and allow `/health`? What other layer is needed?
20. A TCP connection was established before a policy change. Is it guaranteed to disconnect immediately?
21. If you only test that an “allowed” client connects successfully, why doesn't that prove the CNI is enforcing the policy?
22. When modifying the namespace label `network-access=trusted`, why must you review every NetworkPolicy with a `namespaceSelector` referencing that label?
23. Both the client Pod and server Pod are governed by NetworkPolicy; outline the minimal check algorithm to determine if a flow A → B:8080 is allowed.
24. Does NetworkPolicy automatically prevent two containers **in the same Pod** from connecting via localhost?
25. Propose a rollout order for NetworkPolicy on a production database without breaking backup, metrics, monitoring, and DNS flows.

### Reference answers

- **Question 1:** No; `spec.podSelector` only selects Pods in the same namespace as the policy.
- **Question 2:** Not restricted by NetworkPolicy in the non-isolated direction; other network mechanisms may still restrict it.
- **Question 3:** Isolates ingress for the selected Pods; **does not isolate egress**.
- **Question 4:** No; permissions from allow policies are unioned.
- **Question 5:** `role=frontend` Pods in **the NetworkPolicy's namespace**.
- **Question 6:** AND; the Pod must match the role and reside in a trusted namespace.
- **Question 7:** OR; can open to all Pods in the trusted namespace or local frontends, broader than AND.
- **Question 8:** All namespaces.
- **Question 9:** The role matches, but the namespace label is `other`, which does not match the trusted peer; the Pod-only peer only matches Pods in `netpol-lab`.
- **Question 10:** TCP **8080** on the backend Pod.
- **Question 11:** Client egress to the DNS resolver, UDP/TCP 53, and the actual DNS path of the CNI/NodeLocalDNS.
- **Question 12:** No; A's egress must allow and B's ingress must allow when each direction is isolated.
- **Question 13:** `203.0.113.0–203.0.113.127` in that peer; does not veto allows from other policies.
- **Question 14:** Pod IPs change/get reused, and NAT/Service routing differs by CNI; use Pod/namespace labels.
- **Question 15:** Potentially yes, because it only selects the namespace without filtering by Pod role.
- **Question 16:** Check CNI support/enforcement, selectors/labels, other allow policies, flow state/NAT, and actual source.
- **Question 17:** Output only shows individual policies; you must evaluate Pod isolation and union rules per direction.
- **Question 18:** The proxy/LB may originate a connection to the backend using the proxy's identity/IP; after NAT, the original client IP is no longer seen.
- **Question 19:** No; requires Gateway/Ingress/controller/service mesh/app authorization by HTTP route/path.
- **Question 20:** No portable guarantee; depends on flow tracking and CNI.
- **Question 21:** The CNI might not enforce and all clients might be allowed; you must test a blocked source.
- **Question 22:** A namespace label change can expand permissions across multiple policies in other namespaces.
- **Question 23:** Identify A/B, policies selecting A egress/B ingress, compute the union of rules in both directions, verify source/dest/ports, then test the dataplane.
- **Question 24:** No; containers in the same Pod share a network namespace.
- **Question 25:** Inventory flows and owners, test in staging, apply narrow Pod/namespace default deny, allow DNS/metrics/backup/official apps, test allow+deny, canary, monitor, and have rollback ready.

## 20. Checklist for safe NetworkPolicy deployment

| Item to verify | Evidence or action |
| --- | --- |
| Correct cluster and namespace | `kubectl config current-context`, namespace owner, use `-n` |
| CNI enforces NetworkPolicy | Support documentation + real allow/deny traffic tests |
| Exact Pods selected | `spec.podSelector` matches actual Pod labels in policy namespace |
| Clear isolation direction | Explicit `policyTypes: Ingress/Egress`, nothing omitted |
| Sources/destinations categorized | Pod-only, namespace-only, namespace AND Pod, or ipBlock |
| No AND/OR confusion | Selectors in same peer item = AND; separate peers/rules = OR |
| No assumption of deny-priority | Audit **all** NetworkPolicies selecting the Pod and union allow rules |
| Namespace labels governed | RBAC/admission prevents untrusted namespaces from labeling themselves trusted |
| CIDR/except verified | Real ranges, no TEST-NET, understand NAT/IP family |
| Correct port/protocol | Distinguish Service port vs. backend Pod port; TCP/UDP/SCTP if supported |
| DNS not unintentionally blocked | Resolver, CoreDNS/NodeLocal DNS, UDP/TCP 53 per dataplane |
| Application/Service Ready | Pod readiness, Service selector, EndpointSlice, and app listener |
| Both directions checked | Source Pod egress and destination Pod ingress when isolated |
| Dependent systems not missed | Metrics, logging, admission webhooks, backup, object storage, API server |
| Ingress/Gateway allowed appropriately | Real proxy source, backend NetworkPolicy, external LB/firewall |
| Default deny not treated as absolute | HostNetwork, node, CNI extensions, and flow state evaluated |
| Observability in place | Logs/flow logs, metrics, request IDs, policy metadata, and owners |
| Revision-based rollback ready | Reviewed GitOps/manifest policies; do not arbitrarily open `from: [{}]` |
| Allowed source tested | Request to exact endpoint and port succeeds |
| Disallowed source tested | New request is genuinely blocked; not due to DNS/app failure |
| Application security maintained | TLS/mTLS, authentication/authorization, and secrets remain mandatory |

## 21. Lab cleanup following ownership principles

**Clean up only the resources you created in the three lab namespaces.** Before deleting:

~~~bash
kubectl -n netpol-lab get pods,services,networkpolicies
kubectl -n netpol-trusted get pods,networkpolicies
kubectl -n netpol-other get pods,networkpolicies
kubectl -n netpol-lab get pvc
kubectl -n netpol-trusted get pvc
kubectl -n netpol-other get pvc
~~~

If the lab uses a shared namespace provided by an administrator, **do not delete the namespace**; delete only the exact resources you created that are no longer in use:

~~~bash
kubectl -n netpol-trusted delete networkpolicy isolate-trusted-client-egress --ignore-not-found
kubectl -n netpol-lab delete networkpolicy allow-echo-callers isolate-echo --ignore-not-found
kubectl -n netpol-lab delete pod echo-server client-local --ignore-not-found
kubectl -n netpol-trusted delete pod client-trusted --ignore-not-found
kubectl -n netpol-other delete pod client-other --ignore-not-found
kubectl -n netpol-lab delete service echo-svc --ignore-not-found
~~~

If the three namespaces **were newly created by you specifically for this lesson**, you have verified there are no workloads/PVCs/Secrets/CustomResources belonging to others, and you are allowed to delete them, you can clean up all namespaces:

~~~bash
kubectl delete namespace netpol-lab
kubectl delete namespace netpol-trusted
kubectl delete namespace netpol-other
~~~

**Deleting a namespace is a destructive action affecting many namespaced resources**, not just the types shown by `kubectl get all`. Do not delete shared namespaces, do not delete cluster-wide CNI network policies, do not alter node labels/taints, and do not delete NetworkPolicies managed by other teams to clean up lab results.

## Key takeaways

**Standard NetworkPolicy describes a connection allow model by Pod, namespace, and address range: `spec.podSelector` selects the Pods to protect in the policy's namespace; `ingress.from`/`egress.to` selects peers using `podSelector`, `namespaceSelector`, or `ipBlock`; `ports` restricts transport/port.** A standalone Pod selector in a peer selects Pods in the same namespace; a standalone `namespaceSelector` selects all Pods in matching namespaces; **`namespaceSelector` + `podSelector` in the same peer is AND**, while multiple peers/rules are OR. A Pod is only restricted in a direction that a policy has selected to isolate, and **all allow rules are unioned — there is no high-priority deny rule in standard NetworkPolicy**. For a connection between two Pods, **both source egress and destination ingress may need to allow it**. Valid YAML alone does not guarantee enforcement: you must have a capable CNI, check DNS, Service/EndpointSlice, NAT, node traffic, and test **both allowed and blocked sources**. Rolling out policies from a narrow scope, governing labels, monitoring flows, and maintaining a rollback plan keeps Kubernetes network segmentation **evidence-based, avoids unintended service outages, and prevents confusing NetworkPolicy with application authentication**.
