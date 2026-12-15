# Kubernetes NetworkPolicy

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Kubernetes Network Security  
> **Topic:** Standard Kubernetes `NetworkPolicy` mechanics, defining **Pod ingress/egress** by namespace, labels, IP, and port; limits of L3/L4 policy; enforcement via CNI; and integrating firewalls, segmentation, WAF, VPN, TLS/mTLS, IAM, cloud controls, and intrusion monitoring to build secure Kubernetes networking.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why default Pod-to-Pod network reachability does not imply Pods are authorized to access resources.
2. Understand accurately that `NetworkPolicy` is an API declaring **connectivity policy** and **only a supporting CNI/datapath enforces it**.
3. Use `podSelector`, `namespaceSelector`, `ipBlock`, `policyTypes`, `ingress`, `egress`, `ports`, and `protocol` with accurate semantics.
4. Distinguish **default allow**, **default deny**, **ingress isolation**, **egress isolation**, **additive** rule sets, and AND/OR ordering of selectors.
5. Author YAML for default deny, gateway→API only, API→DB, and essential DNS; avoid unintentionally permitting an entire namespace.
6. Understand limitations with `hostNetwork`, node-local traffic, NAT, Service VIPs, DNS, IPv6, LoadBalancer, NodePort, and protocols outside TCP/UDP/SCTP.
7. Test policies using positive/negative tests, inspect CNI/host logs, detect drift, and design non-disruptive rollout strategies.
8. Combine NetworkPolicy with authentication, authorization, service mesh mTLS, firewalls, WAF, IAM, and Zero Trust.

## 1. What Problem Does NetworkPolicy Solve?

In a Kubernetes cluster, applications are often deployed as multiple **Pods** organized by workload and namespace. Many Kubernetes network models allow Pods to connect directly to one another via Pod IPs unless additional constraints exist.

An attacker compromising a container inside a public-facing Pod can try connecting to databases, caches, message brokers, or administrative APIs in the same cluster. Relying merely on "it's internal to the cluster, so it's safe" leaves a large lateral-movement surface.

**Kubernetes NetworkPolicy** lets operators declare **permitted network flows to and from selected Pods** based on defined criteria. When the CNI/plugin enforces policies, workloads outside permitted flows are restricted in the isolated direction.

### Application Example

```text
Internet
   |
Ingress / API gateway
   |
frontend Pods
   |
payments-api Pods ----> payment-db Pods
   |
   +----> external payment provider (via egress broker)

Unwanted:
frontend Pods ------X----> payment-db Pods
public file-renderer -X----> admin / metadata / database
guest-namespace Pods -X--> payments-api Pods
```

NetworkPolicy can express **Pod-level allow rules** for critical flows. However, it does **not** authenticate users, protect tokens, inspect SQL queries, or validate certificates. Those layers still require IAM, app authorization, TLS/mTLS, and service controls.

## 2. Threat Model: East–West, North–South, and Egress

| Traffic Type | Example | Risk |
|---|---|---|
| **East–west** | frontend Pod → API Pod → DB Pod | Lateral movement or calling services outside permissions |
| **North–south ingress** | Internet → CDN/WAF → cloud LB → Ingress → Pod | Pod exposed via unintended route bypassing WAF |
| **Outbound egress** | Pod → SaaS, registry, Internet, cloud metadata | SSRF, credential leakage, C2/exfiltration, outbound policy violation |
| **Control-plane/node** | Pod → Kubernetes API, kubelet, node-local DNS/agent | Service account abuse, host/admin access |
| **Cross-cluster/VPC/VPN** | Pod → peered network or managed database | Expands network reachability outside Kubernetes |

NetworkPolicy is especially effective at **reducing reachability** and blast radius of a compromised Pod. However, to prevent a stolen principal from abusing an API already permitted at L3/L4, you still need **mTLS identity, token scopes, resource-level authorization, and application detection**.

### Questions to Ask Before Writing Rules

- Which Pods need to **receive** traffic? Who are the real callers?
- Which Pods need to **send** traffic? Do they reach DNS, storage, SaaS, or the control plane?
- Is the destination another Pod, a Kubernetes Service, the node host, a cloud endpoint, or an Internet address?
- Are namespace labels governed by RBAC/admission?
- Which CNI enforces policy? Does it support IPv6, host policies, named ports, or flow logging?
- Does traffic traverse NAT, LoadBalancer, Ingress, or a mesh that alters source/destination before policy evaluation?

## 3. Components in the Enforcement Model

```mermaid
flowchart LR
    DEV["Platform / Security team"]
    API["Kubernetes API server: NetworkPolicy objects"]
    CNI["CNI policy engine / node datapath"]
    F["Source frontend Pod"]
    P["Selected destination payments-api Pod"]
    DB["Database Pod"]
    HOST["Node / host services"]
    AUDIT["CNI flow logs / SIEM"]
    DEV -->|"kubectl / GitOps / IaC"| API
    API -->|"Watch configuration"| CNI
    F -->|"TCP 8443 allowed by ingress policy"| CNI
    CNI --> P
    P -->|"TCP 5432 only where allowed"| DB
    CNI -. "Node traffic may need separate host controls" .-> HOST
    CNI -. "Allow/deny and identity" .-> AUDIT
```

**Decision point:** the API server stores `NetworkPolicy` resources, yet **does not itself allow or drop packets**. The cluster's network plugin/datapath must implement **network-policy enforcement**. If the plugin lacks support or enforcement is disabled, the API accepts the object while **traffic still flows unrestricted**.

### Evaluation Pipeline

- **Control plane** validates and stores the policy object.
- **Controller/CNI agent** reads the object and programs rules.
- **Datapath** (iptables/nftables, eBPF, OVS, or another mechanism per plugin) inspects traffic.
- **Observability** exposes policy/flow decisions if supported by the implementation.

No portable API guarantees "every cluster applies the same hooks or emits the same flow log format." Verify with tests on the live plugin.

## 4. NetworkPolicy Is a Namespaced Resource

A `NetworkPolicy` resides in a **specific namespace**, and `spec.podSelector` selects Pods **belonging to that exact namespace**. You cannot place a namespaced policy in `payments` to directly select a Pod in `analytics` as the **protected target**.

### Structure

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-api-example
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
  ingress: []
```

This example policy **selects Pods labeled `app: payments-api` in namespace `payments`** and isolates their **ingress** because no ingress rules are provided. It does **not** protect all namespaces or automatically isolate egress.

### Selecting Target Pods

- `podSelector: {}` selects **all Pods in the policy's namespace**.
- `podSelector.matchLabels` selects Pods matching every key/value pair.
- `podSelector.matchExpressions` supports selector operators such as `In`, `NotIn`, `Exists`, and `DoesNotExist` per label semantics.
- If Pods lack the labels expected by the policy, the policy **does not select** them.
- A Pod can be selected by **multiple policies** simultaneously.

**Easy-to-miss detail:** if a new Deployment changes labels, Pods may accidentally **fall out of policy selection** (or get picked up by a broader policy). Labels are therefore security-critical configuration requiring governance and testing, not mere UI tags.

## 5. Ingress Isolation and Egress Isolation Are Two Separate Decisions

A Pod can be:

- **Neither ingress- nor egress-isolated:** traffic is permitted by the NetworkPolicy model unless restricted by other controls.
- **Ingress-isolated:** only connections **to the Pod** permitted by the union of ingress rules applying to it are allowed.
- **Egress-isolated:** only connections **from the Pod** permitted by the union of egress rules applying to it are allowed.
- **Both isolated:** both inbound and outbound flows must satisfy policy.

In the standard NetworkPolicy model, when no policy selects a Pod for a direction, that direction **is not restricted by NetworkPolicy**. CNIs, firewalls, service meshes, cloud security groups, or extended policies may still restrict traffic.

### Conditions for Two Pods to Communicate

Suppose Pod A calls Pod B:

- **Egress policy** on A, if A is egress-isolated, must allow A → B.
- **Ingress policy** on B, if B is ingress-isolated, must allow A → B.
- If both are isolated, **both sides** must allow it.
- Return traffic belonging to a permitted connection is generally handled by stateful tracking; you do **not** need symmetric reverse rules for reply packets in standard cases.

**Caution with UDP and connection tracking:** how long packets are treated as part of an active flow can depend on the implementation. Test actual application flows rather than relying solely on TCP logic.

## 6. policyTypes and Rule Arrays

`spec.policyTypes` can explicitly specify `Ingress`, `Egress`, or both.

| Declaration | Meaning for Selected Pods |
|---|---|
| `policyTypes: [Ingress]` and `ingress: []` | Isolates ingress; no ingress connections are permitted by this policy |
| `policyTypes: [Egress]` and `egress: []` | Isolates egress; no egress connections are permitted by this policy |
| `policyTypes: [Ingress, Egress]` with both arrays empty | Establishes default deny in both directions in the namespace for selected Pods |
| `policyTypes` omitted | Kubernetes infers based on present rules/fields; **declare explicitly** to avoid confusion |
| `ingress: - {}` | **Allows all ingress** via an empty rule, opposite of `ingress: []` |
| `egress: - {}` | **Allows all egress** via an empty rule, opposite of `egress: []` |

### Dangerous Difference: Empty List vs. Empty Rule

```yaml
# PROTECTED: ingress is isolated, zero allow rules.
policyTypes: [Ingress]
ingress: []

