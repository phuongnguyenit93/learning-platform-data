# Checking NetworkPolicy in Both Ingress and Egress Directions

An application `checkout` running in Kubernetes calls service `payments` via `payments.payments.svc.cluster.local:8443`. DNS returns the right ClusterIP address and `kubectl get pods` shows all Pods `Running`, `Ready`. Yet TCP connections time out. An operator finds a NetworkPolicy in namespace `payments` with a rule allowing TCP/8443 ingress from namespace `checkout` and concludes "the Kubernetes firewall is open." That conclusion is **incomplete**: the source Pod in `checkout` may be under **egress isolation** and disallowed from sending to the destination Pod; or the ingress rule includes `namespaceSelector` and `podSelector` whose labels do not match. Even when both policy directions are right, the failure can still lie in DNS, Service endpoints, the CNI data plane, routing, the TCP listener, TLS, or HTTP.

This lesson belongs to the **Kubernetes** chapter of the `NETWORK_TROUBLESHOOTING` module: practicing diagnostic workflow from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP, relying on evidence rather than changing configuration by guesswork. The direct topic is **evaluating standard Kubernetes NetworkPolicy across both ingress and egress**: determining which Pods are selected, which flows are permitted, the boundaries of what policy does not control, and how to correlate with live traffic. All collection commands in this lesson prioritize **read-only** inspection; policy YAML snippets are **examples to understand mechanics or for authorized labs**, never to be applied arbitrarily to a live cluster.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **ingress** to a destination Pod from **egress** leaving a source Pod, separating them from the Kubernetes **`Ingress` resource**, Gateway API, and cloud/VPC rules.
- Accurately interpret `podSelector`, `namespaceSelector`, `ipBlock`, `policyTypes`, `ingress`/`egress`, `ports`, `protocol`, and port numbers.
- Determine **isolated/not isolated** status for each Pod **per direction**; understand **additive allow** semantics and the absence of rule precedence/explicit deny in the standard NetworkPolicy API.
- Evaluate a Pod A → Pod B connection when **both egress on A and ingress on B** must permit the flow; understand return traffic on permitted connections.
- Distinguish **AND** of `namespaceSelector + podSelector` inside **the same peer** from **OR** across **two separate peers**.
- Use read-only `kubectl` to inspect labels/namespaces, NetworkPolicies, Pod IPs, Services/EndpointSlices, protocols/ports, CNI, and DNS status.
- Design a test matrix across namespaces, forward/return directions, TCP/UDP, IPv4/IPv6, Pod IP vs. Service VIP, and external endpoints over defined time windows.
- Isolate **NetworkPolicy** failures from DNS, `kube-proxy`/eBPF Service translation, SNAT/DNAT, NodeLocal DNSCache, routing, proxies, TLS/HTTP, and missing CNI enforcement.
- Write evidence-backed reports stating certainty levels and proposing the **narrowest** policy change, with positive/negative tests and a rollback plan.

## 2. What Does Kubernetes NetworkPolicy Control?

**NetworkPolicy** is a Kubernetes resource `networking.k8s.io/v1` scoped **within a namespace**, selecting **Pods** by labels and declaring which ingress/egress connections are **permitted** at the IP/transport layer according to the network plugin's implementation capabilities.

| Object | Meaning in This Lesson | Do Not Confuse With |
| --- | --- | --- |
| **NetworkPolicy ingress** | Flows **entering a Pod selected by the policy** | The `Ingress` resource routing HTTP/HTTPS into the cluster |
| **NetworkPolicy egress** | Flows **leaving a Pod selected by the policy** | Internet gateway, NAT gateway, or egress proxy |
| **Namespace** | Scope where the policy lives and its initial Pod pool | Scope of a cross-namespace Service DNS name |
| **Pod selector** | Selects Pods by labels; namespace-scoped by selector position | Deployment name or Kubernetes Service selector automatically |
| **Peer selector** | Selects allowed sources (ingress) or destinations (egress) | Actual NAT/Service-translated IPs, which may not align identically |
| **Port/protocol** | L4 condition on flows matching a peer | URL path, TLS SNI, HTTP verb, JWT, or app authorization |

**Fundamental boundary:** Standard NetworkPolicy does not define URL rules, HTTP headers, DNS hostnames, or certificate trust. To enforce identity/FQDN/L7 rules or **explicit deny/priority**, some CNIs offer **custom policies/CRDs**; those are not default semantics of standard `kind: NetworkPolicy` and must be inspected separately.

### 2.1. Architecture of a Cross-Namespace Request

~~~mermaid
flowchart LR
    A["Pod checkout/api<br/>namespace checkout"] --> E["Source Pod egress policy<br/>must permit"]
    E --> D["DNS/service routing<br/>ClusterIP → backend Pod"]
    D --> I["Destination Pod ingress policy<br/>must permit"]
    I --> B["Pod payments/server<br/>namespace payments"]
    B -. "Return traffic of allowed connection" .-> A
~~~

This diagram illustrates **evaluation logic**, not a guarantee of fixed ordering between egress policy and DNAT/Service lookup across every CNI. Clusters may enforce policy via iptables, nftables, eBPF, or another engine, and **the addresses seen at the policy hook** depend on whether NAT occurs before or after. For Service VIP/NodePort/LoadBalancer issues, verify the real implementation.

## 3. Decision Rules: Default Allow, Then Isolate per Direction

In the **standard NetworkPolicy model**:

1. If a Pod is **not selected by any NetworkPolicy for ingress**, its ingress is **non-isolated** under standard NetworkPolicy and allowed by default in that direction.
2. Similarly, if **no policy selects the Pod for egress**, egress is allowed by default under standard NetworkPolicy.
3. Once **at least one policy selects the Pod and includes that direction in `policyTypes`**, the Pod becomes **isolated in that direction**. All **allow** rules from every policy selecting the Pod in that direction are unioned; anything outside those allow rules is blocked under standard NetworkPolicy.
4. Policies do not form an ordered firewall `rule 1 → rule 2 → first-match`, nor is there a standard `deny` field.
5. When the source Pod is egress-isolated and the destination Pod is ingress-isolated, **both** must simultaneously allow the flow. If one side is non-isolated, that side does not block the flow under standard NetworkPolicy, though other layers may.

### 3.1. Decision Table for Pod A → Pod B

| Egress A | Ingress B | Result at Standard NetworkPolicy Layer |
| --- | --- | --- |
| A not egress-isolated | B not ingress-isolated | **Allow** at NetworkPolicy layer |
| A allows to B:port | B not ingress-isolated | **Allow** at NetworkPolicy layer |
| A not egress-isolated | B allows from A:port | **Allow** at NetworkPolicy layer |
| A allows to B:port | B allows from A:port | **Allow** at NetworkPolicy layer |
| A blocks to B:port | B allows from A:port | **Block**: source egress does not permit |
| A allows to B:port | B blocks from A:port | **Block**: destination ingress does not permit |
| A blocks | B blocks | **Block** on at least both sides |

**Allow at the NetworkPolicy layer** does not imply TCP will handshake: the Service may lack endpoints, node/cloud firewalls may block, the server may not be listening, VPN routes may be wrong, TLS verification may fail, or the CNI may not enforce policy properly.

### 3.2. Rules Are Additive, Never "Deny Overrides Allow"

Suppose Pod B is selected by three NetworkPolicies:

- Policy 1: allows TCP/8443 ingress from namespace `checkout`.
- Policy 2: allows TCP/8443 ingress from namespace `reporting`.
- Policy 3: specifies `policyTypes: [Ingress]` with **no ingress rules**.

The result is the **union** of allowed sources from Policies 1 and 2. Policy 3 **does not erase** the allowances granted by the other policies. Therefore, a policy named `deny-all` cannot "re-block" a flow allowed by another standard NetworkPolicy.

**Out-of-scope exception:** Some CNIs implement extended global/network policies, explicit denies, or priorities. Those **can block traffic** even when all standard NetworkPolicies allow it. Inspect extensions, host firewalls, and cloud policies if your organization uses them.

## 4. Keyword Definitions and Selector Semantics

| Field | Where? | Meaning |
| --- | --- | --- |
| `metadata.namespace` | NetworkPolicy | Namespace holding the policy; `spec.podSelector` evaluates Pods here |
| `spec.podSelector` | Policy top level | Selects Pods **protected by the policy** inside that namespace |
| `spec.policyTypes` | Policy top level | `Ingress`, `Egress`, or both directions isolated for selected Pods |
| `spec.ingress[]` | Policy top level | Allow rules for traffic **entering selected Pods** |
| `spec.egress[]` | Policy top level | Allow rules for traffic **leaving selected Pods** |
| `ingress[].from[]` | Inside an ingress rule | Permitted sources; one peer item can combine selectors |
| `egress[].to[]` | Inside an egress rule | Permitted destinations |
| `ports[]` | Inside a rule | Permitted protocol + destination port(s) |
| `namespaceSelector` | Inside a peer | Selects namespaces by labels |
| `podSelector` | Inside a peer | Selects Pods by labels; if paired with `namespaceSelector` in the same peer, evaluates within selected namespaces |
| `ipBlock.cidr` | Inside a peer | Selects IP range by CIDR; `except` excludes valid sub-ranges |

### 4.1. `podSelector: {}` Differs from `namespaceSelector: {}`

