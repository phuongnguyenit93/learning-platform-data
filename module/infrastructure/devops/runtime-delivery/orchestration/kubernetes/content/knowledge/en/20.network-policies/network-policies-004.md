# Additive Nature of Allow Policies

> **Chapter:** NetworkPolicy  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** How standard Kubernetes `NetworkPolicy` objects **additively combine (union)** allowed flows for the same Pod; understanding the independence of ingress/egress directions, distinguishing `default-deny` from priority-based `deny` rules, and verifying policies through safe testing.

Kubernetes manages Pods, Deployments, Services, networking, storage, scheduling, and autoscaling according to the **desired state** principle. Inside a cluster, Pods can communicate over Pod IPs or Services if network paths and policies permit. When access between applications must be narrowed, we declare **NetworkPolicy** objects to describe allowed **sources, destinations, ports, and connection directions**.

The most important point is: **Standard Kubernetes NetworkPolicy uses an additive model of allow rules, with no rule ordering like “deny takes precedence over allow.”** A `default-deny` policy can put a Pod into an *isolated* state in one direction, yet **does not veto** other policies selecting the Pod that allow traffic in that same direction. If a broader policy is added, the set of allowed connections **can expand**, even while the `default-deny` policy remains completely intact.

This directly impacts security, GitOps, rollouts, and troubleshooting. A team might create a syntactically valid `default-deny` without actually restricting all traffic, because **another policy also allows it**. This lesson uses set theory, YAML, a lab scoped to a dedicated namespace, and runbooks to explain and verify this behavior.

## Learning objectives

After this lesson, you can:

1. Explain `NetworkPolicy` under the `networking.k8s.io/v1` API and why **CNI/network plugin enforcement support is required**.
2. Identify which policies **select a Pod** via `spec.podSelector` and which directions are isolated via `policyTypes`.
3. Describe the **union of allowed connections** from multiple policies selecting the same Pod per direction; understand why `default-deny` does not cancel other allows.
4. Distinguish **ingress policies on the target Pod** from **egress policies on the source Pod**; a Pod→Pod connection must satisfy every isolated direction.
5. Correctly read the AND/OR semantics of `from`, `to`, `namespaceSelector`, `podSelector`, `ports`, and namespaces.
6. Write patterns for **default deny + allow by source/destination/port** and avoid overly permissive policies.
7. Analyze the impact when policies are added/deleted or when Pod/Namespace labels change, without relying on apply order.
8. Practice with three clients and an API server with two ports; add/remove allow policies and inspect the access set.
9. Identify limitations of NetworkPolicy regarding CNI, DNS, SNAT/DNAT, `hostNetwork`, node traffic, L7/FQDN, and vendor global policies.
10. Build a review checklist and runbook for when a Pod can still connect despite `default-deny` or is unexpectedly blocked.

## 1. NetworkPolicy is a network control layer, not a priority DENY command

### 1.1. Resource and scope

`NetworkPolicy` is a **namespaced** resource using `spec.podSelector` to select Pods **in the namespace containing the policy**. Selected Pods may be governed by **Ingress** (inbound traffic) or **Egress** (outbound traffic) policies, depending on `policyTypes` and rules.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-baseline
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
~~~

The policy above selects `app=api` Pods in namespace `demo` and declares no allowed ingress sources itself. If the network plugin enforces NetworkPolicy, it puts these Pods into an **ingress-isolated** state within the scope of the standard API and infrastructure exceptions. **If another ingress policy also selects `app=api` and allows some source, that source is still allowed.**

### 1.2. The CNI must enforce the policy

The Kubernetes API server can **accept a NetworkPolicy object** even when the cluster has no plugin enforcing network filtering:

- `kubectl get networkpolicy` still shows the policy.
- `kubectl describe networkpolicy` still shows selectors/ports.
- Yet Pod-to-Pod flows may **not change as designed**.

**Do not treat successful object creation as proof of successful isolation.** Before using policies as a security control, verify that the CNI supports NetworkPolicy, enforcement is configured, and test with authorized workloads.

Standard NetworkPolicy primarily describes **L3/L4** controls. It **does not encrypt traffic**, does not replace TLS/mTLS, does not verify JWTs, and is not an ordered allow/deny firewall.

### 1.3. A policy has no priority by name or creation time

Suppose Pod `payments-api` is selected by:

~~~text
P0: default-deny-ingress
P1: allow-frontend-to-api-8080
P2: allow-monitor-to-api-9090
~~~

Standard Kubernetes NetworkPolicy does not process this as:

~~~text
If P0 denies, block immediately; ignore P1/P2.
~~~

The standard model is:

~~~text
Ingress to payments-api is allowed if it is in:
  allow set of P0
  OR allow set of P1
  OR allow set of P2

P0: empty allow set
P1: frontend → TCP/8080
P2: monitor  → TCP/9090
~~~

**There is no “deny override,” “last applied wins,” “newest policy wins,” or evaluation order by metadata name** in the standard NetworkPolicy API.

## 2. Non-isolated vs. isolated Pods: an important default

### 2.1. When no policy selects a Pod in a direction

If **no NetworkPolicy selects a Pod for Ingress**, the Pod is **not ingress-isolated** under standard NetworkPolicy; inbound traffic is generally allowed as far as this layer alone is concerned.

If **no NetworkPolicy selects a Pod for Egress**, the Pod is **not egress-isolated** under the standard model; outbound traffic is generally allowed as far as this layer alone is concerned.

That **does not guarantee a real connection will succeed**: DNS, routing, CNI, firewalls, Service mesh, listeners, ports, and authentication can still block it.

### 2.2. When at least one policy selects a Pod for a direction

When a Pod is selected by one or more policies **applying to the ingress direction**, the allowed ingress set is the **union of all allowed ingress rules** from those policies. Likewise, egress is computed independently from policies applying to the egress direction.

~~~mermaid
flowchart TD
    P["Pod app=api"] --> I{"Ingress policy selects Pod?"}
    I -->|No| IA["Ingress non-isolated under NetworkPolicy"]
    I -->|Yes| IU["Union of ingress allow rules"]
    P --> E{"Egress policy selects Pod?"}
    E -->|No| EA["Egress non-isolated under NetworkPolicy"]
    E -->|Yes| EU["Union of egress allow rules"]
~~~

**A policy applying only `Ingress` does not implicitly isolate `Egress`.** Conversely, adding an Egress policy does not block Ingress if Ingress remains non-isolated.

### 2.3. `policyTypes` specifies direction

~~~yaml
policyTypes:
  - Ingress
~~~

handles ingress only.

~~~yaml
policyTypes:
  - Egress
~~~

handles egress only.

~~~yaml
policyTypes:
  - Ingress
  - Egress
~~~

handles both.

Always declare **`policyTypes` explicitly**. If omitted, Kubernetes infers: `Ingress` is always included and `Egress` is added when egress rules exist per API semantics; relying on inference is no substitute for stating the author's intent explicitly.

### 2.4. Empty structures with very different meanings

| Configuration snippet | Primary meaning |
| --- | --- |
| `podSelector: {}` | Selects **all Pods in the policy's namespace** |
| `ingress: []` with `policyTypes: [Ingress]` | Policy **adds no** ingress allow rules |
| `egress: []` with `policyTypes: [Egress]` | Policy **adds no** egress allow rules |
| `ingress: - {}` | A rule with unrestricted source/port, which can **allow all ingress** |
| `egress: - {}` | A rule with unrestricted destination/port, which can **allow all egress** |
| No policy selects the Pod in that direction | That direction is **non-isolated** under standard NetworkPolicy |

**`ingress: []` is not the same as `ingress: - {}`.** A single leading dash creates an empty rule that **opens permissions very broadly**. Review the rendered YAML, not just the policy name.

### 2.5. Namespace-wide default-deny ingress pattern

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

Intent: all Pods in `demo` are ingress-isolated when enforced by the plugin. **The name `default-deny-ingress` creates no special priority.** If another policy selects a Pod and allows traffic, traffic matching that policy still passes.

This pattern can disrupt real applications if applied to a running namespace. **Do not copy/apply into `default`, `kube-system`, or production**; first have an inventory, permissions, an allow-rule plan, and rollback ready.

## 3. Additive = union, not intersection of policies

### 3.1. Set-theoretic definition

For a target Pod `D` with ingress NetworkPolicies `P1, P2, ..., Pn`, let `AllowIngress(Pi)` be the set of connections allowed by policy `Pi`. When the Pod is ingress-isolated:

\[
\operatorname{AllowedIngress}(D)=
\bigcup_{i=1}^{n}\operatorname{AllowIngress}(P_i)
\]

Similarly, for an egress-isolated source Pod `S`:

\[
\operatorname{AllowedEgress}(S)=
\bigcup_{j=1}^{m}\operatorname{AllowEgress}(Q_j)
\]

For a Pod-to-Pod connection, both sides must be evaluated:

\[
\operatorname{ConnectionAllowed}(S,D)=
\operatorname{EgressAllowed}(S,D)
\land
\operatorname{IngressAllowed}(D,S)
\]

In these expressions, a **non-isolated** direction means standard NetworkPolicy adds no block in that direction; other network conditions still need to be met.

### 3.2. Example of two ingress policies

Policy A:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-8080
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy B:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitor-9090
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: monitor
      ports:
        - protocol: TCP
          port: 9090
~~~

Both select **target Pod `app=api`**, and each policy contributes one source/port set:

~~~text
AllowedIngress(api)
  = {frontend → TCP/8080}
    UNION
    {monitor → TCP/9090}
~~~

### 3.3. Outcome matrix

Assume only A/B select Pod `api` for ingress, clients are not egress-isolated, and there are no global policies or other infrastructure blocks:

| Client label | API TCP/8080 | API TCP/9090 | Why? |
| --- | --- | --- | --- |
| `role=frontend` | **Allowed** | Not allowed | A only adds frontend/8080 |
| `role=monitor` | Not allowed | **Allowed** | B only adds monitor/9090 |
| `role=qa` | Not allowed | Not allowed | Neither policy adds qa |
| `role=unknown` | Not allowed | Not allowed | Does not match peer selector |

**Union does not create a Cartesian product** between one policy's source and another policy's port. Having A with frontend/8080 and B with monitor/9090 **does not automatically grant frontend/9090 or monitor/8080**.

### 3.4. Adding default-deny does not erase existing permissions

Policy C:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-api-ingress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress: []
~~~

When all three policies coexist:

~~~text
AllowedIngress(api)
  = {}                    # default-deny-api-ingress
    UNION {frontend:8080} # allow-frontend-8080
    UNION {monitor:9090}  # allow-monitor-9090
  = {frontend:8080, monitor:9090}
~~~

**The result remains the same as with only A and B.** C has no allow rules, so it contributes the empty set. `default-deny` does not veto other policies.

### 3.5. Adding a new policy can expand permissions

Policy D:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-qa-8080
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: qa
      ports:
        - protocol: TCP
          port: 8080
~~~

When D is added:

~~~text
AllowedIngress(api)
  = {frontend:8080, monitor:9090, qa:8080}
~~~

No need to modify A/B/C. **Simply adding an allow policy is enough to expand the allowed connection set**.

### 3.6. What happens when a policy is deleted?

Deleting `allow-qa-8080` removes the permission contributed by D **if no other policy still allows `qa`/8080**. If another policy E allows `role=qa` or all sources to port 8080, QA can still get in.

**You cannot conclude “deleting D blocked QA”** without inventorying all policies selecting the API Pod. Likewise, deleting `default-deny` does not necessarily open a direction completely: other policies selecting the Pod for that direction may still exist, keeping the Pod isolated.

### 3.7. Apply order has no precedence

~~~text
Order X:
  apply default-deny → apply frontend → apply monitor

Order Y:
  apply monitor → apply default-deny → apply frontend

Final state:
  same three policies, selectors, rules
→ same set of allowed connections.
~~~

**During transition**, apply steps can create temporary traffic windows and enforcement needs time to converge; however, **there is no “policy applied later takes precedence” rule** in the final state.

## 4. A connection must pass two independent directions

### 4.1. Ingress on the server, egress on the client

Suppose:

~~~text
frontend Pod F  --TCP/8080-->  api Pod A
~~~

We must evaluate:

- **Egress on F:** if F is not egress-isolated, standard NetworkPolicy does not block that direction; if isolated, a matching egress allow is required.
- **Ingress on A:** if A is not ingress-isolated, standard NetworkPolicy does not block that direction; if isolated, a matching ingress allow is required.
- **Outside NetworkPolicy:** DNS, routing, Service, CNI, listener, NetworkPolicy enforcement, and application authentication.

~~~mermaid
flowchart LR
    F["frontend Pod"] --> EF{"F egress\nallowed?"}
    EF -->|Yes| NET["CNI, Service, route"]
    EF -->|No| DROP1["Blocked at source"]
    NET --> IA{"A ingress\nallowed?"}
    IA -->|Yes| A["api Pod :8080"]
    IA -->|No| DROP2["Blocked at destination"]
~~~

### 4.2. Isolated egress blocks even when the server allows ingress

Example of a policy selecting `role=frontend`, allowing egress only to a dummy Pod used in a DNS demo:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-only-demo-dns
  namespace: demo
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: demo-dns
      ports:
        - protocol: UDP
          port: 53
~~~

This is a **constraint simulation**, not a production-ready DNS policy: real DNS usually resides in another namespace/infrastructure, and selector `app=demo-dns` may match no Pods. With this policy, `frontend` is egress-isolated, yet **there is no rule for frontend → API:8080**.

Therefore, even though the API has ingress allow from `frontend:8080`, **the connection is still not allowed by standard NetworkPolicy on frontend's egress side**.

### 4.3. Adding a separate egress allow

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-to-api
  namespace: demo
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

Both egress policies on `frontend` are also **additive**:

~~~text
AllowedEgress(frontend)
  = {target app=demo-dns, UDP/53}
    UNION
    {target app=api, TCP/8080}
~~~

The connection `frontend→api:8080` can now proceed if **API ingress also allows it**, and the backend network responds. Additivity applies **to egress as well**, not just ingress.

### 4.4. Bidirectional intersection matrix

| Source F egress | Target A ingress | Does NetworkPolicy allow F→A? |
| --- | --- | --- |
| Non-isolated | Non-isolated | **Yes**, under standard NetworkPolicy alone |
| Non-isolated | Isolated, allows F | **Yes** |
| Isolated, allows A | Non-isolated | **Yes** |
| Isolated, allows A | Isolated, allows F | **Yes** |
| Isolated, does not allow A | Isolated, allows F | **No** |
| Isolated, allows A | Isolated, does not allow F | **No** |
| Isolated, does not allow A | Isolated, does not allow F | **No** |

“Non-isolated” does not guarantee every CNI, host firewall, cloud ACL, and Service mesh allows it.

### 4.5. Response traffic and new connections

Standard NetworkPolicy models connections with **stateful** semantics: responses for an allowed connection can return without needing a separate rule for every ephemeral response port. Do not open an unlimited dynamic port range just because you see varying source ports when debugging TCP.

However, a **new TCP connection actively initiated by the server back to the client** is a separate flow, requiring evaluation of both directions for that new connection. ICMP, NAT, or other protocols may depend on the CNI; test in a real environment rather than generalizing from a single HTTP example.

## 5. Inside a single policy: AND and OR must be read accurately

Additivity across policies is **OR across allow sets**, whereas **within each rule** there are simultaneous conditions. A YAML indentation error can turn an AND condition into an OR and widen sources unexpectedly.

### 5.1. Multiple ingress rules in the same policy: OR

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
      - podSelector:
          matchLabels:
            role: monitor
    ports:
      - protocol: TCP
        port: 9090
~~~

Means **frontend:8080 OR monitor:9090**. Splitting into two policies with the same target Pod selector gives an equivalent allow outcome; splitting files can help with ownership/auditing.

### 5.2. Multiple `from` entries: OR across peers

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
      - podSelector:
          matchLabels:
            role: qa
    ports:
      - protocol: TCP
        port: 8080
~~~

Allows **frontend OR qa** into port 8080. Does not require a Pod to have both `role=frontend` and `role=qa`.

### 5.3. Namespace selector + Pod selector in **the same peer**: AND

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: frontend
        podSelector:
          matchLabels:
            role: web
    ports:
      - protocol: TCP
        port: 8080
~~~

A peer having both selectors means:

~~~text
Source Pod's namespace has label:
  kubernetes.io/metadata.name=frontend
AND
Source Pod in that namespace has label:
  role=web
AND
Destination port TCP/8080.
~~~

The `kubernetes.io/metadata.name` label is automatically attached to Namespaces by Kubernetes in modern versions; on a real cluster, verify labels using read-only commands. For self-managed namespace labels, restrict label modification permissions because they can expand network access.

### 5.4. Two separate `from` items: OR, completely different from the example above

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: frontend
      - podSelector:
          matchLabels:
            role: web
    ports:
      - protocol: TCP
        port: 8080
~~~

These are **two separate peers**:

~~~text
(Any Pod from namespace frontend)
OR
(Pod role=web in the namespace containing the NetworkPolicy)
~~~

This is a **common security flaw**: thinking the configuration requires `namespace=frontend` **and** `role=web`, whereas the `-` creates two independent OR conditions.

### 5.5. Only `podSelector` in a peer

~~~yaml
from:
  - podSelector:
      matchLabels:
        role: frontend
~~~

With a NetworkPolicy in namespace `demo`, the peer selects only `role=frontend` Pods **in namespace `demo`**, not cluster-wide. To match Pods in another namespace, you must use `namespaceSelector` with the proper peer structure.

### 5.6. Only `namespaceSelector`

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: storefront
~~~

Can allow **all Pods** in namespaces with `team=storefront`, without requiring a specific Pod role. If multiple namespaces share the team label, the allowed scope expands.

### 5.7. Empty selectors `{}` produce different sets

~~~yaml
from:
  - namespaceSelector: {}
~~~

`namespaceSelector: {}` selects **all namespaces**. If not paired with `podSelector`, it can allow all Pods from every namespace matching the rule/port.

~~~yaml
from:
  - podSelector: {}
~~~

`podSelector: {}` in a peer only selects **all Pods in the same namespace as the policy**. The two forms are not equivalent. Carefully review empty objects generated by YAML templating.

### 5.8. `ports` is OR across ports, AND with peers of the same rule

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
      - protocol: TCP
        port: 8443
~~~

Frontend is allowed into **TCP/8080 OR TCP/8443**, not all ports. If a rule **omits `ports`**, it can allow **all ports/protocols** from the rule's peers. A rule **omitting `from`** can allow **all sources** to the declared ports; for egress, omitting `to` can allow **all destinations** on the declared ports.

### 5.9. Protocol and rule limits

`ports[].protocol` is typically `TCP`, `UDP`, or `SCTP` (SCTP depends on environment); if omitted, it usually defaults to TCP. `ports[].port` can be a number or port name per the API. Named port resolution depends on the target Pod/semantics; test against your CNI and workload.

Standard NetworkPolicy **does not distinguish** HTTP `GET /admin` from `GET /healthz` on the same TCP/443. Authorization, URL paths, headers, JWTs, and TLS identities are the responsibility of the application, Gateway/WAF, or corresponding L7 policy.