# COMPLETELY DIFFERENT: ingress is broadly allowed by an empty rule.
# policyTypes: [Ingress]
# ingress:
#   - {}
```

Before copying examples into active policies, verify the **exact resource schema** and never strip the surrounding `spec` context. Never assume "just one hyphen" still means default deny.

### Semantics When Omitting policyTypes

In Kubernetes, when `policyTypes` is omitted, `Ingress` is always included by default and `Egress` is added if an `egress` section is present; verify against the running version's specification. Both educational materials and GitOps policies are far safer when **both directions are explicitly declared** instead of relying on potentially surprising defaults.

## 7. NetworkPolicy Is Additive, Without Firewall-Style "Deny Wins" Ordering

Standard NetworkPolicy **has no native explicit deny rule with priority ordering** like traditional firewalls. If **any NetworkPolicy** selecting a Pod allows a flow in an isolated direction, that flow is permitted in the policy union.

### Example

- Policy A selects `payments-api` and allows ingress from `frontend` Pods in a specified namespace.
- Policy B also selects `payments-api` and allows ingress from **all Pods** in namespace `diagnostics`.
- The result is not "A is narrower so A wins"; **both sources** are permitted in the union of policies.

```mermaid
flowchart TD
    X["Pod payments-api"]
    A["Policy A: allow frontend"]
    B["Policy B: allow diagnostics"]
    U["Effective ingress allow = union(A, B)"]
    F["Frontend caller"]
    D["Diagnostics caller"]
    G["Unknown caller"]
    A --> U
    B --> U
    U --> X
    F -->|"Allowed"| X
    D -->|"Allowed"| X
    G -. "Not covered by either allow" .-> X
```

**Conclusion:** Default deny creates a safe baseline, yet an extra `allow-all` policy can **reopen** traffic. Audit every object selecting a Pod, not just the `default-deny` file.

### Can You Enforce a "Deny Override" Using Standard NetworkPolicy?

There is no priority or deny-first mechanism in standard `networking.k8s.io/v1`. Some CNIs offer **extended CRDs** such as cluster-wide policies, deny actions, or priorities. Those are **vendor-specific capabilities**, not portable Kubernetes NetworkPolicy features.

## 8. Namespace-Wide Default Deny

This is a common baseline for sensitive workload namespaces.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

**Effect if enforced by the CNI and no other allow policies exist:** every Pod in namespace `payments` is isolated on both ingress and egress within NetworkPolicy scope. Connections to DNS, API server, databases, storage, telemetry, or external partners may **stop working** until allow rules are added.

### Rollout Procedure

1. Inventory active traffic in the namespace.
2. Prepare rules for business flows, DNS, and dependencies.
3. Test in staging with representative negative and positive paths.
4. Canary on a controlled namespace/workload; watch errors before expanding.
5. Apply default deny and verify the **effective union** with other policies.
6. Keep drop/flow telemetry enabled; never add `allow-all` as a "temporary fix" without approval.

**No "default deny on every namespace" rule is created automatically when creating a new namespace.** Enforcing an organizational baseline requires GitOps, admission, namespace provisioning automation, or a policy controller; Kubernetes does not create it by default.

## 9. Isolating Only Ingress or Only Egress

These two examples illustrate directional independence.

### Block Unapproved Ingress, Without Restricting Egress via This Policy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ingress-default-deny
  namespace: applications
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

### Block Unapproved Egress, Without Restricting Ingress via This Policy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: egress-default-deny
  namespace: applications
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

**Note:** If the namespace already has another policy selecting those Pods, effective access is the **union** of rules. Adding an empty deny policy **cannot revoke** a flow already allowed by another policy.

## 10. podSelector and namespaceSelector: The Most Common AND/OR Mistake

`ingress.from` or `egress.to` holds a **list of peers**. Sibling entries in the list have **OR** semantics. When a single entry contains **both `namespaceSelector` and `podSelector`**, they combine with **AND**: Pods must match the labels and reside in a namespace matching the namespace labels.

### AND: Only Exact Frontend Pods in the Right Namespace

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: storefront
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8443
```

**Meaning:** Allows source Pods `app=frontend` **AND** namespace labeled `team=storefront`.

### OR: Two Peer Selectors Split into Two List Items

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: storefront
      - podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8443
```

**Completely different meaning:** Allows **all Pods** in `team=storefront` namespaces **OR** `app=frontend` Pods in the **policy's own namespace**. This can be a serious scope-expansion bug.

### Selecting Both Namespace and Pods

| Block Inside Same Peer | Meaning |
|---|---|
| `podSelector` only | Selects Pods in the **NetworkPolicy's namespace** |
| `namespaceSelector` only | Selects all Pods in namespaces matching labels |
| Both inside **one entry** | Selects matching Pods **inside** matching namespaces |
| Two separate entries | OR between two source/destination conditions |
| `namespaceSelector: {}` | All namespaces within API scope, **not** just one namespace |
| `podSelector: {}` in peer | All Pods in the namespace determined by that peer entry |

**YAML indentation is a security control.** A single misplaced hyphen turns AND into OR while Kubernetes still accepts the object as valid.

## 11. Ingress Example: Allow Only Gateway to Call payments-api

Assume the organization **manages** namespace `edge` and ensures gateway Pods carry trusted labels. The target namespace is `payments`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-api-from-gateway
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: approved-api-gateway
      ports:
        - protocol: TCP
          port: 8443
```

### Explanation

- The policy protects only `app=payments-api` in namespace `payments`.
- The source peer must be Pod `approved-api-gateway` in the namespace carrying the trusted name/label.
- Only TCP port `8443` is allowed by **this rule**.
- No rule is added for other Pods in the same namespace, though **other policies** could open more.
- `namespaceSelector` checks **namespace labels**, not usernames or OIDC roles.
- Selecting a gateway by labels does not prove the binary inside that Pod is uncompromised; RBAC, admission, image provenance, and service authentication are still required.

**Operational recommendation:** Use labels governed by the platform team and prevent tenants from arbitrarily setting namespace labels matching trusted zones. Even when relying on namespace name labels, protect namespace creation/labeling rights and check Kubernetes version support for system labels.

## 12. Egress Example: Allow Only API to Call Database Pod

With the database running in the same `payments` namespace, allow API egress on the specific TCP port:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-api-to-db
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: payments-db
      ports:
        - protocol: TCP
          port: 5432
```

**This governs the API's egress**, and does not enable the DB to accept connections if the DB itself is ingress-isolated.

### Corresponding Ingress Rule on the Database

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-db-from-api
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: payments-api
      ports:
        - protocol: TCP
          port: 5432
```

**These two policies are illustrative** and do not verify that the database actually runs PostgreSQL, uses those exact labels, or enforces TLS. The DB must still enforce **database credentials, TLS, and data permissions**, rather than treating TCP 5432 reachability as authorization to read every schema.

### When the DB Is in Another Namespace

Use **`namespaceSelector` and `podSelector` in the same peer entry**. Carefully check caller/target namespace labels and how the CNI handles ClusterIP Service traffic before/after NAT.

## 13. DNS After Applying Default-Deny Egress

DNS is one of the most commonly overlooked flows during default-deny rollouts. Many workloads resolve names through **CoreDNS** in namespace `kube-system`, while some clusters use **NodeLocal DNSCache**, custom resolvers, or a service mesh.