- `spec.podSelector: {}` **at the NetworkPolicy level**: selects **all Pods in the policy's namespace**.
- `podSelector: {}` **inside a peer without `namespaceSelector`**: selects **all Pods in the policy's namespace** (per peer semantics).
- `namespaceSelector: {}` in a peer: selects **all namespaces**, and without a `podSelector` imposes no Pod label restriction.
- `namespaceSelector: {}` plus `podSelector: {matchLabels: {app: client}}` **in the same peer**: selects only `app=client` Pods across **all namespaces**.
- `ipBlock` is a separate peer choice and cannot be arbitrarily mixed with `podSelector`/`namespaceSelector` in **the same peer item**.

**Do not equate** an empty peer item `{}` with `namespaceSelector: {}`: `from: - {}` represents an unconstrained peer and may be broader than intended. Write explicit selectors and verify API semantics.

### 4.2. AND Within a Peer; OR Between Peers

These two YAML snippets **mean different things**, despite containing the exact same two selectors:

~~~yaml
# Example 1: SAME from item => namespace AND pod.
# Allows app=web Pods IN namespaces labeled team=frontend.
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
    podSelector:
      matchLabels:
        app: web
~~~

~~~yaml
# Example 2: TWO from items => OR.
# Allows ALL Pods in namespaces labeled team=frontend OR
# any app=web Pod in the policy's own namespace.
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
  - podSelector:
      matchLabels:
        app: web
~~~

A single indentation or hyphen mistake can widen access unexpectedly or block the intended source. When debugging, **read the raw YAML indentation**, not only the prose summary in `kubectl describe`.

## 5. When Does a NetworkPolicy Make a Pod Ingress-Isolated?

Example policy selecting only `app=payments` Pods in namespace `payments`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-only
  namespace: payments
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
              kubernetes.io/metadata.name: checkout
      ports:
        - protocol: TCP
          port: 8443
~~~

Provided the CNI enforces NetworkPolicy and namespace label `kubernetes.io/metadata.name=checkout` exists, this policy:

- Selects **`app=payments`** Pods in namespace **`payments`**.
- Allows **TCP/8443 ingress** from Pods in the namespace named `checkout`.
- **Does not** isolate egress on `payments` Pods because `policyTypes` lists only `Ingress`.
- **Does not** grant egress on `checkout` Pods if they are egress-isolated by another policy.
- **Does not** prove `payments` Pods actually **listen on port 8443**, that Service `targetPort` is configured properly, or that TLS will succeed.

`kubernetes.io/metadata.name` is the standard namespace label automatically set on modern Kubernetes clusters (since Kubernetes 1.22). **Still verify actual labels with `kubectl get ns --show-labels`**; on older clusters or custom setups, rely on stable, unique managed labels per policy.

### 5.1. Why Does an `ingress`-Only Policy Not Isolate Egress?

A NetworkPolicy can apply to a single direction. `policyTypes: [Ingress]` isolates ingress; **without `Egress`**, selected Pods are not egress-isolated **by that policy**. However, if **another policy** selects the same Pods with `policyTypes: [Egress]`, egress is isolated. To know true state, collect **all** NetworkPolicies selecting the Pod, not just one file.

### 5.2. `policyTypes` Defaulting

To avoid ambiguity, **always write `policyTypes` explicitly** in examples and proposals. If omitted, Kubernetes defaults `Ingress` and adds `Egress` when `egress` rules are present per API semantics. A policy with an empty `egress: []` while omitting `policyTypes: [Egress]` **is not** a reliable way to create default-deny egress. To isolate egress with zero allow rules, write explicitly:

~~~yaml
policyTypes:
  - Egress
egress: []
~~~

**Read the object stored by the API**, not just source YAML in Git; admission, defaulting, GitOps controllers, and policy templating can alter the effective object.

## 6. Exact Default Deny for Ingress, Egress, and Both

The following manifests are **instructional examples**, not commands to `kubectl apply`.

### 6.1. Isolate All Ingress in a Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

This policy selects **all Pods in namespace `demo`** and isolates their ingress. If **no other policy allows ingress**, new ingress connections are blocked under standard NetworkPolicy. It **does not** isolate egress.

### 6.2. Isolate All Egress in a Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

In this namespace, Pods cannot initiate new egress connections to DNS, databases, or the Internet unless **other allow policies exist**. Never apply this to a production namespace without cataloging DNS, API, metrics, auth, and required dependencies first.

### 6.3. Isolate Both Directions

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

**There is no "deny applied last" ordering**: if another policy allows a port, source, or destination, that allowance still joins the allow set in that direction. Restrictions outside standard NetworkPolicy (CNI policies, node firewalls, cloud SGs) can still apply.

### 6.4. An Empty Rule Can Open an Entire Direction

~~~yaml
# VERY BROAD — example NOT for production unless explicitly intended.
policyTypes:
  - Ingress
ingress:
  - {}
~~~

`ingress: - {}` means **one ingress allow rule with no source or port restrictions**; it is completely different from `ingress: []`, which means **zero allow rules**. For egress:

~~~yaml
# VERY BROAD — permits egress to all destinations/ports per standard NP.
policyTypes:
  - Egress
egress:
  - {}
~~~

This is a dangerous pitfall when editing indentation or generating YAML via templates. Before calling a policy "default deny," **inspect the actual array values**.

## 7. Both Sides Must Permit a Connection

Suppose:

~~~text
Source Pod: checkout/api-7f...  namespace=checkout
            labels: app=api, tier=frontend
            IP=10.244.1.20

Dest Pod:   payments/pay-56...  namespace=payments
            labels: app=payments, tier=backend
            IP=10.244.2.30; listens TCP/8443

Service:    payments.payments.svc.cluster.local
            ClusterIP=10.96.20.40; port=8443 → targetPort=8443
~~~

The flow is **TCP `10.244.1.20:ephemeral → 10.244.2.30:8443`** after Service resolution to the backend. Check in order:

1. **Source `checkout/api`:** Does any policy select `app=api` with `Egress`? If so, does its allow peer include the `payments` Pod, protocol TCP, and destination port 8443?
2. **Destination `payments/pay`:** Does any policy select `app=payments` with `Ingress`? If so, does its allow peer include the `checkout` source Pod and TCP/8443?
3. Do other policies also select the same Pods and **add extra allowances**?
4. Do actual namespace and Pod labels match? A **non-matching** label means the rule does not apply to the expected object.
5. Does the CNI evaluate Service ClusterIP connections as Pod IP after DNAT? Verify the real implementation when behavior looks unexpected.

### 7.1. Egress Example on `checkout` Side

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-to-payments
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments
          podSelector:
            matchLabels:
              app: payments
      ports:
        - protocol: TCP
          port: 8443
~~~

This policy is an **egress allow** for `app=api` in `checkout` to `app=payments` Pods in `payments` on TCP destination port 8443. It **does not permit DNS** if the source Pods are egress-isolated with no separate DNS allow rule. Nor does it **fix** ingress in namespace `payments`.

### 7.2. Ingress Example on `payments` Side

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-from-checkout
  namespace: payments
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
              kubernetes.io/metadata.name: checkout
          podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8443
~~~

When both selectors match, allow rules exist on both sides, DNS is resolved, and the CNI enforces policy, standard NetworkPolicy permits the flow. **Unlike "opening a port on a host firewall,"** the source cannot freely connect to every destination, nor is the destination open to every source.

## 8. Port and Protocol: Always Confirm the Destination Port

| Example | Meaning | Pitfall |
| --- | --- | --- |
| `protocol: TCP; port: 8443` | Allows TCP traffic to **destination port 8443** | Does not mean source port 8443 |
| `protocol: UDP; port: 53` | Allows UDP DNS port 53 | Does not allow TCP DNS on large/fallback responses |
| `ports` omitted in a rule | Rule imposes no port/protocol restriction per NP semantics | Easy to over-permit |
| Only `port: 53` with no protocol | Defaults to **TCP** when specified this way | Does not allow UDP/53 |
| `port: "https"` | Named port, typically resolved from the destination Pod's port | Not the DNS name of a Service port |
| `endPort` | Destination port range where supported by API/plugin | Verify cluster version/CNI; not universally supported |

### 8.1. Service Port Differs from Pod `targetPort`

~~~yaml
# Example Service: frontend calls port 443, backend Pod listens on 8443.
apiVersion: v1
kind: Service
metadata:
  name: payments
  namespace: payments
spec:
  selector:
    app: payments
  ports:
    - name: https
      protocol: TCP
      port: 443
      targetPort: 8443
~~~

With policy enforcement on the backend Pod on a **post-DNAT** flow, the evaluated destination port is typically **8443**. However, whether policy sees the Service port or the `targetPort`/Pod IP depends on Kubernetes Service implementation, NAT, and CNI; therefore, with ClusterIP, **test Pod IP and Service IP side by side** in a lab or via authorized endpoints and verify the CNI dataplane. Never use `Service port: 443` as proof that a NetworkPolicy rule `port: 443` works for the backend.

### 8.2. DNS Uses UDP and TCP; HTTPS Can Use TCP or QUIC/UDP