## 6. Default-deny and broad allows: patterns easy to misread

### 6.1. Default-deny both Ingress and Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

When enforced by the CNI, every Pod in this namespace is isolated in both directions under the standard API, barring model/implementation exceptions; **other allow policies remain additive**. In a namespace with live applications, this policy can cut DNS, Service calls, database egress, or health endpoints. Do not apply without inventorying dependencies and preparing allow rules.

### 6.2. Default-deny a specific set of Pods

~~~yaml
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes: [Ingress]
  ingress: []
~~~

Selects only Pods with `app=payments-api` in the policy's namespace. Other Pods **are not selected by this policy itself**; they may be selected by other policies. If a Pod's label changes away from `app=payments-api`, that Pod can leave the selection set and **no longer be isolated by this policy**.

**Do not treat labels as immutable identities:** permissions to create/patch workloads, admission policies, and label configuration sources all matter.

### 6.3. Allow-all ingress pattern: dangerous if added accidentally

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-all-api-ingress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - {}
~~~

The empty rule is an ingress allow with unrestricted sources/ports. Even while `default-deny-api-ingress` still exists, the policy above can make **all ingress allowed under standard NetworkPolicy** to `app=api`. **The name “default-deny” has no veto power.**

In production, an allow-all policy may be used intentionally for certain workloads, but must be reviewed as a **permission-expanding change**. Do not use it as a default workaround when an application times out.

### 6.4. Egress allow-all is also additive

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-all-api-egress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
  egress:
    - {}
~~~

This policy can open all egress under standard NetworkPolicy from `app=api` even if a default-deny egress also selects it. Any other egress allow policies become unnecessary to **grant additional** traffic within this scope, though they may still exist as documentation of intent.

**Do not confuse the policy “not being deleted” with the intent that “default-deny is effectively blocking everything.”**

### 6.5. A rule allowing port 443 to all destinations

~~~yaml
egress:
  - ports:
      - protocol: TCP
        port: 443
~~~

Because `to` is omitted, this rule can allow **TCP/443 egress to any destination**, not just the expected partner HTTPS API. NetworkPolicy does not check TLS certificates or URL hostnames at L7.

Do not use “TCP 443 only” as proof of **allowing only approved services**. For external endpoints, use an egress gateway/proxy mechanism, service identity, or CNI FQDN policy capability (if available) per organizational design.

### 6.6. Pattern for allowing DNS in egress: must verify against cluster

When a Pod is egress-isolated, DNS usually must be allowed to use Service names and external hostnames. **Structural skeleton** example:

~~~yaml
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

This **is not a rule that works on every cluster**: actual CoreDNS labels may differ; some clusters use NodeLocal DNSCache, a DNS Service VIP, or special DNS setups. NetworkPolicy behavior for Service VIPs/NAT and node traffic also depends on the CNI. Verify the actual resolver, Pod/Namespace labels, and test lookups in an authorized environment.

**Do not allow DNS to every IP on the Internet** just because lookups fail after applying default-deny. Grant only the exact destinations and ports matching the platform.

## 7. Exceptions and limits to know before concluding “allowed”

### 7.1. Policy does not take effect if CNI lacks enforcement

A cluster can store all the YAML in the API without enforcing NetworkPolicy. Thus **“the policy shows up in kubectl” does not prove** traffic is blocked or allowed within the right scope. Test traffic from control sources, or check CNI network flows/drop reasons when tools support it.

### 7.2. IPBlock, Pod IP, and NAT

`ipBlock` allows describing CIDRs and `except` exclusions:

~~~yaml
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

These addresses belong to documentation ranges, **not real destinations**. This is a CIDR/`except` example, not a production allowlist.

**Do not assume `ipBlock` should be used to select dynamic Pods instead of `podSelector`.** Pod IPs change during rollouts/scheduling, and SNAT/DNAT ordering with Services, NodePorts, and LoadBalancers can produce different results depending on the CNI/cloud. For in-cluster Pods, prefer selectors based on label and namespace identities where appropriate. For external IPs, account for provider/CDN IP churn.

### 7.3. HostNetwork and node-originated traffic

The Kubernetes networking model includes cases where traffic **from or to the node where the Pod runs** is not blocked by standard NetworkPolicy in the same way as regular Pod-to-Pod traffic. `hostNetwork` Pods also have plugin/runtime-dependent enforcement behavior; do not assume every `hostNetwork` workload is governed identically to Pods with their own Pod IPs.

Therefore:

- **Do not use NetworkPolicy as the sole firewall between the node and Pods or the node management plane.**
- Do not conclude default-deny failed solely because kubelet health checks still reach the Pod.
- Do not enable `hostNetwork` privileges in the lab to “prove” additivity.
- When node-level traffic protection is required, combine host firewalls/cloud network controls with appropriate CNI tools.

### 7.4. ICMP and non-TCP/UDP/SCTP protocols

Standard NetworkPolicy semantics for ICMP/ARP and several other protocols are not as uniform across plugins as TCP/UDP/SCTP. **Ping is not a sufficient test to conclude NetworkPolicy allowed/denied HTTP**. Connect using the real protocol/port and check CNI logs when needed.

### 7.5. NetworkPolicy has no native priority “deny rule”

Some CNI providers add **GlobalNetworkPolicy**, **CiliumNetworkPolicy**, deny policies, tiers/priorities, or L7 policies outside the standard API. Those mechanisms may have different semantics for deny, priority, and scope.

**Do not apply standard `kind: NetworkPolicy` additive rules to every vendor CRD.** If a cluster has both standard NetworkPolicies and global/vendor policies, the actual outcome must account for **the entire policy stack**, the CNI version, and its specific enforcement order.

### 7.6. Policy changes do not necessarily take effect instantaneously

When applying/deleting a policy, the API server writes desired state and the network plugin must converge datapath rules. There may be a brief delay, or live connections may behave differently from new connections depending on CNI/conntrack.

Therefore:

1. Wait for the controller/CNI to reconcile per appropriate status and timing.
2. Test using **new connections** from clients with clear sources/destinations, rather than reusing old HTTP keep-alive sessions.
3. Record the apply timestamp, Pod UID, labels, CNI version, rules, and results.
4. Do not assume a single request immediately after apply represents the steady state.

### 7.7. Named ports, NodePort, and ExternalName

NetworkPolicy can use named ports where appropriate, keeping in mind it is not a policy based on Service name. Services have their own `port`, `targetPort`, and EndpointSlices; a connection to a ClusterIP may be DNATted to a Pod IP and named port based on workload reality.

For `NodePort`/`LoadBalancer`, whether `ipBlock` matches before/after NAT depends on the plugin/datapath. For `ExternalName`, the Service represents a DNS CNAME rather than creating a standard ClusterIP proxy; egress to the external host still depends on DNS/routing/policy.

**Do not look only at the Service object and conclude a NetworkPolicy allows the right final port**; know the Pod endpoint and actual dataplane.

## 8. Controlled lab: observing additivity with three clients and two ports

This lab **uses no real tokens, needs no Internet egress, installs no new CNI, and touches no nodes**. It uses an API server with two HTTP ports:

- TCP **8080**: regular API endpoint.
- TCP **9090**: mock metrics endpoint.

Three client Pods:

- `frontend-client` with label `role=frontend`.
- `monitor-client` with label `role=monitor`.
- `qa-client` with label `role=qa`.

All reside in the dedicated namespace `np-union-lab`. All ingress policies target the server labeled `app=api-lab`. Only when **the CNI supports and enforces NetworkPolicy** does the experiment prove blocking/allowing behavior; otherwise, document that limitation.

### 8.1. Test contract

Before starting, write down the expected target matrix:

| Stage | frontend→8080 | frontend→9090 | monitor→8080 | monitor→9090 | qa→8080 |
| --- | --- | --- | --- | --- | --- |
| A. No policy selects API ingress | Reachable | Reachable | Reachable | Reachable | Reachable |
| B. Only `default-deny-api-ingress` | Blocked | Blocked | Blocked | Blocked | Blocked |
| C. Add `allow-frontend-8080` | **Allowed** | Blocked | Blocked | Blocked | Blocked |
| D. Add `allow-monitor-9090` | **Allowed** | Blocked | Blocked | **Allowed** | Blocked |
| E. Add `allow-qa-8080` | **Allowed** | Blocked | Blocked | **Allowed** | **Allowed** |
| F. Delete only `allow-qa-8080` | **Allowed** | Blocked | Blocked | **Allowed** | Blocked |

These results are **expected under NetworkPolicy**: they depend on the network plugin, network stack, and readiness. In practice, traffic times out when blocked or gives a datapath-specific error code; **do not assume it always returns HTTP 403**. If unreachable before any policy, inspect routes/listeners/pre-existing NetworkPolicies before concluding.

### 8.2. Safety conditions and preflight

- Use an authorized **practice cluster**; do not run on production.
- Namespace `np-union-lab` does not belong to anyone else. If it already exists, check owner/name collision and use another dedicated namespace if needed.
- Permission to create Deployments, Pods, Services, and NetworkPolicies in the lab namespace.
- Permission to **read** NetworkPolicies and EndpointSlices in the namespace; cluster-admin rights are not required.
- Image `busybox:1.36` is permitted by registry/policy; do not use privileged containers, `hostNetwork`, or `hostPath`.
- The cluster has a policy-enforcing CNI confirmed by the platform team or a dedicated verification environment.
- Do not apply `default-deny` to namespaces holding other teams' workloads.
- **Do not edit `kube-system`/CNI/Node/iptables, and do not delete shared namespaces**, even if tests do not yield expected results.

