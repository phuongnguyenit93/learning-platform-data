# Namespace Default Deny: Designing Secure NetworkPolicies in Kubernetes

Suppose a Kubernetes cluster runs `frontend`, `orders-api`, and `database` services in the `commerce` namespace. By business requirement, `frontend` only needs to call `orders-api:8080`, while only `orders-api` may connect to `database:5432`. Without proper segmentation rules, a compromised `frontend` Pod could attempt direct connections to the database, other internal services, or arbitrary Internet destinations. The first line of defense is typically **default deny**: disallow connections that are not explicitly declared, then narrowly open only legitimate flows.

However, adding a single `NetworkPolicy` YAML is not enough to guarantee safety. Misconfiguration can sever DNS, telemetry, and application traffic; a CNI that does not enforce NetworkPolicy leaves the policy sitting in the API while blocking zero packets. Furthermore, default deny does not replace TLS/mTLS, IAM, application authorization, or node/cloud firewall layers.

Within the **Kubernetes Network Security** chapter of module **SECURITY_NETWORK_SECURITY**, this lesson examines how to use **Kubernetes NetworkPolicy to implement namespace-level default deny**, aligned with defense in depth: network segmentation, firewalls, connection authentication, intrusion monitoring, and secure network architecture.

After completing this lesson, you will be able to:

1. Explain **default allow**, **ingress isolation**, **egress isolation**, and directional default deny for Pods.
2. Author `NetworkPolicy` manifests that default-deny ingress, egress, or both within a namespace.
3. Build a **flow matrix** and add minimal allow rules for DNS, ingress controllers, service-to-service, databases, and monitoring.
4. Avoid bugs with `podSelector`, `namespaceSelector`, labels, **additive** rule unions, and scenarios where both source and destination are isolated.
5. Distinguish the scope of standard NetworkPolicy from intra-Pod traffic, node/host traffic, `hostNetwork`, service meshes, cloud load balancers, and CNI extensions.
6. Plan controlled rollouts/rollbacks and verify **ALLOW and DENY** using datapath and telemetry evidence.
7. Diagnose DNS, Service VIP/EndpointSlice, port, NetworkPolicy, CNI, TLS, and authorization failures without blindly deleting policies.
8. Design labs, incident runbooks, policy-editing access controls, and operational checklists.

> **Scope and conventions:** All namespaces (`commerce`, `edge-ingress`, `observability`), applications, IPs, hostnames, and labels in the examples are simulated; they take effect only on a cluster configured accordingly. Commands modifying Kubernetes resources must be executed only in authorized lab/staging environments after verifying context, CNI, labels, routes, applications, and recovery procedures.

## 1. What Problem Does Default Deny Solve?

Kubernetes provides `NetworkPolicy` to describe **permitted traffic** to and from selected Pods along ingress and egress directions. In the standard NetworkPolicy model, if no NetworkPolicy selects a Pod to isolate a direction, that Pod **is not restricted in that direction by NetworkPolicy**, even though firewalls, cloud routing, or the application may still block traffic.

### 1.1. Before Default Deny

```mermaid
flowchart LR
    subgraph NS["Namespace commerce"]
      F["Frontend Pod"]
      A["Orders API Pod"]
      D["Database Pod"]
      M["Maintenance Pod"]
    end
    F -->|"Valid business flow"| A
    A -->|"Valid business flow"| D
    F -. "Reachable if network permits" .-> D
    M -. "Can probe" .-> A
    M -. "Can probe" .-> D
```

Dashed arrows illustrate **paths that may exist if other layers do not block them**; this does not mean every cluster allows every packet. The architectural flaw here is **undeclared network permissions**: whenever a new Pod appears, it can reach unrelated targets.

### 1.2. After Default Deny and Minimal Allows

```mermaid
flowchart LR
    subgraph NS["Namespace commerce — default deny"]
      F["Frontend Pod"]
      A["Orders API Pod"]
      D["Database Pod"]
      M["Untrusted Pod"]
    end
    F -->|"ALLOW TCP/8080"| A
    A -->|"ALLOW TCP/5432"| D
    F -. "Direct DENY" .-> D
    M -. "DENY" .-> A
    M -. "DENY" .-> D
```

When **bidirectional default deny** is properly enforced, connections lacking an allow rule in the required direction are denied. However:

- Policies apply to **selected Pods**, not directly to Service objects, nodes, or individual containers.
- Standard NetworkPolicy primarily handles **L3/L4 reachability**, lacking built-in authorization by HTTP path, JWT scope, or database table.
- Allow rules across multiple NetworkPolicies are **additive**; there is no high-priority `deny` override in the standard API.
- Actual outcomes depend on **CNI enforcement support** and the real packet path.
- Pods in other namespaces are not automatically isolated simply because namespace `commerce` has default deny.

### 1.3. Balancing Security and Availability Together

Default deny has two sides:

| Perspective | Improved When Designed Right | Can Break When Misconfigured |
|---|---|---|
| Security | Reduces lateral movement and internal scanning | One overly broad allow rule voids segmentation |
| Application | Required flows are explicitly inventoried | API and DB lose connectivity due to missing rules |
| DNS | Only approved resolvers can be queried | Pods fail to resolve Services/endpoints |
| Observability | Improves detection of out-of-policy traffic | Monitoring/OTel/tracing gets blocked |
| Operations | Easier peer review of inter-service changes | Deploys/sidecars/health checks fail |
| Recovery | Tested rollback path exists | Severs management paths or unexpected control-plane dependencies |

A compliant design requires **evidence that legitimate flows work and unauthorized flows are blocked**, not just a YAML manifest applying cleanly or a green dashboard.

## 2. Properly Understanding Ingress and Egress Isolation

### 2.1. NetworkPolicy Is a Namespaced Resource

A NetworkPolicy lives in exactly **one namespace**. `spec.podSelector` selects Pods **within that namespace**. `namespaceSelector` inside `ingress.from` or `egress.to` selects Pods in other namespaces by namespace labels.

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-ingress
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Here `podSelector: {}` means **select all Pods in namespace `commerce`**. It does **not** select all Pods across the cluster.

### 2.2. When Is a Pod Ingress-Isolated?

A Pod becomes **ingress-isolated** when at least one NetworkPolicy selects it and includes `Ingress` in `policyTypes` (or the direction is inferred by the API when omitted).

Once ingress-isolated, traffic from other Pods is permitted only per **the union of ingress allow rules** across NetworkPolicies selecting the target Pod, subject to rules on out-of-scope traffic and implementation behavior.

Key point: NetworkPolicy **does not block** a Pod simply because a namespace is named `secure` or a `Service` uses `ClusterIP`.

### 2.3. When Is a Pod Egress-Isolated?

A Pod is **egress-isolated** when at least one NetworkPolicy selects it and includes `Egress` in `policyTypes`. Outbound traffic must then be permitted by an appropriate egress rule.

An `Ingress`-only policy **does not restrict egress** of the selected Pods. An `Egress`-only policy **does not block ingress**.

### 2.4. Bidirectional Allows When Both Source and Destination Are Isolated

Suppose `frontend` and `orders-api` both have default-deny ingress/egress. For `frontend` to call `orders` over TCP/8080, you need:

1. Egress from **`frontend`** to **`orders-api`** TCP/8080 permitted.
2. Ingress at **`orders-api`** from **`frontend`** TCP/8080 permitted.
3. Valid DNS, routes, CNI/Service datapath, and an active listener in the app.

| Source Is Egress-Isolated | Destination Is Ingress-Isolated | NetworkPolicy Rule Requirement |
|---|---|---|
| No | No | Not blocked by NetworkPolicy in either direction |
| Yes | No | Source egress allow |
| No | Yes | Destination ingress allow |
| Yes | Yes | **Both source egress and destination ingress allow** |

Return traffic for an allowed connection is generally tracked by stateful CNI mechanisms; you **do not typically need symmetric rules for reply packets** as in a stateless ACL. However, UDP, ICMP, host/node traffic, and connection tracking vary by implementation and must be verified.

### 2.5. NetworkPolicies Combine as a Union, Not a Priority Deny List

Suppose:

```text
Policy A allows frontend → orders-api TCP/8080
Policy B allows monitoring → orders-api TCP/9090
```

When both select `orders-api` ingress, **both sets of flows are allowed**. There is no "last deny wins." If another policy accidentally allows the entire namespace on all ports, stricter allow rules **cannot negate** it.

```yaml
# RISKY EXAMPLE: allows all sources to all ports
# on selected Pods. Do not apply to production.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: broad-allow-example
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress:
    - {}
```

`ingress: [{}]` under NetworkPolicy semantics means **allow broad ingress** to selected Pods, not default deny. This configuration defeats security goals even if another policy named `default-deny` remains present.

## 3. Three Fundamental Default-Deny Configurations

Choose according to your goal: block **inbound callers**, block **outbound Pod connections**, or block **both**. Use explicit `policyTypes` and empty rule arrays for clarity during review.

### 3.1. Namespace Default-Deny Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

**Expected effect:** all Pods in namespace `commerce` are ingress-isolated except flows allowed by ingress rules in other NetworkPolicies. Does not egress-isolate Pods.

Well-suited when first locking down inbound callers while egress dependencies are still being inventoried. However, mitigating data exfiltration or lateral movement from a compromised Pod requires adding egress controls.

### 3.2. Namespace Default-Deny Egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

**Expected effect:** all Pods in `commerce` are egress-isolated except flows allowed by egress rules in other NetworkPolicies. Does not ingress-isolate Pods.

**Note:** DNS, metrics pushes, service discovery, API calls, database queries, and external identity dependencies can be blocked. Never enable egress deny before mapping required outbound paths.

### 3.3. Default-Deny Both Ingress and Egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

**Expected effect:** all Pods in `commerce` are isolated in both directions within NetworkPolicy capabilities. Only flows allowed by other policies, plus out-of-scope/implementation exceptions, can pass.

**Never apply directly to a production namespace before preparing allow rules.** In particular, a successful `kubectl apply` confirms only API acceptance, not CNI enforcement or unbroken dependencies.

### 3.4. One Bidirectional Policy vs. Two Separate Policies?

| Option | Strengths | Tradeoffs |
|---|---|---|
| `default-deny-all` | Single clear baseline to audit | Enabling both directions simultaneously increases disruption risk |
| `default-deny-ingress` + `default-deny-egress` | Roll out one direction at a time; phased rollback | Must ensure both remain present post-rollout |
| Deny baseline targeting specific workload labels | Safer per-workload canary | Does not achieve **namespace-wide** default deny when Pods are added or labels change |

For long-term **namespace-wide default deny**, `podSelector: {}` is standard because any new Pod added to the namespace inherits the baseline. During a canary phase, selecting a specific label reduces blast radius, but clearly document that it is **not yet namespace-wide default deny**.

### 3.5. Why "Policy Exists" Is Not Enough

Kubernetes only defines the NetworkPolicy object; **the network plugin/CNI must support enforcement**. You may observe:

```text
kubectl get networkpolicy default-deny-all -n commerce
→ Resource EXISTS

Pod frontend → Pod database
→ Connection still succeeds because CNI does not enforce policy or path is out of scope
```

To conclude `default-deny` works, you must:

1. Confirm the CNI/datapath enforces standard `networking.k8s.io/v1`.
2. Verify namespace, Pods, labels, and directions.
3. Test an **out-of-policy flow where the destination is actually listening**.
4. Collect CNI drop/verdict telemetry or equivalent proof where supported.
5. Check direct/Service/NodePort/host-networking paths and unintended egress paths per the threat model.