Standard DNS uses UDP/53 and TCP/53; some setups use DoT/DoH or NodeLocal DNSCache. HTTPS/HTTP2 normally uses TCP/443, while HTTP/3/QUIC uses UDP/443. If an app switches to QUIC, a NetworkPolicy allowing only TCP/443 **does not allow UDP/443**. Do not open all UDP before verifying the actual client and protocol.

## 9. DNS Egress: Classic Reason for "Cannot Call Service"

After applying egress isolation, an application calling `payments.payments.svc.cluster.local` may report:

~~~text
lookup payments.payments.svc.cluster.local:
  read udp 10.244.1.20:53312→10.96.0.10:53: i/o timeout
~~~

This never even reaches payments TCP: the **DNS query itself is blocked** (or another DNS issue exists). A policy permitting only TCP/8443 to `payments` Pods is **not enough** if the app also needs DNS.

### 9.1. Example Allowing DNS Egress Only to Selected CoreDNS Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-cluster-dns
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: api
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

This **example works only if** CoreDNS Pods actually carry `k8s-app=kube-dns` in namespace `kube-system` **and the dataplane matches backend Pods after translation**. Clusters may use different labels, NodeLocal DNSCache on a link-local address, DNS sidecars, or out-of-namespace DNS proxies—in which case this policy **may fail to permit real DNS**. Always inspect **Pod `/etc/resolv.conf`, the `kube-dns` Service, EndpointSlices, CoreDNS IPs/labels, DNS client path, and CNI** before choosing peers.

### 9.2. Read-Only Commands to Verify DNS

~~~bash
# Lock exact cluster context/namespace first; all commands are read-only.
kubectl config current-context
kubectl get svc -n kube-system -o wide
kubectl get pods -n kube-system --show-labels -o wide
kubectl get endpointslices -n kube-system -o wide

# Inside an existing Pod with exec permission:
kubectl exec -n checkout deploy/api -- cat /etc/resolv.conf

# Only if image already includes tools; do not install packages onto production Pods.
kubectl exec -n checkout deploy/api -- getent hosts payments.payments.svc.cluster.local
~~~

`kubectl exec` spawns a process inside the workload, requires RBAC, and carries minor overhead; distroless images lack `getent`. `kubectl get endpointslices -n kube-system` can return many rows; filter for the specific Service once its name and labels are confirmed. **Never create debug Pods with `kubectl run` in production without approval.**

### 9.3. When DNS Fails to Resolve Yet Pod IP Connects

This separates **DNS egress/config** from the **Pod network path**. Still, connecting directly to a Pod IP bypasses the Service, skips proxies or breaks TLS hostnames, and backend IPs change across rollouts. Never hardcode a Pod IP in app config as a permanent workaround for DNS.

## 10. NetworkPolicy and Service: Checking the Final Path to the Pod

A Kubernetes Service ClusterIP picks one or more backend endpoints. **Standard NetworkPolicy primarily selects Pods**, not Services by `metadata.name`. Therefore:

- A policy's `podSelector` matches **Pod labels**, not automatically `Service.spec.selector` if the two differ.
- When an app calls `payments.payments.svc`, Service lookup may run via `kube-proxy` iptables/IPVS or eBPF; `kube-proxy` may not exist in an eBPF replacement dataplane.
- Destination/source IPs and ports **before vs. after DNAT/SNAT** can differ, especially with NodePort, LoadBalancer, `ExternalTrafficPolicy`, and hairpin traffic.
- Whether an `ipBlock` rule matches the **Service ClusterIP** or the **backend Pod IP** depends on the CNI and NAT hook; never assume all dataplanes inspect the same tuple.

### 10.1. Read-Only Observation Sequence

~~~bash
# Exact context, Service endpoints, and real labels.
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o wide
kubectl get pods -n payments --show-labels -o wide

# Policies in BOTH namespaces — not just the Service namespace.
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Inspect:

1. Service `port`, `targetPort`, `protocol`, `selector`.
2. Which Pod IPs, ports, and `ready` states EndpointSlices hold.
3. Which Pods in that endpoint list are selected by NetworkPolicy.
4. Which DNS A/AAAA record the client Pod uses, and whether a proxy/sidecar sits in path.
5. When proving a fault, run controlled tests to **both backend Pod IP and Service VIP** (without breaking TLS hostnames) and record differences to trace Service translation.

### 10.2. Caution Regarding `kube-proxy`/eBPF

If `Pod IP:port` succeeds while `Service VIP:port` fails, inspect **Service endpoint selection, `kube-proxy`/eBPF service handling, NodeLocal interception, port translation, session affinity, and dataplane policy hooks**. Do not assume NetworkPolicy is wrong just because Pod labels match; nor assume ClusterIP routing works solely because DNS succeeded.

## 11. `ipBlock`: Better Suited for External IPs Than Identifying Pods

`ipBlock.cidr` specifies an IP range and can carve out sub-ranges with `except`:

~~~yaml
# Illustrative example for egress to an external range.
# 198.51.100.0/24 is TEST-NET for documentation; do not use
# as a live Internet test target.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: report-to-partner
  namespace: reporting
spec:
  podSelector:
    matchLabels:
      app: report
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 198.51.100.0/24
            except:
              - 198.51.100.128/25
      ports:
        - protocol: TCP
          port: 443
~~~

Theoretical meaning: allows TCP/443 from `app=report` Pods to IPs inside `198.51.100.0/24` **excluding the upper half `198.51.100.128/25`**. `except` must be a CIDR strictly inside the specified `cidr`; it is not a cluster-wide "priority deny" syntax.

### 11.1. Why Avoid `ipBlock` to Identify Source Pods?

Pod IPs are ephemeral, clusters can span multiple Pod CIDRs, and whether SNAT/DNAT runs before or after the policy hook **differs across CNIs**. The Kubernetes NetworkPolicy API does not mandate a universal NAT order ensuring `ipBlock` on Pod IPs or Service VIPs behaves identically across every plugin. For normal Pod-to-Pod traffic, prefer **`namespaceSelector`/`podSelector`** rather than hardcoding Pod IPs.

### 11.2. Public Endpoints Can Use Multiple IPs and CDNs

If an app calls `api.partner.example` over the Internet, standard NetworkPolicy **does not support domain-name FQDN selection**; `ipBlock` understands CIDRs only. DNS/CDNs can rotate IPs by region/time, IPv4/IPv6, proxies, and egress NAT. A static IP list can cause timeouts when endpoints rotate; FQDN egress enforcement requires a **CNI extension, egress proxy, or secure gateway** with verified behavior rather than expecting standard NetworkPolicy to provide it.

## 12. Namespace Labels and Pod Labels: Why "Right Rules" Fail to Match

A validly stored policy does not guarantee its selectors match the objects you expect.

### 12.1. Commands to Verify Real Labels

~~~bash
kubectl get namespace checkout payments --show-labels
kubectl get pods -n checkout --show-labels -o wide
kubectl get pods -n payments --show-labels -o wide

# Inspect specific Pods identified in the incident.
kubectl get pod api-7f... -n checkout -o yaml
kubectl get pod pay-56... -n payments -o yaml

# Read raw API YAML of NetworkPolicies, not just NAME/AGE.
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Pod names `api-7f...` and `pay-56...` are **placeholders**; replace them with real names returned by `kubectl get pods`. Pod/Policy manifests can hold env metadata, internal IPs, or sensitive annotations; collect only within authorization and redact appropriately.

### 12.2. Label Selectors Check Exact Equality/Expressions, Not "Close Enough"

- `app: payments` ≠ `app: payment`, `app.kubernetes.io/name: payments`, or `app: Payments`.
- `namespaceSelector.matchLabels.team: checkout` does not select a namespace merely named `checkout` if it **lacks the label `team=checkout`**.
- `matchExpressions` supports operators such as `In`, `NotIn`, `Exists`, `DoesNotExist`; a policy may select more or fewer targets than `matchLabels` suggests.
- Labels on live Pods can differ from the Deployment template due to rollouts, versions, mutating admission, or controllers.
- Namespace labels can also be changed by GitOps/automation. Always read the **live effective objects at incident time**, not just Git repo files.

### 12.3. Policy Lives in the Target Namespace; Selectors Have Distinct Roles

~~~text
NetworkPolicy metadata.namespace = payments
spec.podSelector = app=payments
  → Selects protected payments Pods (in payments namespace)

spec.ingress[].from[].namespaceSelector = name=checkout
  → Selects source namespace checkout

spec.ingress[].from[].podSelector = app=api
  → Within selected source namespace, narrows to Pod app=api
~~~

If an operator confuses `spec.podSelector` with the source selector, they can create a policy selecting **zero Pods** in namespace `payments`: valid YAML that neither isolates nor opens traffic for the intended backend.