Read-only preflight commands:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace np-union-lab
kubectl auth can-i create networkpolicies -n np-union-lab
kubectl auth can-i create deployments -n np-union-lab
kubectl auth can-i create pods -n np-union-lab
kubectl auth can-i create services -n np-union-lab
~~~

`get namespace` may return `NotFound` if the namespace has not been created yet. With `kubectl auth can-i` on a non-existent namespace, the output only checks permissions for the requested scope and does not guarantee admission/quota or namespace creation will succeed.

### 8.3. Creating a dedicated namespace

Only if you have permission and the namespace does not exist yet:

~~~bash
kubectl create namespace np-union-lab
kubectl get namespace np-union-lab --show-labels
kubectl -n np-union-lab get networkpolicies
~~~

If the cluster has a **global/CNI-specific deny policy**, or admission automatically creates default policies, baseline results may differ. Do not delete global policies or disable admission just to make the lab match the illustration table.

### 8.4. Full workloads manifest

Save as `np-union-workloads.yaml` on your machine. The file contains **one API Deployment**, **two Services**, and **three client Pods**, with no NetworkPolicies so you can observe the baseline state.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-lab
  namespace: np-union-lab
  labels:
    app: api-lab
spec:
  replicas: 1
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: api-lab
  template:
    metadata:
      labels:
        app: api-lab
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /data/api /data/metrics
              printf 'backend=api\nport=8080\npod=%s\n' "$POD_NAME" > /data/api/index.html
              printf 'backend=metrics\nport=9090\npod=%s\n' "$POD_NAME" > /data/metrics/index.html
              httpd -p 8080 -h /data/api
              exec httpd -f -p 9090 -h /data/metrics
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http-api
              containerPort: 8080
              protocol: TCP
            - name: http-metrics
              containerPort: 9090
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http-api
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
            - name: data
              mountPath: /data
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: data
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: api-http
  namespace: np-union-lab
spec:
  type: ClusterIP
  selector:
    app: api-lab
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http-api
---
apiVersion: v1
kind: Service
metadata:
  name: api-metrics
  namespace: np-union-lab
spec:
  type: ClusterIP
  selector:
    app: api-lab
  ports:
    - name: http
      protocol: TCP
      port: 9090
      targetPort: http-metrics
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend-client
  namespace: np-union-lab
  labels:
    role: frontend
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
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: monitor-client
  namespace: np-union-lab
  labels:
    role: monitor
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
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: qa-client
  namespace: np-union-lab
  labels:
    role: qa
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
          cpu: 10m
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

**Why two Services?** To explicitly call `api-http:8080` or `api-metrics:9090`, while both Services route to **the same Pod `app=api-lab`**. Ingress NetworkPolicy selects **target Pods**, not Service objects by name; allow rules must be based on source and actual destination port.

**Why two HTTP processes in one container?** The script starts one BusyBox `httpd` in the background on 8080 and one `httpd -f` on 9090. It only serves mock content from `emptyDir`, needing no root or API token. Readiness checks port 8080. If the cluster's image/runtime lacks BusyBox `httpd` or policies disallow this setup, use a lab image approved by the platform team; **do not weaken security privileges** just to force it to run.

### 8.5. Observing before adding policies

~~~bash
kubectl apply -f np-union-workloads.yaml
kubectl -n np-union-lab rollout status deployment/api-lab --timeout=180s
kubectl -n np-union-lab wait pod/frontend-client --for=condition=Ready --timeout=120s
kubectl -n np-union-lab wait pod/monitor-client --for=condition=Ready --timeout=120s
kubectl -n np-union-lab wait pod/qa-client --for=condition=Ready --timeout=120s

kubectl -n np-union-lab get pods --show-labels -o wide
kubectl -n np-union-lab get service api-http api-metrics
kubectl -n np-union-lab get endpointslices
kubectl -n np-union-lab get networkpolicies
~~~

Test new connections from each client:

~~~bash
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

Example response:

~~~text
backend=api
port=8080
pod=api-lab-...
~~~

or:

~~~text
backend=metrics
port=9090
pod=api-lab-...
~~~

When no policy selects API ingress and other layers work, these connections are **allowed by standard NetworkPolicy**. If they already time out, check DNS, Service endpoints, readiness, listeners, or global/vendor policies instead of applying default-deny and making investigation harder.

### 8.6. First policy — default-deny on API ingress only

Save to `np-deny-api.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-api-ingress
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes:
    - Ingress
  ingress: []
~~~

After verifying the namespace and selector:

~~~bash
kubectl apply -f np-deny-api.yaml
kubectl -n np-union-lab describe networkpolicy default-deny-api-ingress

# Test NEW connections after CNI converges.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

**Expected:** all three are blocked on API ingress, typically timing out with a non-zero exit code. **Do not expect HTTP 403**, as NetworkPolicy normally drops traffic in the datapath before the HTTP server.

**What to notice:** DNS lookup for the Service may still work because clients are not egress-isolated; this policy selects **server API Pod ingress**. If the server's readiness probe still passes, do not assume the policy is ineffective because node/kubelet traffic has separate exceptions.

### 8.7. Second policy — allowing frontend to API port 8080

Save as `np-allow-frontend.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-8080
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f np-allow-frontend.yaml
kubectl -n np-union-lab get networkpolicies

# Frontend → API:8080 is opened.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

# Frontend → metrics:9090 still has no allow.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

# Monitor → metrics:9090 still has no allow.
kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/
~~~

**Expected:** only `frontend:8080` works among the three tests while `default-deny` still exists. This is the first example of **the union {} ∪ {frontend:8080}**.

### 8.8. Third policy — allowing monitor to metrics port 9090

Save as `np-allow-monitor.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitor-9090
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: monitor
      ports:
        - protocol: TCP
          port: 9090
~~~

~~~bash
kubectl apply -f np-allow-monitor.yaml
kubectl -n np-union-lab get networkpolicies

# Two allowed tests, from two different policies.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

# Two disallowed tests.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/
kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

**Expected:** `frontend:8080` and `monitor:9090` work. Both “crossed” connections remain blocked. This is the **union of two well-defined peer-port sets**, not allowing every combination of frontend/monitor with ports 8080/9090.

### 8.9. Fourth policy — opening QA, then closing it again

Save `np-allow-qa.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-qa-8080
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: qa
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f np-allow-qa.yaml

# QA can reach 8080 while the two previous allows remain.
kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

# Without changing default-deny, delete only the policy opening QA.
kubectl -n np-union-lab delete networkpolicy allow-qa-8080

# Once the policy is reconciled by the CNI, a new QA connection must be blocked
# if no other policy allows it.
kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

**Lab takeaway:** the same server Pod is always selected by `default-deny-api-ingress`. Permissions for frontend, monitor, and QA **are added or removed independently** based on the state of the allow policies. Deleting the QA policy does not “increase the priority” of default-deny; it simply **removes one element from the union**.

### 8.10. Reading current policy state, not guessing from names

~~~bash
kubectl -n np-union-lab get networkpolicies
kubectl -n np-union-lab get networkpolicies -o yaml
kubectl -n np-union-lab get pods --show-labels -o wide
kubectl -n np-union-lab describe networkpolicy default-deny-api-ingress
kubectl -n np-union-lab describe networkpolicy allow-frontend-8080
kubectl -n np-union-lab describe networkpolicy allow-monitor-9090
~~~

Build an inventory table:

| Policy | Selected target Pods | Direction | Source | Port |
| --- | --- | --- | --- | --- |
| `default-deny-api-ingress` | `app=api-lab` | Ingress | No allow rules | None |
| `allow-frontend-8080` | `app=api-lab` | Ingress | `role=frontend` same namespace | TCP/8080 |
| `allow-monitor-9090` | `app=api-lab` | Ingress | `role=monitor` same namespace | TCP/9090 |
| `allow-qa-8080` if still present | `app=api-lab` | Ingress | `role=qa` same namespace | TCP/8080 |

There is no requirement to “restart Pods” just for a NetworkPolicy API resource update to apply; CNIs typically reconcile rules on selected Pods. However, an active connection may continue via conntrack/session depending on implementation, so **use new connections for verification**.

### 8.11. Removing an allow does not guarantee blocking if another broad allow exists

In the lab namespace, suppose someone accidentally creates a policy:

~~~yaml
# WARNING EXAMPLE ONLY — DO NOT APPLY IN THE LAB.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: accidentally-allow-all-api
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - {}
~~~

While this policy exists, **every client** can enter API on any port under standard NetworkPolicy, regardless of the three specific allows or default-deny. **Deleting `allow-qa-8080` will not block QA.** To see why, you must inventory every policy selecting API, not just the rule you edited.

For safety, the main lab **does not ask you to apply** this allow-all policy; analyze it on paper only. Use testing in a dedicated test namespace if your organization has an approved impact-review scenario.

### 8.12. Cleaning up resources according to ownership

~~~bash
kubectl config current-context
kubectl -n np-union-lab get deployments,services,pods,networkpolicies

# Delete the three remaining lab policies if created.
kubectl -n np-union-lab delete networkpolicy \
  default-deny-api-ingress allow-frontend-8080 allow-monitor-9090 \
  --ignore-not-found

# The QA policy was deleted in the previous step; this only confirms it is gone.
kubectl -n np-union-lab delete networkpolicy allow-qa-8080 \
  --ignore-not-found

# Delete the exact workloads from the lab file.
kubectl delete -f np-union-workloads.yaml

# Verify remaining resources.
kubectl -n np-union-lab get deployments,services,pods,networkpolicies
~~~