## 4. Prepare a Flow Matrix Before Locking Down a Namespace

This is the most critical step so default deny **does not turn into an availability incident**.

### 4.1. Example Architecture of the `commerce` Namespace

```mermaid
flowchart TB
    U["External client"] --> L["Ingress controller / Gateway"]
    subgraph NS["Namespace commerce"]
      F["Frontend Pod<br/>app=frontend"]
      A["Orders API Pod<br/>app=orders-api"]
      D["Database Pod<br/>app=database"]
    end
    L -->|"TCP/8080"| F
    F -->|"TCP/8080"| A
    A -->|"TCP/5432"| D
    F -->|"UDP/TCP 53"| N["Cluster DNS"]
    A -->|"UDP/TCP 53"| N
    O["Monitoring collector"] -->|"TCP/9090"| A
```

Simplified diagram: in practice, the ingress controller, DNS, and monitoring may live in other namespaces with their own egress isolation. The database may be a managed service rather than a Pod, changing the allow rules required.

### 4.2. Source–Destination Matrix

| Source | Destination | Target Protocol/Port | Expected Action | Justification |
|---|---|---|---|---|
| Trusted ingress controller | Frontend Pods | TCP/8080 | ALLOW | Public gateway requests |
| Frontend Pods | Orders API Pods | TCP/8080 | ALLOW | Business logic |
| Orders API Pods | Database Pods | TCP/5432 | ALLOW | Data access |
| Frontend/Orders Pods | Approved resolver | UDP/TCP 53 | ALLOW | Service discovery |
| Monitoring collector | Orders API Pods | TCP/9090 | ALLOW | Scrape metrics |
| Frontend Pods | Database Pods | TCP/5432 | **DENY** | No business need |
| Unknown Pod | Orders API Pods | TCP/8080 | **DENY** | Prevent lateral movement |
| Orders API Pods | Arbitrary Internet | Any | **DENY** | Block unapproved egress |
| Unknown external source | Pod admin/debug port | Any | **DENY** | Protect admin surfaces |

**Each ALLOW in the table must map to both ingress and egress when both ends are isolated.** Record ownership, namespace/Pod selectors, real DNS targets, expected TLS identities, routes, and test commands for every row.

### 4.3. Commonly Overlooked Dependencies

Beyond core APIs, survey:

- Cluster DNS / CoreDNS / NodeLocal DNSCache, both UDP and TCP.
- Ingress controller / Gateway API controller and load balancer health checks.
- Monitoring: Prometheus scrapes, OpenTelemetry collectors, log shipping agents.
- Service mesh proxies: control-plane discovery, CA/certificate rotation, and telemetry.
- Workload identity, external identity providers, KMS/secrets services, and approved API endpoints.
- Stateful databases/queues/caches, cloud private endpoints, and external payment partners.
- Infrequent batch jobs/cronjobs absent from short log windows.
- Application egress for certificate revocation/renewal or upstream service calls.

**Distinguish traffic sent by application Pods** from traffic sent by kubelet/nodes, such as node container-image pulls. Do not blindly add container-registry egress to every Pod if image pulling occurs outside the Pod network namespace.

## 5. Minimal Allow Rules After Default Deny

This section implements Section 4's matrix with **standard Kubernetes NetworkPolicy**. Assumptions:

```text
Namespace: commerce
  app=frontend    — HTTP listener TCP/8080
  app=orders-api  — HTTP listener TCP/8080; metrics TCP/9090
  app=database    — PostgreSQL listener TCP/5432

Namespace: edge-ingress
  app.kubernetes.io/name=ingress-nginx

Namespace: observability
  app=prometheus

Namespace: kube-system
  k8s-app=kube-dns (only in test clusters using this label)
```

These labels and ports **are not mandatory defaults in Kubernetes or every provider**. Verify actual labels with `kubectl get pods --show-labels`, Service target ports, namespace labels, and your cluster's CNI before applying. All policies below assume `default-deny-all` is present in namespace `commerce`.

### 5.1. Allow Ingress from Trusted Ingress Controller to Frontend

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-from-edge-ingress
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-ingress
          podSelector:
            matchLabels:
              app.kubernetes.io/name: ingress-nginx
      ports:
        - protocol: TCP
          port: 8080
```

A single item in `from` containing both `namespaceSelector` and `podSelector` expresses:

> Only Pods with `app.kubernetes.io/name=ingress-nginx` **located in namespace `edge-ingress`** may send ingress to `frontend:8080`.

**Verify the actual source:** some ingress/LB setups use host networking, node-local proxies, source NAT, or proxy-only subnets where backend traffic arrives from a node/proxy IP rather than the assumed Pod source IP. This policy **does not automatically allow ingress from every cloud load balancer type**. Inspect the traffic path and CNI enforcement scope.

If the ingress controller Pod is also egress-isolated in its own namespace, you must add an **egress allow in the controller's namespace**; a policy in `commerce` cannot grant egress to it.

### 5.2. Allow Frontend Egress to Orders API

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-orders
  namespace: commerce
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
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

Because `podSelector` in `to` has no `namespaceSelector`, it selects `orders-api` Pods in **the same `commerce` namespace**. This policy only opens **frontend's egress** to those Pods/ports; it does not open orders' ingress.

### 5.3. Allow Orders API Ingress from Frontend

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-frontend
  namespace: commerce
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

Combine **5.2 and 5.3** so `frontend` can reach `orders` on TCP/8080 under NetworkPolicy, assuming routing, Services, and listeners are working. Applying only 5.3 after full default deny still leaves `frontend` blocked on egress.

### 5.4. Allow Orders API Egress to Database

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-to-database
  namespace: commerce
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
              app: database
      ports:
        - protocol: TCP
          port: 5432
```

### 5.5. Allow Database Ingress from Orders API

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-from-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: database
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

Combining **5.4 and 5.5** opens TCP/5432 strictly from `orders` to `database` in this simulated namespace. `frontend` is excluded from allowed sources, so `frontend → DB` will be denied in at least one direction when default-deny enforcement is active.

**Data security note:** NetworkPolicy allowing DB connections does not replace database authentication, TLS, or SQL permissions. A compromised `orders-api` can still abuse its own legitimate DB privileges; enforce DB roles and app-level authorization.

### 5.6. Allow Monitoring Metrics Scrape

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-metrics-from-prometheus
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
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9090
```

This policy opens **ingress to `orders`** for the exact monitoring Pods. If the monitoring Pod is egress-isolated, the observability team must permit its egress separately. If the metrics endpoint exposes sensitive data, enforce **mTLS/service authentication, monitoring network isolation, and endpoint authorization**; NetworkPolicy does not inspect response bodies.

### 5.7. Combined Evaluation Summary

| Flow | Source Egress | Destination Ingress | Expected Outcome |
|---|---|---|---|
| Edge controller → Frontend:8080 | Per source policy in `edge-ingress` | Rule 5.1 | ALLOW if datapath matches |
| Frontend → Orders:8080 | Rule 5.2 | Rule 5.3 | ALLOW |
| Orders → Database:5432 | Rule 5.4 | Rule 5.5 | ALLOW |
| Prometheus → Orders:9090 | Per source policy in `observability` | Rule 5.6 | ALLOW if source egress is open |
| Frontend → Database:5432 | No egress allow | No ingress allow from frontend | **DENY** |
| Unknown Pod → Orders:8080 | Depends on source policy | No matching ingress allow | **DENY** |
| Orders → Arbitrary Internet | No matching egress allow | Outside namespace | **DENY** within NetworkPolicy scope |

**Port warning:** if a Kubernetes Service uses `port: 80` with Pod `targetPort: 8080`, NetworkPolicy matching relative to DNAT/Service VIPs can differ by CNI and packet path. These examples deliberately use **matching target port 8080** to reduce ambiguity. Always test connectivity through the **actual Service the app calls**, not solely direct Pod IPs.

## 6. Allowing DNS Without Opening All Egress

### 6.1. Why Does Default-Deny Egress Break DNS?

When a Pod calls `orders-api.commerce.svc.cluster.local`, it sends a DNS query to the resolver configured via `dnsPolicy`, `/etc/resolv.conf`, and cluster networking. If the Pod is egress-isolated, DNS queries must also be explicitly permitted within enforcement scope.

```text
Frontend Pod
    |
    +-- UDP/TCP 53 → Cluster DNS resolver
    |
    +-- TCP/8080  → Orders API after resolution
```

Without DNS permission:

- Clients time out because DNS queries or replies cannot reach the resolver.
- Cached DNS entries may temporarily mask the failure.
- Hardcoded IPs may still work if IP flows are permitted.
- `NXDOMAIN` typically means **the resolver responded that the name does not exist**; do not confuse it with a network-policy timeout.

### 6.2. Example Egress Allow to CoreDNS Pods

Assuming you verified CoreDNS Pods carry `k8s-app=kube-dns` in namespace `kube-system` and the CNI enforces policy on this Service destination:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: commerce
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

`podSelector: {}` here intentionally allows **all Pods in `commerce`** egress to the selected resolver. It does **not** allow Pods to reach any other destination because only those target Pods and ports are listed.

**Checks before using:**

1. Verify `kube-system` and Pod labels actually match.
2. Do DNS requests hit **CoreDNS Pod IPs, Service VIP, NodeLocal DNSCache, or a custom resolver**?
3. Where does the CNI enforce policy relative to Service DNAT / NodeLocal forwarding?
4. Does DNS use UDP/TCP 53 or another mechanism like DNS-over-TLS on a separate component?
5. Have you tested a query from **the real source Pod** with the active policy applied?

Some clusters run **NodeLocal DNSCache** on a link-local address or route Pod-to-node DNS traffic differently. In such cases, a rule matching only CoreDNS Pods may **fail to match the actual path**. Tailor the rule to your real topology and telemetry rather than guessing addresses.

### 6.3. DNS Egress Allow Is Not Complete DNS Security

Permitting a Pod to query a resolver does not prove **the returned name points to the right service**, nor does it stop DNS data exfiltration if the resolver resolves arbitrary domains.

Pair with:

- Approved DNS resolvers and DNS query logging/analysis where appropriate.
- Resolver-level policies, DNS firewalls, or egress filtering as needed.
- Blocking direct outbound access to rogue resolvers and DoH/DoT bypasses if required by the threat model.
- TLS/mTLS verifying service identity post-resolution.
- Never treating a DNS name as a credential or user authorization.

### 6.4. Never Open Overly Broad DNS Egress Just to Make Apps Work

The rule below may restore DNS, yet opens queries to every IPv4 destination, violating least privilege:

```yaml
# NOT RECOMMENDED when only cluster DNS is needed.
egress:
  - to:
      - ipBlock:
          cidr: 0.0.0.0/0
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
```

It also misses IPv6/DoH and can behave differently across CNIs. Target the exact resolver, protect the real resolution path, and test policy enforcement.

## 7. Selectors and Labels: Small Syntax Mistakes Can Grant Broad Access

### 7.1. A `podSelector` Selects Only Within the Policy's Scope

Example:

```yaml
podSelector:
  matchLabels:
    app: orders-api