### Example Allowing DNS to Labeled CoreDNS Pods

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-to-coredns
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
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

**Illustrative assumption:** CoreDNS Pods carry `k8s-app=kube-dns` and the namespace carries `kubernetes.io/metadata.name=kube-system`. Not all clusters use the same labels; verify **effective Pod labels, DNS path, and CNI semantics** before applying.

### Why Allow Both UDP and TCP?

DNS uses UDP or TCP (e.g., large responses, fallbacks, specific resolver configs). Allowing only UDP 53 can cause intermittent, hard-to-diagnose failures. **Do not open UDP/TCP 53 to the entire Internet**; restrict to approved resolvers only.

### When NodeLocal DNSCache Is Enabled

DNS traffic may go to a **node-local IP/address** instead of a CoreDNS Pod IP. CNIs may handle node-local traffic differently from Pod-to-Pod traffic. Never assume a policy targeting CoreDNS Pods will cover NodeLocal DNSCache. Inspect the DNS address inside Pods, datapath, and node policy, and run connectivity tests.

## 14. ipBlock, CIDR, and except

`ipBlock` defines an IP/CIDR range for peers and can exclude subranges with `except`. It is typically suited for destinations **outside the cluster with stable IPs**, rather than dynamic Pods.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-egress-to-test-network
  namespace: lab-only
spec:
  podSelector:
    matchLabels:
      app: connectivity-test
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
```

**For simulation/lab use only:** `198.51.100.0/24` is **TEST-NET-2 reserved for documentation**, not a production Internet endpoint. This rule illustrates `cidr`/`except` syntax, not a live public target.

### Key Details

- `except` only excludes **subranges within the parent CIDR**.
- IPs/CIDRs are unstable as Pods recreate or relocate; select Pods by labels instead of `ipBlock` whenever appropriate.
- When Services perform DNAT/SNAT, **the IP seen by the policy** can depend on CNI policy/NAT ordering.
- `ipBlock` is not an FQDN allowlist; standard NetworkPolicy cannot select domains by name.
- Internet destinations behind CDNs rotate IPs; static IP allowlists can break integrations or widen excessively.
- With dual-stack, policies must account for both IPv4 and IPv6 per cluster and CNI support.
- Allowing a subnet does not authorize arbitrary service accounts or tenants within it; TLS and authz remain mandatory.

## 15. ports, protocol, endPort, and Named Ports

Ingress/egress rules can restrict ports and transport protocols.

| Field | Function | Notes |
|---|---|---|
| `protocol: TCP` | Permitted TCP port | Defaults to TCP per API if omitted |
| `protocol: UDP` | Permitted UDP port | Used by DNS and certain apps |
| `protocol: SCTP` | SCTP if supported by cluster/CNI | Verify plugin enforcement support |
| `port: 8443` | Specific port | Test against actual NAT and rules |
| `port: http` | Named port per Kubernetes semantics | Name/port must exist on target object and be supported by implementation |
| `endPort` | Port range when paired with numeric `port` | Support/limits vary by version/CNI; cannot use with named ports |

### Lab Port Range Example

```yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8005
```

Shown strictly for syntax. **Never open wide port ranges** simply for management convenience. Even with L7 gateway/mTLS configurations, never assume traffic reaching port 8443 equals an authenticated HTTP request.

### What Standard NetworkPolicy Does Not Guarantee

- URL paths, HTTP methods, and request bodies;
- TLS certificates, hostnames/SNI, JWTs, OAuth scopes;
- Linux process or user identity inside a Pod;
- gRPC service methods, WebSocket messages;
- ICMP/ARP/other protocols under a uniform portable API;
- Data state inside a database.

Use API gateways, WAFs, service meshes, host firewalls, and application authorization as appropriate.

## 16. Rules: Multiple Sources and Multiple Ports

`ingress` and `egress` are **lists of rules**. Rules combine via **OR**; the peer list inside a rule also combines via OR; conditions inside **one peer** combine per their semantics.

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
            app: metrics-scraper
    ports:
      - protocol: TCP
        port: 9090
```

**Meaning:** Allows `frontend` → port 8080, OR `metrics-scraper` → port 9090 per matching selectors.

### A Common Configuration Mistake

Placing **two peers** and **two ports** inside **the same ingress rule** does not mean "peer A uses port 8080, peer B uses port 9090." The rule allows **every peer in the list to reach every port in the rule**. To bind specific source–port pairs, write **two separate rules** as shown above.

### Readable Review Technique

Every rule should read clearly as a sentence:

> "Pods matching selector X in namespace Y are permitted to connect to these target Pods on TCP port Z."

If the AND/OR logic cannot be stated clearly, the policy is likely too broad or difficult to operate.

## 17. Kubernetes Service, ClusterIP, and DNAT: Do Not Reason Solely from the VIP

A request from Pod A → `payments-db.payments.svc.cluster.local:5432` resolves via DNS to a **ClusterIP Service**, after which the datapath forwards to a backend Pod IP.

```mermaid
flowchart LR
    A["Client Pod"]
    S["ClusterIP Service VIP"]
    NAT["Service routing / kube-proxy or eBPF"]
    B["DB Pod endpoint"]
    NP["CNI NetworkPolicy enforcement"]
    LOG["Flow visibility"]
    A -->|"DNS -> Service IP"| S
    S --> NAT
    NAT --> NP
    NP --> B
    NP -. "Policy verdict" .-> LOG
```

**Conceptual diagram:** the order of NAT and network-policy checks **varies across plugins**. Never assume an `ipBlock` rule targeting a Service VIP works identically in every environment.

### Best Practices

- Prefer Pod/namespace selectors when referring to **target Pods**.
- Use Service DNS for service discovery; **Service DNS never replaces policy**.
- Do not assume NetworkPolicy selects Services by name; the standard API selects **Pods/namespaces/IPs**.
- Verify the real source IP seen by backends behind LoadBalancer/Ingress/NAT when debugging ingress policies.
- `NodePort`/`LoadBalancer` Services can create **parallel ingress paths** outside the intended gateway; audit with cloud/node firewalls.
- With `ExternalName`, DNS can point to external hostnames; NetworkPolicy does not treat FQDNs as allowed destinations.

**Watch out for host traffic:** node-local, `hostNetwork`, and control-plane traffic follow semantics different from Pod-to-Pod traffic and require **host-level controls**.

## 18. CNI Is Required for Policies to Take Effect

Kubernetes defines the **API object**, while the **CNI/datapath** handles packet forwarding and filtering. Platforms use varying combinations of iptables/nftables, eBPF, OVS, routing, or overlays.

### Pre-Rollout Checks

1. Does the plugin **enforce NetworkPolicy**, or only assign Pod networking?
2. Are policy controllers/agents healthy across **all relevant nodes**?
3. Are there differences across Linux/Windows node pools, CNI modes, or plugin versions?
4. Are SCTP, `endPort`, named ports, and dual-stack supported as expected?
5. How are Pod → node, `hostNetwork`, node-local DNS, and cloud endpoints handled?
6. Does Service DNAT/SNAT happen before or after policy source/destination matching?
7. How are L3/L4 rules enforced across bridges, overlays, and direct routes?
8. Are flow logs, counters, audits, and Pod/namespace-tagged verdicts available?
9. If the CNI agent fails, does policy fail open or fail closed in practice?
10. Can positive/negative tests run without impacting production?

### Do Not Equate Successful Apply with Enforcement

```text
kubectl apply -f networkpolicy.yaml  ->  API accepts object

DOES NOT EQUAL:

All Pod inbound/outbound packets are now filtered as intended.
```

Verify using **connectivity tests from the real source Pod** to the target/port alongside **datapath telemetry**. For high-security workloads, combine host firewalls, VPC security groups, WAF/gateways, and identity-based controls rather than trusting a single layer.

## 19. Pod ↔ Node/Host Traffic: A Special Boundary

A Pod may connect to the node IP, node-local DNS cache, kubelet, metrics agents, or cloud metadata depending on topology. This is one of the easiest areas to misunderstand if Kubernetes NetworkPolicy is treated as a "complete host firewall."

### Under Kubernetes Semantics