## 13. Common Diagnostic Pitfalls

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Inspecting only the destination namespace's policies | Source may be egress-isolated | Collect policies selecting **both source and destination Pods** |
| Treating a `default-deny` NetworkPolicy as overriding all allows | Standard NetworkPolicies use **additive allow** | Compute the union of rules per direction |
| Writing `namespaceSelector` and `podSelector` as two peer elements | Turns **AND into OR**, widening access | Combine them in one peer element for **AND** |
| Reading policy-level `podSelector: {}` as all Pods cluster-wide | Applies only to all Pods **in the policy's namespace** | Track namespace and selection scope |
| Omitting `policyTypes` when blocking egress via `egress: []` | Defaulting may isolate ingress only | Set `policyTypes: [Egress]` explicitly |
| Seeing `ingress: - {}` and calling it deny-all | That is an allow-all ingress rule | Distinguish `[]` from `- {}` |
| Allowing TCP/53 while forgetting UDP/53 | DNS clients normally use UDP/53 | Inspect DNS path and permit matching protocols |
| Checking only Service port 443 when backend listens on 8443 | Service `targetPort` and policy hook can differ | Check EndpointSlice backend ports and CNI path |
| Using `ipBlock` on Pod CIDRs as identity | Pod IPs/NAT are dynamic and CNI-dependent | Use namespace/pod selectors whenever possible |
| Calling any failed TCP test a policy drop | Could be DNS/route/Service/listener/NAT | Collect per-phase errors and dataplane evidence |
| Treating `Running` Pods as network healthy | Running/Ready does not prove all TCP/TLS paths | Probe exact source, port, request, and logs |
| Allowing ingress 443 and assuming HTTP/3 works | QUIC uses UDP/443 | Verify actual transport protocol |
| Assuming policy allow means cloud firewall allows | Multiple independent security layers exist | Check CNI extensions, node/cloud SGs, host firewalls |

## 14. Inspecting NetworkPolicy via Kubernetes API Using a Read-Only Workflow

**Never start by modifying policies.** First capture a **timestamped configuration snapshot** for the right cluster context, both namespaces, and Pod endpoints.

### 14.1. Confirm Cluster/Context and Permissions

~~~bash
# Read-only: ensure staging vs. production clusters are not mixed up.
kubectl config current-context
kubectl cluster-info

# Verify permissions on specific resources without requesting cluster-admin.
kubectl auth can-i get networkpolicies -n checkout
kubectl auth can-i list networkpolicies -n checkout
kubectl auth can-i get pods -n payments
kubectl auth can-i get endpointslices.discovery.k8s.io -n payments

# Record UTC time on the kubectl host; cross-check node clocks.
date -u '+%Y-%m-%dT%H:%M:%SZ'
~~~

`kubectl cluster-info` may expose internal management endpoints; use/record strictly within authorization. Never switch contexts by guesswork. If RBAC denies reading policies in a namespace, **report an evidence gap**, rather than assuming "that namespace has no NetworkPolicy."

### 14.2. Collect Exact Objects and Labels

~~~bash
# Actual namespace labels and Pod labels/IPs.
kubectl get ns checkout payments --show-labels
kubectl get pods -n checkout --show-labels -o wide
kubectl get pods -n payments --show-labels -o wide

# All policies in both namespaces, not just one suspect policy.
kubectl get netpol -n checkout -o yaml
kubectl get netpol -n payments -o yaml

# Describe a specific policy as a supplement, not a replacement for YAML.
kubectl describe networkpolicy checkout-to-payments -n checkout
kubectl describe networkpolicy payments-from-checkout -n payments

# Existing Service and backend endpoints.
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml
~~~

If policies or Pods use `matchExpressions`, compute the **actual matching Pod set** rather than substituting Deployment names for labels. A newly rolled-out Pod carrying modified labels via admission can have different isolation status than an older Pod behind the same Service.

### 14.3. Minimum Evidence Record

| Attribute | Source | Value to Store |
| --- | --- | --- |
| Cluster/context, UTC timestamp | kubeconfig / shell | Context name and measurement timestamp |
| Source Pod | `get pods -o wide --show-labels` | Namespace, labels, Pod IP, node |
| Destination Pod | `get pods -o wide --show-labels` | Namespace, labels, Pod IP, node |
| Service | `get svc` | ClusterIP, `port`, `targetPort`, protocol |
| Backend | EndpointSlice | Pod IP, port, `ready/serving/terminating` if present |
| Policies selecting source | `get netpol -o yaml` | `podSelector` match, `policyTypes` Egress, allow union |
| Policies selecting destination | `get netpol -o yaml` | `podSelector` match, `policyTypes` Ingress, allow union |
| Test outcomes | App/CLI logs | DNS/TCP/TLS/HTTP phases, error, request ID |
| Dataplane | CNI/node telemetry when permitted | Policy verdict, identity, drops, NAT, route |

Only with the **complete set of policies selecting both Pods** can you evaluate allow vs. block. A policy that does not select a Pod **has zero effect on it**, even if named `default-deny`.

## 15. Computing "Effective Allow" on Paper Before Touching Live Traffic

Suppose three policies exist **in namespace `checkout`**:

~~~text
Source Pod: checkout/api
labels: app=api, version=v2

P1: selector app=api;  policyTypes=[Egress];  egress=[]
P2: selector app=api;  policyTypes=[Egress];
    allow to namespace payments AND Pod app=payments, TCP/8443
P3: selector app=api;  policyTypes=[Egress];
    allow to kube-system AND Pod k8s-app=kube-dns, TCP/53 + UDP/53

Egress isolation: YES (P1, P2, P3 all select Egress).
Effective egress allow = union(P2, P3).
P1 does not "override-deny" P2 or P3.
~~~

Destination `payments/pay`:

~~~text
Destination Pod: payments/pay
labels: app=payments, version=v3

Q1: selector app=payments; policyTypes=[Ingress]; ingress=[]
Q2: selector app=payments; policyTypes=[Ingress];
    allow from namespace checkout AND Pod app=api, TCP/8443
Q3: selector app=payments; policyTypes=[Ingress];
    allow from namespace reporting AND Pod app=report, TCP/8443

Ingress isolation: YES.
Effective ingress allow = union(Q2, Q3).
Q1 does not cancel Q2 and Q3 allowances.
~~~

### 15.1. Outcome Matrix on the Given Pod IPs and Ports

| Source | Destination | Protocol/Port | Source Egress | Dest Ingress | Standard NP Result |
| --- | --- | --- | --- | --- | --- |
| `checkout/api` | `payments/pay` | TCP/8443 | P2 allow | Q2 allow | **Allow** |
| `checkout/api` | `payments/pay` | TCP/443 | No allow rule | No allow rule | **Block** |
| `checkout/api` | CoreDNS Pod with matching label | UDP/53 | P3 allow | Depends on CoreDNS ingress isolation | **Check CoreDNS ingress** |
| `reporting/report` | `payments/pay` | TCP/8443 | If `reporting` not egress-isolated: allow | Q3 allow | **Allow** barring other restrictions |
| `checkout/debug` | `payments/pay` | TCP/8443 | If `debug` not egress-isolated: allow | Q2/Q3 do not match `debug` | **Block** |
| `checkout/api` | Unlisted external IP | TCP/443 | No allow rule | External, dest NP N/A | **Blocked by A egress** |

**Important:** These outcomes are **NetworkPolicy-layer predictions** assuming matching selectors/ports and enforcement, **not executed ping/curl results**. Confirm by measuring from the exact Pod identity and inspecting traffic. For DNS, CoreDNS Pods may also have ingress policies in `kube-system`; depending on the CNI, NodeLocal DNS/proxies and node traffic have distinct rules.

### 15.2. How to Compute Effective Rules for a Specific Pod

~~~text
Pod A Egress Direction:
  Find all policies in A's namespace where spec.podSelector matches A's labels.
  Keep those listing Egress in policyTypes.
  If empty → A is not egress-isolated under standard NP.
  If at least one → allow = union of all egress rules matching the flow.

Pod B Ingress Direction:
  Find all policies in B's namespace where spec.podSelector matches B's labels.
  Keep those listing Ingress in policyTypes.
  If empty → B is not ingress-isolated under standard NP.
  If at least one → allow = union of all ingress rules matching the flow.

Final NP Decision:
  allowed(A→B) = egressAllowed(A→B) AND ingressAllowed(A→B).
~~~

This is a mental model, not a complete YAML parser algorithm. Some CNIs add proprietary/host policies; API server admission/defaulting can make effective objects differ from source files.

## 16. Connectivity Tests: Separating DNS, TCP, and Application

In a live cluster, prefer **existing authorized Pods/diagnostic workloads**. `kubectl exec` runs a temporary process inside an existing Pod and should be used only with authorization and low-load commands. For distroless images lacking tools, never install software or spin up privileged debug Pods.

### 16.1. Test Each Phase from the Exact Source

~~~bash
# Read resolver config in the source Pod (if shell/cat exist).
kubectl exec -n checkout deploy/api -- cat /etc/resolv.conf

# Only if image has getent/nc/curl and endpoint is authorized.
kubectl exec -n checkout deploy/api -- \
  getent hosts payments.payments.svc.cluster.local

# Check TCP reachability; does not prove TLS/HTTP.
# Syntax/timeout flags vary across nc versions.
kubectl exec -n checkout deploy/api -- \
  nc -vz -w 3 payments.payments.svc.cluster.local 8443

# Check HTTPS with TLS validation enabled; never use -k/--insecure.
kubectl exec -n checkout deploy/api -- \
  curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
  https://payments.payments.svc.cluster.local:8443/health
~~~

`nc` tests TCP connect only (some builds handle `-z` differently); with HTTPS, inspect TLS/SNI/certificate chains, HTTP status, and app behavior. `curl` can honor container **`HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`** env vars, routing through a proxy rather than directly to the Service. **Inspect redacted proxy env vars and verbose logs before using test output to judge NetworkPolicy.**