```

In `spec.podSelector`, this selects **Pods in the policy's namespace**. It does **not** select `orders-api` Pods across all namespaces. In `from`/`to.podSelector` without `namespaceSelector`, peer Pods are likewise scoped to the NetworkPolicy's namespace.

### 7.2. AND vs. OR Between namespaceSelector and podSelector

**Correct syntax to select monitoring Pods in the exact namespace:**

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: observability
    podSelector:
      matchLabels:
        app: prometheus
```

This is **AND**: Pods must simultaneously reside in the matching namespace and carry `app=prometheus`.

**The syntax below is vastly broader:**

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: observability
  - podSelector:
      matchLabels:
        app: prometheus
```

This is **OR** across two peer alternatives: all Pods in namespace `observability`, **or** `app=prometheus` Pods inside the NetworkPolicy's own namespace. The two snippets are **not equivalent**.

### 7.3. `namespaceSelector: {}` Does Not Mean "Current Namespace"

An empty selector such as:

```yaml
from:
  - namespaceSelector: {}
```

typically selects **all namespaces**, not solely the current namespace. To allow labeled Pods in the same namespace, use `podSelector` without `namespaceSelector`.

Similarly, a peer:

```yaml
from:
  - podSelector: {}
```

selects all Pods in **the same namespace as the policy**. However, writing:

```yaml
from:
  - namespaceSelector: {}
    podSelector: {}
```

can open access to **all Pods in all namespaces**—an extremely permissive rule.

### 7.4. Changing Labels Changes Access

If a rule allows Pods with `app=frontend` to call `orders`, and an untrusted principal can create a Pod carrying `app=frontend`, it can gain access under **label-based network policy**. Therefore:

- Restrict permissions to create/patch Pods, labels, and NetworkPolicies using Kubernetes RBAC.
- Govern namespace membership/labels and admission policies as needed.
- Never treat self-declared labels as **cryptographic workload identity**.
- Enforce mTLS/service identity/application authorization to verify real callers.
- Apply default deny selecting **all Pods** so new Pods do not become unisolated if labels change.

### 7.5. Policies Missing Pods After Rollouts

```text
Old Deployment: app=orders-api
New Deployment: app=orders-v2

Ingress rule:
  podSelector app=orders-api
```

After deployment, new Pods may fail to match needed allow rules. With namespace-wide default deny, new Pods stay isolated by baseline so requests fail—a visible **fail-closed** failure. Without namespace default deny, isolating only `app=orders-api` leaves `orders-v2` Pods **unisolated**, causing unintended exposure.

Test selectors using the **exact labels of the new rollout** and watch Pod UIDs, EndpointSlices, and error rates throughout deployment.

## 8. What Standard NetworkPolicy Does Not Protect

Namespace default deny is an essential control, yet provides **bounded guarantees**.

| Target / Flow | Does Standard NetworkPolicy Protect Completely? | Compensating Controls |
|---|---|---|
| Pod-to-Pod across namespaces | Yes within CNI support scope | Authorization, mTLS, proper bidirectional ingress/egress |
| Two containers in the same Pod | **Cannot separate individual containers** | Split into separate Pods if needed, local app auth, least privilege |
| `localhost` in the same network namespace | Not a Pod NetworkPolicy boundary | Local listener protection, process boundaries |
| `hostNetwork` Pod | Policy behavior varies by CNI | Host firewall / CNI host policies, RBAC, hardening |
| Kubelet ↔ Pod/node traffic | Exceptions/scope per Kubernetes and CNI | Node security/health design |
| `hostPort`/NodePort/LoadBalancer | Depends on datapath, source NAT, exposure type | Node/cloud firewalls, ingress security, direct testing |
| Cloud managed DB / public endpoint | Cannot rely solely on namespace policy | Cloud SG/NSG/service firewall, IAM, TLS/DB auth |
| Deny HTTP `/admin` while allowing `/health` | Not a standard L7 feature | App auth, gateway, L7 CNI extensions if supported |
| Allow only domain `payments.example.test` | No standard FQDN selector | CNI FQDN policy extension, proxy/egress controls |
| Block a flow allowed by another policy | No ordered explicit deny in standard API | Fix broad allow, or use CNI-specific deny extension if supported |
| Stolen certificate/secret/token | NetworkPolicy does not validate credentials | IAM, short-lived credentials, mTLS, secrets policy |

### 8.1. Containers in the Same Pod Share a Network Namespace

Containers in the same Pod typically share **one Pod IP and loopback namespace**. A sidecar can call a `127.0.0.1` endpoint exposed by the main app. A Pod-selecting NetworkPolicy cannot express "allow sidecar A to `localhost:8080` while denying sidecar B" by **container identity**.

When genuine network isolation is required between two workloads, **split them into separate Pods**, combined with NetworkPolicy and application authentication.

### 8.2. Node, hostNetwork, and Packet-Path Exceptions

Traffic to/from the node running a Pod has special behavior in the Kubernetes model, and applying NetworkPolicy to `hostNetwork` Pods depends on the implementation. Never claim namespace default deny **blocks all flows to the host, metadata IP, kubelet, or CNI agent**.

To achieve that protection:

- Audit host/node firewalls, cloud SG/NSG, and CNI-specific host policies.
- Restrict `hostNetwork`, `hostPort`, privileged Pods, and access to Docker/container runtime sockets.
- Enforce admission policies and RBAC controlling who can deploy risky Pod specs.
- Test traffic to node IPs, metadata services, the API server, and non-standard Pod-to-Pod paths within authorized scope.

### 8.3. NetworkPolicy Does Not Encrypt Payloads

Pod A → Pod B traffic allowed by NetworkPolicy may still be plaintext HTTP. When confidentiality, integrity, and peer authentication are required, use **TLS/mTLS** in the application or service mesh with proper trust anchors, SAN/workload identities, and certificate rotation.

Service mesh mTLS also does not replace NetworkPolicy: proxy-to-proxy encryption secures transport, yet apps still need authorization, and flows bypassing sidecars or ambient datapaths must be evaluated.

### 8.4. NetworkPolicy Does Not Replace Other Security Controls

Kubernetes Pod Security Admission, RBAC, IAM, image provenance, secrets management, and application AuthN/AuthZ address distinct threat vectors. An attacker authorized to edit NetworkPolicies/labels or holding host admin privileges can undermine the trust model that Pod-level NetworkPolicy assumes.

**Scope summary:** NetworkPolicy narrows *which network paths can reach where*; it does not prove *who is calling*, *that request payloads are valid*, or *that the control plane is protected*.

## 9. Service VIPs, NAT, CNI, and Target Ports: Details That Make Policy Unpredictable

A Pod usually calls a **Service DNS name** rather than a Pod IP directly. A Kubernetes Service introduces a logical address such as ClusterIP, while the datapath forwards traffic to selected backend Pod endpoints. Which IP/port NetworkPolicy sees can be affected by **DNAT/SNAT and the implementation**.

### 9.1. Request Diagram to ClusterIP

```mermaid
sequenceDiagram
    participant F as Frontend Pod
    participant DNS as Cluster DNS
    participant VIP as Service dataplane
    participant A as Orders API Pod
    F->>DNS: Resolve orders-api.commerce.svc.cluster.local
    DNS-->>F: ClusterIP (e.g., 10.96.20.40)
    F->>VIP: TCP 10.96.20.40:8080
    VIP->>A: Forward/translate to 10.244.1.17:8080
    A-->>F: Application response
```

Conceptual diagram. `Service dataplane` is not necessarily a standalone Pod or process; it may run in netfilter/iptables, nftables, IPVS, or eBPF depending on cluster, version, and CNI.

### 9.2. NetworkPolicy Selects Pods, Not Service Objects

Example egress rule:

```yaml
egress:
  - to:
      - podSelector:
          matchLabels:
            app: orders-api
    ports:
      - protocol: TCP
        port: 8080
```

It selects **target Pods** by labels, not a `Service` by name. When `frontend` connects to a Service VIP, the CNI evaluates policy according to its datapath.

If `Service port=80` and `targetPort=8080`, test **the actual call path `orders-api:80`** to confirm behavior. Never assume every CNI compares ports before/after DNAT identically, especially with `ipBlock` or gateways.

### 9.3. `ipBlock` Limitations with Pod and Service IPs

External destination example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-egress-to-approved-private-db
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.20.30.0/24
      ports:
        - protocol: TCP
          port: 5432
```

This is an **example policy**, appropriate only if `10.20.30.0/24` is strictly the approved DB range without covering unrelated targets. Never put the entire Pod CIDR in an `ipBlock` to "trust all Pods," as Pod addresses churn and implementation semantics do not equate an IP range with service identity.

For managed DBs:

- Private endpoint IPs may change during failovers or maintenance.
- DNS may return multiple A/AAAA records.
- Pod connections may traverse an egress gateway/NAT.
- Standard Kubernetes NetworkPolicy lacks domain/FQDN selectors.
- Cloud SG/NSG/firewalls and database credentials must also permit access.

Never substitute a CIDR allowlist for DB TLS server certificate validation.

### 9.4. Ingress from Cloud Load Balancers Does Not Always Carry Source Pod Identity

```text
Internet client → Cloud LB → NodePort/Ingress Controller → Frontend Pod
```

A `namespaceSelector + podSelector` policy matches when traffic originates directly from a normal ingress controller Pod. However, with host networking, NodePort/SNAT, proxy-only subnets, or managed gateways, the source observed at enforcement may be a **node IP or LB IP** rather than the expected ingress Pod.

When investigating:

1. Identify the LB/Ingress/Gateway type and path to Pod endpoints.
2. Check pre/post-NAT source addresses and CNI policy evaluation.
3. Verify traffic is allowed/blocked on **the actual datapath**.
4. Apply cloud firewalls, gateway authentication, and application authorization as added layers.
5. Avoid changing rules to `ipBlock: 0.0.0.0/0` simply to turn health checks green.

### 9.5. `hostNetwork`, Node-to-Pod, and CNI-Specific Host Policies

Traffic to/from the Pod's host node follows Kubernetes/CNI exceptions and scoping rules. Kubelet liveness/readiness probes, CNI agents, node-local DNS, and `hostNetwork` Pods may not follow identical rules to two standard Pods.

**Therefore:** namespace default deny cannot be cited as proof that node management, metadata services, or all host ingress paths are blocked. When blocking those paths is required, enforce via **host firewalls, cloud security groups, provider-supported CNI host policies, or application authentication**.

## 10. Designing Egress for DNS, Observability, and External Dependencies

Default-deny ingress can often be rolled out earlier; **default-deny egress** usually requires deeper inventory because Pods depend on many cross-namespace and external services.

### 10.1. Classifying Egress Dependencies

| Source | Destination | Likely Needs Pod Egress? | How to Manage |
|---|---|---|---|
| App Pod | Cluster DNS resolver | Usually yes | Allow UDP/TCP 53 to exact resolver |
| App Pod | Other in-cluster API | Yes | `podSelector`/`namespaceSelector`, port |
| App Pod | Managed DB | Yes | IP/private endpoint, firewall, TLS, IAM |
| App Pod | External identity provider | Yes if called directly by app | Egress proxy / FQDN policy extension, TLS |
| App Pod | External payment service | Yes per functionality | Egress gateway/proxy, auth, monitoring |
| App Pod | OpenTelemetry Collector | Yes if app pushes telemetry | Allow collector target/protocol |
| Prometheus | App Pod metrics | **Monitoring is source**, app takes ingress | Allow app ingress; handle monitoring egress separately |
| Node kubelet | Image registry | Usually node traffic | Node networking/IAM; do not assume app Pods need registry egress |
| Sidecar proxy | Mesh control plane / CA | Often yes | Allow exact sidecar/Pod egress and namespace |