Standard NetworkPolicy focuses on traffic **to/from selected Pods**. Traffic **between a Pod and the node running it** has special specification/implementation behavior; never assume a standard default-deny NetworkPolicy blocks all Pod→node packets. For traffic to **other nodes, `hostNetwork` Pods, node-local services, or cloud metadata**, exact behavior depends on the dataplane/CNI and infrastructure.

### Assessment Matrix

| Path | Controls to Evaluate | Do Not Assume |
|---|---|---|
| Pod → another Pod | Bidirectional NetworkPolicy if both isolated | Source or ingress alone suffices |
| Pod → local node service | **Host firewall / CNI host policy + service auth** | Default-deny Pod egress always blocks node-local |
| Pod → remote node IP | Routing, NetworkPolicy implementation, host firewall | Every node IP behaves like a regular Service |
| Pod → kubelet/control API | RBAC/IAM, endpoint authz, firewall | Reachability implies administrative authorization |
| Host process → Pod | Host/node traffic semantics, firewall, app auth | Pod ingress deny always blocks node processes |
| `hostNetwork` Pod → host service | Host network namespace, host firewall/authorization | Same isolation as isolated-netns Pods |

### Defend at the Right Layer

- Block **host management listeners** using host firewalls or CNI/cloud host policies.
- Never expose Docker/container runtime APIs, kubelet/debug, or admin endpoints to arbitrary Pods.
- Internal node agents still require authentication and least-privilege authorization.
- Scope service accounts and node/cloud IAM tightly; never grant permissions "because the Pod is inside the cluster."
- Separate legitimate node-local metrics/DNS from unnecessary metadata/host-admin access.
- Log Pod-to-host flows at the **host/CNI** layer, not solely in HTTP gateway logs.

**Technical takeaway:** No portable standard NetworkPolicy YAML **guarantees blocking all traffic between a Pod and its own host node** across all CNIs. Achieving that security goal requires verifying and enforcing appropriate host controls.

## 20. hostNetwork, hostPort, and NodePort Do Not Replace NetworkPolicy

### hostNetwork

A Pod with `hostNetwork: true` shares the node's network namespace in Kubernetes. Consequently:

- It sees node loopback and port spaces.
- Standard Pod-IP-based source/destination identity may no longer apply as expected.
- Standard NetworkPolicy may **not cover `hostNetwork` traffic** with the same semantics as isolated network-namespace Pods.
- Node agents with legitimate needs may still require `hostNetwork`; approve explicitly and minimize privileges.

### hostPort and NodePort

- **`hostPort`** maps a host port to a Pod container port depending on CNI implementation.
- **`NodePort`** exposes a Service on a port across nodes per Service/network configuration.
- **`LoadBalancer`** can create a public endpoint; Ingress/Gateway API is a separate routing layer.
- NetworkPolicy is **not** the tool for governing cloud public listeners, node firewalls, and WAF routing.

### Bypass Risk

An API meant to be served only through Ingress/WAF can be exposed via an unapproved `NodePort` or cloud `LoadBalancer`. Even if Pod policies restrict some flows, **never place the entire burden on NetworkPolicy**. Audit Service types, source CIDRs, cloud security groups, host firewalls, admission policies, and API auth.

### Selection Table

| Requirement | Appropriate Tool |
|---|---|
| Restrict which source Pods can call an API Pod | NetworkPolicy selectors + service auth |
| Block Internet access to node admin ports | Host/VPC/cloud firewalls |
| Restrict who can create NodePort/LoadBalancer | RBAC, admission, GitOps policy reviews |
| HTTP path/header/URL rules | API gateway, WAF, application |
| mTLS identity between services | Service mesh or direct TLS/mTLS |
| Govern `hostNetwork` Pods | Admission/Pod Security + host firewall/CNI host policies |

## 21. Real Source IP, NAT, and Cloud Load Balancers

NetworkPolicy evaluates traffic at points determined by the datapath. When requests arrive from the Internet via an LB, NodePort, kube-proxy, or eBPF Service handling, the real source IP observed by the CNI may be:

- The original client IP;
- The cloud load balancer IP;
- The forwarding node's IP;
- A gateway/sidecar/proxy IP;
- An SNAT-translated address.

### Consequences

An `ipBlock` allowlisting client IPs can behave differently if `externalTrafficPolicy`, node paths, proxy chains, or LB providers change. In some deployments, source IPs are preserved only when specific routing/design modes are chosen.

**Never infer from HTTP `X-Forwarded-For` that L3/L4 sees that first IP**: HTTP headers can be forged by clients and appear after TLS termination; NetworkPolicy neither parses nor verifies them.

### Analysis Pattern

```mermaid
sequenceDiagram
    autonumber
    participant C as Internet client
    participant L as Cloud load balancer
    participant N as Node datapath / NAT
    participant P as Application Pod
    C->>L: HTTPS request
    L->>N: Forwarded traffic
    Note over L,N: Source IP may change by routing/NAT
    N->>P: Connection after service forwarding
    Note over N,P: CNI policy sees effective addresses in its hook
    P-->>C: Response via return path
```

This is a conceptual model, not a universal trace across every cloud. Inspect **cloud LB type, Service spec, CNI flow logs, node routes, and actual source IPs** instead of guessing.

## 22. DNS, FQDN Egress, and Standard NetworkPolicy Limits

Standard `networking.k8s.io/v1` NetworkPolicy **has no fields for FQDNs or HTTP URLs**. Peers are selected strictly by Pod labels, namespace labels, IP blocks, and ports/protocols.

### When a Pod Needs to Call a SaaS API by DNS

For example, `fraud-detector` calls HTTPS on `api.risk-partner.example.test`. Options include:

1. An **egress broker/gateway** enforcing an approved partner hostname/destination list.
2. Workloads permitted to connect only to the egress gateway by Pod selector/port.
3. The broker resolves and verifies IP/certificate/hostname at the connection boundary.
4. Cloud firewalls supporting FQDN filtering where appropriate and limits are understood.
5. Applications using fixed endpoints, audience-scoped tokens, and strict TLS verification.

**Never allow all `0.0.0.0/0` on TCP 443 and call it adequate SSRF protection.** That rule permits requests to arbitrary unauthorized targets unless another egress control restricts them.

### Common Exceptions

Some CNIs provide CRDs or advanced policies for DNS-aware/FQDN egress. They implement their own DNS→IP tracking, TTL/caching, and safeguards, and **are not standard Kubernetes NetworkPolicy**. Consult your exact CNI version's documentation and test DNS rebinding, redirects, IPv6, and resolver bypasses.

## 23. SSRF, Cloud Metadata, and Private Egress

NetworkPolicy reduces reachability from public Pods to unnecessary networks. However, Pod → **node-local host services or metadata** may require extra host/CNI controls.

### Risk Example

A Pod renders HTML/PDF from user-uploaded documents. The renderer fetches external images, fonts, or CSS. If the Pod has routes to node admin APIs, metadata, or databases, untrusted input can induce the renderer to send requests along those paths.

### Layered Defenses

- Isolate renderer/fetch workers in dedicated namespaces/node pools with minimal IAM.
- Enforce default-deny egress in the CNI **and audit host/node exceptions**.
- Force outbound traffic through an authenticated egress broker.
- Have the broker validate scheme, port, resolved IPs, actual connections, redirects, and IPv4/IPv6.
- Block metadata/management zones at host/VPC/firewall scope.
- Never attach powerful Kubernetes service accounts or cloud IAM roles to workers that do not need them.
- Require mTLS/authorization per principal on internal APIs.
- Enforce response byte limits, timeouts, concurrency caps, and nested subrequest limits.

**SSRF is not automatically Kubernetes RBAC escalation.** It is a network path; control-plane impact depends on which endpoints are reachable, what credentials exist, and what privileges those credentials hold.

## 24. IPv4, IPv6, Dual-Stack, and ipBlock

A dual-stack cluster can assign both IPv4 and IPv6 addresses to Pods and serve multiple address families. Policy enforcement must cover **every active path**.

| Situation | Risk |
|---|---|
| Policy only specifies IPv4 `ipBlock` | IPv6 paths may fall outside intended allow/deny rules |
| DNS returns both A and AAAA | Clients may choose the other address family |
| Source/service IP uses NAT64 or mapped addresses | Policy hook sees different IP than expected |
| IPv6 node/public listener | May expose endpoints outside IPv4 controls |
| Incomplete dual-stack CNI support | Effective policy differs across node pools |
| Control plane or node-local DNS uses IPv6 | Requires proper host policy and resolver path |