### 16.2. Comparing Service VIP and Backend Pod IP While Preserving TLS Hostname

In an **authorized lab** knowing the real backend Pod IP:

~~~bash
# Illustrates methodology only. Pod IP 10.244.2.30 can change after rollout.
# --resolve preserves hostname/SNI while forcing direct Pod IP connection;
# use --noproxy only if policy permits direct testing and app requires investigating direct path.
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
  --resolve payments.payments.svc.cluster.local:8443:10.244.2.30 \
  https://payments.payments.svc.cluster.local:8443/health
~~~

If the Service port differs from the backend `targetPort`, the **URL port must match** the backend port when testing Pod IP, and you must document that it no longer tests the same Service port/path. `--resolve` does not bypass NAT policy or change backend certificates; it overrides IP resolution while keeping the URL hostname. Never hardcode Pod IPs as a production "fix."

### 16.3. Classifying Results

| Result | Layer to Investigate First | Do Not Jump To |
| --- | --- | --- |
| DNS `NXDOMAIN`/`SERVFAIL` | CoreDNS, search path, headless/service DNS, resolver | NetworkPolicy definitely blocks |
| DNS query timeout | DNS UDP/TCP egress, CoreDNS ingress, NodeLocal DNS, CNI | Destination app TCP/8443 failed |
| DNS OK, TCP SYN timeout | NP egress/ingress, Service/endpoint, routing, node/CNI firewall, listener | TLS certificate is the cause |
| TCP `Connection refused`/RST | Reached a host/backend, yet port not listening or reject policy | Default NetworkPolicy drop (most drops time out) |
| TCP OK, TLS verify FAIL | SNI/SAN/CA/chain/clock, service mesh/TLS proxy | Need to open wider NetworkPolicy ports |
| TLS OK, HTTP 401/403 | App auth/authorization, proxy, or ingress gateway | Kubernetes NetworkPolicy returned 403 itself |
| TLS OK, HTTP 502/504 | Gateway/backend/upstream timeout, service path | NetworkPolicy definitely unrelated (upstream may be blocked) |
| HTTP 200 with wrong body | Cache/app/backend/routing | All business logic succeeded |

**Standard NetworkPolicy does not emit HTTP 403/407/502:** those are HTTP statuses from an application, proxy, or gateway. Still, an NP blocking upstream TCP **can indirectly trigger HTTP 504** at a proxy; correlate both hops.

## 17. Observing the CNI: NetworkPolicy API Only Declares Intent

The Kubernetes API server **only stores the NetworkPolicy spec**. For a policy to **take effect on packets**, the network plugin/CNI and dataplane must **support and enforce it**. A cluster can accept valid NetworkPolicy objects even when the CNI **does not enforce them**.

### 17.1. Why No Block Occurs Despite a Default-Deny Policy

Possibilities:

- Active CNI **does not support NetworkPolicy**, or enforcement is disabled/superseded by another policy engine.
- NetworkPolicy `spec.podSelector` does not match the tested Pod.
- `policyTypes` isolates ingress only while your test evaluates outbound egress.
- Another policy **allows** the flow via union, or an `egress: - {}` rule accidentally allows all.
- Traffic to/from **node/`hostNetwork`** or special endpoints follows CNI-specific semantics rather than pure Pod-to-Pod rules.
- The connection existed before the policy was applied; **connection tracking** and propagation delay make existing sockets behave differently from **new connections**.
- Test ran on a **different cluster context, namespace, or Pod**.
- CNI enforcement failed or the dataplane has not synced the policy; inspect agent logs/metrics.

### 17.2. Information to Gather About the CNI

~~~bash
# List system components to identify plugin, only with RBAC.
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get nodes -o wide

# NetworkPolicy object list (not packet verdict logs).
kubectl get networkpolicy -A

# Depending on plugin, policy/agent logs may sit in another namespace;
# verify exact names from inventory rather than assuming kube-system.
~~~

Do not guess CNI capabilities from a DaemonSet name alone: clusters may use CNI chaining, `kube-proxy` replacement, eBPF CNIs, service meshes, or extended policies. **Confirm with the cluster config/owner**; CNI logs/metrics can be sensitive, so read strictly within permissions and window.

### 17.3. CNI Extensions, Host Firewalls, and Cloud Network Policies

Some platforms support **global network policies**, **prioritized deny rules**, **FQDN egress**, **service account identities**, **policy audit**, **node/host endpoint policies**, or L7 policies—often via CRDs distinct from `NetworkPolicy`. If a flow is **allowed by standard NetworkPolicy** yet the dataplane still drops it, do not claim "CNI bug" until checking:

- Plugin-specific policy extensions at the matching scope.
- Node firewalls (`iptables`/`nftables`/eBPF/tc/XDP) and host routing.
- Cloud Security Groups/NACLs, VPC firewalls, VPN/peering.
- Service mesh/sidecar/egress gateway policies, mTLS authorization.
- Container runtime/`hostNetwork` behavior, DNS proxies, and SNAT.

## 18. Special Paths: Node, `hostNetwork`, NodePort, LoadBalancer

Standard NetworkPolicy models **Pod** traffic. Do not mechanically apply Pod A→Pod B reasoning to the cases below:

| Traffic Type | Why Hard to Infer from NetworkPolicy YAML Alone |
| --- | --- |
| Node/kubelet → Pod | Kubernetes has special rules for traffic between a Pod and its host node; CNI host policies vary |
| Pod → NodeLocal DNSCache | Destination can be a node-local/link-local IP rather than a CoreDNS Pod |
| `hostNetwork: true` Pods | Shares node netns/IPs; policy enforcement varies widely across CNIs |
| LoadBalancer/NodePort → backend | Source IP may be SNATed, dest DNATed; pre-/post-NAT enforcement depends on dataplane |
| `ExternalTrafficPolicy: Local/Cluster` | Affects routing and source-IP preservation depending on Service type/CNI |
| Service mesh sidecar | App traffic may go loopback→sidecar then pod→egress; ports/identities span multiple layers |
| Pod → `kube-apiserver` via ClusterIP | API Service has special endpoint/node paths; NP egress and control-plane routes interact |
| Ingress Controller → backend Pod | Controller is a **source Pod** in its own namespace; backend ingress must allow that real source |

**Never base rules on the original external source IP** when the dataplane SNATs it to a node IP. To restrict traffic to a single Internet source, evaluate the LoadBalancer, VPC gateway, Service path, and policy hook; do not assume `ipBlock` sees the original client IP across all CNIs.

### 18.1. Service Mesh: Do Not Mix NetworkPolicy with mTLS Authorization

Inside a sidecar-enabled Pod, the app sends traffic to the loopback sidecar, which opens connections to other services. Standard NetworkPolicy evaluates the **Pod network boundary**, whereas proxy/mesh policies enforce **service identity, mTLS, and HTTP paths**. A `403 RBAC: access denied` from the sidecar **does not mean** Kubernetes NetworkPolicy dropped packets. Inspect both mesh logs and actual Pod-to-Pod/sidecar endpoints.

### 18.2. Return Traffic and Existing Connections

NetworkPolicy is **connection-oriented**: return traffic of an already permitted connection is allowed in principle, so you do not need a separate ingress allow rule on the source Pod **just to receive replies** for connections it initiated. However:

- UDP has no handshake like TCP; conntrack timeouts and NAT behavior vary by CNI.
- Policy changes **do not always sever already-established connections immediately**; conntrack state and inter-node propagation delays exist.
- Evaluate new policies using **fresh connections**, avoiding old TCP keepalive or HTTP/2 pools as allow/deny proof.
- A new connection initiated from Pod B to Pod A (not a reply) is a **separate reverse flow**, requiring egress B and ingress A checks.

## 19. IPv4, IPv6, and Protocols: Test Both Families Explicitly

In dual-stack clusters, Pods and Services can hold **both IPv4 and IPv6 addresses**. An IPv4 `ipBlock.cidr` rule does not match IPv6. Pod/namespace selectors avoid hardcoding IP families in many Pod-to-Pod cases, yet the CNI must enforce policies for both families.

~~~yaml
# Documentation example of IPv6 ipBlock, not a live Internet target.
# Use real authorized addresses only when deploying.
to:
  - ipBlock:
      cidr: 2001:db8:1234::/48
ports:
  - protocol: TCP
    port: 443
~~~

`2001:db8::/32` is reserved **for documentation**. Never use it as a live probe target. With HTTPS having A+AAAA records, clients select families via resolver/Happy Eyeballs. Record **actual remote IP** and **UDP/TCP**; do not treat `curl -4` success as proof IPv6 NetworkPolicy is right.

### 19.1. TCP vs. UDP vs. ICMP

- A policy with `protocol: TCP` does not apply to UDP packets sharing the same destination port.
- `protocol: UDP` may be required for DNS/QUIC/UDP services, factoring in reply handling, NAT/conntrack state, and DNS caches.
- Standard NetworkPolicy API has **limited semantics and support for ICMP**; do not rely on `ping` as a decisive check for TCP/443 NetworkPolicy. Plugins may treat ICMP differently from TCP by design.
- SCTP may be supported on clusters/CNIs with that feature; do not assume universal support just because YAML accepts the protocol name.

## 20. Verifying Both Directions and Subjects: Test Matrix

