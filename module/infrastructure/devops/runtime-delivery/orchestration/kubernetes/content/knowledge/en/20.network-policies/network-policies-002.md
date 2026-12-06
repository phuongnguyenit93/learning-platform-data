# Prerequisites for CNI Enforcement of NetworkPolicy

> **Chapter:** NetworkPolicy  
> **Context:** Kubernetes allows operators to declare intent to restrict network flows between Pods and with external endpoints. However, successfully creating a `NetworkPolicy` resource on the API server **does not mean traffic is blocked**. Allowing/blocking packets requires a **dataplane that supports and enforces NetworkPolicy**, typically handled by the CNI plugin, a network policy agent, or a provider-integrated networking solution. This lesson thoroughly analyzes the contract between the Kubernetes API, CNI, kube-proxy/Service, and network policies; walks through a hands-on lab verifying *before policy → after policy → remove policy*, along with edge cases and a safe operations runbook.

## Learning objectives

After completing this lesson, you can:

1. Explain why the Kubernetes **NetworkPolicy API** and the **dataplane's enforcement capability** are two distinct components.
2. Identify the conditions for a cluster to enforce NetworkPolicy: a supporting plugin, healthy controller/agent, policies reaching the target node, supported features/traffic paths, and no bypass configurations.
3. Distinguish **Ingress** and **Egress** policies for Pods, without confusing the `Ingress` networking resource for HTTP edge routing with `NetworkPolicy.spec.ingress`.
4. Understand *default allow*, when a Pod becomes *isolated*, **additive allow** union rules, and bidirectional flow acceptance conditions.
5. Read `podSelector`, `namespaceSelector`, `ipBlock`, `ports`, `protocol`, `policyTypes`, and namespace scoping accurately.
6. Practice verifying whether the CNI **actually blocks** traffic using a server Pod, an allowed client Pod, and a denied client Pod.
7. Distinguish test results across **DNS**, **Service ClusterIP**, and **direct Pod IP**, avoiding misinterpreting Service/DNS failures as proof of proper policy blocking.
8. Understand CNI-specific exceptions/differences: `hostNetwork`, node-local traffic, NAT, `NodePort`, `LoadBalancer`, SCTP, named ports, Windows, IPv6, and policies outside the standard Kubernetes API.
9. Diagnose cases where `kubectl apply` succeeds yet traffic still passes, or traffic is unexpectedly blocked, using Events, Pod labels, NetworkPolicy selectors, agent health, and packet-flow evidence.
10. Design *least privilege* rollouts, default-deny, DNS/egress exceptions, observability, rollback, and separation of responsibilities across application, platform, and security teams.

---

## 1. NetworkPolicy is a declarative contract, not an automatic firewall

Consider this YAML:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only
  namespace: demo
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
              role: trusted-client
      ports:
        - protocol: TCP
          port: 8080
```

The Kubernetes API server can accept this resource. It means: **Pods with `app=api` in the `demo` namespace may only receive ingress connections allowed by policies**, according to the standard rule set and network model exceptions. But who enforces it?

- **API server:** stores the NetworkPolicy object and performs standard validation.
- **Scheduler:** picks a node for the Pod based on scheduling constraints; it is not the primary firewall engine for NetworkPolicy.
- **kubelet/container runtime:** creates Pods and invokes the CNI during network setup.
- **CNI/plugin, policy controller/agent, or provider-managed network dataplane:** watches policies/endpoints, resolves selectors, and programs the appropriate filtering/forwarding rules.
- **kube-proxy or alternative Service dataplane:** handles Service routing/load balancing; **kube-proxy itself is not considered a standard NetworkPolicy implementation**.
- **Application:** listens on the actual TCP/UDP port; readiness, auth, and TLS are separate concerns.

```mermaid
flowchart TD
    YAML["NetworkPolicy manifest"] --> API["kube-apiserver"]
    API --> STORE["Store NetworkPolicy object"]
    STORE --> CTRL["Policy-aware CNI/controller/agent"]
    CTRL --> MAP["Resolve Pod/Namespace labels, IPs, ports"]
    MAP --> RULE["Program dataplane: eBPF / iptables / OVS / platform rules..."]
    RULE --> PACKET{"Pod ↔ Pod / external packet"}
    PACKET -->|"Allowed"| DEST["Reaches endpoint if routing/app healthy"]
    PACKET -->|"Dropped/rejected"| BLOCK["Traffic does not reach destination"]
    STORE -. "Object existence alone does not prove enforcement" .-> PACKET
```

**Core message:** `kubectl apply -f networkpolicy.yaml` returning `created` or `configured` only proves the API stored the desired state. A CNI that does not support NetworkPolicy may **ignore** the entire policy, leaving traffic flowing as before.

### 1.1. Why does Kubernetes separate the policy API from the dataplane?

Kubernetes defines common resources and semantics, without mandating that every cluster use the same packet-forwarding mechanism. Platforms may use:

- Linux **iptables/nftables** or related kernel rules.
- **eBPF** at hook points programmed by the CNI.
- **Open vSwitch (OVS)** or virtual switching.
- **Cloud network security controls** via provider integration.
- Multiple components coordinating across CNI routing, policy engine, and network proxy.

These options provide flexibility, but also require practitioners to **verify support for the exact implementation/version/traffic path**, rather than just checking `kubectl get networkpolicy`.

### 1.2. A CNI assigning Pod IPs does not mean it supports NetworkPolicy

A CNI can be very good at:

```text
Create veth/interface → assign Pod IP → create routes → Pod-to-Pod connectivity
```

yet **lack** a component that watches `NetworkPolicy` and programs firewall rules. The NetworkPolicy resource is still accepted by the API server because the API and dataplane are separate components.

Some clusters use **CNI chaining**: component A sets up Pod networking, component B enforces policy. Some cloud providers have a separate policy addon that must be installed. Therefore, the accurate question is not just “what CNI name does the cluster use?”, but **“which dataplane is enforcing Kubernetes NetworkPolicy, on which nodes/Pods/traffic paths?”**

### 1.3. It is a namespaced resource

`NetworkPolicy` belongs to a namespace, and `spec.podSelector` selects **Pods in the same namespace as the policy itself**.

Example:

```yaml
metadata:
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: api
```

Only `app=api` Pods in the `payments` namespace are **directly protected** by this policy. The `from`/`to` fields can reference Pods from other namespaces using `namespaceSelector`, but that **does not turn the policy into a cluster-scoped resource**.

---

## 2. Three minimum conditions to expect a policy to take effect

### 2.1. Condition A — A network implementation supports policy

Check the documentation and specific configuration of the CNI/provider:

- Does the CNI/agent support **Kubernetes NetworkPolicy v1**?
- Does it support both **Ingress** and **Egress**, or only a subset?
- Does the node class/OS in use support it?
- Are policies synced to the nodes running the protected Pods?
- Are traffic paths through Service, NodePort, LoadBalancer, `hostNetwork`, and IPv6 within the documented enforcement scope?
- Does a feature flag, DaemonSet agent, or separate network-policy addon need to be enabled?

Do not assume “installing Kubernetes gives NetworkPolicy enforcement by default.” Many environments require configuring an appropriate plugin.

### 2.2. Condition B — The policy selects the right Pods and flows

Even a perfectly functioning CNI **will not block** if the policy does not select the target Pod or if you test the wrong traffic direction.

Example:

```yaml
spec:
  podSelector:
    matchLabels:
      app: checkout
```

If the actual Pod has the label `app: payment`, the policy does not protect that Pod. If the policy only has `policyTypes: [Ingress]`, it **does not automatically restrict egress** for those Pods.

Thus, a failed test where “the request still succeeds” can be caused by **selector/scope**, not necessarily a lack of CNI support.

### 2.3. Condition C — The dataplane has reconciled and the test reflects the actual network path

Even when the CNI supports it:

- The NetworkPolicy controller/agent might be failing, NotReady, or out of sync.
- New Pods may not yet have stable IPs/connectivity.
- Endpoint labels may have changed and propagation may still be in progress.
- Existing TCP connections may persist; the policy engine does not necessarily cut already established connections immediately.
- Traffic might travel through node/hostNetwork, NAT, LB, or an alternate interface not handled by the policy implementation as you expect.
- **Another** policy might allow the flow because NetworkPolicy has **additive allow semantics**.

**Verification requires two parts:** semantically correct configuration *and* traffic-level observation from the right source to the right destination after the controller has synced.

### 2.4. Multi-layer evidence checklist

| Evidence | Proves enforcement? | Notes |
| --- | --- | --- |
| `kubectl apply` succeeds | **No** | Only proves the API accepted it |
| `kubectl get networkpolicy` shows object | **No** | Object may be ignored by the CNI |
| CNI DaemonSet exists | **Insufficient** | Might only handle routing/IPAM |
| CNI release notes state NP support | **Insufficient for a specific cluster** | Must check config/version/path |
| Controller/agent Pods Ready | **One signal** | Does not prove policy has right selector |
| Pod selected + expected rule | **One condition** | Could still have other policies/NAT/hostNetwork |
| New connection blocked after policy | **Real evidence for that flow** | Requires positive control and baseline |
| Remove policy, connection recovers | **Stronger evidence** | Rules out dead app/backend/DNS |
| CNI flow logs/verdicts | **Very helpful support** | Names/logs depend on implementation |
| Tested across nodes/IPv4/IPv6/paths | **Coverage evidence** | Still does not replace a full security audit |

---

## 3. Distinguishing NetworkPolicy ingress/egress from HTTP Ingress resource

Two similarly named terms with different functions:

| Name | API Type | Function |
| --- | --- | --- |
| `Ingress` | `networking.k8s.io/v1`, `kind: Ingress` | Routes HTTP/HTTPS from the edge to a Service |
| `NetworkPolicy.spec.ingress` | Field of `kind: NetworkPolicy` | Allows **incoming connections** to selected Pods |
| `NetworkPolicy.spec.egress` | Field of `kind: NetworkPolicy` | Allows **outgoing connections** from selected Pods |
| `Gateway`/`HTTPRoute` | Gateway API | Manages listeners and routing to backends |
| Service `ClusterIP` | Core API Service | Virtual IP and backend selection |

An Ingress rule opening an HTTPS route to a backend **does not automatically write a NetworkPolicy ingress allow** for the Pod. If the backend has default-deny ingress, you must allow the exact **source seen by the CNI**, such as the ingress controller Pod's namespace/labels or the source path determined by the implementation. You may need to observe SNAT and `externalTrafficPolicy`.

Similarly, NetworkPolicy does not allocate a LoadBalancer IP, terminate TLS, or select HTTP routes by path.

---

## 4. Default allow: initial state when no policy selects a Pod

Under Kubernetes NetworkPolicy semantics, a Pod **not selected by any ingress policy** is normally *non-isolated for ingress* and can receive ingress traffic as far as this layer's network policy is concerned. A Pod **not selected by any egress policy** is normally *non-isolated for egress*.

That **does not mean every packet is guaranteed to reach the destination**: there may still be provider-extended NetworkPolicies, node firewalls, security groups, other NetworkPolicies, non-core policy controllers, policies from other namespaces affecting peers, routing, Service endpoints, and app readiness.

### 4.1. Example of a namespace without NetworkPolicy

```text
Pod client-a → Pod server
Pod client-b → Pod server