### 10.2. Least-Privilege Internet Egress

Standard NetworkPolicy offers `ipBlock`, protocol/port, and Pod/namespace selectors, **not standard FQDN allowlists**. When partner APIs rotate IPs, options include:

- An authenticated egress proxy where Pods may connect only to the proxy.
- CNI FQDN policy extensions (if officially installed and operated on the cluster).
- Private Endpoints / Private Service Connect or cloud private links.
- Cloud firewall policies or egress gateways supporting verified service/URL identity.

A pattern:

```mermaid
flowchart LR
    subgraph NS["commerce — default-deny-egress"]
      A["Orders API"]
    end
    A -->|"TCP/8443 only"| P["Approved Egress Proxy"]
    P -->|"TLS/443 + destination policy"| E["Partner API"]
    A -. "DENY direct Internet" .-> E
```

Ensure **no alternate path bypasses the proxy**, including direct IPs, DNS/DoH, IPv6, host networking, service mesh gateways, or NAT routes. The proxy must enforce its own authentication/authorization when shared across workloads.

### 10.3. Metrics, Tracing, and Log Forwarding

If `orders-api` pushes OTLP/gRPC spans to a Collector in `observability`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-to-otel
  namespace: commerce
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
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: otel-collector
      ports:
        - protocol: TCP
          port: 4317
```

This illustrates **OTLP gRPC on port 4317**; not every Collector uses that port. If the Collector is also ingress-isolated, open its ingress **inside namespace `observability`**. Note that log shipping is often handled by a node DaemonSet rather than directly from application Pods.

### 10.4. Service Mesh Control Plane

Sidecar or ambient meshes may contact control planes, certificate authorities, or telemetry services for discovery, config, and trust material. If default-deny egress cuts off config/certs, applications can fail even while Pods report `Ready`.

Before rollout:

- Identify actual ports/targets for the mesh control plane and CA.
- Inspect sidecar interception rules and service ports.
- Check mesh mTLS mode (strict vs. permissive) and impact when sidecars are unready.
- Track DNS/mTLS/HTTP errors per workload.
- Never open allow-all egress to hide config issues; add the exact dependencies.

### 10.5. When Targets Cannot Be Narrowed by IP or Pod Selector

If a dependency uses rotating IPs unmanageable by standard NetworkPolicy, document the **API limitation**, adopt an appropriate enforcement mechanism such as an egress gateway/firewall or supported extension, and test bypass paths. Never claim `ipBlock: 0.0.0.0/0` plus port 443 means "only partner APIs"—it opens access to arbitrary HTTPS destinations across the network.

## 11. Safe Rollout Steps for a Production Namespace

Order of operations matters: applying a default-deny policy in an active namespace can block traffic **as soon as the CNI enforces it**, and propagation across nodes may be asynchronous. An operational change plan is mandatory.

### 11.1. Phase A — Survey and Design

1. **Scope accurately:** namespace `commerce`, owners, criticality, workload SLOs, CNI, and dependencies.
2. **Capture live traffic paths:** Service-to-Service, DNS, ingress, monitoring, logging, identity, DBs, queues, periodic jobs, and external APIs.
3. **Build allow/deny matrix:** who calls whom, protocol/port, source Pod/namespace labels, target identity, and policy owners.
4. **Classify special paths:** `hostNetwork`, NodePort, cloud LBs, node-local DNS, service meshes, managed service private endpoints.
5. **Audit permissions:** who can edit NetworkPolicies, Pod/Namespace labels, CI/CD pipelines, or cloud networking?
6. **Measure baseline:** 5xx rates, latency, DNS failures, target health, flow logs, and in-flight connections prior to changes.

### 11.2. Phase B — Prepare Allow Rules

Commit minimal allow rules in versioned manifests/GitOps; review:

- Pod/namespace selectors match **live resources**.
- Both source and destination policy directions.
- Service `port`/`targetPort` and CNI NAT semantics.
- DNS egress to the actual resolver.
- Ingress controller/observability egress policies in **source namespaces** if also isolated.
- External dependencies and rare events like monthly jobs or secret renewals.

**Never rely on a single ordinary day's traffic as proof of all dependencies.** Weekend jobs, certificate rotations, backups, and disaster failovers may use different paths.

### 11.3. Phase C — Canary

Test isolation on a controlled group of labeled Pods or a **canary namespace** mirroring production. A default-deny policy targeting only `app=orders-api` during canary **is not yet namespace-wide default deny**, but helps validate behavior before applying `podSelector: {}`.

Once canary passes:

1. Apply and verify allow policies.
2. Enable single-direction default deny (typically ingress) per risk plan.
3. Verify user-facing requests and deny tests.
4. Enable egress default deny once DNS and external dependencies are verified.
5. Monitor rollout across all nodes/CNI agents simultaneously, not just Pod `Ready` status.

### 11.4. Phase D — Expand and Monitor

```mermaid
flowchart TD
    A["Inventory & flow matrix"] --> B["Reviewed allow policies"]
    B --> C["Canary policy + positive/negative tests"]
    C --> D{"CNI enforcement, SLO, dependencies OK?"}
    D -- No --> E["Controlled canary rollback / fix policy"]
    D -- Yes --> F["Namespace-wide ingress deny"]
    F --> G{"Required access & deny tests OK?"}
    G -- No --> E
    G -- Yes --> H["Namespace-wide egress deny"]
    H --> I{"DNS, metrics, external APIs, SLO OK?"}
    I -- No --> E
    I -- Yes --> J["Audit, monitor, close exceptions, handoff"]
```

**Rollout order may differ if an environment faces high egress/exfiltration risk**; base sequence on your threat model and downtime tolerance rather than a rigid order.

### 11.5. Rollbacks Must Be Practically Executable

Do not treat `kubectl delete networkpolicy default-deny-all` as your only safe fallback:

- It can reopen all unapproved flows, including lateral movement.
- Other NetworkPolicies may still select Pods and keep one direction isolated.
- Policy propagation can lag while existing connections hold mixed states.
- Adding or adjusting a targeted allow rule is often faster and safer than stripping the baseline.

Runbooks should define **owners, scope, approvals, rollback steps, out-of-band admin paths, and abort criteria**. If availability demands temporarily loosening a rule, set an expiration, log the change, and schedule a review so temporary exceptions never turn into permanent allow-all.

### 11.6. Observability Requirements During Rollout

At every phase, monitor at least:

| Signal | Meaning |
|---|---|
| `NetworkPolicy`/CNI applied state | Whether the datapath has enforced the policy |
| DNS query success/latency | Whether resolver traffic still succeeds |
| Pod readiness, EndpointSlice endpoints | Whether Services have ready backends |
| HTTP/gRPC success/latency | End-user and application experience |
| CNI denied flows | Which rule dropped traffic and between which source/dest |
| mTLS/identity errors | Whether TLS failed vs. network was blocked |
| Telemetry ingestion | Whether metrics/traces/logs dropped after tightening egress |
| Node/CNI agent health | Whether policy enforcement is uniform across nodes |

Exact metric names vary by CNI, ingress, cloud, and monitoring stack. Never assume one log source captures every field.

## 12. Governing Policy Control: RBAC, Admission, and Label Governance

NetworkPolicy depends on Pod/namespace labels. Consequently, permission to alter labels or policies is **permission to alter network boundaries**.

### 12.1. Sensitive Operations

- `create`, `update`, `patch`, `delete` on NetworkPolicies in a namespace.
- Altering labels on Pods, Deployments, or namespaces.
- Creating Pods carrying labels mimicking an allowlisted workload.
- Creating Pods with `hostNetwork`, `hostPort`, `privileged`, or mounting host networking credentials.
- Creating `NodePort`/`LoadBalancer` Services or editing ingress annotations.
- Modifying CNI-specific cluster-wide policies and gateway routes.
- Modifying cloud firewalls, transit routes, or IAM permissions.

If an untrusted team can edit NetworkPolicies and add allow-all themselves, **default deny is no longer a trustworthy security boundary for that team**. Separate permissions by sensitivity and enforce reviews/admission.

### 12.2. GitOps Policy Governance and Least Privilege

A common practice:

1. Define policies in Git/IaC with owners and business justifications.
2. Run CI checks for YAML schema, selectors, namespace scope, broad rules, and risky fields.
3. Require approvals from workload owners and security/platform teams as appropriate.
4. Restrict CI/CD identities to apply only within authorized namespaces and resources.
5. Audit events by namespace/policy/version and alert on out-of-band drift outside GitOps.
6. Test periodically to catch CNI/cluster upgrades changing enforcement behavior.

### 12.3. Sample Policy-as-Code Criteria

```text
FAIL if:
  - Production namespace lacks baseline ingress/egress isolation
  - Unapproved ingress rule "- {}" is present
  - Egress allow targets 0.0.0.0/0 or ::/0 without an explicit exception
  - Source namespace/labels lack an owner
  - Policy selector unexpectedly opens multiple namespaces
  - New Deployment alters security-critical labels without a policy update
  - CNI does not support a feature the policy relies upon

WARN/REVIEW if:
  - Entire namespace gets DNS egress without DNS egress governance
  - Whole port range allowed instead of a single service port
  - Policy relies on FQDN/L7 extensions lacking the corresponding CRD/controller
```

This is **illustrative validation logic**, not ready-to-run Gatekeeper/Kyverno/OPA files. Tailor rules to your actual policy engine, cluster version, and review workflow, avoiding overly brittle validation that blocks legitimate emergency remediation.

### 12.4. Namespace Default Deny Alone Does Not Isolate Independent Tenants

If different tenants share permission to manage Pods, labels, and policies within a single namespace, they can weaken segmentation. Even separate namespaces in one cluster do not guarantee isolation if shared node privileges, CNI host bypasses, or broad `cluster-admin` roles exist.

For threat models involving mutually untrusted tenants, consider:

- Separate namespaces with strict RBAC, admission, and Pod Security Standards.
- Restricting cross-namespace access and service accounts.
- Node pool isolation, runtime sandboxing, or separate clusters when stronger guarantees are required.
- Controlling who can create `hostNetwork`, `hostPID`, privileged Pods, NodePort/LBs, and policy CRDs.
- Maintaining TLS/mTLS, secrets management, and per-user/per-service authorization.

## 13. Diagnosing Issues After Applying Default Deny: DNS, Route, or Policy?

When an app reports "cannot reach service," do not immediately delete `default-deny-all`. First identify **which component observed the failure and at which layer traffic failed**.

### 13.1. Root-Cause Flowchart

```mermaid
flowchart TD
    A["Request from Pod A to service B fails"] --> B{"Is Pod B ready and Service has endpoints?"}
    B -- No --> C["Pod state, app listener, Service selector, EndpointSlice"]
    B -- Yes --> D{"Does DNS resolve service name accurately?"}
    D -- No --> E["resolv.conf, CoreDNS/NodeLocal DNS, egress DNS policy"]
    D -- Yes --> F{"Does source have route/CNI datapath to target?"}
    F -- No --> G["Node routes, overlay, network attachment, cloud firewall"]
    F -- Yes --> H{"Does CNI policy verdict allow both directions?"}
    H -- No --> I["Default deny, selectors, ingress/egress allow, ports"]
    H -- Yes --> J{"Does TCP/TLS handshake succeed to right peer?"}
    J -- No --> K["Listener, Service NAT, CA/SNI/mTLS, conntrack"]
    J -- Yes --> L{"Are application auth and response valid?"}
    L -- No --> M["HTTP status, token/role, DB permissions, app logs"]
    L -- Yes --> N["Check latency, retries, intermittent failures, and user SLO"]