### Approach

1. Inventory PodCIDRs, ServiceCIDRs, node IPs, and IPv4/IPv6 egress routes.
2. Verify CNI version/feature support and actual enforcement.
3. Run positive/negative connectivity tests for each enabled address family.
4. Never cite an IPv4 `ipBlock` as proof that "all Internet access is blocked."
5. Restrict IPv6 egress with matching policies rather than disabling IPv6 arbitrarily and breaking services.
6. Log destination IPs, address families, and policy verdicts.

**Conclusion:** Selecting by Pod/namespace labels reduces reliance on hardcoding specific Pod IPs, yet **does not eliminate dual-stack verification**.

## 25. Service Mesh, mTLS, and NetworkPolicy Complement Each Other

A service mesh uses sidecars or data-plane proxies to manage **mTLS, identity, retries, routing, and application-layer authorization**. NetworkPolicy continues serving at L3/L4.

```mermaid
flowchart LR
    SRC["Frontend Pod"]
    CNI["CNI NetworkPolicy"]
    MESH["Mesh proxy / mTLS identity"]
    DST["Payments API"]
    AUTH["Application authorization"]
    SRC -->|"Permitted flow"| CNI
    CNI --> MESH
    MESH -->|"Authenticated principal"| DST
    DST --> AUTH
```

### Separating Roles

| Question | Layer That Answers |
|---|---|
| Is a TCP path open from Pod A to Pod B? | CNI NetworkPolicy, firewall |
| Does workload A hold a valid certificate identity? | mTLS / service mesh |
| May A invoke this gRPC method? | Mesh authorization (if supported) + application |
| May User A read Tenant B's data? | Application authorization |
| Does an HTTPS body contain an attack payload? | WAF/IDS where inspection is permitted and capable |
| Does the sidecar/mesh cover every route? | Mesh config, admission, and effective deployment |

### Two Common Pitfalls

- **Sidecar/gateway bypass:** A direct Pod IP route may skip policy proxies if deployment allows it; verify both mesh and CNI.
- **Treating namespace as identity:** Namespaces and labels aid network segmentation, not cryptographic identity. Never grant API permissions simply because an IP sits in an approved namespace.

**mTLS does not replace NetworkPolicy:** mTLS authenticates peers and secures transport; NetworkPolicy limits reachability to unnecessary targets. An adversary compromising a workload with valid identity can still call endpoints within its granted scope; authorization and monitoring remain essential.

## 26. Multi-Tenant Kubernetes: Labels, RBAC, and Namespace Ownership

When multiple teams or tenants share a cluster, a policy selector becomes an **indirect trust boundary**. If a tenant can assign labels used by policies to recognize trusted gateways, that tenant can make its Pods qualify as an authorized source.

### Ask the Right Questions

- Who can create/modify namespaces and namespace labels?
- Who can modify labels on Pods, Deployments, and Pod-creating resources?
- Who can add NetworkPolicies widening egress or ingress?
- Who can run Pods with `hostNetwork`, `hostPID`, `privileged`, or `hostPath`?
- Does namespace-level RBAC block other teams from editing policies in sensitive namespaces?
- Do policy selectors match platform-governed labels or arbitrary user-set labels?
- Does admission validation protect reserved labels and role selectors?

### Risk Example

A policy in `payments` permits ingress from namespaces carrying `access-zone=trusted-gateway`. If any namespace owner can apply that label themselves, real isolation depends on **who can set labels, not just the YAML**.

**Solution:** Place security-sensitive labels under platform-team control, enforce RBAC/admission/namespace lifecycle controls, and test policies from an untrusted tenant namespace.

### NetworkPolicy Does Not Replace Kubernetes RBAC

RBAC decides **who may call the Kubernetes API to create, edit, or delete resources**; NetworkPolicy decides **data-plane reachability**. A stolen ServiceAccount holding `get secrets` can query the API over allowed paths; NetworkPolicy **does not** understand RBAC verbs or block authorized API calls.

## 27. Cloud/VPC, VPN, and Cluster Perimeter

NetworkPolicy is only one component of Kubernetes security in cloud/hybrid environments.

| Boundary | Additional Controls |
|---|---|
| Internet → CDN/WAF/LB | Cloud DDoS, WAF, firewalls, TLS |
| LB/Ingress → Pods | Ingress/Gateway policies, NetworkPolicy, mTLS |
| Pod → managed database | VPC security groups/firewalls, private endpoints, DB TLS/authz |
| Pod → SaaS | Egress broker, FQDN/destination policy, token scoping |
| Pod → VPN/peered VPC | Route filtering, firewalls, IAM, and segmentation |
| Pod → node/metadata | Host/node firewalls, metadata controls, workload identity |
| Pod → cluster control plane | RBAC, APIServer authn/authz, admission, audit |
| Multi-cluster east–west | Gateway/service identity, cross-cluster policy, VPN/mTLS |

### Shared Responsibility

- The Kubernetes API does not manage all cloud firewall rules.
- Cloud security groups usually have no awareness of namespace/Pod labels (unless integrated by a specific provider/CNI).
- A hardened Ingress Controller does not prevent a service from being exposed separately via NodePort if other layers allow it.
- A service mesh may encrypt traffic yet cannot block outbound Internet access if routes and firewalls stay open.
- Policy consistency across zones/node pools requires automation and testing during upgrades and migrations.

## 28. Workload Role-Based Baseline Policies

Designing a **policy matrix** before writing YAML reduces confusing rules.

| Source Workload | Destination Workload | Port | Directions Required | Business Authorization |
|---|---|---|---|---|
| Approved API gateway | `payments-api` | TCP 8443 | Gateway egress + API ingress if isolated | API authentication and scopes |
| `payments-api` | `payments-db` | TCP 5432 | API egress + DB ingress if isolated | DB credentials / least privilege |
| `payments-api` | DNS resolver | UDP/TCP 53 | API egress | Approved resolver only |
| `metrics-scraper` | `payments-api` | TCP 9090 | Scraper egress + API ingress as needed | Do not expose admin metrics |
| `payments-api` | `payment egress broker` | TCP 3128 or defined mTLS port | API egress + broker ingress | Broker authenticates workload |
| `payment egress broker` | External partner | TCP 443 | Broker egress + cloud firewall | Destination allowlist and TLS |
| Untrusted renderer | `node-admin` | Any | **Do not grant** | Node firewall + service authz |
| Guest namespace | `payments-db` | TCP 5432 | **Do not grant** | Isolation and DB authz |

### Why Both Network and Business Policies Are Needed

A policy allowing API → DB 5432 cannot specify which SQL user may run which statements. Combine database TLS, narrowly scoped read/write DB accounts, query auditing, and secrets management. That is **defense in depth**.

## 29. Observing NetworkPolicy: Policy Objects, Flows, and Outcomes

A solid runbook distinguishes **intended policy**, **CNI enforcement**, and **application outcome**.

### Data Sources

| Source | What It Shows | Limitations |
|---|---|---|
| NetworkPolicy objects | Declarative intent, selectors, ports | Does not prove datapath enforcement |
| Pod/namespace labels | Label-based identity, placement | Labels can change; not cryptographic identity |
| CNI policy status / agent health | Controller/agent state and effective rules (plugin-dependent) | Vendor-specific format |
| CNI flow logs / eBPF telemetry | Source/destination identities, allow/drop verdicts | Not all plugins store identical fields |
| Node firewall / iptables / nftables | Packet counters and host-path decisions | Some flows traverse separate eBPF hooks |
| VPC flow logs | Network traffic across cloud interfaces | May miss node-local flows or use sampling |
| Proxy / service mesh telemetry | TLS peers, routes, HTTP status, retries | Misses paths bypassing the proxy |
| App/DB logs | Authentication/authorization, business outcomes | TCP timeout does not mean authz failed |
| Kubernetes audit | Who created/updated/deleted policies/Pods/namespaces | Does not capture data-plane packets |

### Illustrative Event Schema

```json
{
  "event_time": "2026-11-28T09:00:00Z",
  "cluster": "lab-cluster",
  "source_namespace": "edge",
  "source_pod": "gateway-demo",
  "destination_namespace": "payments",
  "destination_pod": "payments-api-demo",
  "source_ip": "10.244.1.10",
  "destination_ip": "10.244.2.15",
  "destination_port": 8443,
  "protocol": "TCP",
  "address_family": "IPv4",
  "policy_verdict": "allow",
  "policy_source": "CNI datapath demo",
  "request_id": "k8s-np-004"
}
```