If no NetworkPolicy selects server for ingress
  → NetworkPolicy API has not placed ingress restrictions on server.
```

If both paths work, that is **baseline connectivity**. A baseline is necessary to avoid confusing a `timeout` due to broken DNS/Service with a `timeout` caused by policy.

### 4.2. Isolation begins when a policy selects the Pod in that direction

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-api-ingress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
```

Intended result: `app=api` Pods are **ingress-isolated**, and no rules allow incoming Pod traffic under standard Kubernetes policy, aside from exceptions/node traffic that the implementation may handle separately.

`ingress: []` is an **empty allowlist**, not “unrestricted.”

### 4.3. Separate egress

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-api-egress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress: []
```

Selected Pods are **egress-isolated**. This policy does not automatically restrict ingress.

**Key point:** Ingress isolation and egress isolation are evaluated **independently**. A policy selecting a Pod for Ingress does not automatically strip that Pod's egress under standard semantics.

### 4.4. What happens when `policyTypes` is omitted?

Kubernetes infers `policyTypes` from the rules:

- Usually includes **Ingress** by default if omitted.
- Includes **Egress** when egress rules are present and `policyTypes` is omitted.

However, for default-deny policies, you should **declare it explicitly**:

```yaml
policyTypes:
  - Ingress
  - Egress
ingress: []
egress: []
```

To avoid a manifest being misread, do not rely on field inference for sensitive policies.

---

## 5. Additive allow: no standard “deny rule” in NetworkPolicy v1

### 5.1. Policies add **allow** permissions, not overwrite

Suppose a server is selected by two NetworkPolicies:

```text
Policy A: allows source role=frontend to TCP 8080
Policy B: allows source role=monitor to TCP 9090
```

Standard Kubernetes NetworkPolicy uses the **union of allowed connections**. Policy B **does not cancel** the permission granted by Policy A. There is no `action: Deny` field in the standard NetworkPolicy API.

Therefore, a policy named `default-deny` **does not beat** another policy allowing matching traffic. It creates an isolated state with an **initially** empty allow set; other allow policies still open their declared flows.

### 5.2. Multiple rules in one policy are also additive

Example:

```yaml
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - podSelector:
            matchLabels:
              role: monitoring
      ports:
        - protocol: TCP
          port: 9090
```

Pod `app=api` can receive connections from frontend to 8080 **or** monitoring to 9090 (assuming no other policy blocks the outbound side and the network path works). Do not interpret the two rules as conditions that must both be true on **one** packet.

### 5.3. Both sides' egress + ingress must allow

Suppose Pod A calls Pod B:

```text
A ──TCP:8080──> B
```

For a new connection to be allowed by NetworkPolicy under the Pod-to-Pod model:

1. **A's egress**: A is not egress-isolated, **or** has a matching egress allow rule.
2. **B's ingress**: B is not ingress-isolated, **or** has a matching ingress allow rule.

```mermaid
flowchart LR
    A["Pod A: request sender"] --> EA{"A egress allowed?"}
    EA -->|No| X["Blocked by policy"]
    EA -->|Yes| IB{"B ingress allowed?"}
    IB -->|No| X
    IB -->|Yes| OK["Connection may proceed if routing/app work"]
```

Opening B's ingress alone is insufficient if A is under default-deny egress. Conversely, allowing A's egress cannot bypass B's default-deny ingress.

### 5.4. Return traffic and stateful tracking

Many NetworkPolicy implementations are **stateful** for normal connections: return traffic for an already allowed connection does not always require an independent reverse rule like a **new connection**.

However, do not deduce from this that all UDP, ICMP, connection tracking timeouts, and other protocols are handled identically. Verify the implementation and run real tests; design policies around **connection initiation direction**.

### 5.5. “Deny all” may not mean an absolute block on the node

The NetworkPolicy spec has areas where traffic to/from the node, `hostNetwork`, or special local networks is not fully guaranteed. For this reason, **namespace default-deny must not be treated as an absolute infrastructure isolation boundary**. It is a segmentation tool for the Pod flows supported by the dataplane.

---

## 6. Selectors: selecting the right Pods and namespaces

### 6.1. `spec.podSelector` selects the Pods governed by the policy

```yaml
metadata:
  namespace: storefront
spec:
  podSelector:
    matchLabels:
      app: checkout
```

Selects Pods with `app=checkout` **in the `storefront` namespace**.

An empty selector:

```yaml
podSelector: {}
```

selects **all Pods in the namespace containing the NetworkPolicy**. This is a common pattern for default-deny, though it can affect every workload in that namespace, including DNS clients, sidecars, and new rollouts.

### 6.2. `from[].podSelector` without `namespaceSelector`

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: client
```

This peer selects **`role=client` Pods in the same namespace as the NetworkPolicy**.

It does not by default select `role=client` Pods across all namespaces.

### 6.3. `from[].namespaceSelector` selects namespaces only

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access.example.invalid/tier: trusted
```

This peer selects **Pods belonging to namespaces** with matching labels, without requiring any additional Pod labels.

A namespace that is labeled too broadly or modified by another team can accidentally allow many new Pods. Namespace labels related to segmentation must be governed by RBAC/admission and clear ownership.

### 6.4. Combining `namespaceSelector` and `podSelector` **in one item** is AND

This is critical regarding YAML indentation.

**To allow `role=client` Pods in namespaces with `team=trusted`:**

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: trusted
        podSelector:
          matchLabels:
            role: client
```

Both selectors belong to **the same element** of `from` → selects Pods with `role=client` **and** in a namespace with `team=trusted`.

### 6.5. Two separate items are OR, which can open too broadly

Another configuration:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: trusted
      - podSelector:
          matchLabels:
            role: client
```

There are **two peers**:

1. **All Pods** in namespaces with `team=trusted`.
2. **All `role=client` Pods** in the same namespace as the NetworkPolicy.

This is **OR**, not AND. If an author gets the indentation wrong, the policy can open traffic wider than intended without any syntax error from the API server.

### 6.6. `namespaceSelector: {}` and `podSelector: {}` do not mean “select nothing”

```yaml
namespaceSelector: {}
```

can match **all namespaces** under empty LabelSelector semantics.

```yaml
podSelector: {}
```

can match **all Pods** within the peer's namespace scope. Empty combinations can be as broad as all Pods in the cluster depending on the structure.

**Do not use empty selectors in allow peers** when you only want to open a narrow group.

---

## 7. `ipBlock`: CIDR, `except`, and NAT-related limits

When you want to describe a target via IP addresses outside Pod labels, NetworkPolicy supports `ipBlock`:

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.128/25
    ports:
      - protocol: TCP
        port: 443
```

This is a **sample** example using the documentation range `203.0.113.0/24`, not a real public API endpoint to access. `except` excludes a subnet from the address set allowed by **this peer**.

### 7.1. `except` does not create a global deny rule

If another policy still allows the same traffic through a matching rule, **additive allow** can cause the connection to be accepted. `except` only limits **the IP set of that `ipBlock` rule**, not a deny command with higher priority than all other NetworkPolicies.

### 7.2. `ipBlock` is not a reliable replacement for internal Pod selection

A Pod IP can change after the Pod is recreated. The same IP can be reassigned by IPAM to another Pod in the future.

Therefore, for Pod-to-Pod traffic, prefer `podSelector`/`namespaceSelector`. `ipBlock` is generally more useful for **external addresses outside the cluster managed by CIDR**; you must also check how the CNI handles Pod IP ranges, SNAT, and network identities.

### 7.3. NAT and Service can change the address seen by the policy

Kubernetes docs note that NetworkPolicy behavior with `ipBlock` for traffic going through Service/LoadBalancer/NAT can differ depending on address translation order and implementation.

Example:

```text
External client 198.51.100.10
   ↓ Cloud LoadBalancer may SNAT
Node/Ingress proxy
   ↓ Service DNAT
Backend Pod
```

Ingress NetworkPolicy on the backend **may see the source** as the original client IP, the node IP, the ingress proxy Pod, or another address depending on the path and dataplane. You cannot be certain `ipBlock: 198.51.100.0/24` accurately filters “Internet clients” on every cluster.

Similarly, egress from a Pod to a ClusterIP may be evaluated before/after DNAT to the backend Pod depending on the implementation. **Do not guess by reading YAML**; test both the Service path and the Pod IP path, and collect flow logs if available.

### 7.4. No FQDN rules in standard NetworkPolicy v1

You cannot write standardly like:

```yaml
# NOT core Kubernetes NetworkPolicy schema
to:
  - fqdn: "api.example.com"
```

Some products have **custom CRDs** supporting FQDN/Layer 7 policies, but those are extensions outside the standard API. DNS records can change IPs; converting a hostname into a static CIDR also does not guarantee compatibility with CDNs/multi-region external services.

If the product requires FQDN allowlisting, verify the CNI CRD, DNS policy, and how the specific implementation tracks IP changes.

---

## 8. Ports, protocol, named port, and ICMP

### 8.1. TCP/UDP ports

Example:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: client
    ports:
      - protocol: TCP
        port: 8080
      - protocol: UDP
        port: 5353
```

`port` in ingress is the **destination port**, i.e., on the protected Pod; egress `port` is usually the **destination port** of the outbound connection, not the ephemeral source port chosen by the client.

Do not open TCP 80 thinking UDP 80 is also opened: protocol is a separate match field.

### 8.2. Named ports

A container:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

The policy can reference:

```yaml
ports:
  - protocol: TCP
    port: http
```

Named port resolution has semantics and limitations depending on ingress/egress direction and implementation. For ingress, the name is usually resolved against the protected target Pod. For egress with multiple destination Pods/named ports, check documentation/API and the actual CNI. When diagnosing compatibility, using a **numeric destination port** is simpler to test.

### 8.3. SCTP and `endPort`

The NetworkPolicy v1 API supports fields/protocols such as SCTP and `endPort` depending on the Kubernetes version, but **there is no guarantee every CNI/runtime enforces** them the same way as TCP/UDP.

Example of a TCP port range:

```yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
```

Before using port ranges or SCTP as a security boundary, verify CNI docs/version/node OS and run a **negative test**. If unsupported, a policy may not produce the expected outcome even if the manifest passes schema validation.

### 8.4. ICMP, ARP, non-TCP/UDP traffic

Core NetworkPolicy does not provide a full language to filter every packet type like a host firewall. Whether ICMP ping or ARP is blocked **is not as fully standardized** as TCP/UDP/SCTP rules.

Therefore:

- **Do not use `ping` as the sole test** to prove NetworkPolicy enforcement.
- Test using TCP to a port with a real server actively listening.
- For ICMP/host control protocols, use appropriate CNI/provider security controls.
- A successful `ping` under default-deny **does not by itself prove** that TCP NetworkPolicy is being ignored.

---

## 9. Why a lab needs positive and negative controls

A test result saying “Pod B cannot call the server” can have many causes:

- Server is not Ready.
- Service selector is wrong, no EndpointSlice.
- DNS does not resolve.
- CNI routing is broken.
- Node firewall blocks it.
- NetworkPolicy blocks it.
- Client image lacks `wget`.
- TCP port is not open.
- Old/cached connection test.
- A cloud security group blocks traffic before it reaches NetworkPolicy.

Seeing a timeout alone does not tell us the CNI enforced NetworkPolicy.

A good test includes:

1. **Baseline:** Before the policy, both the allowed source and the expected-blocked source **can reach** the destination.
2. **Positive control:** After the policy, the allowed source **can still reach** it.
3. **Negative control:** After the policy, the denied source **cannot reach** it over the exact protocol/port/path.
4. **Reversal:** Remove the policy, and the previously denied source **can connect again**.
5. **Cross-check:** Inspect selectors, node placements, CNI health, policy conditions/logs, and Service/PodIP paths.

```mermaid
flowchart LR
    BEFORE["No policy: Allowed + Denied clients both connect"] --> APPLY["Apply ingress NetworkPolicy"]
    APPLY --> TEST{"Test new TCP from each client"}
    TEST --> PASS["Allowed client connects; Denied client blocked"]
    TEST --> FAIL["If both pass or both fail → investigate"]
    PASS --> REMOVE["Delete only the lab policy"]
    REMOVE --> RESTORE["Denied client connects again"]