```

This is an investigation sequence, not an automated classifier. For instance, a successful DNS lookup might hit a stale cache; a CNI `allow` verdict does not prove the app listener received the packet; HTTP `403` may be **authorization working properly**.

### 13.2. Read Kubernetes State by Namespace

```bash
# Read-only commands, run with authorized kubeconfig/context in lab/staging.
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get pods -n commerce --show-labels -o wide
kubectl get svc -n commerce
kubectl get endpointslices -n commerce
kubectl get networkpolicies -n commerce
kubectl describe networkpolicy default-deny-all -n commerce

# Inspect target Pod labels and service/endpoints details.
kubectl describe service orders-api -n commerce
kubectl get events -n commerce --sort-by=.lastTimestamp
```

`kubectl get namespaces` lists namespace labels that may be sensitive; use only within authorized scope. `EndpointSlice` can list multiple endpoints and serving/ready conditions; verify the **actual owning Service** rather than guessing from Pod names.

`kubectl describe networkpolicy` shows what the API accepted, **not proof of CNI enforcement**.

### 13.3. Test Service DNS from the Exact Source Pod

```bash
# Placeholder examples; substitute real Pod names and check tool availability.
kubectl exec -n commerce <frontend-pod> -- \
  cat /etc/resolv.conf

kubectl exec -n commerce <frontend-pod> -- \
  nslookup orders-api.commerce.svc.cluster.local
```

If a minimal container lacks `nslookup`, **do not install tools inside production containers**. You may use an ephemeral debug container or an authorized diagnostic Pod, keeping in mind NetworkPolicy matches Pod/namespace labels. A debug Pod with different labels/identity than `frontend` **does not accurately reproduce `frontend`'s permissions**.

Distinguish:

- **DNS timeout:** resolver unreachable, DNS process/network issue, or policy drop.
- **NXDOMAIN:** resolver replied that the name does not exist in the queried zone/namespace.
- **DNS returns the right ClusterIP, yet API times out:** shift focus to routes, CNI, NetworkPolicy, and Service datapath.
- **DNS returns Pod IPs via Headless Service:** load-balancing and readiness behaviors differ from standard ClusterIP.

### 13.4. Compare Direct Pod IP vs. Service VIP

When permitted to test from the right source:

```bash
# Direct Pod IP and Service DNS must use real lab hosts/ports.
kubectl exec -n commerce <frontend-pod> -- \
  sh -c 'nc -vz -w 3 10.244.1.17 8080'

kubectl exec -n commerce <frontend-pod> -- \
  sh -c 'wget -S -O - -T 5 http://orders-api.commerce.svc.cluster.local:8080/ready'
```

Outcomes:

- **Pod IP works, Service VIP fails:** check Service selector, EndpointSlices, Service `port`/`targetPort`, DNS, kube-proxy/eBPF datapath, and NAT timing in policy.
- **Both fail:** review ingress/egress policies, listeners, network routes, and CNI verdicts.
- **TCP succeeds, HTTP 401/403:** likely authentication/authorization, not a NetworkPolicy deny.
- **HTTP 503:** backend/service readiness or app unavailability, not necessarily NetworkPolicy.

`nc`/`wget` commands are illustrative; utilities and flags vary by image. Avoid broad scans and test only authorized lab endpoints.

### 13.5. Observe from CNI and Nodes

Depending on CNI capabilities, look for:

- Policy ID, source/destination Pod UIDs, and namespaces.
- Ingress/egress direction and `allow`/`drop` policy verdict.
- Actual source/destination IPs and protocols/ports **pre/post-NAT** if emitted.
- Node/CNI agent health, policy sync lag, and datapath error counters.
- Connection tracking state, packet drops, and DNS query latency.
- Pre-existing connections opened before the new policy took effect.

Some CNIs use eBPF instead of or alongside iptables, so **checking `iptables -L` alone is insufficient**. Exact tools and vendor logs depend on the deployed CNI. If telemetry carries only packet metadata, never fabricate uncollected user identities or HTTP request IDs.

### 13.6. Troubleshooting Failures After NetworkPolicy Changes

| Symptom | First Question to Ask | What to Avoid |
|---|---|---|
| All Pods lose DNS | Egress to which resolver, over which IP/port? | Opening UDP/53 to the whole Internet |
| Frontend calls to `orders` time out | Are both `orders` ingress and `frontend` egress allowed? | Fixing only one side and stopping |
| Prometheus fails to scrape | Does Prometheus have egress and `orders` have ingress? | Deleting namespace default deny |
| API Pod is Ready yet clients get 502 | Is ingress controller → Pod allowed and endpoints right? | Treating readiness as proof of network reachability |
| New Pods time out after rollout | Did labels or Service selectors change? | Opening allow-all to keep deploys moving |
| One node works, another drops | Do CNI agents, policy sync, routes, or NAT differ? | Restarting the entire cluster without evidence |
| Database TCP connects yet queries fail | How are DB auth, TLS, and roles configured? | Weakening IAM/database permissions to "fix networking" |
| Policy exists yet unauthorized traffic passes | Does CNI enforce it, or does another broad allow exist? | Reading only the `default-deny-all` YAML |
| Newly applied policy leaves old stream alive | Conntrack/session lifetime or update semantics? | Assuming policy is broken from one old flow |
| NodePort remains reachable | Host/node/CNI scope and cloud firewall? | Treating Pod default deny as NodePort security |

## 14. Observing Default Deny: Measure Accurately Instead of Just Counting Drops

A namespace showing 1,000 denied flows per minute **does not automatically mean it is secure or under attack**. It could be a misconfigured app retrying endlessly, or a synthetic monitor testing DENY paths.

### 14.1. Signals You Need

| Telemetry | Question It Answers | Limitations |
|---|---|---|
| Policy inventory/versions | Does baseline deny still exist and select the right Pods? | YAML does not prove datapath enforcement |
| CNI flow verdicts | Which flows are dropped/forwarded by policy? | Fields vary by CNI; may be sampled/aggregated |
| DNS success/latency | Can Pods resolve Services? | DNS caches / NodeLocal may mask paths |
| Service endpoints/readiness | Are backends available to route to? | Ready does not equal fully healthy app |
| HTTP/gRPC 4xx/5xx | Are user-facing requests failing? | A valid 403 is not a network failure |
| TLS/mTLS handshakes | Are peer certs/identities being rejected? | Cannot be inferred directly from TCP success |
| Pod/namespace label changes | Did rule matching shift? | Logged only when auditing/retention are enabled |
| CNI agent/node metrics | Are there policy sync errors or capacity issues? | Vendor-specific metrics |
| External egress logs | Are workloads reaching the Internet out of policy? | NAT can obscure Pod identity |
| Config/audit logs | Who modified NetworkPolicies, labels, or exposure? | Requires IAM/RBAC and log protection |

### 14.2. Illustrative Logical Log

```json
{
  "timestamp": "2026-11-28T08:30:00Z",
  "source_namespace": "commerce",
  "source_pod_uid": "frontend-pod-uid-example",
  "destination_namespace": "commerce",
  "destination_pod_uid": "database-pod-uid-example",
  "protocol": "TCP",
  "destination_port": 5432,
  "direction": "EGRESS",
  "verdict": "DROPPED",
  "policy_label": "default-deny-all",
  "cluster": "staging-example"
}
```

**This is a synthetic illustrative schema**; do not assume every CNI provides `policy_label` or knows destination Pod UIDs after NAT. In particular, never assume `default-deny-all` "actively rejected" a flow if an implementation does not attribute unmatched drops; default deny is often the absence of a matching allow rule across policies, not an explicit deny rule.

### 14.3. Pod IP Reuse Requires Time-Correlated Attribution

```text
08:00  Pod frontend-a UID=X IP=10.244.1.10
08:30  Pod frontend-a deleted
08:31  Pod batch-job-b UID=Y IP=10.244.1.10
```

If a flow log at `08:05` shows `10.244.1.10`, you cannot look up the current Pod snapshot and blame `batch-job-b`. Historical records of **Pod UID, node, IP allocation, and timestamps** are required.

### 14.4. Meaningful Alerts

- Production namespace missing required baseline ingress/egress deny.
- An `allow-all` or unusually broad `namespaceSelector` added.
- CNI agent/endpoint policy synchronization failing on a set of nodes.
- Spikes in denied flows coinciding with HTTP 5xx or DNS failures post-deploy.
- `frontend` repeatedly probing DB, metadata, or management ports outside the allow matrix.
- Telemetry drop-off after tightening egress or modifying logging pipelines.
- Namespace/Pod labels modified by a principal outside the owner group.
- A new public NodePort/LoadBalancer Service created out of process.

**Missing-log alerts** matter too: disabled flow-log pipelines or CNI telemetry can leave dashboards blank without proving traffic stopped.

## 15. Threat Model: How Much Does Default Deny Reduce Lateral Movement?

Suppose an attacker exploits a vulnerability in `frontend` and executes code with application process privileges.

### 15.1. Without Default Deny

A network namespace with routes to other Pod IPs becomes a launchpad to attempt:

- TCP connections to DBs, queues, caches, or internal admin endpoints.
- Calls to APIs never meant for `frontend`.
- Access to metadata services to steal credentials per configuration.
- Exfiltration to external endpoints via NAT/egress.
- Communication with workloads in other namespaces if routes and policies allow.

These attempts **do not guarantee the attacker succeeds**, as IAM, TLS, and app authorization may still block them—but they broaden the exposed attack surface.

### 15.2. With Proper Bidirectional Default Deny

```mermaid
flowchart TD
    A["Compromised frontend Pod"] --> B{"CNI enforcing default-deny?"}
    B -- No --> C["Risk of many reachable destinations"]
    B -- Yes --> D["Only explicitly allowed network flows"]
    D --> E["Orders API TCP/8080"]
    D -. "DENY" .-> F["Database TCP/5432"]
    D -. "DENY" .-> G["Unknown internal services"]
    E --> H{"Orders API AuthN/AuthZ valid?"}
    H -- Yes --> I["Limits unauthorized actions"]
    H -- No --> J["Attacker can abuse permitted API"]