A proper test includes **at least one expected-allow flow and one expected-block flow** within authorized scope, matching endpoint, protocol, and time window; running only a failing request cannot separate policy drops from a down backend.

| Test | Source | Destination | NetworkPolicy Directions to Evaluate | Expected |
| --- | --- | --- | --- | --- |
| T1 | `checkout/api` | `payments/pay` TCP/8443 | Egress `api` + Ingress `pay` | Allow |
| T2 | `checkout/api` | `payments/pay` TCP/443 | Egress `api` + Ingress `pay` | Block unless another policy allows |
| T3 | `checkout/debug` | `payments/pay` TCP/8443 | Egress `debug` + Ingress `pay` | Block per Q2/Q3 in model |
| T4 | `reporting/report` | `payments/pay` TCP/8443 | Egress `report` + Ingress `pay` | Allow if `reporting` not egress-isolated |
| T5 | `checkout/api` | CoreDNS UDP/53 | Egress `api` + DNS ingress/node path | Allow if DNS policy and CNI path match |
| T6 | `checkout/api` | CoreDNS TCP/53 | Egress `api` + DNS ingress/node path | Allow if policy permits |
| T7 | `checkout/api` | External HTTPS TCP/443 | Egress `api` and external firewall | Block unless allowed |
| T8 | `payments/pay` | `checkout/api` TCP/9000 | Egress `pay` + Ingress `api` | Evaluate separately, not a reply to T1 |
| T9 | `checkout/api` | `payments` Service VIP | DNS, Service translation, and both-side NP | Compare against T1 to Pod IP |
| T10 | `checkout/api` | `payments` Pod IP | Both-side NP without Service VIP | Compare against T9 |

**Never generate policy-violating traffic in production** unless authorized for negative testing; run those in isolated lab namespaces or an approved test harness. Bound request rates, timeouts, and sensitive payloads on all tests.

### 20.1. What Does "PASS" Mean?

- **DNS PASS:** expected hostname returns matching IP (still account for caches and Pod/proxy DNS).
- **TCP PASS:** TCP handshake completes to observed endpoint; does not prove TLS.
- **TLS PASS:** hostname, certificate chain, and handshake verify cleanly; does not prove HTTP 200.
- **HTTP PASS:** expected method/path/auth/body succeed; a cached health check does not prove full business functionality.
- **Policy allow PASS:** plugin enforces traffic as predicted with no competing policy blocking; also requires negative tests to verify isolation holds.

### 20.2. "FAIL" Results Must Record the Denominator

If 40 TCP connect attempts are sent and 8 time out:

\[
\text{Observed connection timeout rate}
=\frac{8}{40}\times100\%=20\%.
\]

That is the **test timeout rate**, **not** "20% of packets are dropped by NetworkPolicy." NetworkPolicy may block all traffic from specific nodes/identities, or timeouts may reflect routing/endpoint load. Collect data by timestamp, node, source Pod identity, and policy verdict if available, rather than mixing app errors with packet drop counters.

## 21. Capturing Packets and Reading Verdicts: Proving the Flow Boundary

When live tests and YAML disagree, reading API objects alone is insufficient. When authorized, combine **CNI flow logs/policy verdicts**, bounded packet captures, and counters at:

~~~text
App in source Pod / DNS request
    ↓
Source Pod network namespace / veth
    ↓  [egress policy enforcement may occur at different CNI hooks]
Node CNI dataplane / routing / Service DNAT
    ↓
Destination node/veth / ingress policy enforcement
    ↓
Destination Pod listener / app
    ↓
Return packet via dataplane/state
~~~

### 21.1. Why No Single Capture Command Fits Every CNI

CNIs use Linux veth, eBPF, OVS, Geneve/VXLAN overlays, or managed dataplanes. Some CNIs drop packets **before `tcpdump` sees them on your chosen interface**; some emit dedicated policy verdict logs; hardware/flow offload may bypass counters you inspect. Therefore determine:

- Exact source/destination nodes and network interfaces.
- Pod IP, Service ClusterIP, backend IP, and ports **before and after NAT**.
- CNI policy identity and rule/action verdict if supported.
- UTC timestamps and agent vs. Pod clock offset.
- Capture filter, snaplen, and capture-dropped packet counts.
- TCP SYN/ACK/retransmissions, UDP datagrams, DNS queries, and ICMP errors as protocol-appropriate.

### 21.2. Linux Node Capture Example When Approved

~~~bash
# Example only for authorized lab/incident node scope.
# Do not rely on interface "any" to prove wire egress.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 120 \
  'host 10.244.1.20 and host 10.244.2.30 and tcp port 8443'

# To inspect DNS datagrams/queries on a verified interface/point:
sudo tcpdump -i eth0 -nn -tttt -s 192 -c 100 \
  'port 53 and (udp or tcp)'
~~~

This **illustrates syntax**, without claiming `eth0` sees Pod traffic in every topology. On overlay nodes, physical NICs see **outer tunnel packets** rather than encapsulated Pod IPs; on eBPF nodes, drop hooks may execute before `tcpdump`. Never run `kubectl debug node` or spawn privileged/`hostNetwork` capture Pods without approval, as they expose multi-tenant traffic.

### 21.3. Evidence Strong Enough for a NetworkPolicy Fault

| Observation | Meaning | Still Needs Checking |
| --- | --- | --- |
| CNI verdict logs drop `source identity → dest identity TCP/8443` by egress rule | Strong indicator egress policy blocked | Identity/labels, CNI policy ID, time/PID, peer tuple |
| CNI verdict logs drop on destination ingress | Strong indicator ingress policy blocked | Post-NAT source identity, policy match, node |
| YAML predicts block, yet connect PASSES | Another allow policy exists or policy unenforced | Effective union, CNI capability, existing connection, `hostNetwork` |
| YAML predicts allow, SYN lost before destination | CNI/cloud/host drop or Service routing | Verdict, encapsulation, NAT, firewall, node health |
| DNS requests never reach resolver | DNS egress likely blocked | Pod resolver IP, NodeLocal, UDP/TCP 53, CNI verdict |
| TCP handshake PASSES, TLS verify FAILS | NetworkPolicy does not verify certificates | SAN/SNI/CA/trust/clock/service mesh |

**Never identify a "NetworkPolicy drop" solely because SYN is absent from a destination capture**: packets can fail due to missing Service endpoints, node routes, SGs, VPNs, NAT, wrong capture filters, offloading, or an unlistening target Pod. A **CNI verdict / rule ID** combined with selectors and matching timestamps provides far stronger evidence.

## 22. Six Realistic Scenarios

### Scenario A — Ingress Open, Source Egress Still Blocks

**Symptom:** `checkout/api` times out calling `payments/payments:8443`; `payments-from-checkout` allows ingress properly; DNS PASSES and endpoint Pod is `Ready`.

**Evidence:** `checkout/api` is isolated by `policyTypes: [Egress]`, whose current egress rules allow only DNS/53 and metrics/9090, with **no allow** to namespace `payments`. CNI verdict (if available) records an egress drop on TCP/8443.

**Conclusion:** The flow is blocked at **source egress**, not missing `payments` ingress. **Appropriate fix** after approval: add a tightly scoped egress allow to `payments` Pods on TCP/8443; then verify `payments` ingress as well without opening unrelated destinations.

### Scenario B — AND/OR Selector Opens Unintended Access

**Symptom:** Policy intended to allow only `app=web` Pods from `frontend` into the API, yet non-`app=web` Pods in `frontend` also connect.

**Evidence:** YAML contains two `from` elements: one `namespaceSelector team=frontend` and one `podSelector app=web`. The two peers are ORed, allowing **every Pod** in `frontend`, plus `app=web` Pods in the policy's own namespace.

**Conclusion:** **Selector semantics mistake**, not the CNI ignoring policy. Place `namespaceSelector` and `podSelector` in the **same peer element** after change review, and run negative tests for other `frontend` Pods.

### Scenario C — Default-Deny Egress Breaks DNS

**Symptom:** After enabling egress isolation, Pods calling `db.data.svc.cluster.local` log `lookup ... i/o timeout`, while direct Pod IP TCP/5432 may work under another allow rule.

**Evidence:** `/etc/resolv.conf` points to `kube-dns` ClusterIP; source egress policy allows only database TCP/5432 and omits DNS UDP/TCP 53 to the real resolver. Workloads caching DNS may fail only after cache expiry.

**Conclusion:** Missing **DNS egress** (or CNI/NodeLocal-specific DNS path). Add an allow rule to the real resolver/port/protocol per cluster topology without opening all egress.

### Scenario D — Namespace Label Drift Breaks Policy Match

**Symptom:** After a GitOps rollout, new namespace `frontend-canary` cannot reach `payments` even though Pod label `app=api` matches the older release.

**Evidence:** Ingress policy selects `namespaceSelector.matchLabels.team=frontend` combined with `podSelector.app=api`; the new namespace carries `team=experiment`. App logs/CNI verdicts confirm TCP is blocked on ingress.

**Conclusion:** **Namespace label mismatch**; the policy works as written. Choose between updating the label or updating the selector with security approval; avoid broadening to `namespaceSelector: {}` (all namespaces).

### Scenario E — Pod IP PASSES, ClusterIP FAILS When NAT/Service Differs

**Symptom:** Source Pod TCP to backend Pod IP/8443 PASSES while Service ClusterIP/443 times out.