```

**Note:** This is verification **for the tested flow**, not a security certification for every node/OS/network path of the cluster. If the cluster does not have a policy-capable CNI, the negative control may still return `200 OK` — that is an important finding to report to the platform team, not a reason to tweak policies randomly.

---

## 10. Preparing for safe hands-on practice

> **Lab environment:** A single namespace `np-enforcement-lab`, one NGINX server, two BusyBox clients, and NetworkPolicies located only in this namespace. Do not modify `kube-system`, CNI DaemonSets, host firewalls, cluster DNS, or NetworkPolicies of shared workloads. Apply only on a test cluster or a namespace you are authorized to manage.

### 10.1. Checking kubeconfig and cluster

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl get nodes -o wide
```

If the context points to production, **do not run the lab**. Creating a new namespace may be blocked by admission/ResourceQuota/PSS; do not disable those policies just to perform the lesson.

### 10.2. Checking permissions

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create deployments.apps -n np-enforcement-lab
kubectl auth can-i create services -n np-enforcement-lab
kubectl auth can-i create networkpolicies.networking.k8s.io -n np-enforcement-lab
kubectl auth can-i get pods -n np-enforcement-lab
kubectl auth can-i create pods/exec -n np-enforcement-lab
```

`can-i` is an RBAC check; it does not prove CNI enforcement or that cluster admission will accept the manifest.

### 10.3. Inspecting CNI information carefully

Some plugins run under `kube-system`, others under different namespaces, have different DaemonSet names, or are managed externally by the provider:

```bash
kubectl -n kube-system get daemonsets
kubectl -n kube-system get deployments

kubectl get networkpolicies -A
```

Read only what RBAC permits; do not infer every feature from a DaemonSet name. If you lack permissions, obtain the CNI type/version/enforcement mode from the platform team. **Do not delete or restart CNI Pods to “test the firewall.”**

### 10.4. Creating a dedicated namespace

```bash
kubectl create namespace np-enforcement-lab

kubectl get namespace np-enforcement-lab
```

If the namespace already exists and its owner is unknown, do not reuse and then delete it; pick another approved learning namespace and substitute its name in all manifests/commands.

### 10.5. Tools and assumptions

- `kubectl` has permission to create Deployments/Services/NetworkPolicies in the lab namespace.
- Client image `busybox:1.36` has `sh`, `wget`, `sleep`.
- Backend image `nginx:stable-alpine` serves HTTP on port 80.
- The cluster allows the images per registry/provenance/security policies.
- The cluster has a working Service/DNS dataplane, and you will use **direct Pod IP** when needing to exclude DNS/Service from the test.
- Tests generate only tiny HTTP traffic; do not run stress tests or modify cluster-wide policies.

---

## 11. Lab A — Creating the server and two differently labeled traffic sources

### 11.1. File `np-baseline.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: np-web
  namespace: np-enforcement-lab
  labels:
    app: np-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: np-web
  template:
    metadata:
      labels:
        app: np-web
        lab: np-enforcement
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "25m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: np-web
  namespace: np-enforcement-lab
spec:
  type: ClusterIP
  selector:
    app: np-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: allowed-client
  namespace: np-enforcement-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: np-client
      access: allowed
  template:
    metadata:
      labels:
        app: np-client
        access: allowed
        lab: np-enforcement
    spec:
      containers:
        - name: client
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 360000"]
          resources:
            requests:
              cpu: "10m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: denied-client
  namespace: np-enforcement-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: np-client
      access: denied
  template:
    metadata:
      labels:
        app: np-client
        access: denied
        lab: np-enforcement
    spec:
      containers:
        - name: client
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 360000"]
          resources:
            requests:
              cpu: "10m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Why use three separate Deployments:**

- Pods have clear, stable labels when controllers recreate them.
- `allowed-client` and `denied-client` have **nearly identical environments**, differing only in the `access` label.
- The backend has a Service and readiness probe for easy HTTP testing.
- The client containers simply sleep so we can actively run `wget` via `kubectl exec`; no noisy background traffic is generated.

If admission injects sidecars, changes Pod labels, or applies other default policies, inspect the **live Pods**. In a namespace with cluster-managed default-deny, the baseline may be blocked before the lab adds any policy; in that case, it cannot be attributed to this lesson's policy.

### 11.2. Checking the manifest before applying

```bash
kubectl apply --dry-run=client -f np-baseline.yaml

kubectl apply --dry-run=server -f np-baseline.yaml
```

Server dry-run does not create dataplane rules and **does not prove CNI enforcement**. Apply only if you have selected a test cluster/namespace:

```bash
kubectl apply -f np-baseline.yaml
```

### 11.3. Waiting for Deployments to be Ready

```bash
kubectl -n np-enforcement-lab rollout status \
  deployment/np-web --timeout=180s

kubectl -n np-enforcement-lab rollout status \
  deployment/allowed-client --timeout=180s

kubectl -n np-enforcement-lab rollout status \
  deployment/denied-client --timeout=180s
```

Inspect:

```bash
kubectl -n np-enforcement-lab get deploy,pods,svc -o wide

kubectl -n np-enforcement-lab get pods \
  -l lab=np-enforcement --show-labels
```

If Pods are not running/Ready, resolve image pull, resource requests, admission, CNI sandbox, and readiness issues first. **Do not test NetworkPolicy when baseline connectivity is unhealthy.**

### 11.4. Getting EndpointSlice and checking Service backend

```bash
kubectl -n np-enforcement-lab get endpointslices \
  -l kubernetes.io/service-name=np-web -o wide
```

The backend Pod must have a Pod IP and a Ready endpoint (given matching Service/Deployment). If EndpointSlice has no Ready endpoints, `wget` may fail because **there is no backend**, which does not prove the CNI is blocking.

### 11.5. Baseline: both clients can call the Service

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- http://np-web:80/

kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Both commands should return the NGINX HTML page (or a valid response from a substitute image) in a cluster with no other affecting policies.

If `wget` does not support `-T` in your organization's image, use the equivalent timeout flag of an available HTTP tool. **Do not** use an excessively long timeout that makes it seem like the app hung.

### 11.6. Baseline via direct Pod IP

If your local shell supports Bash, retrieve a real Pod IP:

```bash
WEB_IP="$(kubectl -n np-enforcement-lab get pods \
  -l app=np-web -o jsonpath='{.items[0].status.podIP}')"

printf 'Web Pod IP: %s\n' "$WEB_IP"

kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- "http://$WEB_IP:80/"

kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  wget -T 3 -qO- "http://$WEB_IP:80/"
```

When `WEB_IP` is empty, the Pod does not have an IP yet: check Pod status and CNI Pod sandbox before continuing. Do not paste the literal placeholder `WEB_IP` into the URL.

**Why test both Service and Pod IP?** If Service fails while Pod IP works, the cause may be DNS, Service proxy, EndpointSlice, or a specific handling path; you should not immediately conclude policy filtering is broken.

---

## 12. Lab B — Allowing only the `access=allowed` client to call NGINX

### 12.1. File `np-allow-ingress.yaml`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-ingress-allow-selected
  namespace: np-enforcement-lab
  labels:
    lab: np-enforcement
spec:
  podSelector:
    matchLabels:
      app: np-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: np-client
              access: allowed
      ports:
        - protocol: TCP
          port: 80
```

Analysis:

- The policy **selects only** `app=np-web` Pods in the lab namespace.
- `policyTypes: [Ingress]` isolates only incoming traffic of the server.
- `from` selects clients with both labels `app=np-client` **AND** `access=allowed` in the same namespace.
- `ports` allows only **TCP destination port 80**.
- `denied-client` does not match `access=allowed`, so it is not granted access by this policy.
- There is no egress policy in the lab at this time, so client egress is non-isolated **unless another policy exists**.

### 12.2. Dry-run and apply

```bash
kubectl apply --dry-run=client -f np-allow-ingress.yaml
kubectl apply --dry-run=server -f np-allow-ingress.yaml
kubectl apply -f np-allow-ingress.yaml

kubectl -n np-enforcement-lab get networkpolicies -o wide

kubectl -n np-enforcement-lab describe networkpolicy \
  web-ingress-allow-selected
```

**Do not misinterpret output:** `networkpolicy.networking.k8s.io/web-ingress-allow-selected created` **does not prove** the dataplane is enforcing it.

### 12.3. Positive control: allowed-client still has access

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Expected HTTP success. If it fails:

1. Check server Ready status and Service EndpointSlice.
2. Check live Pod labels of client/server.
3. Check whether another egress policy is selecting `allowed-client`.
4. Check CNI/network path.
5. Compare with direct Pod IP results.

A **failed positive control** renders the negative control inconclusive.

### 12.4. Negative control: denied-client is blocked

```bash
kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  sh -c 'wget -T 3 -qO- http://np-web:80/ >/dev/null; printf "exit=%s\n" "$?"'
```

In a cluster with a dataplane **enforcing this policy properly** and no other policy allowing that traffic, the expected result is a non-zero `exit`. Depending on the CNI, `wget` may time out or receive a connection error; NetworkPolicy **is not required** to return an HTTP error such as `403 Forbidden`.

**If `denied-client` still succeeds**, it is not enough to say “the CNI is broken.” Verify:

- Does another policy select the server and allow `denied-client`?
- Does the policy's `podSelector` match the actual server Pod?
- Does the source Pod have unexpected labels?
- Does the CNI support/enforce Ingress NetworkPolicy on the node?
- Is there a bypass path/hostNetwork/proxy?
- Are you testing a new connection or reusing an old one?
- Has the policy been synced by the CNI agent?

### 12.5. Comparing Service IP with Pod IP when negative control is unexpected

```bash
kubectl -n np-enforcement-lab get pods \
  -l app=np-web -o wide

kubectl -n np-enforcement-lab get service np-web -o wide
```

From `denied-client`, try a **new TCP connection** to the exact NGINX Pod IP and Service name. If the Service path differs from the direct Pod IP path, inspect the CNI's NAT/Service handling order and network policies. Do not modify DNS/Service rules without evidence.

### 12.6. Reversal: deleting only the lab policy

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-ingress-allow-selected
```