This is **synthetic data**, not a standard NetworkPolicy or CNI schema. Never record user secrets or sensitive URL queries in flow logs. An L3/L4 `allow` verdict must never be interpreted as granted API permission.

### Useful Metrics

- Count of Pods/namespaces with bidirectional default-deny and count of policy exceptions.
- Percentage of egress from sensitive workloads targeting approved destination classes.
- Deny events targeting metadata, node admin, data zones, and unknown external IPs.
- NetworkPolicy mutations and Pod/namespace label drift.
- Count of policies with broad peers (`namespaceSelector: {}`, `ipBlock 0.0.0.0/0`).
- CNI agent health, flow-logging coverage, and policy sync latency.
- Post-rollout application errors, DNS success rates, and business transaction success.
- Network reachability test PASS/FAIL by namespace, workload, and address family.

## 30. Troubleshooting: Pod-to-Pod Connectivity Failure

When requests time out or are refused, never assume immediately that "NetworkPolicy blocked it."

### Layer-by-Layer Procedure

1. **Pod lifecycle:** Are Pods Running/Ready? Right namespaces and labels?
2. **Service discovery:** What does the DNS name resolve to? Does ClusterIP/EndpointSlice have healthy endpoints?
3. **Source and destination:** Exactly which Pod B, port, and protocol is Pod A calling?
4. **NetworkPolicy isolation:** Are source egress and destination ingress isolated?
5. **Selector evaluation:** Which policy objects select each Pod, and what are the namespace labels?
6. **CNI enforcement:** Are controllers/agents programming rules? What do error logs/counters show?
7. **NAT/Service path:** Does traffic hit a direct Pod IP or go via Service VIP/NodePort?
8. **Host/network firewalls:** Are host/VPC/routes dropping packets? Is IPv6 behaving differently?
9. **Transport:** Does TCP connect time out or refuse? Does TLS handshake fail?
10. **Application authorization:** HTTP 401/403, DB access denied, or gRPC permission denied?

### Symptoms and Interpretations

| Symptom | Possible Cause |
|---|---|
| DNS fails to resolve | Missing DNS egress allow, broken DNS service, or wrong name |
| DNS resolves, TCP times out | CNI/network firewall drop, bad route, target unreachable |
| TCP connection refused | No listener or target actively rejecting; not necessarily NetworkPolicy |
| TLS handshake failed | Certificate/SNI/CA/cipher/mTLS mismatch |
| HTTP 401/403 | Reached the app; identity or authorization rejected it |
| Fails on only one node | CNI agent, node firewall, labels, or routes differ |
| Pod IP works, ClusterIP fails | Inspect Service/EndpointSlice/NAT path |
| Only IPv6 fails | IPv6 listener, routes, policy, or CNI support differs |
| Fails only after policy deploy | Diff selectors, `policyTypes`, ports, DNS egress, additive policies |

**Proper investigation:** Correlate client logs, CNI/flow verdicts, effective policies, server-side logs, and change timestamps. Never temporarily open `allow-all` on sensitive services before understanding the impact scope.

## 31. Safe, Read-Only Inspection Commands

Run in **authorized namespaces/clusters**. These commands inspect objects and labels without generating attack traffic.

```bash
# View all NetworkPolicies (may require cluster-scoped permissions).
kubectl get networkpolicy -A

# View policies in an authorized namespace.
kubectl get networkpolicy -n payments
kubectl describe networkpolicy payments-api-from-gateway -n payments

# Check Pod labels in source and destination namespaces.
kubectl get pods -n edge --show-labels
kubectl get pods -n payments --show-labels

# Check namespace labels for namespaceSelector matching.
kubectl get namespaces --show-labels

# Check destination Service/EndpointSlices.
kubectl get svc -n payments
kubectl get endpointslices -n payments

# Check workload network mode from Pod spec.
kubectl get pod payments-api-demo -n payments \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}'
```

**Resource names in examples are hypothetical and do not necessarily exist in your cluster.** Never dump secrets, extract full environment variables, or alter firewalls just to debug traffic.

### Controlled Connectivity Testing

- Use **test Pods** managed by the operations team in **lab/staging**.
- Run positive tests from an authorized gateway identity to a mock API and record the response.
- Run negative tests from an unauthorized Pod to the same mock API; confirm the CNI verdict.
- Never use production admin APIs or cloud metadata as test targets.
- If lacking permission to deploy test Pods, use pre-existing test environments/services.
- Test both IPv4 and IPv6 when dual-stack is enabled.
- Avoid UDP floods or port scans; send only a few bounded requests.

**A single timeout does not prove a policy is blocking properly:** tests require a **positive control** proving the backend is listening, a verified network path, and a CNI deny verdict where available.

## 32. Safe Rollout: Phased Namespace Default Deny

An aggressive default-deny rollout can break DNS, service discovery, third-party integrations, monitoring, and even readiness paths. Plan carefully.

### Phase 1 — Inventory

- List namespaces, Pods, labels, Services, egress destinations, and node-local dependencies.
- Map application↔database, API↔gateway, observability, DNS, and SaaS flows.
- Confirm CNI version and node pools/OSes.
- Document a matrix of business flows and security invariants.

### Phase 2 — Policy Design

- Select stable labels for sources/targets and govern label permissions.
- Design default deny per namespace/role.
- Author **minimal** allow rules for required traffic.
- Verify selector AND/OR semantics; split rules when source–port pairs differ.
- Do not use broad `ipBlock` rules in place of Pod/namespace identity.
- Account separately for DNS, node-local, and cloud endpoints.

### Phase 3 — Staging and Testing

- Run positive/negative tests from the **exact source Pods** and destinations.
- Compare source IP/NAT paths across Services and Ingresses.
- Check `hostNetwork`/node exceptions and IPv6.
- Confirm mTLS/authz remain intact and flow logs capture verdicts.
- Test Pod restarts, node migrations, CNI upgrades, and proxy failovers where applicable.

### Phase 4 — Canary

- Apply to non-disruptive test workloads or a canary namespace.
- Watch p95/p99 latency, error rates, DNS resolution, and policy drops.
- Separate real policy blocks from certificate, Service endpoint, or app bugs.
- Require change approval and rollback to a **verified safe policy**.

### Phase 5 — Enforce and Maintain

- Expand default deny to approved scope.
- Enforce CI/admission/GitOps checks to prevent drift and broad allow rules.
- Periodically verify labels, Services, CNI agent health, and flows.
- Prune exceptions whenever dependencies change or services are retired.

**Rollback must never mean "open the Internet/cluster to all Pods."** During an incident, restore a narrow allow rule or previously approved policy revision with expiry and audit rather than stripping all isolation uncontrollably.

## 33. Incident Response: Detecting Cluster Lateral Movement

### Indicators

- A public-facing Pod initiates connections to database/admin Pods with which it has no dependency.
- Bursts of denied connections across private IPs/ports following a web app request.
- A tenant namespace alters labels to mimic a "trusted" namespace and inherit an allow rule.
- An unexpected NodePort/LoadBalancer is created alongside the API gateway.
- Abnormal egress spikes to cloud metadata, the Kubernetes API, or remote VPCs.
- NetworkPolicies are deleted or an `allow-all` policy is added out of process.
- A CNI policy agent falls out of sync on a node, creating an enforcement gap.

### Investigation Procedure

1. Gather timelines of Pod/network policy changes and CNI status.
2. Identify the source Pod, namespace, node, service account, image/version, and actual destination.
3. Correlate CNI flows, host/firewall logs, Kubernetes audit logs, and app/DB auth logs.
4. Distinguish **connection attempt**, **permitted packet**, **service interaction**, and **confirmed business impact**.
5. If risk is ongoing, restrict affected workload ingress/egress via approved change; isolate workloads/credentials per playbook.
6. Preserve evidence; avoid deleting Pods or logs before collecting forensic artifacts when operationally safe.
7. Remediate root cause: overly broad selector, missing CNI enforcement, host bypass, token/RBAC abuse, or weak app authorization.
8. Add regression tests and re-verify multi-node/IPv6/DR paths.