**Evidence needed:** Service `targetPort`/EndpointSlice, flow translation, CNI policy hook, `kube-proxy`/eBPF Service implementation, NAT/hairpin, and Pod identities; an `ipBlock` rule targeting Pod IPs may fail to match Service IP in a specific dataplane.

**Interim conclusion:** **Service translation or enforcement point** needs investigation—insufficient yet to call the Policy wrong or Kubernetes DNS broken. Test with right hostname/SNI and CNI rule logs; prefer selector-based allows aligned with topology if confirmed.

### Scenario F — LoadBalancer Traffic Arrives with Unexpected Source IP

**Symptom:** Ingress `ipBlock` allows client public prefixes, yet only some LoadBalancer requests reach the backend while others time out.

**Evidence needed:** Client IP, LB NodePort route, `externalTrafficPolicy`, SNAT to node/LB IP, CNI enforcement stage, source IP seen by the policy hook, and service mesh/ingress controller path.

**Interim conclusion:** **Actual source at the policy enforcement point** can differ from pre-NAT public source. Do not rush to open `ipBlock: 0.0.0.0/0`; confirm with network/security teams, identify the valid client identity or ingress controller, and place rules at the proper layer.

## 23. Simulation Exercise: Read Policies and Compute Outcomes

Suppose a cluster **enforces standard NetworkPolicy** with no extra extension/global policies, and these namespaces exist:

~~~text
namespace checkout:
  label kubernetes.io/metadata.name=checkout
  Pod api-1: labels app=api; IP 10.244.1.20
  Pod debug-1: labels app=debug; IP 10.244.1.21

namespace payments:
  label kubernetes.io/metadata.name=payments
  Pod pay-1: labels app=payments; IP 10.244.2.30

namespace reporting:
  label kubernetes.io/metadata.name=reporting
  Pod report-1: labels app=report; IP 10.244.3.20

namespace kube-system:
  label kubernetes.io/metadata.name=kube-system
  CoreDNS Pod dns-1: labels k8s-app=kube-dns
~~~

Hypothetical policies:

~~~text
P1 checkout: selector app=api, type=Egress, egress=[]
P2 checkout: selector app=api, type=Egress,
   allow to payments AND app=payments, TCP/8443
P3 checkout: selector app=api, type=Egress,
   allow to kube-system AND k8s-app=kube-dns, UDP/53 + TCP/53

Q1 payments: selector app=payments, type=Ingress, ingress=[]
Q2 payments: selector app=payments, type=Ingress,
   allow from checkout AND app=api, TCP/8443
Q3 payments: selector app=payments, type=Ingress,
   allow from reporting AND app=report, TCP/8443

No other isolation policies select debug-1/report-1/dns-1.
No extra host/CNI/cloud restrictions; server pay-1 listens on TCP/8443.
~~~

### 23.1. Questions and Answers

**Question 1.** Is Pod `checkout/api-1` egress-isolated?

*Answer:* Yes, because P1/P2/P3 all select `app=api` with `Egress`. Allowed egress is `union(P2, P3)`; P1 does not negate P2/P3.

**Question 2.** `checkout/api-1 → payments/pay-1 TCP/8443`: does standard NetworkPolicy allow or block?

*Answer:* **Allow.** `api-1` egress matches P2 and `pay-1` ingress matches Q2. Still does not guarantee TLS/HTTP.

**Question 3.** `checkout/api-1 → payments/pay-1 TCP/443`?

*Answer:* **Block**, since P2/Q2 allow only destination TCP/8443 and no other allow rules exist.

**Question 4.** `checkout/debug-1 → payments/pay-1 TCP/8443`?

*Answer:* **Blocked by `pay-1` ingress**: Q2 accepts only `app=api` from `checkout`, and Q3 accepts only `app=report` from `reporting`. `debug-1` is not egress-isolated, yet that is not enough.

**Question 5.** `reporting/report-1 → payments/pay-1 TCP/8443`?

*Answer:* **Allowed by standard NP.** `report-1` is not egress-isolated and Q3 allows destination ingress.

**Question 6.** `checkout/api-1 → CoreDNS Pod dns-1 UDP/53`?

*Answer:* **Allowed per P3**, and `dns-1` is not ingress-isolated in the model. Real DNS queries still depend on Service VIP/NodeLocal DNS paths.

**Question 7.** If P3 listed only `port: 53` without `protocol`, would UDP/53 be allowed?

*Answer:* No. Specifying a port without `protocol` defaults to **TCP** in NetworkPolicy; UDP must be stated explicitly.

**Question 8.** If P1 is deleted while keeping P2/P3, can `api-1` suddenly egress everywhere?

*Answer:* No. P2/P3 still select the Pod with `Egress`; egress stays isolated to the union of their allow rules.

**Question 9.** If P1, P2, and P3 are all deleted, is `api-1` egress-isolated under standard NP?

*Answer:* No, assuming no other policy selects it for Egress. That **does not mean** host/cloud firewalls allow all outbound traffic.

**Question 10.** If Q2 splits `from` into two items—one namespace `checkout` and one Pod `app=api`—what is the risk?

*Answer:* Converts **AND to OR**, potentially allowing all Pods in `checkout` plus `app=api` Pods inside `payments` (where Q2 resides).

**Question 11.** If a new `default-deny-ingress` NetworkPolicy selects `pay-1`, does it disable Q2/Q3 allows?

*Answer:* No. Standard policies union allows; default deny isolates only when no other allow rules exist.

**Question 12.** How does `ingress: - {}` differ from `ingress: []`?

*Answer:* `- {}` is **one unconstrained rule** (allow-all ingress under standard NP); `[]` means **zero allow rules** in that isolated direction.

**Question 13.** If Service `payments` uses `port: 443`, `targetPort: 8443`, is allowing TCP/443 in backend NP definitely right?

*Answer:* Not necessarily. Policy may be evaluated on backend Pod port **8443** post-DNAT; verify CNI/Service path and EndpointSlice rather than relying only on Service port.

**Question 14.** If DNS returns the right Pod IP yet TCP times out, can you rule out all DNS/policy issues?

*Answer:* That DNS lookup returned an answer, yet caching/proxies could be involved, and timeouts can still stem from egress/ingress NetworkPolicy, Service routing, listeners, or CNI. Diagnose per exact flow and timestamp.

**Question 15.** `curl` inside the Pod returns `HTTP 403`; is NetworkPolicy blocking HTTP?

*Answer:* Not directly. Standard NetworkPolicy does not emit HTTP 403; the status came from an app, proxy, mesh, or gateway. Locate the responder.

**Question 16.** After changing policy, an open TCP connection keeps working; is policy broken?

*Answer:* Not proven. Conntrack and propagation can keep established connections alive; test with a **fresh connection** and timestamped CNI verdicts.

**Question 17.** If a `hostNetwork: true` Pod is matched by `podSelector`, is it guaranteed enforced like a normal bridged Pod?

*Answer:* No. `hostNetwork`/node traffic enforcement is **CNI-dependent**; verify implementation and host policies.

**Question 18.** With only `kubectl get netpol -n payments`, can you conclude `api→payments` is permitted?

*Answer:* No. You need policies **selecting the source Pod in `checkout`** as well as destination in `payments`, plus label selectors, NAT/Service path, and CNI enforcement.

**Question 19.** If the source is an Ingress Controller Pod in namespace `ingress-system`, does a rule for namespace `checkout` allow backend ingress?

*Answer:* No, if live traffic reaches the backend from the Ingress Controller Pod without matching that rule; identify the **actual source identity of the controller→backend hop**, not the user's browser.

**Question 20.** When should you modify a NetworkPolicy in production?

*Answer:* Once flow evidence, selectors, direction, and dataplane confirm the cause; with an approved change, minimal scope, rollback plan, positive/negative tests, and post-change monitoring.

## 24. 12-Step Field Diagnostic Workflow

1. **Define the failing flow:** source Pod/namespace to destination Pod/Service/FQDN, remote IP/port, protocol, UTC timestamp; is the error DNS, TCP, TLS, or HTTP?
2. **Verify the cluster:** right context, environment, RBAC read permissions, CNI plugin/enforcement capabilities.
3. **Collect Pod identities:** source/destination Pod IPs, nodes, labels, namespace labels, and effective NetworkPolicies in both namespaces.
4. **Check ingress/egress isolation separately:** `policyTypes` and every matching `spec.podSelector` per direction.
5. **Union allow rules:** ignore order, verify `namespaceSelector + podSelector` AND vs. OR, ports/protocol, and `ipBlock`/`except`.
6. **Check DNS:** resolver/NodeLocal/CoreDNS, UDP/TCP 53, DNS egress and resolver ingress if applicable, actual A/AAAA.
7. **Check Service:** ClusterIP, `port`/`targetPort`, Endpoints/EndpointSlices, backend readiness, and CNI service translation.
8. **Measure from exact source:** from an authorized Pod/process/sidecar, test DNS → TCP connect → TLS verify → HTTP (or UDP app), never relying solely on ping.
9. **If expectations mismatch:** collect CNI policy verdicts/flow logs, route/NAT/conntrack, Service handling, node/cloud firewalls, and bounded packet captures if approved.
10. **Exclude special cases:** NodePort/LoadBalancer SNAT, `hostNetwork`, service mesh, ingress controller, dual-stack, established state, proxies, and IPv6.
11. **Propose narrow fix:** scope strictly to needed labels/namespaces/ports/protocols, never allow-all, with policy owner, approval, and rollback.
12. **Verify:** permitted flows PASS at every layer, disallowed flows stay FAILED, covering ingress/egress/DNS and live app traffic across multiple nodes post-change.