After the controller/dataplane syncs, test again:

```bash
kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

If connectivity is restored, you have the chain **baseline success → blocked by policy → success after removal**. This is strong practical evidence of enforcement for the tested flow.

If it does not recover, check other policies, app health, Service endpoints, and the CNI agent; do not just increase timeouts and draw a conclusion.

---

## 13. Lab C — Egress isolation and why DNS is easily blocked

In Labs A/B, we tested **ingress to the server**. However, a Pod can be allowed into a server and still fail to establish a connection because the **client's own egress** is isolated.

### 13.1. Separating direct Pod IP tests from DNS

Suppose we create `default-deny egress` for `allowed-client`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-allowed-client-egress
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-client
      access: allowed
  policyTypes:
    - Egress
  egress: []
```

Apply:

```bash
kubectl apply -f np-deny-egress.yaml
```

Note that `np-deny-egress.yaml` is **the filename where you save the YAML content above**; no file is created automatically by `kubectl`. If you do not save it to the right file, the command will report file not found.

Once the policy takes effect, `allowed-client` has no egress allows from the lab policies. Test to **direct Pod IP** to exclude DNS:

```bash
WEB_IP="$(kubectl -n np-enforcement-lab get pods \
  -l app=np-web -o jsonpath='{.items[0].status.podIP}')"

kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  sh -c "wget -T 3 -qO- http://$WEB_IP:80/ >/dev/null; echo exit=\$?"
```

In a cluster with working egress enforcement, the expected result is failure to connect. **If using `http://np-web`**, the request may fail right at DNS lookup, which does not prove the firewall blocked packets to server port 80.

### 13.2. Allowing egress to backend Pod TCP 80

After observing egress deny taking effect, add an **additive** policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-web-egress
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-client
      access: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: np-web
      ports:
        - protocol: TCP
          port: 80
```

Save the file as `np-allow-web-egress.yaml`, then:

```bash
kubectl apply -f np-allow-web-egress.yaml
```

Both policies select `allowed-client`:

```text
deny-allowed-client-egress: empty allow list
allow-client-to-web-egress: allow Pod app=np-web TCP:80

Union → egress to Pod app=np-web TCP 80 is allowed.
```

Test direct Pod IP:

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- "http://$WEB_IP:80/"
```

Condition: the server is not blocked by another ingress deny. If you deleted the ingress policy in Lab B, the server is non-isolated for ingress under the core NetworkPolicy API (barring other policies).

### 13.3. Why does DNS still fail even when direct Pod IP succeeds?

The egress allow above only opens TCP 80 to Pod `app=np-web`. DNS queries typically go to CoreDNS/kube-dns via UDP/TCP 53 or an appropriate local DNS resolver.

A request:

```text
wget http://np-web/
  ↓
resolver asks for the IP of np-web
  ↓
DNS traffic is denied on egress
  ↓
client cannot resolve the name, even though TCP to Web Pod IP is allowed
```

This is **expected behavior** when the policy lacks a DNS exception.

### 13.4. DNS egress exception must match the real deployment

A common pattern for traditional CoreDNS:

```yaml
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

This is only an **illustrative rule snippet**, to be added to the `egress` of a policy selecting the right client Pod or created as a new policy. **Do not copy blindly** if the cluster does not place CoreDNS in that namespace/with those labels.

Other cases:

- CoreDNS Pods have label `app.kubernetes.io/name: coredns` or custom labels.
- NodeLocal DNSCache has a node-level resolver address, not a CoreDNS Pod along the same flow.
- Managed platforms use a custom DNS proxy.
- IPv6 resolvers have different network paths and policies.
- CNIs handle Service ClusterIP DNAT and host traffic differently.

**Check before adding a DNS exception:**

```bash
kubectl -n kube-system get pods --show-labels
kubectl -n kube-system get services -o wide
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  cat /etc/resolv.conf
```

If you lack permission to list `kube-system`, coordinate with the platform team or use a DNS path they provide. Do not open `0.0.0.0/0` on all ports just to “fix DNS.”

### 13.5. Cleaning up lab egress policies

Once you have observed enough:

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  deny-allowed-client-egress \
  --ignore-not-found

kubectl -n np-enforcement-lab delete networkpolicy \
  allow-client-to-web-egress \
  --ignore-not-found
```

Verify the client can call the Service normally again:

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Do not use this cleanup in a production namespace; it deletes egress policies restricting a workload. The lab is only permitted in a dedicated namespace.

## 14. Lab D — Namespace default-deny and opening only needed traffic

**Default-deny** is the foundation of a least-privilege strategy: start from a state that disallows normal connections in one or both directions, then add specific allow NetworkPolicies.

### 14.1. Default deny ingress for the whole namespace

Manifest `np-default-deny-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: np-enforcement-lab
  labels:
    lab: np-enforcement
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

**Reading each component:**

- `metadata.namespace`: applies only within the lab namespace.
- `podSelector: {}`: selects all Pods in the namespace.
- `policyTypes: [Ingress]`: isolates the incoming direction.
- `ingress: []`: grants no incoming connections from rules in this policy itself.

After applying:

```bash
kubectl apply --dry-run=server -f np-default-deny-ingress.yaml
kubectl apply -f np-default-deny-ingress.yaml

kubectl -n np-enforcement-lab get networkpolicy \
  default-deny-ingress
```

If no other policies allow it, neither `allowed-client` nor `denied-client` calling `np-web` TCP 80 will be permitted under core NetworkPolicy semantics. However, special-case traffic and other policies may still affect the result.

**Note:** In production, namespace-wide default-deny can break readiness/service-to-service traffic if appropriate allow policies are not yet in place. In this lesson, only affect the lab namespace you own.

### 14.2. Adding an allow policy without replacing default-deny

Re-apply `np-allow-ingress.yaml` from Lab B:

```bash
kubectl apply -f np-allow-ingress.yaml
```

Expected:

```text
default-deny-ingress: selects all Pods, empty allow.
web-ingress-allow-selected: selects web Pods, allows access=allowed clients to TCP 80.

Union:
  allowed-client → web TCP 80 is allowed.
  denied-client  → web TCP 80 is not allowed by lab policies.
```

Because policies are additive, **you do not need to delete default-deny to open an exception**.

### 14.3. What happens to controller/liveness probe traffic?

Be careful when applying default-deny in a real namespace:

- kubelet readiness/liveness probes run from a node/host path and have special behaviors unlike client Pods; policy effectiveness also depends on CNI and topology.
- Service mesh sidecars and admission-injected proxies may need specific network flows.
- Ingress/Gateway controllers typically live in another namespace and connect to backend Pods with a source identity/IP that must be verified.
- Monitoring scrapers or metrics agents must be allowed if they are regular Pod sources.
- DNS is typically **egress from the Pod** to the DNS resolver; ingress-only default deny **does not automatically block client DNS egress** under core semantics.
- Node health, CNI management, and control-plane traffic may have separate exceptions.

Do not rely on a passing readiness probe to conclude that incoming HTTP from an application Pod is open.

### 14.4. Bidirectional default deny

Another policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: np-enforcement-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

It isolates both ingress and egress for all selected Pods in the namespace. Deploy only after preparing allow rules for DNS, ingress controller, app dependencies, metrics, auth, storage endpoints, and other genuinely needed flows.

**Do not use `default-deny-all` in a live system just to test “whether the CNI works.”** Earlier labs showed a safer way: select only a single web Pod or client Pod and test with controls.

### 14.5. Rolling back namespace policies in the lab

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-ingress-allow-selected \
  --ignore-not-found

kubectl -n np-enforcement-lab delete networkpolicy \
  default-deny-ingress \
  --ignore-not-found

kubectl -n np-enforcement-lab delete networkpolicy \
  default-deny-all \
  --ignore-not-found
```

Delete only policies created by the lab. **Do not** use `kubectl delete networkpolicy --all` in a shared namespace because it could remove policies protecting other workloads.

---

## 15. Lab E — Verifying cross-namespace selectors

A NetworkPolicy belongs to the namespace of the protected Pod, but a *peer selector* can select Pods from other namespaces.

This is an **optional** lab; it requires permission to create an additional test namespace `np-peer-lab`. If the environment does not allow it, just read and analyze the YAML without applying.

### 15.1. Scenario

```text
namespace: np-enforcement-lab
  Pod np-web (destination)
  Ingress NetworkPolicy for web

namespace: np-peer-lab
  Pod external-allowed (role=api-client)
  Pod external-denied  (role=other)
```

We will **only open** TCP 80 to web for clients with `role=api-client` in namespaces labeled `np-training=trusted`.

### 15.2. Do not alter someone else's Namespace labels

Create a dedicated namespace:

```bash
kubectl create namespace np-peer-lab
```

If the Namespace already exists and its owner is uncertain, **do not alter its labels and do not reuse it**. You can choose another approved lab name.

Label **only the newly created namespace**:

```bash
kubectl label namespace np-peer-lab np-training=trusted
```

Labeling a namespace can affect other NetworkPolicies in the cluster if they match this label; therefore use a dedicated label with clear ownership and operate only in a lab environment.

### 15.3. Creating two client Pods in the peer namespace

Manifest `np-peer-clients.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: external-allowed
  namespace: np-peer-lab
  labels:
    role: api-client
    lab: np-enforcement
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: external-denied
  namespace: np-peer-lab
  labels:
    role: other
    lab: np-enforcement
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Apply and wait for Ready:

```bash
kubectl apply -f np-peer-clients.yaml

kubectl -n np-peer-lab wait \
  --for=condition=Ready pod/external-allowed --timeout=120s

kubectl -n np-peer-lab wait \
  --for=condition=Ready pod/external-denied --timeout=120s
```

### 15.4. Cross-namespace policy with AND selector

Manifest `np-allow-peer.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-peer-namespace
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              np-training: trusted
          podSelector:
            matchLabels:
              role: api-client
      ports:
        - protocol: TCP
          port: 80
```

This is **one** `from` element containing both `namespaceSelector` and `podSelector`. Therefore, only Pods satisfying **both conditions** are granted access by this policy.

### 15.5. Accurate verification

Before testing, delete or verify other allow policies in the lab namespace because **another policy could still open** traffic from `external-denied`.

Ensure the server is Ready and cross-namespace baseline works before applying the policy. If needed, test:

```bash
kubectl -n np-peer-lab exec external-allowed -- \
  wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/

kubectl -n np-peer-lab exec external-denied -- \
  wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/
```

These commands assume the cluster DNS domain is `cluster.local`. If the cluster uses another domain, use the cluster's real DNS name, or access **direct Pod IP** to exclude DNS.

Apply:

```bash
kubectl apply -f np-allow-peer.yaml
```

Test:

```bash
kubectl -n np-peer-lab exec external-allowed -- \
  wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/

kubectl -n np-peer-lab exec external-denied -- \
  sh -c 'wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/ >/dev/null; echo exit=$?'