Delete namespace `np-union-lab` only if **you created it yourself and confirmed no resources owned by others remain**. Do not delete NetworkPolicies across namespaces/clusters with unverified selectors; do not touch pre-existing default-denies managed by the platform/security team.

### 8.13. When the lab lacks CNI enforcement

If applying default-deny still lets requests pass:

1. Verify the server Pod **truly has label `app=api-lab`**.
2. Verify `policyTypes: [Ingress]` and `ingress: []` are not in the wrong namespace.
3. Verify the request actually reached the API Pod (response `backend=api` or `backend=metrics`), not another cache/proxy.
4. Verify the namespace is not excluded from enforcement and the CNI plugin supports NetworkPolicy.
5. Use CNI drop telemetry/flows if permitted, after waiting for reconciliation.

If the CNI does not enforce, record **BLOCKER: no NetworkPolicy enforcement** in the lab report; **do not treat the test as proving default-deny**. Do not install/replace the CNI or host firewall just to make the lab match the table.

## 9. Runbook: why does default-deny still allow connections?

A very common question:

> “I created `default-deny`, why can the Pod still connect?”

Do not immediately blame a Kubernetes/CNI bug. In order, verify **whether the right Pod is selected, whether the right direction is isolated, whether another policy allows it, whether there is a node-traffic exception, and whether the CNI enforces**.

### 9.1. Investigation flowchart

~~~mermaid
flowchart TD
    A["Connection thought to be denied still succeeds"] --> B{"What are the real source/destination/port?"}
    B --> C["Inspect Pod IP, labels, namespace, Service endpoint"]
    C --> D{"Does NetworkPolicy select right Pod and direction?"}
    D -->|No| E["Fix scope: podSelector, namespace, policyTypes"]
    D -->|Yes| F{"Does another policy have a matching allow?"}
    F -->|Yes| G["Union allows traffic; review permissive policy"]
    F -->|No| H{"Traffic from node/hostNetwork/NAT/exception path?"}
    H -->|Yes or unclear| I["Analyze CNI, datapath, and actual source IP"]
    H -->|No| J{"Does CNI support and enforce?"}
    J -->|No| K["Insufficient NetworkPolicy guarantees; notify platform team"]
    J -->|Yes| L["Inspect flow logs, sync delay, connection state"]
~~~

### 9.2. Step 1 — Identify the flow being tested

Record:

~~~text
Source namespace:
Source Pod name/UID:
Source Pod IP:
Source labels:
Destination namespace:
Destination Pod name/UID:
Destination Pod IP:
Destination Service name / ClusterIP (if via Service):
Destination port/protocol:
Test time:
Network policy expected:
Actual result:
~~~

**Do not use a Service name instead of the target Pod in selector calculations.** NetworkPolicy `podSelector` selects Pods, whereas Services have their own selectors and EndpointSlices. Real traffic may be load-balanced to a different backend than the Pod you intended to check.

Read-only commands in the lab namespace:

~~~bash
kubectl config current-context
kubectl -n np-union-lab get pods --show-labels -o wide
kubectl -n np-union-lab get services -o wide
kubectl -n np-union-lab get endpointslices
kubectl -n np-union-lab get networkpolicies
~~~

### 9.3. Step 2 — Compute the policy set applying to the target Pod

~~~bash
kubectl -n np-union-lab get networkpolicies -o yaml
kubectl -n np-union-lab get pod YOUR_API_POD -o yaml
~~~

For each NetworkPolicy in the same namespace, check:

1. Does `spec.podSelector` select `YOUR_API_POD` based on **current labels**?
2. Does `policyTypes` include `Ingress` when diagnosing inbound Pod traffic?
3. If so, which `from` and `ports` does each `ingress[]` allow?
4. Is there an `ingress: - {}`, omitted `from`, or omitted `ports` widening scope unexpectedly?
5. Is there another NetworkPolicy selecting the same Pod even if its name doesn't mention API, e.g., `allow-common-metrics` with `podSelector: {}`?

**Do not look only for files named `default-deny`**. A policy named `team-shared-allow` could be the real cause of access.

### 9.4. Step 3 — Compute egress at the source

If traffic is **blocked** even though ingress allows it, continue reading policies **selecting the client Pod in the Egress direction**. If the client is egress-isolated with no allow to the server IP/Pod/port, the connection still fails.

Example:

~~~text
P1 on API: allow frontend → TCP/8080 ingress
P2 on frontend: default-deny egress

→ Frontend may be blocked by P2 even though P1 allows it.
~~~

The proper fix is adding a **narrow egress allow** on frontend (if the communication is valid), not opening all ingress on the API.

### 9.5. Step 4 — Check real labels, do not guess

~~~bash
kubectl -n np-union-lab get pods --show-labels
kubectl get namespaces --show-labels
kubectl -n np-union-lab describe networkpolicy YOUR_POLICY
~~~

Common mistakes:

- Policy selects `app=api` while the actual Pod has `app=api-v2`.
- Policy is in namespace `payments` while the actual Pod is in `payments-staging`.
- Peer `podSelector` selects only the same namespace, while the author assumed it selects cluster-wide.
- Author wanted namespace+Pod AND, but wrote two separate OR items.
- Namespace label `team` was changed by an automation tool.
- Label `role=frontend` was accidentally attached to a debug/QA Pod, granting it allow access.

### 9.6. Step 5 — Read `policyTypes` accurately

~~~yaml
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress: []
~~~

Isolates **Ingress** only. If a Pod selected by this policy still connects **outward**, that result **does not contradict** the policy: egress has not been isolated by this policy at all.

Conversely:

~~~yaml
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: []
~~~

does not automatically block **inbound connections** to the Pod.

### 9.7. Step 6 — Check network path and connection state

If multiple NetworkPolicies have the right selectors and no expected allow exists, check further:

- What network plugin/CNI is running and does it have **NetworkPolicy enforcement**?
- Does the flow go **direct Pod IP** or via Service, NodePort, LoadBalancer, proxy/sidecar?
- Does the Pod use `hostNetwork` or is there traffic from the Pod's own node?
- Are there CNI-specific/global policies outside standard NetworkPolicy?
- Is it a new connection or HTTP keep-alive/conntrack from before applying?
- Have you waited long enough for policy reconciliation?
- Do CNI flow logs report **allowed**, **denied**, or no flow seen?

**Do not restart CNI agents, kube-proxy, CoreDNS, nodes, or delete all production Pods** as a first diagnostic step. Those are broad-impact actions that must follow the platform team's runbook.

### 9.8. Step 7 — Trace back the source that created the policy

In GitOps environments, do not look only at the live object:

- Did the policy come from a Helm chart, Kustomize overlay, operator, admission, or manual edit?
- Do `metadata.ownerReferences`/labels/annotations indicate a managing controller?
- Did a new release add a broad allow policy for telemetry/monitoring?
- Did a namespace/workload label change cause it to match a policy again?
- Did someone edit the manifest in Git without syncing it down to the cluster?
- If you delete the policy via `kubectl`, will GitOps recreate it?

Fix at the **source of truth** per owner and change-review workflow; do not repeatedly run delete while a controller is reconciling.

## 10. Runbook: why is a connection blocked despite having an allow?

The opposite case is also common: you created `allow-frontend-to-api`, yet the client still times out.

### 10.1. Check layer by layer, don't blame everything on policy

~~~mermaid
flowchart TD
    A["frontend cannot reach api"] --> B{"Are Client & API Pods Running/Ready?"}
    B -->|No| C["Scheduler, image, CNI setup, probes, logs"]
    B -->|Yes| D{"Does Service DNS resolve?"}
    D -->|No| E["DNS, DNS egress policy, resolver"]
    D -->|Yes| F{"Does Service have right endpoints?"}
    F -->|No| G["Service selector, Pod labels/readiness"]
    F -->|Yes| H{"Do source egress & target ingress allow?"}
    H -->|No| I["Additive egress/ingress policies"]
    H -->|Yes| J{"Is backend process listening on right port?"}
    J -->|No| K["targetPort/container listener/interface"]
    J -->|Yes| L["CNI routes, vendor policies, host firewall, MTU"]
~~~

Basic commands:

~~~bash
kubectl -n np-union-lab get deployment api-lab
kubectl -n np-union-lab get pods -o wide
kubectl -n np-union-lab get services api-http api-metrics
kubectl -n np-union-lab get endpointslices
kubectl -n np-union-lab get networkpolicies -o yaml
kubectl -n np-union-lab get events --sort-by=.metadata.creationTimestamp
~~~

### 10.2. DNS can be blocked by egress policy

When a client fails to resolve `api-http`, test using the Pod/Service IP per approved diagnostic steps to separate DNS errors from TCP. However, **do not hardcode Pod IPs as a production solution**; Pod IPs change across Deployment rollouts.

If client egress is isolated:

- Is UDP/TCP 53 allowed to the right CoreDNS/NodeLocal resolver?
- Does the actual resolver use ClusterIP, NodeLocal DNSCache, or host DNS?
- How does CNI enforcement evaluate Service VIPs before/after DNAT?
- Are DNS services/backends Ready?

**A policy allowing API ingress does not automatically allow DNS on the client if the client has default-deny egress.**

### 10.3. Service backend port and NetworkPolicy port are not the same

Suppose:

~~~text
Client → Service api-http:80 → Pod api:8080
~~~

NetworkPolicy uses `ports[].port` matching the port of traffic arriving at the target Pod at the datapath layer. If the policy only allows TCP/80 while traffic is DNATted to endpoint TCP/8080, it may not produce the expected result. **Do not look only at the Service port while forgetting `targetPort` and plugin behavior**.

In the main lab, Services use ports **8080** and **9090** matching the container to eliminate confusion and clearly demonstrate the union.