### 24.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["App in Pod times out"] --> B["Lock source, dest, protocol/port, UTC"]
    B --> C{"Does target DNS name work?"}
    C -->|"No"| D["DNS egress, CoreDNS ingress/NodeLocal, and resolver"]
    C -->|"Yes or direct IP"| E["Inspect Service, EndpointSlice/real Pod IP"]
    E --> F["Collect all NetworkPolicies selecting source and dest Pods"]
    F --> G{"Source egress allows flow?"}
    G -->|"No"| H["Verify selector/policyTypes/port and CNI egress verdict"]
    G -->|"Yes"| I{"Dest ingress allows flow?"}
    I -->|"No"| J["Verify peer AND/OR, ns/pod labels, and CNI ingress verdict"]
    I -->|"Yes"| K["Test TCP/UDP and trace dataplane"]
    K --> L{"Did TCP/UDP reach dest Pod?"}
    L -->|"No"| M["Service DNAT, CNI, routing, node/cloud firewall, NAT"]
    L -->|"Yes"| N["Return path, TCP listener, TLS, HTTP/mesh"]
    D --> O["Collect more evidence at exact boundary"]
    H --> O
    J --> O
    M --> O
    N --> O
    O --> P["Propose safe change, rollback"]
    P --> Q["Retest exact flow + negative tests"]
~~~

## 25. Safe NetworkPolicy Changes and Negative Testing

### 25.1. Principles for Changes

**Never edit policies during evidence gathering.** Once requirements are proven, every proposal must:

- Specify **policy namespace**, **Pod selector**, **direction**, **peer selector/IP range**, **protocol**, and **destination port**.
- Prefer **`namespaceSelector + podSelector` in the same peer** to pinpoint exact source/destination identities.
- Never open `0.0.0.0/0` or `::/0`, `ingress: - {}`, or `egress: - {}` just to "test connectivity" outside an approved isolated environment.
- Also verify DNS, metrics, service mesh, auth APIs, control plane, and other required endpoints so fixing one API does not break startup or health checks.
- Identify the **policy owner and security review**, GitOps manifest source, change window, rollback procedure, and CNI propagation time.
- Ensure **negative tests** keep unauthorized sources/destinations blocked; this is just as important as positive tests.

### 25.2. Before/After Verification Matrix

| Test | Before Change | Expected After Change |
| --- | --- | --- |
| Checkout API → Payments TCP/8443 | Timeout, CNI egress denied | TCP/TLS/HTTP business flow PASSES |
| Checkout API → Payments TCP/22 | Blocked | **Remains blocked** |
| Checkout debug Pod → Payments TCP/8443 | Blocked | **Remains blocked** |
| Authorized Reporting Pod → Payments TCP/8443 | PASS | **Continues to PASS** |
| Checkout API → authorized DNS resolver UDP/TCP 53 | PASS | **Continues to PASS** |
| Checkout API → external IP outside allowlist | Blocked | **Remains blocked** |
| Fresh TCP connection after edit | Failed at corresponding CNI verdict | PASSES under exact rule and identity |

Editing a policy to "allow all ingress to verify" can accidentally expose production. If a **control experiment** is required to isolate the CNI, use an **isolated lab namespace/Pod/test harness** under separate change approval; never treat disabling protections as standard procedure.

## 26. Review Checklist Before Concluding NetworkPolicy Caused the Failure

| Question | Evidence / Notes Recorded? |
| --- | --- |
| Exact cluster context/namespace/timestamp and sufficient RBAC read access? | |
| Does the CNI support and enforce `networking.k8s.io/v1 NetworkPolicy`? | |
| Any plugin-specific/global deny/host policies present? | |
| Real source Pod, destination Pod, Pod labels, and namespace labels recorded? | |
| All NetworkPolicies selecting the source for **Egress** listed? | |
| All NetworkPolicies selecting the destination for **Ingress** listed? | |
| Effective allow computed by **union**, not file order? | |
| Indentation checked for AND/OR of `namespaceSelector` + `podSelector`? | |
| `policyTypes`, `egress: []`, and `ingress: - {}` read accurately? | |
| Destination port after Service `targetPort` and real protocol match? | |
| DNS UDP/TCP 53, NodeLocal DNS path, A/AAAA, and resolver correct? | |
| EndpointSlice backend IP/ready state and Service path right? | |
| Any service mesh/proxy/ingress controller/source SNAT altering identity? | |
| Dual-stack/IPv6/QUIC/`hostNetwork`/node traffic evaluated separately? | |
| Tested with a **fresh connection** from the exact process/Pod/node? | |
| CNI verdict/policy rule ID or capture proving drop boundary? | |
| TLS/HTTP/backend faults separated from TCP/network-policy? | |
| Proposed change has narrow scope, approval, rollback, and negative tests? | |

## 27. Two-Way NetworkPolicy Investigation Report Template

~~~text
Incident ID, owner, UTC window, and clock offset:
Cluster context, Kubernetes version, CNI/network policy engine:
Source Workload/Deployment/Pod, namespace, labels, Pod IP/node:
Destination Service FQDN/ClusterIP, servicePort/targetPort/protocol:
Destination EndpointSlice Pod IP/port/ready/node/namespace/labels:
Proxy/service mesh, IPv4/IPv6, NAT, and actual tuple:
Symptom: DNS error / TCP timeout/reset / TLS / HTTP status:
Source Egress policies selecting Pod and policyTypes:
Source effective Egress allow union (peers/ports/protocol):
Destination Ingress policies selecting Pod and policyTypes:
Destination effective Ingress allow union (peers/ports/protocol):
NamespaceSelector + PodSelector AND/OR evaluation:
ipBlock, except, Service DNAT/SNAT/LoadBalancer/hostNetwork caveats:
DNS resolver, UDP/TCP 53, CoreDNS/NodeLocal, labels/path:
TCP connect/UDP app result, TLS verification, HTTP response:
Existing connections vs. fresh requests, sample count/timeouts:
CNI verdict/identity/rule ID, node flow logs, and timestamps:
Packet capture points, filters, offload/encapsulation, drops:
Plugin-specific deny/global policies, host/cloud firewalls:
Evidence identifying the first point where the flow was dropped:
Competing hypotheses tested and evidence gaps:
Proposed narrow-scope fix, policy owner, security impact:
Change approval, GitOps source, rollback, propagation window:
Positive/negative tests, monitoring, and sign-off owner:
Bounded conclusion and next confirmation step:
~~~

### 27.1. Rigorous Conclusion Example

> **Symptom:** `checkout/api` cannot call `payments.payments.svc:8443`; DNS returns the right ClusterIP, and the Service has Ready EndpointSlice backend `10.244.2.30:8443`. Fresh TCP connections time out, while HTTP health from a Pod inside namespace `payments` PASSES.
>
> **Configuration evidence:** Source Pod `app=api` is egress-isolated by NetworkPolicy `checkout-egress-default`. All allow rules applying to it permit only UDP/TCP 53 to CoreDNS and TCP/9090 to metrics, with no peer allowing `app=payments` Pods on TCP/8443. Destination Pod `app=payments` has an ingress policy allowing `app=api` from namespace `checkout` on TCP/8443. Namespace/Pod labels and the actual endpoint were verified via the API.
>
> **Dataplane evidence:** Within the failure window, CNI flow logs record an **egress drop** from the source Pod identity to backend TCP/8443 matching the TCP SYN timeout timestamps; no evidence implicates DNS or TLS. No competing plugin-specific policy appears in the provided inventory.
>
> **Conclusion:** Missing **egress allow on `checkout/api`** is the best-supported cause. `payments` ingress already permits the flow, so adding more ingress rules fixes the wrong side. Propose an approved egress policy scoped to `checkout app=api → payments app=payments TCP/8443`, keeping all other sources/ports denied; verify with fresh TCP/TLS/HTTP probes, negative tests, and CNI verdicts post-rollout.

## 28. Remember

**NetworkPolicy must be evaluated at both ends of a connection.** A Pod is **isolated separately for ingress or egress** whenever any policy selects it for that direction. **Allow rules from all standard NetworkPolicies are unioned**, with no deny precedence or first-match ordering. For Pod A→Pod B, the flow is permitted at the policy layer only when **both egress on A and ingress on B accept the flow**. A `default-deny` never cancels allows from other policies; `ingress: []`/`egress: []` are completely different from a `- {}` rule.

Diagnostic sequence: **lock source/dest Pods and URL–IP–port–protocol → check cluster/CNI and live labels → collect all policies in both namespaces → compute isolation and union of egress+ingress allows → verify DNS UDP/TCP 53, Service `targetPort`/EndpointSlice, and CNI NAT path → test fresh TCP/UDP/TLS/HTTP from the exact Pod → correlate CNI verdicts, routing, proxy/mesh/host/cloud firewalls → apply minimal approved changes → verify both allowed traffic and traffic that must stay blocked**. That isolates the real cause instead of "opening all ingress/egress" by guesswork.