```

**Expected if CNI supports it, selectors are right, and no other policy allows:**

- `external-allowed`: HTTP succeeds.
- `external-denied`: new connection fails.
- After deleting this policy and other ingress-isolating policies, connection succeeds again.

### 15.6. Controlled deletion of the peer lab

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-allow-peer-namespace --ignore-not-found

kubectl -n np-peer-lab delete pod external-allowed \
  --ignore-not-found

kubectl -n np-peer-lab delete pod external-denied \
  --ignore-not-found
```

If namespace `np-peer-lab` **is solely for this exercise** and has no other resources, you may run:

```bash
kubectl delete namespace np-peer-lab
```

Do not delete a pre-existing namespace or one with an unknown owner.

---

## 16. Using `NetworkPolicy` with Service, Ingress/Gateway, and LoadBalancer

### 16.1. Service ClusterIP is not the Pod selected by `podSelector`

A policy:

```yaml
spec:
  podSelector:
    matchLabels:
      app: api
```

protects **Pod `app=api`**, not a Service object with `metadata.labels.app=api`.

The `ClusterIP` Service handles the frontend, then traffic goes to the backend Pod; the policy on the backend and on client egress can determine connectivity. The address evaluated by the CNI may depend on NAT order and dataplane.

### 16.2. Path from Ingress/Gateway controller to backend

Suppose:

```text
Internet client → LB → Ingress controller Pod → Service → Backend Pod
```

If the backend has default-deny ingress, operators may need to allow **controller Pods** in the corresponding namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-controller-to-web
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-system
          podSelector:
            matchLabels:
              app: edge-proxy
      ports:
        - protocol: TCP
          port: 80
```

This is a **structural example**, with hypothetical namespace/Pod labels `edge-system` and `app=edge-proxy`; do not apply it verbatim if the cluster does not have that exact structure.

If ingress traffic goes through a `hostNetwork` LB, node proxy, eBPF host dataplane, or source NAT, the policy may need to be designed differently. **Do not allow `0.0.0.0/0` just because you don't know the source IP**; ask the controller/network owner and inspect flow evidence.

### 16.3. NodePort/LoadBalancer is more complex than pure Pod-to-Pod

In these paths:

```text
External client
   ↓ NodePort/LoadBalancer
   ↓ kube-proxy/eBPF translation or node routing
Backend Pod
```

NetworkPolicy may see a SNATted source address or post-DNAT backend destination depending on the implementation. `externalTrafficPolicy: Local`/`Cluster` can also affect the path/source preservation, but **does not turn NetworkPolicy into an HTTP edge firewall**.

Therefore:

- Use edge/WAF/load balancer controls for public IP allowlist requirements where appropriate.
- Use NetworkPolicy to restrict backend Pod peers by the sources the CNI actually observes.
- Test real public/private ingress paths with approved traffic captures/flow logs.
- Do not rely solely on `ipBlock` in Pod NetworkPolicy to build a public edge protection policy when the NAT path is unclear.

### 16.4. TLS termination does not make NetworkPolicy an L7 firewall

If Ingress terminates TLS and forwards HTTP, core NetworkPolicy still typically matches **IP/Pod identity/namespace labels, protocol, port**—it does not read HTTP paths, headers, or JWTs.

To block `/admin` or require client certificates, you must use Ingress/Gateway auth/mTLS/WAF or an appropriate network product's L7 extension. Standard NetworkPolicy has no `http.path` or `tls.sni` fields.

### 16.5. Outbound to public HTTPS APIs

This is a common requirement:

```text
Pod payment-worker → api.payment-provider.example:443
```

Core NetworkPolicy does not support stable FQDN allowlists. If using CIDR:

- The provider may change IPs/CDNs.
- Proxy/NAT and DNS answer order may vary.
- Allowing `0.0.0.0/0` TCP 443 opens nearly every external IPv4 destination on that port, which may be too broad.
- Allowing access to a platform-managed egress gateway/proxy is usually easier to audit, though you must check **the actual source/destination of the connection**, TLS verification, and proxy policy.

Do not set an `ipBlock` based on a single point-in-time `nslookup` result and declare long-term security.

---

## 17. `hostNetwork`, node traffic, and flows not guaranteed by core NetworkPolicy

### 17.1. Pods with `hostNetwork: true`

A Pod using:

```yaml
spec:
  hostNetwork: true
```

shares the node's network namespace under the Kubernetes model. Core NetworkPolicy semantics for `hostNetwork` Pods **are not uniformly supported/standardized** across all plugins.

Depending on the CNI, a `hostNetwork` Pod may be seen as traffic from the node and not have policies applied by Pod labels like regular Pod-network Pods.

Therefore:

- Do not build a mandatory security boundary assuming core NetworkPolicy will isolate every `hostNetwork` Pod.
- Check CNI documentation and separate host endpoint/host firewall policy capabilities.
- Apply node firewalls, security groups, Pod Security/RBAC, and formal isolation as needed.
- Do not enable `hostNetwork: true` just to bypass policy and treat it as a valid workaround.

### 17.2. Traffic between node and Pod has special exceptions

Kubernetes NetworkPolicy documentation explicitly states that traffic between a Pod and the node on which the Pod runs has guarantees/exceptions unlike regular Pod-to-Pod traffic. Applying policies to node-local flows depends on the CNI and host firewall architecture.

Examples requiring separate consideration:

- Kubelet probes from the node.
- CNI health/check paths.
- NodeLocal DNSCache.
- Node agents running `hostNetwork`.
- Metrics/profiling from the node.
- Container runtime and control-plane connections.

**Do not confuse “Pod has default-deny” with “cannot reach the node/host over any protocol.”** NetworkPolicy does not replace host security controls.

### 17.3. Node network firewalls and security groups are separate layers

Even when NetworkPolicy allows Pod A to connect to Pod B:

```text
Pod A egress allow ✓
Pod B ingress allow ✓
Underlying node firewall / VPC route / SG deny ✗
```

The connection still fails. Conversely, a node firewall allowing traffic **does not mean** NetworkPolicy can automatically bypass a deny in a policy-aware CNI.

This is a **multi-layered control** model, not a single policy mechanism with absolute priority over all traffic.

### 17.4. Sidecars and containers in the same Pod

Containers in the same Pod share a network namespace/IP. They usually communicate over `localhost`.

NetworkPolicy **selects Pods**, not individual containers or processes inside a Pod. Do not expect NetworkPolicy to block container A from calling container B over loopback in the same Pod. To separate access boundaries, consider **splitting Pods**, authentication, Unix sockets, process isolation, or a different application architecture.

### 17.5. Secondary interfaces and multicast/nonstandard protocols

For multi-network Pods, network attachments outside the default CNI may lie outside the scope of the NetworkPolicy controller in use. Broadcast/ARP/multicast, IPv6 Neighbor Discovery, ICMP, and other packet types do not have an API rule equivalent to a general-purpose firewall.

If you need to control them, choose an appropriate CNI/provider, test the exact traffic path, or use a dedicated host/network firewall. Do not assume `policyTypes: [Ingress,Egress]` blocks absolutely every packet on every interface.

---

## 18. Differences across CNIs and network policy implementations

### 18.1. Examples of technology groups

Several networking solutions support forms of Kubernetes NetworkPolicy and policy extensions, such as **Calico**, **Cilium**, **Antrea**, and various cloud/provider-managed network policy engines. However:

- The feature set depends on **product, version, configuration, and OS**.
- A CNI that only implements Pod connectivity (for example, a Flannel installation without an additional policy engine) may not enforce NetworkPolicy.
- Some clusters run CNI chaining or a primary plugin that is not the policy plugin.
- Kubernetes NetworkPolicy v1 is not synonymous with extension policies like Calico GlobalNetworkPolicy, CiliumNetworkPolicy, or Antrea ClusterNetworkPolicy.
- Managed cloud clusters may require enabling an addon or a specific node image version for enforcement.

**Do not use a generic table saying “CNI X always supports NetworkPolicy” as security proof.** Read the implementation docs for **the exact release** and run negative tests on a real cluster.

### 18.2. Kube-proxy and eBPF alone do not imply enforcement

When a cluster uses kube-proxy:

```text
Service ClusterIP DNAT / backend load balancing
```

The CNI policy controller may use separate iptables or eBPF to filter traffic.

When a cluster uses an eBPF-based Service proxy replacement, NetworkPolicy may also be enforced by eBPF, but **having an eBPF dataplane does not automatically guarantee all NetworkPolicy rules are enabled**. Verify the programs/hooks/policy flags and agent status.

### 18.3. What to ask the platform team

1. What CNI/provider networking is in use, and what version?
2. Is the NetworkPolicy enforcement component installed/enabled?
3. Support matrix: ingress, egress, selectors, `ipBlock`, named ports, SCTP, `endPort`, dual-stack?
4. Do Linux/Windows nodes differ?
5. Are `hostNetwork`, host endpoints, node-local DNS, and external LB traffic handled by policies?
6. How long do policy updates take to reach the dataplane, and how are they monitored?
7. Where are flow logs/deny verdicts stored?
8. Are there additional global/admin/baseline policies from CRDs or other APIs?
9. What is the behavior when the agent goes down: **fail-open or fail-closed** per path/version?
10. Are there runbooks for rollback, stale rule cleanup, and post-CNI-upgrade testing?

### 18.4. “Fail-open” and “fail-closed” should not be guessed

When a CNI agent stops:

- Old rules may persist while new rules fail to apply.
- New Pod sandboxes may fail to be created.
- Service traffic may partially continue working.
- Fail-open/fail-closed handling may differ depending on design and mode.
- NetworkPolicy API objects can still be saved normally by the API server.

Do not try killing the CNI DaemonSet on a shared cluster to see how it behaves. To verify disaster behavior, test in an approved lab/chaos environment following the vendor runbook.

---

## 19. When policies take effect and existing connections

### 19.1. Reconciliation is asynchronous

A change to labels or NetworkPolicy flows through layers:

```text
kubectl apply NetworkPolicy
  ↓
API server stores object
  ↓
Policy controller/agent receives update via watch/cache
  ↓
Resolve selected endpoints/peers
  ↓
Dataplane rules updated on appropriate nodes
  ↓
New connections reflect the new policy
```

Thus, `kubectl apply` returning immediately does not guarantee every node has received the new rules **in the same millisecond**. For strict security requirements, deployment mechanisms should observe CNI status/acks.

### 19.2. Existing TCP sessions may not be cut immediately

A TCP connection established before applying a deny policy may continue operating in some implementations due to connection tracking/state. Cutting old sessions **is not strictly standardized** by the NetworkPolicy API.

When testing, you should:

- Use a **new TCP connection** each time.
- Do not reuse keep-alive connections from long-lived clients.
- Consider using a fresh client process and real endpoint.
- Wait for policy propagation via CNI monitoring rather than relying on a fixed sleep duration as an SLA.
- Do not manually flush connection tracking on production nodes to “force a result” without authorization and procedure.

### 19.3. Changing Pod labels also changes policy coverage

If a policy selects:

```yaml
podSelector:
  matchLabels:
    app: payments