### 10.4. Not every timeout is NetworkPolicy

| Symptom | Possibility | Inspection tip |
| --- | --- | --- |
| `no such host`/`NXDOMAIN` | DNS/wrong Service name | `nslookup`, resolver config, Service namespace |
| TCP timeout | NetworkPolicy, route, firewall, unresponsive backend | CNI flows, Pod/Service endpoints, ingress/egress |
| `connection refused` | No listener or path returning RST | Process bind, port, readiness |
| HTTP 404 | Application has no route | Path/backend logs |
| HTTP 401/403 | Authn/authz, WAF, gateway | Redacted logs, request ID, credentials scope |
| HTTP 503 | Upstream/Service endpoints NotReady | EndpointSlice, probes, controller |
| HTTP 429 | Rate limit/quota | API metrics, request rate |
| TLS verify error | Certificate/CA/SNI/hostname | TLS chain/clock, do not disable verification |
| Fails only cross-node | Cross-node CNI/underlay/MTU | Node placement, flow/route telemetry |

NetworkPolicy normally drops connections before the HTTP server handles them, so a client receiving a **clear HTTP status** usually indicates it reached some application/proxy component. That **does not rule out** other policies, but narrows down the failing layer.

### 10.5. Testing from the right source

Avoid running `kubectl exec` into the server Pod and curling `localhost:8080` to conclude clients are allowed. Localhost within the same Pod behaves differently from the Pod-to-Pod path. You must test **from a client Pod carrying the actual labels/namespace**.

In the lab:

~~~bash
# Right source is frontend-client, destination is Service api-http.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

# A different source will get a different policy decision.
kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

Even when two clients reside on **the same node**, policies rely on Pod/Namespace labels, not by default on node placement.

## 11. Case study: “We had default-deny, yet staging kept the API open”

### 11.1. Context

An e-commerce system has:

- `checkout-api` in namespace `payments`, accepting TCP/8080.
- `web-frontend` in namespace `frontend` as a valid client.
- `analytics-job` in namespace `analytics`, not permitted to call the payment API.
- `monitor-agent` needing to scrape metrics on TCP/9090.

The platform team deployed:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: baseline-deny-checkout
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes: [Ingress]
  ingress: []
~~~

Followed by two allow policies:

~~~text
P1: frontend(namespace=frontend, role=web)
    allowed → checkout-api:8080

P2: monitor(namespace=observability, role=scraper)
    allowed → checkout-api:9090
~~~

Assume all selectors/ports are written accurately and enforced by the CNI.

### 11.2. Change causing the incident

A monitoring chart was upgraded, generating an additional policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-shared-checkout-debug
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector: {}
      ports:
        - protocol: TCP
          port: 8080
~~~

The engineer's intent was “let debug Pods reach the API during maintenance,” but `namespaceSelector: {}` means **all namespaces**. The new policy allows Pods from any namespace to TCP/8080 under standard NetworkPolicy.

Result: `analytics-job` can now enter the API if other layers also allow, **even though `baseline-deny-checkout` still exists**.

### 11.3. Union analysis

~~~text
AllowedIngress(checkout-api)
  = {}                                 # baseline default-deny
    UNION {frontend/web → 8080}        # P1
    UNION {observability/scraper → 9090} # P2
    UNION {all namespaces/Pods → 8080}   # P3

→ TCP/8080 from analytics-job is allowed by P3.
~~~

**There is no “P0 deny stands before P3 allow” mechanism** in standard `NetworkPolicy`. P0's name/age does not matter.

### 11.4. Detection and remediation

1. Verify the flow: a client in namespace `analytics` reached the real `checkout-api` backend on TCP/8080.
2. Inspect API Pod labels, all ingress policies selecting it, and source egress.
3. Discover policy P3 has peer `namespaceSelector: {}`.
4. Identify the chart/release/owner that generated P3; do not blindly delete a managed policy.
5. Replace P3 with a narrow selector **approved namespace AND specific debug Pod role**, if genuinely needed and reviewed.
6. Deploy via GitOps, test new connections from frontend, monitor, and analytics, ensuring the business API stays healthy.
7. Add CI policy linting to catch allow-all ingress or empty peer selectors on sensitive workloads.
8. Check audit/telemetry to determine whether unauthorized connections occurred while the broad policy was active.

### 11.5. Corrected rule matching intent

If the team genuinely wants **Pod `role=debugger` in namespace `platform-debug`** to reach TCP/8080, the peer must combine:

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: platform-debug
        podSelector:
          matchLabels:
            role: debugger
    ports:
      - protocol: TCP
        port: 8080
~~~

**This is an AND condition.** Two separate `-` items would be OR and could accidentally allow all Pods in the debug namespace or any Pod with `role=debugger` in the policy's namespace.

Even then, a Pod labeled `role=debugger` is not by itself proof of identity/authorization. Control RBAC, workload label permissions, admission, and workload identity, especially around payment systems.

### 11.6. Rollout and incident lessons

The incident occurred **not because default-deny disappeared**, but because **a new allow expanded the permission set**. If recovery only adds a second default-deny or renames default-deny to `deny-all-high-priority`, it **cannot fix** the union. You must fix the originating allow policy.

## 12. Production design for additive NetworkPolicies

### 12.1. Split policies by responsibility while controlling the combined union

Splitting policies has benefits:

- `baseline-default-deny` managed by platform/security.
- `allow-frontend-to-checkout` approved by the service owner.
- `allow-monitoring-to-metrics` managed by the observability team.
- `allow-db-egress` managed by the backend team.

However, **splitting does not mean permissions are automatically safe**. Policies combine via union; a third team can expand access beyond what the service owner intended. A review process is needed for the **total allow set per workload**, not just individual files in isolation.

### 12.2. Least privilege model

| Decision | What must be restricted |
| --- | --- |
| Which Pods are protected? | Exact `spec.podSelector`, right namespace |
| Which ingress sources? | Namespace **and** Pod labels, avoid empty `namespaceSelector` |
| Which egress destinations? | Specific Pod/Namespace or managed external CIDR/proxy |
| Which ports/protocols? | Only genuinely needed listeners, e.g., TCP/8080, TCP/9090 |
| Who can edit policies? | RBAC/PR approval/owner/admission |
| Who can edit labels? | Create/patch Deployment/Pod/Namespace permissions, automation |
| Who can add other policies? | Holistic review, policy-as-code, alerts |
| When policies change? | Regression tests for both valid and invalid sources |

### 12.3. Authorizing policy creation has security meaning

In the standard API, anyone with permission to **create NetworkPolicies** in the same namespace can write a policy opening all traffic to Pods already isolated by default-deny. Therefore:

- **Do not lock down only editing/deleting `default-deny`**; govern permissions to **create other policies** that could open additional access.
- Scope permissions by namespace and team, using admission/policy engines when stricter isolation is required.
- Review permissions to edit Pod/Namespace labels, since selectors rely on those very labels.
- Establish ownership and approval for policies allowing sources from untrusted namespaces or broad CIDRs.
- Distinguish standard NetworkPolicy from global/vendor policies with deny priorities; do not ascribe vendor semantics to the standard API.

### 12.4. Admission and policy-as-code

A pipeline can lint manifests to detect:

1. Missing explicit `policyTypes`.
2. `podSelector: {}` in allow policies without justification.
3. `ingress: - {}`, `egress: - {}`, or rules missing `from`/`to`/`ports`.
4. Unapproved `namespaceSelector: {}` or `ipBlock: 0.0.0.0/0`/`::/0`.
5. OR/AND confusion from line breaks in `from`/`to`.
6. Allowing ports/protocols that do not match the app listener.
7. New policies selecting sensitive workloads without owner review.
8. Service/Pod/Namespace labels mismatched against expected policies.

Scanners/linters **cannot prove every real connection is blocked**. Combine them with traffic tests in staging using CNI enforcement, policy inventory, and flow telemetry.

### 12.5. How to review a PR adding a NetworkPolicy

A reviewer should ask:

~~~text
1. Which Pods does the policy select today?
2. Which additional Pods could it select after rollout/scale/label changes?
3. Which direction is isolated?
4. Which rules open from which sources/to which destinations, and which protocols/ports?
5. Does another policy already allow the same flow?
6. How much permission does the new policy add to the existing union?
7. Does it affect DNS, probes, or database/API egress?
8. Are CNI/enforcement and negative tests verified?
9. Is there a rollback plan to avoid downtime?
10. How are ownership, auditing, and service SLO monitoring handled?
~~~

**Negative tests matter as much as positive tests:** proving frontend can call the API is insufficient; you must check that QA/analytics **cannot** call unapproved endpoints.

### 12.6. HPA and rollouts do not change additive rules

When HPA increases `Deployment.spec.replicas`, new Pods inherit labels from the Pod template, so they automatically fall under existing NetworkPolicy selections. **You do not need a policy per new Pod IP.**

However, when a rollout changes labels:

~~~text
Deployment v1 Pod label: app=api
Deployment v2 Pod label: app=api-v2
NetworkPolicy selector: app=api
~~~

then v2 Pods may **no longer be selected by the policy**. If no other policy selects them, v2 may become non-isolated under NetworkPolicy in that direction. Label/selector changes are **network permission surface** changes and must be reviewed alongside Deployment rollouts.

The reverse also happens: a `podSelector: {}` policy selects new Pods in the namespace too, potentially isolating traffic and preventing a rollout from becoming Ready if allow rules are missing.

### 12.7. Protecting DNS, metrics, and egress per real topology

When gradually adopting default-deny egress:

- Check the resolver Pods actually use: CoreDNS Service, NodeLocal DNSCache, custom DNS, or proxy.
- Allow the exact DNS ports/protocols and destinations compatible with the CNI.
- List external dependencies (databases, registry/runtime auth, partner APIs, control planes) per authorization.
- Separate monitoring egress/ingress, readiness, and liveness per actual flows.
- Test cross-node, cross-namespace, and new replicas.
- Assess impacts from service mesh sidecars, admission webhooks, and network gateways.

**Do not copy a DNS allow policy verbatim from another cluster** if labels, namespaces, resolver IPs, or plugins differ.

### 12.8. Observing the allow set, not just reading a single file

Maintain an inventory:

| Workload | Ingress isolated? | Egress isolated? | Ingress allow groups | Egress allow groups |
| --- | --- | --- | --- | --- |
| `checkout-api` | Yes | Yes | frontend:8080, monitor:9090 | DB:5432, DNS:53, payment API:443 |
| `web-frontend` | Yes | Yes | ingress controller:8080 | checkout:8080, DNS:53 |
| `metrics-agent` | Per design | Yes | telemetry collector | metrics endpoints:9090, DNS if needed |

This is a **sample table**, not auto-generated from the core Kubernetes API. For a real cluster, build it from policy manifests/labels, CNI-specific rules, and flow verification. Changing one NetworkPolicy can affect many workloads if the selector is broad.

### 12.9. GitOps and desired-state changes

A NetworkPolicy applied via GitOps may be **recreated** by the controller if deleted manually with `kubectl`. Therefore:

1. Identify the source of truth and policy owner.
2. Inspect rendered YAML, especially empty objects produced by Helm templates.
3. Review permission expansion/narrowing in terms of the union.
4. Make changes through PRs/approvals, with negative connection tests.
5. Watch CNI policy reconciliation, Service readiness, and SLOs.
6. Keep a rollback to restore the exact allow set, rather than creating a temporary allow-all and forgetting to clean it up.

Do not run manual `kubectl` delete/edit commands in production just to “try something quickly” while GitOps controls desired state.

## 13. Misconceptions to correct immediately

**“Default-deny is the highest-priority deny rule.”** False for standard NetworkPolicy. It isolates one direction and **adds no allows itself**, yet another policy can allow traffic.

**“Whichever policy is applied last wins.”** False. There is no precedence by apply order in the standard NetworkPolicy API; final state uses the union of allow rules.

**“With three policies, a connection must satisfy all three.”** False. Within **the same direction**, allow rules **combine additively via OR**, not intersection. However, a Pod-to-Pod connection must satisfy both source egress and destination ingress if those directions are isolated.

**“One policy for frontend:8080 and one for monitor:9090 lets both sources call both ports.”** False. The union preserves each specific source/port pair allowed by a rule; it does not take all cross combinations.

**“Deleting default-deny always opens all traffic.”** Not necessarily. If another ingress policy still selects the Pod, the Pod remains ingress-isolated and only traffic matching allow rules is permitted.

**“Deleting `allow-qa` guarantees QA is denied.”** Not necessarily. Another policy might still allow QA or all sources to that port.

**“Successfully creating a NetworkPolicy object means it is blocking.”** False if the CNI does not support/enforce it. Test in a real environment.

**“An Ingress policy automatically blocks Egress.”** False. The two directions are independent.

**“Destination ingress allow is enough; no need to check the source.”** False if the source has egress isolation.

**“NetworkPolicy selects Services by name.”** False. The standard API selects Pod/namespace/IP peers; Services have their own dataplane and selectors/endpoints.

**“`podSelector: {}` means select no Pods.”** False. It selects **all Pods in the policy's namespace**.

**“`ingress: []` is the same as `ingress: - {}`.”** False. One adds no allow rules; the other can allow all ingress.

**“Two `from` items mean AND.”** False. Separate peer items mean OR. `namespaceSelector` + `podSelector` **in the same peer** mean AND.

**“A `podSelector` peer without `namespaceSelector` selects all Pods in the cluster.”** False. It selects Pods in the same namespace as the NetworkPolicy.

**“A TCP/443 allow proves only the partner HTTPS API can be reached.”** False. Standard NetworkPolicy does not check FQDN or TLS/HTTP semantics.

**“Created default-deny egress yet DNS still works means the policy is definitely broken.”** Not necessarily. Node/hostNetwork/NodeLocal DNSCache and vendor implementations may have exceptions/alternate paths; verify the CNI path.

**“NetworkPolicy replaces TLS, RBAC, and Secrets.”** False. They protect different layers.

**“Not being able to ping means TCP is denied by NetworkPolicy.”** False. ICMP behavior is insufficient to prove TCP connectivity.

**“Labels are unforgeable identities.”** False. Permissions to edit Pod/Namespace labels and admission determine selector trustworthiness.

**“Adding an allow NetworkPolicy cannot weaken security because default-deny is still there.”** False. Adding an allow immediately expands the allowed traffic set once the policy takes effect.

## 14. Conceptual exercises and answers

### Exercise 1 — Union or intersection?

A Pod `api` is selected by P1 for `frontend→TCP/8080` and P2 for `monitor→TCP/9090`. Does a connection need to satisfy both P1 and P2?

**Suggested answer:** No. This is a **union** within the same direction. `frontend:8080` or `monitor:9090` is allowed by ingress policy; it does not have to belong to both sets.

### Exercise 2 — Coexisting default-deny

P0 is `ingress: []`, selecting `app=api`. P1 allows `frontend→8080`, also selecting `app=api`. Is frontend blocked by P0?

**Suggested answer:** No under standard NetworkPolicy if egress/other network paths allow. P0 contributes the empty set; P1 contributes `frontend:8080`.

### Exercise 3 — Adding an allow-all policy

An engineer adds a policy with `ingress: - {}` selecting the API while default-deny still exists. What happens?

**Suggested answer:** The new policy can allow all ingress to the API under standard NetworkPolicy. Default-deny does not veto it. This is a massive permission-expanding change.

### Exercise 4 — Deleting default-deny yet still blocked

A Pod only has P0 default-deny and P1 allow `frontend:8080`. You delete P0, yet `QA→8080` requests still time out. Does this contradict the model?

**Suggested answer:** No. P1 still selects API ingress, so API remains **isolated**; the allow set still contains only `frontend:8080`. Other policies/infrastructure could also apply.

### Exercise 5 — No policies at all

No standard NetworkPolicy selects server ingress; client egress is also non-isolated. Does NetworkPolicy block TCP/8080?

**Suggested answer:** No under standard NetworkPolicy. However, Services, routes, firewalls, CNI, listeners, or authentication can still cause connections to fail.

### Exercise 6 — Two independent directions

API ingress allows `frontend→8080`; frontend has `policyTypes: [Egress]` and `egress: []`. Does `frontend→API` succeed?

**Suggested answer:** No under standard NetworkPolicy. The source is egress-isolated with no allows; an egress allow for the exact destination/port is needed while API ingress must also match.

### Exercise 7 — Ingress-only policy

A policy selecting `app=api` has `policyTypes: [Ingress]`, `ingress: []`. When Pod API initiates an outbound HTTPS call to an external API, is its egress isolated by this policy?

**Suggested answer:** No. That policy only isolates ingress. Check whether another egress policy selects API, as well as firewall/routing layers.

### Exercise 8 — `podSelector: {}`

A policy in namespace `payments` declares `podSelector: {}`. Which namespace's Pods does it select?

**Suggested answer:** **All Pods in namespace `payments`**, not cluster-wide.

### Exercise 9 — `namespaceSelector: {}`

An ingress peer has `namespaceSelector: {}` without a Pod selector. What scope does it select?

**Suggested answer:** Pods belonging to **all namespaces**. If ports are also unrestricted or the rule is unconstrained, it can open traffic very broadly.

### Exercise 10 — AND between namespace and Pod

You want only `role=web` Pods from namespace `frontend` to reach checkout API. How must the two selectors be structured?

**Suggested answer:** `namespaceSelector` and `podSelector` must sit **in the same element of the `from` list** to form AND. Splitting them into two elements makes OR.

### Exercise 11 — Two `from` items are OR

A rule has:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
  - podSelector:
      matchLabels:
        role: web
~~~

Can a Pod without `role=web` located in a `team=frontend` namespace be allowed?

**Suggested answer:** It can be allowed if port/protocol and other conditions match, because **the `namespaceSelector` entry is an OR peer** with the `podSelector` entry.

### Exercise 12 — Same-namespace policy and Pod selector peer

A NetworkPolicy in `payments` has `from: [{podSelector: {matchLabels: {role: frontend}}}]`. Is a `role=frontend` Pod in namespace `frontend` selected as a source?

**Suggested answer:** Not by this peer alone. A `podSelector` without `namespaceSelector` in a peer selects Pods **in the same `payments` namespace**. Cross-namespace sources require an appropriate `namespaceSelector`.

### Exercise 13 — No Cartesian product

P1 allows `frontend→8080`; P2 allows `monitor→9090`. Is frontend automatically allowed to 9090 because port 9090 appears in P2?

**Suggested answer:** No. Peers and ports within each rule are bound together; the union only adds the flows each individual rule actually allows.

### Exercise 14 — Apply order

In staging, the team creates `allow-frontend` first and then `default-deny`; in production, they create them in reverse order. The final state is identical. Is there any reason production should prefer `default-deny` first?

**Suggested answer:** There is no precedence by apply order in the standard API. However, **transition windows** can differ and require safe operational management.

### Exercise 15 — Deleting a single allow

Two policies both allow QA to API:8080, one by `role=qa` and one by `namespaceSelector: {}`. Does deleting the `role=qa` policy block QA?

**Suggested answer:** No, because the broad allow still exists. You must evaluate **all policies selecting API** and the final union.