**A DB connection permitted by NetworkPolicy does not prove unauthorized DB reads occurred.** Check auth logs, query logs, and business context before concluding impact.

## 34. STRIDE Threat Modeling for NetworkPolicy

| STRIDE | Scenario | Controls |
|---|---|---|
| **Spoofing** | Pod in another namespace sets labels to match a trusted source; backend trusts Pod IP | RBAC/admission for labels, mTLS identity, app authz |
| **Tampering** | Attacker with Kubernetes API permissions edits policies to widen egress | Least-privilege RBAC, GitOps review, audit, drift detection |
| **Repudiation** | Unknown who added `allow-all`; no flow verdict recorded | Kubernetes audit, policy versions/change IDs, CNI logs |
| **Information Disclosure** | Compromised Pod connects to DB, secrets service, or cloud metadata | Default deny, segmentation, IAM, and DB authz |
| **Denial of Service** | Faulty policy blocks DNS or core dependencies causing outage; or Pod floods service | Staged rollouts, quotas, rate limits, monitoring |
| **Elevation of Privilege** | Workload reaches Kubernetes API/kubelet using an over-privileged credential | RBAC, workload identity, host firewalls, token scoping |

### Sample Threat Statement

> A multi-tenant cluster applies default-deny ingress to `payments-api`, yet the allow rule selects namespaces via `security-zone=trusted`. If tenants can modify their own namespace labels, a tenant can join the trusted source set and open TCP connections to `payments-api`. NetworkPolicy inspects only labels/networking, not business identity. Mitigate by restricting namespace label permissions, using platform-managed selectors, mTLS service identity, API authorization, and auditing.

**Key takeaway:** NetworkPolicy limits **reachability**, while **cryptographic identity and business permissions** must be governed independently.

## 35. Real-World Scenarios: Design Lessons

### Case A — Default Deny Breaks DNS

**Hypothetical scenario:** Operations deploys default-deny egress in namespace `payments`. Post-rollout, API Pods keep running yet fail to resolve database and SaaS names.

**Root cause:** Traffic to the DNS resolver wasn't allowed, or CoreDNS/NodeLocal DNSCache uses a topology different from what was assumed.

**Remediation:**

1. Identify the Pods' actual resolver, CNI agent, and Service/Pod endpoints.
2. Write a narrow allow rule matching the real DNS path, permitting UDP/TCP as needed.
3. Run positive DNS tests and negative out-of-scope egress tests.
4. Inspect CNI flow logs; never open `0.0.0.0/0` just to "make DNS work."
5. Add DNS to the dependency inventory and CI tests.

**Lesson:** DNS is a foundational dependency; default deny must be paired with an **outbound flow map**.

### Case B — Wrong Hyphen Turns AND into OR

**Hypothetical scenario:** An API intends to allow only frontend Pods in namespace `edge` on TCP 8443. The manifest accidentally puts `namespaceSelector` and `podSelector` as **two separate items** in `from`.

**Impact:** The policy permits all Pods in `edge` OR frontend Pods in the current namespace—far broader than intended.

**Remediation:** Combine both selectors in **one peer entry**, add static validation and negative tests with unlabeled Pods, and restrict who can label namespaces.

**Lesson:** Valid YAML does not mean valid **security semantics**.

### Case C — Pod Still Reaches Node Management Despite Default Deny

**Hypothetical scenario:** A Pod under ingress/egress default deny still reaches a node-local endpoint. Admins assumed standard NetworkPolicy covers all node traffic.

**Analysis:** Inspect CNI-specific host policies, local-node traffic semantics, `hostNetwork` flags, node listeners, and host firewalls. Do not conclude "Kubernetes is insecure" or "CNI is broken" before tracing the real datapath.

**Remediation:** Isolate node management in its own zone, block via host/CNI host policies, enforce strong authz, and test across all node pools. Never target production node management for unapproved testing.

**Lesson:** Pod NetworkPolicy **does not replace host firewalls**.

### Case D — NodePort Bypasses Ingress/WAF

**Hypothetical scenario:** A team creates a `NodePort` Service in a production namespace while debugging. The API was meant to accept traffic solely via a WAF-protected Ingress, yet node addresses expose another route.

**Remediation:** Enforce admission policies restricting NodePort/LoadBalancer, audit cloud firewalls, restrict sources, and keep API authz; test bypass routes from authorized networks per scope. Never rely on a single WAF when direct service exposure exists.

**Lesson:** Audit **all ingress paths**, not just Pod selectors.

## 36. Gherkin — NetworkPolicy Test Scenarios

These tests target **authorized lab/staging environments** and mock services; they are not meant for probing third-party clusters.

```gherkin
Feature: Kubernetes NetworkPolicy preserves least-privilege connectivity

  Scenario: Default deny isolates ingress and egress
    Given a namespace has an enforced default-deny policy for both directions
    And no other NetworkPolicy allows the tested flow
    When an unapproved Pod attempts a connection to a protected Pod
    Then the connection is denied in the enforced policy scope
    And a policy drop verdict is recorded when supported by the CNI

  Scenario: Approved gateway reaches payments API only on its port
    Given the payments API ingress permits approved gateway Pods from the edge namespace
    When the gateway connects to TCP 8443
    Then the connection is allowed by network policy
    And application authentication and authorization remain required

  Scenario: Another namespace cannot claim gateway privileges
    Given a tenant namespace is not authorized for the gateway selector
    When a Pod in that namespace connects to the payments API
    Then the ingress policy does not permit that connection
    And unauthorized namespace labeling is prevented by administrative controls

  Scenario: AND selector is not silently changed into OR
    Given a rule requires both a matching namespace and Pod label
    When a Pod matches only one of the two selectors
    Then that peer is not allowed by the intended rule
    And the rule structure is checked during configuration review

  Scenario: Two policies combine additively
    Given a protected Pod is selected by two ingress NetworkPolicies
    And one policy allows a specific monitoring Pod
    When that monitoring Pod connects to its approved port
    Then the connection is allowed by the union of rules
    And a separate empty deny policy does not override the explicit allow

  Scenario: DNS remains available only to the approved resolver
    Given a workload is isolated for egress
    And a narrow DNS allow rule matches the configured DNS path
    When the workload resolves an approved service name
    Then the DNS query succeeds
    And queries to an unauthorized resolver remain restricted where enforced

  Scenario: API cannot reach the database unless egress and ingress permit it
    Given the API and database Pods are isolated in their relevant directions
    When only the API egress rule allows TCP 5432
    Then the database ingress remains restricted until separately allowed
    And DB credentials are still required even after connection succeeds

  Scenario: Special node-local paths have compensating host controls
    Given an untrusted Pod is not authorized to access node management
    And standard NetworkPolicy may not isolate all local-node traffic
    When the Pod attempts to reach a mock node management endpoint
    Then the host or CNI node policy blocks the unauthorized connection
    And the enforcement boundary is recorded in evidence

  Scenario: IPv6 cannot bypass policy enforced for IPv4
    Given a cluster supports both IPv4 and IPv6 traffic
    When an unapproved Pod connects to a protected destination over either family
    Then effective network controls deny the unauthorized paths
    And IPv4-only tests are not accepted as complete coverage

  Scenario: Proxy and WAF are not bypassed by a new Service
    Given an API must be exposed only through an approved gateway
    When an unapproved Service of type NodePort is proposed
    Then admission or governance controls reject or flag the exposure
    And the API still requires application authorization

  Scenario: Policy rollout preserves business transactions
    Given a canary namespace has an approved flow matrix
    When default deny and narrow allow policies are deployed
    Then all positive connectivity cases succeed
    And all negative cases fail by intended controls
    And the application error budget remains within the approved threshold

  Scenario: CNI policy enforcement is verified, not assumed
    Given the API server accepts a valid NetworkPolicy object
    When a negative test is executed from an unapproved source
    Then the actual CNI datapath behavior is checked
    And API acceptance alone is not counted as proof of enforcement
```

### PASS Criteria

- Namespace and Pod selectors match sources/destinations accurately under AND/OR.
- Default-deny policy takes effect when **no other allow rules exist**.
- Source egress and destination ingress are tested independently.
- DNS, database, gateway, and metrics are allowed on exact ports; valid app flows work.
- Direct node/host paths have verified **compensating controls**.
- Service exposure, IPv4/IPv6, NAT, and proxy routes introduce no bypasses.
- Tests include CNI/host/app evidence, not merely TCP timeouts.
- Policies are never loosened with allow-all rules to mask bugs.