```

and a new Pod has `app=payment` due to a typo, the Pod is no longer selected by that policy. During an app rollout, **a metadata label change can open or close network access**, even if the `NetworkPolicy` object is unchanged.

Protections:

- Label schemas in Helm/Kustomize.
- CI validation/policy tests.
- Admission enforcement of required labels.
- Review selectors and endpoint identity after rollout.
- Do not review only NetworkPolicy YAML changes.

---

## 20. Policy types outside core NetworkPolicy

### 20.1. Standard `NetworkPolicy` is additive allow

Kubernetes `networking.k8s.io/v1` NetworkPolicy does not support:

- Explicit `Deny` action in a rule.
- Rule priority ordering like general firewall ACLs.
- Allowing/blocking by HTTP method/path.
- Allowing/blocking directly by TLS SNI or FQDN.
- Setting cluster-wide global policies in the same object.
- Uniformly blocking `hostNetwork`/node traffic across all CNIs.
- Automatically encrypting traffic or establishing mutual TLS.

### 20.2. AdminNetworkPolicy and BaselineAdminNetworkPolicy

Some Kubernetes versions/deployments support **AdminNetworkPolicy** and **BaselineAdminNetworkPolicy** via the corresponding extended policy API (Network Policy API/Kubernetes ecosystem). Those are **not** the standard namespaced `NetworkPolicy` resource and should not be assumed available by default.

They have a different governance/priority model in implementations that support them. Check:

```bash
kubectl api-resources | grep -i networkpolicy
```

If the cluster reports resources other than core NetworkPolicy, read the docs for the exact implementation/version to understand precedence/deny/pass semantics. **Do not assume** an `AdminNetworkPolicy` or vendor CRD is simply “NetworkPolicy v1 with priority.”

### 20.3. Provider-specific CRDs

Some systems add:

- FQDN-based egress policies.
- L7 HTTP/DNS policies.
- Host endpoint/global network policies.
- Policy tiers and explicit denies.
- Cluster-wide policies with service accounts/workload identities.
- Observability/flow verdict resources.

These are useful features **when installed and governed**, but they do not change the fact that the syntax:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
```

has only the standard semantics defined by Kubernetes. Do not mix vendor fields into the core API expecting the API server to accept them.

### 20.4. Egress gateways and service meshes do not completely replace NetworkPolicy

- **Egress gateway/proxy** controls outbound paths, logging, and can apply appropriate FQDN/domain policies.
- **Service mesh** can provide mTLS, service identity, and L7 authorization.
- **NetworkPolicy** controls a set of L3/L4 flows to/from Pods by selectors/IP/ports.

These mechanisms complement each other. Without NetworkPolicy, a Pod could still call a backend IP directly bypassing the proxy in certain architectures, unless bypass paths are locked down at the appropriate layers.

---

## 21. Monitoring and evidence of policy enforcement

### 21.1. Standard NetworkPolicy has no universal `Ready=True` condition

Do not assume a `NetworkPolicy` resource has a standard `status.conditions` indicating every node has applied the rules. The Kubernetes NetworkPolicy v1 API **has no cluster-wide enforcement status like Pod/Deployment**.

Verification should combine:

| Layer | Question | Evidence |
| --- | --- | --- |
| Kubernetes API | Does the object exist with the right spec? | `get networkpolicy -o yaml` |
| Selectors | Does it select the right Pods/namespaces? | `get pods --show-labels`, namespace labels |
| Other policies | Does another policy allow? | `get networkpolicies` and rules |
| Agent/controller | Is the policy implementation Ready? | DaemonSet/Deployment/logs/metrics |
| Dataplane | Are policy rules/verdicts programmed? | Vendor policy debug/flow logs |
| Traffic negative | Is the expected-blocked source blocked? | New TCP connection, exit status |
| Traffic positive | Can the expected-allowed source pass? | HTTP response, Service endpoints |
| Reversal | Does traffic return when policy is removed? | Baseline/after-delete comparison |
| Node/OS coverage | Same result across all nodes/paths? | Tests by node pool/zone/IPv4/IPv6 |

### 21.2. Verification data is not just an HTTP 403

If a client receives HTTP `403 Forbidden`:

```text
TCP connection succeeded
HTTP response returned 403
```

Most likely **the application, proxy, or WAF** returned 403, meaning NetworkPolicy did not necessarily block the packet. Core NetworkPolicy is usually L3/L4 filtering and does not emit HTTP 403.

Conversely, a TCP timeout can be caused by a firewall/route rather than NetworkPolicy alone. Thus, **positive control + policy reversal** is more reliable than a single status code.

### 21.3. CNI-specific metrics/flow logs

When supported by the plugin, you can observe:

- Policy verdict: **FORWARDED/ALLOWED/DROPPED/DENIED** or equivalent names.
- Source/destination Pod/namespace identity.
- Original/translated IPs and destination port.
- CNI endpoint policy revision.
- Number of drops by reason.
- Agent synchronization/health.
- Connections by ingress/egress direction.
- Source/destination nodes to inspect cross-node behavior.

**Do not put a vendor-specific command like `cilium monitor` or `calicoctl` into a generic runbook** without verifying the plugin/version/permissions in the cluster. Tools/debug formats and required privileges may differ.

### 21.4. Logs must not leak secrets

Flow logs can reveal network topology, client identities, external destinations, internal service names, and business metadata. Control RBAC, retention, sampling, and PII according to policy.

Do not turn on cluster-wide packet capture or dump raw HTTPS payloads/headers containing tokens to answer a simple NetworkPolicy question. Only capture in authorized environments with defined scope and duration.

---

## 22. Troubleshooting: policy applied yet traffic is not blocked

### 22.1. Decision tree

```mermaid
flowchart TD
    A["Policy applied yet connection still succeeds?"] --> B{"Does policy select target/source Pod in the right direction?"}
    B -->|No| C["Fix podSelector/namespace/labels, policyTypes"]
    B -->|Yes| D{"Does another policy allow the connection?"}
    D -->|Yes| E["Read union of all allow policies"]
    D -->|No| F{"Is client using a new connection and right protocol/port?"}
    F -->|No| G["Test new TCP connection, Service and Pod IP"]
    F -->|Yes| H{"Does CNI support and enforce on the node/traffic path?"}
    H -->|No or unknown| I["Check plugin/addon/agent features and vendor docs"]
    H -->|Yes| J["Flow logs/dataplane rules, NAT, hostNetwork, propagation"]
```

### 22.2. Symptom → possible causes

| Symptom | What to inspect | Next action |
| --- | --- | --- |
| `kubectl apply` succeeds but all clients still reach it | CNI does not support/enforce, wrong selector, or another policy allows | Check CNI, Pod labels, policy union, negative test |
| `default-deny ingress` yet Pod reachable from node | Node-local/hostNetwork exception | Check source path, host firewall/CNI semantics |
| Allowed client times out | Egress policy on source, DNS, Service endpoints, wrong ingress NetworkPolicy | Test Pod IP and Service separately |
| `ingress` allow is right but curl still fails | Client egress is isolated | Check NetworkPolicy on client Pod |
| `denied-client` returns HTTP 403 | App/proxy returning 403, unlikely packet filtering | Flow logs, TCP/connect checks |
| One cluster node doesn't block, another does | Inconsistent agent/feature/node OS/path | Health/version per node, placement tests |
| Default-deny egress breaks DNS | Missing UDP/TCP 53 allow to right resolver | Check `/etc/resolv.conf`, CoreDNS/NodeLocal |
| `namespaceSelector` opens too wide | Empty selector or OR/YAML indentation | Check Namespace labels, peers structure |
| `ipBlock` doesn't match public client | SNAT/LB route changes source IP | Flow logs, source preservation, proxy path |
| Policy only allows TCP port but testing UDP | Protocol mismatch | Align test to right protocol/port |
| Ping succeeds despite deny | ICMP not fully standardized | Test real TCP/UDP |
| Direct Pod IP blocked, ClusterIP works | Service/NAT policy ordering or proxy | Check data plane, endpoint path, plugin support |
| Existing connection stays alive | Conntrack/stateful behavior | Use a new connection, check policy propagation |
| Policy stops working after Pod rollout | Label mismatch or new node class | Pod template labels, CNI agent coverage |
| App returns 502 after default-deny | Ingress controller/monitoring not allowed | Check source Pod/IP at backend, Service |
| `NetworkPolicy` object exists but agent Pods CrashLoop | Enforcement controller/dataplane unhealthy | Platform incident, vendor runbook |
| HostNetwork Pod still reachable | hostNetwork often not selected/filtered like regular Pods | Host endpoint/firewall policy |
| TLS traffic not blocked by HTTP path | Standard NetworkPolicy is not L7 | Gateway/WAF/service mesh L7 policy |
| NetworkPolicy can't open DNS to public FQDN | Core API does not support FQDN selectors | DNS/IP plan/egress proxy/vendor extension |
| Client hangs even after policy deleted | App/backend, route, or stale policy programming | Check positive control, agents, endpoints |

### 22.3. Commands to inspect selectors and live policies

```bash
kubectl config current-context

kubectl -n np-enforcement-lab get networkpolicies

kubectl -n np-enforcement-lab get networkpolicy \
  web-ingress-allow-selected -o yaml

kubectl -n np-enforcement-lab get pods -o wide --show-labels

kubectl get namespaces --show-labels

kubectl -n np-enforcement-lab get endpointslices \
  -l kubernetes.io/service-name=np-web -o wide
```

If a policy has already been deleted in the lab, `get networkpolicy web-ingress-allow-selected` will return `NotFound` — that is not a cluster error. Use the policy name that exists at the time of investigation.

### 22.4. Checking from both ends

Source:

```text
client Pod:
  - namespace, labels, Pod IP, node
  - is any egress policy selecting the Pod?
  - DNS resolver and route
  - new TCP connection to direct Pod IP
```

Destination:

```text
server Pod:
  - namespace, labels, Pod IP, node
  - is any ingress policy selecting the Pod?
  - Service endpoint/readiness/port
  - has the CNI agent on the destination node synced the policy?
```

Infrastructure:

```text
- Service proxy / DNAT/SNAT
- CNI policy controller/agent health
- Node firewall/security groups
- Cross-node routes/tunnel/MTU
- HostNetwork/NodePort/LoadBalancer behavior
```

**Both request/response evidence and packet/policy evidence are needed** if blocking is a compliance requirement.

### 22.5. When you lack permission to view CNI logs

RBAC may only let the application team view its namespace. You can still:

1. Check manifests, selectors, and networkpolicies within your permissions.
2. Capture positive/negative evidence from lab clients.
3. Record hostnames/IPs/nodes/protocols/ports and timestamps.
4. Send these to the platform team along with expected results, without sending tokens/private keys.
5. Request inspection of flow verdicts/agent policy status on the relevant nodes.

Do not bypass RBAC by creating a privileged DaemonSet or accessing the host namespace against policy.

---

## 23. Common production scenarios

### 23.1. Web API under default-deny stops receiving HTTPS ingress

Real flow:

```text
Browser → public LB → Ingress Controller Pod → Service api → Pod api
```

Before applying default-deny, HTTPS returned 200; afterward, external clients see 502/504.

**Investigate:**

- Is the TLS handshake at ingress still healthy?
- Does the Service EndpointSlice have Ready backends?
- Which namespace and labels does the Ingress controller Pod have?
- Does the backend have an ingress policy allowing from the controller?
- Does the controller connect to the backend using Pod IP, node IP, or another path?
- Is there an egress restriction on the controller?