### Exercise 16 — Ingress allowed yet DNS fails

Frontend has ingress allow to API, yet frontend also has default-deny egress. `nslookup api-http` fails. Where do you fix first?

**Suggested answer:** Check frontend's DNS egress, actual resolver, CNI/Service DNS. Ingress allow on the API does not ensure the client is allowed to query DNS.

### Exercise 17 — Adding a TCP 443 only rule

An egress policy has `ports: [{protocol: TCP, port: 443}]` but **omits `to`**. Is it true this allows only the trusted payment API?

**Suggested answer:** No. It can allow TCP/443 to arbitrary destinations; standard NetworkPolicy does not restrict FQDNs or validate TLS services. Exact destinations/proxies/identities are required.

### Exercise 18 — Service vs. Pod port

Service `api-http` has `port: 80`, `targetPort: 8080`. The Pod's ingress NetworkPolicy lists only TCP/80 while the Pod listens on 8080. What needs checking?

**Suggested answer:** The destination port after Service translation is usually the Pod endpoint `8080`; check the port used by NetworkPolicy/CNI enforcement and `targetPort`. Do not assume Service port 80 is the Pod listener port.

### Exercise 19 — Policy names

A namespace has policy `deny-everything-super-high-priority` with `ingress: []` and policy `allow-everything` with `ingress: - {}`, both selecting the Pod. What effect does the long name “high-priority” have?

**Suggested answer:** No priority effect in standard NetworkPolicy. Allow-all can open all ingress traffic even though the policy named deny still exists.

### Exercise 20 — Workload labels change on rollout

P0 default-deny selects `app=orders`; a new Deployment version changes Pod labels to `app=orders-v2`. If no other policy selects the new Pods, what risk can arise?

**Suggested answer:** New Pods may **no longer be isolated** by P0 and traffic is allowed under standard NetworkPolicy in that direction. Selectors/labels must be reviewed alongside Pod template rollouts.

### Exercise 21 — NetworkPolicy accepted by API yet traffic still passes

You create default-deny, `kubectl get networkpolicy` displays it properly, yet any Pod can still connect. Can you assert someone added an allow-all?

**Suggested answer:** Not yet. Check selectors, `policyTypes`, other policies, CNI enforcement, `hostNetwork`/node traffic, NAT, existing connections, and test path. API acceptance does not prove dataplane enforcement.

### Exercise 22 — Vendor CNI with deny rules

A cluster also uses vendor CRDs with `deny` and `priority`. Can you directly apply the standard NetworkPolicy union formula to predict every connection?

**Suggested answer:** No. You must understand the CRD/vendor semantics and CNI enforcement order. The union formula describes **standard Kubernetes NetworkPolicies** evaluated on their own, and does not guarantee the entire policy stack of every CNI.

### Exercise 23 — Ping and TCP

Pod A cannot ping Pod B, yet `wget http://B:8080` succeeds. Should you conclude TCP being allowed is an enforcement bug because ping fails?

**Suggested answer:** No. ICMP and TCP have different semantics/enforcement; test the exact application protocol/port and check CNI flow evidence.

### Exercise 24 — Rule without `from`

~~~yaml
ingress:
  - ports:
      - protocol: TCP
        port: 8080
~~~

Which sources are allowed into the Pod selected by the policy?

**Suggested answer:** A rule without `from` allows TCP/8080 ingress **from all sources under standard NetworkPolicy**, not just frontend. This case must be reviewed carefully.

### Exercise 25 — Pull Request review

A PR adds an allow policy with `namespaceSelector: {}` for the payment API and says “we already have default-deny so this won't widen permissions.” How do you push back?

**Suggested answer:** Default-deny does not veto allows. `namespaceSelector: {}` can select all namespaces, widening ingress. Require narrow namespace + Pod selectors, permission/owner review, disallowed-source tests, and combined policy inspection.

### Exercise 26 — Implicit PolicyTypes

An author omits `policyTypes`, writing only `podSelector: {}` and `egress: []`. They intend to block namespace-wide egress. Should this be approved?

**Suggested answer:** Do not rely on inferring intent from an ambiguous structure. Under NetworkPolicy defaulting, when there are no egress rules and `policyTypes` is omitted, Egress may **not** be marked isolated as they expect; explicitly declare `policyTypes: [Egress]` and `egress: []`, then test.

## 15. Operations checklist and summary

### 15.1. Before creating a policy

- [ ] Know the exact namespace and workload owner.
- [ ] Verify CNI enforces policy; do not rely solely on API objects.
- [ ] Inspect live Pod labels and Pod template labels of Deployments/StatefulSets/DaemonSets.
- [ ] Identify which Pods need to be isolated in ingress/egress directions.
- [ ] Declare `policyTypes` explicitly.
- [ ] Inspect **all policies selecting the Pod**; not just a file named default-deny.
- [ ] Specify each peer and destination port/protocol without widening beyond need.
- [ ] Verify `namespaceSelector` + `podSelector` (AND) vs. multiple peers (OR).
- [ ] Avoid accidentally using `ingress: - {}` or `egress: - {}`.
- [ ] Understand that rules omitting `from`/`to`/`ports` can be broader than expected.
- [ ] Review permissions to create NetworkPolicies and edit Pod/Namespace labels.

### 15.2. When deploying default-deny

- [ ] Do not apply to shared/production namespaces without a dependency inventory.
- [ ] Prepare required allow rules for the app, DNS, monitoring, and external services.
- [ ] Verify Service selector/EndpointSlice/`targetPort`; do not confuse Service port with Pod port.
- [ ] Determine whether the app requires cross-namespace or cross-node traffic.
- [ ] Have tests from valid clients **and** disallowed clients.
- [ ] Monitor readiness, availability, latency, TCP errors, and application metrics during rollout.
- [ ] Have a reviewed rollback; do not use allow-all as a long-term firefighting fix.
- [ ] Account for policy/CNI convergence time and test with new connections.

### 15.3. When a connection unexpectedly still works

- [ ] Identify source/destination Pods, port, protocol, namespace, and timestamp.
- [ ] Verify the policy selects the target Pod with exact labels and `Ingress`.
- [ ] Compute the **union of all ingress allow rules** across policies selecting the target.
- [ ] Look for allow-all, empty `namespaceSelector`, or rules missing `from`/`ports`.
- [ ] Check whether the source is a regular Pod, `hostNetwork`, or node traffic.
- [ ] Check global/vendor policies and CNI implementation.
- [ ] Use new connections and flow telemetry rather than concluding from old sessions.
- [ ] If fixing, update the GitOps source of truth and conduct an impact review.

### 15.4. When a connection is unexpectedly blocked

- [ ] Verify both source egress **and** destination ingress.
- [ ] Check whether DNS is allowed and the actual resolver is correct.
- [ ] Confirm listener, Service port, `targetPort`, and Ready EndpointSlice.
- [ ] Check NetworkPolicies in both source/destination namespaces, along with actual Pod labels.
- [ ] Distinguish policy drops from DNS errors, timeouts, TCP resets, TLS errors, and HTTP status codes.
- [ ] Check CNI flow/drop reasons when authorized; do not restart CNI yourself.
- [ ] Verify tests run from **the exact client Pod**, not localhost on the server.
- [ ] Document all changes and verify after rollback.

### 15.5. Quick reference table

| Case | Standard NetworkPolicy rule |
| --- | --- |
| **No policy selects Pod in a direction** | That direction is non-isolated; standard NetworkPolicy does not block |
| **One or more policies select Pod in a direction** | Union of all allow rules of policies in that direction |
| **`default-deny` + `allow-frontend`** | Frontend remains allowed per the rule |
| **`default-deny` + `allow-all`** | Allow-all can open all traffic in that direction |
| **Delete an allow policy** | Removes that policy's allow portion, unless another policy also allows |
| **Two ingress rules/policies** | OR across sets of allowed connections |
| **Peer `namespaceSelector` + `podSelector` in same item** | AND between namespace and Pod labels |
| **Two separate `from`/`to` items** | OR across peers |
| **Ports in one rule** | OR across ports, combined with peers in that rule |
| **Target ingress and source egress** | Both must allow if each direction is isolated |
| **CNI lacks enforcement** | API object alone is insufficient to prove traffic is blocked |
| **Labels change after rollout** | Policy scope can change immediately when selectors stop matching |

### 15.6. Five-question verification mindset

When looking at a request between two Pods, answer sequentially:

1. **Which Pods are really source and destination?** Record namespace, labels, port, and protocol.
2. **Which directions are isolated?** Destination ingress, source egress, or both?
3. **Which policies select each Pod for each direction?** Do not filter by policy name first.
4. **What is the exact union of allow rules?** Read AND/OR, selectors, and ports, avoiding accidental source/port cross-multiplication.
5. **Does the dataplane enforce the result?** CNI enforcement, NAT/service paths, node exceptions, other policies, and new connection tests.

**Conclusion:** Standard Kubernetes `NetworkPolicy` is an **additive allow model**, not a prioritized deny/allow list. When a Pod is isolated in a direction, the policies selecting that Pod **jointly contribute the union of allowed flows**. A `default-deny` policy merely contributes **the empty set**, unable to veto allows from other policies. Pod-to-Pod connections must also satisfy **source egress and destination ingress** when the respective directions are isolated.

For safe operations: govern selectors/labels and policy creation permissions, review the **combined allow set**, test both allowed and disallowed sources, verify CNI enforcement, and track changes via GitOps. As deployments, updates, scheduling, or autoscaling create new Pods, understanding **additivity** protects workloads against accidental over-exposure without breaking essential flows for Services, DNS, storage, monitoring, and applications.