```

Default deny **reduces reachability**, not risk within permitted flows. `frontend → orders` is a legitimate network path; if Orders lacks authorization or is vulnerable to injection, an attacker still has an attack vector.

### 15.3. Other Paths Requiring Review

| Path | Why Default Deny May Be Insufficient | Layers to Add |
|---|---|---|
| Calling permitted `Orders` API | Policy does not inspect HTTP method/path/tokens | App authorization, rate limiting, input validation |
| Same-Pod sidecar calling localhost app | Shared network namespace | Local auth and splitting Pods when needed |
| Leaked Kubernetes ServiceAccount token | NetworkPolicy does not revoke tokens | RBAC, workload identity, token lifecycle |
| `hostNetwork`/privileged container | Host-level paths and scope differ | Pod Security, host firewalls, admission |
| Modifying NetworkPolicy/labels | Overly broad control-plane permissions | RBAC/GitOps/admission/audit |
| Cloud metadata / managed APIs | Node-specific routes/IAM/service paths | Metadata restrictions, IAM, egress controls |
| Direct NodePort / public LB | Entry path distinct from Pod-to-Pod | Gateway/host/cloud firewalls, app auth |
| DNS tunneling via approved resolver | DNS egress remains an allowed channel | DNS security, resolver policies, detection |
| Calling remote service over allowed port 443 | IP/port does not verify intended service | TLS validation, proxy/FQDN policy, IAM |

### 15.4. When to Separate Namespaces or Clusters

Namespace default deny **does not isolate containers in the same Pod**, nor is it an adequate boundary between tenants permitted to edit policies or deploy privileged workloads.

When a threat model involves **mutually untrusted tenants**:

- Use namespaces with strictly separated RBAC, admission, and policy governance.
- Restrict cross-namespace access and service accounts.
- Consider node isolation, runtime sandboxes, or separate clusters for stronger assurances.
- Lock down creation of `hostNetwork`, `hostPID`, privileged Pods, NodePort/LBs, and policy CRDs.
- Keep enforcing TLS/mTLS, secrets management, and per-user/per-service authorization.

## 16. Twelve Common Pitfalls When Deploying Default Deny

### Scenario A — API Breaks Immediately After Enabling Deny Egress

**Symptom:** Frontend returns 502; `nslookup` from app Pods times out.

**Likely cause:** missing DNS allow, or the rule matches CoreDNS Pods while apps use NodeLocal DNSCache.

**Remediation:** inspect `/etc/resolv.conf`, resolver path, CNI verdicts, and labels; add the exact egress DNS rule. Never open UDP/53 to the whole Internet.

### Scenario B — Frontend Cannot Call Orders Even Though Orders Ingress Allows It

**Symptom:** `orders-from-frontend` exists, yet connections still time out.

**Likely cause:** `frontend` is egress-isolated and lacks `frontend-to-orders`, or Service/target ports differ from the example.

**Remediation:** check source egress, destination ingress, Service/EndpointSlice, and packet verdicts; add the missing rule.

### Scenario C — Database Remains Reachable from an Untrusted Pod

**Symptom:** default deny exists, yet an unknown Pod connects to the DB.

**Likely cause:** CNI does not enforce, policy does not select DB Pods, another policy grants broad ingress allow, or traffic bypasses via host/external paths.

**Remediation:** inspect the union of all policies selecting the DB, CNI enforcement, source identity, and packet paths; **never assume** the last policy in a list denies traffic.

### Scenario D — A New Policy Accidentally Opens All Ingress

**Symptom:** a team adds `ingress: - {}` to fix a timeout; previously failing negative tests now succeed.

**Root cause:** an empty ingress peer rule represents allow-any for selected Pods. Default deny still exists, yet **another allow combined additively**.

**Remediation:** revert the overly broad policy, add tightly scoped sources/ports, and lint automatically for allow-any rules.

### Scenario E — Prometheus Loses Metrics While API Stays Healthy

**Symptom:** user requests succeed, while monitoring scrapes time out.

**Likely cause:** missing ingress allow from Prometheus, or Prometheus is egress-denied in namespace `observability`.

**Remediation:** verify actual source Pod labels/IPs, metrics port, and policies on both ends; never disable monitoring to hide errors.

### Scenario F — Rolling Update Spawns New Pods Missing Rules

**Symptom:** old Pods work, new `app=orders-v2` Pods receive no traffic post-deploy.

**Likely cause:** Pod, Service, and NetworkPolicy selectors diverged.

**Remediation:** audit labels and update Service + policies + Deployment together. Keep namespace-wide deny so new Pods fail closed.

### Scenario G — Direct Pod IP Works, Service DNS Fails

**Symptom:** TCP to `10.244.1.17:8080` succeeds; `orders-api.commerce.svc...:80` fails.

**Likely cause:** DNS, Service selector, EndpointSlice, port mapping, or CNI Service NAT policy timing differs.

**Remediation:** test layer by layer; never conclude NetworkPolicy is broken solely because Service VIP fails.

### Scenario H — One Zone/Node Denies While Another Allows

**Symptom:** identical source labels, destination, and port behave differently across nodes.

**Likely cause:** broken CNI agent, unsynced policy state, differing cloud firewalls/routing/overlays, or stale eBPF maps.

**Remediation:** compare logs and policy versions per node, network paths, Pod UIDs, and CNI health; avoid restarting the cluster without evidence.

### Scenario I — Cloud LB Requests Fail Despite Passing In-Cluster Pod Tests

**Symptom:** internal Pods reach `frontend`, yet public ingress returns 502/503.

**Likely cause:** LB/ingress source differs from the assumed Pod selector, health probes are blocked, or target selection/TLS differs.

**Remediation:** trace client → LB → ingress → Pod, check cloud/LB/firewall/CNI logs, and open ingress to the real controller source with minimal scope.

### Scenario J — NetworkPolicy Does Not Cut Off a Pre-Existing Connection

**Symptom:** an existing TCP stream keeps exchanging data after applying policy, while new connections are blocked.

**Likely cause:** conntrack/session state or CNI policy-update semantics for established flows.

**Remediation:** distinguish **new connections** from **existing sessions** and check plugin docs/logs; never declare a policy broken from one lingering session or flush production conntrack blindly.

### Scenario K — Host-Networked Container Still Reaches Denied Target

**Symptom:** standard Pods are blocked, while a `hostNetwork: true` DaemonSet connects cleanly.

**Likely cause:** host networking falls outside standard Pod enforcement assumptions or has host-level allows.

**Remediation:** inspect node firewalls, CNI host policies, Pod Security/RBAC, and DaemonSet privileges; never rely on namespace default deny as the sole control for host traffic.

### Scenario L — Container Needs HTTPS to an External Identity Provider

**Symptom:** user logins/API requests fail after egress deny even while DNS works.

**Likely cause:** the app needs to call the IdP over TCP/443, whereas NetworkPolicy allows only Pod-to-Pod and DNS.

**Remediation:** verify the IdP domain, service identity, and egress path; use a proxy or supported CNI FQDN extension with TLS hostname verification and tight allowlists. Never open TCP/443 to the entire Internet if only one IdP is needed.

## 17. Hands-On Lab: Locking Down a Namespace While Keeping Valid Flows Alive

The goal of this lab is not simply making a Pod time out. The goal is to **prove the CNI enforces default deny for exact sources/destinations while authorized flows keep working**.

### 17.1. Prerequisites

- An authorized **lab/staging Kubernetes cluster** supporting NetworkPolicy and policy verdict telemetry if available.
- Permissions to create namespaces, Pods, Services, and NetworkPolicies **within lab scope**.
- Three mock Pods/containers with reliable TCP listeners and a test client Pod—never real DBs or payment systems.
- Confirmed DNS resolver (CoreDNS or NodeLocal) per cluster.
- No real secrets; test endpoints must contain zero customer data.
- Never scan out-of-scope IPs; test only approved destinations and ports.

Confirm your cluster context before creating resources. **Commands in this lesson are guidance only; none have been run on your cluster.**

### 17.2. Topology

```text
Namespace: commerce-lab

  Pod web-client     labels: app=frontend     TCP client
  Pod orders-server  labels: app=orders-api   listens TCP/8080
  Pod db-mock        labels: app=database     listens TCP/5432
  Pod rogue-client   labels: app=untrusted    TCP client

  Service orders-api:
    port=8080, targetPort=8080, selector app=orders-api

Expected:
  Frontend    → Orders TCP/8080   ALLOW
  Orders      → DB TCP/5432       ALLOW
  Frontend    → DB TCP/5432       DENY
  Untrusted   → Orders TCP/8080   DENY
  Untrusted   → DB TCP/5432       DENY
```

Using test containers running simple HTTP servers on `8080` and `5432` acts as a **TCP mock listener**, not a real database. The lab verifies connection/packet reachability without SQL queries or production credentials.

### 17.3. Create the Test Namespace

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-lab
  labels:
    purpose: networkpolicy-training
```

In an authorized lab:

```bash
# Illustrative steps; review and create files in your own lab.
kubectl config current-context
kubectl apply --dry-run=server -f commerce-lab-namespace.yaml
kubectl apply -f commerce-lab-namespace.yaml
```

**Note:** filenames like `commerce-lab-namespace.yaml` and `commerce-lab-policies.yaml` are names learners create in their lab, **not files shipped by this lesson**. Run `apply` only after confirming authorization and cluster context.

### 17.4. Policy Bundle Isolating and Granting Minimal Access

The example below can be saved as **a multi-document YAML file** for the lab. It does not create the mock Pods/Services; provision them first per topology.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: commerce-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-orders
  namespace: commerce-lab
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
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-ingress-frontend
  namespace: commerce-lab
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
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-db
  namespace: commerce-lab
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
              app: database
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-ingress-orders
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: database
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

**Limitation:** this bundle intentionally omits DNS egress to isolate **direct Pod IP** testing of source/destination NetworkPolicy. Before testing Service DNS names, add a DNS allow rule matching your lab's real resolver as shown in Section 6. **Never copy this bundle into a production namespace**, as it will block critical dependencies.

### 17.5. Check Manifest State Before Testing

```bash
kubectl get pods -n commerce-lab --show-labels -o wide
kubectl get services -n commerce-lab
kubectl get endpointslices -n commerce-lab
kubectl get networkpolicies -n commerce-lab
kubectl describe networkpolicy default-deny-all -n commerce-lab
```

Verify Pods and Services match expected labels. Confirm mock listeners are **serving on the Pod IP**, not just `127.0.0.1`. Without running Pods/endpoints, a negative-test timeout **cannot prove policy denial**.

### 17.6. Test Connectivity from the Exact Source Pod

```bash
# Replace placeholders with real Pod names/IPs in your lab.
# Commands require nc/wget inside images; never install tools in production.

# Expect ALLOW.
kubectl exec -n commerce-lab <frontend-pod> -- \
  nc -vz -w 3 <orders-pod-ip> 8080

# Expect DENY.
kubectl exec -n commerce-lab <frontend-pod> -- \
  nc -vz -w 3 <database-pod-ip> 5432

# Expect ALLOW.
kubectl exec -n commerce-lab <orders-pod> -- \
  nc -vz -w 3 <database-pod-ip> 5432

# Expect DENY.
kubectl exec -n commerce-lab <untrusted-pod> -- \
  nc -vz -w 3 <orders-pod-ip> 8080
```

**Interpreting results accurately:** an `nc` exit error or timeout may result from network policy, no listener, missing routes, Pod termination, or unsupported flags. Concluding PASS for DENY requires a **positive control** (same listening target reachable from an authorized source), Pod UIDs, and policy/CNI verdicts where available.

Never test from a debug Pod with different labels and claim it represents `frontend`; NetworkPolicy grants permissions **per source labels and namespace**.

### 17.7. Minimum Test Matrix