**Resolution:** Open the actually needed path from the controller to the backend by label/namespace/port or an appropriate infrastructure policy; do not randomly open the entire Internet to the backend.

### 23.2. Worker cannot reach database after default-deny egress

Flow:

```text
worker Pod → DNS → database address:5432
```

Two independent issues:

1. The worker must resolve the DB name if using DNS.
2. The worker needs TCP 5432 egress to the actual DB endpoint after NAT/proxy.

Allowing UDP/TCP 53 does not automatically open TCP 5432. Allowing TCP 5432 does not automatically open DNS. Beyond NetworkPolicy, there are also security groups, VPC routes, DB auth, and TLS.

If the DB is outside the cluster and its IP changes, you need an egress proxy/FQDN-aware policy extension or CIDR inventory managed by the network owner.

### 23.3. Thinking namespace default-deny is enough for tenant isolation

Two tenants still share nodes, node networks, ServiceAccounts, or the common control plane. Core NetworkPolicy can restrict Pod network flows, but **does not isolate**:

- RBAC permissions.
- Host filesystems/hostPath.
- Kernel vulnerabilities.
- Privileged containers.
- Secret/ConfigMap access.
- NodeLocal/hostNetwork traffic implemented separately.

Tenant isolation requires Pod Security, admission, RBAC, node isolation, encryption, auditing, and network policies across multiple layers.

### 23.4. Client Pod blocked even when the Service is in the same namespace

The author sets:

```yaml
podSelector:
  matchLabels:
    app: api
policyTypes:
  - Ingress
```

but another egress default-deny selects the client. Consequently, the client cannot call the API even though server ingress allows it.

**Principle:** Inspect policies at both **source and destination**, especially when multiple teams own different namespaces.

### 23.5. CNI mode changes; policy tests pass only on Linux pool

A mixed Windows/Linux cluster, or node pools using a different CNI mode/agent version, may have different feature support.

Do not conclude from a test on Linux worker A that NetworkPolicy is uniformly enforced on Windows worker B. You need a support matrix by OS/node class and tests along real traffic paths.

### 23.6. A valid policy bypassed via labels

The team uses:

```yaml
podSelector:
  matchLabels:
    tier: confidential
```

After a release, Pod labels change from `tier=confidential` to `tier=secret`. The policy no longer selects the Pods; the workload may return to a non-isolated state in that direction if no other policy exists.

Solution: CI/admission label validation, baseline default-deny in the namespace, and post-rollout policy behavior testing. **Label governance is part of network security.**

---

## 24. Designing a safe NetworkPolicy rollout for production

### 24.1. Build a flow inventory before denying

Before making changes:

| Flow | Source | Destination | Protocol/port | Reason |
| --- | --- | --- | --- | --- |
| Public HTTPS → edge | External client | Ingress/Gateway | TCP 443 | Client access |
| Edge → API | Ingress controller | API Pods | TCP 8080 | Backend routing |
| API → DNS | API Pods | CoreDNS/NodeLocal | UDP/TCP 53 | Service discovery |
| API → cache | API Pods | Cache Pods | TCP 6379 | App dependency |
| API → database | API Pods | DB endpoint | TCP 5432 | Persistence |
| API → telemetry | API Pods | Collector | TCP 4317/4318 or actual port | Observability |
| Monitoring → API | Monitor agent | API Pods | TCP metrics port | Scraping |
| API → external SaaS | API Pods | Egress proxy/gateway | TCP per policy | Third-party integration |

The ports in the table are examples only; do not open them unless the app actually uses them. Other flows may be needed such as time sync, license servers, service mesh control plane, storage, certificate issuers, and authentication providers.

### 24.2. Phased process

1. **Inventory:** list Pods, namespaces, labels, Services, endpoints, dependencies, and network paths.
2. **Baseline:** test connectivity and collect flow logs/metrics while everything is healthy.
3. **Model:** write allow policies by **destination Pod and source identities**, avoiding overly broad selectors.
4. **Dry-run:** check schema/admission, noting that dry-run **does not test the dataplane**.
5. **Staging:** test with CNI/version/node pools close to production, including both positive/negative controls.
6. **Place allow rules first:** ensure minimum paths for DNS, ingress, storage, auth, and monitoring when preparing default-deny.
7. **Enable default-deny gradually:** in namespace/workload waves, not cluster-wide all at once.
8. **Observe:** request errors, timeouts, dropped flows, Pod readiness, policy agent health.
9. **Rollback:** delete or revert **only the newly deployed policy** via GitOps/change management; do not delete all policies.
10. **Audit:** verify no bypass paths remain, and update rules when app/namespace labels change.

### 24.3. Rolling out policies without a standard dry-run mode

The core NetworkPolicy API has no universal `auditOnly: true` or `dryRun` on the dataplane.

The command:

```bash
kubectl apply --dry-run=server -f networkpolicy.yaml
```

only performs **API admission validation**, not packet filtering simulation. Some CNIs have their own audit/dry-run capabilities, but you must check their version and docs.

To reduce risk, use test namespaces, canary rollouts, explicit allow rules, flow logs, and a rollback plan — do not assume server-side dry-run proves the policy will not disrupt traffic.

### 24.4. GitOps and ownership conflicts

If Helm/Argo CD/Flux or an operator manages NetworkPolicy, running:

```bash
kubectl delete networkpolicy ...
```

may be recreated by the reconciler, or leave a security gap.

In production:

- Modify the source of truth via PR.
- Identify the component that owns the policy.
- Avoid having two charts/controllers write the same policy object.
- Document revert/fail-forward conditions.
- Check the resource diff after sync.
- Set up monitoring for policy coverage and unauthorized changes.

Do not just edit live objects and expect the policy to remain stable long-term.

### 24.5. Policy changes without app restarts

NetworkPolicy is typically updated in the dataplane after the API object changes, without necessarily creating a Deployment revision or restarting backend Pods. This is both a benefit and a risk:

- A bad policy can **cut connections to a whole fleet of running Pods**.
- Rollback requires a policy update and dataplane reconciliation; restarting the app is not always helpful.
- Existing connections may have specific semantics.
- Monitor for errors immediately after policy rollout even when Pods remain `Running/Ready`.

---

## 25. Security, RBAC, and separation of responsibilities

### 25.1. Permission to create NetworkPolicy is permission to affect traffic

Anyone with `create/update/delete networkpolicies` permissions in a namespace can open/close network paths for Pods in that namespace.

If a team is allowed to:

- Delete default-deny ingress.
- Create a broad allow policy.
- Label namespaces or Pods so selectors match broadly.

then the segmentation strategy can be weakened. RBAC/admission and governance reviews are required.

### 25.2. NetworkPolicy does not replace RBAC

RBAC controls Kubernetes API access. NetworkPolicy controls traffic recognized by the network dataplane. Two independent layers:

```text
A Pod may be able to reach kube-apiserver at the network level,
yet lack RBAC permission to read Secrets.

A Pod may have a ServiceAccount with permission to read Secrets,
yet egress NetworkPolicy prevents it from connecting to the API endpoint
over a specific path.
```

Do not grant workloads permission to read Secrets just because default-deny policy is active. Do not assume policies block all API/control-plane host paths.

### 25.3. NetworkPolicy does not encrypt traffic

Core NetworkPolicy is **traffic allow/segmentation**; it does not automatically implement TLS/mTLS, issue certificates, or obscure HTTP payloads over the network.

If compliance requires encryption in transit, you must use TLS/mTLS in the application/Gateway/mesh, along with proper key rotation and trust management.

### 25.4. Segmentation is not authentication

An allow rule:

```yaml
from:
  - podSelector:
      matchLabels:
        role: frontend
```

relies on labels and endpoint identities understood by the CNI. It **does not** prove the frontend logged in validly or that the request has a valid JWT. Application auth/authorization must still be checked at the business layer.

Labels used for security must have ownership and admission controls; if a tenant can freely create Pods labeled `role=frontend` in an allowed namespace, the rule may not achieve the authorization goal expected by the security team.

### 25.5. Responsibility matrix example

| Task | Application team | Platform/CNI team | Security/network team |
| --- | --- | --- | --- |
| Declare traffic dependencies | **Owner** | Consulted | Reviewer |
| Select/assign Pod labels | **Owner** | Admission conventions | Policy governance |
| Enable CNI NetworkPolicy enforcement | Coordinated | **Primary owner** | Security requirements |
| CNI version/agent health | Monitor app impact | **Primary owner** | Incident review |
| Write namespace allow policies | App and platform per RACI | Support | Approve sensitive flows |
| Namespace default deny | Run app tests | Support release | Governance |
| External egress NAT/routing | Specify destinations | CNI routing | **Firewall/egress owner** |
| Flow logging and auditing | Correlate requests | **Policy verdict tools** | Retention/compliance |
| Policy bypass incidents | Provide reproduction | Triage dataplane | **Security incident response** |

The table is an example RACI model, not representing any specific organizational structure. The key is having clearly separated **CNI enforcement ownership** and **policy intent ownership**.

---

## 26. Common misconceptions

**“Kubernetes supporting `kind: NetworkPolicy` means the cluster definitely blocks traffic.”**  
False. API acceptance does not guarantee CNI/network dataplane enforcement.

**“Installing any CNI gives you NetworkPolicy.”**  
False. A plugin may only assign IPs/routes, or the enforcement addon may not be enabled.

**“`kubectl get networkpolicy` showing an object is proof the firewall works.”**  
False. Positive/negative tests and CNI dataplane evidence are required.

**“Without policies, traffic is denied by default.”**  
False under core NetworkPolicy semantics: Pods are generally non-isolated in directions not selected by a policy, although other infrastructure layers may block traffic.

**“A default-deny policy beats all allow policies.”**  
False. Core NetworkPolicies union **allow rules**; there is no explicit deny priority.

**“Just opening ingress on the server means the client can always call it.”**  
False if client egress is isolated.

**“`namespaceSelector` and `podSelector` in two `from` entries means AND.”**  
False. Two entries mean OR; placing both selectors in **the same entry** means AND.

**“`podSelector: {}` means select no Pods.”**  
False. An empty selector selects all Pods in the corresponding scope.

**“A policy can select a Service using the Service's `metadata.labels`.”**  
False. `spec.podSelector` selects Pods, not Service objects.

**“`ipBlock` always sees the original client IP behind a LoadBalancer.”**  
False. NAT and implementations can alter the evaluated source/destination addresses.

**“Core NetworkPolicy has FQDN, HTTP path, and TLS SNI filtering.”**  
False. Those require product-specific extensions or L7/proxy policies.

**“A Pod blocked from TCP definitely cannot ping.”**  
False. ICMP/ARP are not guaranteed like standard TCP/UDP rules.

**“Node/hostNetwork traffic is always blocked by default-deny.”**  
False. Core NetworkPolicy is not a uniform host firewall policy.

**“Namespace-wide default-deny guarantees zero trust and multi-tenant isolation.”**  
False. Requires RBAC, Pod Security, node/firewall, auth/TLS, label governance, and auditing.