## 37. Common Misconceptions

**"Simply creating a NetworkPolicy blocks traffic."** False. The CNI must enforce it; the API server only stores the resource.

**"A default-deny policy always overrides other allow rules."** False. Standard NetworkPolicy uses **additive union**, with no deny-override priority.

**"No NetworkPolicy means Kubernetes denies traffic by default."** False for standard NetworkPolicy; traffic is unisolated by this API alone, though another CNI/firewall may block it.

**"`podSelector` selects Pods in all namespaces."** False. `spec.podSelector` selects Pods **in the policy's own namespace**.

**"`namespaceSelector` checks user permissions in IAM."** False. It selects **namespace labels**, not certificates or SSO identities.

**"Two `namespaceSelector` and `podSelector` items in `from` mean AND."** False. Two separate peer items mean **OR**; AND happens when both reside in one peer item.

**"Adding `ingress: - {}` is identical to `ingress: []`."** False. An empty rule allows all ingress within the rule's scope; an empty list allows nothing.

**"Allowing source Pod egress means the destination Pod always receives it."** False if the destination Pod is ingress-isolated.

**"NetworkPolicy blocks return packets unless a reverse rule exists."** Not how reply traffic works for permitted connections; stateful datapath tracking has its own semantics.

**"`ipBlock` is the best way to select internal Pods."** Generally false. Pod IPs are dynamic and Services use NAT; selectors are usually better.

**"NetworkPolicy understands SaaS DNS hostnames."** The standard API has no FQDN allow rules.

**"Allowing TCP 443 guarantees HTTPS goes safely to the intended destination."** False. NetworkPolicy does not check hostnames, TLS certificates, URLs, or tokens.

**"A policy selecting CoreDNS Pods automatically covers all DNS modes."** False. NodeLocal DNSCache and other datapaths must be checked per cluster.

**"Default-deny Pod egress always blocks node-local metadata/kubelet."** Cannot be assumed; host/node controls and CNI testing are required.

**"`hostNetwork` Pods have the exact same isolation as standard Pods."** Not by default; the host namespace alters trust boundaries.

**"NetworkPolicy protects NodePort/LoadBalancer from the Internet in place of cloud firewalls."** False. Exposure, cloud, and node layers must be checked separately.

**"One TCP timeout proves the rule blocked it properly."** False. DNS, routing, missing listeners, TLS, or other network errors can also cause timeouts.

**"NetworkPolicy replaces mTLS and API authorization."** False. Network reachability differs from peer identity and resource permissions.

**"NetworkPolicy only needs to be written when creating a namespace."** False. Deployments, labels, CNI upgrades, service topologies, and IAM evolve over time.

## 38. Kubernetes NetworkPolicy Deployment Checklist

- [ ] Inventoried namespace/Pod labels, Services, Gateways/Ingresses, DNS, host services, and egress dependencies.
- [ ] Confirmed the CNI actually **supports and enforces** NetworkPolicy on all relevant node pools/OSes.
- [ ] Defined threat model across east–west, north–south, egress, and node/control-plane paths.
- [ ] Sensitive namespaces enforce properly scoped default-deny ingress/egress baselines.
- [ ] Minimal allow rules cover business traffic, DNS, telemetry, and SaaS integrations.
- [ ] No broad allow-all policies defeat the default-deny baseline.
- [ ] Reviewed `policyTypes`, `ingress: []` vs. `ingress: - {}`, and egress equivalents.
- [ ] Verified selector AND/OR logic and YAML indentation via code review and automated tests.
- [ ] Namespace labels used for trusted zones are protected by RBAC/admission.
- [ ] Sensitive Pod labels cannot be self-assigned by untrusted tenant workloads.
- [ ] Namespaced policies match intended Pods; tests cover Deployment label updates.
- [ ] Both source egress **and** destination ingress are checked when both sides are isolated.
- [ ] Rules do not accidentally open all ports to all peers via merged peer/port lists.
- [ ] DNS policies match CoreDNS/NodeLocal DNSCache and permit UDP/TCP as needed.
- [ ] Service DNS, ClusterIP/EndpointSlices, and NAT paths are tested on the live CNI.
- [ ] `ipBlock`/`except` are used only where appropriate, never relying on dynamic Pod IPs.
- [ ] IPv4/IPv6/dual-stack and non-TCP paths are evaluated.
- [ ] Node-local, `hostNetwork`, kubelet, and metadata endpoints are protected by host/CNI node policies and IAM.
- [ ] `hostPort`, NodePort, LoadBalancer, and `hostNetwork` are governed via admission/policy.
- [ ] Cloud/VPC firewalls, VPN/peering, and external endpoints introduce no unintended bypass paths.
- [ ] Service mesh mTLS and app authorization still enforce after network allows.
- [ ] Internet egress traverses brokers/FQDN policies where needed, never blanket TCP/443 allows.
- [ ] Positive and negative connectivity tests exist for all critical flows.
- [ ] Deny tests record **CNI verdicts/flow evidence**, not timeouts alone.
- [ ] CNI agent health, policy sync, and logging coverage are monitored.
- [ ] Auditing tracks changes to NetworkPolicies, namespace labels, Service types, and Pod security fields.
- [ ] Rollouts use staging/canary, safe rollbacks, and business-metric monitoring.
- [ ] Production metadata or host admin services are never used as unapproved test targets.
- [ ] Every exception has an owner, justification, scope, expiration, and approver.
- [ ] Runbooks cover DNS, routing, NAT, TLS, and app authz failures.
- [ ] Re-tests run after cluster/CNI upgrades, node image updates, LB/Ingress changes, or topology shifts.

## 39. Conclusion and References

**Kubernetes NetworkPolicy** is a foundational tool for **limiting Pod reachability under least privilege**. Using it accurately depends on understanding **namespace-scoped Pod selection**, **ingress/egress isolation**, **additive allow semantics**, **selector AND/OR logic**, and the requirement that **the CNI must enforce** the rules.

A default-deny configuration is only the starting point. Protecting real applications requires deliberately permitting **gateway→API, API→database, DNS, service-to-service, and outbound integrations**, while auditing **Service NAT, NodePort/`hostNetwork`, node-local/metadata paths, IPv4/IPv6, cloud firewalls, and service meshes**. For sensitive assets, NetworkPolicy never replaces **TLS/mTLS, IAM/RBAC, WAF, IDS/IPS, API authorization, or data security**.

**The value of NetworkPolicy lies in provably blocked unauthorized paths and reliably working legitimate paths**, even across node restarts, Pod migrations, DNS changes, and CNI upgrades. Manage policies as code with peer review, positive/negative testing, and runtime enforcement monitoring.

### Further Reading

- **Kubernetes documentation — Network Policies:** resource specification, selectors, `policyTypes`, ingress/egress, default deny, limitations, and policy behavior.
- **Kubernetes documentation — Services, EndpointSlices, DNS for Services and Pods:** Service routing, discovery, and backend selection.
- **Kubernetes documentation — Pod Security Standards, RBAC, Admission Controllers:** governing `hostNetwork`, labels, namespace ownership, and policy modification rights.
- **Kubernetes Gateway API / Ingress documentation:** external HTTP/HTTPS exposure paths.
- **Container Network Interface (CNI) specification and active plugin docs:** policy enforcement, datapath, node/host traffic, and flow visibility.
- **NIST SP 800-190 — Application Container Security Guide:** container/host isolation and network segmentation.
- **NIST SP 800-207 — Zero Trust Architecture:** identity and resource authorization beyond network reachability.
- **OWASP Kubernetes Security Cheat Sheet** and **OWASP SSRF Prevention Cheat Sheet:** workload hardening and egress controls.
- **RFC 1918**, **RFC 4193**, **IANA Special-Purpose Address Registries:** address-space classification in egress policies.
- **RFC 8446 — TLS 1.3:** channel protection and peer identity in service-to-service traffic.

**Implementation note:** Behaviors at host/node boundaries, Service NAT, SCTP/`endPort`, dual-stack, `hostNetwork`, and metadata traffic **depend on the CNI, cloud provider, and Kubernetes version**. Verify against your running version's documentation and test directly in authorized environments rather than treating valid YAML as final proof of security.