| ID | Test | Expected Outcome | Evidence |
|---|---|---|---|
| **DD-01** | Frontend → Orders direct Pod IP TCP/8080 | ALLOW | Client connect, server log |
| **DD-02** | Orders → DB mock TCP/5432 | ALLOW | Client connect, server log |
| **DD-03** | Frontend → DB mock TCP/5432 | DENY | CNI verdict / negative test + positive control |
| **DD-04** | Untrusted → Orders TCP/8080 | DENY | Policy selection and CNI verdict |
| **DD-05** | Untrusted → DB TCP/5432 | DENY | Policy selection, connection failure |
| **DD-06** | Orders → unrelated mock Pod | DENY | Egress isolation evidence |
| **DD-07** | Frontend → DNS before adding allow | DENY or timeout on verified path | DNS/CNI logs |
| **DD-08** | Frontend → DNS after allowing right resolver | ALLOW | Valid Service name resolution |
| **DD-09** | Frontend → Orders Service DNS/VIP | ALLOW if Service/port/CNI match | DNS + EndpointSlice + request |
| **DD-10** | Nonexistent Service name | Does not resolve or returns expected DNS reply | Distinguish NXDOMAIN from policy drop |
| **DD-11** | Pod source in another namespace | DENY unless allowed | Namespace/Pod selector test |
| **DD-12** | Allow monitoring collector with right identity | ALLOW metrics port | Metrics scrape + policy |
| **DD-13** | Monitoring Pod not matching selector | DENY | Negative test and CNI verdict |
| **DD-14** | Introduce broad allow in controlled lab | Permission expansion detected | Policy diff / negative regression |
| **DD-15** | Alter Orders Pod label in lab | Does not bypass baseline; missing allow detected | Selector/EndpointSlice/logs |
| **DD-16** | Add new Pod without app label | Still covered by namespace-wide deny | Pod selection / negative test |
| **DD-17** | NodePort/host path in lab if present | No out-of-policy opening | Cloud/host policy verification |
| **DD-18** | Connection opened before policy change | Observed per CNI semantics | New vs. established flow |
| **DD-19** | Simulated CNI agent/policy sync outage | Enforcement gap detected | CNI state and positive/negative results |
| **DD-20** | NetworkPolicy accepted by API, unenforced by CNI in test env | **Must NOT mark PASS** | Traffic test proving gap |

**DD-14 and DD-17–DD-20** run only in dedicated labs with approved fault injection; never break policies or CNIs on user-serving clusters. If unsupported in an environment, record **NOT RUN / INCONCLUSIVE**.

### 17.8. Sample Test Record

```text
Test ID: DD-03
Goal: frontend must not reach database directly
Environment: isolated staging namespace commerce-lab

Source:
  namespace: commerce-lab
  Pod UID: <actual-source-pod-uid>
  labels: app=frontend

Destination:
  namespace: commerce-lab
  Pod UID: <actual-destination-pod-uid>
  labels: app=database
  TCP port: 5432

Policies:
  default-deny-all
  frontend-egress-orders
  db-ingress-orders

Expected:
  Frontend → DB: DENY
  Orders → DB: ALLOW (positive control)

Evidence:
  [ ] Source and destination listener present
  [ ] CNI enforcement status
  [ ] Actual policy selectors & versions
  [ ] Connection attempt result
  [ ] Flow/drop verdict and timestamps, if supported
  [ ] No direct host/Service alternate path bypass

Result: PASS / FAIL / INCONCLUSIVE
Reviewer: ...
Cleanup: only authorized lab resources
```

### 17.9. Cleanup

After the lab, confirm the namespace and test resources belong solely to the test team and are not shared with other workloads. Delete **only lab-created resources with confirmed ownership**; never delete a production namespace based on guessing its name.

During cleanup, verify:

- No test `NodePort`/LoadBalancer or public host ports remain.
- No test credentials, permissive policies, or privileged Pods remain.
- Required flow logs and security audit records are retained per policy.
- Test alerts or tickets are marked closed.

## 18. Runbook When Default-Deny Rollout Causes Disruption

### 18.1. Detect and Assess Severity

An incident may start with a sharp spike in API error rates right after a policy apply. Runbook:

1. Identify namespace, change timestamp, policy version, deployer, and affected Pods/nodes.
2. Check user-facing SLIs: 5xx rates, latency, checkout/login, gRPC errors, and synthetic checks.
3. Isolate **DNS**, **Service endpoints**, **CNI enforcement**, **ingress/egress policies**, **TLS**, and **application authorization**.
4. Inspect CNI flow verdicts by source/destination Pod UID and namespace against the allow matrix.
5. Check CNI agent health, policy synchronization, and whether labels changed concurrently.
6. Evaluate the lowest-impact rollback or allow-rule correction.
7. Execute only authorized, approved remediations with logging.
8. Watch recovery of user-facing metrics, telemetry pipelines, and negative tests.

### 18.2. Responses That Increase Risk

**Do not default to:**

- Deleting all NetworkPolicies just to bring back HTTP 200.
- Adding unrestricted `ingress: - {}` or `egress: - {}`.
- Allowing egress to `0.0.0.0/0` or `::/0` on all ports.
- Disabling CNI policy enforcement across production to troubleshoot.
- Spinning up `hostNetwork`/privileged Pods as unaudited workarounds.
- Disabling mTLS/TLS certificate verification to silence unknown errors.
- Restarting the whole cluster when only one label or port selector is wrong.
- Terminating nodes or namespaces before capturing needed IR evidence.

Emergency exceptions may occasionally be necessary, but require **scope, justification, TTL, approver, logging, and a reversion plan**.

### 18.3. Scenario A — Rolling Back a Misconfigured Broad Allow Policy

If a rule accidentally opens all ingress and permits unauthorized traffic, prioritize reverting/fixing the **broad allow rule** via GitOps/change control, confirm CNI enforcement, and re-run negative tests. Never assume a still-present `default-deny-all` will override a flow allowed by another policy.

### 18.4. Scenario B — Restoring Blocked DNS

If DNS is blocked while workloads remain healthy:

1. Verify source Pod `resolv.conf` and resolver path.
2. Use CNI/DNS logs to confirm which destination IP/port is being dropped.
3. Add an egress allow matching the exact resolver identity/IP per cluster topology.
4. Check both UDP and TCP as needed, plus NodeLocal DNS if used.
5. Re-run positive DNS tests and app requests while preserving default deny for other flows.

### 18.5. Scenario C — Potential Security Breach from a Compromised Pod

Default deny aids containment, yet if an attacker already holds a service account token or host privileges, you must:

- Isolate the affected Pod/workload narrowly while preserving logs/forensics where feasible.
- Audit Kubernetes RBAC, cloud IAM, secret exposure, and permissions to alter policies/labels.
- Revoke at-risk credentials/certificates and patch the application/runtime.
- Assess **already-allowed flows** abused by the attacker (e.g., `frontend → orders`).
- Use workload identity, app logs, and CNI telemetry to determine real data access.
- Rebuild from trusted sources and run negative/positive verification post-recovery.

Merely marking a Pod `NotReady` or adding a NetworkPolicy **does not invalidate a stolen token** or guarantee no alternate paths exist.

### 18.6. Closing the Incident

Post-recovery, record:

```text
Incident:
Namespace:
Changed policies / versions:
Source and target Pod UIDs:
Impact on user-facing SLI:
First failed network layer:
Root cause (policy, DNS, CNI, TLS, app, route):
Corrective change:
Negative tests result:
Positive tests result:
Remaining security exceptions / expiration:
Owner / review / prevention:
```

A report stating "restarted Pod and error went away" is insufficient when the root cause was **label drift, selector OR/AND errors, missing DNS allow, or unenforced CNI policies**.

## 19. Misconceptions to Avoid

| Inaccurate Statement | Accurate Understanding |
|---|---|
| "Creating a new namespace enables default deny." | New namespaces do not isolate Pod traffic via NetworkPolicy automatically; policies and enforcement are required. |
| "A NetworkPolicy inside a namespace blocks the whole namespace." | `spec.podSelector` and `policyTypes` determine which Pods and directions are isolated. |
| "`podSelector: {}` selects the entire cluster." | Under `spec.podSelector`, it selects all Pods **in the policy's namespace**. |
| "Denying ingress also stops Pods from reaching the Internet." | Ingress and egress are evaluated independently. |
| "Denying egress also blocks all inbound callers." | Only egress of selected Pods is isolated; ingress requires its own policy. |
| "Rules across policies apply in order." | Standard NetworkPolicy unites allow rules additively; there is no ordered deny. |
| "A broad allow will be overridden by a higher-priority default deny." | The broad allow remains in the union of permitted flows; it must be fixed or removed. |
| "Opening destination ingress is enough." | If the source is egress-isolated, source egress must also be allowed. |
| "Two selectors in two `from` items mean AND." | Two items mean OR; putting namespace + Pod selectors in the same item means AND. |
| "`namespaceSelector: {}` means current namespace." | Typically selects **all namespaces**. |
| "Blocking egress exempts DNS automatically." | DNS traffic generally requires explicit allow to the right resolver, depending on datapath. |
| "CoreDNS always has one fixed label and IP." | Labels, Service IPs, and NodeLocal DNS paths vary by cluster. |
| "Having a ClusterIP Service lets any Pod call it legitimately." | Service discovery does not enforce authentication or replace NetworkPolicy. |
| "Pod CIDR IPs are strong identities." | Pod IPs rotate, may be NATed, and never prove workload identity. |
| "NetworkPolicy always matches identical ports pre/post Service NAT." | Verify CNI/datapath behavior, especially when Service `port` differs from `targetPort`. |
| "Seeing NetworkPolicy in the API proves CNI is blocking." | Verify CNI support, enforcement, and negative tests. |
| "Pod `Ready=True` proves policy allows clients to connect." | Readiness/EndpointSlices are distinct from DNS, routes, policies, and TLS. |
| "An `nc` timeout proves default deny worked." | DNS, routes, listeners, CNI errors, or other TCP timeouts can produce the same symptom. |
| "NetworkPolicy separates two containers in the same Pod." | Containers share a network namespace; policies select Pods, not containers. |
| "Default deny guarantees `hostNetwork` is blocked too." | Host/node traffic has CNI-dependent scope/exceptions; host controls are needed. |
| "Applying deny instantly kills all established connections." | Connection tracking and update semantics depend on the datapath. |
| "`0.0.0.0/0:443` means only partner HTTPS services." | Permits arbitrary TCP/443 destinations; not an FQDN or service identity allowlist. |
| "VXLAN or private networks automatically encrypt and authenticate peers." | Encapsulation/routing do not replace TLS/mTLS and identity verification. |
| "mTLS makes NetworkPolicy unnecessary." | mTLS secures/identifies peers; NetworkPolicy limits reachability and blast radius. |
| "NetworkPolicy replaces Orders API authorization." | Network reachability differs from business permissions, tokens, users, tenants, and roles. |
| "Allowing a Pod with a matching label is always trustworthy." | Who can set labels? RBAC/admission and strong service identities are required. |

## 20. Review Questions and Guided Answers

### Q1. Is namespace default deny in Kubernetes a toggle switch on the Namespace object?

**Guidance:** No in standard Kubernetes NetworkPolicy. It typically requires a `NetworkPolicy` inside the namespace with `podSelector: {}` and matching `policyTypes`, enforced by the CNI.

### Q2. Does a policy specifying only `policyTypes: [Ingress]` prevent Pods from reaching the Internet?

**Guidance:** Not automatically. It isolates only ingress of selected Pods. Egress requires its own policy direction, plus firewalls/egress controls where required by the threat model.

### Q3. Why is `policyTypes: [Ingress, Egress]`, `ingress: []`, `egress: []` called default deny?

**Guidance:** It isolates both directions while providing zero allow rules; flows succeed only if permitted by another NetworkPolicy or outside policy-implementation scope.

### Q4. If another policy specifies `ingress: - {}`, does default deny still block all inbound traffic?

**Guidance:** No. NetworkPolicies combine as a union of allow rules. An overly broad rule opens ingress to selected Pods even while baseline deny remains present.