**“HTTP 403 means NetworkPolicy blocked it.”**  
False. HTTP 403 means an HTTP server/proxy returned a response; CNI filtering usually does not generate HTTP 403.

**“Open connections must drop immediately after apply.”**  
Not standardized across all CNIs; test with new connections and account for conntrack.

**“Server-side dry-run simulates traffic blocking.”**  
False. It only validates API/admission, not dataplane traffic simulation.

**“Changing NetworkPolicy requires restarting the Deployment.”**  
Usually no; the controller/dataplane reconciles rules independently, though there is propagation delay.

**“NetworkPolicy can rescue a Pod without a Pod IP due to CNI IPAM failure.”**  
No. Fix Pod sandbox/IP allocation first; NetworkPolicy does not assign IPs.

**“Enabling policies automatically encrypts traffic.”**  
False. NetworkPolicy is segmentation, not TLS/mTLS.

---

## 27. Self-assessment questions and answers

**1.** Why can the API server accept a NetworkPolicy while connections still succeed?

**Answer:** The API only stores the configuration. The CNI/network dataplane may not support/enforce it, or selectors might not match the Pods/flows, another allow policy exists, or traffic takes a bypass path.

**2.** Which component typically enforces NetworkPolicy?

**Answer:** A policy-capable plugin/agent/dataplane, usually tied to the CNI or provider networking. The scheduler and standalone kube-proxy are not considered default policy firewalls.

**3.** Can a CNI assign Pod IPs without enforcing NetworkPolicy?

**Answer:** Yes. Pod networking/routing and policy enforcement are independent capabilities.

**4.** When no NetworkPolicy selects a Pod for ingress, what state is the Pod in under the core API?

**Answer:** Non-isolated for ingress, meaning NetworkPolicy imposes no incoming restrictions in that direction; other layers may still block.

**5.** Who does `podSelector: {}` in `spec` select?

**Answer:** All Pods in the namespace containing the NetworkPolicy.

**6.** Does `policyTypes: [Ingress]` block egress?

**Answer:** Not automatically. Egress isolation must be selected by a policy with `Egress`.

**7.** Does a default-deny invalidate another allow policy?

**Answer:** No. Core policies are additive; allow rules form a union.

**8.** Pod A has egress deny, Pod B has ingress allow from A. Is connection A → B allowed?

**Answer:** No, because A's egress must also be allowed.

**9.** What do `namespaceSelector` and `podSelector` placed in the same peer mean?

**Answer:** AND: the Pod must be in a matching namespace and have matching labels.

**10.** What do two separate peers in a `from` list mean?

**Answer:** OR: matching any one of the peers is sufficient.

**11.** Why is a direct Pod IP test useful during default-deny egress?

**Answer:** It eliminates DNS failure, letting you directly observe the TCP path and policy match.

**12.** If CoreDNS uses NodeLocal DNSCache, is a traditional CoreDNS Pod-label allow rule guaranteed to be enough?

**Answer:** No. Resolver path/hostNetwork/source may differ; check the CNI/provider and `/etc/resolv.conf`.

**13.** Is `ipBlock.except` an explicit deny that beats other policies?

**Answer:** No. It only excludes a subnet from that `ipBlock` rule's allow set.

**14.** Why is `ping` not the only test to run?

**Answer:** ICMP/ARP and host traffic do not have fully standardized semantics like TCP/UDP rules.

**15.** Does an old TCP connection staying alive after a deny policy is applied prove the policy is broken?

**Answer:** Not yet. Stateful connection tracking and propagation can keep old sessions alive; test with a new connection.

**16.** Why is a Ready CNI agent not enough to say every rule is working?

**Answer:** You must check policy sync, selectors, dataplane verdicts, node/traffic path support, and run real tests.

**17.** Does NetworkPolicy block HTTP path `/admin`?

**Answer:** Not under the core API. Use Gateway/Ingress/WAF/service mesh/vendor L7 extensions.

**18.** Does NetworkPolicy automatically guarantee `hostNetwork` Pods are isolated?

**Answer:** No; evaluate host endpoint/host firewall controls and CNI support.

**19.** Why can egress to a Service ClusterIP differ from egress to a Pod IP?

**Answer:** Service DNAT/proxy dataplane and policy evaluation order can differ across implementations.

**20.** What is the effect of adding `policyTypes: [Ingress,Egress]` with two empty rule lists?

**Answer:** Isolates both ingress and egress for the Pods selected by the selector, though other additive allow policies and special exceptions/paths must still be considered.

**21.** If a namespace uses both core NetworkPolicy v1 and a vendor GlobalNetworkPolicy, can you assume only the core policy decides?

**Answer:** No. You must understand the extension's precedence/deny semantics and the implementation.

**22.** If an HTTPS request returns 403, is it certain NetworkPolicy blocked it?

**Answer:** No; HTTP 403 is an L7 response from the app/proxy/WAF.

**23.** Why is a flow inventory needed before enabling default-deny?

**Answer:** To properly open DNS, ingress, dependencies, monitoring, and auth flows, avoiding workload disruption.

**24.** Does `kubectl apply --dry-run=server` prove policy blocking?

**Answer:** No. It checks API/admission, not dataplane traffic simulation.

**25.** What is the best test to prove a flow is controlled by NetworkPolicy?

**Answer:** Baseline connection succeeds, apply policy and denied source is blocked while allowed source still succeeds, then remove policy so denied source reconnects; supplement with CNI flow verdicts if available.

**26.** If a policy selects Pods by label and an app rollout changes labels, what can happen?

**Answer:** New Pods are no longer selected by the policy and may lose restrictions in that direction; label governance and regression tests are needed.

**27.** How do you evaluate whether a policy takes effect across multiple node pools?

**Answer:** Test per node/OS/provider path, check agent version/health and actual traffic, rather than testing only one node.

**28.** What tools are needed to protect API tokens once NetworkPolicy allows a connection?

**Answer:** App auth/authz, TLS/mTLS, Secret management, RBAC, and policies at the appropriate layers.

---

## 28. NetworkPolicy operations checklist

### 28.1. Preflight before applying policies

| Item | Verification question |
| --- | --- |
| Context | Right cluster/namespace and workload ownership? |
| CNI | Does dataplane **actually support** NetworkPolicy ingress/egress? |
| Node scope | Checked support on Linux/Windows and all node pools? |
| Agent health | Are policy controllers/agents on relevant nodes healthy? |
| Pod selection | Do selectors match exact Pod labels and namespace? |
| Peer selection | Are `podSelector`, `namespaceSelector`, and AND/OR indentation right? |
| Other policies | Are there other additive allow or vendor global deny policies? |
| Direction | Need ingress at destination, egress at source, or both? |
| DNS | Resolver path/UDP-TCP 53/NodeLocal identified? |
| Service | Tested ClusterIP and Pod IP paths, understood NAT? |
| External path | NodePort/LB/egress proxy/SNAT clearly designed? |
| Traffic types | TCP/UDP, SCTP/endPort/IPv6 feature support verified? |
| Security | Not treating NP as a replacement for RBAC/mTLS/host firewall |
| Monitoring | Positive/negative tests, flow logs, and alerts in place? |
| Rollback | Source of truth, approvers, and recovery criteria defined? |

### 28.2. After applying

```text
1. Re-read NetworkPolicy objects and selectors
2. Verify live Pods are in the right namespace/labels
3. Verify CNI agents have reconciled on the tested nodes/OS
4. Test allowed source → destination port succeeds
5. Test blocked source → new TCP connection is blocked
6. Test allowed source via direct Pod IP and Service path if needed
7. Test DNS and affected dependencies
8. Check workload readiness, error rates, request latency, and timeouts
9. Monitor CNI flow logs, drops, agent health
10. Record results, confirm no unintended permissive allow policies
```

### 28.3. Cleaning up the main lab

Delete resources in `np-enforcement-lab` only if you are sure the namespace belongs to the lesson.

Confirm:

```bash
kubectl config current-context

kubectl -n np-enforcement-lab get deployments,services,pods,networkpolicies

kubectl -n np-enforcement-lab get persistentvolumeclaims
```

Delete the known lab policies:

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-ingress-allow-selected \
  deny-allowed-client-egress \
  allow-client-to-web-egress \
  default-deny-ingress \
  default-deny-all \
  web-allow-peer-namespace \
  --ignore-not-found
```

Delete the lab workloads:

```bash
kubectl -n np-enforcement-lab delete deployment \
  np-web allowed-client denied-client \
  --ignore-not-found

kubectl -n np-enforcement-lab delete service np-web \
  --ignore-not-found
```

If the namespace **was created entirely by you and contains no other resources**:

```bash
kubectl delete namespace np-enforcement-lab
```

The `np-peer-lab` namespace from the cross-namespace exercise must be cleaned up according to the ownership conditions in section 15. Do not delete shared/production namespaces; `kubectl get all` does not display every type of namespaced resource.

### 28.4. Conclusion

**The prerequisite for CNI enforcement of NetworkPolicy** is not whether the API server accepts a `kind: NetworkPolicy` object. It lies in whether **the dataplane/plugin or agent supports policy v1, is healthy, has synced selectors, and programs filtering for the right Pods, ports, directions, and traffic paths**. NetworkPolicy v1 establishes the principle of **default allow for non-isolated Pods**, followed by **additive allow** per direction once a policy selects a Pod. A flow Pod A → Pod B requires both A's egress and B's ingress to be allowed if both sides are isolated.

Exceptions and differences such as `hostNetwork`/node traffic, NAT through Service/LoadBalancer, NodeLocal DNS, SCTP, IPv6, and policy extensions must be verified per implementation. **The strongest evidence** is a controlled test: baseline connection succeeds before applying the policy, the denied source fails while the allowed source still succeeds, and the connection recovers when the policy is removed. In real deployments, combine these tests with flow inventory, CNI monitoring, RBAC, DNS/Service knowledge, and rollouts with rollback to achieve segmentation that is **accurate, measurable, and safely operated**.

### References

- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — API semantics, selectors, isolation, additive allow, restrictions, and CNI prerequisite.
- [Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/) — Configuring a practical NetworkPolicy.
- [Install a Network Policy Provider](https://kubernetes.io/docs/tasks/administer-cluster/network-policy-provider/) — The necessity of a network policy provider.
- [Kubernetes Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — CNI and plugin models.
- [Kubernetes Services](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, and backend routing.
- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service dataplane and NAT.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — CoreDNS, Service DNS, and Pod resolvers.
- [Kubernetes Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — Namespace scope and labels.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Permissions to manage policies and resources.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Pod hardening/hostNetwork/privileged controls.
- [NetworkPolicy API Reference](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/) — NetworkPolicy v1 schema.
- [Network Policy API Project](https://network-policy-api.sigs.k8s.io/) — Admin/Baseline policies when deployed and supported.
- [Cilium Documentation](https://docs.cilium.io/) — Reference for an eBPF dataplane implementation and extended policies.
- [Calico Documentation](https://docs.tigera.io/calico/latest/network-policy/) — Reference for a policy engine implementation and traffic controls.
- [Antrea Documentation](https://antrea.io/docs/) — Reference for an OVS/agent-based NetworkPolicy implementation.