### Q5. An egress-isolated source calls an ingress-isolated destination. What is required?

**Guidance:** Both egress allow on the source **and** ingress allow on the destination, along with working DNS, CNI routes, listener, and application policies.

### Q6. Does a policy in namespace `commerce` with `spec.podSelector: {}` affect namespace `observability`?

**Guidance:** It selects all Pods **inside `commerce`**, not Pods directly in other namespaces. However, it can block requests from `observability` **entering `commerce` Pods** if ingress is not allowed.

### Q7. What do `namespaceSelector` and `podSelector` inside the same `from` item mean?

**Guidance:** AND: selects Pods carrying target labels inside selected namespaces. Two separate `from` items mean OR.

### Q8. Why does default-deny egress commonly break DNS?

**Guidance:** Pods must send UDP/TCP DNS queries to a resolver. If resolver traffic is unpermitted and no exception applies, queries time out. Verify CoreDNS/NodeLocal paths and CNI matching.

### Q9. Is a CoreDNS allow policy matching `k8s-app=kube-dns` guaranteed to work in every cluster?

**Guidance:** No. DNS Pod labels, namespaces, Services, NodeLocal resolvers, and NAT semantics vary by cluster; inspect and test.

### Q10. Why can't a Pod with different labels represent `frontend` when testing policy?

**Guidance:** Pod/namespace labels govern source selection and isolation. A debug Pod with different labels evaluates a different set of allow rules.

### Q11. Frontend calls Service port 80 while backend `targetPort` is 8080. Can you assume using `port: 8080` works identically in every CNI?

**Guidance:** No. NetworkPolicy matching across DNAT/Service VIPs must be verified on the live datapath; test through the exact Service path the app calls.

### Q12. Can standard NetworkPolicy allow HTTPS solely to `payments.example.test`?

**Guidance:** There is no standard FQDN selector. Use proxies/gateways, CNI-specific FQDN extensions, or supported firewalls, while keeping TLS hostname verification and API auth.

### Q13. Does Kubernetes `NetworkPolicy` have ordered deny rules like AWS NACLs?

**Guidance:** Not in the standard API; allow rules combine additively. CNI-specific CRDs may differ but are not portable NetworkPolicy.

### Q14. Does namespace default deny block a sidecar from calling the app over `127.0.0.1` inside the same Pod?

**Guidance:** Standard NetworkPolicy cannot separate containers in the same network namespace by individual identity. Use local auth or separate Pods.

### Q15. Why must NodePort and public LB paths be audited separately?

**Guidance:** Host/network paths, source NAT, and CNI policy scope can differ from Pod-to-Pod traffic; pair with node/cloud firewalls, gateway policies, and app auth.

### Q16. Why might a NetworkPolicy visible in `kubectl get` fail to block traffic?

**Guidance:** The CNI might not support/enforce it, policy sync may lag, the selector might miss Pods, another broad allow may exist, or traffic sits outside scope. Run positive/negative traffic tests.

### Q17. If new Pods change labels from `app=orders-api` to `app=orders-v2`, how does namespace-wide default deny behave?

**Guidance:** `podSelector: {}` still selects the new Pods, preserving baseline isolation. However, allow rules referencing the old label stop matching, blocking traffic until policies are updated.

### Q18. Why doesn't default deny prevent a compromised `frontend` from abusing the Orders API?

**Guidance:** `Frontend → Orders` is a legitimately allowed business flow. Attackers can still send malicious requests over that path if Orders lacks authorization or input validation.

### Q19. During an incident, if an established TCP stream survives a policy update, does that prove default deny failed?

**Guidance:** Not by itself. Connection tracking / session handling can allow existing flows to continue depending on CNI semantics; test new connections and inspect policy verdicts.

### Q20. How do you avoid breaking logging and tracing when enabling deny egress?

**Guidance:** Inventory collector endpoints and real traffic sources/directions; add minimal allows for OTLP/logging/metrics and monitor telemetry pipelines post-rollout.

### Q21. If Prometheus in namespace `observability` cannot scrape `commerce`, where do you adjust policies?

**Guidance:** Add **ingress allow** on Orders Pods from Prometheus inside `commerce`; if Prometheus is egress-isolated, add egress allow in **namespace `observability`**. Never adjust Orders' egress policy to fix an inbound scrape.

### Q22. How do permissions to edit labels and policies affect default deny?

**Guidance:** Overly broad RBAC lets principals spoof allowed Pod labels or insert broad allow rules. Enforce governance, admission, audits, and strong workload identity.

### Q23. Why must DNS `NXDOMAIN` responses and query timeouts be investigated differently?

**Guidance:** `NXDOMAIN` means the resolver replied "name does not exist"; timeouts stem from unreachable resolvers, network drops, or policy. Verify resolver, Service name, namespace, and CNI logs.

### Q24. Is an `ipBlock` to a private database sufficient to guarantee the app connects only to the right DB?

**Guidance:** Not yet. A CIDR may host multiple services, IPs can change, or NAT/routes/service identity may differ. Require TLS hostname/CA verification, DB auth, and cloud service policies.

### Q25. Can you declare success after testing only `frontend → orders` ALLOW?

**Guidance:** No. You must test DENY flows like `frontend → DB`, `unknown → Orders`, and unauthorized egress while verifying enforcement. Testing only ALLOW misses overly broad policies and bypasses.

## 21. Namespace Default Deny Checklist

### 21.1. Design and Scope

- [ ] Target namespace, owner, sensitivity tier, and workload inventory are verified.
- [ ] **Flow matrix** maps sources, destinations, protocols/ports, identities, and business justifications.
- [ ] Confirmed `NetworkPolicy` targets Pods in **the right namespace**, not mistaken for cluster-wide.
- [ ] Confirmed the CNI actually supports **NetworkPolicy ingress and egress enforcement**.
- [ ] Namespace-wide baseline `podSelector: {}` exists instead of targeting only easily missed labels.
- [ ] Ingress, egress, or bidirectional denial needs are clear; `policyTypes` is explicitly declared.
- [ ] Audited all NetworkPolicies selecting the same Pods to ensure no broad allow negates denial.
- [ ] Reviewed `namespaceSelector` and `podSelector` for accurate AND/OR semantics.
- [ ] Security-relevant namespace/Pod labels have owners and protected edit permissions.

### 21.2. Flows That Must Be ALLOWED

- [ ] Trusted ingress controller/gateway → application Pods on exact ports verified on live datapath.
- [ ] Frontend → API has matching **source egress and destination ingress** when both are isolated.
- [ ] API → database/queue/cache opens only exact sources, targets, and ports needed.
- [ ] DNS egress to actual resolvers (CoreDNS/NodeLocal/custom) allows required UDP/TCP and is tested.
- [ ] Monitoring/Prometheus scrapes, OTLP/gRPC, and log shipping match real traffic direction.
- [ ] Service mesh proxy → control plane/CA/telemetry and workload identity paths are permitted.
- [ ] External APIs/private endpoints are governed via egress policies/proxies/firewalls per platform support.
- [ ] Health checks, readiness probes, EndpointSlice updates, and failover paths are tested.
- [ ] Batch jobs, periodic cert/secret renewals, and disaster-recovery paths are not overlooked.

### 21.3. Flows That Must Be DENIED

- [ ] Direct `frontend → database` is blocked **by policy**, not merely a missing listener or DNS failure.
- [ ] Unknown Pods/namespaces → API or DB are rejected outside the allow matrix.
- [ ] Unapproved Internet egress is blocked, including direct IPs and IPv6 where applicable.
- [ ] No broad `ingress: - {}`, `egress: - {}`, or `0.0.0.0/0`/`::/0` rules exist outside approved exceptions.
- [ ] Checked Service VIP, direct Pod IP, NodePort, LoadBalancer, `hostNetwork`, `hostPort`, and metadata paths per threat model.
- [ ] Never rely on a single `nc` timeout as proof: confirm with a listening positive control and CNI verdict where supported.
- [ ] New or relabeled Pods inherit namespace-wide default deny rather than becoming unisolated.

### 21.4. Security Beyond NetworkPolicy

- [ ] TLS/mTLS verifies CA/hostname/workload identity where needed; verification is never disabled to fix timeouts.
- [ ] API/database authentication and authorization remain enforced on permitted flows.
- [ ] CNI-specific extensions are clearly documented and never confused with portable `networking.k8s.io/v1` policies.
- [ ] Kubernetes RBAC/admission/Pod Security restricts modifying policies, labels, and deploying privileged/`hostNetwork` Pods.
- [ ] Cloud IAM/SG/NSG/firewalls protect nodes, hosts, LBs, and private endpoints outside Pod policy scope.
- [ ] Secrets, service account tokens, and metadata access follow least privilege.

### 21.5. Testing and Operations

- [ ] Policies are peer-reviewed in Git/IaC with policy-as-code checks and approvers.
- [ ] Canary/staging rollouts precede namespace-wide ingress/egress deny.
- [ ] Rollback procedures and backup admin paths exist; emergency exceptions include scope, TTL, and audit.
- [ ] Executed **positive and negative tests** from exact source Pods, labels, and namespaces.
- [ ] Recorded Pod UIDs, nodes, sources/destinations, policy versions, protocols/ports, and timestamps.
- [ ] CNI agent health, policy sync, DNS, 5xx, latency, mTLS errors, and monitoring pipelines are observed.
- [ ] Post-rollout verified Service endpoints, external ingress, DB dependencies, and synthetic user transactions.
- [ ] Changes to Deployment labels, Services, CNI, DNS, or ingress trigger NetworkPolicy regression tests.
- [ ] Incident runbooks cover DNS outages, overly broad allows, bypasses, CNI outages, and credential compromise.
- [ ] Unused allow rules, broad exceptions, and workload shifts are reviewed periodically.

### 21.6. Quick Decision Guide

| If You Want To... | Do This... | And Verify... |
|---|---|---|
| Stop unauthorized callers to Pods | Namespace-wide ingress deny + minimal allows | Unknown sources are rejected |
| Stop Pods from calling arbitrary destinations | Namespace-wide egress deny + minimal allows | Unapproved egress is blocked |
| Let Frontend call API but never DB | Frontend egress → API + API ingress ← Frontend; DB ingress only from API | Frontend→API ALLOW, Frontend→DB DENY |
| Keep DNS working | Allow the exact resolver path | Real Pod DNS queries succeed |
| Let Prometheus scrape metrics | Orders ingress ← monitoring and monitoring egress → Orders as needed | Scrape succeeds without broad allows |
| Prevent label spoofing / gaps | RBAC/admission/GitOps + baseline `podSelector: {}` | New Pods never become unisolated |
| Prove enforcement works | CNI support + flow verdicts + negative tests | Not a false timeout from a missing listener |
| Prevent API abuse on allowed flows | mTLS + application authorization | Unauthorized callers still receive 401/403 |

**Remember:** **Namespace default deny is never "drop one YAML file and walk away."** A resilient design pairs a baseline `NetworkPolicy` selecting **all Pods in the namespace**, explicit ingress/egress isolation, a **minimal allow matrix** for DNS, ingress, services, data, and observability, strict governance over labels and policies, and evidence from **positive and negative traffic tests on the active CNI**. Combined with TLS/mTLS, application authorization, host/cloud firewalls, and rollout/rollback runbooks, default deny meaningfully curbs lateral movement without sacrificing availability.
